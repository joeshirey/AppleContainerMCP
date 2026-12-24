# Design Specification: Apple Container 1.8.0 Compatibility & Validation

**Date:** 2026-12-24  
**Target:** Apple Container 1.8.0 (on top of merged 1.7.1 baseline)  
**Package:** `applecontainermcp` (bump from `0.7.2` to `0.8.0`)  

---

## 1. Context & Baseline Audit

`origin/main` previously supported Apple Container `1.7.1` (`applecontainermcp` `0.7.2`), which added `StatsReport` `cpuUtilization` handling, documented the `cluster`-node lifecycle boundary and `[dns]` TOML defaults, refined the `d2c` `plugin` hint, and set `RECOMMENDED_CLI_VERSION = (1, 7, 1)`.

Apple has released `container` CLI version `1.8.0` (minimum supported CLI remains `1.0+`, macOS 26 or later on Apple Silicon; App Sandbox clients remain unsupported). An audit of upstream changes between `1.7.1` and `1.8.0` identifies the following functional, storage, operational, and security updates:

1. **Container Label Filtering (`container list --label` / `-l`)**:
   - `container list` (and `container ls`) gains repeatable `--label` (`-l`) options accepting `key` (presence match) or `key=value` (exact match), combined with logical AND.
   - `list_containers(include_stopped=True, labels=None)` wraps this capability for `1.8.0+`, enforcing version gating (`>= (1, 8, 0)`) and input validation (rejecting empty or leading-dash specs).
2. **Named Volume Ordered `ext4` Journaling & Size Validation**:
   - Named volumes created via `container volume create` default to ordered `ext4` journaling (`journal=none` opts out on the CLI), with a 512 GiB sparse default cap unless `-s` (`size`) is explicitly set, plus size range validation on volume and journal sizes.
3. **Opt-In Builder Debug Mode Security Boundary**:
   - Builder debug mode (`--debug` or `[build] debug = true` in `~/.config/container/config.toml`) is now opt-in with default `false`, because enabling debug exposes unauthenticated pprof (`:10000`) and BuildKit (`:10001`) endpoints.
   - `builder_start()` deliberately keeps debug disabled: it never passes `--debug`, exposes no `debug` parameter, and keeps `:10000` and `:10001` intentionally unexposed in MCP.
4. **Atomic Export, Background Trimming & Storage Resilience**:
   - `container export -o` writes atomically using `rename(2)` so callers never observe partially written OCI tar archives.
   - The runtime performs periodic background rootfs and rw-volume trimming while `clean_container` remains available for on-demand reclamation.
   - `image ls` warns on unreadable images while still returning exit status `0`, and `list_images()` returns parsed entries cleanly.
   - `image load` protects infrastructure images from being overwritten.
5. **Networking, Input Validation & Container Runtime Hardening**:
   - `run_container` documents upstream guidance against read-write bind mounts with untrusted containers (prefer `:ro`).
   - Upstream fixes include failed network creation cleanup, a port 1 range fix, memory size validation, 8 GHSAs (including `GHSA-pqjf-4j8f-r7vr`, `GHSA-qc5q-w8wf-cxr2`, and `GHSA-wjrx-pwwp-2xw3`), and Containerization `0.60.1`.
   - Bundled Homebrew plugins relocate under `/opt/homebrew/Cellar/container/1.8.0/libexec/container/plugins/*`.
6. **Recommended CLI Version Bump**:
   - Bump `RECOMMENDED_CLI_VERSION` from `(1, 7, 1)` to `(1, 8, 0)` in `src/apple_container_mcp/cli_wrapper.py` and update `check_environment()` upgrade recommendations in `src/apple_container_mcp/tools/system.py`.

---

## 2. Goals & Non-Goals

### Goals
- Bump `RECOMMENDED_CLI_VERSION` to `(1, 8, 0)` so `check_environment()` recommends upgrading on `1.7.1` and older `1.x` releases while emitting no recommendation on `1.8.0+`.
- Add `labels: Optional[List[str]] = None` to `list_containers()` with `1.8.0+` version gating, spec validation, repeatable `--label` flag emission, and live smoke-test coverage in `scripts/smoke_test.py`.
- Document `1.8.0` contracts across `run_container`, `export_container`, `clean_container`, `system_property_list`, `create_volume`, `list_images`, and `builder_start`.
- Keep builder debug endpoints (`:10000` / `:10001`) intentionally unexposed in `builder_start()`.
- Synchronize package version to `0.8.0` across `pyproject.toml`, `src/apple_container_mcp/__init__.py`, and `uv.lock`.
- Update `README.md`, `CHANGELOG.md` (`[0.8.0]`), and `docs/TDD.md` (`1.8.0 audit` + `1.8.0 recommended`, preserving `1.7.1` historical sections).
- Record real, non-destructive live host CLI outputs from the installed `container CLI version 1.8.0` and exact final CI gate outputs in `docs/superpowers/plans/2026-12-24-apple-container-1.8.0-validation.md`.

### Non-Goals
- Exposing builder `--debug` or unauthenticated `:10000` / `:10001` endpoints through MCP tools.
- Exposing `journal=none` as a dedicated MCP parameter on `create_volume` (ordered `ext4` journaling remains the safe default).
- Wrapping the `container cluster` CLI plugin as MCP tools.
- Running `container system start` or `container system stop` during non-destructive host validation.

---

## 3. Detailed Component Changes

### 3.1 Runtime, Label Filtering & Smoke Test (`#39`)
- **`src/apple_container_mcp/cli_wrapper.py`**:
  - `RECOMMENDED_CLI_VERSION = (1, 8, 0)`
- **`src/apple_container_mcp/tools/containers.py`**:
  - `list_containers(include_stopped=True, labels=None)` validates label specs (non-empty, no leading `-`), enforces CLI `>= (1, 8, 0)`, and appends repeatable `--label <spec>` arguments (supporting `key` and `key=value` with logical AND).
  - `run_container()`, `export_container()`, and `clean_container()` docstrings document untrusted rw-mount guidance, atomic `rename(2)` export writes, and periodic background rootfs/rw-volume trimming.
- **`src/apple_container_mcp/tools/system.py`**:
  - `check_environment()` recommends upgrading to `1.8.0` on older `1.x` installations, citing EXT4/export/Unix-socket/kubeconfig security hardening plus label filtering, volume journaling, and opt-in builder debug updates.
  - `system_property_list()` docstring notes `[build] debug = false` default in `~/.config/container/config.toml`.
- **`scripts/smoke_test.py`**:
  - Targets Apple Container `1.8.0+`, tags smoke container with `labels=[f"smoke-id={prefix}"]`, and exercises both exact `key=value` and presence `key` `list_containers(labels=...)` queries.

### 3.2 Volume, Image & Builder Tool Contracts (`#40`)
- **`src/apple_container_mcp/tools/volumes.py`**:
  - `create_volume()` documents ordered `ext4` journaling default, 512 GiB sparse default cap when `size` (`-s`) is omitted, and size range validation on volume and journal sizes.
- **`src/apple_container_mcp/tools/images.py`**:
  - `list_images()` documents that `image ls` warns on unreadable images while exiting `0` and returns parsed entries cleanly.
- **`src/apple_container_mcp/tools/builder.py`**:
  - `builder_start()` documents opt-in builder debug (`--debug` / `[build] debug = true`, default `false`) protecting unauthenticated `:10000` / `:10001` endpoints, and keeps debug intentionally unexposed.

### 3.3 Release Packaging, Documentation & Live Validation (`#41`)
- **Version Lockstep (`0.8.0`)**:
  - `pyproject.toml`, `src/apple_container_mcp/__init__.py`, and `uv.lock` synchronized at `0.8.0`, verified by `tests/test_server.py` and `uv lock --check`.
- **Documentation & Validation Artifacts**:
  - `README.md`, `CHANGELOG.md`, and `docs/TDD.md` updated with complete `1.8.0` behavioral, security, and compatibility details while preserving `1.7.1` historical sections.
  - `docs/superpowers/plans/2026-12-24-apple-container-1.8.0-validation.md` records real non-destructive live `1.8.0` host CLI outputs and exact final CI gate outputs.

---

## 4. Verification Plan

1. **Unit & Contract Tests**:
   - `tests/test_container_180.py`, `tests/test_container_171.py`, `tests/test_container_141.py`, `tests/test_tools.py`, and `tests/test_smoke_test.py` verify `(1, 8, 0)` recommendation boundaries, `list_containers(labels=...)` validation and version gating, and smoke-test label assertions.
   - `tests/test_container_180_services.py` verifies `create_volume`, `list_images`, and `builder_start` `1.8.0` contracts and registered MCP tool descriptions.
   - `tests/test_server.py` verifies `0.8.0` version lockstep, `1.8.0` docs/spec/validation completeness (zero placeholders), preserved historical `1.7.1`/`1.6.1` assertions, and strict `mypy` on `tests/test_smoke_test.py` and `tests/d2c/test_unsupported.py`.
2. **Non-Destructive Live Host CLI Validation**:
   - Probe installed `container CLI version 1.8.0` (`container --version`, `container list --help`, `/opt/homebrew/Cellar/container/1.8.0/libexec/container/plugins/*`, `system_version()`, `check_environment()`, `mcp.list_tools()`, `d2c plugin ls`, and read-only daemon status without starting or stopping the host service).
3. **Quality Gates**:
   - `uv run ruff check src/ tests/`
   - `uv run ruff format --check src/ tests/`
   - `uv run mypy src/`
   - `uv run pytest tests/ --cov=apple_container_mcp --cov-report=term-missing --cov-fail-under=90`
   - `uv lock --check`

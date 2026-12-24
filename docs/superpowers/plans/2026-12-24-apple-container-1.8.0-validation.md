# Apple Container 1.8.0 Validation

Date: 2026-12-24. Host: Apple Silicon (`arm64`), macOS `27.3.1` build `26C91`. CLI: `1.8.0` (`container CLI version 1.8.0 (build: release, commit: unspeci)`).
This is local validation, not certification on every supported macOS/CLI release.

## Upstream Changes Reviewed (1.7.1 → 1.8.0)

- **Container Label Filtering (`container list --label` / `-l`):** `container list` accepts repeatable `--label` (`-l`) filters (`key` presence or `key=value` exact match, combined with logical AND).
- **Named Volume Ordered `ext4` Journaling & Size Validation:** Named volumes default to ordered `ext4` journaling (`journal=none` opt-out on the CLI), sparse up to a 512 GiB default cap unless `-s` is set, with size range validation on volume and journal sizes.
- **Opt-In Builder Debug Mode:** Builder debug (`--debug` / `[build] debug = true`, default `false`) is opt-in because debug mode exposes unauthenticated pprof (`:10000`) and BuildKit (`:10001`) endpoints; these remain intentionally unexposed in MCP.
- **Storage, Export, Networking & Security Hardening:** Atomic `container export -o` writes via `rename(2)`, periodic background rootfs/rw-volume trimming, `image ls` exit-0 warnings on unreadable images, `image load` infrastructure-image protection, read-write mount warnings for untrusted containers, failed network creation cleanup, port 1 range fix, memory size validation, 8 GHSAs (including `GHSA-pqjf-4j8f-r7vr`, `GHSA-qc5q-w8wf-cxr2`, and `GHSA-wjrx-pwwp-2xw3`), Containerization `0.60.1`, and App Sandbox clients unsupported.

## MCP Server Changes (`v0.8.0`)

- **Recommended CLI Version & Label Filtering (`#39`):** Bumped `RECOMMENDED_CLI_VERSION` to `(1, 8, 0)` in `src/apple_container_mcp/cli_wrapper.py`, updated `check_environment()` and `system_property_list()` in `src/apple_container_mcp/tools/system.py`, added version-gated `list_containers(labels=...)` plus `run_container`/`export_container`/`clean_container` docstring updates in `src/apple_container_mcp/tools/containers.py`, and added label-filtering assertions in `scripts/smoke_test.py`.
- **Volume, Image & Builder Tool Contracts (`#40`):** Documented `1.8.0` contracts across `create_volume`, `list_images`, and `builder_start` with regression coverage in `tests/test_container_180_services.py`.
- **Release Bump & Documentation (`#41`):** Synchronized package version at `0.8.0` across `pyproject.toml`, `src/apple_container_mcp/__init__.py`, and `uv.lock`; updated `README.md`, `CHANGELOG.md`, `docs/TDD.md`, `docs/superpowers/specs/2026-12-24-apple-container-1.8.0-update-design.md`, and `tests/test_server.py`.

## Live Host CLI Validation (`1.8.0`)

### 1. Version Probe & `system_version()`

```console
$ container --version
container CLI version 1.8.0 (build: release, commit: unspeci)
```

`system_version()` executed against the installed `1.8.0` host CLI:

```json
{
  "status": "ok",
  "version": [
    {
      "appName": "container",
      "buildType": "release",
      "commit": "unspecified",
      "version": "1.8.0"
    },
    {
      "appName": "container-apiserver",
      "buildType": "release",
      "commit": "unspecified",
      "version": "1.8.0"
    }
  ]
}
```

### 2. `container list --help` Label Filtering Surface

```console
$ container list --help
OVERVIEW: List running containers

USAGE: container list [--all] [--label <label> ...] [--format <format>] [--quiet] [--debug]

OPTIONS:
  -a, --all               Include containers that are not running
  -l, --label <label>     Filter output based on labels provided (format: key
                          or key=value)
  --format <format>       Format of the output (values: json, table, yaml,
                          toml; default: table)
  -q, --quiet             Only output the container ID
  --debug                 Enable debug output [environment: CONTAINER_DEBUG]
  --version               Show the version.
  -h, --help              Show help information.
```

### 3. Bundled Plugin Binaries

Inspected `/opt/homebrew/Cellar/container/1.8.0/libexec/container/plugins/*/bin/*`:

```text
/opt/homebrew/Cellar/container/1.8.0/libexec/container/plugins/build/bin/build
/opt/homebrew/Cellar/container/1.8.0/libexec/container/plugins/builder/bin/builder
/opt/homebrew/Cellar/container/1.8.0/libexec/container/plugins/cluster-hoststore/bin/cluster-hoststore
/opt/homebrew/Cellar/container/1.8.0/libexec/container/plugins/cluster/bin/cluster
/opt/homebrew/Cellar/container/1.8.0/libexec/container/plugins/container-core-clusters/bin/container-core-clusters
/opt/homebrew/Cellar/container/1.8.0/libexec/container/plugins/container-core-images/bin/container-core-images
/opt/homebrew/Cellar/container/1.8.0/libexec/container/plugins/container-network-vmnet/bin/container-network-vmnet
/opt/homebrew/Cellar/container/1.8.0/libexec/container/plugins/container-runtime-linux/bin/container-runtime-linux
/opt/homebrew/Cellar/container/1.8.0/libexec/container/plugins/machine-apiserver/bin/machine-apiserver
```

### 4. `check_environment()` & MCP Tool Registration

Registered MCP tool count via `mcp.list_tools()`: `58 tools`.

```console
$ uv run python -c "import json; from apple_container_mcp.tools.system import check_environment; print(json.dumps(check_environment(), indent=2))"
{
  "status": "ok",
  "cli_major_version": 1,
  "cli_version": "1.8.0",
  "message": "Apple Container CLI 1.8.0 detected (meets the 1.0+ minimum)."
}
```

No `"recommendation"` or `"warning"` field is emitted on `1.8.0`.

### 5. `d2c plugin ls` Output

```console
$ uv run d2c plugin ls
✗  'docker plugin' is not supported by Apple Container.
   Hint: No equivalent to Docker-style plugin management ('docker plugin install/enable/ls') — Apple Container discovers bundled CLI plugins ('build', 'builder', 'cluster') automatically when system services are running ('container system start').
# exit_code=1
```

### 6. Daemon Status & Non-Destructive Policy

Read-only probe of the host daemon state via `container system status --format json` returned exit code `0` (host `container-apiserver` daemon was already running on `1.8.0` and was left untouched per non-destructive policy — neither `container system start` nor `container system stop` was run):

```json
{
  "client": {
    "appName": "container",
    "build": "release",
    "commit": "unspecified",
    "version": "1.8.0"
  },
  "host": {
    "architecture": "arm64",
    "cpus": 14,
    "operatingSystem": "Version 27.3.1 (Build 26C91)"
  },
  "paths": {
    "appRoot": "/Users/Joe Shirey/Library/Application Support/com.apple.container/",
    "installRoot": "/opt/homebrew/"
  },
  "resources": {
    "containersRunning": 0,
    "containersTotal": 1,
    "images": 10
  },
  "server": {
    "appName": "container-apiserver",
    "build": "release",
    "commit": "unspecified",
    "version": "1.8.0"
  },
  "status": "running"
}
```

- `check_apiserver_status()`: `{"status": "ok", "message": "The container-apiserver daemon is running."}`
- `system_status()`: returned `status: "ok"` with the `1.8.0` client/server payload above.
- `builder_status()` (read-only) reported the `buildkit` configuration with `initProcess.arguments: ["--vsock"]` (no `--debug` flag, confirming opt-in builder debug defaults to `false`).
- Stopped-daemon status handling (`{"status":"unregistered"}` with exit code `1` from `container system status --format json`) was not live-triggered so the active host daemon state was not mutated; stopped-daemon parsing in `check_apiserver_status()` and `system_status()` remains verified by unit tests in `tests/test_container_141.py` and `tests/test_tools.py`.

## Full CI Gate Results

```console
$ uv run ruff check src/ tests/
All checks passed!

$ uv run ruff format --check src/ tests/
35 files already formatted

$ uv run mypy src/
Success: no issues found in 20 source files

$ uv run pytest tests/ --cov=apple_container_mcp --cov-report=term-missing --cov-fail-under=90
452 passed in 0.63s
Required test coverage of 90% reached. Total coverage: 94.83%

$ uv lock --check
Resolved 46 packages in 3ms
```

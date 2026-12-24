# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [0.8.0] - 2026-12-24

### Added
- Apple Container 1.8.0 support, validated against the installed 1.8.0 CLI.
- `list_containers(labels=...)` (1.8.0+, version-gated) supporting repeatable `--label` (`-l`) filters (`key` presence and `key=value` exact match combined with logical AND), plus live smoke coverage in `scripts/smoke_test.py`.
- Updated tool documentation contracts across `create_volume`, `list_images`, `builder_start`, `run_container`, `export_container`, `clean_container`, and `system_property_list` covering Apple Container 1.8.0 behavior.

### Changed
- Bumped `RECOMMENDED_CLI_VERSION` in `cli_wrapper.py` to `(1, 8, 0)` and updated `check_environment()` recommendations to highlight Apple Container 1.8.0 security and runtime improvements.
- Package version bumped from `0.7.2` to `0.8.0` across `pyproject.toml`, `src/apple_container_mcp/__init__.py`, and `uv.lock`.

### Security
- `builder_start` deliberately keeps builder debug mode disabled (never passes `--debug` and exposes no `debug` parameter): on 1.8.0+, builder debug (`--debug` or `[build] debug = true`, default `false`) is opt-in because it exposes unauthenticated pprof (`:10000`) and BuildKit (`:10001`) endpoints, which remain intentionally unexposed in MCP.
- Recommends upgrading to Apple Container 1.8.0 for 8 GHSAs (including `GHSA-pqjf-4j8f-r7vr`, `GHSA-qc5q-w8wf-cxr2`, and `GHSA-wjrx-pwwp-2xw3`), `image load` infrastructure-image protection, and read-write mount warnings for untrusted containers.

### Compatibility
- The minimum CLI policy remains `1.0+` (macOS 26 or later on Apple Silicon; App Sandbox clients are unsupported); `1.8.0` is now recommended.
- Named volumes default to ordered `ext4` journaling (`journal=none` opt-out on the CLI) with a 512 GiB sparse default cap and size range validation on volume and journal sizes.
- Upstream 1.8.0 also adds atomic `container export -o` output via `rename(2)`, periodic background rootfs and rw-volume trimming, `image ls` exit-0 warnings on unreadable images, failed network creation cleanup, a port 1 range fix, memory size validation, and Containerization `0.60.1`.

## [0.7.2] - 2026-11-08

### Added
- Apple Container 1.7.1 support, validated against the installed 1.7.1 CLI.
- `stats_container` contract and live smoke coverage for the additive `cpuUtilization` field in `StatsReport` (`1.0` equals one full core; omitted when the second sample fails).
- Documentation across `list_containers`, `start_container`, `stop_container`, `remove_container`, and `system_property_list` covering the 1.7.1 cluster-node lifecycle boundary and `~/.config/container/config.toml` `[dns]` defaults (`dns`, `dns-search`, `dns-option`, `dns-domain`).

### Changed
- Clarified the `d2c` unsupported `plugin` command hint: Docker-style plugin management (`docker plugin install/enable/ls`) has no equivalent because Apple Container discovers bundled CLI plugins (`build`, `builder`, `cluster`) automatically when `container system start` is running.
- Bumped `RECOMMENDED_CLI_VERSION` in `cli_wrapper.py` to `(1, 7, 1)` so `check_environment` recommends upgrading older `1.x` installations.

### Compatibility
- The minimum CLI policy remains 1.0+; 1.7.1 is now recommended.
- In Apple Container 1.7.1+, `container list` hides `cluster` nodes even with `--all` (`-a`), and `start`, `stop`, `kill`, and `delete` report named cluster nodes as not found (`inspect`, `logs`, `exec`, `stats`, and `clean` continue to work on named cluster nodes; manage cluster lifecycles via `container cluster`).
- Upstream 1.7.1 excludes container data volumes from Time Machine snapshots, fixes BuildKit `:authority` gRPC header and build-context regressions, and updates the runtime stack to Kata kernel `4.3.1` and Containerization `0.54.0`.

## [0.7.1] - 2026-11-03

### Added
- Apple Container 1.6.1 support, validated against the installed 1.6.1 CLI and daemon.
- Normalization of "Plugins are unavailable" CLI errors when `container system start` has not been run.

### Compatibility
- The minimum CLI policy remains 1.0+; 1.6.1 is now recommended for upstream signal forwarding fixes, cluster concurrency fixes, and OCI platform/runtime auto-introspection.
- Upstream renamed the Kubernetes CLI plugin from `container k8s` to `container cluster`.

## [0.7.0] - 2026-10-23

### Added

- Apple Container 1.6.0 support, validated against the installed 1.6.0 CLI and daemon.
- `commit_container` creates a local image from a running or stopped container (1.6.0+).
- `run_container` gains `network_aliases` for extra DNS names on the container's network attachment (1.6.0+).
- `d2c commit` now translates to `container commit` instead of being refused.
- Apple Container 1.5.0 support, validated against the installed 1.5.0 CLI and daemon.
- Apple Container 1.4.1 support with patch-aware version detection and upgrade recommendations.
- `clean_container` reclaims unused filesystem space in running containers and named volumes (1.4.1+).
- Explicit `http`/`https` registry schemes for pull, push, run, machine creation, login, and the private-registry prompt.
- Optional loopback Streamable HTTP server transport for local MCP testing; stdio remains the default.
- Repeatable live smoke test covering lifecycle, copying, build, storage reclamation, registries, and d2c.

### Fixed

- `create_network` no longer passes `--mtu`, which `container network create` has never accepted, so every call with `mtu` failed. The `mtu` parameter is removed; set MTU per attachment with `run_container(network="name,mtu=N")`.
- Preserve stdout on failed CLI calls so stopped/unregistered service JSON is available to status tools.
- Correct stopped-service detection and retain the richer 1.4.1 status payload and optional fields.
- Reject unsuccessful CLI version probes and distinguish detection failure from a confirmed missing binary.

### Compatibility

- The minimum CLI policy remains 1.0+; 1.6.0 is now recommended for its upstream security fixes (1.4.1 image loading and Unix sockets; 1.5.0 Kubernetes kubeconfig sanitization, GHSA-44v5-vx46-ghv6; 1.6.0 digest verification on pinned pulls, GHSA-vgrw-36j7-r93w, and build-context symlink containment, GHSA-fqxg-rrf3-358v). `check_environment` recommends upgrading on anything older.
- 1.6.0 moves `container build` and `container builder` into a CLI plugin. Command names, flags, and `builder status --format json` are unchanged, so the build and builder tools need no changes. Multi-worker Kubernetes clusters do not affect this server, which does not wrap the Kubernetes plugin.
- 1.5.0 removes `container k8s start` and adds `k8s create --cni`; this server does not wrap the Kubernetes plugin, so no tools changed. The `--kernel-arg` flag in the upstream reference is not new and remains deliberately unexposed.
- `check_environment.cli_version` now includes major, minor, and patch.
- Registry schemes default to the installed CLI behavior (HTTPS on 1.3+); HTTP requires explicit selection.

## [0.6.0] - 2026-08-18

### Added

- Apple Container 1.2.1/1.2.2 support, validated against the installed 1.2.2
  binary. The minimum supported CLI version remains 1.0.0; the recommended
  1.2 line still covers 1.2.1/1.2.2.
- `run_container` gains `read_only_paths` and `masked_paths` (1.2.1+,
  EXPERIMENTAL upstream), wrapping the repeatable `--read-only-path` /
  `--masked-path` flags. These only *add* to the runtime's default
  read-only/masked path lists — a literal `"NONE"` (case-insensitive), which
  upstream uses to clear the defaults instead, is rejected.
- `build_image` gains `ssh` (1.2.1+), wrapping `--ssh <value>` (e.g.
  `"default"`) to forward the host's SSH agent to a `RUN --mount=type=ssh`
  step during the build. Scoped to the build process only — unrelated to (and
  no more exposed than) `run`'s own `--ssh`, which stays blocked.
- `export_container`'s docstring now notes it works against running
  containers as well as stopped ones (1.2.1+); no code change was needed
  since the tool already just forwards to the CLI.

### Notes

- Apple Container 1.2.1 also shipped a `container k8s` plugin for local
  Kubernetes clusters. It's marked EXPERIMENTAL upstream and isn't bundled
  with the Homebrew install, so it isn't wrapped by this server yet.

## [0.5.0] - 2026-07-29

### Added

- Apple Container 1.2 support, validated against the installed 1.2.0 binary. The
  minimum supported CLI version remains 1.0.0; 1.2 introduced no breaking changes.
- `system_df` tool wrapping `container system df`. Reports per-category disk usage
  (images, containers, volumes) with reclaimable byte counts, so cleanup decisions
  are informed rather than blind. `("system", "df")` added to the `--format json`
  allowlist after verifying the output shape on 1.2.0.
- `system_logs` tool wrapping `container system logs --last <window>`. Reads logs
  from the `container` system services rather than from a single container, for
  diagnosing a daemon that will not start. Always non-streaming (`--follow` would
  block until the subprocess timeout killed it), and `last` is validated against
  `^\d+[mhd]?$` so no extra tokens can be smuggled into the argument list.
- `check_environment` now reports the full `major.minor` version and recommends
  upgrading when the installed CLI predates 1.2. This is an advisory only — the
  hard version gate is unchanged.
- Documentation for the `d2c` Docker translator, which shipped without any. The
  README gains a usage section (dry-run, translated command coverage, unsupported
  commands, global-flag handling); docs/PRD.md gains problem framing and
  requirements DR1–DR4; docs/TDD.md gains a module breakdown and the rationale
  behind the design decisions that are easy to undo by accident — checking
  `UNSUPPORTED` before translating, stopping global-flag scanning at the first
  positional, and defaulting the confirmation prompt to no.

### Fixed

- `d2c` translated `docker rmi` to `container image remove`, which is not a
  subcommand; the CLI spells it `image delete` (alias `rm`) and rejected the call
  with "2 unexpected arguments". The test asserted the broken mapping, so it never
  went red. The MCP server's own `remove_image` tool was always correct.

### Security

- `--kernel-arg` (new in Apple Container 1.2) added to the `args_override`
  blocklist. It appends raw arguments to the guest kernel command line, so a value
  like `init=/bin/sh` subverts the VM before any container process starts. Same
  class as `--kernel`, which was already blocked. It is also not exposed as a tool
  parameter.

### Notes

- The 1.1 → 1.2 CLI delta contains exactly one new user-facing flag, `--kernel-arg`
  on `run` and `create`. Everything else in the release is Swift API work (OCI
  `maskedPaths` / `readonlyPaths`), upstream hardening (XPC container-ID
  validation, kernel archive integrity, no symlink following when copying user
  configuration), and test infrastructure.
- Every existing `--format json` allowlist entry was re-run against the 1.2.0
  binary and still emits parseable JSON. The version-probe regex still matches
  1.2.0's `container CLI version 1.2.0` output.
- The `args_override` blocklist is defense in depth, not the only barrier.
  `args_override` is appended after the image name, and the CLI parses post-image
  tokens as container init-process arguments rather than `run` options — verified
  by observing that `container run <image> --totallyfakeflag` reaches image fetch
  instead of erroring on an unknown option. The blocklist stays because that
  positional behaviour is an undocumented implementation detail. The README and
  docs/TDD.md now say so rather than implying the blocklist is load-bearing.
- `system kernel set` and `system dns create` / `delete` remain unexposed: the
  first is the `--kernel` vector again, the second requires administrator rights.

## [0.4.0] - 2026-07-14

### Added

- Apple Container 1.1 support (validated against the 1.1.0 command reference and
  release notes; the minimum supported CLI version remains 1.0.0 — 1.1 introduced
  no breaking changes).
- Nested virtualization on container machines: `virtualization` parameter on
  create_machine (`--virtualization`) and set_machine (`virtualization=<bool>`).
  Both are version-gated with a clear error when the installed CLI is older
  than 1.1. Requires Apple Silicon M3+, macOS 15+, and a guest kernel built
  with CONFIG_KVM=y.
- CLI version probe now captures (major, minor) so tools can gate on minor
  releases.

### Changed

- copy_to_container / copy_from_container resolve host paths to absolute paths
  (realpath) before invoking `container cp`, sidestepping the 1.0.0 CLI bug with
  relative host paths (fixed upstream in 1.1.0).

### Notes

- The 1.1 kernel override (`machine create --kernel`, `machine set kernel=`) is
  deliberately NOT exposed: loading an arbitrary host path as guest kernel code
  is the same privilege-escalation vector as run's `--kernel`, which remains
  blocklisted. See docs/TDD.md "Security Model".
- `--stop-signal` is still absent from `container run` in the 1.1.0 binary's
  command reference; it remains unexposed.
- The full 1.0 → 1.1 CLI delta was audited via the command-reference diff; the
  machine virtualization/kernel options are the only additions. All other 1.1.0
  changes are behavioral fixes (unix socket mounts in non-root containers,
  cp relative paths, exec empty-argument crash).

## [0.3.0] - 2026-06-09

### Added

- Apple Container 1.0 support; minimum CLI version raised to 1.0.0.
- `container machine` tool suite: create_machine, run_machine, list_machines,
  inspect_machine, set_machine, set_default_machine, machine_logs, stop_machine,
  delete_machine.
- File transfer tools: copy_to_container, copy_from_container (host paths restricted
  to the home directory in both directions).
- `system_property_list` tool (replaces the removed `system property get`/`set`).
- `check_environment` tool and a version warning on `system_version`.
- `--shm-size` option on run_container.
- Cached CLI version probe with a clear error when the binary is missing and a soft
  warning when the major version is below 1.0.

### Changed

- Minimum supported Apple Container CLI is now 1.0.0 (the 1.0 daemon dropped XPC v0
  compatibility, so older clients cannot interoperate).
- Extracted a shared home-directory path-validation helper used by run_container,
  build_image, and the cp tools.

### Notes

- `--stop-signal` was listed in the 1.0 release notes but is not present on
  `container run` in the 1.0.0 binary; it is not exposed.
- Structured (ls/inspect) output shapes were re-validated against 1.0; JSON is still
  passed through to clients unchanged.

## [0.2.0] - 2026-04-28

Apple Container 0.12 support.

### Added

- `system_version` tool wrapping `container system version` (Apple Container 0.12+). Returns CLI and apiserver versions as a JSON array. Works without the daemon, so it can serve as a lightweight environment probe before issuing commands that require the daemon.
- `stats_container` tool wrapping `container stats --no-stream` (Apple Container 0.12+). Returns a one-shot resource-usage snapshot for one or more containers. Always non-streaming to fit the request/response model.
- JSON output allowlist (`cli_wrapper.FORMAT_JSON_COMMANDS`) expanded with `("system", "version")`, `("system", "status")`, `("builder", "status")`, and `("stats",)` — all verified in the 0.12 CLI audit.
- Regression tests for `--cap-drop`, `--kernel` (long and short forms), and `--ssh` blocked from `args_override`.

### Changed

- Minimum required Apple Container CLI version is now **0.12.0**.
- `export_container` documentation no longer references version-specific behavior; the OCI-layout tar export is stable across 0.11 and 0.12.
- `cli_wrapper.FORMAT_JSON_COMMANDS` no longer contains `("builder", "ls")` — that subcommand does NOT exist in 0.12 (`container builder` only has `start`/`status`/`stop`/`delete`). The previous "if supported" hedge resolved to "not supported" and the dead entry was removed.
- Package version bumped from `0.1.0` to `0.2.0`.

### Security

- `--cap-add` and `--cap-drop` (promoted to documented public flags in Apple Container 0.12) are intentionally **not** exposed as tool parameters and remain blocked from `run_container(args_override=…)`. Capability selection meaningfully weakens process isolation; this MCP treats it as advanced configuration that should be applied via the CLI directly when truly needed. See the README's Security Model section.
- Two additional `container run` flags surfaced by the 0.12 CLI audit are now blocked from `args_override`:
  - `--kernel` / `-k`: allows specifying an arbitrary host filesystem path as the guest VM kernel — a privilege-escalation vector.
  - `--ssh`: forwards the host SSH agent socket into the container — a credential-leak vector that any process inside the container could use silently.

### Investigated and deferred

These items appeared in the original 0.12 release notes but, per the CLI audit, are not actually present as documented public surfaces in the installed `container 0.12.0` CLI. They are deferred to a future release once Apple exposes them as first-class flags or subcommands:

- `--journal` for `container volume create`. The 0.12 release notes mention a journal option, but `container volume create --help` shows only `--label`, `--opt`, `-s`, `--debug`. The closest available mechanism is the generic `--opt`, which would require separate verification before being surfaced as a typed parameter.
- `container restart`, `container pause`, `container unpause`, `container rename`, `container events`, `container cp`, `container history`. Each returns `Plugin '<name>' not found` in 0.12.0.

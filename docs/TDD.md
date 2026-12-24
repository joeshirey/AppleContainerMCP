# **Technical Design Document: Apple Container MCP Server**

## **1\. Architecture Overview**

The solution is built as a Python-based MCP server using the FastMCP framework. It communicates with the host macOS system via the container binary using the subprocess module.

The repository also builds a second console script, `d2c`, from the sibling `src/d2c` package. It shares the target CLI but imports nothing from `apple_container_mcp` and has its own execution wrapper; see section 3.D.

### **Components**

1. **MCP Host (e.g., Claude Desktop):** The user interface.  
2. **MCP Server:** The Python process orchestrating tools and logic.  
3. **Apple Container CLI:** The container binary (installed via Apple’s open-source project).  
4. **XPC Interface:** The underlying communication channel between the CLI and the container-apiserver daemon.
5. **`d2c` CLI:** A standalone terminal entry point that translates Docker commands into Apple Container commands. Invoked directly by the user, not by the MCP host.

## **2\. Technical Stack**

* **Language:** Python 3.11+  
* **Framework:** mcp (using FastMCP)  
* **Communication:** Standard I/O (stdio)  
* **Serialization:** JSON (native container output)

## **3\. Tool Implementation Details**

### **A. The Execution Wrapper**

To ensure consistency, all tools use a shared function `_run_container_cmd(args, timeout)` in `cli_wrapper.py`.

**Key behaviours:**

1. **JSON format allowlist:** A set of `(command, subcommand)` tuple prefixes (e.g. `("image", "ls")`, `("network", "ls")`) identifies commands that support `--format json`. The flag is appended automatically when the command matches and `--format` is not already present.

2. **Heuristic timeout selection:** Commands containing tokens in `LONG_RUNNING_COMMANDS = {"pull", "push", "start", "build"}` (checked across *all* args, not just `args[0]`) receive a 300-second timeout. All other commands default to 30 seconds. An explicit `timeout` parameter overrides both heuristics.

3. **Structured error normalisation:** `subprocess.CalledProcessError` is caught and re-raised as `ContainerCLIError(message, exit_code, stderr)`. Connection-refused errors are normalised into a well-known "daemon is not running" message. Timeouts produce `exit_code = -1`.

4. **Structured logging:** Every command execution is logged at `DEBUG` level, failures at `WARNING`, and timeouts at `ERROR` — all routed to `stderr` so they don't interfere with the MCP stdio transport.

```python
def _run_container_cmd(args: List[str], timeout: Optional[int] = None) -> Any:
    full_cmd = ["container"] + args

    FORMAT_JSON_COMMANDS = {
        ("ls",), ("image", "ls"), ("network", "ls"),
        ("volume", "ls"),
        # Added in Apple Container 0.12 support update:
        ("system", "version"), ("system", "status"),
        ("builder", "status"), ("stats",),
        # Note: ("builder", "ls") was removed — that subcommand
        # does not exist in 0.12 (audit-verified).
    }
    leading = tuple(args)
    matches_allowlist = any(leading[:len(prefix)] == prefix for prefix in FORMAT_JSON_COMMANDS)
    if "--format" not in full_cmd and matches_allowlist:
        full_cmd.extend(["--format", "json"])

    if timeout is None:
        timeout = (LONG_RUNNING_TIMEOUT_SECONDS
                   if any(a in LONG_RUNNING_COMMANDS for a in args)
                   else DEFAULT_TIMEOUT_SECONDS)

    logger.debug("Executing: %s (timeout=%ss)", " ".join(full_cmd), timeout)

    try:
        process = subprocess.run(full_cmd, capture_output=True, text=True, check=True, timeout=timeout)
        stdout = process.stdout.strip()
        if not stdout:
            return {}
        try:
            return json.loads(stdout)
        except json.JSONDecodeError:
            if matches_allowlist or args[0] == "inspect":
                return {"raw_output": stdout, "error": "Failed to parse JSON output"}
            return {"raw_output": stdout}
    except subprocess.TimeoutExpired as e:
        logger.error("Command timed out after %ss: %s", timeout, " ".join(full_cmd))
        raise ContainerCLIError(f"Command timed out after {timeout}s: ...", -1, "...")
    except subprocess.CalledProcessError as e:
        logger.warning("Command failed (exit %d): %s", e.returncode, " ".join(full_cmd))
        stderr_msg = e.stderr.strip().lower()
        if "connection refused" in stderr_msg or "cannot connect" in stderr_msg:
            raise ContainerCLIError("The container-apiserver daemon is not running. ...", ...)
        raise ContainerCLIError(f"Command failed with exit code {e.returncode}", ...)
```

### **B. Tool Mapping Strategy**

| MCP Tool Name | CLI Command Equivalent | Logic Notes |
| :---- | :---- | :---- |
| list_containers | container ls -a [--label ...] | Parse JSON array, return count and names. Supports `labels` (`--label` / `-l`, `key` or `key=value`, logical AND, 1.8.0+ version-gated). Hides `cluster` nodes even with `-a`/`--all` on 1.7.1+. |
| run_container | container run ... | Map memory, cpus, ports, env, volumes, and init_image arguments to flags. Also `--read-only-path` / `--masked-path` (1.2.1+, additive-only — see 1.2.1 audit note below). `network_aliases` appends `,alias=` options to `--network` (1.6.0+). Warns against rw mounts for untrusted containers (1.8.0+). |
| exec_in_container | container exec ... | Run commands inside running containers. |
| export_container | container export -o [file] [id] | Export container filesystem as an OCI-layout tar archive. Works on running containers as of 1.2.1; atomic output via `rename(2)` on 1.8.0+. |
| commit_container | container commit [id] [reference] | Create a local image from a running or stopped container (1.6.0+, version-gated). |
| build_image | container build ... | Build images asynchronously. Supports `--secret` and `--ssh` (1.2.1+, build-scoped agent forwarding). |
| check_build_status | N/A | Poll in-memory build status. |
| tag_image | container image tag | Tag local images. |
| push_image | container image push | Push images to registries. |
| registry_login | container registry login | Authenticates with a registry via stdin. |
| create_network | container network create | Supports `--subnet`. The CLI has no `--mtu`; MTU is per attachment via `run_container(network="name,mtu=N")`. |
| create_volume | container volume create | Supports `-s` (size). Ordered `ext4` journaling by default on 1.8.0+ (`journal=none` opt-out, 512 GiB sparse default cap, size range validation). |
| list_images | container image ls | Parse JSON array; on 1.8.0+, CLI warns on unreadable images while exiting 0. |
| get_logs | container logs -n [limit] [id] | Use native `-n` flag instead of `--tail`. |
| system_status | container system status | Check if daemon is active. |
| builder_start | container builder start | Start image builder. Deliberately never passes `--debug` (1.8.0+ opt-in debug default `false`; unauthenticated `:10000`/`:10001` endpoints intentionally unexposed). |
| builder_status | container builder status | Check if image builder is active. |
| prune_* | container * prune | Clean up unused resources (containers, images, networks, volumes). |
| system_version | container system version | Returns CLI/apiserver versions as JSON. Works without the daemon. (Apple Container 0.12+) |
| stats_container | container stats --no-stream [containers...] | One-shot resource-usage snapshot (`StatsReport` JSON, including additive `cpuUtilization` on 1.7.1+). Always non-streaming. (Apple Container 0.12+) |
| system_property_list | container system property list | List system property values (TOML config). Replaces removed `system property get`/`set`. `~/.config/container/config.toml` supports `[dns]` defaults (1.7.1+) and `[build] debug = false` default (1.8.0+). (Apple Container 1.0+) |
| system_df | container system df | Disk usage for images, containers, and volumes, with reclaimable byte counts. JSON-formatted. |
| system_logs | container system logs --last [window] | Logs from the `container` system services, not from one container. Never passes `--follow`; `last` is validated against `^\d+[mhd]?$`. |
| check_environment | N/A (probes `container --version`) | Report whether the CLI is installed, meets the 1.0+ minimum, and whether an upgrade to the 1.8.0 recommended release is suggested. Works without the daemon. |
| copy_to_container | container cp [source] [id]:[dest] | Copy host→container. Host `source` restricted to home directory. |
| copy_from_container | container cp [id]:[source] [dest] | Copy container→host. Host `dest` restricted to home directory. |
| create_machine | container machine create [image] | Create/boot a persistent Linux machine. Maps cpus, memory, home-mount; `virtualization` maps to `--virtualization` (Apple Container 1.1+, version-gated). (Apple Container 1.0+) |
| run_machine | container machine run ... | Run a command in a machine (booting if needed); default machine if name omitted. (Apple Container 1.0+) |
| list_machines | container machine ls | Parse JSON array, return count and machines. (Apple Container 1.0+) |
| inspect_machine | container machine inspect [name] | Detailed machine info (default machine if name omitted). (Apple Container 1.0+) |
| set_machine | container machine set ... | Update machine config (cpus/memory/home-mount, and `virtualization=<bool>` on 1.1+, version-gated); effective after restart. (Apple Container 1.0+) |
| set_default_machine | container machine set-default [name] | Set the default machine. (Apple Container 1.0+) |
| machine_logs | container machine logs [name] | Fetch machine logs; `--boot` for boot log, `-n` to cap lines. (Apple Container 1.0+) |
| stop_machine | container machine stop [name] | Stop a running machine (default machine if name omitted). (Apple Container 1.0+) |
| delete_machine | container machine delete [name] | Delete a machine (irreversible, destructive). (Apple Container 1.0+) |

### **C. Prompts (Guided Workflows)**

The server implements several `mcp.prompt` handlers to guide users through complex tasks:
- `troubleshoot_container`: Steps to debug a failing container.
- `build_and_run_workflow`: Full lifecycle from local code to running container.
- `cleanup_environment`: Guided cleanup of unused resources.
- `setup_private_registry`: Authentication and image movement for private registries.

### **D. The `d2c` Translator**

`src/d2c` is deliberately separate from the MCP server: no shared imports, no FastMCP dependency, and its own subprocess call. The MCP server's wrapper captures and parses output for an LLM; `d2c` streams straight to the terminal because a human is reading it. Merging them would force one of the two to compromise.

The package is four small modules, each holding one concern:

| Module | Responsibility |
| :---- | :---- |
| `registry.py` | `COMMANDS`, a `dict[str, CommandTranslation]` mapping a Docker command to its `container` argument list plus an optional explanatory note. `translate()` strips the management namespace (`docker container run` → look up `run`) and appends the remaining args verbatim. |
| `unsupported.py` | `UNSUPPORTED`, a `dict[str, UnsupportedCommand]` of commands with no Apple Container counterpart, each carrying a hint naming the alternative (for `plugin`, distinguishing Docker-style plugin management from Apple Container's bundled `build`, `builder`, and `cluster` CLI plugins). |
| `global_flags.py` | `strip_global_flags()` separates Docker global flags from command args; `GLOBAL_FLAGS` are warned about and `TRANSLATABLE_GLOBAL_FLAGS` are rewritten. |
| `executor.py` | `dry_run()` prints the translation; `execute()` runs it and returns the child's exit code. |

`cli.py` sequences these: extract `--dry-run`, strip global flags and prompt on the unsupported ones, check `UNSUPPORTED` before `COMMANDS` so a dropped command gets its hint rather than an "unknown command" error, translate, splice in any translated global flags after the `container` token, then either print or execute.

Design decisions worth preserving:

* **Unsupported is checked before translate.** Reversing the order would turn a `docker compose` invocation into a bare `unknown command` message and lose the hint that makes the tool useful.
* **`strip_global_flags` stops at the first positional argument.** Docker global flags are only valid before the subcommand, and short flags like `-c` and `-l` are common inside subcommand args. Scanning the whole list would corrupt `d2c exec mycontainer bash -c "echo hi"`.
* **`prompt_continue` returns `False` on `EOFError` and `KeyboardInterrupt`, and defaults to no.** A script with closed stdin must halt rather than proceed against settings the user did not intend.
* **Exit code passthrough.** `execute()` returns the child's return code and `cli.py` calls `sys.exit()` with it, so `d2c` is transparent to shell conditionals and CI.
* **`CommandTranslation.flag_map` is currently unused.** It exists for future flag renames. Today flags pass through unchanged, which means a Docker flag with no Apple Container counterpart is rejected by the `container` binary, not by `d2c`. That is an accepted limitation, not an oversight.
* **Mappings are verified against the installed binary.** `rmi` originally pointed at `container image remove`, which does not exist — the CLI spells it `image delete` (alias `rm`) — and the unit test asserted the broken string, so it never failed. Fixed in 0.5.0. When adding or changing a mapping, run the target subcommand's `--help` rather than trusting the Docker name.

## **4\. Error Handling & Edge Cases**

1. **Daemon Not Running & Plugin Unavailability:** If a command fails with "connection refused", "cannot connect to the container daemon", or "plugins are unavailable", `_run_container_cmd` normalises the error into a well-known `ContainerCLIError` message indicating that the daemon or CLI plugins are unavailable and guiding the user to run `container system start`. `check_apiserver_status` catches daemon connection failures directly and returns `{"status": "stopped"}`.  
2. **Long-Running Builds:** `container build` blocks the process.  
   * *Solution:* `build_image` launches `_run_build_thread` in a daemon thread. The tool returns a `build_id` immediately for polling via `check_build_status`.  
   * *State Management:* An in-memory `active_builds` dict guarded by `threading.Lock()` tracks progress. Completed/failed builds are evicted after `BUILD_TTL_SECONDS` (1 hour) to prevent memory leaks.  
   * *Timeout:* `"build"` is included in `LONG_RUNNING_COMMANDS` so it receives the 300-second extended timeout by default.  
3. **Timeouts:** `pull`, `push`, `start`, and `build` commands receive a 300-second timeout. All other commands default to 30 seconds. Timeouts raise `ContainerCLIError` with `exit_code = -1`.  
4. **Large Log Files:** Avoid sending MBs of text back to the LLM.  
   * *Solution:* `get_logs` uses a `limit` parameter (default 100 lines) passed to the CLI via `-n`.  
5. **Standardised Response Shape:** Every tool returns `{"status": "ok/error", ...}`. Exceptions are caught and returned as structured dicts rather than propagated to the MCP host.

## **5\. Security Model**

* **Local Execution:** The MCP server only accepts requests from the local MCP Host.  
* **Path Validation:** `build_image` validates that `context_path` is within the user's home directory using `os.path.realpath` with a trailing `os.sep` check to prevent prefix-match bypasses (e.g. `/Users/joe` vs `/Users/joey`). The same guard (extracted into a shared `_validate_home_path` helper) is applied to `env_file` in `run_container` and to the HOST path of the cp tools: `copy_to_container`'s `source` and `copy_from_container`'s `dest` are both restricted to the home directory.  
* **Argument Sanitization:** `subprocess.run` is called with a list of arguments (never `shell=True`) to prevent shell injection. `run_container`'s `args_override` parameter is validated against a blocklist of dangerous flags to prevent privilege escalation, capability grants, and credential exposure via LLM prompt injection. The current blocklist: `--privileged`, `--cap-add`, `--cap-drop`, `--security-opt`, `--device`, `--pid`, `--ipc`, `--userns`, `--cgroupns`, `--no-new-privileges`, `--kernel` / `-k`, `--kernel-arg`, `--ssh`. Note that the blocklist is defense in depth: `args_override` is appended after the image name, and the CLI parses post-image tokens as container init-process arguments rather than `run` options, so a leaked flag reaches the guest as a command argument. That positional behaviour is an undocumented implementation detail, so the blocklist stays.
* **Capabilities and 0.12 audit additions:** Apple Container 0.12 promoted `--cap-add` / `--cap-drop` to documented public flags. This MCP deliberately keeps them in the blocklist and does NOT expose them as tool parameters. The 0.12 CLI audit also surfaced `--kernel` / `-k` (arbitrary host kernel-image path injection) and `--ssh` (host SSH-agent socket forwarding); both have been added to the blocklist for the same reasons.  
* **1.1 audit — machine kernel override:** Apple Container 1.1 added `machine create --kernel <path>` and `machine set kernel=<path>`, which load an arbitrary host filesystem path as guest kernel code — the same privilege-escalation vector as run's `--kernel`. The machine tools build CLI arguments from typed parameters only, so no blocklist entry is needed; the kernel override is deliberately NOT exposed as a tool parameter. Nested virtualization (`--virtualization` / `virtualization=<bool>`) IS exposed: it grants the guest VM capabilities but no access to host resources. The 1.1 CLI audit found no other new flags (the 1.0 → 1.1 command-reference delta is limited to these machine options).  
* **1.2 audit — kernel boot arguments:** Apple Container 1.2 added `--kernel-arg <arg>` to `run` and `create`, which appends raw arguments to the guest kernel command line. A value such as `init=/bin/sh` replaces the guest init before any container process runs, so this is the same class as `--kernel` and is blocklisted and unexposed. The 1.1 → 1.2 delta contains no other new CLI flags; the rest of the release is Swift API work (OCI `maskedPaths` / `readonlyPaths`), upstream security fixes, and test infrastructure. The existing `--format json` allowlist was re-verified against the 1.2.0 binary and `("system", "df")` was added.
* **1.2.1 audit — read-only/masked paths, build SSH forwarding, k8s plugin:** 1.2.1 turned the 1.2.0 `maskedPaths`/`readonlyPaths` Swift API groundwork into CLI-facing flags: `--read-only-path` and `--masked-path` on `run`/`create` (EXPERIMENTAL upstream). Both are repeatable and *additive* by default — they extend the runtime's default protected-path lists rather than replace them — so `run_container` exposes them directly as `read_only_paths`/`masked_paths`. The CLI also accepts a `NONE` sentinel there that clears the defaults instead of adding to them, which weakens the guest's isolation the same way `--cap-add`/`--cap-drop` do; `run_container` rejects that literal value (case-insensitive) and only supports the additive form. Separately, 1.2.1 added `--ssh <value>` to `build` (forwards the host SSH agent to a `RUN --mount=type=ssh` step, build-scoped only) — this is exposed as `build_image`'s `ssh` parameter and is unrelated to `run`'s own `--ssh`, which remains blocklisted (it forwards the agent for the container's whole running lifetime, a materially larger exposure window). 1.2.1 also shipped an EXPERIMENTAL `container k8s` plugin (local Kubernetes clusters: create/list/delete/start/load-image/write-config) and 1.2.2 fixed a bug preventing it from loading when installed via the release package; it is not bundled with the Homebrew formula on the machine this was validated on and is not wrapped by this server. Validated against the installed 1.2.2 binary.
* **1.6.0 audit — commit, network aliases, plugin architecture:** Apple Container 1.6.0 introduced `container commit` and `--network` `alias=` options, while moving build/builder into CLI plugins. Security fixes addressed OCI digest verification and build-context symlink traversal.
* **1.6.1 audit — signal passing, cluster plugin rename, OCI introspection, plugin error normalization:** Apple Container 1.6.1 improves signal forwarding to container processes, auto-infers platform and runtime from OCI image metadata, and renames the experimental `container k8s` plugin to `container cluster` (with cluster concurrency fixes). `cli_wrapper.py` normalizes "Plugins are unavailable" CLI errors when `container system start` has not been run. The recommended CLI version is updated to 1.6.1.
* **1.7.1 audit — stats `cpuUtilization`, cluster lifecycle boundary, `[dns]` `config.toml` defaults, storage/BuildKit/runtime updates, `d2c` plugin hint:** Apple Container 1.7.1 adds an additive `cpuUtilization` core-fraction float to `container stats` (`StatsReport`, where `1.0` equals one full core and the field is omitted when the second sample fails; passed through unchanged by `stats_container`), hides `cluster` nodes from `container list` even with `--all` while making `start`, `stop`, `kill`, and `delete` report named cluster nodes as not found (`inspect`, `logs`, `exec`, `stats`, and `clean` continue to work on named cluster nodes; documented across `list_containers`, `start_container`, `stop_container`, and `remove_container`), and supports `[dns]` defaults (`dns`, `dns-search`, `dns-option`, `dns-domain`) in `~/.config/container/config.toml` (documented on `system_property_list`). Upstream 1.7.1 also excludes container data volumes from Time Machine snapshots, fixes BuildKit `:authority` gRPC header and build-context regressions, and upgrades the guest/runtime stack to Kata kernel `4.3.1` and Containerization `0.54.0`. In `d2c`, `UNSUPPORTED["plugin"]` clarifies that Docker-style `docker plugin` management has no equivalent because bundled CLI plugins (`build`, `builder`, `cluster`) are discovered automatically when `container system start` is running. `RECOMMENDED_CLI_VERSION` is updated to `(1, 7, 1)` (validated against the installed 1.7.1 CLI).
* **1.8.0 audit — label filtering, ordered `ext4` volume journaling, opt-in builder debug, atomic export, trimming, and security hardening:** Apple Container 1.8.0 (minimum `1.0+`, macOS 26 or later on Apple Silicon, App Sandbox clients unsupported) adds repeatable `--label` / `-l` filtering (`key` or `key=value`, logical AND) to `container list` (exposed via version-gated `list_containers(labels=...)`), enables ordered `ext4` journaling by default on named volumes (`journal=none` opt-out, 512 GiB sparse default cap, size range validation), makes builder debug opt-in (`--debug` / `[build] debug = true`, default `false`) because debug mode exposes unauthenticated pprof (`:10000`) and BuildKit (`:10001`) endpoints (`builder_start` deliberately never passes `--debug` and exposes no `debug` parameter), makes `container export -o` atomic via `rename(2)`, adds periodic background rootfs and rw-volume trimming alongside on-demand `clean_container`, makes `image ls` warn on unreadable images while exiting 0, protects infrastructure images during `image load`, warns against read-write mounts for untrusted containers, adds failed network creation cleanup, fixes the port 1 range check and memory size validation, resolves 8 GHSAs (including `GHSA-pqjf-4j8f-r7vr`, `GHSA-qc5q-w8wf-cxr2`, and `GHSA-wjrx-pwwp-2xw3`), and upgrades to Containerization `0.60.1`. `RECOMMENDED_CLI_VERSION` is updated to `(1, 8, 0)` (validated against the installed 1.8.0 CLI).
* **Credential Handling:** `registry_login` passes the password via `stdin` to avoid exposing it in process arguments.

## **6\. Deployment Plan**

1. **Pre-requisites:** Python 3.11+, `uv` (`brew install uv`), and the Apple `container` CLI 1.0+ (`brew install container`; 1.8.0 recommended, Apple Silicon and macOS 26 or later recommended; App Sandbox clients are unsupported).  
2. **Installation:** Run directly via `uvx` (no clone required) or install from a local clone using `uv sync --dev`. The wheel exposes two console scripts: `apple-container-mcp` (the MCP server) and `d2c` (the Docker translator). Both are declared under `[project.scripts]` and both package directories are listed in `[tool.hatch.build.targets.wheel]`; adding a third package means updating that list too.
3. **Configuration:** `d2c` needs no configuration — it is invoked directly (`uvx --from git+… d2c ps -a`, or `d2c` from a synced clone). The MCP server must be added to your client's configuration. Example for Claude Desktop (`~/Library/Application Support/Claude/claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "apple-container-mcp": {
      "command": "/usr/bin/env",
      "args": [
        "FASTMCP_SHOW_SERVER_BANNER=false",
        "uvx",
        "--from",
        "git+https://github.com/joeshirey/AppleContainerMCP.git",
        "apple-container-mcp"
      ]
    }
  }
}
```

See the README for configuration snippets for Cursor, Gemini CLI, VSCode/Cline, and Antigravity.

## **7\. Future Considerations**

* **Streamed Logs:** Support for MCP resources to provide real-time log updates.  
* **Virtualization Framework Integration:** Direct inspection of the Virtualization.framework state if the CLI is insufficient.
* **`d2c` flag translation:** `CommandTranslation.flag_map` is wired up but empty. Populating it would let `d2c` rewrite or reject Docker flags that Apple Container spells differently, instead of deferring the failure to the `container` binary.

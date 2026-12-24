# Apple Container MCP Server

The **Apple Container MCP Server** is a bridge between the Model Context Protocol (MCP) and Apple's open-source `container` CLI. It enables developers to manage lightweight macOS-native containers seamlessly using natural language via LLM interfaces (like Claude, Cursor, Antigravity, and VSCode).

By acting as an MCP Server, this tool abstracts away the complexity of specific CLI flags, networking mounts, and system-level configurations, letting the LLM inspect, analyze, and automatically run macOS container workflows on your behalf.

The package installs two commands. `apple-container-mcp` is the MCP server described above. `d2c` is a standalone Docker-to-Apple-Container command translator for the terminal, with no LLM involved. See [`d2c` — Docker Command Translator](#-d2c--docker-command-translator) below.

---

## 🚀 Prerequisites

1. **Python 3.11+** installed on your machine.
2. **`uv` Package Manager**: Used for fast environment setup and execution.

   ```bash
   brew install uv
   ```

3. **Apple Container CLI**: **Requires container CLI 1.0+; 1.8.0 is recommended and locally tested.** Use Apple Silicon with macOS 26 or later (App Sandbox clients are unsupported). Version 1.8.0 adds label filtering on `container list` (`--label` / `-l`, `key` or `key=value`, logical AND), enables ordered `ext4` journaling by default on named volumes (`journal=none` opt-out, 512 GiB sparse default cap, size range validation), makes builder debug mode opt-in (`--debug` / `[build] debug = true`, default `false` so unauthenticated `:10000` / `:10001` endpoints are off unless explicitly enabled), makes `container export -o` atomic via `rename(2)`, adds periodic background rootfs/rw-volume trimming, warns on unreadable images in `image ls` while exiting 0, protects infrastructure images in `image load`, warns on read-write mounts for untrusted containers, adds failed network creation cleanup, fixes the port 1 range check and memory size validation, addresses 8 GHSAs (including `GHSA-pqjf-4j8f-r7vr`, `GHSA-qc5q-w8wf-cxr2`, and `GHSA-wjrx-pwwp-2xw3`), and ships Containerization `0.60.1`. `check_environment` reports the full patch version and recommends upgrading older installations. Tool-specific version requirements: `clean_container` requires 1.4.1+, `commit_container` and `run_container(network_aliases=...)` require 1.6.0+, and `list_containers(labels=...)` requires 1.8.0+. Install via Homebrew, then start the system service:

   ```bash
   brew install container
   container system start
   ```

---

## 📥 Installation & Setup

You have two options for installing and running the Apple Container MCP server: using `uvx` to run it directly from GitHub (recommended), or cloning the repository to run it locally.

Both methods require adding the server to your preferred MCP Client's configuration file.

### Option A: Direct Execution via `uvx` (Recommended)

This approach does not require cloning the repository. `uvx` will automatically fetch, sandbox, and run the latest version of the server. Ensure you have `uv` installed (`brew install uv`).

### Option B: Clone & Local Environment

Use this approach if you want to inspect or modify the code locally.

```bash
git clone https://github.com/joeshirey/AppleContainerMCP.git
cd AppleContainerMCP
```

*Note: For Option B, you must replace `/path/to/uv` with your actual `uv` path (e.g. `/opt/homebrew/bin/uv`) and `/absolute/path/to/AppleContainerMCP` with the directory you cloned into.*

---

### Configuration by Tool

Below are the specific instructions for adding the MCP server to major LLM tools. Use either the **Option A** or **Option B** snippet.

#### 1. Antigravity (Google)

*(For full details, see the [AntiGravity MCP install and configuration docs](https://goto.google.com/antigravity-mcp) or internal Google documentation).*

Open your global MCP settings file (typically `~/.gemini/settings.json`) and add:

**Option A (`uvx`):**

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

**Option B (Clone):**

```json
{
  "mcpServers": {
    "apple-container-mcp": {
      "command": "/usr/bin/env",
      "args": [
        "FASTMCP_SHOW_SERVER_BANNER=false",
        "/path/to/uv",
        "--directory",
        "/absolute/path/to/AppleContainerMCP",
        "run",
        "--quiet",
        "apple-container-mcp"
      ]
    }
  }
}
```

#### 2. Cursor

*(See the [Cursor MCP Documentation](https://docs.cursor.com/advanced/models-context-protocol) for more info).*

1. Open Cursor Settings -> Features -> MCP
2. Click **+ Add New MCP Server**
3. Choose **command** type.
4. **Name**: `apple-container`
5. **Command**:
   - **Option A (`uvx`)**: `/usr/bin/env FASTMCP_SHOW_SERVER_BANNER=false uvx --from git+https://github.com/joeshirey/AppleContainerMCP.git apple-container-mcp`
   - **Option B (Clone)**: `/usr/bin/env FASTMCP_SHOW_SERVER_BANNER=false /path/to/uv run --directory /absolute/path/to/AppleContainerMCP --quiet apple-container-mcp`

#### 3. Claude Desktop

*(See the [Official MCP Quickstart](https://modelcontextprotocol.io/quickstart/user) for full setup instructions).*

Open the Claude Desktop configuration file (`~/Library/Application Support/Claude/claude_desktop_config.json`) and add:

**Option A (`uvx`):**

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

**Option B (Clone):**

```json
{
  "mcpServers": {
    "apple-container-mcp": {
      "command": "/usr/bin/env",
      "args": [
        "FASTMCP_SHOW_SERVER_BANNER=false",
        "/path/to/uv",
        "--directory",
        "/absolute/path/to/AppleContainerMCP",
        "run",
        "--quiet",
        "apple-container-mcp"
      ]
    }
  }
}
```

*(Restart Claude Desktop after updating).*

#### 4. VSCode (via Cline / RooCode)

*(See the [Cline MCP Documentation](https://github.com/cline/cline) for more details).*

Open the extension MCP settings file (e.g., `~/.vscode/globalStorage/saoudrizwan.claude-dev/settings/cline_mcp_settings.json`) and add:

**Option A (`uvx`):**

```json
{
  "mcpServers": {
    "apple-container": {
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

**Option B (Clone):**

```json
{
  "mcpServers": {
    "apple-container": {
      "command": "/usr/bin/env",
      "args": [
        "FASTMCP_SHOW_SERVER_BANNER=false",
        "/path/to/uv",
        "--directory",
        "/absolute/path/to/AppleContainerMCP",
        "run",
        "--quiet",
        "apple-container-mcp"
      ]
    }
  }
}
```

#### 5. Gemini CLI

*(See the [Gemini CLI Documentation](https://github.com/google/gemini-cli) for setup details).*

Open your Gemini CLI settings file (typically `~/.gemini/settings.json`) and add:

**Option A (`uvx`):**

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

**Option B (Clone):**

```json
{
  "mcpServers": {
    "apple-container-mcp": {
      "command": "/usr/bin/env",
      "args": [
        "FASTMCP_SHOW_SERVER_BANNER=false",
        "/path/to/uv",
        "--directory",
        "/absolute/path/to/AppleContainerMCP",
        "run",
        "--quiet",
        "apple-container-mcp"
      ]
    }
  }
}
```

---

## Local testing

Run the working checkout with the default MCP stdio transport:

```bash
uv run apple-container-mcp
```

For an MCP client that supports Streamable HTTP:

```bash
uv run apple-container-mcp --transport streamable-http --port 8765
```

Connect the client to `http://127.0.0.1:8765/mcp`. The server binds to loopback only;
this URL is an MCP endpoint, not a browser UI. Start with `check_environment`,
`system_status`, and `list_containers`. Stdio remains the default for existing
client configurations.

For repeatable live validation, with the container service already running:

```bash
uv run python scripts/smoke_test.py
```

Use `--registry` to include HTTP push/pull through a temporary local registry;
this requires working host-to-container networking.

The smoke test creates uniquely named containers, images, a network, and volumes,
then removes those test resources. It pulls Alpine (and Registry when `--registry` is selected) and starts the
builder, leaving those shared runtime dependencies available afterward. It
never prunes resources or stops the system service.

### Registry transport and system status on 1.4.1

`pull_image`, `push_image`, `run_container`, `create_machine`, and `registry_login` accept optional
`scheme="http"` or `scheme="https"`. Omission uses the installed CLI's default:
HTTPS on 1.3+. For a deliberately configured local HTTP registry, pass
`scheme="http"` explicitly to each operation. HTTPS failures never trigger an
automatic HTTP retry. The `setup_private_registry` prompt accepts the same option.

`system_status` preserves the existing outer response and returns the richer
upstream payload under `system_status`, including client/server, host, paths,
and optional resource counts. Missing counts are not synthesized. On stopped
services it returns `status="error"` with the upstream status payload;
`check_apiserver_status` returns `status="stopped"` for both `unregistered` and
`not running`. `check_environment.cli_version` now includes the patch number.

`clean_container(container_id)` reclaims unused filesystem space in an already
running container. It does not remove containers or replace prune operations.

### Commit and DNS aliases on 1.6.0

`commit_container(container_id, reference)` saves a running or stopped
container's filesystem as a local image. The image records the container's
process as its entrypoint and command, so pass `entrypoint` (and
`args_override`) to `run_container` to run something else from it.

`run_container(network_aliases=[...])` gives a container extra DNS names on its
network (`default` when `network` is unset). Exact aliases need two labels
(`api.test`). A leading-dot alias (`.api.test`) matches every name below it and
must sit below the container's hostname or one of its exact aliases. Aliases
resolve only under a DNS domain registered with `sudo container system dns create`.
Other per-attachment options such as MTU go directly in `network`, for example
`network="app-net,mtu=1400"`; `container network create` has no MTU flag.

### Stats, cluster lifecycle, and DNS defaults on 1.7.1

`stats_container` returns each container's `StatsReport` payload unchanged,
including the additive `cpuUtilization` field added in 1.7.1 (`1.0` equals one
full core; omitted when the second sample fails).

`list_containers` (`container list`, including `-a` / `--all`) no longer lists
`cluster` nodes on 1.7.1+, and `start_container`, `stop_container` (`stop` and
`kill`), and `remove_container` (`delete`) report named cluster nodes as not
found. `inspect_container`, `get_logs`, `exec_in_container`, `stats_container`,
and `clean_container` still work on named cluster nodes; manage cluster
lifecycles directly with the `container cluster` CLI plugin.

`~/.config/container/config.toml` supports a `[dns]` table (`dns`,
`dns-search`, `dns-option`, `dns-domain`) for default container DNS settings,
complementing `system_property_list`. Upstream 1.7.1 also excludes container
data volumes from Time Machine snapshots, fixes BuildKit `:authority` gRPC
header and build-context regressions, and updates the runtime stack to Kata
kernel `4.3.1` and Containerization `0.54.0`.

### Label filtering, volume journaling, and opt-in builder debug on 1.8.0

`list_containers(labels=[...])` (1.8.0+) passes repeatable `--label` (`-l`)
filters to `container ls` (supporting `key` presence and `key=value` exact
match combined with logical AND; version-gated on 1.8.0+ with validation
rejecting empty or leading-dash specs).

`create_volume` creates named volumes using Apple Container 1.8.0+'s default
ordered `ext4` journaling (`journal=none` opts out on the CLI), sparse up to a
512 GiB default cap unless `size` (`-s`) is set, with size range validation on
volume and journal sizes.

`builder_start` intentionally keeps builder debug mode disabled: Apple
Container 1.8.0+ makes builder debug opt-in (`--debug` or `[build] debug = true`
in `~/.config/container/config.toml`, default `false`) because debug mode
exposes unauthenticated pprof (`:10000`) and BuildKit (`:10001`) endpoints.
These endpoints remain intentionally unexposed in MCP.

Additional 1.8.0 runtime, storage, and security updates:
- `export_container` benefits from atomic `container export -o` output writes via `rename(2)`.
- Periodic background rootfs and rw-volume trimming runs automatically while `clean_container` stays available for on-demand reclamation.
- `list_images` (`image ls`) warns on unreadable images while exiting `0`; `image load` protects infrastructure images from being overwritten.
- `run_container` advises against read-write bind mounts with untrusted containers (prefer `:ro`).
- Upstream fixes include failed network creation cleanup, a port 1 range fix, memory size validation, 8 GHSAs (including `GHSA-pqjf-4j8f-r7vr`, `GHSA-qc5q-w8wf-cxr2`, and `GHSA-wjrx-pwwp-2xw3`), and Containerization `0.60.1`. App Sandbox clients remain unsupported.

---

## 💬 10 Natural Language Prompt Examples

Once the MCP server is configured in your LLM client, you can use natural language to manage your Mac containers instead of typing commands manually. Try prompts like these:

1. **"Can you check if my Apple container system service is currently running?"**
2. **"List all of the images I currently have downloaded locally."**
3. **"Run a new detached Debian container with 2 CPUs and 4GB of memory."**
4. **"What containers are currently running on my machine?"**
5. **"Please pull the latest `nginx` image for me."**
6. **"Start an Ubuntu container named 'web-test', expose port 8080:80, and set the ENV variable FOO=bar."**
7. **"Stop the container with ID `abc12345` safely. If it hangs, force kill it."**
8. **"Can you fetch the last 50 lines of logs from my 'web-test' container?"**
9. **"I need to build an image from the Dockerfile in my current directory and tag it as 'my-app:v1'."**
10. **"Clean up my environment by removing all stopped containers."**

---

## 🛠 Active Capabilities

### Tools Exposed

- **System**: `check_apiserver_status`, `start_system`, `stop_system`, `system_status`, `system_version`, `system_property_list`, `system_df`, `system_logs`, `check_environment`
- **Containers**: `run_container` (supports `--init-image`, rosetta, platform, labels, `shm_size`, and more), `list_containers` (supports `labels` filtering on 1.8.0+), `start_container`, `stop_container`, `remove_container`, `export_container`, `commit_container` (1.6.0+), `inspect_container`, `exec_in_container`, `get_logs`, `prune_containers`, `stats_container`, `clean_container` (1.4.1+, reclaims filesystem space in a running container and its named volumes)
- **Files**: `copy_to_container`, `copy_from_container`
- **Machines**: `create_machine` (supports nested virtualization on container 1.1+), `run_machine`, `list_machines`, `inspect_machine`, `set_machine`, `set_default_machine`, `machine_logs`, `stop_machine`, `delete_machine`
- **Images**: `list_images`, `pull_image`, `build_image`, `check_build_status`, `list_builds`, `tag_image`, `push_image`, `inspect_image`, `remove_image`, `prune_images`
- **Networks**: `create_network`, `remove_network`, `list_networks`, `inspect_network`, `prune_networks`
- **Volumes**: `create_volume`, `remove_volume`, `list_volumes`, `inspect_volume`, `prune_volumes`
- **Registry**: `registry_login`, `registry_logout`
- **Builder**: `builder_start`, `builder_stop`, `builder_status`

### Prompts Exposed

- **`troubleshoot_container`**: Guided workflow to inspect and debug a failing container.
- **`build_and_run_workflow`**: Step-by-step guide to build an image from a local project and run it.
- **`cleanup_environment`**: Safely review and prune stopped containers, unused images, volumes, and networks.
- **`setup_private_registry`**: Walk through authenticating with a private container registry.

### Resources Exposed

- **System Status**: `apple-container://system/status`

---

## 🔁 `d2c` — Docker Command Translator

This package also installs a second, standalone command: `d2c`. It takes a Docker CLI invocation and runs the Apple Container equivalent, so muscle memory and existing shell scripts keep working without a rewrite. It has nothing to do with MCP and needs no LLM client — it is a plain terminal tool.

### Usage

```bash
d2c [--dry-run] <docker-command> [args...]
```

If you installed via `uvx`, run it the same way you run the server:

```bash
uvx --from git+https://github.com/joeshirey/AppleContainerMCP.git d2c ps -a
```

From a local clone, `uv sync` puts `d2c` on your path inside the virtualenv. Many people alias it (`alias docker=d2c`) once they trust the translations.

### See the translation before running it

`--dry-run` prints what would run and exits without touching your system. Use it when you are unsure how a command maps:

```console
$ d2c --dry-run ps -a
[d2c dry-run] docker ps -a
           → container list -a

$ d2c --dry-run rmi nginx
[d2c dry-run] docker rmi nginx
           → container image delete nginx
           ℹ  'rmi' maps to Apple Container's 'image delete' subcommand
```

Without `--dry-run`, `d2c` executes the translated command and exits with that command's exit code, so it drops into scripts and CI cleanly.

### What it translates

Thirty-one Docker commands map onto Apple Container equivalents, covering container lifecycle (`ps`, `run`, `exec`, `stop`, `start`, `kill`, `rm`, `logs`, `inspect`, `cp`, `create`, `export`, `stats`, `commit` on 1.6+), images (`images`, `pull`, `push`, `rmi`, `tag`, `build`, `load`, `save`), registry auth (`login`, `logout`), and the `network` / `volume` / `system` / `image` / `builder` management groups. Where a name differs enough to be surprising, the translation carries a note explaining the mapping.

The Docker management namespace is stripped automatically, so `docker container run ubuntu` and `docker run ubuntu` both resolve to `container run ubuntu`.

Apple Container 1.3+ defaults to HTTPS for registries. When targeting an explicitly configured HTTP registry, pass `--scheme http` to the translated operation.

Flags after the command are passed through unchanged. `d2c` renames commands, not flags — a Docker flag with no Apple Container counterpart will be rejected by the `container` CLI rather than caught by `d2c`.

### Commands with no equivalent

Twenty-three Docker commands have no Apple Container counterpart. Rather than failing with a confusing CLI error, `d2c` refuses them up front and suggests what to do instead:

```console
$ d2c compose up
✗  'docker compose' is not supported by Apple Container.
   Hint: No equivalent — Apple Container has no orchestration layer. Run containers individually with 'container run'.
```

This covers the Swarm family (`service`, `stack`, `swarm`, `node`, `secret`, `config`), image operations Apple Container does not implement (`import`, `history`, `manifest`, `search`), lifecycle gaps (`pause`, `unpause`, `restart`, `rename`, `attach`, `wait`, `port`, `diff`, `events`, `checkpoint`), plus `compose`, `context`, and `plugin` (Docker-style `docker plugin install/enable/ls` management has no counterpart because Apple Container discovers bundled CLI plugins — `build`, `builder`, and `cluster` — automatically when `container system start` is running).

### Docker global flags

Global flags that come before the subcommand are handled separately. `--debug` / `-D` translates to `container --debug`. Flags that describe a world Apple Container does not have — remote daemons (`--host` / `-H`), context switching (`--context` / `-c`), TLS options, `--config`, `--log-level` / `-l` — trigger a warning and a confirmation prompt:

```console
$ d2c --host tcp://remote:2376 ps
⚠  '--host' is not supported by Apple Container.
   Apple Container connects to the local system service only — no remote daemon.
   Continue anyway? [y/N]
```

Answering anything but `y` aborts. The prompt defaults to no and treats a closed stdin as no, so a script that inherits a stale `DOCKER_HOST`-style flag stops instead of silently running against the wrong target.

Only flags appearing before the first positional argument are treated as global. `d2c exec mycontainer bash -c "echo hi"` keeps its `-c` where it belongs.

---

## 🔒 Security Model

This server applies several deliberate restrictions to keep LLM-driven container operations safe:

- **Path validation:** `build_image`'s `context_path` and `run_container`'s `env_file` are restricted to paths inside your home directory. The check uses `os.path.realpath` and a trailing-separator suffix test to prevent prefix-match bypasses (e.g. `/Users/joe` vs `/Users/joey`). `copy_to_container` and `copy_from_container` apply the same policy: the HOST path is restricted to your home directory in both directions (`copy_to_container`'s `source` and `copy_from_container`'s `dest`).
- **Argument blocklist:** `run_container`'s `args_override` parameter rejects flags that escalate privilege, weaken isolation, or expose host credentials: `--privileged`, `--cap-add`, `--cap-drop`, `--security-opt`, `--device`, `--pid`, `--ipc`, `--userns`, `--cgroupns`, `--no-new-privileges`, `--kernel` / `-k`, `--kernel-arg`, `--ssh`. This is defense in depth rather than the only barrier: `args_override` is appended *after* the image name, and the CLI treats everything after the image as arguments to the container's init process, not as `run` options. A blocked flag that slipped through would reach the guest as a command argument, not as a privilege grant. The blocklist stays because that positional guarantee is a CLI implementation detail, not a documented contract.
- **Linux capabilities (Apple Container 0.12+):** Container 0.12 promoted `--cap-add` / `--cap-drop` to documented public flags. **This MCP deliberately does NOT expose them as tool parameters.** Capability selection meaningfully weakens process isolation; if you need it, invoke `container run` directly. We may revisit this in a future release with an allowlist mechanism.
- **`--kernel`, `--kernel-arg`, and `run`'s `--ssh` blocked:** `--kernel` loads an arbitrary host filesystem path as a guest kernel. `--kernel-arg` (added in Apple Container 1.2) appends raw arguments to the guest kernel command line, so a value like `init=/bin/sh` subverts the VM before any container process starts. `run`'s `--ssh` forwards the host SSH agent socket into the *running* container, letting anything inside use your credentials silently for the container's whole lifetime. All three are blocked from `args_override` and none is exposed as a tool parameter.
- **`read_only_paths` / `masked_paths` are additive-only (Apple Container 1.2.1+, EXPERIMENTAL upstream):** `run_container` exposes these to *add* paths to the runtime's default read-only/masked lists, which only tightens isolation. The upstream CLI also accepts a `NONE` sentinel there that clears the defaults instead, widening the container's attack surface — this tool rejects that value.
- **`build_image`'s `--ssh` is a different, narrower flag:** it forwards the host's SSH agent to the *build* process only (Apple Container 1.2.1+), reachable solely during an explicit `RUN --mount=type=ssh` step in the Dockerfile — the same class of deliberate, scoped credential exposure as the existing `secrets` parameter. This is unrelated to `run`'s `--ssh` above, which stays blocked.
- **No shell injection:** `subprocess.run` is always called with an argument list, never with `shell=True`.
- **Credential handling:** `registry_login` passes the password via `stdin` (`--password-stdin`) so it never appears in process arguments.

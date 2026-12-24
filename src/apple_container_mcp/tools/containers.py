"""Container lifecycle tools: run, list, start, stop, remove, export, commit, exec, logs, inspect, prune."""

import os
from typing import Dict, Any, List, Optional

from ..cli_wrapper import _detect_cli_version, LONG_RUNNING_TIMEOUT_SECONDS
from . import (
    mcp,
    _DESTRUCTIVE,
    _DANGEROUS_FLAGS,
    _normalize_list_result,
    _validate_home_path,
    _validate_scheme,
    _run_container_cmd,
    ContainerCLIError,
)


@mcp.tool()
def run_container(
    image: str,
    cpus: Optional[int] = None,
    memory: Optional[str] = None,
    shm_size: Optional[str] = None,
    name: Optional[str] = None,
    detach: bool = True,
    ports: Optional[List[str]] = None,
    env: Optional[List[str]] = None,
    env_file: Optional[str] = None,
    volumes: Optional[List[str]] = None,
    network: Optional[str] = None,
    network_aliases: Optional[List[str]] = None,
    init_image: Optional[str] = None,
    entrypoint: Optional[str] = None,
    rm: bool = False,
    rosetta: bool = False,
    platform: Optional[str] = None,
    mount: Optional[List[str]] = None,
    workdir: Optional[str] = None,
    user: Optional[str] = None,
    labels: Optional[List[str]] = None,
    read_only_paths: Optional[List[str]] = None,
    masked_paths: Optional[List[str]] = None,
    args_override: Optional[List[str]] = None,
    scheme: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Start a container from an image with optional resource constraints, networking, ports, env vars,
    volume mounts, and more. Pass a command to run via args_override.
    scheme selects registry http or https explicitly; CLI 1.4.1 defaults to https.
    Use shm_size to set the size of /dev/shm (e.g. "1G").

    network_aliases (Apple Container 1.6.0+) gives the container extra DNS names on its
    network (the "default" network when network is unset). Exact aliases need two labels
    ("api.test"). A leading-dot alias (".api.test") matches every name below it and must sit
    below the container's own hostname or one of its exact aliases. Aliases are fixed at
    creation and resolve only under a DNS domain registered with `container system dns create`.
    network also accepts per-attachment options directly, e.g. "my-net,mtu=1400".

    read_only_paths and masked_paths (Apple Container 1.2.1+, EXPERIMENTAL upstream) add extra
    in-guest paths to the runtime's default read-only/masked lists — they only tighten isolation.
    The upstream CLI also accepts a "NONE" sentinel there to clear the defaults and widen the
    container's attack surface; this tool rejects that value and only supports the additive form.

    In Apple Container 1.8.0+, avoid read-write bind mounts with untrusted containers and prefer
    read-only mounts (`:ro` / `readonly`) whenever writable host access is not strictly required.

    Examples:
      run_container("debian", memory="4g", cpus=2, ports=["8080:8080"])
      run_container("ubuntu", rm=True, detach=False, args_override=["bash", "-c", "echo hi"])
      run_container("my-app", rosetta=True, platform="linux/amd64")
      run_container("myapp", masked_paths=["/proc/kcore"], read_only_paths=["/etc"])
      run_container("nginx", name="gateway", network_aliases=["api.test", ".api.test"])
    """
    error = _validate_scheme(scheme)
    if error:
        return {"status": "error", "message": error}
    # Lightweight input validation
    if ports:
        for p in ports:
            if not p.strip():
                return {"status": "error", "message": "Port mapping cannot be empty."}

    if env:
        for e in env:
            if "=" not in e:
                return {"status": "error", "message": f"Invalid env format: {e}. Expected 'KEY=VALUE'."}

    if volumes:
        for v in volumes:
            if ":" not in v:
                return {"status": "error", "message": f"Invalid volume format: {v}. Expected 'HOST:CONTAINER'."}

    # Aliases are appended to the comma-separated --network spec, so a comma or
    # "=" would inject extra attachment options.
    if network_aliases:
        for alias in network_aliases:
            if not alias.strip() or any(c in alias for c in ",= \t\n"):
                return {
                    "status": "error",
                    "message": f"Invalid network alias: {alias!r}. Aliases must be nonempty DNS names "
                    "without commas, '=', or whitespace.",
                }
        version = _detect_cli_version()
        # Undetectable version → don't block; the CLI reports unsupported options itself.
        if version is not None and version < (1, 6, 0):
            return {"status": "error", "message": "network_aliases requires Apple Container CLI 1.6.0+."}

    # The CLI treats "NONE" as a sentinel that clears the runtime's default
    # read-only/masked paths instead of adding to them, which weakens the
    # guest's isolation. Reject it so this tool only exposes the additive,
    # isolation-tightening use of these flags.
    for label, paths in (("read_only_paths", read_only_paths), ("masked_paths", masked_paths)):
        if paths:
            for p in paths:
                if p.strip().upper() == "NONE":
                    return {
                        "status": "error",
                        "message": f"Invalid {label} entry: {p!r}. 'NONE' clears the runtime's default "
                        "protected paths instead of adding to them. Pass explicit paths to add instead.",
                    }

    # Restrict env_file to paths within the user's home directory to prevent
    # an LLM (or prompt injection) from reading arbitrary system files.
    if env_file:
        env_file = os.path.expanduser(env_file)
        path_error = _validate_home_path(env_file)
        if path_error:
            return {"status": "error", "message": f"env_file invalid: {path_error}"}

    cmd_args = ["run"]
    if scheme is not None:
        cmd_args.extend(["--scheme", scheme])
    if detach:
        cmd_args.append("-d")
    if rm:
        cmd_args.append("--rm")
    if name:
        cmd_args.extend(["--name", name])
    if cpus is not None:
        cmd_args.extend(["--cpus", str(cpus)])
    if memory:
        cmd_args.extend(["--memory", memory])
    if shm_size:
        cmd_args.extend(["--shm-size", shm_size])
    if network or network_aliases:
        spec = network or "default"
        for alias in network_aliases or []:
            spec += f",alias={alias}"
        cmd_args.extend(["--network", spec])
    if entrypoint:
        cmd_args.extend(["--entrypoint", entrypoint])
    if platform:
        cmd_args.extend(["--platform", platform])
    if rosetta:
        cmd_args.append("--rosetta")
    if workdir:
        cmd_args.extend(["-w", workdir])
    if user:
        cmd_args.extend(["-u", user])
    if env_file:
        cmd_args.extend(["--env-file", env_file])
    if ports:
        for p in ports:
            cmd_args.extend(["-p", p])
    if env:
        for e in env:
            cmd_args.extend(["-e", e])
    if volumes:
        for v in volumes:
            cmd_args.extend(["-v", v])
    if mount:
        for m in mount:
            cmd_args.extend(["--mount", m])
    if labels:
        for label in labels:
            cmd_args.extend(["--label", label])
    if read_only_paths:
        for p in read_only_paths:
            cmd_args.extend(["--read-only-path", p])
    if masked_paths:
        for p in masked_paths:
            cmd_args.extend(["--masked-path", p])
    if init_image:
        cmd_args.extend(["--init-image", init_image])

    cmd_args.append(image)

    if args_override:
        # Reject any flags from the danger list to prevent privilege escalation
        # by a malicious prompt or an LLM acting on injected instructions.
        blocked = [flag for flag in args_override if flag in _DANGEROUS_FLAGS]
        if blocked:
            return {
                "status": "error",
                "message": f"Rejected dangerous flag(s) in args_override: {', '.join(blocked)}. "
                "These flags escalate container privileges and are not permitted.",
            }
        cmd_args.extend(args_override)

    try:
        result = _run_container_cmd(cmd_args)
        container_id = result.get("raw_output") if isinstance(result, dict) else str(result)
        return {"status": "ok", "id": container_id}
    except ContainerCLIError as e:
        return {"status": "error", "message": "Failed to run container", "details": e.stderr, "exit_code": e.exit_code}


@mcp.tool()
def list_containers(include_stopped: bool = True, labels: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    View running (and optionally stopped) containers.

    `labels` (Apple Container 1.8.0+) filters containers using repeatable `--label <spec>`
    flags (`key` presence and `key=value` exact match, combined with logical AND).

    In Apple Container 1.7.1+, `container list` hides `cluster` nodes even with `--all`
    (and `-a`), and `start`, `stop`, `kill`, and `delete` report named cluster nodes as
    not found. `inspect`, `logs`, `exec`, `stats`, and `clean` continue to work on named
    cluster nodes; manage cluster lifecycle via the `container cluster` CLI plugin.
    """
    args = ["ls"]
    if include_stopped:
        args.append("-a")

    if labels:
        for spec in labels:
            if not spec.strip() or spec.startswith("-"):
                return {
                    "status": "error",
                    "message": (
                        f"Invalid label filter: {spec!r}. Provide a nonempty 'key' or 'key=value' "
                        "spec that does not start with '-'."
                    ),
                }
            if "=" in spec and not spec.split("=", 1)[0].strip():
                return {
                    "status": "error",
                    "message": f"Invalid label filter: {spec!r}. Label key before '=' cannot be empty.",
                }
        version = _detect_cli_version()
        if version is not None and version < (1, 8, 0):
            return {"status": "error", "message": "labels filtering requires Apple Container CLI 1.8.0+."}
        for spec in labels:
            args.extend(["--label", spec])

    try:
        result = _run_container_cmd(args)
        containers = _normalize_list_result(result)
        return {"status": "ok", "containers": containers, "count": len(containers)}
    except ContainerCLIError as e:
        return {"status": "error", "message": "Failed to list containers", "details": e.stderr}


@mcp.tool(annotations=_DESTRUCTIVE)
def stop_container(container_id: str, force: bool = False) -> Dict[str, Any]:
    """
    Gracefully or forcefully terminate a container.

    In Apple Container 1.7.1+, `container list` hides `cluster` nodes even with `--all`,
    and `start`, `stop`, `kill`, and `delete` report named cluster nodes as not found
    (`inspect`, `logs`, `exec`, `stats`, and `clean` continue to work on named cluster
    nodes).
    """
    cmd = "kill" if force else "stop"
    try:
        _run_container_cmd([cmd, container_id])
        return {"status": "ok", "message": f"Successfully executed '{cmd}' on container {container_id}."}
    except ContainerCLIError as e:
        return {"status": "error", "message": f"Failed to {cmd} container {container_id}.", "details": e.stderr}


@mcp.tool()
def start_container(container_id: str) -> Dict[str, Any]:
    """
    Start a stopped container.

    In Apple Container 1.7.1+, `container list` hides `cluster` nodes even with `--all`,
    and `start`, `stop`, `kill`, and `delete` report named cluster nodes as not found
    (`inspect`, `logs`, `exec`, `stats`, and `clean` continue to work on named cluster
    nodes).
    """
    try:
        _run_container_cmd(["start", container_id])
        return {"status": "ok", "message": f"Successfully started container {container_id}."}
    except ContainerCLIError as e:
        return {"status": "error", "message": f"Failed to start container {container_id}.", "details": e.stderr}


@mcp.tool(annotations=_DESTRUCTIVE)
def remove_container(container_id: str, force: bool = False) -> Dict[str, Any]:
    """
    Clean up container resources by removing a container.

    In Apple Container 1.7.1+, `container list` hides `cluster` nodes even with `--all`,
    and `start`, `stop`, `kill`, and `delete` report named cluster nodes as not found
    (`inspect`, `logs`, `exec`, `stats`, and `clean` continue to work on named cluster
    nodes).
    """
    args = ["rm"]
    if force:
        args.append("-f")
    args.append(container_id)

    try:
        _run_container_cmd(args)
        return {"status": "ok", "message": f"Successfully removed container {container_id}."}
    except ContainerCLIError as e:
        return {"status": "error", "message": f"Failed to remove container {container_id}.", "details": e.stderr}


@mcp.tool()
def export_container(container_id: str, output_file: Optional[str] = None) -> Dict[str, Any]:
    """
    Export a container's filesystem as a tar archive (OCI layout). Requires an output_file path.
    Works on running containers as well as stopped ones (Apple Container 1.2.1+).

    In Apple Container 1.8.0+, `container export` uses atomic `rename(2)` replacement (no
    longer deleting an existing target file or directory before moving the archive into place)
    and includes the EXT4 short-read memory leak fix (`GHSA-pqjf-4j8f-r7vr`).
    """
    if not output_file:
        return {"status": "error", "message": "output_file is required to save the tar archive."}

    args = ["export", "-o", output_file, container_id]
    try:
        _run_container_cmd(args)
        return {"status": "ok", "message": f"Successfully exported container {container_id} to {output_file}."}
    except ContainerCLIError as e:
        return {"status": "error", "message": f"Failed to export container {container_id}.", "details": e.stderr}


@mcp.tool()
def commit_container(container_id: str, reference: str) -> Dict[str, Any]:
    """
    Create a new local image from a container's filesystem (Apple Container 1.6.0+).

    Works on running and stopped containers. The image records the container's process
    as its entrypoint and command, so pass entrypoint/args_override to run_container to
    run something else. An unqualified reference such as "my-snapshot:v1" is stored
    under docker.io/library/.

    Example:
      commit_container("myapp", "myapp-snapshot:v1")
    """
    for label, value in (("container_id", container_id), ("reference", reference)):
        if not value.strip() or value.startswith("-"):
            return {"status": "error", "message": f"Provide a nonempty {label} that does not start with '-'."}
    version = _detect_cli_version()
    if version is None or version < (1, 6, 0):
        return {"status": "error", "message": "commit_container requires a detectable Apple Container CLI 1.6.0+."}
    try:
        result = _run_container_cmd(["commit", container_id, reference], timeout=LONG_RUNNING_TIMEOUT_SECONDS)
        image = result.get("raw_output", reference) if isinstance(result, dict) else str(result)
        return {"status": "ok", "image": image, "message": f"Committed container {container_id} to {image}."}
    except ContainerCLIError as e:
        return {
            "status": "error",
            "message": f"Failed to commit container {container_id}.",
            "details": e.stderr,
            "exit_code": e.exit_code,
        }


# --- Inspection & Logs ---


@mcp.tool()
def get_logs(container_id: str, limit: int = 100) -> Dict[str, Any]:
    """Fetch recent stdout/stderr from a specific container."""
    try:
        result = _run_container_cmd(["logs", "-n", str(limit), container_id])
        # Logs are raw text; extract the raw_output field when available.
        if isinstance(result, dict):
            output = result.get("raw_output", "")
        else:
            output = str(result)
        return {"status": "ok", "logs": output}
    except ContainerCLIError as e:
        return {
            "status": "error",
            "message": f"Failed to fetch logs for container {container_id}.",
            "details": e.stderr,
            "exit_code": e.exit_code,
        }


@mcp.tool()
def inspect_container(container_id: str) -> Dict[str, Any]:
    """Get detailed low-level configuration of a container."""
    try:
        result = _run_container_cmd(["inspect", container_id])
        return {"status": "ok", "inspection": result}
    except ContainerCLIError as e:
        return {"status": "error", "message": "Failed to inspect container", "details": e.stderr}


@mcp.tool()
def exec_in_container(
    container_id: str,
    command: List[str],
    env: Optional[List[str]] = None,
    user: Optional[str] = None,
    workdir: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Run a command inside a running container and return its output.
    `command` is a list of strings, e.g. ["ls", "-la", "/app"].
    Use `env` for extra environment variables (KEY=VALUE format),
    `user` to override the user (e.g. "root"), and `workdir` for the working directory.
    Examples:
      exec_in_container("myapp", ["cat", "/etc/os-release"])
      exec_in_container("db", ["psql", "-U", "postgres", "-c", "SELECT 1"], user="postgres")
    """
    if not command:
        return {"status": "error", "message": "command must be a non-empty list."}

    args = ["exec"]
    if user:
        args.extend(["-u", user])
    if workdir:
        args.extend(["-w", workdir])
    if env:
        for e in env:
            args.extend(["-e", e])
    args.append(container_id)
    args.extend(command)

    try:
        result = _run_container_cmd(args)
        output = result.get("raw_output", "") if isinstance(result, dict) else str(result)
        return {"status": "ok", "output": output}
    except ContainerCLIError as e:
        return {
            "status": "error",
            "message": f"Failed to exec in container {container_id}.",
            "details": e.stderr,
            "exit_code": e.exit_code,
        }


# --- Cleanup ---


@mcp.tool(annotations=_DESTRUCTIVE)
def prune_containers() -> Dict[str, Any]:
    """Removes all stopped containers to reclaim disk space. WARNING: this is irreversible."""
    try:
        _run_container_cmd(["prune"])
        return {"status": "ok", "message": "Successfully pruned stopped containers."}
    except ContainerCLIError as e:
        return {"status": "error", "message": "Failed to prune containers.", "details": e.stderr}


@mcp.tool()
def stats_container(containers: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Get a one-shot resource-usage snapshot for one or more containers.

    Requires Apple Container 0.12+ (the `stats` subcommand was added in 0.12).

    This MCP tool always uses the non-streaming form (`--no-stream`) to fit the
    request/response model. The CLI's default streaming mode would block the
    subprocess until killed by our timeout. For continuous streaming, use the
    `container stats` CLI directly.

    Args:
        containers: Optional list of container IDs or names.
            - None or empty list: return stats for ALL running containers.
            - Non-empty list: return stats for the named containers.

            For a single container, pass a single-element list, e.g. ["abc"].

    Returns:
        On success: {"status": "ok", "stats": <list of per-container stats>}
            Each entry is the parsed `StatsReport` JSON object the CLI emits per
            container. In Apple Container 1.7.1+, `StatsReport` includes an additive
            `cpuUtilization` field (a core-fraction float where `1.0` equals one full
            core), omitted when the second sample fails; parsed `StatsReport` entries
            are returned unchanged whether `cpuUtilization` is present or omitted.
        On error:   {"status": "error", "message": str, "details": str}
    """
    args = ["stats", "--no-stream"]
    if containers:
        args.extend(containers)
    try:
        result = _run_container_cmd(args)
        return {"status": "ok", "stats": result}
    except ContainerCLIError as e:
        return {"status": "error", "message": "Failed to retrieve container stats", "details": e.stderr}


@mcp.tool(annotations=_DESTRUCTIVE)
def clean_container(container_id: str) -> Dict[str, Any]:
    """Reclaim unused filesystem space in one running container and its named volumes.

    Requires CLI 1.4.1+. Mutates disk allocation, but does not delete the container
    or prune resources. The container must already be running.

    In Apple Container 1.8.0+, the runtime performs periodic background rootfs and
    rw-volume trimming while `clean_container` remains available for on-demand
    space reclamation.
    """
    if not container_id.strip() or container_id.startswith("-"):
        return {"status": "error", "message": "Provide a nonempty container ID that does not start with '-'."}
    version = _detect_cli_version()
    if version is None or version < (1, 4, 1):
        return {"status": "error", "message": "clean_container requires a detectable Apple Container CLI 1.4.1+."}
    try:
        _run_container_cmd(["clean", container_id], timeout=LONG_RUNNING_TIMEOUT_SECONDS)
        return {"status": "ok", "message": f"Reclaimed unused filesystem space in '{container_id}'."}
    except ContainerCLIError as e:
        return {
            "status": "error",
            "message": "Failed to clean container",
            "details": e.stderr,
            "exit_code": e.exit_code,
        }

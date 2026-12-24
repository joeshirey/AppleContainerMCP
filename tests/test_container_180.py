"""Regression coverage for Apple Container 1.8.0 runtime, label filtering, and tool contracts."""

import asyncio
import json
import subprocess
from typing import Any

import pytest

from apple_container_mcp import cli_wrapper
from apple_container_mcp.tools import containers, mcp, system


@pytest.fixture(autouse=True)
def clear_version_cache():
    cli_wrapper._detect_cli_version.cache_clear()
    yield
    cli_wrapper._detect_cli_version.cache_clear()


def _tools_by_name() -> dict[str, Any]:
    tools = asyncio.run(mcp.list_tools())
    return {tool.name: tool for tool in tools}


def _tool_descriptions() -> dict[str, str]:
    return {name: tool.description or "" for name, tool in _tools_by_name().items()}


# ---------------------------------------------------------------------------
# AC1 — RECOMMENDED_CLI_VERSION == (1, 8, 0) & check_environment() boundary
# ---------------------------------------------------------------------------


def test_recommended_cli_version_constant_is_1_8_0():
    assert cli_wrapper.RECOMMENDED_CLI_VERSION == (1, 8, 0)


def test_check_environment_1_8_0_upgrade_boundary_and_recommendation(mocker):
    older_versions = ["1.0.0", "1.4.1", "1.6.1", "1.7.0", "1.7.1"]
    current_or_newer_versions = ["1.8.0", "1.8.1", "2.0.0"]

    for version in older_versions:
        cli_wrapper._detect_cli_version.cache_clear()
        mocker.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess([], 0, f"container CLI version {version} (build: release)", ""),
        )
        result = system.check_environment()
        assert result["status"] == "ok"
        assert result["cli_version"] == version
        assert "recommendation" in result
        rec = result["recommendation"]
        rec_lower = rec.lower()
        assert "1.8.0" in rec
        assert version in rec
        assert "ext4" in rec_lower
        assert "container export" in rec_lower
        assert "unix socket" in rec_lower
        assert "kubeconfig" in rec_lower
        assert "label" in rec_lower
        assert "journaling" in rec_lower
        assert "builder" in rec_lower and "debug" in rec_lower
        assert "brew upgrade container" in rec

    for version in current_or_newer_versions:
        cli_wrapper._detect_cli_version.cache_clear()
        mocker.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess([], 0, f"container CLI version {version} (build: release)", ""),
        )
        result = system.check_environment()
        assert result["status"] == "ok"
        assert result["cli_version"] == version
        assert "recommendation" not in result


# ---------------------------------------------------------------------------
# AC2 — list_containers() 1.8.0+ repeatable --label filtering
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("labels", [None, []])
@pytest.mark.parametrize(
    ("include_stopped", "expected_cmd"),
    [
        (True, ["container", "ls", "-a", "--format", "json"]),
        (False, ["container", "ls", "--format", "json"]),
    ],
)
def test_list_containers_without_labels_skips_version_probe(
    mocker,
    labels: list[str] | None,
    include_stopped: bool,
    expected_cmd: list[str],
):
    payload = [{"configuration": {"id": "app-1"}, "status": "running"}]

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if cmd == ["container", "--version"]:
            raise AssertionError("list_containers must skip _detect_cli_version() when labels is None or empty")
        assert cmd == expected_cmd
        return subprocess.CompletedProcess(cmd, 0, json.dumps(payload), "")

    mock_run = mocker.patch("subprocess.run", side_effect=fake_run)

    result = containers.list_containers(include_stopped=include_stopped, labels=labels)

    assert result == {"status": "ok", "containers": payload, "count": 1}
    assert mock_run.call_count == 1


@pytest.mark.parametrize(
    "invalid_labels",
    [
        [""],
        ["   "],
        ["\t\n"],
        ["-a"],
        ["--all"],
        ["-env=prod"],
        ["=val"],
        [" =val"],
        ["\t=val"],
        ["="],
        ["env=prod", "-flag"],
        ["env=prod", ""],
        ["env=prod", " =missing"],
    ],
)
def test_list_containers_rejects_invalid_label_specs_before_version_probe(mocker, invalid_labels: list[str]):
    mock_run = mocker.patch("subprocess.run")

    result = containers.list_containers(labels=invalid_labels)

    assert result["status"] == "error"
    assert isinstance(result.get("message"), str) and result["message"]
    mock_run.assert_not_called()


@pytest.mark.parametrize("cli_version", ["1.0.0", "1.4.1", "1.6.1", "1.7.0", "1.7.1"])
def test_list_containers_labels_rejected_below_1_8_0(mocker, cli_version: str):
    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if cmd == ["container", "--version"]:
            return subprocess.CompletedProcess(cmd, 0, f"container CLI version {cli_version} (build: release)", "")
        raise AssertionError(f"Unexpected CLI invocation on unsupported version {cli_version}: {cmd}")

    mock_run = mocker.patch("subprocess.run", side_effect=fake_run)

    result = containers.list_containers(labels=["env=prod"])

    assert result == {"status": "error", "message": "labels filtering requires Apple Container CLI 1.8.0+."}
    assert mock_run.call_count == 1


@pytest.mark.parametrize(
    "version_probe",
    [
        subprocess.CompletedProcess(["container", "--version"], 0, "container CLI version 1.8.0 (build: release)", ""),
        subprocess.CompletedProcess(["container", "--version"], 0, "container CLI version 1.8.1 (build: release)", ""),
        subprocess.CompletedProcess(["container", "--version"], 0, "container CLI version 2.0.0 (build: release)", ""),
        subprocess.CompletedProcess(["container", "--version"], 1, "", "version probe failed"),
    ],
)
def test_list_containers_labels_appends_repeatable_flags_on_1_8_0_or_undetectable(
    mocker,
    version_probe: subprocess.CompletedProcess[str],
):
    payload = [
        {"configuration": {"id": "web-prod", "labels": {"env": "prod", "tier": "web", "meta": "a=b"}}},
    ]
    recorded_cmds: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        recorded_cmds.append(cmd)
        if cmd == ["container", "--version"]:
            return version_probe
        return subprocess.CompletedProcess(cmd, 0, json.dumps(payload), "")

    mocker.patch("subprocess.run", side_effect=fake_run)

    result = containers.list_containers(include_stopped=True, labels=["env=prod", "tier", "meta=a=b"])
    assert result == {"status": "ok", "containers": payload, "count": 1}
    assert recorded_cmds[-1] == [
        "container",
        "ls",
        "-a",
        "--label",
        "env=prod",
        "--label",
        "tier",
        "--label",
        "meta=a=b",
        "--format",
        "json",
    ]

    result_running_only = containers.list_containers(include_stopped=False, labels=["smoke-id"])
    assert result_running_only == {"status": "ok", "containers": payload, "count": 1}
    assert recorded_cmds[-1] == [
        "container",
        "ls",
        "--label",
        "smoke-id",
        "--format",
        "json",
    ]


def test_list_containers_labels_propagates_cli_error(mocker):
    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if cmd == ["container", "--version"]:
            return subprocess.CompletedProcess(cmd, 0, "container CLI version 1.8.0 (build: release)", "")
        raise subprocess.CalledProcessError(1, cmd, stderr="Error: failed to filter containers")

    mocker.patch("subprocess.run", side_effect=fake_run)

    result = containers.list_containers(labels=["env=prod"])
    assert result == {
        "status": "error",
        "message": "Failed to list containers",
        "details": "Error: failed to filter containers",
    }


def test_list_containers_schema_and_docstring_document_180_labels_and_171_cluster_notes():
    tool = _tools_by_name()["list_containers"]
    assert "labels" in tool.inputSchema.get("properties", {})

    description = tool.description or ""
    desc_lower = description.lower()
    assert "1.8.0" in description
    assert "labels" in desc_lower
    assert "key=value" in description
    assert "logical and" in desc_lower

    # Preserve 1.7.1 cluster-node lifecycle boundary notes
    assert "1.7.1" in description
    assert "cluster" in desc_lower
    assert "--all" in description
    for blocked_op in ("`start`", "`stop`", "`kill`", "`delete`"):
        assert blocked_op in desc_lower
    assert "not found" in desc_lower
    for working_op in ("`inspect`", "`logs`", "`exec`", "`stats`", "`clean`"):
        assert working_op in desc_lower


# ---------------------------------------------------------------------------
# AC3 — 1.8.0 runtime & safety tool docstrings
# ---------------------------------------------------------------------------


def test_system_property_list_docstring_documents_180_build_debug_and_171_dns():
    description = _tool_descriptions()["system_property_list"]
    desc_lower = description.lower()

    # Preserve 1.7.1 [dns] TOML defaults note
    assert "1.7.1" in description
    assert "[dns]" in description
    assert "~/.config/container/config.toml" in description
    for key in ("`dns`", "`dns-search`", "`dns-option`", "`dns-domain`"):
        assert key in description

    # Add 1.8.0 [build] debug = false note
    assert "1.8.0" in description
    assert "[build]" in description
    assert "debug = false" in description
    assert "opt-in" in desc_lower
    assert "builder" in desc_lower


def test_export_container_docstring_documents_180_atomic_rename_and_ext4_fix():
    description = _tool_descriptions()["export_container"]
    desc_lower = description.lower()

    assert "1.8.0" in description
    assert "rename(2)" in description
    assert "atomic" in desc_lower
    assert "GHSA-pqjf-4j8f-r7vr" in description
    assert "ext4" in desc_lower
    assert "short-read" in desc_lower or "memory leak" in desc_lower


def test_clean_container_docstring_documents_180_background_trimming():
    description = _tool_descriptions()["clean_container"]
    desc_lower = description.lower()

    assert "1.8.0" in description
    assert "background" in desc_lower
    assert "rootfs" in desc_lower
    assert "trim" in desc_lower
    assert "on-demand" in desc_lower


def test_run_container_docstring_documents_180_bind_mount_safety_warning():
    description = _tool_descriptions()["run_container"]
    desc_lower = description.lower()

    assert "1.8.0" in description
    assert "bind mount" in desc_lower
    assert "untrusted" in desc_lower
    assert ":ro" in description
    assert "readonly" in desc_lower

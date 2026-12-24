"""Regression coverage for Apple Container 1.8.0 volume, image, and builder contracts."""

import asyncio
import inspect
import json
import subprocess
from typing import Any

import pytest

from apple_container_mcp.tools import builder, images, mcp, volumes


def _registered_tools() -> dict[str, Any]:
    tools = asyncio.run(mcp.list_tools())
    return {tool.name: tool for tool in tools}


# ---------------------------------------------------------------------------
# AC1 — create_volume() 1.8.0 ordered ext4 journaling & sparse size contract
# ---------------------------------------------------------------------------


def test_create_volume_180_journaling_contract_and_cli_invocation(mocker: Any) -> None:
    # Default creation: omits -s so Apple Container 1.8.0+ applies sparse 512 GiB default with ext4 journaling.
    process = mocker.patch(
        "subprocess.run",
        return_value=subprocess.CompletedProcess([], 0, "", ""),
    )
    default_result = volumes.create_volume("app-data")
    assert default_result == {"status": "ok", "message": "Successfully created volume 'app-data'."}
    assert process.call_args.args[0] == ["container", "volume", "create", "app-data"]

    # Explicit size: forwards -s <size> before the volume name.
    sized_result = volumes.create_volume("app-data-sized", size="20G")
    assert sized_result == {"status": "ok", "message": "Successfully created volume 'app-data-sized'."}
    assert process.call_args.args[0] == ["container", "volume", "create", "-s", "20G", "app-data-sized"]

    # Failure mode: CLI range validation rejection surfaces cleanly as a structured error.
    mocker.patch(
        "subprocess.run",
        side_effect=subprocess.CalledProcessError(
            1,
            ["container", "volume", "create", "-s", "1024T", "oversized-vol"],
            stderr="Error: volume size exceeds supported range for ext4 journal",
        ),
    )
    error_result = volumes.create_volume("oversized-vol", size="1024T")
    assert error_result == {
        "status": "error",
        "message": "Failed to create volume 'oversized-vol'.",
        "details": "Error: volume size exceeds supported range for ext4 journal",
    }

    description = _registered_tools()["create_volume"].description or ""
    normalized = " ".join(description.lower().split())
    assert "1.8.0" in description
    assert "ordered ext4 journaling" in normalized
    assert "sparse up to 512 gib" in normalized
    assert "`-s`" in description
    assert "size" in normalized
    assert "range validation on volume and journal sizes" in normalized


# ---------------------------------------------------------------------------
# AC2 — list_images() 1.8.0 unreadable-image warning & exit-0 contract
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw_images", "expected_count"),
    [
        (
            [
                {"reference": "docker.io/library/alpine:3.20", "descriptor": {"size": 3400000}},
                {"reference": "docker.io/library/nginx:1.27", "descriptor": {"size": 71000000}},
            ],
            2,
        ),
        ([], 0),
    ],
)
def test_list_images_180_unreadable_image_warning_contract(
    mocker: Any, raw_images: list[dict[str, Any]], expected_count: int
) -> None:
    process = mocker.patch(
        "subprocess.run",
        return_value=subprocess.CompletedProcess(
            ["container", "image", "ls", "--format", "json"],
            0,
            json.dumps(raw_images),
            "Warning: failed to read manifest for unreadable-image:latest; skipping\n",
        ),
    )

    result = images.list_images()

    assert process.call_args.args[0] == ["container", "image", "ls", "--format", "json"]
    assert result == {"status": "ok", "images": raw_images, "count": expected_count}

    # Failure mode: non-zero CLI exit still surfaces as a structured error.
    mocker.patch(
        "subprocess.run",
        side_effect=subprocess.CalledProcessError(
            1,
            ["container", "image", "ls", "--format", "json"],
            stderr="Error: cannot connect to image store",
        ),
    )
    error_result = images.list_images()
    assert error_result == {
        "status": "error",
        "message": "Failed to list images",
        "details": "Error: cannot connect to image store",
    }

    description = _registered_tools()["list_images"].description or ""
    normalized = " ".join(description.lower().split())
    assert "1.8.0" in description
    assert "warns on unreadable images" in normalized
    assert "exit status 0" in normalized
    assert "parsed entries" in normalized


# ---------------------------------------------------------------------------
# AC3 — builder_start() 1.8.0 opt-in debug security contract & signature
# ---------------------------------------------------------------------------


def test_builder_start_180_opt_in_debug_contract_and_no_debug_param(mocker: Any) -> None:
    sig = inspect.signature(builder.builder_start)
    assert "debug" not in sig.parameters
    assert list(sig.parameters) == []

    # Rejects unexpected debug kwarg before invoking the CLI.
    run_mock = mocker.patch("subprocess.run")
    with pytest.raises(TypeError):
        builder.builder_start(debug=True)  # type: ignore[call-arg]
    run_mock.assert_not_called()

    # Happy path: invokes `container builder start` without `--debug` using extended timeout.
    process = mocker.patch(
        "subprocess.run",
        return_value=subprocess.CompletedProcess([], 0, "", ""),
    )
    result = builder.builder_start()
    assert result == {"status": "ok", "message": "Builder started successfully."}
    assert process.call_args.args[0] == ["container", "builder", "start"]
    assert "--debug" not in process.call_args.args[0]
    assert process.call_args.kwargs["timeout"] == 300

    # Failure mode: non-zero CLI exit surfaces cleanly.
    mocker.patch(
        "subprocess.run",
        side_effect=subprocess.CalledProcessError(
            1,
            ["container", "builder", "start"],
            stderr="Error: builder failed to start",
        ),
    )
    error_result = builder.builder_start()
    assert error_result == {
        "status": "error",
        "message": "Failed to start builder.",
        "details": "Error: builder failed to start",
    }

    tool = _registered_tools()["builder_start"]
    schema_props = (tool.inputSchema or {}).get("properties", {})
    assert "debug" not in schema_props

    description = tool.description or ""
    normalized = " ".join(description.lower().split())
    assert "1.8.0" in description
    assert "opt-in" in normalized
    assert "--debug" in description
    assert "[build] debug = true" in normalized
    assert "default `false`" in normalized or "default false" in normalized
    assert "unauthenticated" in normalized
    assert "pprof" in normalized
    assert ":10000" in description
    assert "buildkit" in normalized
    assert ":10001" in description
    assert "keeps debug disabled" in normalized
    assert "never passes `--debug`" in normalized
    assert "no `debug` parameter" in normalized or "no debug parameter" in normalized

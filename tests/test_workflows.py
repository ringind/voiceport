"""Checks the GitHub workflows for minimal permissions (card 30)."""

from pathlib import Path
import re

import pytest
import yaml

WORKFLOWS = Path(__file__).parents[1] / ".github" / "workflows"
PINNED = re.compile(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}")


def _load(path: Path) -> dict:
    # BaseLoader, because YAML 1.1 otherwise reads the key "on" as True.
    return yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


@pytest.mark.parametrize("path", sorted(WORKFLOWS.glob("*.y*ml")), ids=lambda p: p.name)
def test_minimal_rights(path: Path) -> None:
    """Read permission only, pinned actions, no secrets, no skipped error."""
    text = path.read_text(encoding="utf-8")
    workflow = _load(path)
    assert workflow["permissions"] == {}
    assert "pull_request_target" not in workflow["on"]
    assert "secrets." not in text
    assert "continue-on-error" not in text
    for job in workflow["jobs"].values():
        assert job["permissions"] in ({}, {"contents": "read"})
        assert "timeout-minutes" in job
        for step in job["steps"]:
            if "uses" not in step:
                continue
            assert PINNED.fullmatch(step["uses"]), step["uses"]
            if step["uses"].startswith("actions/checkout@"):
                assert step["with"]["persist-credentials"] == "false"


def test_hassfest_runs() -> None:
    """hassfest runs on push, PR and daily, after the checkout."""
    workflow = _load(WORKFLOWS / "hassfest.yml")
    assert {"push", "pull_request", "schedule"} <= set(workflow["on"])
    uses = [step["uses"] for step in workflow["jobs"]["hassfest"]["steps"]]
    assert [u.split("@")[0] for u in uses] == [
        "actions/checkout",
        "home-assistant/actions/hassfest",
    ]


def test_hacs_runs() -> None:
    """HACS checks on push, PR and daily as an integration, without excluded checks."""
    workflow = _load(WORKFLOWS / "hacs.yml")
    assert {"push", "pull_request", "schedule"} <= set(workflow["on"])
    (step,) = workflow["jobs"]["hacs"]["steps"]
    assert step["uses"].split("@")[0] == "hacs/action"
    assert step["with"] == {"category": "integration", "comment": "false"}


def test_tests_run_like_local() -> None:
    """On push, PR and daily, CI runs exactly the commands from tests/README.md."""
    workflow = _load(WORKFLOWS / "tests.yml")
    assert {"push", "pull_request", "schedule"} <= set(workflow["on"])
    checkout, setup_uv, run = workflow["jobs"]["pytest"]["steps"]
    assert checkout["uses"].split("@")[0] == "actions/checkout"
    assert setup_uv["uses"].split("@")[0] == "astral-sh/setup-uv"
    readme = (Path(__file__).parent / "README.md").read_text(encoding="utf-8")
    local = re.search(r"```sh\n(.*?)```", readme, re.DOTALL).group(1)
    assert run == {"run": local}

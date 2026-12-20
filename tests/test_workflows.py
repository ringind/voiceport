"""Checks the GitHub workflows for minimal permissions (card 30)."""

from pathlib import Path
import re

import pytest
import yaml

WORKFLOWS = Path(__file__).parents[1] / ".github" / "workflows"
# The only jobs that may write, each with exactly these permissions (docs/checks.md, "CI: firmware").
WRITING = {
    ("release.yml", "attach"): {"contents": "write"},
    ("release.yml", "installer"): {"pages": "write", "id-token": "write"},
}
PINNED = re.compile(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}")


def _load(path: Path) -> dict:
    # BaseLoader, because YAML 1.1 otherwise reads the key "on" as True.
    return yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


@pytest.mark.parametrize("path", sorted(WORKFLOWS.glob("*.y*ml")), ids=lambda p: p.name)
def test_minimal_rights(path: Path) -> None:
    """Read permission only (exceptions: WRITING), pinned actions, no secrets, no skipped error."""
    text = path.read_text(encoding="utf-8")
    workflow = _load(path)
    assert workflow["permissions"] == {}
    assert "pull_request_target" not in workflow["on"]
    assert not re.search(r"\$\{\{[^}]*\bsecrets\b|^\s*secrets:", text, re.MULTILINE)
    assert "continue-on-error" not in text
    for name, job in workflow["jobs"].items():
        if (path.name, name) in WRITING:
            assert job["permissions"] == WRITING[path.name, name]
            assert not any("checkout" in step.get("uses", "") for step in job["steps"])
        else:
            assert job["permissions"] in ({}, {"contents": "read"})
        if "steps" not in job:
            assert job["uses"].startswith("./.github/workflows/")
            continue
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


def test_beta_runs_like_local() -> None:
    """Nightly and by hand, as in both READMEs. Never on a push, so it blocks nothing (T1)."""
    workflow = _load(WORKFLOWS / "beta.yml")
    assert set(workflow["on"]) == {"schedule", "workflow_dispatch"}
    block = f"```sh\n{workflow['jobs']['beta']['steps'][-1]['run']}```\n"
    root = WORKFLOWS.parents[1]
    for readme in ("tests/README.md", "docs/de/tests/README.md"):
        assert block in (root / readme).read_text(encoding="utf-8")


def test_firmware_is_compiled() -> None:
    """CI compiles both variants with the command from the firmware docs (T2)."""
    workflow = _load(WORKFLOWS / "firmware.yml")
    assert {"push", "pull_request", "schedule", "workflow_call"} <= set(workflow["on"])
    readme = (WORKFLOWS.parents[1] / "firmware" / "README.md").read_text(encoding="utf-8")
    for job, config in (("self-built", "voiceport"), ("published", "voiceport.factory")):
        steps = workflow["jobs"][job]["steps"]
        (command,) = [s["run"] for s in steps if " compile " in s.get("run", "")]
        assert command.endswith(f" compile {config}.yaml")
        assert f"{command}\n" in readme


def test_dialog_probe_runs_like_local() -> None:
    """CI runs the probe as in both firmware docs, apart from the release (T3)."""
    workflow = _load(WORKFLOWS / "probe.yml")
    assert {"push", "pull_request", "schedule"} <= set(workflow["on"])
    assert "workflow_call" not in workflow["on"]
    (run,) = [s["run"] for s in workflow["jobs"]["dialog"]["steps"] if "check_dialog" in s.get("run", "")]
    for audio in ("firmware/audio.md", "docs/de/firmware/audio.md"):
        assert f"```sh\n{run}```\n" in (WORKFLOWS.parents[1] / audio).read_text(encoding="utf-8")


def test_published_image_is_built_without_secrets() -> None:
    """The job for the published image never creates a secrets.yaml."""
    published = _load(WORKFLOWS / "firmware.yml")["jobs"]["published"]
    assert "secrets" not in str(published)
    assert "voiceport.yaml" not in str(published)


def test_release_only_when_published() -> None:
    """Image and installer only go out with a release, the installer after the sources."""
    workflow = _load(WORKFLOWS / "release.yml")
    assert workflow["on"] == {"release": {"types": ["published"]}}
    assert workflow["jobs"]["attach"]["needs"] == "build"
    assert workflow["jobs"]["installer"]["needs"] == "attach"
    assert "prerelease" in workflow["jobs"]["installer"]["if"]

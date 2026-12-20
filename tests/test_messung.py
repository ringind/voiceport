"""Checks the measurement script tools/messung.py (P5)."""

from datetime import UTC, datetime
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

from aiohttp import web
import pytest

from tools import messung

START = datetime(2026, 12, 20, 13, 0, tzinfo=UTC).timestamp()
TOKEN = "abc123.mp3"


def _event(seconds: float, kind: str, data: dict[str, Any] | None = None) -> dict:
    when = datetime.fromtimestamp(START + seconds, UTC).isoformat()
    return {"type": kind, "data": data, "timestamp": when}


def _about(seconds: float) -> Any:
    # Times since 1970 leave less than a microsecond of precision.
    return pytest.approx(seconds, abs=0.001)


def _progress(seconds: float, **delta: Any) -> dict:
    return _event(seconds, "intent-progress", {"chat_log_delta": delta})


def _run(*middle: dict, speech_end: float = 2, local: bool = False) -> list[dict]:
    return [
        _event(0, "run-start", {"tts_output": {"token": TOKEN}}),
        _event(0.5, "wake_word-end", {}),
        _event(speech_end, "stt-vad-end", {"timestamp": 3000}),
        _event(2, "stt-end", {"stt_output": {"text": "Wie | spät?"}}),
        *middle,
        _event(5, "intent-end", {"processed_locally": local}),
        _event(5.1, "tts-end", {}),
    ]


def _action(seconds: float, domain: str, service: str, **data: Any) -> dict:
    return {
        "domain": domain,
        "service": service,
        "service_data": data,
        "when": START + seconds,
    }


def _status(seconds: float, job: str, status: str) -> dict:
    return _action(seconds, "esphome", "box_voiceport_status", id=job, status=status)


ACTIONS = [
    # Another response shortly before.
    _status(3.9, "old", "accepted"),
    _status(4.2, "old", "playing"),
    _status(5.15, "new", "accepted"),
    _action(5.2, "music_assistant", "play_announcement", url=f"http://ha/{TOKEN}"),
    _status(5.3, "old", "playing"),
    _status(6, "new", "playing"),
]


def test_sections_of_an_agent_run() -> None:
    """Rounds, first text and playback are assigned to the run."""
    run = messung.analyze(
        _run(
            _progress(3, role="assistant"),
            _progress(3.1, tool_calls=[{}]),
            _progress(3.2, role="tool_result"),
            _progress(4, role="assistant"),
            _progress(4.5, content="Es"),
            _progress(4.6, content=" ist"),
        ),
        ACTIONS,
    )
    assert run is not None
    assert run.answered_by == "agent, 2 rounds"
    assert run.ended_by == "engine"
    assert run.sections == {
        "verify": _about(0.5),
        "agent": _about(2.5),
        "text": _about(3),
        "handover": _about(0.1),
        "voice": _about(0.8),
        "total": _about(4),
    }


def test_early_start_counts_from_streaming() -> None:
    """A long response is ready as soon as Home Assistant streams it."""
    run = messung.analyze(
        _run(_event(4.9, "intent-progress", {"tts_start_streaming": True})), ACTIONS
    )
    assert run is not None
    assert run.sections["handover"] == _about(0.3)


def test_local_answer_and_end_found_by_ha() -> None:
    """Without the agent, the finished answer is the first text."""
    run = messung.analyze(_run(speech_end=1.9, local=True), [])
    assert run is not None
    assert (run.answered_by, run.ended_by) == ("HA", "HA")
    assert run.sections["agent"] == run.sections["text"] == _about(3)
    assert run.sections["voice"] is run.sections["total"] is None


def test_sonos_call_is_found() -> None:
    """Sonos gets the URL as media ID. Without a status, the start stays open."""
    call = _action(5.2, "media_player", "play_media", media_content_id=f"x/{TOKEN}")
    run = messung.analyze(_run(), [call])
    assert run is not None
    assert run.sections["handover"] == _about(0.1)
    assert run.sections["voice"] is None


def test_run_without_text_is_skipped() -> None:
    """A rejected wake word is not a question."""
    assert (
        messung.analyze([_event(0, "run-start", {}), _event(1, "run-end")], []) is None
    )


def test_table_has_no_token() -> None:
    """The table can be published, and questions can be hidden."""
    run = messung.analyze(_run(), ACTIONS)
    assert run is not None
    table = messung.render([run, run])
    assert TOKEN not in table
    assert "Wie / spät?" in table
    assert len({line.count("|") for line in table.splitlines()}) == 1
    assert table.splitlines()[-1].startswith("| **Median** |")
    assert "spät" not in messung.render([run], show_questions=False)


def test_offline_without_packages(tmp_path: Path) -> None:
    """Saved answers work with plain Python, wrapped or not."""
    run = tmp_path / "run.json"
    run.write_text(json.dumps({"success": True, "result": {"events": _run()}}))
    raw = tmp_path / "raw.json"
    raw.write_text(json.dumps({"id": 1, "result": ACTIONS}))
    tool = tmp_path / "tool.json"
    entries = [
        {**action, "when": datetime.fromtimestamp(action["when"], UTC).isoformat()}
        for action in ACTIONS
    ]
    tool.write_text(json.dumps({"data": {"entries": entries}}))
    for actions in (raw, tool):
        result = subprocess.run(
            [sys.executable, "-I", "-S", messung.__file__, str(run), str(actions)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        assert "| 0.10 | 0.80 | 4.00 |" in result.stdout


@pytest.mark.parametrize("content", ["no json", '{"success": false}'])
def test_unreadable_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: str
) -> None:
    """A wrong file gives a message instead of a traceback."""
    path = tmp_path / "x.json"
    path.write_text(content)
    assert messung.main([str(path)]) == 1
    assert "x.json" in capsys.readouterr().err


async def _serve(websocket_actions: list[dict]) -> tuple[web.AppRunner, str]:
    """Start a small stand-in for the WebSocket API."""
    pipelines = [{"id": "p1", "name": "Fast"}, {"id": "p2", "name": "Other"}]
    answers = {
        "assist_pipeline/pipeline/list": {
            "pipelines": pipelines,
            "preferred_pipeline": "p1",
        },
        "assist_pipeline/pipeline_debug/list": {
            "pipeline_runs": [
                {"pipeline_run_id": f"r{i}", "timestamp": _event(i, "x")["timestamp"]}
                for i in range(3)
            ]
        },
        "assist_pipeline/pipeline_debug/get": {"events": _run()},
        "logbook/get_action_calls": ACTIONS,
    }

    async def handler(request: web.Request) -> web.WebSocketResponse:
        socket = web.WebSocketResponse()
        await socket.prepare(request)
        await socket.send_json({"type": "auth_required"})
        auth = await socket.receive_json()
        if auth["access_token"] != "right":
            await socket.send_json({"type": "auth_invalid"})
            return socket
        await socket.send_json({"type": "auth_ok"})
        async for message in socket:
            command = message.json()
            websocket_actions.append(command)
            await socket.send_json(
                {
                    "id": command["id"],
                    "type": "result",
                    "success": True,
                    "result": answers[command["type"]],
                }
            )
        return socket

    app = web.Application()
    app.router.add_get("/api/websocket", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = runner.addresses[0][1]
    return runner, f"http://127.0.0.1:{port}/"


@pytest.mark.usefixtures("socket_enabled")
async def test_live() -> None:
    """The latest runs and the actions of their time are read, nothing else."""
    sent: list[dict] = []
    runner, url = await _serve(sent)
    try:
        events, actions = await messung.fetch(url, "right", "Fast", 2)
        assert len(events) == 2
        assert actions == ACTIONS
        assert [c.get("pipeline_run_id") for c in sent[2:4]] == ["r1", "r2"]
        assert sent[4]["start_time"] == _event(1, "x")["timestamp"]
        with pytest.raises(messung.MeasurementError, match="Fast, Other"):
            await messung.fetch(url, "right", "Unknown", 2)
        with pytest.raises(messung.MeasurementError, match="rejects"):
            await messung.fetch(url, "wrong", None, 2)
    finally:
        await runner.cleanup()
    kinds = {command["type"] for command in sent}
    assert all(
        kind.rsplit("/", 1)[1] in ("list", "get", "get_action_calls") for kind in kinds
    )

"""Measure where the time goes between a question and its response (P5).

Reads the debug events of the Assist pipeline and the logged actions from Home
Assistant and prints a Markdown table. Read only, changes nothing.

Live, with a long-lived access token of an administrator:
    HA_URL=http://homeassistant.local:8123 HA_TOKEN=... \
        .venv/bin/python tools/messung.py "Assistant name"
Offline, from saved answers of the WebSocket commands
assist_pipeline/pipeline_debug/get and logbook/get_action_calls:
    python tools/messung.py run1.json run2.json actions.json

Home Assistant only keeps the last runs since its start. Columns and limits:
docs/performance.md.
"""

import argparse
import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import json
import os
from pathlib import Path
from statistics import median
import sys
from typing import Any

# Seconds. If the speech recognition finds the end itself, Home Assistant reports the
# end together with the text. Otherwise the text needs another round trip first.
SAME_MOMENT = 0.01
# Seconds between the status "accepted" of VoicePort and its call of the player.
ACCEPTED_WINDOW = 2
# Seconds after the last run in which its playback can still be logged.
PLAYBACK_WINDOW = 360

PLAY_ACTIONS = {
    ("media_player", "play_media"),
    ("music_assistant", "play_announcement"),
}
STATUS_SUFFIX = "_voiceport_status"

COLUMNS = {
    "verify": "Wake word check",
    "agent": "Text recognized to first text",
    "text": "to text finished",
    "handover": "Ready to player called",
    "voice": "Player called to start",
    "total": "Text recognized to start",
}


class MeasurementError(Exception):
    """The data cannot be read. The message contains no token."""


@dataclass
class Run:
    """One question with its sections in seconds, None if a section is missing."""

    start: float
    question: str
    ended_by: str
    answered_by: str
    sections: dict[str, float | None]


def _seconds(value: str | float) -> float:
    """Return the Unix time of an ISO string or of a number."""
    if isinstance(value, str):
        return datetime.fromisoformat(value).timestamp()
    return float(value)


def _between(start: float | None, end: float | None) -> float | None:
    return None if start is None or end is None else end - start


def _find_playback(
    token: str | None, actions: list[dict[str, Any]]
) -> tuple[float | None, float | None]:
    """Return when the player was called and when VoicePort reported "playing"."""
    if not token:
        return None, None
    for action in actions:
        if (action["domain"], action["service"]) not in PLAY_ACTIONS:
            continue
        data = action.get("service_data") or {}
        if token in str(data.get("media_content_id") or data.get("url") or ""):
            called = _seconds(action["when"])
            break
    else:
        return None, None

    reports = [
        (_seconds(action["when"]), action.get("service_data") or {})
        for action in actions
        if action["domain"] == "esphome" and action["service"].endswith(STATUS_SUFFIX)
    ]
    accepted = [
        (abs(when - called), data.get("id"))
        for when, data in reports
        if data.get("status") == "accepted" and abs(when - called) <= ACCEPTED_WINDOW
    ]
    if not accepted:
        return called, None
    job = min(accepted)[1]
    playing = [
        when
        for when, data in reports
        if data.get("id") == job and data.get("status") == "playing" and when >= called
    ]
    return called, min(playing, default=None)


def analyze(events: list[dict[str, Any]], actions: list[dict[str, Any]]) -> Run | None:
    """Split one pipeline run into its sections, None if no text was recognized."""
    first: dict[str, float] = {}
    data: dict[str, dict[str, Any]] = {}
    first_text: float | None = None
    streaming: float | None = None
    rounds = 0
    for event in events:
        kind = event["type"]
        when = _seconds(event["timestamp"])
        first.setdefault(kind, when)
        data.setdefault(kind, event.get("data") or {})
        if kind != "intent-progress":
            continue
        progress = event.get("data") or {}
        if progress.get("tts_start_streaming") and streaming is None:
            streaming = when
        delta = progress.get("chat_log_delta") or {}
        rounds += delta.get("role") == "assistant"
        # Results of tools have a role of their own and no plain content.
        if delta.get("content") and first_text is None:
            first_text = when

    if "stt-end" not in first or "run-start" not in first:
        return None
    recognized = first["stt-end"]
    finished = first.get("intent-end")

    ended_by = "unknown"
    if (speech_end := first.get("stt-vad-end")) is not None:
        ended_by = "engine" if recognized - speech_end < SAME_MOMENT else "HA"

    if finished is None:
        answered_by = "nobody"
    elif data["intent-end"].get("processed_locally"):
        answered_by = "HA"
    else:
        answered_by = f"agent, {rounds} round{'' if rounds == 1 else 's'}"

    output = data["run-start"].get("tts_output") or {}
    called, playing = _find_playback(output.get("token"), actions)
    return Run(
        start=first["run-start"],
        question=data["stt-end"].get("stt_output", {}).get("text", ""),
        ended_by=ended_by,
        answered_by=answered_by,
        sections={
            "verify": _between(first["run-start"], first.get("wake_word-end")),
            # Home Assistant answers in one piece.
            "agent": _between(recognized, first_text or finished),
            "text": _between(recognized, finished),
            "handover": _between(streaming or first.get("tts-end"), called),
            "voice": _between(called, playing),
            "total": _between(recognized, playing),
        },
    )


def _cell(value: float | None) -> str:
    return "–" if value is None else f"{value:.2f}"


def render(runs: list[Run], show_questions: bool = True) -> str:
    """Return a Markdown table with one row per run and the medians."""
    header = [
        "Time (UTC)",
        "Question",
        "End found by",
        "Answered by",
        *COLUMNS.values(),
    ]
    rows = [header, ["---"] * len(header)]
    for run in sorted(runs, key=lambda run: run.start):
        question = run.question.replace("|", "/").replace("\n", " ")
        rows.append(
            [
                datetime.fromtimestamp(run.start, UTC).strftime("%Y-%m-%d %H:%M:%S"),
                question if show_questions else "…",
                run.ended_by,
                run.answered_by,
                *(_cell(run.sections[key]) for key in COLUMNS),
            ]
        )
    medians = []
    for key in COLUMNS:
        values = [v for run in runs if (v := run.sections[key]) is not None]
        medians.append(_cell(median(values) if values else None))
    rows.append(["**Median**", "", "", "", *medians])
    return "\n".join(f"| {' | '.join(row)} |" for row in rows)


def load_files(
    paths: list[Path],
) -> tuple[list[list[dict[str, Any]]], list[dict[str, Any]]]:
    """Return pipeline runs and actions from saved answers."""
    runs: list[list[dict[str, Any]]] = []
    actions: list[dict[str, Any]] = []
    for path in paths:
        try:
            content = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:
            raise MeasurementError(f"{path}: {type(err).__name__}") from err
        # Unpack what tools and the WebSocket API put around the answer.
        while isinstance(content, dict) and not {"events", "entries"} & set(content):
            inner = content.get("result", content.get("data"))
            if inner is None:
                raise MeasurementError(f"{path}: neither a run nor actions")
            content = inner
        if isinstance(content, dict) and "events" in content:
            runs.append(content["events"])
            continue
        entries = content["entries"] if isinstance(content, dict) else content
        actions += [entry for entry in entries if "service" in entry]
    return runs, actions


async def fetch(
    url: str, token: str, pipeline: str | None, last: int
) -> tuple[list[list[dict[str, Any]]], list[dict[str, Any]]]:
    """Return the latest runs of a pipeline and the actions from that time."""
    # Only needed here, the offline way works without further packages.
    import aiohttp

    async with (
        aiohttp.ClientSession() as session,
        # Runs with long responses are larger than the default limit.
        session.ws_connect(
            f"{url.rstrip('/')}/api/websocket", max_msg_size=64 * 1024 * 1024
        ) as socket,
    ):
        await socket.receive_json()
        await socket.send_json({"type": "auth", "access_token": token})
        if (await socket.receive_json())["type"] != "auth_ok":
            raise MeasurementError("Home Assistant rejects the token")
        message_id = 0

        async def command(kind: str, **fields: Any) -> Any:
            nonlocal message_id
            message_id += 1
            await socket.send_json({"id": message_id, "type": kind, **fields})
            while (answer := await socket.receive_json()).get("id") != message_id:
                pass
            if not answer.get("success"):
                code = (answer.get("error") or {}).get("code")
                raise MeasurementError(f"{kind}: {code}")
            return answer["result"]

        known = await command("assist_pipeline/pipeline/list")
        wanted = pipeline or known["preferred_pipeline"]
        ids = [p["id"] for p in known["pipelines"] if wanted in (p["id"], p["name"])]
        if len(ids) != 1:
            names = ", ".join(p["name"] for p in known["pipelines"])
            raise MeasurementError(f"Choose one assistant by name or ID: {names}")

        debug = "assist_pipeline/pipeline_debug"
        listed = (await command(f"{debug}/list", pipeline_id=ids[0]))["pipeline_runs"]
        listed = listed[-last:]
        if not listed:
            return [], []
        runs = [
            (
                await command(
                    f"{debug}/get",
                    pipeline_id=ids[0],
                    pipeline_run_id=run["pipeline_run_id"],
                )
            )["events"]
            for run in listed
        ]
        end = datetime.fromisoformat(listed[-1]["timestamp"]) + timedelta(
            seconds=PLAYBACK_WINDOW
        )
        actions = await command(
            "logbook/get_action_calls",
            start_time=listed[0]["timestamp"],
            end_time=end.isoformat(),
        )
        return runs, actions


def main(arguments: list[str] | None = None) -> int:
    """Print the table."""
    parser = argparse.ArgumentParser(
        description="Measure the sections between a question and its response."
    )
    parser.add_argument(
        "source", nargs="*", help="assistant (name or ID), or saved JSON files"
    )
    parser.add_argument("--last", type=int, default=10, help="number of runs")
    parser.add_argument(
        "--hide-questions", action="store_true", help="leave out what was said"
    )
    options = parser.parse_args(arguments)
    if options.last < 1:
        parser.error("--last must be at least 1")
    files = [Path(source) for source in options.source if source.endswith(".json")]
    try:
        if files:
            if len(files) != len(options.source):
                parser.error("give either an assistant or JSON files")
            events, actions = load_files(files)
        else:
            if len(options.source) > 1:
                parser.error("give only one assistant")
            url, token = os.environ.get("HA_URL"), os.environ.get("HA_TOKEN")
            if not url or not token:
                parser.error("set HA_URL and HA_TOKEN, or give JSON files")
            assistant = options.source[0] if options.source else None
            events, actions = asyncio.run(fetch(url, token, assistant, options.last))
    except MeasurementError as err:
        print(err, file=sys.stderr)
        return 1
    except OSError as err:
        # Connection errors of aiohttp are OSErrors too.
        print(f"No connection: {type(err).__name__}", file=sys.stderr)
        return 1
    runs = [run for item in events if (run := analyze(item, actions)) is not None]
    if not runs:
        print("No run with recognized text.", file=sys.stderr)
        return 1
    print(render(runs, not options.hide_questions))
    if skipped := len(events) - len(runs):
        print(f"\nWithout recognized text: {skipped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

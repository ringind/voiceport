"""Plays HA against dialog.yaml and checks LED, stop word, satellite and follow-up questions."""

import asyncio
import re
import time

from aioesphomeapi import APIClient, APIConnectionError, MediaPlayerInfo, VoiceAssistantEventType as E, VoiceAssistantFeature as F

URL = "http://ha.test/api/tts_proxy/probe.mp3"
MEDIA = "http://ha.test/api/esphome/ffmpeg_proxy/geraet/medium.mp3"
CHIME = "http://ha.test/api/esphome/ffmpeg_proxy/geraet/ton.mp3"
IDLE, WAIT, LISTEN, THINK, REPLY, ERROR = 1, 2, 3, 4, 5, 11
failed = 0


def check(name, ok, info=""):
    global failed
    failed += not ok
    print("OK  " if ok else "FAIL", name, "" if ok else info)


class Ha:
    """Sequence in the order in which it arrives at the device."""

    def __init__(self):
        self.trace = []
        self.ids = []
        self.prepared = []
        self.urls = []

    async def connect(self):
        self.client = client = APIClient("127.0.0.1", 16054, None)
        # The probe may just have been started.
        for attempt in range(20):
            try:
                await client.connect(login=True)
                break
            except APIConnectionError:
                if attempt == 19:
                    raise
                await asyncio.sleep(0.5)
        entities, [self.action] = await client.list_entities_services()
        self.players = [e for e in entities if isinstance(e, MediaPlayerInfo)]
        self.keys = {e.name: e.key for e in entities}
        self.states = {}
        client.subscribe_service_calls(self._event)
        client.subscribe_logs(self._log, log_level=5)
        client.subscribe_states(lambda state: self.states.update({state.key: getattr(state, "state", None)}))

        async def start(conversation, flags, audio, wake_word):
            self.trace.append(("start", conversation, wake_word))
            return 0

        async def stop(abort):
            self.trace.append("abort")

        async def audio(data, data2=None):
            pass

        async def released(message):
            self.trace.append("ready")

        client.subscribe_voice_assistant(
            handle_start=start,
            handle_stop=stop,
            handle_audio=audio,
            handle_announcement_finished=released,
        )
        await asyncio.sleep(0.3)
        self.trace.clear()

    def _event(self, call):
        kind = call.service.removeprefix("esphome.voiceport_")
        if kind == "prepare":
            # Kept apart, it comes with every question.
            self.prepared.append(call.data["id"])
            return
        if kind == "tts":
            self.ids.append(call.data["id"])
            self.urls.append(call.data["url"])
        self.trace.append(kind)

    def _log(self, message):
        text = re.sub(r"\x1b\[[0-9;]*m", "", message.message.decode())
        if match := re.search(r"LED (\d+)", text):
            led = int(match[1])
            leds = [x for x in self.trace if isinstance(x, int)]
            if not leds or leds[-1] != led:
                self.trace.append(led)
        elif match := re.search(r"(BASIS STOPWORD|STOPWORD \w+)", text):
            self.trace.append(match[1])
        elif match := re.search(r"(LOCAL \w+|THINKING|WAKESOUND|LISTENSOUND)", text):
            self.trace.append(match[1])
        elif "CHIME" in text:
            self.trace.append("chime")

    async def until(self, item, count=1, timeout=8):
        end = time.monotonic() + timeout
        while self.count(item) < count:
            if time.monotonic() > end:
                raise TimeoutError(f"{item} missing in {self.trace}")
            await asyncio.sleep(0.01)

    async def rest(self):
        """Idle for good. Between an interrupted response and the next question the LED is idle for a moment."""
        end = time.monotonic() + 8
        while self.leds()[-1:] != [IDLE]:
            if time.monotonic() > end:
                raise TimeoutError(f"not idle in {self.trace}")
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.3)

    def count(self, item):
        return sum(x == item or (isinstance(x, tuple) and x[0] == item) for x in self.trace)

    def leds(self):
        return [x for x in self.trace if isinstance(x, int)]

    def announce(self, url=URL, chime=CHIME, conversation=False):
        """Like HA: waits for the completion report of the device."""
        self.trace.clear()
        return asyncio.create_task(
            self.client.send_voice_assistant_announcement_await_response(
                url, 20, "Announcement", start_conversation=conversation, preannounce_media_id=chime
            )
        )

    def wake(self):
        self.client.button_command(self.keys["wake"])

    def press(self):
        """Button or stop word: only ends the response."""
        self.client.button_command(self.keys["press"])

    def switch(self, name, on):
        self.client.switch_command(self.keys[name], on)

    def send(self, kind, **data):
        self.client.send_voice_assistant_event(kind, data)

    async def status(self, value, index=-1, prepared=False):
        result = await self.client.execute_service(
            self.action,
            {"id": (self.prepared if prepared else self.ids)[index], "status": value},
            return_response=False,
        )
        return result.success

    async def think(self):
        """Dialog up to the early start: the agent is still writing, the response can already be fetched."""
        self.trace.clear()
        self.wake()
        await self.until("start")
        for kind, data in (
            (E.VOICE_ASSISTANT_RUN_START, {"url": URL}),
            (E.VOICE_ASSISTANT_STT_START, {}),
            (E.VOICE_ASSISTANT_STT_VAD_START, {}),
            (E.VOICE_ASSISTANT_STT_VAD_END, {}),
            (E.VOICE_ASSISTANT_STT_END, {"text": "Question"}),
            (E.VOICE_ASSISTANT_INTENT_START, {}),
            (E.VOICE_ASSISTANT_INTENT_PROGRESS, {"tts_start_streaming": "1"}),
        ):
            self.send(kind, **data)
            await asyncio.sleep(0.03)
        await self.until("tts")
        # Same step on the device, but the message about the LED can arrive a little later.
        await self.until(REPLY)

    async def written(self, follow_up=False):
        """The agent is done."""
        for kind, data in (
            (
                E.VOICE_ASSISTANT_INTENT_END,
                {
                    "conversation_id": "gespraech",
                    "continue_conversation": str(int(follow_up)),
                },
            ),
            (E.VOICE_ASSISTANT_TTS_START, {"text": "Response"}),
            (E.VOICE_ASSISTANT_TTS_END, {"url": URL}),
            (E.VOICE_ASSISTANT_RUN_END, {}),
        ):
            self.send(kind, **data)
            await asyncio.sleep(0.03)
        await asyncio.sleep(0.2)

    async def speak(self, follow_up=False, start=True, starts=1, pause=0.03, question="Question"):
        """Dialog up to the response being handed over."""
        if start:
            self.trace.clear()
            self.wake()
        await self.until("start", starts)
        before = self.count("tts")
        for kind, data in (
            (E.VOICE_ASSISTANT_RUN_START, {"url": URL}),
            (E.VOICE_ASSISTANT_STT_START, {}),
            (E.VOICE_ASSISTANT_STT_VAD_START, {}),
            (E.VOICE_ASSISTANT_STT_VAD_END, {}),
            (E.VOICE_ASSISTANT_STT_END, {"text": question}),
            (E.VOICE_ASSISTANT_INTENT_START, {}),
            (
                E.VOICE_ASSISTANT_INTENT_END,
                {
                    "conversation_id": "gespraech",
                    "continue_conversation": str(int(follow_up)),
                },
            ),
            (E.VOICE_ASSISTANT_TTS_START, {"text": "Response"}),
            (E.VOICE_ASSISTANT_TTS_END, {"url": URL}),
            (E.VOICE_ASSISTANT_RUN_END, {}),
        ):
            self.send(kind, **data)
            await asyncio.sleep(pause)
        await self.until("tts", before + 1)


SWITCHES = ("Thinking sound", "Ask while speaking", "Keep listening")
WAKE = ("start", "", "Okay Nabu")
AGAIN = ("start", "gespraech", "Okay Nabu")
TURN = (WAIT, LISTEN, THINK, REPLY, "tts")


async def main():
    ha = Ha()
    await ha.connect()

    check("On by default: thinking sound, interrupting, keep listening", all(ha.states[ha.keys[x]] for x in SWITCHES), ha.states)
    ha.switch("Thinking sound", False)
    ha.switch("Keep listening", False)

    await ha.speak()
    await ha.status("accepted")
    await asyncio.sleep(0.3)
    check("LED stays on response in the queue", ha.trace[-1] == "tts", ha.trace)
    await ha.status("playing")
    await ha.until("STOPWORD on")
    await asyncio.sleep(0.3)
    check("Not idle during the output", IDLE not in ha.trace and "ready" not in ha.trace, ha.trace)
    await ha.status("finished")
    await asyncio.sleep(0.3)
    ha.trace.sort(key=lambda x: x == IDLE)  # "ready" and the log arrive on different paths
    tail = ha.trace[6:]
    check("Normal dialog: sequence", ha.trace[:6] == [WAKE, *TURN], ha.trace)
    check("Normal dialog: end", sorted(map(str, tail)) == sorted(map(str, ["STOPWORD on", "STOPWORD off", "ready", IDLE])), tail)

    # From here on the conversation ID is in the device, ESPHome only forgets it after 5 minutes.
    await ha.speak(follow_up=True)
    await ha.status("playing")
    await ha.until("STOPWORD on")
    check("Follow-up question waits for the end", ha.count("start") == 1, ha.trace)
    await ha.status("finished")
    await ha.until("start", 2)
    check("Follow-up question: same ID and same wake word", [x for x in ha.trace if isinstance(x, tuple)] == [AGAIN, AGAIN], ha.trace)
    check("Follow-up question: first idle, then a new run", ha.trace.index("ready") < len(ha.trace) - 1 - ha.trace[::-1].index(AGAIN), ha.trace)
    check("Follow-up question: LED without idle in between", IDLE not in ha.trace, ha.trace)
    await ha.speak(start=False, starts=2)
    await ha.status("playing")
    await asyncio.sleep(0.2)
    check("Follow-up question: LED also shows the second response", ha.leds()[-1] == REPLY, ha.trace)
    await ha.status("finished")
    await ha.until(IDLE)
    await asyncio.sleep(0.3)
    check("Follow-up question answered: no further one", ha.count("start") == 2 and ha.count("ready") == 2, ha.trace)
    check("Follow-up question: LED sequence", ha.leds() in ([2, 3, 4, 5, 2, 3, 4, 5, 1], [2, 3, 4, 5, 2, 3, 4, 5, 1, 5, 1]), ha.leds())

    await ha.speak(follow_up=True)
    await ha.status("finished")
    await ha.until("start", 2)
    ha.send(E.VOICE_ASSISTANT_RUN_START, url=URL)
    ha.send(E.VOICE_ASSISTANT_STT_START)
    await ha.until(WAIT, 2)
    ha.send(E.VOICE_ASSISTANT_ERROR, code="stt-no-text-recognized", message="x")
    ha.send(E.VOICE_ASSISTANT_RUN_END)
    await ha.until(IDLE)
    check("Follow-up question without an answer: idle without an error", ERROR not in ha.trace, ha.trace)

    for playing in (True, False):
        where = "during output" if playing else "in the queue"
        await ha.speak(follow_up=True)
        await ha.status("playing" if playing else "accepted")
        await asyncio.sleep(0.1)
        ha.press()
        await ha.until("stop")
        await ha.until(IDLE)
        await asyncio.sleep(0.2)
        check(f"Stop {where}: idle immediately, no follow-up question", ha.count("ready") == 1 and ha.count("start") == 1 and ERROR not in ha.trace, ha.trace)
        check(f"Stop {where}: stop word off", ha.count("STOPWORD on") == ha.count("STOPWORD off") == int(playing), ha.trace)
        check(f"Stop {where}: late report accepted", await ha.status("playing"))
        if playing:
            check("Final report after stop accepted", await ha.status("stopped"))
            await asyncio.sleep(0.2)
            check("Final report after stop without a second release", ha.count("ready") == 1 and ha.count("stop") == 1, ha.trace)
        else:
            await asyncio.sleep(1.7)
            check("Late report does not extend the limit", not await ha.status("stopped"))
            check("Limit after stop: no error, no second release", ERROR not in ha.trace and ha.count("ready") == 1, ha.trace)

    await ha.speak()
    await ha.status("playing")
    ha.press()
    await ha.until(IDLE)
    await ha.speak()
    check("New question before the final report: old ID invalid", not await ha.status("stopped", -2))
    check("New question: response continues", await ha.status("playing") and "ready" not in ha.trace, ha.trace)
    await ha.status("finished")
    await ha.until(IDLE)

    await ha.speak(follow_up=True)
    await ha.status("stopped")
    await ha.until(IDLE)
    await asyncio.sleep(0.2)
    check("Stop on the player: no follow-up question, no error", ha.count("start") == 1 and ERROR not in ha.trace, ha.trace)

    for end in ("error", "timeout"):
        await ha.speak(follow_up=True)
        await ha.status("error" if end == "error" else "accepted")
        await ha.until(ERROR)
        begin = time.monotonic()
        await ha.until(IDLE)
        check(f"Error ({end}): 1 s error display, then idle", 0.8 < time.monotonic() - begin < 1.4, ha.trace)
        check(f"Error ({end}): ready, no follow-up question", ha.count("ready") == 1 and ha.count("start") == 1, ha.trace)

    for end in ("local", "no reply"):
        await ha.speak(follow_up=True)
        if end == "local":
            await ha.status("accepted")
            await ha.status("local")
        await ha.until("STOPWORD on")
        check(f"Device speaks ({end}): holds, responding", ha.count("LOCAL on") == 1 and "ready" not in ha.trace and ha.leds()[-1] == REPLY, ha.trace)
        check(f"Device speaks ({end}): HA cannot take it back", not await ha.status("playing"))
        await ha.until("start", 2)
        check(f"Device speaks ({end}): follow-up question afterwards", ha.count("ready") == 1 and ERROR not in ha.trace and "STOPWORD off" in ha.trace, ha.trace)
        ha.send(E.VOICE_ASSISTANT_ERROR, code="stt-no-text-recognized", message="x")
        ha.send(E.VOICE_ASSISTANT_RUN_END)
        await ha.until(IDLE)

    await ha.speak(follow_up=True)
    await ha.status("local")
    await ha.until("STOPWORD on")
    ha.press()
    await ha.until("LOCAL off")
    await ha.until(IDLE)
    await asyncio.sleep(0.8)
    check("Stop while the device speaks: idle immediately, no follow-up question", ha.count("ready") == 1 and ha.count("start") == 1 and ha.count("stop") == 0 and ERROR not in ha.trace, ha.trace)

    await ha.think()
    await ha.status("local")
    await ha.until("LOCAL on")
    await ha.written()
    check("Early start, device speaks: holds until its end", ha.count("tts") == 1 and ha.count("stop") == 0, ha.trace)
    await ha.until(IDLE)
    check("Early start, device speaks: end", ha.count("ready") == 1 and ERROR not in ha.trace, ha.trace)

    # A question without a response.
    for thinking in (False, True):
        ha.switch("Thinking sound", thinking)
        ha.trace.clear()
        ha.wake()
        await ha.until("start")
        for kind, data in (
            (E.VOICE_ASSISTANT_RUN_START, {"url": URL}),
            (E.VOICE_ASSISTANT_STT_START, {}),
            (E.VOICE_ASSISTANT_STT_VAD_END, {}),
            (E.VOICE_ASSISTANT_STT_END, {"text": "Question"}),
        ):
            ha.send(kind, **data)
        await asyncio.sleep(0.1)
        ready = await ha.status("ready", prepared=True)
        await asyncio.sleep(0.5)
        check(f"Thinking sound {thinking}", ready and ha.count("THINKING") == thinking, ha.trace)
        ha.send(E.VOICE_ASSISTANT_ERROR, code="intent-failed", message="x")
        ha.send(E.VOICE_ASSISTANT_RUN_END)
        await ha.until("stop")
        await ha.until(IDLE)
        check("Question without a response: preparation withdrawn", ha.count("stop") == 1 and not await ha.status("ready", prepared=True), ha.trace)
    before = len(ha.prepared)
    await ha.speak()
    check("Fast response: no thinking sound, one prepared id", "THINKING" not in ha.trace and ha.prepared[before:] == ha.ids[-1:], ha.trace)
    await ha.status("finished")
    await ha.until(IDLE)
    ha.switch("Thinking sound", False)

    # HA answers simple commands itself. Everything arrives while the microphone is still closing.
    for follow_up in (False, True):
        await ha.speak(follow_up, pause=0)
        await ha.status("accepted")
        await ha.status("playing")
        await ha.until("STOPWORD on")
        await asyncio.sleep(0.4)
        check("Fast response: one job, holds", ha.count("tts") == 1 and "ready" not in ha.trace and ha.trace[-1] != IDLE, ha.trace)
        await ha.status("finished")
        if follow_up:
            await ha.until("start", 2)
            ha.send(E.VOICE_ASSISTANT_ERROR, code="stt-no-text-recognized", message="x")
            ha.send(E.VOICE_ASSISTANT_RUN_END)
        await ha.until(IDLE)
        check("Fast response: end", ha.count("ready") == 1 and ha.count("start") == 1 + follow_up and ERROR not in ha.trace, ha.trace)
    await ha.speak(pause=0)
    ha.press()
    await ha.until("stop")
    await ha.until(IDLE)
    check("Fast response: stop while the microphone is closing", ha.count("ready") == 1 and ha.count("start") == 1, ha.trace)
    await ha.status("stopped")

    for follow_up in (False, True):
        await ha.think()
        check("Early start: job and LED before the end of the agent", ha.leds()[-1] == REPLY, ha.trace)
        await ha.status("accepted")
        await ha.status("playing")
        await ha.until("STOPWORD on")
        await ha.written(follow_up)
        check("Early start: exactly one job, no stop", ha.count("tts") == 1 and ha.count("stop") == 0, ha.trace)
        check("Early start: holds until the final report", "ready" not in ha.trace and ha.trace[-1] != IDLE, ha.trace)
        await ha.status("finished")
        await ha.until("ready")
        if follow_up:
            await ha.until("start", 2)
            ha.send(E.VOICE_ASSISTANT_ERROR, code="stt-no-text-recognized", message="x")
            ha.send(E.VOICE_ASSISTANT_RUN_END)
        await ha.until(IDLE)
        check("Early start: follow-up question as usual", ha.count("start") == 1 + follow_up and ha.count("ready") == 1, ha.trace)
        check("Early start: stop word off at the end", [x for x in ha.trace if str(x).startswith("STOPWORD")][-1] == "STOPWORD off", ha.trace)

    await ha.think()
    await ha.status("playing")
    ha.press()
    await ha.until("abort")
    ha.send(E.VOICE_ASSISTANT_RUN_END)
    await ha.until("stop")
    await ha.until(IDLE)
    check("Stop while the agent is writing: one stop, idle", ha.count("stop") == 1 and ERROR not in ha.trace and ha.count("start") == 1, ha.trace)
    await ha.status("stopped")

    await ha.think()
    await ha.status("playing")
    ha.press()
    await ha.until("abort")
    await ha.written()
    await ha.until(IDLE)
    # TTS_END after the stop holds the device briefly once more, the second completion report has no effect on HA.
    check("Stop just before the end of the agent: ready", ha.count("stop") == 1 and ha.count("ready") in (1, 2), ha.trace)
    await ha.status("stopped")

    await ha.think()
    await ha.status("error")
    await ha.written(True)
    await ha.until(IDLE)
    check("Early start rejected: ready, no follow-up question", ha.count("ready") == 1 and ha.count("start") == 1 and ERROR in ha.trace, ha.trace)

    await ha.think()
    await ha.status("playing")
    ha.send(E.VOICE_ASSISTANT_ERROR, code="intent-failed", message="x")
    ha.send(E.VOICE_ASSISTANT_RUN_END)
    await ha.until("stop")
    await ha.until(IDLE)
    check("Agent fails after the start: response stopped, error display", ERROR in ha.trace, ha.trace)
    await ha.status("stopped")

    flags = (await ha.client.device_info()).voice_assistant_feature_flags
    check("Device reports announcements and conversations", flags & F.ANNOUNCE and flags & F.START_CONVERSATION, flags)
    check("Silent player is not visible in HA", not ha.players, ha.players)

    for url, chime in ((URL, CHIME), (MEDIA, "")):
        task = ha.announce(url, chime)
        await ha.until("tts")
        check("Announcement: address handed over, chime on the device", ha.urls[-1] == url and ha.count("chime") == bool(chime), ha.trace)
        await ha.status("accepted")
        await ha.status("playing")
        await ha.until("STOPWORD on")
        await asyncio.sleep(0.3)
        check("Announcement: HA waits, LED responding", not task.done() and ha.leds() == [REPLY], ha.trace)
        await ha.status("finished")
        await asyncio.wait_for(task, 2)
        await ha.until(IDLE)
        await asyncio.sleep(0.2)
        check("Announcement: end without listening", ha.count("start") == 0 and ha.count("tts") == 1 and ha.count("stop") == 0 and "STOPWORD off" in ha.trace, ha.trace)

    task = ha.announce(conversation=True)
    await ha.until("tts")
    await ha.status("playing")
    await asyncio.sleep(0.3)
    check("Conversation: only listens after the announcement", ha.count("start") == 0, ha.trace)
    await ha.status("finished")
    await asyncio.wait_for(task, 2)
    await ha.speak(start=False)
    check("Conversation: response of the agent handed over", ha.count("tts") == 2, ha.trace)
    await ha.status("finished")
    await ha.until(IDLE)

    for status in ("wake", "error", "timeout"):
        task = ha.announce(conversation=True)
        await ha.until("tts")
        if status == "wake":
            await ha.status("playing")
            ha.press()
            await ha.until("stop")
        elif status == "error":
            await ha.status("error")
        else:
            await ha.status("accepted")
        await asyncio.wait_for(task, 4)
        await ha.until(IDLE)
        await asyncio.sleep(0.2)
        check(f"Conversation, {status}: HA released, no listening", ha.count("start") == 0 and (ERROR in ha.trace) == (status != "wake"), ha.trace)

    await ha.speak()
    await ha.status("playing")
    task = ha.announce(chime="")
    await ha.until("tts")
    check("Announcement during a response replaces it", ha.count("stop") == 1 and not await ha.status("stopped", -2), ha.trace)
    await ha.status("playing")
    await asyncio.sleep(0.3)
    check("Announcement during a response: holds", not task.done() and IDLE not in ha.trace, ha.trace)
    await ha.status("finished")
    await asyncio.wait_for(task, 2)
    await ha.until(IDLE)

    ha.switch("mute", True)
    task = ha.announce(conversation=True)
    await ha.until("tts")
    await ha.status("finished")
    await asyncio.wait_for(task, 2)
    await ha.until(IDLE)
    check("Conversation with muted microphone: only the announcement", ha.count("start") == 0, ha.trace)
    ha.switch("mute", False)

    await ha.speak()
    check("Normal sequence again afterwards", ha.count("tts") == 1, ha.trace)
    await ha.status("finished")
    await ha.until(IDLE)

    ha.trace.clear()
    ha.wake()
    await ha.until("start")
    ha.send(E.VOICE_ASSISTANT_RUN_START, url=URL)
    ha.send(E.VOICE_ASSISTANT_STT_START)
    ha.send(E.VOICE_ASSISTANT_ERROR, code="intent-failed", message="x")
    ha.send(E.VOICE_ASSISTANT_RUN_END)
    await ha.until(IDLE)
    check("Error before the response: display, no job", ERROR in ha.trace and "tts" not in ha.trace, ha.trace)

    await ha.speak(follow_up=True)
    ha.switch("mute", True)
    await asyncio.sleep(0.1)
    await ha.status("finished")
    await ha.until(IDLE)
    check("Muted: no follow-up question", ha.count("start") == 1, ha.trace)
    ha.switch("mute", False)

    await ha.speak(follow_up=True)
    await ha.status("playing")
    await ha.until("STOPWORD on")
    ha.switch("timer", True)
    await asyncio.sleep(0.1)
    await ha.status("finished")
    await ha.until(IDLE)
    check("Timer ringing: stop word stays on, no follow-up question", "STOPWORD off" not in ha.trace and ha.count("start") == 1, ha.trace)
    ha.switch("timer", False)

    await ha.speak()
    await ha.status("playing")
    await ha.client.disconnect()
    await asyncio.sleep(0.5)
    ha = Ha()
    await ha.connect()
    await ha.speak()
    check("After a lost connection: new dialog possible", await ha.status("playing"))
    await ha.status("finished")
    await ha.until(IDLE)
    check("Script of the base never switched the stop word", "BASIS STOPWORD" not in ha.trace)
    await interrupt(ha)
    await keep_listening(ha)
    # The computer saves the switches, the next run expects the defaults.
    ha.switch("Thinking sound", True)
    await asyncio.sleep(0.2)
    await ha.client.disconnect()
    print("Fehlgeschlagen:", failed)


async def interrupt(ha):
    """The wake word during a response: the next question without a second wake word."""
    for playing in (True, False):
        where = "during output" if playing else "in the queue"
        await ha.speak(follow_up=True)
        await ha.status("playing" if playing else "accepted")
        await asyncio.sleep(0.1)
        ha.wake()
        await ha.until("stop")
        await asyncio.sleep(0.5)
        check(f"Interrupted {where}: does not listen before the player is silent", ha.count("start") == 1 and ha.count("WAKESOUND") == 0 and ha.leds()[-1] == WAIT, ha.trace)
        await ha.status("stopped")
        await ha.until("start", 2)
        check(f"Interrupted {where}: one sound, same conversation, one release", ha.count("WAKESOUND") == 1 and ha.trace[-1] == AGAIN and ha.count("ready") == 1 and ERROR not in ha.trace, ha.trace)
        await ha.speak(start=False, starts=2, question="Und morgen?")
        check(f"Interrupted {where}: next response handed over", ha.count("tts") == 2 and ha.count("stop") == 1, ha.trace)
        await ha.status("playing")
        await ha.status("finished")
        await ha.rest()
        await asyncio.sleep(0.4)
        check(f"Interrupted {where}: end", ha.count("start") == 2 and ha.count("ready") == 2, ha.trace)

    # The agent is still writing: HA has to end the run first, its end would otherwise end the next question.
    await ha.think()
    await ha.status("playing")
    ha.wake()
    await ha.until("abort")
    await ha.status("stopped")
    await asyncio.sleep(0.8)
    check("Interrupted while the agent is writing: waits for the end of the run", ha.count("start") == 1, ha.trace)
    ha.send(E.VOICE_ASSISTANT_RUN_END)
    await ha.speak(start=False, starts=2)
    check("Interrupted while the agent is writing: next response", ha.count("tts") == 2 and ERROR not in ha.trace, ha.trace)
    await ha.status("finished")
    await ha.rest()

    await ha.speak()
    await ha.status("local")
    await ha.until("LOCAL on")
    ha.wake()
    await ha.until("start", 2)
    check("Interrupted while the device speaks", ha.count("LOCAL off") == 1 and ha.count("stop") == 0, ha.trace)
    await ha.speak(start=False, starts=2)
    await ha.status("finished")
    await ha.rest()

    task = ha.announce(chime="")
    await ha.until("tts")
    await ha.status("playing")
    ha.wake()
    await asyncio.wait_for(task, 2)
    await ha.status("stopped")
    await ha.until("start")
    check("Interrupted announcement: HA released, listens", ha.count("ready") == 1, ha.trace)
    await ha.speak(start=False)
    await ha.status("finished")
    await ha.rest()

    await ha.speak()
    await ha.status("playing")
    ha.wake()
    await ha.until("stop")
    ha.press()
    await ha.until("start", 2)
    await asyncio.sleep(2)
    check("Button while waiting for the player: only one question", ha.count("start") == 2, ha.trace)
    await ha.speak(start=False, starts=2)
    await ha.status("finished")
    await ha.rest()

    for name in ("mute", "off"):
        await ha.speak(follow_up=True)
        await ha.status("playing")
        if name == "off":
            ha.switch("Ask while speaking", False)
            await asyncio.sleep(0.1)
        ha.wake()
        await ha.until("stop")
        if name == "mute":
            ha.switch("mute", True)
        await ha.status("stopped")
        await ha.rest()
        await asyncio.sleep(0.8)
        check(f"Interrupted, {name}: idle, no question", ha.count("start") == 1 and ha.leds()[-1] == IDLE, ha.trace)
        ha.switch("mute", False)
    ha.switch("Ask while speaking", True)


async def keep_listening(ha):
    """After a response the device listens for a while without a wake word."""
    ha.switch("Keep listening", True)

    async def answer(starts):
        await ha.speak(start=starts == 1, starts=starts)
        await ha.status("playing")
        await ha.status("finished")

    async def ends(name, starts=1):
        await ha.rest()
        await asyncio.sleep(1.2)
        check(f"Keep listening, {name}: no listening", ha.count("start") == starts and ha.count("LISTENSOUND") == starts - 1 and ha.leds()[-1] == IDLE, ha.trace)

    await answer(1)
    await asyncio.sleep(0.4)
    check("Keep listening: waits for the end of the response", ha.count("start") == 1 and ha.count("LISTENSOUND") == 0, ha.trace)
    await ha.until("start", 2)
    check("Keep listening: sound, same conversation, LED", ha.count("LISTENSOUND") == 1 and ha.trace[-1] == AGAIN and ha.leds()[-1] == WAIT and ERROR not in ha.trace, ha.trace)
    ha.send(E.VOICE_ASSISTANT_RUN_START, url=URL)
    ha.send(E.VOICE_ASSISTANT_STT_START)
    await ha.until("abort")
    ha.send(E.VOICE_ASSISTANT_RUN_END)
    await ha.rest()
    await asyncio.sleep(1.2)
    check("Keep listening, nobody speaks: ends silently", ha.count("start") == 2 and ERROR not in ha.trace and ha.leds()[-1] == IDLE, ha.trace)

    for starts in range(1, 7):
        await answer(starts)
    await ends("after 5 questions without a wake word", 6)
    await answer(1)
    await ha.until("start", 2)
    check("Keep listening: again after the wake word", True)
    await ha.speak(start=False, starts=2)
    ha.press()
    await ends("stopped with the button", 2)
    await ha.status("stopped")

    for status in ("stopped", "error"):
        await ha.speak()
        await ha.status(status)
        await ends(status)

    task = ha.announce(chime="")
    await ha.until("tts")
    await ha.status("finished")
    await asyncio.wait_for(task, 2)
    await ha.rest()
    await asyncio.sleep(1.2)
    check("Keep listening, announcement: no listening", ha.count("start") == 0 and ha.count("LISTENSOUND") == 0, ha.trace)

    await ha.speak(follow_up=True)
    await ha.status("finished")
    await ha.until("start", 2)
    check("Keep listening, the agent asks: at once as before", ha.count("LISTENSOUND") == 0, ha.trace)
    ha.send(E.VOICE_ASSISTANT_ERROR, code="stt-no-text-recognized", message="x")
    ha.send(E.VOICE_ASSISTANT_RUN_END)
    await ha.rest()

    for name in ("mute", "timer"):
        await ha.speak()
        ha.switch(name, True)
        await asyncio.sleep(0.1)
        await ha.status("finished")
        await ends(name)
        ha.switch(name, False)
    await answer(1)
    await asyncio.sleep(0.3)
    ha.switch("mute", True)
    await ends("muted while waiting")
    ha.switch("mute", False)

    await answer(1)
    await asyncio.sleep(0.3)
    ha.wake()
    await ha.until("start", 2)
    await asyncio.sleep(1.2)
    check("Keep listening, wake word while waiting: one question", ha.count("start") == 2 and ha.count("LISTENSOUND") == 0, ha.trace)
    await ha.speak(start=False, starts=2)
    ha.switch("Keep listening", False)
    await asyncio.sleep(0.1)
    await ha.status("finished")
    await ha.rest()
    await asyncio.sleep(1.2)
    check("Keep listening off: no listening", ha.count("start") == 2, ha.trace)

    await ha.speak()
    ha.switch("Keep listening", True)
    await asyncio.sleep(0.1)
    await ha.status("finished")
    await asyncio.sleep(0.3)
    task = ha.announce(chime="")
    await ha.until("tts")
    await ha.status("playing")
    await asyncio.sleep(1.2)
    check("Keep listening, announcement while waiting: replaces it", ha.count("start") == 0 and ha.leds()[-1] == REPLY, ha.trace)
    await ha.status("finished")
    await asyncio.wait_for(task, 2)
    await ha.rest()


asyncio.run(asyncio.wait_for(main(), 300))
raise SystemExit(bool(failed))

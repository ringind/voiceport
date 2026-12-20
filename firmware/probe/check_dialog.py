"""Spielt HA gegen dialog.yaml und prüft LED, Stopp-Wort, Satellit und Rückfragen."""

import asyncio
import re
import time

from aioesphomeapi import APIClient, MediaPlayerInfo, VoiceAssistantEventType as E, VoiceAssistantFeature as F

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
    """Ablauf in der Reihenfolge, in der er am Gerät ankommt."""

    def __init__(self):
        self.trace = []
        self.ids = []
        self.urls = []

    async def connect(self):
        self.client = client = APIClient("127.0.0.1", 16054, None)
        await client.connect(login=True)
        entities, [self.action] = await client.list_entities_services()
        self.players = [e for e in entities if isinstance(e, MediaPlayerInfo)]
        self.keys = {e.name: e.key for e in entities}
        client.subscribe_service_calls(self._event)
        client.subscribe_logs(self._log, log_level=5)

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
        elif "CHIME" in text:
            self.trace.append("chime")

    async def until(self, item, count=1, timeout=8):
        end = time.monotonic() + timeout
        while self.count(item) < count:
            if time.monotonic() > end:
                raise TimeoutError(f"{item} fehlt in {self.trace}")
            await asyncio.sleep(0.01)

    def count(self, item):
        return sum(x == item or (isinstance(x, tuple) and x[0] == item) for x in self.trace)

    def leds(self):
        return [x for x in self.trace if isinstance(x, int)]

    def announce(self, url=URL, chime=CHIME, conversation=False):
        """Wie HA: wartet auf die Fertigmeldung des Geräts."""
        self.trace.clear()
        return asyncio.create_task(
            self.client.send_voice_assistant_announcement_await_response(
                url, 20, "Ansage", start_conversation=conversation, preannounce_media_id=chime
            )
        )

    def wake(self):
        self.client.button_command(self.keys["wake"])

    def switch(self, name, on):
        self.client.switch_command(self.keys[name], on)

    def send(self, kind, **data):
        self.client.send_voice_assistant_event(kind, data)

    async def status(self, value, index=-1):
        result = await self.client.execute_service(
            self.action,
            {"id": self.ids[index], "status": value},
            return_response=False,
        )
        return result.success

    async def think(self):
        """Dialog bis zum frühen Start: Der Agent schreibt noch, die Antwort ist schon abrufbar."""
        self.trace.clear()
        self.wake()
        await self.until("start")
        for kind, data in (
            (E.VOICE_ASSISTANT_RUN_START, {"url": URL}),
            (E.VOICE_ASSISTANT_STT_START, {}),
            (E.VOICE_ASSISTANT_STT_VAD_START, {}),
            (E.VOICE_ASSISTANT_STT_VAD_END, {}),
            (E.VOICE_ASSISTANT_STT_END, {"text": "Frage"}),
            (E.VOICE_ASSISTANT_INTENT_START, {}),
            (E.VOICE_ASSISTANT_INTENT_PROGRESS, {"tts_start_streaming": "1"}),
        ):
            self.send(kind, **data)
            await asyncio.sleep(0.03)
        await self.until("tts")

    async def written(self, follow_up=False):
        """Der Agent ist fertig."""
        for kind, data in (
            (
                E.VOICE_ASSISTANT_INTENT_END,
                {
                    "conversation_id": "gespraech",
                    "continue_conversation": str(int(follow_up)),
                },
            ),
            (E.VOICE_ASSISTANT_TTS_START, {"text": "Antwort"}),
            (E.VOICE_ASSISTANT_TTS_END, {"url": URL}),
            (E.VOICE_ASSISTANT_RUN_END, {}),
        ):
            self.send(kind, **data)
            await asyncio.sleep(0.03)
        await asyncio.sleep(0.2)

    async def speak(self, follow_up=False, start=True, starts=1, pause=0.03):
        """Dialog bis zur übergebenen Antwort."""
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
            (E.VOICE_ASSISTANT_STT_END, {"text": "Frage"}),
            (E.VOICE_ASSISTANT_INTENT_START, {}),
            (
                E.VOICE_ASSISTANT_INTENT_END,
                {
                    "conversation_id": "gespraech",
                    "continue_conversation": str(int(follow_up)),
                },
            ),
            (E.VOICE_ASSISTANT_TTS_START, {"text": "Antwort"}),
            (E.VOICE_ASSISTANT_TTS_END, {"url": URL}),
            (E.VOICE_ASSISTANT_RUN_END, {}),
        ):
            self.send(kind, **data)
            await asyncio.sleep(pause)
        await self.until("tts", before + 1)


WAKE = ("start", "", "Okay Nabu")
AGAIN = ("start", "gespraech", "Okay Nabu")
TURN = (WAIT, LISTEN, THINK, REPLY, "tts")


async def main():
    ha = Ha()
    await ha.connect()

    await ha.speak()
    await ha.status("accepted")
    await asyncio.sleep(0.3)
    check("LED bleibt in der Warteschlange auf Antwort", ha.trace[-1] == "tts", ha.trace)
    await ha.status("playing")
    await ha.until("STOPWORD on")
    await asyncio.sleep(0.3)
    check("Während der Ausgabe nicht bereit", IDLE not in ha.trace and "ready" not in ha.trace, ha.trace)
    await ha.status("finished")
    await asyncio.sleep(0.3)
    ha.trace.sort(key=lambda x: x == IDLE)  # „ready“ und Log kommen auf verschiedenen Wegen
    tail = ha.trace[6:]
    check("Normaler Dialog: Folge", ha.trace[:6] == [WAKE, *TURN], ha.trace)
    check("Normaler Dialog: Ende", sorted(map(str, tail)) == sorted(map(str, ["STOPWORD on", "STOPWORD off", "ready", IDLE])), tail)

    # Ab hier steht die Gesprächs-ID im Gerät, ESPHome vergisst sie erst nach 5 Minuten.
    await ha.speak(follow_up=True)
    await ha.status("playing")
    await ha.until("STOPWORD on")
    check("Rückfrage wartet auf das Ende", ha.count("start") == 1, ha.trace)
    await ha.status("finished")
    await ha.until("start", 2)
    check("Rückfrage: gleiche ID und gleiches Wake Word", [x for x in ha.trace if isinstance(x, tuple)] == [AGAIN, AGAIN], ha.trace)
    check("Rückfrage: erst bereit, dann neuer Lauf", ha.trace.index("ready") < len(ha.trace) - 1 - ha.trace[::-1].index(AGAIN), ha.trace)
    check("Rückfrage: LED ohne Ruhe dazwischen", IDLE not in ha.trace, ha.trace)
    await ha.speak(start=False, starts=2)
    await ha.status("playing")
    await asyncio.sleep(0.2)
    check("Rückfrage: LED zeigt auch die zweite Antwort", ha.leds()[-1] == REPLY, ha.trace)
    await ha.status("finished")
    await ha.until(IDLE)
    await asyncio.sleep(0.3)
    check("Rückfrage beantwortet: keine weitere", ha.count("start") == 2 and ha.count("ready") == 2, ha.trace)
    check("Rückfrage: LED-Folge", ha.leds() in ([2, 3, 4, 5, 2, 3, 4, 5, 1], [2, 3, 4, 5, 2, 3, 4, 5, 1, 5, 1]), ha.leds())

    await ha.speak(follow_up=True)
    await ha.status("finished")
    await ha.until("start", 2)
    ha.send(E.VOICE_ASSISTANT_RUN_START, url=URL)
    ha.send(E.VOICE_ASSISTANT_STT_START)
    await ha.until(WAIT, 2)
    ha.send(E.VOICE_ASSISTANT_ERROR, code="stt-no-text-recognized", message="x")
    ha.send(E.VOICE_ASSISTANT_RUN_END)
    await ha.until(IDLE)
    check("Rückfrage ohne Antwort: Ruhe ohne Fehler", ERROR not in ha.trace, ha.trace)

    for playing in (True, False):
        where = "bei Ausgabe" if playing else "in der Warteschlange"
        await ha.speak(follow_up=True)
        await ha.status("playing" if playing else "accepted")
        await asyncio.sleep(0.1)
        ha.wake()
        await ha.until("stop")
        await ha.until(IDLE)
        await asyncio.sleep(0.2)
        check(f"Stopp {where}: sofort bereit, keine Rückfrage", ha.count("ready") == 1 and ha.count("start") == 1 and ERROR not in ha.trace, ha.trace)
        check(f"Stopp {where}: Stopp-Wort aus", ha.count("STOPWORD on") == ha.count("STOPWORD off") == int(playing), ha.trace)
        check(f"Stopp {where}: späte Meldung angenommen", await ha.status("playing"))
        if playing:
            check("Endmeldung nach Stopp angenommen", await ha.status("stopped"))
            await asyncio.sleep(0.2)
            check("Endmeldung nach Stopp ohne zweite Freigabe", ha.count("ready") == 1 and ha.count("stop") == 1, ha.trace)
        else:
            await asyncio.sleep(1.7)
            check("Späte Meldung verlängert die Frist nicht", not await ha.status("stopped"))
            check("Frist nach Stopp: kein Fehler, keine zweite Freigabe", ERROR not in ha.trace and ha.count("ready") == 1, ha.trace)

    await ha.speak()
    await ha.status("playing")
    ha.wake()
    await ha.until(IDLE)
    await ha.speak()
    check("Neue Frage vor der Endmeldung: alte ID ungültig", not await ha.status("stopped", -2))
    check("Neue Frage: Antwort läuft weiter", await ha.status("playing") and "ready" not in ha.trace, ha.trace)
    await ha.status("finished")
    await ha.until(IDLE)

    await ha.speak(follow_up=True)
    await ha.status("stopped")
    await ha.until(IDLE)
    await asyncio.sleep(0.2)
    check("Stopp am Player: keine Rückfrage, kein Fehler", ha.count("start") == 1 and ERROR not in ha.trace, ha.trace)

    for end in ("error", "timeout"):
        await ha.speak(follow_up=True)
        if end == "error":
            await ha.status("error")
        await ha.until(ERROR)
        begin = time.monotonic()
        await ha.until(IDLE)
        check(f"Fehler ({end}): 1 s Fehleranzeige, dann Ruhe", 0.8 < time.monotonic() - begin < 1.4, ha.trace)
        check(f"Fehler ({end}): bereit, keine Rückfrage", ha.count("ready") == 1 and ha.count("start") == 1, ha.trace)

    # HA beantwortet einfache Befehle selbst. Alles kommt, während das Mikrofon noch schließt.
    for follow_up in (False, True):
        await ha.speak(follow_up, pause=0)
        await ha.status("accepted")
        await ha.status("playing")
        await ha.until("STOPWORD on")
        await asyncio.sleep(0.4)
        check("Schnelle Antwort: ein Auftrag, hält", ha.count("tts") == 1 and "ready" not in ha.trace and ha.trace[-1] != IDLE, ha.trace)
        await ha.status("finished")
        if follow_up:
            await ha.until("start", 2)
            ha.send(E.VOICE_ASSISTANT_ERROR, code="stt-no-text-recognized", message="x")
            ha.send(E.VOICE_ASSISTANT_RUN_END)
        await ha.until(IDLE)
        check("Schnelle Antwort: Ende", ha.count("ready") == 1 and ha.count("start") == 1 + follow_up and ERROR not in ha.trace, ha.trace)
    await ha.speak(pause=0)
    ha.wake()
    await ha.until("stop")
    await ha.until(IDLE)
    check("Schnelle Antwort: Stopp beim Schließen des Mikrofons", ha.count("ready") == 1 and ha.count("start") == 1, ha.trace)
    await ha.status("stopped")

    for follow_up in (False, True):
        await ha.think()
        check("Früher Start: Auftrag und LED vor dem Ende des Agenten", ha.leds()[-1] == REPLY, ha.trace)
        await ha.status("accepted")
        await ha.status("playing")
        await ha.until("STOPWORD on")
        await ha.written(follow_up)
        check("Früher Start: genau ein Auftrag, kein Stopp", ha.count("tts") == 1 and ha.count("stop") == 0, ha.trace)
        check("Früher Start: hält bis zur Endmeldung", "ready" not in ha.trace and ha.trace[-1] != IDLE, ha.trace)
        await ha.status("finished")
        await ha.until("ready")
        if follow_up:
            await ha.until("start", 2)
            ha.send(E.VOICE_ASSISTANT_ERROR, code="stt-no-text-recognized", message="x")
            ha.send(E.VOICE_ASSISTANT_RUN_END)
        await ha.until(IDLE)
        check("Früher Start: Rückfrage wie sonst", ha.count("start") == 1 + follow_up and ha.count("ready") == 1, ha.trace)
        check("Früher Start: Stopp-Wort am Ende aus", [x for x in ha.trace if str(x).startswith("STOPWORD")][-1] == "STOPWORD off", ha.trace)

    await ha.think()
    await ha.status("playing")
    ha.wake()
    await ha.until("abort")
    ha.send(E.VOICE_ASSISTANT_RUN_END)
    await ha.until("stop")
    await ha.until(IDLE)
    check("Stopp, während der Agent schreibt: ein Stopp, Ruhe", ha.count("stop") == 1 and ERROR not in ha.trace and ha.count("start") == 1, ha.trace)
    await ha.status("stopped")

    await ha.think()
    await ha.status("playing")
    ha.wake()
    await ha.until("abort")
    await ha.written()
    await ha.until(IDLE)
    # TTS_END nach dem Stopp hält das Gerät noch einmal kurz, die zweite Fertigmeldung ist für HA folgenlos.
    check("Stopp knapp vor dem Ende des Agenten: bereit", ha.count("stop") == 1 and ha.count("ready") in (1, 2), ha.trace)
    await ha.status("stopped")

    await ha.think()
    await ha.status("error")
    await ha.written(True)
    await ha.until(IDLE)
    check("Früher Start abgelehnt: bereit, keine Rückfrage", ha.count("ready") == 1 and ha.count("start") == 1 and ERROR in ha.trace, ha.trace)

    await ha.think()
    await ha.status("playing")
    ha.send(E.VOICE_ASSISTANT_ERROR, code="intent-failed", message="x")
    ha.send(E.VOICE_ASSISTANT_RUN_END)
    await ha.until("stop")
    await ha.until(IDLE)
    check("Agent scheitert nach dem Start: Antwort gestoppt, Fehleranzeige", ERROR in ha.trace, ha.trace)
    await ha.status("stopped")

    flags = (await ha.client.device_info()).voice_assistant_feature_flags
    check("Gerät meldet Ansagen und Gespräche", flags & F.ANNOUNCE and flags & F.START_CONVERSATION, flags)
    check("Stummer Player ist in HA nicht sichtbar", not ha.players, ha.players)

    for url, chime in ((URL, CHIME), (MEDIA, "")):
        task = ha.announce(url, chime)
        await ha.until("tts")
        check("Ansage: Adresse übergeben, Hinweiston am Gerät", ha.urls[-1] == url and ha.count("chime") == bool(chime), ha.trace)
        await ha.status("accepted")
        await ha.status("playing")
        await ha.until("STOPWORD on")
        await asyncio.sleep(0.3)
        check("Ansage: HA wartet, LED antwortet", not task.done() and ha.leds() == [REPLY], ha.trace)
        await ha.status("finished")
        await asyncio.wait_for(task, 2)
        await ha.until(IDLE)
        await asyncio.sleep(0.2)
        check("Ansage: Ende ohne Zuhören", ha.count("start") == 0 and ha.count("tts") == 1 and ha.count("stop") == 0 and "STOPWORD off" in ha.trace, ha.trace)

    task = ha.announce(conversation=True)
    await ha.until("tts")
    await ha.status("playing")
    await asyncio.sleep(0.3)
    check("Gespräch: hört erst nach der Ansage zu", ha.count("start") == 0, ha.trace)
    await ha.status("finished")
    await asyncio.wait_for(task, 2)
    await ha.speak(start=False)
    check("Gespräch: Antwort des Agenten übergeben", ha.count("tts") == 2, ha.trace)
    await ha.status("finished")
    await ha.until(IDLE)

    for status in ("wake", "error", "timeout"):
        task = ha.announce(conversation=True)
        await ha.until("tts")
        if status == "wake":
            await ha.status("playing")
            ha.wake()
            await ha.until("stop")
        elif status == "error":
            await ha.status("error")
        await asyncio.wait_for(task, 4)
        await ha.until(IDLE)
        await asyncio.sleep(0.2)
        check(f"Gespräch, {status}: HA frei, kein Zuhören", ha.count("start") == 0 and (ERROR in ha.trace) == (status != "wake"), ha.trace)

    await ha.speak()
    await ha.status("playing")
    task = ha.announce(chime="")
    await ha.until("tts")
    check("Ansage während einer Antwort löst sie ab", ha.count("stop") == 1 and not await ha.status("stopped", -2), ha.trace)
    await ha.status("playing")
    await asyncio.sleep(0.3)
    check("Ansage während einer Antwort: hält", not task.done() and IDLE not in ha.trace, ha.trace)
    await ha.status("finished")
    await asyncio.wait_for(task, 2)
    await ha.until(IDLE)

    ha.switch("mute", True)
    task = ha.announce(conversation=True)
    await ha.until("tts")
    await ha.status("finished")
    await asyncio.wait_for(task, 2)
    await ha.until(IDLE)
    check("Gespräch bei stummem Mikrofon: nur die Ansage", ha.count("start") == 0, ha.trace)
    ha.switch("mute", False)

    await ha.speak()
    check("Danach wieder normaler Ablauf", ha.count("tts") == 1, ha.trace)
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
    check("Fehler vor der Antwort: Anzeige, kein Auftrag", ERROR in ha.trace and "tts" not in ha.trace, ha.trace)

    await ha.speak(follow_up=True)
    ha.switch("mute", True)
    await asyncio.sleep(0.1)
    await ha.status("finished")
    await ha.until(IDLE)
    check("Stumm geschaltet: keine Rückfrage", ha.count("start") == 1, ha.trace)
    ha.switch("mute", False)

    await ha.speak(follow_up=True)
    await ha.status("playing")
    await ha.until("STOPWORD on")
    ha.switch("timer", True)
    await asyncio.sleep(0.1)
    await ha.status("finished")
    await ha.until(IDLE)
    check("Timer klingelt: Stopp-Wort bleibt an, keine Rückfrage", "STOPWORD off" not in ha.trace and ha.count("start") == 1, ha.trace)
    ha.switch("timer", False)

    await ha.speak()
    await ha.status("playing")
    await ha.client.disconnect()
    await asyncio.sleep(0.5)
    ha = Ha()
    await ha.connect()
    await ha.speak()
    check("Nach Verbindungsabbruch: neuer Dialog möglich", await ha.status("playing"))
    await ha.status("finished")
    await ha.until(IDLE)
    check("Skript der Basis hat das Stopp-Wort nie geschaltet", "BASIS STOPWORD" not in ha.trace)
    await ha.client.disconnect()
    print("Fehlgeschlagen:", failed)


asyncio.run(asyncio.wait_for(main(), 150))
raise SystemExit(bool(failed))

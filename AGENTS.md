# VoicePort
"continue" or "weitermachen" (also with a trailing apostrophe) starts exactly one unit of work. The goal is external Assist output without internal speech, with a selectable player, an own HA speech volume and resuming at the old volume. Protect existing sessions.

**Language:** English is the main language since 2026-12-20 (Daniel's decision). Write docs, code comments, commit messages, pull requests and release texts in English. Maintain German translations only of README.md (README.de.md), CHANGELOG.md and firmware/README.md (both in docs/de/), in the same change. The other files in docs/de/ are the state of 0.8.0 and are not updated. UI texts: `translations/en.json` first, then `de.json`. Messages to Daniel stay in German.

1. Run python next.py in the project root, or read STATUS.md and only the card named there under steps/. Stop at END. Check and preserve existing changes.
2. Load only relevant symbols, short excerpts and targeted tests. Do not read the complete roadmap, chat history, build logs or upstream trees. Guideline per round: 3000 input tokens of project context, 1 change plus test. If the scope is larger, do the smallest testable part and record the rest under the same ID.
3. Implement changes directly. Do not store real credentials, audio data or signed URLs. Only flash devices with approval. Follow the HA rules in docs/HA.md for the integration.
4. Overwrite STATUS.md before finishing, at most 8 lines. First line only the two-digit next ID according to the card, keep the current ID if blocked or partly done. Below it the result, relevant paths/symbols, test command and result, open points and a precise re-entry point. Record lasting decisions with the respective module. Only advance after passed acceptance. After an interruption, check existing work and create nothing twice.
5. Run python next.py as a check. Report the result, test, next ID or blocker in German in at most 4 lines. Stop.

"""Zeigt die aktuelle Arbeitseinheit ohne Zustandsänderung."""
from pathlib import Path

root = Path(__file__).resolve().parent
state = (root / "STATUS.md").read_text(encoding="utf-8")
step = state.split("\n", 1)[0].strip()
if step == "ENDE":
    print(state)
elif len(step) == 2 and step.isdecimal():
    print(state, (root / "steps" / f"{step}.md").read_text(encoding="utf-8"))
else:
    raise SystemExit("STATUS.md prüfen. Ungültige ID.")

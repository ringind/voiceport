"""Makes listening.flac: two soft rising notes. Needs the program flac."""

import array
import math
from pathlib import Path
import subprocess

RATE = 48000
NOTES = (587.3, 880.0)  # Hz
LENGTH = 0.09  # Seconds of each note
LEVEL = 0.12  # Share of the full level, the other sounds are much louder

samples = array.array("h")
count = round(RATE * LENGTH)
for note in NOTES:
    for i in range(count):
        fade = math.sin(math.pi * i / count) ** 2
        samples.append(round(32767 * LEVEL * fade * math.sin(2 * math.pi * note * i / RATE)))
target = Path(__file__).with_name("listening.flac")
subprocess.run(
    ["flac", "--silent", "--force", "--best", "--endian=little", "--sign=signed", "--channels=1", "--bps=16",
     f"--sample-rate={RATE}", "-", f"--output-name={target}"],
    input=samples.tobytes(), check=True,
)

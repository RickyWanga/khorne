#!/usr/bin/env python3
"""Writes down what is said in the film, for whoever watches it without its sound: build/film/khorne.srt."""
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
clock = (HERE / "main.blood").read_text().split("SAID", 1)[1].split("pub const END", 1)[0]
lines = dict(l.split(None, 1) for l in (HERE / "lines.txt").read_text().splitlines() if l.strip() and not l.startswith("#"))
said = [(name, int(at)) for name, at in re.findall(r'\("(\w+)", (\d+)\)', clock)]


def stamp(ms):
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


out = []
for i, (name, at) in enumerate(said):
    long = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=duration", "-of", "csv=p=0", HERE / "voice" / f"{name}.flac"], capture_output=True, text=True, check=True).stdout
    # It stays for a moment, but not into the next one. A sentence has a line of its own when both would not fit on one.
    end = min(at + int(float(long) * 1000) + 500, said[i + 1][1] - 40 if i + 1 < len(said) else 10 ** 9)
    text = lines[name].strip()
    if len(text) > 42:
        text = re.sub(r"(?<=[.?]) ", "\n", text, count=1)
    out.append(f"{i + 1}\n{stamp(at)} --> {stamp(end)}\n{text}\n")
(to := HERE.parent / "build" / "film" / "khorne.srt").write_text("\n".join(out))
print(to)

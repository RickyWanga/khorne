#!/usr/bin/env python3
"""Takes a recording of film/lines.txt apart into its lines, and says how well it was spoken.

    python3 film/cut.py TAKE.wav [OUT_FOLDER]     OUT_FOLDER/NAME.wav for each line, and words.json: when each word is said

Needs faster-whisper, librosa and soundfile."""
import difflib
import json
import re
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile
from faster_whisper import WhisperModel

NUMBERS = {"11": "eleven", "9": "nine", "1586": "fifteen eightysix", "corn": "khorne", "korn": "khorne", "corne": "khorne", "korne": "khorne"}


def plain(text):
    words = re.sub(r"[^a-z0-9 ]", "", text.lower().replace("-", "")).split()
    return [w for x in words for w in NUMBERS.get(x, x).split()]


take = Path(sys.argv[1])
lines = [l.split(None, 1) for l in (Path(__file__).parent / "lines.txt").read_text().splitlines() if l.strip() and not l.startswith("#")]
wave, rate = soundfile.read(take)
wave = wave if wave.ndim == 1 else wave.mean(1)
ear = WhisperModel("Systran/faster-whisper-small.en", device="cpu", compute_type="int8", cpu_threads=12)


def hear(sound):
    """The words in it, and when each begins and ends."""
    heard = ear.transcribe(librosa.resample(sound.astype("float32"), orig_sr=rate, target_sr=16000), word_timestamps=True, language="en",
                           beam_size=5, initial_prompt="Khorne. Hermes agents. Written in Blood.", vad_filter=False)[0]
    return [(p, w.start, w.end) for s in heard for w in s.words for p in plain(w.word)]


said = hear(wave)
want = [(p, i) for i, (_, text) in enumerate(lines) for p in plain(text)]
match = difflib.SequenceMatcher(None, [w[0] for w in want], [s[0] for s in said], autojunk=False)
at = {}
for a, b, n in match.get_matching_blocks():
    for k in range(n):
        at.setdefault(want[a + k][1], []).append(said[b + k])
print(f"{take.name}: {len(wave) / rate:.1f} s, {match.ratio():.3f} of it understood")

# Where nothing is said: the loudness of each hundredth of a second.
hop = rate // 100
loud = np.array([np.sqrt((wave[i:i + hop] ** 2).mean()) for i in range(0, len(wave) - hop, hop)])
floor = max(np.percentile(loud, 10) * 2.5, 0.004)


def edge(t, step):
    """From within a word to where it is quiet for a tenth of a second."""
    i = min(max(int(t * 100), 0), len(loud) - 1)
    while 0 < i < len(loud) - 1:
        near = loud[i:i + 10] if step > 0 else loud[max(i - 9, 0):i + 1]
        if near.max() < floor:
            break
        i += step
    return i / 100


out, words = Path(sys.argv[2]) if len(sys.argv) > 2 else None, {}
if out:
    out.mkdir(parents=True, exist_ok=True)
for i, (name, text) in enumerate(lines):
    if i not in at:
        print(f"  {name:9} MISSING")
        continue
    got = at[i]
    a, b = max(edge(got[0][1] + 0.05, -1) - 0.03, 0), min(edge(got[-1][2] - 0.05, 1) + 0.12, len(wave) / rate)
    # Sometimes the voice says something twice. Listening to the piece alone tells whether it begins with that.
    again = hear(wave[int(a * rate):int(b * rate)])
    first = next((n for n in range(len(again)) if [w[0] for w in again[n:n + 2]] == plain(text)[:2]), 0)
    if first > 0:
        a = max(edge(a + again[first][1] + 0.05, -1) - 0.03, 0)
        again = [(w, s - (again[first][1] - 0.03), e - (again[first][1] - 0.03)) for w, s, e in again[first:]]
        got = [(w, a + s, a + e) for w, s, e in again]
        print(f"  {name:9} began with something else, which was cut off")
    piece = wave[int(a * rate):int(b * rate)].copy()
    ramp = int(0.012 * rate)
    piece[:ramp] *= np.linspace(0, 1, ramp)
    piece[-ramp * 4:] *= np.linspace(1, 0, ramp * 4)
    tone = librosa.yin(piece, fmin=55, fmax=260, sr=rate)
    strong = librosa.feature.rms(y=piece, hop_length=512)[0]
    tone = np.median(tone[:len(strong)][strong[:len(tone)] > strong.max() * 0.25])
    words[name] = {"length": round(len(piece) / rate, 3), "words": [(w, round(s - a, 2), round(e - a, 2)) for w, s, e in got]}
    print(f"  {name:9} {len(piece) / rate:5.2f} s  {tone:4.0f} Hz  {20 * np.log10(np.sqrt((piece ** 2).mean())):5.1f} dB  {len(got)}/{len(plain(text))} words")
    if out:
        soundfile.write(out / f"{name}.wav", piece, rate)
if out:
    (out / "words.json").write_text(json.dumps(words, indent=1))

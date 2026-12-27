#!/usr/bin/env python3
"""Speaks single lines of film/lines.txt in the voice of those that are in film/voice/ already, for when words change.

    python3 film/again.py NAME... [--tries N]     film/voice/NAME.flac: the best of ten tries

A machine listens to each of them. All words have to be understood; then the best is the one that sounds most like the
others, is as low as they are, and goes down at its end, unless it is a question.
Needs qwen-tts (Qwen3-TTS, Apache 2.0), faster-whisper, librosa and a graphics card with some 6 GB."""
import argparse
import difflib
import re
from pathlib import Path

import librosa
import numpy as np
import soundfile
import torch
from faster_whisper import WhisperModel
from qwen_tts import Qwen3TTSModel

HERE = Path(__file__).parent
# Whose voice it is: these were spoken in one go, by voice.py.
VOICE = ["late", "champion", "yes", "inside", "open"]
NUMBERS = {"corn": "khorne", "korn": "khorne", "corne": "khorne", "korne": "khorne", "17th": "seventeenth", "8th": "eighth"}
# How low that voice is, in hertz, and how loud it speaks.
LOW, LOUD = 84, 10 ** (-20.5 / 20)

ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ask.add_argument("names", nargs="+")
ask.add_argument("--tries", type=int, default=10)
want = ask.parse_args()
lines = dict(l.split(None, 1) for l in (HERE / "lines.txt").read_text().splitlines() if l.strip() and not l.startswith("#"))


def plain(text):
    return [w for x in re.sub(r"[^a-z0-9 ]", "", text.lower().replace("-", "")).split() for w in NUMBERS.get(x, x).split()]


def loudness(wave):
    """Of where something is said, not of the silence between."""
    parts = librosa.feature.rms(y=wave, hop_length=256)[0]
    return np.sqrt((parts[parts > parts.max() * 0.1] ** 2).mean())


sound, rate = [], None
for name in VOICE:
    wave, rate = soundfile.read(HERE / "voice" / f"{name}.flac", dtype="float32")
    sound += [wave, np.zeros(int(0.45 * rate), "float32")]
sound = np.concatenate(sound)
model = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cuda:0", dtype=torch.bfloat16)
ear = WhisperModel("Systran/faster-whisper-small.en", device="cpu", compute_type="int8")
voice = model.create_voice_clone_prompt(ref_audio=(sound, rate), ref_text=" ".join(lines[n].strip() for n in VOICE))


def person(wave):
    print_ = model.model.extract_speaker_embedding(audio=librosa.resample(wave, orig_sr=rate, target_sr=24000), sr=24000).float().flatten()
    return print_ / print_.norm()


whose = person(sound)
for name in want.names:
    text, tries = lines[name].strip(), []
    for seed in range(want.tries):
        torch.manual_seed(1000 * seed + 7)
        waves, rate = model.generate_voice_clone(text=text, language="English", voice_clone_prompt=voice, max_new_tokens=400)
        wave = waves[0].astype("float32")
        heard = ear.transcribe(librosa.resample(wave, orig_sr=rate, target_sr=16000), language="en", beam_size=5, initial_prompt="Khorne. Hermes agents. Written in Blood.")[0]
        words = difflib.SequenceMatcher(None, plain(text), plain(" ".join(s.text for s in heard))).ratio()
        like = float(person(wave) @ whose)
        tone, said, _ = librosa.pyin(wave, fmin=55, fmax=220, sr=rate)
        tone = tone[said & ~np.isnan(tone)]
        # Some are so hoarse that they have no tone to speak of. Nobody can tell how those end, so others are better.
        low, end = (np.median(tone), np.median(tone[-10:])) if len(tone) > 5 else (0, 0)
        rises = 0 if text.endswith("?") else max(end - low, 0)
        tries.append((1 - words, 100 * (1 - like) + 0.12 * min(abs(low - LOW), 20) + 0.3 * rises, seed, wave))
        print(f"  {name:9} {seed:2}  {len(wave) / rate:5.2f} s  {words:.2f} understood  {like:.3f} alike  {f'{low:.0f} Hz, {end:.0f} at the end' if low else 'hoarse'}", flush=True)
    _, _, seed, wave = min(tries, key=lambda t: t[:2])
    # Without the silence around it, and as loud as the others.
    parts = librosa.feature.rms(y=wave, hop_length=256)[0]
    on = np.where(parts > parts.max() * 0.05)[0] * 256
    wave = wave[max(on[0] - int(0.02 * rate), 0):on[-1] + int(0.12 * rate)]
    wave = wave * min(LOUD / loudness(wave), 0.8 / np.abs(wave).max())
    ramp = int(0.012 * rate)
    wave[:ramp] *= np.linspace(0, 1, ramp)
    wave[-4 * ramp:] *= np.linspace(1, 0, 4 * ramp)
    soundfile.write(HERE / "voice" / f"{name}.flac", wave, rate)
    print(f"{name}: number {seed}, {len(wave) / rate:.2f} s")

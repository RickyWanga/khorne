#!/usr/bin/env python3
"""Speaks film/lines.txt with a voice that is made up from its description, so that it is nobody's.

    python3 film/voice.py OUT_FOLDER [SEED...]     OUT_FOLDER/SEED.wav: all lines in one go, once for each seed
    python3 film/cut.py OUT_FOLDER/SEED.wav        takes one of them apart into its lines

Needs qwen-tts (Qwen3-TTS, Apache 2.0) and a graphics card with some 6 GB."""
import sys
from pathlib import Path

import soundfile
import torch
from qwen_tts import Qwen3TTSModel

VOICE = ("A man in his fifties with a deep, dry, gravelly British voice, close to the microphone. Unhurried and matter of fact, "
         "like the narrator of a dark film trailer who finds all of this slightly amusing. Low pitch, clear consonants, no shouting. "
         "He leaves a long pause after every line.")

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
lines = [l.split(None, 1)[1].strip() for l in (Path(__file__).parent / "lines.txt").read_text().splitlines() if l.strip() and not l.startswith("#")]
model = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cuda:0", dtype=torch.bfloat16)
for seed in map(int, sys.argv[2:] or ["1586"]):
    # All of it at once, so that it stays one and the same person.
    torch.manual_seed(seed)
    waves, rate = model.generate_voice_design(text="\n\n".join(lines), language="English", instruct=VOICE, max_new_tokens=2400)
    soundfile.write(out / f"{seed}.wav", waves[0], rate)
    print(f"{seed}: {len(waves[0]) / rate:.1f} s", flush=True)

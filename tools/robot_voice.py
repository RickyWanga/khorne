"""Speech for robots: each letter is a tone. The sandbox's Hermes understands it and speaks it, the robot does both as well, and
so it can be tried whether khorne hears and says the right words, without a service, a microphone or a loudspeaker.

    robot_voice.py ear FILE.wav OUT.txt      writes down what is said in a recording
    robot_voice.py mouth TEXT.txt OUT.wav    says something
"""
import array
import math
import sys
import wave
from pathlib import Path

LETTERS = "abcdefghijklmnopqrstuvwxyz0123456789.,?!'-:;()"
LOW, STEP = 400, 60
# How long a letter sounds and is followed by nothing, in thousandths of a second. Between words there is more of that.
SOUND, GAP, BLANK = 30, 10, 60


def tones(text, rate=16000, faster=1.0):
    """`text` as sound, in samples of 16 bit."""
    out = array.array("h")
    nothing = lambda ms: out.extend([0] * int(rate * ms / faster / 1000))
    for c in text.lower():
        if c not in LETTERS:
            nothing(BLANK)
            continue
        step = 2 * math.pi * (LOW + STEP * LETTERS.index(c)) / rate
        out.extend(int(9000 * math.sin(step * i)) for i in range(int(rate * SOUND / faster / 1000)))
        nothing(GAP)
    return out.tobytes()


def letters(pcm, rate=16000, faster=1.0):
    """What was said."""
    said = array.array("h")
    said.frombytes(pcm[:len(pcm) // 2 * 2])
    frame = max(int(rate * 5 / faster / 1000), 8)
    loud = [max(map(abs, said[i:i + frame])) > 2000 for i in range(0, len(said) - frame, frame)]
    out, i, quiet = [], 0, 0
    while i < len(loud):
        if not loud[i]:
            quiet += 1
            i += 1
            continue
        if quiet * 5 > GAP + BLANK / 2 and out:
            out.append(" ")
        quiet, begin = 0, i
        while i < len(loud) and loud[i]:
            i += 1
        a = said[begin * frame:i * frame]
        if (i - begin) * 5 < SOUND / 2:
            continue
        # Which of the tones is in it most.
        def strength(n):
            k, x, y = 2 * math.cos(2 * math.pi * (LOW + STEP * n) / rate), 0.0, 0.0
            for s in a:
                x, y = s + k * x - y, x
            return x * x + y * y - k * x * y
        out.append(LETTERS[max(range(len(LETTERS)), key=strength)])
    return " ".join("".join(out).split())


def written(text):
    """As one writes it: sentences begin with a capital."""
    out, first = [], True
    for c in text:
        out.append(c.upper() if first and c.isalpha() else c)
        if c.isalpha():
            first = False
        elif c in ".!?":
            first = True
    return "".join(out)


def save(path, text):
    """`text` as a recording."""
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(24000)
        f.writeframes(tones(text, 24000, 2.0))


def main(what, came, to):
    if what == "ear":
        with wave.open(came) as f:
            Path(to).write_text(written(letters(f.readframes(f.getnframes()), f.getframerate())))
    else:
        save(to, Path(came).read_text())


if __name__ == "__main__":
    main(*sys.argv[1:4])

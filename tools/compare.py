#!/usr/bin/env python3
"""Compares khorne with Hermes Desktop: how soon everything is on the screen, how much memory that takes, and how large
each of them is.

    tools/sandbox.py start
    tools/compare.py HERMES_DESKTOP [TIMES] [--still] [--loud]

HERMES_DESKTOP is the folder with its program, and TIMES how often each is opened (5).

They are opened in turn, on a screen nobody sees and as large as that, with the same Hermes behind them: the sandbox's,
with its made-up agents and chats. The first time of each does not count; after that the computer has their files at
hand. KHORNE_BIN names another khorne than build/khorne-release.

Everything is there when the picture is as it stays, but for a hundredth of it: somewhere a caret blinks. Memory is what
all processes of an app have together, and what they share counts once (PSS). Neither counts what a graphics card has.
Hermes Desktop ends its loading screen with an animation. With --still it is told that you want less motion, and then
leaves that out. With --loud khorne is in its other look, and not in the one it begins with.

What each looked like, in the start that took neither the longest nor the shortest, is kept as a film of sixty pictures a
second: build/compare/{khorne,hermes}.mp4. Needs what tools/robot.py needs, NumPy and FFmpeg.
"""
import json
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "compare"
WIDE, HIGH = 1440, 900
# How long each is watched, in seconds. Both are done well before that.
LONG = 8


def bare():
    """What a program gets to know of this computer: nothing of your Hermes, and none of your keys."""
    ends = ("_API_KEY", "_TOKEN", "_SECRET", "_PASSWORD", "_CREDENTIALS", "_ACCESS_KEY", "_PRIVATE_KEY", "_BASE_URL")
    return {k: v for k, v in os.environ.items() if not k.startswith(("HERMES", "_HERMES", "ELECTRON", "CLAUDE")) and not k.endswith(ends) and k not in ("DISPLAY", "VIRTUAL_ENV")} | {
        "WAYLAND_DISPLAY": robot.DISPLAY, "XDG_SESSION_TYPE": "wayland", "HOME": str(robot.HOME.parent), "HERMES_HOME": str(robot.HOME), "KHORNE_NO_PING": "1", "KHORNE_NO_UPDATE": "1"}


def khorne():
    (memory := OUT / "state" / "khorne").mkdir(parents=True, exist_ok=True)
    (memory / "window.json").write_text(json.dumps({"full": True, "look": "loud" if LOUD else "plain"}))
    return [os.environ.get("KHORNE_BIN", str(ROOT / "build" / "khorne-release"))], bare() | {"XDG_STATE_HOME": str(OUT / "state")}


def hermes():
    """As its own tests open it: with the Hermes that is there, and without its greeting for new users."""
    (user := OUT / "user").mkdir(parents=True, exist_ok=True)
    (user / "window-state.json").write_text(json.dumps({"x": 0, "y": 0, "width": WIDE, "height": HIGH, "isMaximized": True}))
    if not (seen := robot.HOME / "ui-preferences.json").exists():
        greeted = json.dumps({"firstTimeSplash": "seen", "renameSplash": "not_applicable"})
        seen.write_text(json.dumps({"version": 1, "generation": "e2e-seed", "revision": 1, "values": {"hermes.desktop.guidance.v1": greeted}}))
    return [str(DESKTOP / "Hermes"), "--disable-setuid-sandbox", "--password-store=basic", *(["--force-prefers-reduced-motion"] if STILL else [])], bare() | {
        "ELECTRON_OZONE_PLATFORM_HINT": "wayland", "HERMES_DESKTOP_USER_DATA_DIR": str(user), "HERMES_DESKTOP_IGNORE_EXISTING": "1",
        "HERMES_DESKTOP_HERMES_ROOT": str(sandbox.REAL / "hermes-agent"), "HERMES_DESKTOP_PYTHON": sandbox.python(), "HERMES_DESKTOP_SKIP_QUIT_CONFIRM": "1",
        "HERMES_DESKTOP_SKIP_PROTOCOL_REGISTRATION": "1", "HERMES_DESKTOP_CDP_PORT": "off", "HERMES_DISABLE_LAZY_INSTALLS": "1", "PYTHONDONTWRITEBYTECODE": "1", "GIT_NO_LAZY_FETCH": "1"}


def family(first):
    """A process and all that came from it."""
    children = {}
    for p in filter(str.isdigit, os.listdir("/proc")):
        try:
            children.setdefault(int(Path(f"/proc/{p}/stat").read_text().rsplit(")", 1)[1].split()[1]), []).append(int(p))
        except OSError:
            pass
    out, todo = [], [first]
    while todo:
        out.append(todo.pop())
        todo += children.get(out[-1], [])
    return out


def memory(of):
    """What they have together, in megabytes, and what each is called."""
    total, names = 0, []
    for p in of:
        try:
            has = {l.split(":")[0]: int(l.split()[1]) for l in Path(f"/proc/{p}/smaps_rollup").read_text().splitlines()[1:]}
            command = Path(f"/proc/{p}/cmdline").read_text(errors="replace")
        except OSError:
            continue
        size = (has["Pss"] + has["SwapPss"]) / 1000 * 1.024
        total += size
        kind = re.search(r"--type=([\w-]+)", command)
        names.append(f"{kind[1] if kind else Path(re.split(r'[ \0]', command)[0]).name} {size:.0f}")
    return total, names


class Eye:
    """Sees every picture of the screen that is not like the one before."""

    def __init__(self, screen):
        self.seen, self.screen = [], screen
        sink = screen.pipe.get_by_name("s")
        sink.set_property("emit-signals", True)
        sink.connect("new-sample", self.look)

    def look(self, sink):
        sample, now = sink.emit("pull-sample"), time.monotonic()
        buf = sample.get_buffer()
        picture = np.frombuffer(buf.extract_dup(0, buf.get_size()), np.uint8).reshape(HIGH, WIDE, 4)[..., :3]
        if not self.seen or (picture[::2, ::2] != self.seen[-1][1][::2, ::2]).any():
            self.seen.append((now, picture))
        return self.screen.Gst.FlowReturn.OK


def differs(a, b):
    """How much of a picture is another one, from 0 to 1."""
    return (np.abs(a[::2, ::2].astype(np.int16) - b[::2, ::2]).max(2) > 24).mean()


def opened(eye, command, env):
    """Opens one, watches it, and closes it: when it began to be seen, when it was all there, its memory, its pictures."""
    empty = eye.seen[-1][1]
    began = time.monotonic()
    log = OUT / f"{Path(command[0]).name}.log"
    app = subprocess.Popen(command, env=env, cwd=robot.HOME.parent, stdout=log.open("wb"), stderr=subprocess.STDOUT, start_new_session=True)
    time.sleep(LONG)
    has = memory(family(app.pid))
    pictures = [(t - began, p) for t, p in list(eye.seen) if t >= began]
    os.killpg(app.pid, signal.SIGTERM)
    try:
        app.wait(8)
    except subprocess.TimeoutExpired:
        os.killpg(app.pid, signal.SIGKILL)
        app.wait()
    time.sleep(1)
    eye.seen = eye.seen[-1:]
    last = pictures[-1][1] if pictures else empty
    if differs(last, empty) < 0.5:
        sys.exit(f"{Path(command[0]).name} did not open; what it said is in {log}")
    first = next(t for t, p in pictures if differs(p, empty) > 0.2)
    whole = pictures[-1][0]
    for t, p in reversed(pictures):
        if differs(p, last) > 0.01:
            break
        whole = t
    return first, whole, has, [(0.0, empty), *pictures]


def film(pictures, to):
    """Sixty pictures for each second, each as it was then."""
    out = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDE}x{HIGH}", "-r", "60", "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "10", "-pix_fmt", "yuv420p", to], stdin=subprocess.PIPE)
    at = 0
    for n in range(int(LONG * 60)):
        while at + 1 < len(pictures) and pictures[at + 1][0] <= (n + 0.5) / 60:
            at += 1
        out.stdin.write(pictures[at][1].tobytes())
    out.stdin.close()
    out.wait()


def main():
    screen = robot.Screen("compare")
    # Where nothing answers to it in either of them.
    screen.move(WIDE // 2, HIGH - 1)
    eye = Eye(screen)
    time.sleep(0.6)
    apps, runs = {"khorne": khorne(), "hermes": hermes()}, {"khorne": [], "hermes": []}
    for n in range(TIMES + 1):
        for name, (command, env) in apps.items():
            first, whole, has, pictures = opened(eye, command, env)
            print(f"{name:7} {'warming up' if n == 0 else f'{n} of {TIMES}   '}  seen after {first:5.2f} s, all of it after {whole:5.2f} s, {has[0]:5.0f} MB in {len(has[1])}: {', '.join(has[1])}", flush=True)
            if n > 0:
                runs[name].append((whole, first, has[0], len(has[1]), pictures))
    screen.close()
    sizes = {"khorne": Path(apps["khorne"][0][0]).stat().st_size + (Path(os.environ.get("WGPU_NATIVE", Path.home() / ".local" / "wgpu-native")) / "lib" / "libwgpu_native.so").stat().st_size,
             "hermes": sum(p.lstat().st_size for p in DESKTOP.rglob("*") if p.is_file())}
    out = {}
    for name, of in runs.items():
        of.sort(key=lambda r: r[0])
        middle = of[len(of) // 2]
        film(middle[4], OUT / f"{name}.mp4")
        out[name] = {"whole_s": round(statistics.median(r[0] for r in of), 3), "whole_all_s": [round(r[0], 3) for r in of], "seen_s": round(statistics.median(r[1] for r in of), 3),
                     "memory_mb": round(statistics.median(r[2] for r in of)), "processes": middle[3], "size_mb": round(sizes[name] / 1e6, 1), "filmed_s": round(middle[0], 3)}
    (OUT / "numbers.json").write_text(json.dumps(out, indent=1))
    print(f"\n{'':22}{'khorne':>12}{'Hermes Desktop':>18}")
    for what, key, unit in [("everything is there", "whole_s", "s"), ("memory", "memory_mb", "MB"), ("processes", "processes", ""), ("size on the disk", "size_mb", "MB")]:
        a, b = out["khorne"][key], out["hermes"][key]
        print(f"{what:22}{f'{a} {unit}':>12}{f'{b} {unit}':>18}{f'{b / a:.1f} times':>14}")


if __name__ == "__main__":
    if len(sys.argv) < 2 or not (Path(sys.argv[1]) / "Hermes").exists():
        sys.exit(__doc__)
    if "KHORNE_ROBOT" not in os.environ:
        # On a message bus of its own, so that nothing of this reaches your desktop. What its services have to say is kept.
        OUT.mkdir(parents=True, exist_ok=True)
        os.dup2(2, 9)
        os.dup2(os.open(OUT / "bus.log", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644), 2)
        os.execvpe("dbus-run-session", ["dbus-run-session", "--", sys.executable, "-u", *sys.argv], {**os.environ, "KHORNE_ROBOT": "1", "GIO_USE_VFS": "local"})
    os.dup2(9, 2)
    import numpy as np
    sys.path.insert(0, str(ROOT / "tools"))
    import robot
    import sandbox
    # Whoever stops this stops all that it has opened.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    STILL, LOUD = "--still" in sys.argv, "--loud" in sys.argv
    DESKTOP, TIMES = Path(sys.argv[1]).resolve(), next((int(a) for a in sys.argv[2:] if a.isdigit()), 5)
    shutil.which("ffmpeg") or sys.exit("FFmpeg is missing")
    OUT.mkdir(parents=True, exist_ok=True)
    robot.OUT, robot.SIZE, robot.POINTER = OUT, (WIDE, HIGH), False
    main()

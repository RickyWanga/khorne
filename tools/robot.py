#!/usr/bin/env python3
"""Uses khorne like a person would, on a GNOME compositor nobody sees.

    tools/robot.py                  all scenarios, on four sandboxes of their own, which are gone afterwards
    tools/sandbox.py start          first, for some of them: the disposable Hermes they are tried on
    tools/robot.py SCENARIO...      only these; pictures go to build/robot/

A scenario is played in the loud look, with ":plain" behind its name in the one that is called quiet on the window, and with ":ar" or another language in a khorne that speaks it; "all:ar"
are all of them. Some look for what khorne says in English, and only these may fail there. "talks#1 talks#2" plays the same one twice at once, to find
out what happens only now and then.

KHORNE_BIN names another program to try than build/khorne.

Each scenario runs build/khorne on `mutter --headless` with a D-Bus of its own, a few at the same time. It
moves the pointer, types, looks at the screen and asks the sandbox's gateway what has arrived. Where things
are khorne says itself, with `--tell`; what is clicked is still whatever lies there. Your
desktop and your Hermes are not touched. Needs mutter, PyGObject, GStreamer's PipeWire source and
ImageMagick; GTK 4 for what is dragged, and GNOME Shell and IBus for input methods.
"""
import asyncio
import contextlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import robot_voice

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "robot"
# Asked for each time, as a scenario may name another one for itself.
program = lambda: os.environ.get("KHORNE_BIN", str(ROOT / "build" / "khorne"))
HOME = ROOT / "build" / os.environ.get("KHORNE_BOX", "sandbox") / ".hermes"
SIZE = (1500, 960)
# Whether pictures show the pointer.
POINTER = True
DISPLAY = f"khorne-robot-{os.getpid()}"
KEYS = {"Enter": 0xFF0D, "Escape": 0xFF1B, "Ctrl": 0xFFE3, "Alt": 0xFFE9, "Shift": 0xFFE1, "Left": 0xFF51, "Up": 0xFF52, "Right": 0xFF53, "Down": 0xFF54,
        "PageUp": 0xFF55, "PageDown": 0xFF56, "Home": 0xFF50, "End": 0xFF57, "Backspace": 0xFF08, "Tab": 0xFF09, "F1": 0xFFBE,
        "Super": 0xFFEB, "dead acute": 0xFE51}
# A bus on which nothing is started but by those who are on it. The services of a desktop would do their work in your home.
BUS = """<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><type>session</type><listen>unix:tmpdir=/tmp</listen>
<policy context="default"><allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/></policy></busconfig>
"""
# A small green window with files that can be dragged out of it.
FILES = """import sys, gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk
def up(app):
    look = Gtk.CssProvider()
    look.load_from_data(b"window { background: #00c853; }", -1)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), look, 800)
    files = Gtk.DragSource(actions=Gdk.DragAction.COPY | Gdk.DragAction.MOVE)
    files.set_content(Gdk.ContentProvider.new_for_bytes("text/uri-list", GLib.Bytes(("\\r\\n".join(sys.argv[1:]) + "\\r\\n").encode())))
    window = Gtk.ApplicationWindow(application=app, default_width=110, default_height=110, decorated=False, child=Gtk.Label(label="files"))
    window.add_controller(files)
    window.present()
app = Gtk.Application(application_id="org.khorne.Files", flags=Gio.ApplicationFlags.NON_UNIQUE)
app.connect("activate", up)
app.run()
"""


class Screen:
    """The compositor: its picture, and a hand on its mouse and keyboard."""

    def __init__(self, name, look="loud", shell=False, language=""):
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gio, GLib, Gst
        self.Gio, self.GLib, self.Gst = Gio, GLib, Gst
        self.name, self.look_of_it, self.corner = name.replace(":", "-").replace("#", "-"), look, None
        name = self.name
        env = {**os.environ, "GSETTINGS_BACKEND": "memory"}
        for gone in ("DISPLAY", "WAYLAND_DISPLAY"):
            env.pop(gone, None)
        # The bar of the shell, which windows keep clear of.
        self.above = 32 if shell else 0
        self.language = language
        self.mutter = subprocess.Popen([*(["gnome-shell", "--headless"] if shell else ["mutter", "--headless", "--wayland", "--no-x11"]), "--wayland-display", DISPLAY, "--virtual-monitor", f"{SIZE[0]}x{SIZE[1]}"],
                                       env=env | (self.gnome() if shell else {}), stdout=open(OUT / f"{name}.mutter.log", "wb"), stderr=subprocess.STDOUT)
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.wait(lambda: self.owned("org.gnome.Mutter.RemoteDesktop") and self.owned("org.gnome.Mutter.ScreenCast"), 15, "the compositor")
        self.hand = self.call("RemoteDesktop", "/org/gnome/Mutter/RemoteDesktop", "", "CreateSession").unpack()[0]
        ident = self.bus.call_sync("org.gnome.Mutter.RemoteDesktop", self.hand, "org.freedesktop.DBus.Properties", "Get",
                                   GLib.Variant("(ss)", ("org.gnome.Mutter.RemoteDesktop.Session", "SessionId")), None, 0, 5000).unpack()[0]
        eye = self.call("ScreenCast", "/org/gnome/Mutter/ScreenCast", "", "CreateSession", GLib.Variant("(a{sv})", ({"remote-desktop-session-id": GLib.Variant("s", ident)},))).unpack()[0]
        self.stream = self.call("ScreenCast", eye, ".Session", "RecordMonitor", GLib.Variant("(sa{sv})", ("", {"cursor-mode": GLib.Variant("u", int(POINTER))}))).unpack()[0]
        node = []
        self.bus.signal_subscribe("org.gnome.Mutter.ScreenCast", "org.gnome.Mutter.ScreenCast.Stream", "PipeWireStreamAdded", self.stream, None, 0, lambda *a: node.append(a[5].unpack()[0]))
        self.call("RemoteDesktop", self.hand, ".Session", "Start")
        self.wait(lambda: node, 10, "the picture")
        Gst.init(None)
        self.pipe = Gst.parse_launch(f"pipewiresrc path={node[0]} always-copy=true keepalive-time=200 ! videoconvert ! video/x-raw,format=RGBA ! appsink name=s max-buffers=1 drop=true")
        self.pipe.set_state(Gst.State.PLAYING)
        # The mouse and the keyboard come into being with their first use, which no program gets to see.
        self.key("Shift")
        # In the shell this corner does something.
        self.move(*((SIZE[0] / 2, 500) if shell else (5, 5)))
        if shell:
            # It begins with a look at all windows, of which there are none.
            looks = lambda: self.bus.call_sync("org.gnome.Shell", "/org/gnome/Shell", "org.freedesktop.DBus.Properties", "Get", self.GLib.Variant("(ss)", ("org.gnome.Shell", "OverviewActive")), None, 0, 5000).unpack()[0]
            self.wait(looks, 10, "the shell")
            # As long as it still moves it does not listen.
            time.sleep(1.5)
            self.key("Escape")
            self.wait(lambda: not looks(), 5, "a free desktop")
            time.sleep(0.6)

    def gnome(self):
        """What GNOME Shell needs to be here in the place of the bare compositor: only the shell hands on what an input method
        says. It has a home, settings and buses of its own, and as its keyboards the made-up input method and one with dead keys."""
        box = OUT / f"{self.name}.gnome"
        shutil.rmtree(box, ignore_errors=True)
        for part in ("config/glib-2.0/settings", "cache", "data", "ibus"):
            (box / part).mkdir(parents=True)
        (box / "config/glib-2.0/settings/keyfile").write_text("""[org/gnome/desktop/input-sources]
sources=[('ibus', 'khorne-robot'), ('xkb', 'us+intl')]

[org/gnome/desktop/notifications]
show-banners=""" + str(self.name.startswith("raises")).lower() + """

[org/gnome/shell]
welcome-dialog-last-shown-version='99'

[org/gnome/mutter]
center-new-windows=true
""")
        about = lambda **all: "".join(f"<{k}>{v}</{k}>" for k, v in all.items())
        (box / "ibus/robot.xml").write_text("<component>" + about(name="org.khorne.Robot", description="Made up", exec=f"{sys.executable} {ROOT}/tools/robot_ime.py", version=1, author="nobody", license="MIT", homepage="https://example.org", textdomain="none",
                                            engines="<engine>" + about(name="khorne-robot", language="ja", license="MIT", author="nobody", layout="us", longname="Made up", description="Made up", rank=99) + "</engine>") + "</component>")
        return {"GSETTINGS_BACKEND": "keyfile", "HOME": str(box), "XDG_CONFIG_HOME": str(box / "config"), "XDG_CACHE_HOME": str(box / "cache"), "XDG_DATA_HOME": str(box / "data"),
                "DBUS_SYSTEM_BUS_ADDRESS": os.environ["DBUS_SESSION_BUS_ADDRESS"], "IBUS_COMPONENT_PATH": f"{box}/ibus:/usr/share/ibus/component"}

    @contextlib.contextmanager
    def files(self, *paths):
        """Another window, from which these files can be dragged. Gives back where on the screen it is."""
        env = {k: v for k, v in os.environ.items() if k != "DISPLAY"} | {"WAYLAND_DISPLAY": DISPLAY, "GDK_BACKEND": "wayland", "GSETTINGS_BACKEND": "memory"}
        window = self.source = subprocess.Popen([sys.executable, "-c", FILES, *(Path(p).as_uri() if str(p).startswith("/") else p for p in paths)], env=env, stderr=subprocess.DEVNULL)

        def green():
            w, h, data = self.look()
            all = [(x, y) for y in range(0, h, 8) for x in range(0, w, 8) if data[(y * w + x) * 4:(y * w + x) * 4 + 3] == b"\x00\xc8\x53"]
            return all and (self.across(sum(p[0] for p in all) / len(all)), sum(p[1] for p in all) / len(all))
        try:
            x, y = until("a window with files is there", green, 10)
            # It comes up in the middle. There is some room left of khorne, where nothing covers it.
            self.hold("Super")
            self.drag(x, y, 62, y)
            self.let_go("Super")
            yield until("it is out of the way", lambda: (at := green()) and at[0] < 130 and at)
        finally:
            window.terminate()
            # It may be asleep.
            window.send_signal(signal.SIGCONT)
            window.wait(5)

    @contextlib.contextmanager
    def sleeper(self):
        """A small window in the middle, in front of khorne, which takes nothing. Gives back its process, to be stopped and woken."""
        env = {k: v for k, v in os.environ.items() if k != "DISPLAY"} | {"WAYLAND_DISPLAY": DISPLAY, "GDK_BACKEND": "wayland", "GSETTINGS_BACKEND": "memory"}
        window = subprocess.Popen([sys.executable, "-c", FILES.replace("#00c853", "#2962ff").replace("110", "240")], env=env, stderr=subprocess.DEVNULL)
        try:
            until("a window is in the way", lambda: self.pixel(SIZE[0] // 2 + 60, SIZE[1] // 2 + 60)[2] > 200, 10)
            yield window
        finally:
            window.terminate()
            window.send_signal(signal.SIGCONT)
            window.wait(5)

    def carry(self, at, *way):
        """Takes what is at one point to another, or to several one after the other, and holds it there."""
        self.move(*at)
        self.tell("NotifyPointerButton", "(ib)", 0x110, True)
        time.sleep(0.15)
        for to in way:
            for i in range(1, 16):
                self.move(at[0] + (to[0] - at[0]) * i / 15, at[1] + (to[1] - at[1]) * i / 15)
            at = to
        time.sleep(0.2)

    def put(self):
        """Lets go of it."""
        self.tell("NotifyPointerButton", "(ib)", 0x110, False)
        time.sleep(0.4)

    def owned(self, name):
        return self.bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner", self.GLib.Variant("(s)", (name,)), None, 0, 2000).unpack()[0]

    def call(self, part, path, more, method, args=None):
        return self.bus.call_sync(f"org.gnome.Mutter.{part}", path, f"org.gnome.Mutter.{part}{more}", method, args, None, 0, 5000)

    def wait(self, done, seconds, what):
        end = time.time() + seconds
        while time.time() < end:
            while self.GLib.MainContext.default().iteration(False):
                pass
            try:
                if done():
                    return
            except self.GLib.Error:
                pass
            time.sleep(0.03)
        raise SystemExit(f"waited {seconds} s for {what}")

    def tell(self, method, kind, *args):
        self.call("RemoteDesktop", self.hand, ".Session", method, self.GLib.Variant(kind, args))

    def across(self, x):
        """A window in Arabic is that of all others seen in a mirror. The robot goes through one as if it were not: whatever it reads and
        points at is turned around here, and nowhere else."""
        return SIZE[0] - x if self.language == "ar" else x

    def move(self, x, y):
        self.tell("NotifyPointerMotionAbsolute", "(sdd)", self.stream, float(self.across(x)), float(y))
        time.sleep(0.05)

    def click(self, x, y, times=1, button=0x110):
        self.move(x, y)
        for _ in range(times):
            self.tell("NotifyPointerButton", "(ib)", button, True)
            time.sleep(0.03)
            self.tell("NotifyPointerButton", "(ib)", button, False)
            time.sleep(0.05)
        time.sleep(0.15)

    def place(self, name, seconds=5):
        """Where the middle of something is on the screen, once it is there and stays where it is."""
        end, was = time.time() + seconds, None
        while time.time() < end:
            at = self.told().get("at", {}).get(name)
            if at and at == was:
                zoom = self.told()["zoom"] / 100
                return self.corner[0] + at[0] * zoom, self.corner[1] + at[1] * zoom
            was = at
            time.sleep(0.08)
        raise SystemExit(f"  NO  there is no {name}, but {' '.join(sorted(self.told().get('at', {})))}")

    def is_in_sight(self, name):
        at = self.told().get("at", {})
        return name in at and ("writer" not in at or 110 < at[name][1] - at[name][3] / 2 and at[name][1] + at[name][3] / 2 < at["writer"][1] - at["writer"][3])

    def press_there(self, name):
        """Presses something on the first page. That one moves when something happens elsewhere: what comes in pushes the rest down,
        out of sight or from under the pointer. A person sees that and tries again."""
        for n in range(9):
            # It is gone once it was pressed.
            if n and (name not in self.told().get("at", {}) or self.told().get("floats")):
                return
            self.place(name)
            for _ in range(40):
                at = self.told().get("at", {})
                if name not in at or self.is_in_sight(name):
                    break
                self.move(self.corner[0] + at[name][0], self.corner[1] + at["writer"][1] / 2)
                self.wheel(1 if at[name][1] > at["writer"][1] / 2 else -1)
            at = self.place(name)
            if not self.is_in_sight(name):
                continue
            self.click(*at)
            end = time.time() + 0.6
            while name in self.told().get("at", {}) and time.time() < end:
                time.sleep(0.05)
            now = self.told()
            if name in now.get("at", {}):
                print(f"      {name[:40]} is still there, once more")
            elif name.startswith(("work:", "still:", "came:")) and not now.get("home") and now.get("chat") != name.partition(":")[2]:
                print(f"      another chat was there instead of {name[:40]}, once more")
                self.key("Ctrl", "0")
                self.sees("the first page again", home=True)
                self.place(name)
            else:
                return
        raise SystemExit(f"  NO  {name} was pressed, and nothing happened")

    def press(self, name, times=1, button=0x110):
        if name.startswith(("work:", "still:", "came:", "seen:", "next:")) or name.startswith("pick:") and "/" in name:
            return self.press_there(name)
        # What the settings float over is out of reach until they are shut.
        if self.look_of_it == "plain" and (name.startswith(("agent:", "chat:")) or name in ("new", "groups", "projects", "library", "home", "switch")) and self.told().get("floats"):
            self.press("shut")
        # In the plain look the agents are behind the name above the list, with the groups and the projects.
        if self.look_of_it == "plain" and name not in self.told().get("at", {}):
            # What works on a message is behind one button.
            if name in ("model", "effort"):
                return self.press("works")
            what = name if name in ("projects", "groups") else None
            if name.startswith("agent:"):
                what = "hermes" if name == "agent:default" else name[6:]
            if what:
                if "switch" not in self.told().get("at", {}):
                    self.press("panel")
                self.press("switch")
                return self.press(f"choice:{what}")
        at, before = self.place(name), self.told().get("deeds")
        self.click(*at, times, button)
        # A dozen windows at once can keep the graphics card so busy that a click is lost before khorne gets it. A person would
        # press again. One that has arrived is never repeated, whatever came of it. Of fields khorne hears nothing until one types.
        if name.startswith(("field:", "finder", "secret", "writer", "sieve", "search", "rummage", "table:", "plot")):
            return
        end = time.time() + 0.5
        while (now := self.told().get("deeds")) == before and time.time() < end:
            time.sleep(0.03)
        if now is not None and now == before and self.told()["at"].get(name):
            print(f"      the click on {name[:40]} did not arrive, once more")
            self.click(*self.place(name), times, button)
        if name.startswith("chat:") and times == 1 and button == 0x110:
            # The list moves when somebody begins to work, and then it was another one. A person sees that.
            end = time.time() + 1.5
            while (now := self.told()).get("chat") != name[5:] and time.time() < end:
                time.sleep(0.05)
            if now.get("chat") != name[5:] and name in now.get("at", {}):
                print(f"      another chat was there instead of {name[:40]}, once more")
                self.press(name)
        if name.startswith(("yes:", "no:")) and "/" in name:
            # A card is gone once it is answered. While it moves it does not count, and a person would press again.
            time.sleep(0.8)
            if name in self.told().get("at", {}):
                if self.place(name) == at:
                    raise SystemExit(f"  NO  {name} was pressed, and nothing happened; {self.told().get('hasty')} answers came too soon")
                self.press(name, times, button)

    def bring_up(self, name):
        """Scrolls a page down until something on it is in sight."""
        for _ in range(12):
            at = self.told().get("at", {}).get(name)
            if at and self.corner[1] + at[1] < 850:
                return
            self.move(SIZE[0] / 2 + 100, 600)
            self.wheel(2)
        raise SystemExit(f"  NO  {name} does not come into sight")

    def over(self, name):
        self.move(*self.place(name))

    def those(self, begin, seconds=5):
        """What there is on the screen with a name that begins like that, once there is any of it and it stays."""
        end, was = time.time() + seconds, None
        while time.time() < end:
            now = [n for n in self.told().get("at", {}) if n.startswith(begin)]
            if now and now == was:
                return now
            was = now
            time.sleep(0.08)
        raise SystemExit(f"  NO  there is nothing like {begin}")

    def listed(self):
        """The chats of the list that are on the screen, from the top."""
        names = self.those("chat:")
        at = self.told()["at"]
        return sorted((n for n in names if n in at), key=lambda n: at[n][1])

    def drag(self, x, y, to_x, to_y):
        self.move(x, y)
        self.tell("NotifyPointerButton", "(ib)", 0x110, True)
        time.sleep(0.15)
        for i in range(1, 11):
            self.move(x + (to_x - x) * i / 10, y + (to_y - y) * i / 10)
        self.tell("NotifyPointerButton", "(ib)", 0x110, False)
        time.sleep(0.3)

    def wheel(self, notches):
        for _ in range(abs(notches)):
            self.tell("NotifyPointerAxisDiscrete", "(ui)", 0, 1 if notches > 0 else -1)
            time.sleep(0.03)
        time.sleep(0.2)

    def swipe(self, points, seconds=0.25):
        """Two fingers on a touchpad: `points` in all, downwards, and then they are lifted at full speed. Gives back how long that
        took: a busy computer has slow fingers."""
        n, began = max(int(seconds * 90), 2), time.time()
        for i in range(n):
            self.tell("NotifyPointerAxis", "(ddu)", 0.0, points / n, 4)
            time.sleep(seconds / n)
        self.tell("NotifyPointerAxis", "(ddu)", 0.0, 0.0, 4 | 1)
        return time.time() - began

    def hold(self, *names):
        for n in names:
            self.tell("NotifyKeyboardKeysym", "(ub)", KEYS.get(n) or ord(n), True)

    def let_go(self, *names):
        for n in names:
            self.tell("NotifyKeyboardKeysym", "(ub)", KEYS.get(n) or ord(n), False)

    def key(self, *names, pause=0.12):
        self.hold(*names)
        time.sleep(min(0.03, pause))
        self.let_go(*reversed(names))
        time.sleep(pause)

    def write(self, text):
        for c in text:
            self.key(c, pause=0.012)
        time.sleep(0.1)

    def look(self):
        """The screen as it is: width, height and its pixels, four bytes each."""
        sample = self.pipe.get_by_name("s").emit("try-pull-sample", 2 * self.Gst.SECOND)
        if sample is None:
            raise SystemExit("the screen shows nothing")
        s, buf = sample.get_caps().get_structure(0), sample.get_buffer()
        return s.get_value("width"), s.get_value("height"), buf.extract_dup(0, buf.get_size())

    def pixel(self, x, y):
        w, _, data = self.look()
        x = min(int(self.across(x)), w - 1)
        return tuple(data[(y * w + x) * 4:(y * w + x) * 4 + 3])

    def shot(self, name, settle=0.6):
        """A picture of the whole screen, as build/robot/SCENARIO-NAME.png."""
        time.sleep(settle)
        w, h, data = self.look()
        path = OUT / f"{self.name}-{name}.png"
        subprocess.run(["magick", "-size", f"{w}x{h}", "-depth", "8", "rgba:-", "-alpha", "off", str(path)], input=data, check=True)
        return path

    @contextlib.contextmanager
    def khorne(self, *args, size=None, by_day=False, **more):
        """The program, on this screen, `size` large. It is an error when it ends by itself. `by_day` says that it is to be light."""
        env = {k: v for k, v in os.environ.items() if k != "DISPLAY"}
        # Its home is the sandbox's, so that no picture shows what is in yours. Without the address of a bus programs would
        # find that of your desktop, and tell you there what made-up agents have done.
        env.update({"WAYLAND_DISPLAY": DISPLAY, "DBUS_SESSION_BUS_ADDRESS": "unix:path=/dev/null", "HERMES_HOME": str(HOME), "HOME": str(HOME.parent), "KHORNE_NO_PING": "1", "KHORNE_NO_UPDATE": "1", "LC_ALL": "C.UTF-8"} | {k: v for k, v in more.items() if k != "remember"})
        log = OUT / f"{self.name}.log"
        self.tell_file = OUT / f"{self.name}.told"
        self.tell_file.unlink(missing_ok=True)
        # What it remembers is each scenario's own, and forgotten unless it is asked to go on with it.
        memory = OUT / f"{self.name}.state"
        if not more.pop("remember", False):
            shutil.rmtree(memory, ignore_errors=True)
            (memory / "khorne").mkdir(parents=True)
            (memory / "khorne" / "window.json").write_text(json.dumps({"look": self.look_of_it} | ({"language": self.language} if self.language else {}) | ({"w": size[0], "h": size[1]} if size else {})))
        self.stay_there(memory)
        env["XDG_STATE_HOME"] = str(memory)
        env["TMPDIR"] = self.scratch()
        # It never hears what is said where you are, nor speaks there.
        self.mic, self.speaker = (OUT / f"{self.name}.{x}" for x in ("mic", "speaker"))
        for f in (self.mic, self.speaker):
            f.write_bytes(b"")
        env.update({"KHORNE_PULSE": str(OUT / "libpulse.so"), "KHORNE_ROBOT_MIC": str(self.mic), "KHORNE_ROBOT_SPEAKER": str(self.speaker)})
        app = subprocess.Popen([program(), "--tell", str(self.tell_file), *args], env=env, stdout=open(log, "wb"), stderr=subprocess.STDOUT)
        try:
            # The bar is as good as black, dark grey in the plain look, or by day as paper, and nothing else on this screen is.
            began = time.time()
            # It is further up when the window fills the screen.
            there = lambda y: sum(self.pixel(740, y)) > 640 if by_day else sum(self.pixel(740, y)) <= (72 if self.look_of_it == "plain" else 40)
            while not (there(97) or there(12)):
                if time.time() - began > 15 or app.poll() is not None:
                    raise SystemExit(f"  NO  no window: {log.read_text()[-2000:]}")
            print(f"  ok  the window is there after {time.time() - began:.2f} s")
            # Then come the agents' pictures and their chats, each when it is ready.
            while env["HERMES_HOME"] == str(HOME) and not (self.told().get("chats") and ("--demo" in args or (self.told().get("faces") == 3 and self.told().get("agents") == 3))) and time.time() - began < 8:
                time.sleep(0.02)
            print(f"  ok  the chats are there after {time.time() - began:.2f} s")
            # Its first pictures may be from before it had a shadow, and the next ones from before it has grown by that. A window as
            # large as the screen has none.
            said, was = {}, []
            while len(was) < 4 or len({*was[-4:]}) > 1 or not (said.get("margin") or said.get("full")):
                if time.time() - began > 12:
                    raise SystemExit(f"  NO  the window does not come to rest: {was[-4:]}")
                time.sleep(0.05)
                said = self.told()
                was.append(tuple(said.get(x) for x in ("size", "margin", "full", "zoom")))
            # New windows come up in the middle of the screen. What khorne tells are points, from the corner of its shadow.
            (w, h), zoom = (int(n) for n in said["size"].split("x")), said["zoom"] / 100
            self.corner = [(SIZE[i] + self.above * i - n * zoom) / 2 - said["margin"] * zoom for i, n in enumerate((w, h))]
            yield app
            if app.poll() is not None and app.returncode != 0:
                raise SystemExit(f"  NO  khorne ended with {app.returncode}: {log.read_text()[-2000:]}")
        except (SystemExit, AssertionError):
            self.shot("failed", 0)
            raise
        finally:
            app.terminate()
            app.wait(10)

    def around(self, *args, **more):
        """What a khorne needs that is started beside the one of `khorne`, and what it is to write down."""
        env = {k: v for k, v in os.environ.items() if k != "DISPLAY"}
        memory = OUT / f"{self.name}.state"
        env.update({"WAYLAND_DISPLAY": DISPLAY, "HERMES_HOME": str(HOME), "HOME": str(HOME.parent), "KHORNE_NO_PING": "1", "KHORNE_NO_UPDATE": "1", "LC_ALL": "C.UTF-8", "XDG_STATE_HOME": str(memory), "KHORNE_TELL": str(OUT / f"{self.name}.told"),
                    "KHORNE_PULSE": str(OUT / "libpulse.so")} | more)
        if not (kept := memory / "khorne" / "window.json").exists():
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_text(json.dumps({"look": self.look_of_it}))
        self.stay_there(memory)
        env.setdefault("TMPDIR", self.scratch())
        return [program(), *args], env

    def scratch(self):
        """A folder for what khorne needs for a moment only. When it is ended from outside it leaves that behind, so it is thrown away the next time."""
        at = OUT / f"{self.name}.tmp"
        if not getattr(self, "swept", False):
            shutil.rmtree(at, ignore_errors=True)
            self.swept = True
        at.mkdir(parents=True, exist_ok=True)
        return str(at)

    def stay_there(self, memory):
        """An AppImage asks whether it is to be among the programs, in front of everything else. Here nobody wants it to go anywhere."""
        if program().endswith(".AppImage"):
            kept = memory / "khorne" / "window.json"
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_text(json.dumps((json.loads(kept.read_text()) if kept.exists() else {}) | {"loose": True}))

    def finds(self, tells, seconds=8):
        """Looks for the only window on the screen, which writes down in `tells` what is on it. From then on that is what is pressed."""
        self.tell_file = OUT / f"{self.name}.{tells}"
        end = time.time() + seconds
        while True:
            w, h, data = self.look()
            # Nothing else here is as good as black. Every fourth line is enough for the sides, and every fourth column for the top.
            dark = lambda x, y: max(data[(y * w + x) * 4:(y * w + x) * 4 + 3]) <= (26 if self.look_of_it == "plain" else 14)
            # The pointer is black as well, but not as wide as the edge of a window.
            lines = [next((x for x in range(0, w - 20, 2) if dark(x, y) and all(dark(x + i, y) for i in (6, 12, 18))), None) for y in range(40, h - 40, 16)]
            left = min((x for x in lines if x is not None), default=None)
            if left is not None and self.told().get("size"):
                row = 40 + 16 * lines.index(left)
                while dark(left - 1, row):
                    left -= 1
                top = next(y for y in range(h) if dark(left + 60, y))
                said = self.told()
                self.corner = [left - 1 - said["margin"] * said["zoom"] / 100, top - 1 - said["margin"] * said["zoom"] / 100]
                print(f"  ok  a window, {said['size']}")
                return
            if time.time() > end:
                raise SystemExit("  NO  there is no window")
            time.sleep(0.05)

    def says(self, text):
        """Speaks into the microphone, and waits until that is said."""
        sound = robot_voice.tones(text)
        with self.mic.open("ab") as f:
            f.write(sound)
        time.sleep(len(sound) / 32000)

    def heard(self):
        """What has come out of the loudspeaker so far."""
        return robot_voice.letters(self.speaker.read_bytes(), 24000, 2.0)

    def cover(self):
        """Another window in front of everything, which has the keys. End it to go back."""
        env = {k: v for k, v in os.environ.items() if k != "DISPLAY"}
        return subprocess.Popen(["zenity", "--info", "--text", "Somebody else's window"], env={**env, "WAYLAND_DISPLAY": DISPLAY, "GDK_BACKEND": "wayland", "GSETTINGS_BACKEND": "memory", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/dev/null"}, stderr=subprocess.DEVNULL)

    def listen(self):
        """Takes the place of the desktop's notifications. What is told gathers in the list it gives back."""
        told = []
        node = self.Gio.DBusNodeInfo.new_for_xml("""<node><interface name="org.freedesktop.Notifications">
            <method name="Notify"><arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/>
            <arg type="as" direction="in"/><arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="out"/></method>
            <method name="GetServerInformation"><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/></method>
            <method name="GetCapabilities"><arg type="as" direction="out"/></method></interface></node>""")

        def heard(_bus, _sender, _path, _interface, method, args, reply):
            if method == "Notify":
                name, _, _, title, text, _, hints, _ = args.unpack()
                told.append((title, text, hints.get("urgency")))
                reply.return_value(self.GLib.Variant("(u)", (len(told),)))
            elif method == "GetCapabilities":
                reply.return_value(self.GLib.Variant("(as)", (["body"],)))
            else:
                reply.return_value(self.GLib.Variant("(ssss)", ("robot", "khorne", "1", "1.2")))
        self.bus.register_object("/org/freedesktop/Notifications", node.interfaces[0], heard, None, None)
        self.Gio.bus_own_name_on_connection(self.bus, "org.freedesktop.Notifications", 0, None, None)
        return told

    def pump(self):
        """Lets what came over D-Bus be heard."""
        while self.GLib.MainContext.default().iteration(False):
            pass

    def told(self):
        """What khorne says is on its window, by name."""
        def value(x):
            return {"true": True, "false": False}.get(x, json.loads(x) if x[:1] == '"' or x.lstrip("-").isdigit() else x)
        with contextlib.suppress(FileNotFoundError):
            lines = [line.partition(" ") for line in self.tell_file.read_text().split("\n")]
            at = {name: tuple(map(int, where.split())) for name, _, where in (v.partition(" ") for k, _, v in lines if k == "at")}
            said = {k: value(v) for k, _, v in lines if k and k != "at"}
            if self.language == "ar":
                wide = int(said["size"].split("x")[0]) + 2 * said["margin"]
                at = {name: (wide - x, *more) for name, (x, *more) in at.items()}
            return said | {"at": at}
        return {}

    def sees(self, what, seconds=5, **want):
        """Waits until the window shows what is wanted: a value, or one that passes a test."""
        fits = lambda t: all(w(t.get(k)) if callable(w) else t.get(k) == w for k, w in want.items())
        end = time.time() + seconds
        while not (got := attempt(lambda: fits(self.told())))[0]:
            if time.time() > end:
                raise SystemExit(f"  NO  {what}: { {k: self.told().get(k) for k in want} }{got[1]}")
            time.sleep(0.05)
        print(f"  ok  {what}")
        return self.told()

    def close(self):
        self.pipe.set_state(self.Gst.State.NULL)
        self.mutter.terminate()
        self.mutter.wait(10)


def gateway(agent, *calls, scope=None):
    """Asks the sandbox's gateway, as khorne does: [(method, params)] to [result]. With the scope `host` it is about all agents."""
    import websockets
    home = str(HOME / "profiles" / agent if agent else HOME)

    def ask(verb, params):
        s = socket.socket(socket.AF_UNIX)
        s.connect(str(HOME / "gateway.sock"))
        s.sendall((json.dumps({"protocol": 1, "id": 1, "verb": verb, "params": params}) + "\n").encode())
        return json.loads(s.makefile().readline())["result"]

    async def run():
        e = ask("resolve-profile", {"home": home})["endpoint"]
        t = ask("session-ticket", {"profile_id": e["profile_id"], "instance_id": e["instance_id"], "purpose": "interactive"} | ({"scope": scope} if scope else {}))["ticket"]
        out = []
        async with websockets.connect(e["ws_url"], subprotocols=[e["ws_protocol"], e["ticket_protocol_prefix"] + t], origin=None, max_size=2**26) as ws:
            for i, (method, params) in enumerate(calls):
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params}))
                while True:
                    f = json.loads(await asyncio.wait_for(ws.recv(), 20))
                    if f.get("id") == i and "method" not in f:
                        out.append(f.get("result", f.get("error")))
                        break
        return out
    return asyncio.run(run())


def asks(path, method="GET", body=None, agent=""):
    """One request to where agents are looked after, as khorne makes them."""
    home = str(HOME / "profiles" / agent if agent else HOME)

    def ask(verb, params):
        s = socket.socket(socket.AF_UNIX)
        s.connect(str(HOME / "gateway.sock"))
        s.sendall((json.dumps({"protocol": 1, "id": 1, "verb": verb, "params": params}) + "\n").encode())
        return json.loads(s.makefile().readline())["result"]
    e = ask("resolve-profile", {"home": home})["endpoint"]
    t = ask("session-ticket", {"profile_id": e["profile_id"], "instance_id": e["instance_id"], "purpose": "native-http"})["ticket"]
    q = urllib.request.Request(e["api_origin"] + path, method=method, data=None if body is None else json.dumps(body).encode(), headers={"X-Hermes-Gateway-Ticket": t, "Content-Type": "application/json"})
    with urllib.request.urlopen(q, timeout=30) as f:
        return json.loads(f.read() or b"null")


def chats(agent=""):
    live, stored = gateway(agent, ("session.list", {"scope": "live", "picker": True}), ("session.list", {"scope": "stored", "picker": True}))
    return {c["session_id"]: c for c in stored["sessions"] + live["sessions"]}


def attempt(done):
    """What it gives, and why it gives nothing: as long as something is still on its way, a test may not find what it looks at."""
    try:
        return done(), ""
    except (AttributeError, IndexError, KeyError, StopIteration, TypeError, ValueError) as e:
        return None, f", for {type(e).__name__}: {e}"


def until(what, done, seconds=20):
    end, why = time.time() + seconds, ""
    while time.time() < end:
        got, why = attempt(done)
        if got:
            print(f"  ok  {what}")
            return got
        time.sleep(0.25)
    raise SystemExit(f"  NO  {what}{why}")


def play(name):
    """One scenario, on a screen of its own."""
    import robot_scenarios
    scenario, *how = name.partition("#")[0].split(":")
    screen = Screen(name, "plain" if "plain" in how else "loud", scenario in robot_scenarios.SHELL, next((x for x in how if x != "plain"), ""))
    os.environ["KHORNE_SCREEN"] = DISPLAY
    try:
        getattr(robot_scenarios, scenario)(screen)
    finally:
        screen.close()
        # What a scenario has changed for others it puts right, however it went.
        getattr(screen, "after", lambda: None)()


def main(names):
    OUT.mkdir(parents=True, exist_ok=True)
    import robot_scenarios
    every = names[0][3:] if len(names) == 1 and names[0].startswith("all:") else ""
    if every:
        names = []
    if any(not hasattr(robot_scenarios, n.partition("#")[0].partition(":")[0]) for n in names):
        print(__doc__ + "\nScenarios: " + " ".join(robot_scenarios.ALL))
        return 0 if {"-h", "--help"} & {*names} else 2
    whole, names = not names, names or [n + every for n in robot_scenarios.ALL if not every or ":" not in n]
    began, failed, lock, threads = time.time(), [], threading.Lock(), len(os.sched_getaffinity(0))

    (OUT / "bus.conf").write_text(BUS)
    subprocess.run(["clang", "-shared", "-fPIC", "-O1", str(ROOT / "tools" / "robot_pulse.c"), "-o", str(OUT / "libpulse.so")], check=True)

    def run(name, more):
        since = time.time()
        done = subprocess.run(["dbus-run-session", "--config-file", str(OUT / "bus.conf"), "--", sys.executable, "-u", __file__, name], env={**os.environ, **more, "KHORNE_ROBOT": "1", "GIO_USE_VFS": "local"},
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        with lock:
            if done.returncode:
                failed.append(name)
            print(f"{name}: {'ok' if done.returncode == 0 else 'FAILED'} after {time.time() - since:.1f} s\n{done.stdout.rstrip()}", flush=True)

    def play_all(names, many, more={}):
        with ThreadPoolExecutor(many) as pool:
            list(pool.map(lambda n: run(n, more), names))

    def on_its_own(box, names, many):
        """These on a sandbox that nobody else uses."""
        keep = lambda what: subprocess.run([sys.executable, str(ROOT / "tools" / "sandbox.py"), what], env={**os.environ, "KHORNE_BOX": box}, stdout=subprocess.DEVNULL, check=True)
        keep("start")
        try:
            play_all(names, many, {"KHORNE_BOX": box})
        finally:
            keep("stop")

    # Each takes a compositor and a window: a few at a time. More would not be done sooner, as they all wait for the same gateway,
    # and it would answer some of them too late. Those that would disturb the others come last, or have a sandbox for themselves.
    alone = [n for n in names if n.partition("#")[0].partition(":")[0] in robot_scenarios.ALONE]
    rest = [n for n in names if n not in alone]
    if whole:
        # More of them at once would not be much sooner either, and some would find the computer too busy.
        # Fewer in each sandbox get less in each other's way: what one of them has an agent say is new to all others.
        four = [rest[n::4] for n in range(4)]
        for n, these in enumerate(four):
            if {*robot_scenarios.APART} <= {*these}:
                these.remove(robot_scenarios.APART[1])
                four[n - 1].append(robot_scenarios.APART[1])
                break
        # On few threads (`taskset -c 0-5 tools/robot.py`) there is one of them in each, which takes twice as long: with more than there are
        # threads for all of them would be late, and look as if something was wrong.
        each = 3 if threads >= 12 else 1
        parts = [*((these, each) for these in four), *((alone[n::2], 1) for n in range(2))]
        with ThreadPoolExecutor(len(parts)) as pool:
            list(pool.map(lambda n: on_its_own(f"sandbox-{n + 1}", *parts[n]), range(len(parts))))
    else:
        play_all(rest, max(2, min(6, threads - 1)))
        play_all(alone, 1)
    print(f"{len(names) - len(failed)} of {len(names)} in {time.time() - began:.1f} s{'; not ' + ', '.join(failed) if failed else ''}")
    return bool(failed)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "tools"))
    sys.exit(play(sys.argv[1]) if os.environ.get("KHORNE_ROBOT") == "1" else main(sys.argv[1:]))

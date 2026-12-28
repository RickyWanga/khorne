#!/usr/bin/python3
"""An input method that was made up for `tools/robot.py`, which has GNOME start it. Letters become kana as they are typed, the
space bar makes Japanese of what it knows, Enter takes what is there, and Escape drops it."""
import gi
gi.require_version("IBus", "1.0")
from gi.repository import GLib, IBus

KANA = {"ni": "に", "ho": "ほ", "go": "ご", "ka": "か", "na": "な", "n": "ん", "a": "あ", "i": "い", "u": "う", "e": "え", "o": "お"}
WORDS = {"にほん": "日本", "にほんご": "日本語", "かな": "仮名"}


def kana(typed):
    out = ""
    while typed:
        n = next((n for n in (2, 1) if typed[:n] in KANA and not (n == 1 and typed == "n")), 0)
        out, typed = (out + KANA[typed[:n]], typed[n:]) if n else (out + typed[0], typed[1:])
    return out


class Engine(IBus.Engine):
    __gtype_name__ = "KhorneRobotEngine"

    def __init__(self):
        super().__init__()
        self.typed = ""

    def show(self):
        text = kana(self.typed)
        self.update_preedit_text_with_mode(IBus.Text.new_from_string(text), len(text), bool(text), IBus.PreeditFocusMode.COMMIT)

    def take(self, text):
        self.typed = ""
        self.commit_text(IBus.Text.new_from_string(text))
        self.show()
        return True

    def do_process_key_event(self, key, _code, state):
        if state & (IBus.ModifierType.RELEASE_MASK | IBus.ModifierType.CONTROL_MASK | IBus.ModifierType.MOD1_MASK):
            return False
        if ord("a") <= key <= ord("z"):
            self.typed += chr(key)
            self.show()
            return True
        if not self.typed:
            return False
        now = kana(self.typed[:-1]) + "ん" if self.typed.endswith("n") else kana(self.typed)
        if key == IBus.KEY_space:
            return self.take(WORDS.get(now, now))
        if key == IBus.KEY_Return:
            return self.take(now)
        if key in (IBus.KEY_BackSpace, IBus.KEY_Escape):
            self.typed = self.typed[:-1] if key == IBus.KEY_BackSpace else ""
            self.show()
            return True
        return False

    def do_reset(self):
        self.typed = ""

    do_focus_out = do_disable = do_reset


IBus.init()
bus = IBus.Bus()
bus.connect("disconnected", lambda *_: loop.quit())
factory = IBus.Factory.new(bus.get_connection())
factory.add_engine("khorne-robot", Engine)
bus.request_name("org.khorne.Robot", 0)
loop = GLib.MainLoop()
loop.run()

"""A desktop that is played, for tools/robot.py: it shows what khorne tells, has a tray and a portal, and does what somebody at it
would do. It is on the robot's own bus, and on nobody else's."""
import os
import threading
import time

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

SIDES = """<node>
<interface name="org.freedesktop.Notifications">
  <method name="Notify"><arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="as" direction="in"/><arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="out"/></method>
  <method name="CloseNotification"><arg type="u" direction="in"/></method>
  <method name="GetCapabilities"><arg type="as" direction="out"/></method>
</interface>
<interface name="org.kde.StatusNotifierWatcher">
  <method name="RegisterStatusNotifierItem"><arg type="s" direction="in"/></method>
  <property name="IsStatusNotifierHostRegistered" type="b" access="read"/>
</interface>
<interface name="org.freedesktop.host.portal.Registry"><method name="Register"><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/></method></interface>
<interface name="org.freedesktop.portal.Settings"><method name="Read"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="out"/></method></interface>
<interface name="org.freedesktop.portal.Inhibit"><method name="Inhibit"><arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="a{sv}" direction="in"/><arg type="o" direction="out"/></method></interface>
<interface name="org.freedesktop.portal.GlobalShortcuts">
  <method name="CreateSession"><arg type="a{sv}" direction="in"/><arg type="o" direction="out"/></method>
  <method name="BindShortcuts"><arg type="o" direction="in"/><arg type="a(sa{sv})" direction="in"/><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/><arg type="o" direction="out"/></method>
  <method name="ConfigureShortcuts"><arg type="o" direction="in"/><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/></method>
</interface>
<interface name="org.freedesktop.portal.Request"><method name="Close"/></interface>
<interface name="org.freedesktop.portal.Session"><method name="Close"/></interface>
</node>"""
NAME = "com.rickywanga.khorne"


class Desktop:
    """`tray` says whether it has one, and `skills` what it can do with what it is told."""

    def __init__(self, tray=True, skills=("body", "body-markup", "actions"), light=False):
        self.skills, self.light, self.has_tray = list(skills), light, tray
        self.told, self.closed, self.signs, self.awake, self.apps, self.calls = [], [], [], {}, [], []
        self.session, self.keys, self.asker = None, [], None
        self.sides = {i.name: i for i in Gio.DBusNodeInfo.new_for_xml(SIDES).interfaces}
        ready = threading.Event()
        threading.Thread(target=self.live, args=(ready,), daemon=True).start()
        assert ready.wait(10), "the played desktop does not come up"

    def live(self, ready):
        about = GLib.MainContext.new()
        about.push_thread_default()
        self.bus = Gio.DBusConnection.new_for_address_sync(os.environ["DBUS_SESSION_BUS_ADDRESS"], Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
        for path, *names in (("/org/freedesktop/Notifications", "org.freedesktop.Notifications"), ("/StatusNotifierWatcher", "org.kde.StatusNotifierWatcher"),
                             ("/org/freedesktop/portal/desktop", "org.freedesktop.host.portal.Registry", "org.freedesktop.portal.Settings", "org.freedesktop.portal.Inhibit", "org.freedesktop.portal.GlobalShortcuts")):
            for name in names:
                self.bus.register_object(path, self.sides[name], self.asked, lambda *_: GLib.Variant("b", True), None)
        for name in ["org.freedesktop.Notifications", "org.freedesktop.portal.Desktop"] + ["org.kde.StatusNotifierWatcher"] * self.has_tray:
            self.bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName", GLib.Variant("(su)", (name, 0)), None, 0, 5000)
        ready.set()
        GLib.MainLoop.new(about, False).run()

    def say(self, path, side, name, args, whom=None):
        self.bus.emit_signal(whom, path, side, name, args)

    def later(self, whom, token, results):
        """The second answer of the portal, which says what came of it."""
        at = f"/org/freedesktop/portal/desktop/request/{whom[1:].replace('.', '_')}/{token}"
        source = GLib.timeout_source_new(30)
        source.set_callback(lambda *_: self.say(at, "org.freedesktop.portal.Request", "Response", GLib.Variant("(ua{sv})", (0, results)), whom))
        source.attach(GLib.MainContext.get_thread_default())
        return at

    def asked(self, _bus, sender, path, side, method, args, reply):
        a, back = args.unpack(), None
        self.calls.append(method)
        if method == "Notify":
            ident = a[1] or len(self.told) + 1
            # One that takes the place of another is there, also when that was put away.
            self.closed = [n for n in self.closed if n != ident]
            self.told.append({"id": ident, "title": a[3], "text": a[4], "deeds": dict(zip(a[5][::2], a[5][1::2])), "hints": a[6]})
            back = GLib.Variant("(u)", (ident,))
        elif method == "CloseNotification":
            self.closed.append(a[0])
            self.say("/org/freedesktop/Notifications", "org.freedesktop.Notifications", "NotificationClosed", GLib.Variant("(uu)", (a[0], 3)))
        elif method == "GetCapabilities":
            back = GLib.Variant("(as)", (self.skills,))
        elif method == "RegisterStatusNotifierItem":
            self.signs.append(sender)
        elif method == "Register":
            self.apps.append(a[0])
        elif method == "Read":
            back = GLib.Variant("(v)", (GLib.Variant("v", GLib.Variant("u", 2 if self.light else 1)),))
        elif method == "Inhibit":
            at = f"/org/freedesktop/portal/desktop/request/{sender[1:].replace('.', '_')}/{a[2]['handle_token']}"
            self.awake[at] = a[2]["reason"]
            self.bus.register_object(at, self.sides["org.freedesktop.portal.Request"], self.asked, None, None)
            back = GLib.Variant("(o)", (at,))
        elif method == "CreateSession":
            self.session, self.asker = f"/org/freedesktop/portal/desktop/session/{sender[1:].replace('.', '_')}/{a[0]['session_handle_token']}", sender
            self.bus.register_object(self.session, self.sides["org.freedesktop.portal.Session"], self.asked, None, None)
            back = GLib.Variant("(o)", (self.later(sender, a[0]["handle_token"], {"session_handle": GLib.Variant("s", self.session)}),))
        elif method == "BindShortcuts":
            self.keys = [(ident, what["description"], what["preferred_trigger"]) for ident, what in a[1]]
            bound = GLib.Variant("a(sa{sv})", [(ident, {"trigger_description": GLib.Variant("s", "Super+K")}) for ident, *_ in self.keys])
            back = GLib.Variant("(o)", (self.later(sender, a[3]["handle_token"], {"shortcuts": bound}),))
        elif method == "Close":
            self.awake.pop(path, None)
            if path == self.session:
                self.session, self.keys = None, []
        reply.return_value(back)

    # What somebody at it sees and does

    def note(self, words, button=""):
        """The last thing that was told with these words, and with this button if one is wanted, as long as it is still there."""
        return next((n for n in reversed(self.told) if words in f"{n['title']}\n{n['text']}" and (not button or button in n["deeds"].values()) and n["id"] not in self.closed), None)

    def press(self, note, deed="default"):
        side = "org.freedesktop.Notifications"
        self.say("/org/freedesktop/Notifications", side, "ActivationToken", GLib.Variant("(us)", (note["id"], "a-token")))
        self.say("/org/freedesktop/Notifications", side, "ActionInvoked", GLib.Variant("(us)", (note["id"], deed)))
        self.closed.append(note["id"])

    def close(self, note):
        """Somebody puts it away."""
        self.say("/org/freedesktop/Notifications", "org.freedesktop.Notifications", "NotificationClosed", GLib.Variant("(uu)", (note["id"], 2)))
        self.closed.append(note["id"])

    def answer(self, note, text):
        self.say("/org/freedesktop/Notifications", "org.freedesktop.Notifications", "NotificationReplied", GLib.Variant("(us)", (note["id"], text)))
        self.closed.append(note["id"])

    def shine(self, light):
        self.light = light
        self.say("/org/freedesktop/portal/desktop", "org.freedesktop.portal.Settings", "SettingChanged", GLib.Variant("(ssv)", ("org.freedesktop.appearance", "color-scheme", GLib.Variant("u", 2 if light else 1))))

    def press_key(self):
        """The key that works from anywhere."""
        self.say("/org/freedesktop/portal/desktop", "org.freedesktop.portal.GlobalShortcuts", "Activated", GLib.Variant("(osta{sv})", (self.session, self.keys[0][0], 1, {"activation_token": GLib.Variant("s", "a-token")})), self.asker)

    def ask(self, whom, path, side, method, args=None, seconds=5):
        got = self.bus.call_sync(whom, path, side, method, args, None, Gio.DBusCallFlags.NO_AUTO_START, seconds * 1000, None)
        return got.unpack()

    def owner(self, name=NAME):
        """Who khorne is on the bus, if it is there."""
        try:
            return self.ask("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "GetNameOwner", GLib.Variant("(s)", (name,)))[0]
        except GLib.Error:
            return None

    def sign(self):
        """What the last program that came into the tray says of itself."""
        return self.ask(self.signs[-1], "/StatusNotifierItem", "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", ("org.kde.StatusNotifierItem",)))[0]

    def menu(self):
        """The lines of its menu, by what stands on them."""
        lines = self.ask(self.signs[-1], "/Menu", "com.canonical.dbusmenu", "GetLayout", GLib.Variant("(iias)", (0, -1, [])))[1][2]
        return {look["label"]: ident for ident, look, _ in lines if "label" in look}

    def pick(self, words):
        ident = next(i for label, i in self.menu().items() if words in label)
        self.ask(self.signs[-1], "/Menu", "com.canonical.dbusmenu", "Event", GLib.Variant("(isvu)", (ident, "clicked", GLib.Variant("i", 0), int(time.time()) % 2**31)))

    def touch(self):
        """Presses the sign itself."""
        self.ask(self.signs[-1], "/StatusNotifierItem", "org.kde.StatusNotifierItem", "Activate", GLib.Variant("(ii)", (3, 3)))

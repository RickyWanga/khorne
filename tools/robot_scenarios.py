"""What `tools/robot.py` does with khorne. Most places are asked for by name; see `State.places`. Where a scenario
is about the window itself they are points of the screen: it is 1240 by 820 and in the middle, so its corner is at
130, 70."""
import contextlib
import fcntl
import hashlib
import http.server
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time

from robot import HOME, OUT, ROOT, SIZE, asks, chats, gateway, until
from robot_desktop import NAME, Desktop, GLib

def begun(screen, words, agent=""):
    """Writes the first message of a new chat, and waits until Hermes has it."""
    before = set(chats(agent))
    screen.key("Ctrl", "n")
    screen.write(words)
    screen.key("Enter")
    # Others are begun at the same time.
    return until(f"'{words}' was begun", lambda: [i for i, c in chats(agent).items() if i not in before and words in (c["preview"] or c["title"])])[0]


def goes_to(screen, words):
    """Looks for something from anywhere, and goes to it once it is found: the chats of each agent come when they come."""
    screen.key("Ctrl", "k")
    screen.write(words)
    screen.sees(f"'{words}' is found", palette=True, finds=lambda n: n > 0, seconds=8)
    screen.key("Enter")


def back_to(screen, chat, how):
    """Goes to a chat of Hermes from the first page. The plain one tells of it, as `how` says; in the loud look one goes to the agent first."""
    if screen.look_of_it == "plain":
        return screen.press(f"{how}:default/{chat}")
    screen.press("agent:default")
    time.sleep(0.3)
    if screen.told()["chat"] != f"default/{chat}":
        # Others are begun at the same time, and it may be far down in the list.
        known = chats()[chat]
        goes_to(screen, (known["title"] or known["preview"])[:60])


def unique():
    # Two robots that begin in the same moment do not make up the same name.
    return f"w{time.time_ns() // 1000000 % 1000000 * 1000 + os.getpid() % 1000:09}"


def busy(chat, agent=""):
    """What the gateway says the chat is doing."""
    for c in gateway(agent, ("session.active_list", {}))[0]["sessions"]:
        if c["id"] == chat:
            return c["status"]
    return "idle"


def said_in(chat, agent=""):
    """What was said in a chat."""
    return gateway(agent, ("session.resume", {"session_id": chat}))[0]["messages"]


def opens(screen):
    """The window comes up with its own frame, and closes by its own button."""
    with screen.khorne("--demo", f"chat:{screen.look_of_it}") as app:
        screen.shot("1")
        screen.press("close")
        until("the button closes it", lambda: app.poll() is not None, 5)


def talks(screen):
    """Begins a chat, sees the answer come in, and goes on in it."""
    with screen.khorne():
        screen.shot("1-connected")
        chat = begun(screen, "hello there")
        time.sleep(0.5)
        screen.shot("2-coming", 0)
        until("it is over", lambda: busy(chat) == "idle")
        screen.shot("3-answered", 0.2)
        screen.write("and then?")
        screen.key("Enter")
        until("the second message arrived", lambda: chats()[chat]["message_count"] >= 4)
        screen.shot("4-again", 1.5)


def approves(screen):
    """Lets it run a command, from the chat."""
    with screen.khorne():
        chat = begun(screen, f"please remove the junk, {unique()}")
        until("it asks", lambda: busy(chat) == "waiting")
        screen.shot("1-asked")
        screen.press("ask:0")
        until("it goes on", lambda: busy(chat) == "idle")
        screen.shot("2-done")


def settles(screen):
    """Lets it run a command, from the card in the list, while another chat is open."""
    with screen.khorne():
        screen.press("agent:forge")
        chat = begun(screen, f"please remove the junk, {unique()}", "forge")
        until("it asks", lambda: busy(chat, "forge") == "waiting")
        screen.key("Ctrl", "n")
        screen.shot("1-card", 1)
        screen.press(f"yes:forge/{chat}")
        until("it goes on", lambda: busy(chat, "forge") == "idle")
        screen.shot("2-done", 1)


def refuses(screen):
    """Does not let it, from the card."""
    with screen.khorne():
        screen.press("agent:scribe")
        chat = begun(screen, f"please remove the junk, {unique()}", "scribe")
        until("it asks", lambda: busy(chat, "scribe") == "waiting")
        screen.key("Ctrl", "n")
        screen.press(f"no:scribe/{chat}")
        until("it goes on", lambda: busy(chat, "scribe") == "idle")
        screen.shot("1-done", 1)


def chooses(screen):
    """Answers a question with one of its choices."""
    with screen.khorne():
        chat = begun(screen, "let me choose something")
        until("it asks", lambda: busy(chat) == "waiting")
        screen.shot("1-asked")
        screen.key("Ctrl", "n")
        # Others may wait as well, and longer.
        for _ in range(9):
            screen.press("count:ask")
            if screen.sees("the number in the bar leads to one that waits", chat=lambda c: len(c.partition("/")[2]) > 3)["chat"].endswith(chat):
                break
        screen.press("ask:1")
        until("it goes on", lambda: busy(chat) == "idle")
        screen.shot("2-done")


def whispers(screen):
    """Gives an agent a key that it must not read itself, from the chat and from the first page, or does not. What only a browser
    could do is refused at once."""
    kept, word = HOME / ".env", unique()
    was = kept.read_text()

    def forget():
        kept.write_text(was)
    screen.after = forget
    keys = lambda: dict(line.split("=", 1) for line in kept.read_text().splitlines() if "=" in line)
    with screen.khorne():
        chat = begun(screen, f"unlock the box {word}")
        screen.sees("it asks for a key", asks=1, seconds=15)
        screen.shot("1-asked", 0.4)
        # What is written meanwhile is a message, and no secret.
        screen.write("not this")
        screen.sees("the keys stay with the message", draft="not this", whispered=0)
        screen.press("secret")
        screen.write(f"s3cret-{word}")
        screen.sees("what is typed there is not in the message", whispered=len(word) + 7, draft="not this")
        screen.shot("2-typed", 0.3)
        screen.key("Enter")
        until("Hermes has it", lambda: keys().get("LOCKBOX_KEY", "").strip("\"'") == f"s3cret-{word}", 10)
        screen.sees("and it is asked for no longer", asks=0, whispered=0, draft="not this")
        until("it goes on", lambda: busy(chat) == "idle")
        said = str(gateway("", ("session.transcript", {"session_id": chat, "order": "latest", "limit": 50}))[0])
        assert "s3cret" not in said and "s3cret" not in screen.tell_file.read_text() and "s3cret" not in str(chats()), said
        forget()
        # From the first page one is led to it.
        screen.key("Ctrl", "a")
        screen.key("Backspace")
        again = begun(screen, f"unlock it once more {word}")
        screen.sees("it asks again", asks=1, seconds=15)
        screen.press("home")
        # Only the plain one says what it is.
        tells = screen.look_of_it == "plain"
        screen.sees("the first page says so as well", home=True, asks_for=lambda t: not tells or any(f"once more {word}" in x and "LOCKBOX_KEY" in x for x in t.split("\n")), seconds=8)
        # The list comes in every few seconds, and does not know of it.
        time.sleep(4)
        screen.sees("and goes on saying it", home=True, asks_for=lambda t: not tells or f"once more {word}" in t)
        screen.shot("3-home", 0.3)
        back_to(screen, again, "plea")
        screen.sees("a click leads there", home=False, asks=1, chat=f"default/{again}")
        screen.press("not-now")
        began = time.time()
        until("without it the agent goes on at once", lambda: busy(again) == "idle", 10)
        assert "LOCKBOX_KEY" not in keys(), keys()
        # There is no browser here. Hermes would wait for one for three quarters of a minute.
        page = begun(screen, f"peek at the page {word}")
        until("what cannot be done is said at once", lambda: busy(page) == "idle" and len(transcript(page)) > 2, 12)


def stops(screen):
    """Interrupts a long answer with Escape."""
    with screen.khorne():
        chat = begun(screen, "tell me a story")
        screen.shot("1-telling", 4)
        screen.key("Escape")
        until("it stops", lambda: busy(chat) == "idle", 8)
        screen.shot("2-stopped", 0.3)


def fails(screen):
    """Says so when a turn fails."""
    with screen.khorne():
        chat = begun(screen, "please fail")
        until("it is over", lambda: busy(chat) == "idle")
        screen.shot("1-failed", 1)


def jumps(screen):
    """Finds things by their name with Ctrl K."""
    with screen.khorne():
        screen.key("Ctrl", "k")
        screen.sees("the palette is there", palette=True)
        screen.shot("1-open", 0.4)
        screen.write("long")
        screen.shot("2-found", 0.3)
        screen.key("Enter")
        screen.sees("it opens the chat that was picked", palette=False, title="The long one", said=lambda n: n > 50)
        screen.shot("3-there", 1)
        screen.key("Ctrl", "k")
        screen.write("forge")
        screen.key("Down")
        screen.shot("4-second", 0.3)
        screen.key("Escape")
        screen.write("typed after leaving")
        screen.sees("then the keys are for the message again", palette=False, draft="typed after leaving")
        screen.shot("5-left", 0.3)


def switches(screen):
    """Goes from agent to agent, and begins a chat with one of them."""
    with screen.khorne():
        screen.press("agent:forge")
        screen.sees("a click goes to Forge", spot="forge")
        screen.shot("1-forge", 0.4)
        screen.hold("Ctrl")
        screen.shot("2-numbers", 0.3)
        screen.let_go("Ctrl")
        screen.key("Ctrl", "3")
        screen.sees("a number goes to Scribe", spot="scribe")
        screen.shot("3-scribe", 0.4)
        screen.key("Ctrl", "Up")
        screen.sees("an arrow goes back up", spot="forge")
        screen.shot("4-forge", 0.4)
        chat = begun(screen, "hello forge", "forge")
        until("it is over", lambda: busy(chat, "forge") == "idle")
        screen.key("Ctrl", "0")
        screen.sees("0 goes to all of them", spot="all", home=True)
        screen.shot("5-all", 0.9)
        screen.press("agent:forge")
        # Unless another scenario has just made Forge ask something: that comes first.
        screen.sees("and from there one comes back to where one was", spot="forge", home=False, chat=lambda c: c.startswith("forge/") and len(c) > 6)
        screen.press("home")
        screen.sees("the name leads to all of them, too", home=True)


def plains(screen):
    """The plain look: the agents behind a name, what they can do and have made above the chats, and a message in a frame of its own."""
    with screen.khorne():
        screen.key("Ctrl", ",")
        screen.press("part:look")
        screen.press("look:plain")
        screen.sees("it is plain", look="Look.Plain", settings=True)
        screen.look_of_it = "plain"
        screen.shot("1-settings", 0.6)
        screen.key("Ctrl", "0")
        screen.sees("the first page has the agents in a list", home=True)
        screen.shot("2-home", 0.6)
        screen.press("agent:scribe")
        screen.sees("one of them leads to its chats", home=False, spot="scribe")
        screen.press("switch")
        screen.sees("its name leads to the others", menu=True)
        screen.shot("3-switch", 0.4)
        screen.press("choice:forge")
        screen.sees("one is with another now", menu=False, spot="forge")
        screen.press("new")
        screen.sees("the pen begins a new chat", chat="forge/")
        screen.shot("4-new", 0.4)
        words = f"please remove the junk, {unique()}"
        screen.press("writer")
        screen.write(words)
        screen.press("send")
        chat = until("the round button sends it", lambda: [i for i, c in chats("forge").items() if words in (c["preview"] or c["title"])])[0]
        until("it asks", lambda: busy(chat, "forge") == "waiting")
        screen.shot("5-asked", 0.8)
        time.sleep(0.6)
        screen.press("ask:0")
        until("and may", lambda: busy(chat, "forge") == "idle")
        # What works on the message is behind one button beside it.
        screen.press("works")
        screen.sees("a panel opens", menu=True)
        screen.press("effort:high")
        screen.sees("a press on the scale sets how long it thinks, and the panel stays", menu=True, effort="high")
        screen.shot("6-works", 0.4)
        screen.key("Right")
        screen.sees("and so do the arrows", menu=True, effort="xhigh")
        screen.key("Escape")
        screen.sees("Escape closes it", menu=False)
        screen.key("Ctrl", "m")
        screen.sees("the key opens it as well", menu=True, palette=False)
        screen.key("Escape")
        screen.sees("and Escape closes it", menu=False)
        screen.over("attach")
        screen.sees("a sign says what it is", tip="Attach")
        screen.shot("6-tip", 0.2)
        screen.over("speak")
        screen.sees("and the next one as well", tip="Speak", seconds=1)
        screen.over("writer")
        screen.sees("until it is left", tip="")
        screen.press("more")
        screen.sees("the title has what can be done with the chat", menu=True)
        screen.key("Escape")
        screen.press("beside")
        screen.sees("something can stand beside it", beside=lambda b: bool(b))
        screen.shot("7-beside", 0.6)
        screen.press("beside")
        screen.sees("and leave", beside="")
        screen.press("panel")
        screen.sees("without the list there is only the chat", narrow=True)
        screen.shot("8-narrow", 0.4)
        screen.press("panel")
        screen.press("groups")
        screen.sees("the groups are in the sidebar", spot="@groups")
        screen.press("agent:forge")
        screen.press("skills")
        screen.sees("what the agent can do is a click away", settings=True, setup="skills")
        screen.shot("9-skills", 0.4)
        screen.key("Escape")
        screen.sees("and back", settings=False)
        screen.over("routines")
        screen.sees("a sign at the foot says what it is", tip="Routines")
        screen.press("routines")
        screen.sees("and leads to what it does by itself", settings=True, setup="routines", whose="forge")
        screen.key("Escape")
        screen.sees("and back from there", settings=False)
        screen.over("usage")
        screen.sees("the other sign at the foot says what it is", tip="Usage")
        screen.press("usage")
        screen.sees("and leads to what was used", settings=True, setup="usage")
        screen.shot("10-usage", 0.6)
        screen.key("Escape")
        screen.key("Ctrl", "0")
        screen.sees("on the first page", home=True)
        screen.press("usage")
        screen.sees("it is a line of its own", settings=True, setup="usage")
        screen.sees("and what it was opened from stays behind it", floats=True, home=True)
        screen.click(160, 500)
        screen.sees("a click beside the settings shuts them", settings=False, home=True)
        screen.press("agent:forge")
        screen.sees("and back at the agent", home=False, spot="forge")
        screen.press("library")
        screen.sees("and so is what they have made, with the list beside it", library=True, slim=False)
        screen.shot("11-library", 0.8)
        screen.key("Ctrl", ",")
        screen.sees("the settings are over that as well", settings=True, floats=True, library=True)
        screen.shot("12-over-it", 0.6)
        screen.key("Escape")
        screen.sees("one step back leads to the library", settings=False, library=True)
        screen.key("Escape")
        screen.sees("and the next one out of it", library=False)
        screen.press("settings")
        screen.sees("and the settings", settings=True)
        screen.key("Escape")
        screen.press("projects")
        screen.sees("the projects are behind the name", palette=True)
        screen.key("Escape")
        screen.press("home")
        screen.sees("and the line above the list leads back to all of them", home=True)
    with screen.khorne(remember=True):
        screen.sees("it is as plain the next time", look="Look.Plain")


def trades(screen):
    """In the plain look: chooses a model by who offers it, and by typing, and likes one best."""
    with screen.khorne():
        screen.press("agent:default")
        chat = begun(screen, f"hello {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        works = lambda: gateway("", ("session.resume", {"session_id": chat, "omit_messages": True}))[0]["info"]["model"]
        screen.press("works")
        screen.sees("a panel opens", menu=True, market=lambda m: m != "")
        sellers = list(dict.fromkeys(x[7:] for x in screen.those("seller:")))
        assert len(sellers) >= 2, sellers
        first = screen.told()["market"].split(" ")[0]
        assert first in sellers, "it does not begin with whom the model in use is from"
        screen.shot("1-open", 0.4)
        other = next(x for x in sellers if x != first)
        screen.press(f"seller:{other}")
        screen.sees("a click shows what somebody else has", market=lambda m: m.startswith(f"{other} "), menu=True)
        # Hermes gets its catalog while this goes on, and khorne asks until it is there.
        known = lambda g: [x for x in g.split(" | ") if x.split(": ")[0].split("/")[-1] != x.split(": ")[1].rsplit(", ", 1)[0] and x[-1] in "KM"]
        screen.sees("they have the names people call them by, and it says how much each can keep in mind", goods=lambda g: len(known(g)) > 1, seconds=90)
        goods = [x for x in screen.told()["at"] if x.startswith("good:")]
        screen.shot("2-other", 0.3)
        screen.press(goods[-1])
        screen.sees("a click takes a model, and the panel is gone", menu=False)
        until("Hermes works with it", lambda: works() == goods[-1][5:])
        screen.key("Ctrl", "m")
        screen.sees("the key opens the panel where that one is from", menu=True, palette=False, market=lambda m: m.startswith(f"{other} "))
        screen.key("Tab")
        screen.sees("Tab goes to who comes next", market=lambda m: not m.startswith(f"{other} "))
        screen.write("made-up")
        screen.sees("what is typed is looked for among all of them", market=lambda m: " made-up " in m and not m.endswith(" 0"))
        screen.shot("3-found", 0.3)
        found = next(x[5:] for x in screen.told()["at"] if x.startswith("good:"))
        screen.over(f"good:{found}")
        screen.press(f"star:{found}")
        screen.sees("it is liked best, and the panel stays", stars=found, menu=True)
        screen.key("Enter")
        screen.sees("Enter takes the first", menu=False)
        until("Hermes works with it", lambda: works() == found)
        screen.press("works")
        screen.press("seller:favorites")
        screen.sees("those that are liked best are together", market="*  1")
        screen.shot("4-best", 0.3)
        # The wheel stays in the panel.
        screen.wheel(3)
        screen.key("Escape")
        screen.sees("Escape closes it", menu=False)


def drafts(screen):
    """What was typed for one chat is still there after a look at another."""
    with screen.khorne():
        screen.press("agent:scribe")
        screen.sees("the agent is there", spot="scribe")
        time.sleep(0.4)
        screen.press(screen.listed()[1])
        first = screen.sees("a chat is open", chat=lambda c: c.startswith("scribe/") and len(c) > 7)["chat"]
        screen.write("half a thought")
        screen.key("Alt", "Down")
        screen.sees("another chat begins empty", draft="", chat=lambda c: c != first)
        screen.shot("1-other", 0.6)
        screen.key("Alt", "Up")
        screen.sees("what was typed is still there", draft="half a thought", chat=first)
        screen.shot("2-back", 0.6)
        screen.key("Ctrl", "n")
        screen.sees("a new chat begins empty too", draft="", chat="scribe/")


def searches(screen):
    """Finds chats by their title."""
    with screen.khorne():
        screen.press("agent:scribe")
        screen.key("Ctrl", "f")
        screen.write("the")
        screen.sees("the list has what fits", query="the", chats=lambda n: 3 <= n <= 12)
        screen.shot("1-found", 0.4)
        screen.key("Enter")
        screen.sees("the first one is open", query="", title=lambda t: "the" in t)
        screen.shot("2-opened", 0.8)
        # Within a chat the shorter one looks for something in it.
        screen.key("Ctrl", "Shift", "f")
        screen.write("zzz")
        screen.sees("nothing fits this", chats=0)
        screen.shot("3-nothing", 0.4)
        screen.key("Escape")
        screen.write("back in the message")
        screen.sees("Escape goes back to the message", query="", draft="back in the message")
        screen.shot("4-left", 0.4)


def scrolls(screen):
    """Moves through a long chat and a long list."""
    with screen.khorne():
        screen.press("agent:default")
        goes_to(screen, "the long one")
        time.sleep(1)
        end = screen.sees("it is at its end", follow=True, scroll=lambda y: y > 5000)["scroll"]
        screen.shot("1-end", 0.5)
        screen.move(940, 500)
        screen.wheel(-15)
        screen.sees("the wheel goes up", follow=False, scroll=lambda y: end - 1300 < y < end - 800)
        screen.shot("2-up", 0.5)
        screen.press("latest")
        screen.sees("a button goes back", follow=True, scroll=lambda y: abs(y - end) < 300)
        screen.shot("3-latest", 0.5)
        for _ in range(12):
            screen.key("PageUp", pause=0.03)
        screen.sees("pages go further", scroll=lambda y: y < end - 5000)
        screen.shot("4-pages", 0.5)
        for place, what in (("writer", "over the message"), ("works" if screen.look_of_it == "plain" else "effort", "over a button")):
            was = screen.told()["scroll"]
            screen.over(place)
            screen.wheel(3)
            screen.sees(f"the wheel works {what}, too", scroll=lambda y: y > was + 150)
        screen.move(330, 600)
        screen.wheel(6)
        screen.sees("and over the list it moves that", list=lambda y: y > 100)
        screen.shot("5-list", 0.5)


def peeks(screen):
    """Shows what a chat is about when the pointer rests on it."""
    with screen.khorne():
        screen.press("agent:scribe")
        time.sleep(0.4)
        rows = screen.listed()
        screen.over(rows[1])
        first = screen.sees("a card comes up", peek=lambda c: c != "")["peek"]
        screen.shot("1-peek", 1)
        screen.over(rows[3])
        screen.sees("and another one", peek=lambda c: c not in ("", first))
        screen.shot("2-next", 0.5)
        screen.move(900, 300)
        screen.sees("and goes", peek="")
        screen.shot("3-gone", 0.5)


def frames(screen):
    """Moves, resizes and maximizes the window."""
    with screen.khorne("--demo", f"chat:{screen.look_of_it}"):
        screen.drag(900, 95, 780, 55)
        screen.shot("1-moved")
        # Its corner is at 1250, 850 now.
        screen.move(1252, 500)
        screen.shot("2-edge", 0.2)
        screen.drag(1250, 850, 1010, 700)
        screen.sees("its corner makes it smaller", size=lambda x: 990 <= int(x.split("x")[0]) <= 1010 and 660 <= int(x.split("x")[1]) <= 680)
        screen.shot("3-smaller")
        screen.click(480, 57, times=2)
        screen.sees("two clicks fill the screen", size=f"{SIZE[0]}x{SIZE[1]}")
        screen.shot("4-maximized", 1)
        screen.click(700, 27, times=2)
        screen.sees("and two more do not", size=lambda x: int(x.split("x")[0]) < 1100)
        screen.shot("5-back", 1)
        screen.write("still typing")
        screen.sees("the keys were not lost over it", draft="still typing")
        screen.shot("6-typed", 0.3)


def fills(screen):
    """Is as large as the screen from the start when it was so at the end, and gets its old size back."""
    (memory := OUT / f"{screen.name}.state" / "khorne").mkdir(parents=True, exist_ok=True)
    (memory / "window.json").write_text(json.dumps({"look": screen.look_of_it, "w": 1100, "h": 700, "full": True}))
    # Below the posters it is as good as black.
    is_there = lambda: sum(screen.pixel(SIZE[0] // 2, SIZE[1] - 14)) < 50
    # Where nothing else is in the bar, which in a mirror is on the other side.
    bar = SIZE[0] - 435 if screen.language == "ar" else 435
    with screen.khorne(remember=True):
        screen.sees("it fills the screen", size=f"{SIZE[0]}x{SIZE[1]}")
        assert is_there(), "it is not to be seen"
        screen.shot("1-full")
        screen.click(bar, 20, times=2)
        screen.sees("two clicks on the bar, and it is as it was", size="1100x700")
        screen.shot("2-back", 0.8)
        assert not is_there()
        screen.click(bar, (SIZE[1] - 700) // 2 + 20, times=2)
        screen.sees("and two more", size=f"{SIZE[0]}x{SIZE[1]}")
        until("which one sees", is_there)


def copies(screen):
    """Copies code, pastes it, and edits what is written."""
    with screen.khorne():
        chat = begun(screen, "hello, copy this")
        until("it is over", lambda: busy(chat) == "idle")
        time.sleep(0.5)
        screen.press(screen.those("take:")[0])
        screen.shot("1-copied", 0.2)
        screen.press("writer")
        screen.write("run ")
        screen.key("Ctrl", "v")
        screen.key("Shift", "Enter")
        screen.write("second line")
        screen.hold("Shift")
        screen.key("Home")
        screen.let_go("Shift")
        screen.shot("2-pasted", 0.4)
        screen.key("End")
        screen.key("Enter")
        want = "run sudo systemctl restart logrotate.timer\nsecond line"
        until("it arrived as it was written", lambda: any(want in str(m) for m in transcript(chat)))
        screen.shot("3-sent", 1)


def transcript(chat, agent=""):
    return [r.get("text") for r in gateway(agent, ("session.transcript", {"session_id": chat, "order": "latest", "limit": 50}))[0]["rows"]]


def pins(screen):
    """Pins a chat from its line."""
    with screen.khorne():
        screen.press("agent:forge")
        screen.key("Ctrl", "f")
        screen.write("release")
        chat, was = next((i, c["pinned"]) for i, c in chats("forge").items() if c["title"] == "Release notes for the parser")
        screen.over(f"chat:forge/{chat}")
        screen.shot("1-over", 0.3)
        screen.press(f"pin:forge/{chat}")
        until("Hermes has let go of it" if was else "Hermes has pinned it", lambda: chats("forge")[chat]["pinned"] != was)
        screen.key("Escape")
        screen.shot("2-pinned", 0.5)


def views(screen):
    """Looks at what an agent has written, beside the chat."""
    with screen.khorne():
        chat = begun(screen, f"make the report in {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        screen.press("fact:changes")
        screen.sees("what was changed is one click below the title", beside="Side.Changes")
        screen.shot("1-changes", 1)
        screen.press("fact:folder")
        screen.sees("and so is its folder", beside="Side.Files")
        screen.press("fact:folder")
        screen.sees("once more puts it away", beside="")
        screen.key("Ctrl", "e")
        screen.sees("a key brings it back", beside="Side.Files")
        screen.press("side:changes")
        screen.sees("with what was changed", beside="Side.Changes")
        files = screen.those("wrote:")
        screen.press(files[0])
        first = screen.sees("a file is open", beside=lambda p: p.startswith("/"))["beside"]
        screen.shot("2-diff", 0.8)
        screen.press("differs:1")
        screen.shot("2-whole", 0.8)
        screen.press("back")
        screen.sees("and the way back leads to all of them", beside="Side.Changes")
        for file in files[1:]:
            screen.press(file)
            if screen.sees("another one is open", beside=lambda p: p.startswith("/") and p != first)["beside"].endswith(".md"):
                break
            screen.press("back")
        screen.press("differs:1")
        screen.shot("3-page", 0.8)
        goes_to(screen, "files of this")
        screen.sees("the files are there", beside="Side.Files")
        time.sleep(0.5)
        screen.press("strip:0")
        screen.shot("4-files", 0.6)


def points(screen):
    """Opens what a message names: a picture, a file, and steps of the agent."""
    with screen.khorne():
        chat = begun(screen, f"make the report in {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        screen.shot("1-chat", 1)
        screen.move(760, 640)
        screen.wheel(-6)
        screen.sees("it is not at the end anymore", follow=False)
        screen.press(screen.those("steps:")[0])
        screen.sees("a click on the steps shows them whole", open=1)
        screen.shot("2-step", 0.8)


def stars(screen):
    """Likes a model best, comes back to a chat later, and finds both as they were after khorne was closed."""
    with screen.khorne():
        screen.press("agent:default")
        chat = begun(screen, f"remember this one, {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        screen.key("Ctrl", "m")
        screen.sees("the models are listed", palette=True, finds=lambda n: n > 1)
        # The star is at the end of the first line.
        screen.write("made-up")
        screen.sees("only those are left", finds=lambda n: 1 <= n <= 3, named=lambda n: n.startswith("made-up-1"))
        screen.press("star:0")
        screen.sees("it is liked best", stars="made-up-1", palette=True)
        screen.shot("1-star")
        screen.key("Escape")
        screen.press(f"chat:default/{chat}", button=0x111)
        screen.press("choice:mark_it_as_new")
        screen.sees("the chat is new again, and is left for that", marked=1, chat="default/", news=lambda n: "default" in n)
        until("Hermes knows that as well", lambda: any(s["id"] == chat and s.get("unread") for s in asks("/api/sessions?limit=20&order=recent")["sessions"]))
        # What has changed is written down every few seconds.
        time.sleep(3.5)
    with screen.khorne(remember=True):
        screen.sees("both are as they were", stars="made-up-1", marked=1, news=lambda n: "default" in n, seconds=8)
        screen.press("agent:default")
        screen.press(f"chat:default/{chat}")
        screen.sees("once it is opened it is not new anymore", marked=0)
        until("and Hermes knows", lambda: any(s["id"] == chat and not s.get("unread") for s in asks("/api/sessions?limit=20&order=recent")["sessions"]))


def stands(screen):
    """Has an agent write to another one, in the chat that is always there, and reads what the other one has got."""
    with screen.khorne():
        screen.press("agent:scribe")
        screen.sees("there is none yet, but a way to it", standing="scribe: ")
        screen.key("Ctrl", ",")
        screen.press("part:chats")
        screen.sees("its page is there", setup="chats", reading=False, says=lambda s: "Agents may write to each other" in s)
        screen.shot("1-page")
        screen.press("flip:rule:agent.bot_mode_protocol")
        until("they may write to each other", lambda: any("hermes-bots" in (p.get("ui_meta") or {}) for p in gateway("", ("profiles.list", {}))[0]["profiles"]))
        screen.key("Escape")
        screen.press("agent:scribe")
        screen.press("standing")
        screen.sees("it is empty, and has the name of the agent", chat="scribe/", said=0, title="Scribe")
        screen.write("please tell forge that we need labels with numbers on them")
        screen.key("Enter")
        screen.sees("it is asked for", said=lambda n: n >= 3, running=False, standing=lambda s: "The answer comes here" in s, seconds=20)
        screen.shot("2-asked")
        # The other one answers in its own.
        screen.press("agent:forge")
        screen.sees("the other one has got it, and has answered", standing=lambda s: "Ten of them fit" in s, seconds=20)
        screen.press("standing")
        screen.sees("it stands there under the name of who has written it", said=lambda n: n >= 2, title="Forge")
        screen.shot("3-arrived", 1)


def hunts(screen):
    """Looks for words in one chat: those that are there many times, and those that were said once, before all that was read."""
    with screen.khorne():
        goes_to(screen, "The long one")
        screen.sees("its chat is open", title="The long one", palette=False, said=lambda n: n > 50)
        screen.key("Ctrl", "f")
        screen.write("logrotate")
        screen.sees("it is found in all of the chat", hunt=lambda h: h == "logrotate: 59 of 59", seconds=10)
        screen.shot("1-many")
        screen.key("Enter")
        screen.key("Enter")
        screen.sees("Enter goes further up", hunt="logrotate: 57 of 59")
        screen.key("Shift", "Enter")
        screen.sees("and with Shift down again", hunt="logrotate: 58 of 59")
        screen.key("Ctrl", "a")
        screen.write("cafe")
        screen.sees("other words as well, however they are written", hunt="cafe: 2 of 2", follow=False, seconds=10)
        screen.shot("2-once", 0.8)
        screen.press("hunt:up")
        screen.sees("the arrows do the same", hunt="cafe: 1 of 2")
        screen.key("Escape")
        screen.sees("it is left with Escape, and one can write again", hunt="", keys="Aim.Writer")
        # What a command has answered is found as well, and is unfolded for that.
        chat = begun(screen, "please look around")
        until("it is over", lambda: busy(chat) == "idle")
        screen.key("Ctrl", "f")
        screen.write("echo two")
        screen.sees("a command is found where it was run", hunt=lambda h: h.startswith("echo two: ") and not h.endswith("of 0"), open=1, seconds=8)
        screen.shot("3-steps", 0.8)
        screen.key("Escape")
        # Where no chat is open the same key is about the list of them.
        screen.key("Ctrl", "n")
        screen.key("Ctrl", "f")
        screen.sees("in a new chat it filters the list", keys="Aim.Search", hunt="")


def pursues(screen):
    """Gives a chat a goal and has it rest, go on and given up; and has something done again and again."""
    with screen.khorne():
        chat = begun(screen, "hello, there is something to do")
        until("it is over", lambda: busy(chat) == "idle")
        screen.write("/goal tidy the attic")
        screen.key("Enter")
        screen.sees("its goal stands above the message", vow=lambda v: v.startswith("On, tidy the attic"), seconds=12)
        screen.sees("it goes on by itself, and says what is missing", vow=lambda v: "of 9 shelves" in v, seconds=20)
        screen.shot("1-goal")
        screen.press("vow:rest")
        screen.sees("it rests", vow=lambda v: v.startswith("Paused"))
        until("the agent rests as well", lambda: busy(chat) == "idle", 15)
        screen.shot("2-rests")
        said = screen.told()["said"]
        screen.press("vow:go-on")
        screen.sees("it goes on", vow=lambda v: v.startswith("On"), said=lambda n: n > said, seconds=15)
        screen.press("vow:drop")
        screen.sees("it is given up", vow="")
        until("nobody works on it anymore", lambda: busy(chat) == "idle", 20)
        # Somebody has to do something themselves first.
        screen.write("/goal sort the cellar")
        screen.key("Enter")
        screen.sees("it says whose turn it is", vow=lambda v: v.startswith("Paused") and "unlock the cellar" in v, seconds=25)
        screen.shot("3-needs-you")
        screen.press("vow:drop")
        screen.write("/loop 10m look whether the bread is done")
        screen.key("Enter")
        screen.sees("something is done again and again", refrain=lambda r: r.startswith("On, look whether the bread is done, 600"), seconds=15)
        until("the first time is over", lambda: busy(chat) == "idle", 20)
        screen.shot("4-again")
        screen.press("refrain:rest")
        screen.sees("that rests as well", refrain=lambda r: r.startswith("Paused"))
        screen.press("refrain:drop")
        screen.sees("and ends", refrain="")


def ticks(screen):
    """Watches how an agent gets on with what it has to do, in the chat and from the first page."""
    with screen.khorne():
        chat = begun(screen, "please go step by step")
        screen.sees("it says how far it is", todo=lambda t: t.startswith("1 of ") or t.startswith("2 of "), seconds=15)
        screen.press("todo")
        screen.shot("1-all")
        screen.key("Ctrl", "0")
        screen.shot("2-first-page", 0.4)
        back_to(screen, chat, "work")
        screen.sees("it is far on by now", chat=f"default/{chat}", todo=lambda t: " of 5: " in t)
        until("it is over", lambda: busy(chat) == "idle", 40)
        screen.sees("all of it is done", running=False, todo=lambda t: t.startswith("5 of 5"))
        screen.shot("3-done")


def picks(screen):
    """Answers a question with more than one of its choices."""
    with screen.khorne():
        chat = begun(screen, "let me choose several")
        until("it asks", lambda: busy(chat) == "waiting")
        screen.press("pick:0")
        screen.press("pick:1")
        screen.press("pick:2")
        screen.press("pick:1")
        screen.sees("two of them are picked", ticked=lambda t: t.startswith("The fast one") and t.endswith("| The one in the attic"))
        screen.shot("1-picked")
        screen.press("that")
        until("it goes on", lambda: busy(chat) == "idle")
        # Both have reached the agent, each by itself.
        rows = gateway("", ("session.transcript", {"session_id": chat, "order": "latest", "limit": 20}))[0]["rows"]
        answer = next(json.loads(r["content"]) if isinstance(r["content"], str) else r["content"] for r in rows if r.get("role") == "tool")
        until("the agent has both", lambda: answer["responses"][0]["user_response"] == ["The fast one", "The one in the attic"], 1)


def offers(screen):
    """Is told what could be said next, does not want to see it once, and takes it the other time."""
    with screen.khorne():
        # Hermes has to know a chat a little before it guesses.
        begun(screen, "how full is the fast disk?")
        screen.sees("it answers", running=False, said=2, seconds=15)
        screen.write("and is that much?")
        screen.key("Enter")
        screen.sees("something could be said next", offers="And how full is the big disk?", seconds=15)
        screen.shot("1-offered")
        screen.key("Escape")
        screen.sees("it need not be seen", offers="", draft="")
        screen.write("and the other one?")
        screen.key("Enter")
        screen.sees("the next one comes with the next answer", offers="And how full is the big disk?", running=False, seconds=15)
        screen.key("Tab")
        screen.sees("one key writes it down, and nothing is sent", draft="And how full is the big disk?", offers="", said=6)
        screen.key("Enter")
        screen.sees("it is said like anything else", said=lambda n: n >= 7, draft="")


def unfolds(screen):
    """Shows all that was done for an answer: many steps, and a file so long that Hermes tells only of the first lines of it."""
    with screen.khorne() as app:
        chat = begun(screen, f"write something lengthy in {unique()}")
        until("it is over", lambda: busy(chat) == "idle", 40)
        screen.sees("the steps are there", steps=lambda s: s.count("|") >= 7)
        screen.shot("1-folded")
        screen.press(screen.those("steps:")[-1])
        screen.sees("a click shows them whole", open=1)
        screen.shot("2-unfolded", 0.8)
        screen.move(760, 400)
        screen.wheel(-60)
        screen.shot("3-above", 0.8)
        screen.press(screen.those("steps:")[-1])
        screen.sees("and another one folds them again", open=0)
        until("it is still there", lambda: app.poll() is None, 2)


def shows(screen):
    """All of it at once, on the whole screen."""
    with screen.khorne():
        screen.press("agent:default")
        chat = begun(screen, f"Please make the report about the disks in {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        screen.click(800, 78, times=2)
        screen.sees("two clicks fill the screen", full=True)
        # There is no shadow around it now.
        screen.corner = [0, 0]
        screen.key("Ctrl", "e")
        # What Git says of the folder stands above the files, and moves them down when it comes.
        screen.sees("the whole folder is asked about", git=lambda t: t != "", seconds=10)
        files = screen.those("wrote:")
        screen.press(files[0])
        screen.shot("1-diff", 0.8)
        screen.press("back")
        screen.press(files[1])
        screen.press("differs:1")
        screen.shot("2-page", 0.8)


def kinds(screen):
    """An agent shows files of many kinds, one after the other, and each looks like what it is."""
    place = HOME.parent / "kinds"
    place.mkdir(exist_ok=True)
    (place / "page.html").write_text("<!doctype html><style>body{font:16px sans-serif;margin:24px;background:#fff}h1{color:#b3122e}.b{height:90px;border-radius:12px;background:linear-gradient(90deg,#d3122e,#ffb199)}</style><h1>A page</h1><p>Drawn by a browser nobody sees.</p><div class=b></div>")
    (place / "table.csv").write_text("name,size,share\n" + "".join(f"disk {i},{i * 317},{i * 2.5}\n" for i in range(1, 60)))
    (place / "blob.bin").write_bytes(bytes(range(256)) * 20)
    subprocess.run(["magick", "-size", "900x600", "gradient:#d3122e-#120608", str(place / "picture.jpg")], check=True)
    subprocess.run(["magick", "-size", "600x850", "xc:white", "-fill", "#b3122e", "-pointsize", "48", "-annotate", "+60+120", "Page one", "(", "-size", "600x850", "xc:white", "-fill", "black", "-pointsize", "48", "-annotate", "+60+120", "Page two", ")", str(place / "paper.pdf")], check=True)
    with screen.khorne():
        chat = begun(screen, f"hello {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        for name in ("page.html", "paper.pdf", "table.csv", "picture.jpg", "blob.bin"):
            screen.write(f"show {place}/{name}")
            screen.key("Enter")
            time.sleep(0.4)
            until(f"the agent showed {name}", lambda: busy(chat) == "idle")
            screen.sees("it is there", beside=f"{place}/{name}")
            screen.shot(name.split(".")[0], 3.5 if name in ("page.html", "paper.pdf") else 1)
            if name in ("paper.pdf", "table.csv"):
                screen.move(1100, 500)
                screen.wheel(5)
                screen.sees("the wheel moves it", page=lambda y: y > 200)
        # The list has no room now; it comes as a drawer.
        screen.press("agent:default")
        screen.sees("a click on the agent opens it", drawer=True)
        screen.shot("drawer", 0.6)
        screen.press("agent:default")
        screen.sees("and another one shuts it", drawer=False)


def shells(screen):
    """Works in a terminal beside the chat."""
    with screen.khorne(SHELL="/bin/bash"):
        goes_to(screen, "terminal")
        time.sleep(0.8)
        screen.write("PS1='$ '; clear; echo typed; ls --color=always /; printf '\\e[1;31mred \\e[32mgreen \\e[33myellow \\e[34mblue \\e[35mpink \\e[36mcyan\\e[0m\\n'")
        screen.key("Enter")
        screen.shot("1-ran", 0.8)
        screen.write("touch from-khorne; python3 -c 'print(6*7)'; seq 60")
        screen.key("Enter")
        until("the shell did it", lambda: (HOME.parent / "from-khorne").exists())
        screen.shot("2-seq", 0.8)
        screen.write("top")
        screen.key("Enter")
        screen.shot("3-top", 1.5)
        screen.key("q")
        screen.key("Ctrl", "d")
        screen.sees("the shell has ended", terms="[ended]")
        screen.shot("4-over", 0.8)
        # Any key brings another one. Then there are more of them, each with its own.
        screen.key("Enter")
        screen.sees("there is another one", terms="[shell]")
        for word in ("two", "three"):
            screen.press("term:more")
            time.sleep(0.5)
            screen.write(f"PROMPT_COMMAND=; PS1='$ '; printf '\\e]0;{word}\\a'; clear; echo this is {word}")
            screen.key("Enter")
            screen.sees(f"it is called {word}", terms=lambda t: t.endswith(f"[{word}]"))
        screen.press("term:2")
        screen.sees("one goes to the second", terms="shell [two] three")
        screen.shot("5-three", 0.5)
        screen.key("Ctrl", "PageDown")
        screen.sees("and to the next with a key", terms="shell two [three]")
        # What is marked in it goes into the message.
        x, y = screen.place("term:2")
        screen.move(x - 40, y + 32)
        screen.click(x - 40, y + 32, times=3)
        screen.key("Ctrl", "Shift", "a")
        screen.sees("what is marked goes into the message", draft=lambda d: "three" in d and d.startswith("```"), keys="Aim.Writer")
        screen.press("end-term:3")
        screen.sees("it is ended", terms=lambda t: "three" not in t and t.count("[") == 1)


def renames(screen):
    """Renames, branches and archives a chat from its menu."""
    with screen.khorne():
        chat = begun(screen, f"hello {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        time.sleep(0.6)
        screen.press("more")
        screen.shot("1-menu", 0.4)
        screen.press("menu:0")
        screen.sees("it asks for the name", doubt=True)
        name = f"A better name {unique()}"
        screen.key("Ctrl", "a")
        screen.write(name)
        screen.shot("2-rename", 0.3)
        screen.key("Enter")
        until("Hermes knows the new name", lambda: chats()[chat]["title"] == name)
        before = set(chats())
        screen.press("more")
        screen.press("choice:branch_into_a_new_chat")
        new = until("there is a branch", lambda: [i for i in chats() if i not in before])[0]
        screen.shot("3-branched", 1.2)
        screen.press("more")
        screen.press("choice:put_it_away")
        until("it is put away", lambda: new not in chats())
        screen.shot("4-archived", 0.6)


def in_list(screen, name):
    """Presses something in the list of chats, which may be further down, as others begin chats at the same time. What is far from what
    is seen is not there at all."""
    down, was = 1, None
    for _ in range(60):
        said = screen.told()
        at = said["at"].get(name)
        y = at and screen.corner[1] + at[1]
        if at and 350 < y < 825:
            return screen.click(*screen.place(name))
        if said["list"] == was and not at:
            down = -down
        was = said["list"]
        x = SIZE[0] - 280 if screen.language == "ar" else 280
        screen.move(x, 600)
        screen.wheel((1 if y >= 825 else -1) if at else 2 * down)
    raise SystemExit(f"  NO  {name} does not come into sight")


def branches(screen):
    """Branches chats off each other, here and elsewhere, and folds them away. After a start all of that comes from Hermes' own database."""
    # Others branch chats at the same time, so that a new one may be theirs.
    def off(chat):
        screen.press("more")
        screen.press("choice:branch_into_a_new_chat")
        screen.sees("a branch is opened", chat=lambda c: c.startswith("default/") and not c.endswith((chat, "/")), seconds=10)
        new = screen.told()["chat"].partition("/")[2]
        until("Hermes has it as well", lambda: new in chats())
        return new
    with screen.khorne():
        first = begun(screen, f"hello {unique()}")
        until("it is over", lambda: busy(first) == "idle")
        time.sleep(0.6)
        one = off(first)
        screen.sees("the branch is below its chat", tree=lambda t: f"{first} .{one}" in t)
        two = off(one)
        screen.sees("and one of that below that", tree=lambda t: f"{first} .{one} ..{two}" in t)
        screen.shot("1-tree", 0.6)
        # Somebody branches one off elsewhere.
        seen = gateway("", ("session.resume", {"session_id": first, "omit_messages": True}))[0]
        done = gateway("", ("session.mutate", {"session_id": first, "request_id": unique(), "expected_revision": seen["revision"], "expected_generation": seen["execution_generation"], "operation": "branch", "payload": {}}))[0]
        three = (done.get("result") or done).get("branched_session_id")
        assert three, done
        words = f"and what else {unique()}"
        gateway("", ("session.resume", {"session_id": three, "omit_messages": True}), ("prompt.submit", {"session_id": three, "text": words, "submission_id": unique()}))
        until("something is said in it", lambda: any(words in str(m) for m in said_in(three)))
        screen.sees("it is found, and stands there as well", tree=lambda t: f".{three}" in t.split(" ") and f".{one} ..{two}" in t, seconds=15)
        until("it is over", lambda: busy(three) == "idle")
        screen.shot("2-elsewhere", 0.8)
        in_list(screen, f"branches:default/{first}")
        screen.sees("all of them are folded away", tree=lambda t: f"{first}+3" in t and one not in t and three not in t, chat=lambda c: c.endswith(two))
        screen.shot("3-folded", 0.4)
        # It is written down soon, and not at once.
        time.sleep(3.6)
    with screen.khorne(remember=True):
        screen.sees("they still are", tree=lambda t: f"{first}+3" in t, seconds=10)
        goes_to(screen, words)
        screen.sees("one that is opened from elsewhere is in sight", chat=lambda c: c.endswith(three), tree=lambda t: f".{three}" in t.split(" ") and f".{one} ..{two}" in t)
        screen.shot("4-after-a-start", 0.6)
        # It can be turned off in the settings, where it is found by its name.
        screen.key("Ctrl", ",")
        screen.press("finder")
        screen.write("forks")
        screen.sees("the settings know the word", sought=lambda s: s.startswith("Look"))
        screen.key("Enter")
        screen.sees("and lead there", setup="look")
        # It is below the languages, as those are of more use to whoever cannot read any of this.
        screen.bring_up("nests")
        screen.press("nests")
        screen.sees("no chat is below another one", tree="")
        screen.shot("5-turned-off", 0.6)
        screen.press("nests")
        screen.sees("until it is turned on again", tree=lambda t: f".{one} ..{two}" in t)
        screen.key("Escape")
        # Without the one between, the last one comes from the first.
        in_list(screen, f"chat:default/{one}")
        screen.sees("it is open", chat=lambda c: c.endswith(one))
        screen.press("more")
        screen.press("choice:put_it_away")
        until("it is put away", lambda: one not in chats())
        screen.sees("what comes from one that is put away is below the one before", tree=lambda t: f".{two}" in t.split(" ") and f".{one}" not in t.split(" "))
        screen.shot("6-without-one", 0.6)


def commands(screen):
    """Types commands, skills and names of files."""
    with screen.khorne():
        chat = begun(screen, f"hello {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        screen.write("/sta")
        screen.shot("1-hints", 0.4)
        screen.key("Tab")
        screen.key("Enter")
        screen.shot("2-status", 1)
        screen.write("look at @pi")
        screen.shot("3-files", 0.8)
        screen.key("Tab")
        screen.write("please")
        screen.shot("4-named", 0.3)
        screen.key("Enter")
        until("Hermes was told the file", lambda: any("@file:pid" in str(m) for m in transcript(chat)))
        until("it is over", lambda: busy(chat) == "idle")
        # A question beside the conversation is answered in its place, and Hermes does not remember it.
        aside = f"what is an inode {unique()}"
        screen.write(f"/btw {aside}")
        screen.key("Enter")
        screen.sees("a question beside it is answered", answered=lambda t: any(aside in x and "The log grew" in x for x in t.split("\n")), seconds=15)
        assert aside not in str(transcript(chat)), "it is in the chat"
        # Something for a chat of its own does not take this one away.
        own = f"tell me a story {unique()}"
        screen.write(f"/bg {own}")
        screen.key("Enter")
        there = until("it is begun beside this one", lambda: [i for i, c in chats("").items() if own in (c["preview"] or c["title"])])[0]
        screen.sees("and this one is still open", chat=f"default/{chat}", draft="")
        gateway("", ("session.resume", {"session_id": there, "omit_messages": True}), ("session.interrupt", {"session_id": there, "execution_generation": 1}))
        # While it is at work it can be told something, and what comes next waits.
        screen.write("tell me a story")
        screen.key("Enter")
        until("it is at work", lambda: busy(chat) != "idle")
        note, later = f"with a goat {unique()}", f"and then a list {unique()}"
        screen.write(f"/steer {note}")
        screen.key("Enter")
        screen.sees("it is told while it works", answered=lambda t: note in t and "with its next step" in t)
        screen.write(f"/queue {later}")
        screen.key("Enter")
        screen.sees("and what comes next is kept", answered=lambda t: later in t and "comes next" in t)
        screen.shot("5-told", 0.4)
        screen.key("Escape")
        screen.sees("whoever stops it is asked what is to become of that", held=True, waits=later, running=False, seconds=8)
        screen.press("unsend")
        screen.sees("and can drop it", held=False, waits="")
        screen.write("/tools")
        screen.key("Escape")
        screen.key("Enter")
        screen.sees("where something is set has its page", setup="tools")
        screen.press("shut")
        until("it is over", lambda: busy(chat) == "idle", 30)
        screen.key("Ctrl", "m")
        screen.shot("5-models", 0.8)
        screen.write("luna")
        screen.key("Enter")
        screen.shot("6-chosen", 1)
        until("Hermes uses it", lambda: gateway("", ("session.resume", {"session_id": chat, "omit_messages": True}))[0]["info"]["model"].endswith("luna"))


def edits(screen):
    """Changes a message that was sent, and sends it again."""
    with screen.khorne():
        chat = begun(screen, f"hello {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        screen.shot("1-before", 0.8)
        screen.over("said:0/0")
        screen.press("edit:0")
        screen.sees("it can be written anew", editing=True)
        screen.shot("2-editing", 0.4)
        screen.key("Ctrl", "a")
        screen.write("something else")
        screen.key("Enter")
        until("only the new message is there", lambda: [m for m in transcript(chat) if m and "hello" in m] == [] and any("something else" in str(m) for m in transcript(chat)))
        screen.shot("3-after", 1)


def reads(screen):
    """Reads a chat with one of each in it."""
    with screen.khorne():
        goes_to(screen, "everything")
        end = screen.sees("it is open", title="Everything Markdown can do", scroll=lambda y: y > 1000)["scroll"]
        screen.shot("1-end", 1)
        screen.move(940, 500)
        screen.wheel(-11)
        middle = screen.sees("up", scroll=lambda y: y < end - 500)["scroll"]
        screen.shot("2-middle", 0.6)
        screen.wheel(-14)
        screen.sees("and further up", scroll=lambda y: y < middle - 500)
        screen.shot("3-start", 0.6)


def selects(screen):
    """Selects text with the mouse and copies it: a word, a stretch over paragraphs, code beside the chat."""
    with screen.khorne():
        chat = begun(screen, f"hello {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        time.sleep(0.5)
        # From within the first line to within the code.
        first = screen.place("said:1/0")
        code = screen.place(screen.those("code:1/")[0])
        left = screen.corner[0] + screen.told()["at"]["said:1/0"][0] - screen.told()["at"]["said:1/0"][2] / 2
        screen.drag(left + 44, first[1], left + 160, code[1])
        screen.shot("1-marked", 0.3)
        screen.key("Ctrl", "c")
        screen.key("Ctrl", "v")
        screen.shot("2-pasted", 0.4)
        screen.key("Enter")
        until("the right text was copied", lambda: any("what I found:\n1. The log grew because nothing rotated it.\n2. journalctl keeps" in str(m) and "\n\nsudo systemctl r" in str(m) for m in transcript(chat)))
        until("it is over", lambda: busy(chat) == "idle")
        # There is code further below, which has nothing to do with it.
        screen.click(left + 60, screen.place("said:3/0")[1], times=2)
        screen.key("Ctrl", "c")
        screen.shot("3-word", 0.4)
        env = {k: v for k, v in os.environ.items() if k != "DISPLAY"} | {"WAYLAND_DISPLAY": os.environ["KHORNE_SCREEN"]}
        until("one word was copied and nothing else", lambda: subprocess.run(["wl-paste", "-n"], env=env, capture_output=True, text=True, timeout=10).stdout == "what", 5)


def mirrors(screen):
    """Writes Arabic, points into it and copies out of it, in a window that is read from right to left; for ":ar" only. What is said here of
    left and right is the other way around on the screen, see `across` in robot.py."""
    text = "شغّل docker compose الآن، وفيه 48 210 ملفًا"
    env = {k: v for k, v in os.environ.items() if k != "DISPLAY"} | {"WAYLAND_DISPLAY": os.environ["KHORNE_SCREEN"]}
    copied = lambda: subprocess.run(["wl-paste", "-n"], env=env, capture_output=True, text=True, timeout=10).stdout

    def put(t):
        # Both have a window for a moment, which takes the keys.
        subprocess.run(["wl-copy", "--", t], env=env, check=True, timeout=10)
        until("it can be pasted", lambda: copied() == t, 5)
        screen.sees("khorne is in front again", active=True)
    with screen.khorne():
        chat = begun(screen, f"hello {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        put(text)
        screen.press("writer")
        screen.key("Ctrl", "v")
        screen.sees("it stands there as it was written", draft=text)
        screen.write("!")
        screen.sees("it goes on where it ends", draft=f"{text}!")
        screen.shot("1-written", 0.4)
        # The arrows go to where they point, and so does the pointer.
        screen.key("Right")
        screen.key("Backspace")
        screen.sees("the arrow to the right goes back", draft=f"{text[:-1]}!")
        (x, y), wide = screen.place("writer"), screen.told()["at"]["writer"][2]
        screen.click(x - wide / 2 + 3, y)
        screen.write("12 ")
        screen.sees("the pointer meets the beginning on the right", draft=f"12 {text[:-1]}!")
        screen.key("End")
        screen.key("Home")
        screen.write("3")
        screen.sees("and so does the key for it", draft=f"312 {text[:-1]}!")
        screen.key("Ctrl", "a")
        screen.key("Ctrl", "v")
        screen.sees("all of it can be written over", draft=text)
        screen.key("Enter")
        until("it was said", lambda: any(text in str(m) for m in transcript(chat)))
        until("it is over", lambda: busy(chat) == "idle")
        time.sleep(0.5)
        (x, y), wide = screen.place("said:2/0"), screen.told()["at"]["said:2/0"][2]
        screen.click(x - wide / 2 + 12, y, times=2)
        screen.key("Ctrl", "c")
        screen.shot("2-word", 0.3)
        until("two clicks take the first word, which is on the right", lambda: copied() == "شغّل", 5)
        screen.drag(x - wide / 2 + 1, y, x + wide / 2 + 6, y)
        screen.key("Ctrl", "c")
        screen.shot("3-line", 0.3)
        until("all of the line, in the order in which it is read", lambda: copied() == text, 5)
        # The answer is in English and begins on the left, which is the right for a robot in a mirror.
        (x, y), wide = screen.place("said:3/0"), screen.told()["at"]["said:3/0"][2]
        screen.click(x + wide / 2 - 12, y, times=2)
        screen.key("Ctrl", "c")
        screen.shot("4-english", 0.3)
        until("a paragraph in English begins on the left", lambda: copied() == "Here", 5)


def homes(screen):
    """The first page: picks whom to write to, answers a question from there, and opens what is new."""
    name = f"Evening letter {unique()}"
    gateway("scribe", ("cron.manage", {"action": "add", "name": name, "prompt": "Write the evening letter", "schedule": "30 20 * * *"}))
    with screen.khorne():
        screen.sees("the first page is there", home=True, to="default")
        screen.shot("1-home", 0.5)
        screen.press("to")
        screen.sees("whom it goes to can be picked", menu=True)
        screen.shot("2-whom", 0.4)
        screen.press("menu:2")
        screen.sees("with the mouse", menu=False, home=True, to="scribe")
        screen.press("to")
        screen.sees("or", menu=True)
        for _ in range(2):
            screen.key("Down")
        screen.key("Enter")
        screen.sees("with the keys", menu=False, home=True, to="forge")
        words = f"please remove the junk, {unique()}"
        before = set(chats("forge"))
        screen.write(words)
        screen.shot("3-written", 0.3)
        screen.key("Enter")
        chat = until("Forge has got it", lambda: [i for i, c in chats("forge").items() if i not in before and words in (c["preview"] or c["title"])])[0]
        screen.sees("and its chat is open", home=False, spot="forge")
        until("it asks", lambda: busy(chat, "forge") == "waiting")
        screen.key("Ctrl", "0")
        screen.sees("the first page is back", home=True)
        screen.shot("4-asked", 1)
        # The poster shows what waits longest, and somebody else's question may have come first.
        for _ in range(6):
            if busy(chat, "forge") != "waiting":
                break
            screen.press("yes:forge")
            time.sleep(1)
        until("it was allowed from there", lambda: busy(chat, "forge") == "idle")
        screen.sees("and is new when it is done", news=lambda n: "forge" in n, seconds=8)
        screen.shot("5-new", 0.6)
        screen.press("agent:forge")
        screen.sees("a click on Forge opens it", chat=f"forge/{chat}", home=False, news=lambda n: "forge" not in n)
        if screen.look_of_it == "loud":
            # Below the agents are signs, which say what they are.
            for way, name in (("groups", "Groups"), ("projects", "Projects"), ("library", "Library"), ("routines", "Routines"), ("settings", "Settings"), ("panel", "Hide the list of chats")):
                screen.over(way)
                screen.sees(f"a sign says “{name}”", tip=name, seconds=1)
                screen.shot(f"6-{way}", 0.25)
            screen.over("writer")
            screen.sees("until it is left", tip="", seconds=1)
            screen.press("panel")
            screen.sees("the list can be put away below the agents", narrow=True)
            screen.shot("7-narrow", 0.4)
            screen.press("panel")
            screen.sees("and comes back", narrow=False)


def briefs(screen):
    """The quiet first page tells what goes on elsewhere while it goes on, takes an answer, and leads to all of it."""
    name, tale, pick = f"Weekly look {unique()}", f"tell me a story {unique()}", f"let me choose something {unique()}"
    gateway("scribe", ("cron.manage", {"action": "add", "name": name, "prompt": "Look around", "schedule": "20 21 * * *"}))

    def elsewhere(agent, words):
        """Somebody begins a chat on a phone."""
        chat = gateway(agent, ("session.create", {"request_id": unique(), "source": "gui"}))[0]["session_id"]
        gateway(agent, ("session.resume", {"session_id": chat, "omit_messages": True}), ("prompt.submit", {"session_id": chat, "submission_id": unique(), "text": words, "surface": "desktop"}))
        return chat
    with screen.khorne():
        screen.sees("the first page is there", home=True, due=lambda t: name in t)
        story = elsewhere("forge", tale)
        hush = lambda: gateway("forge", ("session.resume", {"session_id": story, "omit_messages": True}), ("session.interrupt", {"session_id": story, "execution_generation": 1}))
        screen.after = hush
        here = lambda t: next((x for x in t.split("\n") if tale in x), "")
        first = screen.sees("what is begun elsewhere is at work here", home=True, at_work=lambda t: len(here(t)) > len(tale) + 60, seconds=15)["at_work"]
        screen.shot("1-at-work", 0)
        screen.sees("and it is told on as it is written", at_work=lambda t: here(t) != here(first), seconds=5)
        chosen = elsewhere("", pick)
        screen.sees("what somebody wants to know is there with its choices", asks_for=lambda t: any(pick in x and "should I check" in x for x in t.split("\n")), brief=lambda t: "need" in t.split(" | ")[0], seconds=15)
        screen.shot("2-asked", 0.4)
        screen.press(f"pick:default/{chosen}/1")
        until("it is answered from there", lambda: busy(chosen) == "idle")
        rows = str(gateway("", ("session.transcript", {"session_id": chosen, "order": "latest", "limit": 50}))[0])
        assert "The big one" in rows, rows
        screen.sees("what came of it is new, and says how it begins", home=True, came=lambda t: any(pick in x and len(x) > len(pick) + 10 for x in t.split("\n")), seconds=8)
        screen.shot("3-new", 0.4)
        # Others may be new as well, or need somebody.
        for _ in range(40):
            screen.key("Ctrl", "j")
            if screen.sees("a key leads to one that is worth it", home=False, chat=lambda c: len(c) > 9)["chat"].endswith(chosen):
                break
        screen.press("home")
        screen.sees("what was opened is not new anymore", home=True, came=lambda t: pick not in t)
        other = elsewhere("scribe", f"hello {name}")
        screen.sees("another one is", came=lambda t: f"hello {name}" in t, seconds=15)
        screen.press(f"seen:scribe/{other}")
        screen.sees("until somebody says that it was seen", home=True, came=lambda t: f"hello {name}" not in t)
        hush()
        screen.sees("a story that is stopped is at work no longer", home=True, at_work=lambda t: tale not in t, seconds=10)
        screen.press(f"next:{name.lower().replace(' ', '_')}")
        screen.sees("what comes next leads to the routines of whoever does it", setup="routines", whose="scribe")
        screen.key("Escape")
        screen.sees("and back", home=True, setup="")
        assert f"hello {name}" not in screen.told()["came"], "what was seen has come back"


def dresses(screen):
    """Changes how khorne looks and who stands for whom, and finds it like that the next time."""
    with screen.khorne():
        screen.shot("1-before", 0.8)
        screen.key("Ctrl", ",")
        screen.sees("the settings are open", settings=True, setup="look", look="Look.Loud")
        screen.press("part:safety")
        screen.sees("on another page", setup="rules")
        screen.press("finder")
        screen.write("color")
        screen.sees("a setting is found by its words", sought=lambda t: "Look" in t)
        screen.shot("2-found", 0.4)
        screen.key("Escape")
        screen.sees("and what was looked for is taken back", sought="", settings=True)
        screen.press("finder")
        screen.write("loud")
        screen.key("Enter")
        screen.sees("Enter goes there", setup="look", settings=True)
        screen.shot("2-settings", 0.6)
        screen.press("look:plain")
        screen.sees("it can be quiet", look="Look.Plain", settings=True)
        screen.press("look:loud")
        screen.sees("and loud again", look="Look.Loud", settings=True)
        for _ in range(8):
            if "figure:scribe/own" in screen.told()["at"] and screen.told()["at"]["figure:scribe/own"][1] < 790:
                break
            screen.move(1000, 600)
            screen.wheel(3)
        time.sleep(0.4)
        screen.sees("everybody can be reached", at=lambda at: "figure:scribe/own" in at and at["figure:scribe/own"][1] < 790)
        screen.press("figure:default/own")
        screen.press("figure:forge/curtius")
        screen.sees("others can stand for them", cast="default/own forge/curtius")
        screen.shot("3-loud", 0.6)
        screen.key("Escape")
        screen.sees("Escape closes them", settings=False)
        screen.write("the keys are back")
        screen.sees("and the keys are for the message again", draft="the keys are back")
        screen.shot("4-home", 0.8)
        screen.press("agent:scribe")
        screen.shot("5-beside", 1)
        time.sleep(4)
    with screen.khorne(remember=True):
        screen.sees("it is as it was left", look="Look.Loud", cast="default/own forge/curtius")
        screen.shot("6-again", 0.8)
        screen.key("Ctrl", ",")
        screen.press("look:plain")
        screen.sees("and can be quiet", look="Look.Plain")


def sifts(screen):
    """Finds a message by its words, far up in a long chat, and goes there."""
    with screen.khorne():
        screen.key("Ctrl", "k")
        screen.write("number 7")
        screen.sees("a message is found", palette=True, found=lambda n: n >= 1)
        screen.shot("1-found", 0.4)
        for _ in range(12):
            if screen.told()["found"] and screen.told().get("finds", 0) > 1:
                break
        screen.key("Enter")
        screen.sees("its chat is open", title="The long one", palette=False)
        far = screen.sees("at the message, not at the end", lit=True, follow=False, scroll=lambda y: y < 9000)["scroll"]
        screen.shot("2-there", 0.4)
        time.sleep(0.6)
        assert abs(screen.told()["scroll"] - far) < 400, "it does not stay there"
        screen.sees("the light goes out", lit=False)
        screen.key("Ctrl", "k")
        screen.write("nothing rotated")
        screen.sees("many are found", found=lambda n: n >= 5)
        screen.shot("3-many", 0.3)
        screen.move(750, 420)
        screen.wheel(4)
        screen.shot("4-wheel", 0.3)
        screen.key("Escape")


def remembers(screen):
    """Is the next time as it was left: size, zoom, and what was being worked on."""
    with screen.khorne():
        screen.key("F1")
        screen.sees("F1 shows the keys", setup="keys")
        screen.shot("1-keys", 0.5)
        screen.key("Escape")
        screen.sees("Escape puts them away", setup="", home=True)
        screen.key("Ctrl", "+")
        screen.key("Ctrl", "+")
        screen.sees("everything is bigger", zoom=125, size=lambda x: 985 <= int(x.split("x")[0]) <= 995)
        screen.shot("2-bigger", 0.5)
        # The corner is where it was: the window is as big as before.
        screen.drag(1370, 890, 1290, 850)
        size = screen.sees("its edges are where they are seen", size=lambda x: 922 <= int(x.split("x")[0]) <= 934)["size"]
        screen.shot("3-smaller", 0.5)
        chat = begun(screen, f"tell me a story {unique()}")
        screen.key("Ctrl", "b")
        screen.sees("the list is away", narrow=True)
        time.sleep(4)
    # It goes on without the window, and is over when that comes back.
    gateway("", ("session.resume", {"session_id": chat, "omit_messages": True}), ("session.interrupt", {"session_id": chat, "execution_generation": 1}))
    until("it is over", lambda: busy(chat) == "idle")
    with screen.khorne(remember=True):
        near = lambda x: all(abs(int(a) - int(b)) <= 2 for a, b in zip(x.split("x"), size.split("x")))
        screen.sees("size, zoom and list are as they were", zoom=125, narrow=True, size=near)
        screen.key("Ctrl", "-")
        screen.key("Ctrl", "-")
        screen.key("Ctrl", "b")
        screen.sees("and can be put right again", zoom=100, narrow=False, size=lambda x: 1150 <= int(x.split("x")[0]) <= 1168)
        screen.sees("what was finished meanwhile is new", news=lambda n: "default" in n)
        screen.shot("4-again", 0.6)


def follows(screen):
    """Somebody goes on elsewhere with a chat that is only read here."""
    with screen.khorne():
        goes_to(screen, "titles for the garden")
        screen.shot("1-read", 0.8)
        chat = next(i for i, c in chats("scribe").items() if c["title"] == "Titles for the garden story")
        gateway("scribe", ("session.resume", {"session_id": chat, "omit_messages": True}),
                ("prompt.submit", {"session_id": chat, "submission_id": unique(), "text": "tell me a story, from the phone", "surface": "desktop"}))
        screen.shot("2-coming", 5.5)
        screen.key("Escape")
        until("it can be stopped from here", lambda: busy(chat, "scribe") == "idle", 10)
        screen.shot("3-stopped", 0.6)


def swipes(screen):
    """Scrolls with two fingers: it goes with them, and on for a while when they are lifted."""
    with screen.khorne():
        goes_to(screen, "the long one")
        time.sleep(1)
        # Where it is as they are lifted can only be seen in time when the computer is not too busy.
        for n in range(3):
            end = screen.sees("it is at its end", follow=True, scroll=lambda y: y > 5000)["scroll"]
            screen.move(940, 500)
            took = screen.swipe(-300)
            lifted = end - screen.told()["scroll"]
            time.sleep(1.5)
            rest = end - screen.told()["scroll"]
            print(f"      300 with the fingers in {took:.2f} s: {lifted} when they are lifted, {rest} in the end")
            # The faster they were, the further it goes on.
            if fits := 240 <= lifted <= 420 and rest > lifted + 35 / took:
                break
            screen.wheel(40)
        assert fits, "it does not go with the fingers, or not on"
        rests = lambda: (at := screen.told()["scroll"], time.sleep(0.4)) and at == screen.told()["scroll"]
        until("it comes to rest", rests, 6)
        # Slow ones leave the end too, and what rested does not go on.
        goes_to(screen, "the garden, chapter")
        low = screen.sees("another chat is at its end", follow=True, title="The garden, chapter two")["scroll"]
        time.sleep(0.5)
        screen.move(940, 500)
        screen.swipe(-40, 0.8)
        screen.sees("slowly up", follow=False)
        screen.swipe(-300)
        time.sleep(0.05)
        screen.click(940, 200)
        held = screen.told()["scroll"]
        time.sleep(0.5)
        assert screen.told()["scroll"] == held, "a click does not stop it"
        screen.shot("1-held", 0)


def runs(name, prompt):
    """Has Scribe do something by a schedule, once and now."""
    job = gateway("scribe", ("cron.manage", {"action": "add", "name": name, "prompt": prompt, "schedule": "20 21 * * *"}))[0]["job_id"]
    try:
        asks(f"/api/cron/jobs/{job}/trigger?profile=scribe", "POST", {}, "scribe")
    finally:
        asks(f"/api/cron/jobs/{job}?profile=scribe", "DELETE", agent="scribe")


def notifies(screen):
    """Tells the desktop what happened while another window is in front."""
    told = screen.listen()

    def heard(words):
        screen.pump()
        return next((t for t in told if words in f"{t[0]}\n{t[1]}"), None)
    with screen.khorne(DBUS_SESSION_BUS_ADDRESS=os.environ["DBUS_SESSION_BUS_ADDRESS"]):
        chat = begun(screen, f"hello {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        time.sleep(1)
        screen.pump()
        assert not told, f"it was told although the window was in front: {told}"
        other = screen.cover()
        time.sleep(1.5)
        screen.shot("1-covered", 0)
        made = gateway("forge", ("session.create", {"request_id": unique(), "source": "gui"}))[0]["session_id"]
        gateway("forge", ("session.resume", {"session_id": made, "omit_messages": True}),
                ("prompt.submit", {"session_id": made, "submission_id": unique(), "text": "please remove the junk, four", "surface": "desktop"}))
        print("     ", until("it says that Forge needs somebody", lambda: heard("Forge needs you")))
        # Hermes puts a routine away as soon as it is done. One of these has nothing to tell.
        silent, spoken, quick = (f"{w} {unique()}" for w in ("Attic", "Cellar", "peace"))
        for name, prompt in ((silent, "nothing to tell"), (spoken, "peace")):
            runs(name, prompt)
        brought = until("it says what a routine has brought", lambda: heard(spoken), 40)
        print("     ", brought)
        assert "The log grew" in brought[1], brought
        # And this one is there before anybody has looked.
        made = gateway("scribe", ("session.create", {"request_id": unique(), "source": "gui"}))[0]["session_id"]
        gateway("scribe", ("session.resume", {"session_id": made, "omit_messages": True}), ("prompt.submit", {"session_id": made, "submission_id": unique(), "text": quick, "surface": "desktop"}))
        print("     ", until("and what was answered quickly", lambda: heard(quick), 12))
        assert not heard(silent), heard(silent)
        other.terminate()
        other.wait()
        screen.key("Ctrl", "0")
        screen.shot("2-needed", 0.9)
        screen.press("no:forge")
        until("it goes on", lambda: busy(made, "forge") == "idle")


def on_its_bus():
    """What khorne needs to find the desktop that is played."""
    return {"DBUS_SESSION_BUS_ADDRESS": os.environ["DBUS_SESSION_BUS_ADDRESS"]}


def asked_of(agent, text):
    """A chat somebody else has begun, and what was said in it."""
    made = gateway(agent, ("session.create", {"request_id": unique(), "source": "gui"}))[0]["session_id"]
    gateway(agent, ("session.resume", {"session_id": made, "omit_messages": True}), ("prompt.submit", {"session_id": made, "submission_id": unique(), "text": text, "surface": "desktop"}))
    return made


def answers(screen):
    """Answers agents from what the desktop shows of them, while another window is in front, and opens a chat from there."""
    desk = Desktop(skills=("body", "body-markup", "actions", "inline-reply"))
    with screen.khorne(**on_its_bus()):
        screen.sees("the desktop is there", outside="bus tray")
        other = screen.cover()
        screen.sees("nobody looks at it", active=False)
        # Others ask the same of Forge meanwhile.
        name = unique()
        made = asked_of("forge", f"please remove the junk, four, {name}")
        note = until("it says that Forge needs somebody, with what for and a button", lambda: desk.note(name, button="Allow once"))
        print("     ", note)
        assert note["hints"]["urgency"] == 2 and "rm" in note["text"], note
        desk.press(note, next(k for k, v in note["deeds"].items() if v == "Allow once"))
        until("Forge goes on, and nobody had to look", lambda: busy(made, "forge") == "idle")
        done = until("that it is done is told as well", lambda: (n := desk.note(name)) and n["title"] == "Forge is done" and n)
        ours = [n for n in desk.told if name in n["text"]]
        assert not any(n["title"] == "Forge needs you" for n in ours[ours.index(note) + 1:]), "it asks once more what was answered already"
        print("     ", done)
        desk.answer(done, "and what is left?")
        until("an answer is written right there, and heard", lambda: any(str(m.get("content")).startswith("and what is left?") for m in said_in(made, "forge")))
        told = until("what came of that is told again", lambda: (n := desk.note(name)) and n["title"] == "Forge is done" and n)
        assert not screen.told()["chat"], "a chat was opened that nobody wanted to see"
        desk.press(told)
        screen.sees("the chat is open", chat=f"forge/{made}")
        # What is known by now is taken back.
        name = unique()
        third = asked_of("scribe", f"hello there, {name}")
        again = until("and Scribe is told of", lambda: desk.note(name))
        gateway("scribe", ("session.mutate", {"session_id": third, "operation": "sidebar", "unread": False}))
        other.terminate()
        other.wait()
        screen.sees("somebody looks at it again", active=True)
        # Other robots have things going on as well, and those may come first.
        until("nobody has to be told anymore", lambda: again["id"] in desk.closed or screen.key("Ctrl", "j") or time.sleep(0.8) or again["id"] in desk.closed)
        screen.shot("1-read")


def stays(screen):
    """Closes the window with a sign in the tray, is told something all the same, and comes back from there."""
    desk = Desktop()
    with screen.khorne(**on_its_bus()) as app:
        screen.sees("the desktop is there", outside="bus tray")
        first = desk.owner()
        assert first and not desk.signs
        screen.key("Ctrl", ",")
        screen.press("part:elsewhere")
        screen.shot("1-elsewhere", 0.6)
        screen.press("wish:stay")
        until("it stands in the tray", lambda: desk.signs)
        print("     ", desk.sign()["Title"], desk.sign()["ToolTip"][2], list(desk.menu()))
        assert desk.sign()["Status"] == "Active" and len(desk.sign()["IconPixmap"]) == 6 and "Quit khorne" in desk.menu()
        # One that is opened once more only calls the first one.
        env = {**os.environ, "WAYLAND_DISPLAY": os.environ["KHORNE_SCREEN"], "HERMES_HOME": str(HOME), "HOME": str(HOME.parent), "KHORNE_NO_PING": "1"}
        began = time.time()
        assert subprocess.run([str(ROOT / "build/khorne")], env=env, timeout=10).returncode == 0
        print(f"  ok  a second one leaves again after {time.time() - began:.2f} s")
        assert desk.owner() == first
        time.sleep(3.5)
        screen.press("close")
        until("the window is gone", lambda: app.poll() is not None)
    until("somebody else is there for it", lambda: desk.owner() and desk.owner() != first)
    try:
        until("it still stands in the tray", lambda: len(desk.signs) > 1 and desk.sign())
        name, other = unique(), unique()
        asked_of("scribe", f"please go step by step, {name}")
        until("the sign says that somebody is at work", lambda: any(name in line for line in desk.menu()) and "At work" in desk.menu(), 12)
        until("what came of it is told without a window", lambda: (n := desk.note(name)) and n["title"] == "Scribe is done", 30)
        made = asked_of("forge", f"please remove the junk, four, {other}")
        note = until("and that somebody is needed", lambda: desk.note(other, button="Refuse"))
        until("which the sign says, too", lambda: desk.sign()["Status"] == "NeedsAttention" and "Forge" in desk.sign()["ToolTip"][2])
        desk.press(note, next(k for k, v in note["deeds"].items() if v == "Refuse"))
        until("it was told no", lambda: busy(made, "forge") == "idle")
        until("and what came of that is told", lambda: (n := desk.note(other)) and n["title"] == "Forge is done")
        waiting = desk.owner()
        desk.pick(other)
        until("its line in the menu opens a window, which takes the place", lambda: desk.owner() not in (None, waiting))
        until("on the screen", lambda: screen.pixel(740, 97) and sum(screen.pixel(740, 97)) <= 40)
        time.sleep(1.5)
        screen.shot("2-back", 0.6)
        desk.pick("Quit khorne")
        until("it can be ended from there", lambda: desk.owner() is None)
    finally:
        ends(desk)


def beckons(screen):
    """Asks something with a key from wherever somebody is, reads the answer in the small window, and goes on with it in the other one."""
    desk = Desktop()
    small = f"{NAME}.small"
    state = OUT / f"{screen.name}.state/khorne"
    shutil.rmtree(state, ignore_errors=True)
    state.mkdir(parents=True)
    (state / "window.json").write_text(json.dumps({"look": screen.look_of_it, "tray": True, "ask_key": True}))
    for old in OUT.glob(f"{screen.name}.told*"):
        old.unlink()
    line, env = screen.around("--wait")
    waits = subprocess.Popen(line, env=env, stdout=open(OUT / f"{screen.name}.log", "wb"), stderr=subprocess.STDOUT)

    def called():
        (OUT / f"{screen.name}.told.small").unlink(missing_ok=True)
        desk.press_key()
        screen.finds("told.small")
    try:
        until("it stands in the tray, and has a key", lambda: desk.signs and desk.keys)
        called()
        screen.sees("it is a small one", size=lambda s: s.startswith("540x") and int(s[4:]) < 180, keys="Aim.Writer")
        screen.press("small:forge")
        screen.shot("1-asks")
        name = unique()
        screen.write(f"hello from elsewhere, {name}")
        screen.key("Enter")
        screen.sees("the answer stands in it, and it has grown", running=False, said=lambda n: n > 1, size=lambda s: int(s[4:]) > 400, seconds=20)
        screen.shot("2-answer")
        assert screen.told()["chat"].startswith("forge/")
        # Where it is in front, the key puts it away again.
        desk.press_key()
        until("the same key lets it go", lambda: not desk.owner(small))
        # It would have come by then.
        time.sleep(3)
        assert not desk.note(name), "what was read there was told as well"
        called()
        screen.sees("the next question is for the same one", to="forge")
        name = unique()
        screen.write(f"please go step by step, {name}")
        screen.key("Enter")
        until("it is asked", lambda: any(name in (c["preview"] or c["title"]) for c in chats("forge").values()))
        screen.key("Escape")
        until("it goes, and the agent goes on", lambda: not desk.owner(small))
        until("what came of it is told", lambda: (n := desk.note(name)) and n["title"] == "Forge is done", 30)
        waiting = desk.owner()
        called()
        name = unique()
        screen.write(f"hello once more, {name}")
        screen.key("Enter")
        screen.sees("it is answered", running=False, said=lambda n: n > 1, seconds=20)
        screen.press("small:big")
        until("the other window takes over", lambda: not desk.owner(small) and desk.owner() not in (None, waiting))
        until("and the one that waited goes", lambda: waits.poll() is not None)
        screen.tell_file = OUT / f"{screen.name}.told"
        screen.sees("it goes on with the same chat", chat=lambda c: c.startswith("forge/") and len(c) > 7, title=lambda t: name in t, seconds=10)
        screen.shot("3-goes-on", 0.9)
    finally:
        ends(desk, waits)


def lingers(screen):
    """Asks something in the small window while there is no other khorne, and goes. One without a window stays until that is done, tells of
    it, and goes as well once somebody has taken note."""
    desk = Desktop()
    small = f"{NAME}.small"
    for old in OUT.glob(f"{screen.name}.told*"):
        old.unlink()
    shutil.rmtree(OUT / f"{screen.name}.state", ignore_errors=True)
    line, env = screen.around("--small")
    first = subprocess.Popen(line, env=env, stdout=open(OUT / f"{screen.name}.log", "wb"), stderr=subprocess.STDOUT)
    try:
        screen.finds("told.small")
        screen.sees("the small window is there by itself", keys="Aim.Writer", size=lambda s: s.startswith("540x"))
        assert not desk.owner()
        screen.press("small:forge")
        name = unique()
        screen.write(f"please go step by step, {name}")
        screen.key("Enter")
        until("it is asked", lambda: any(name in (c["preview"] or c["title"]) for c in chats("forge").values()))
        screen.key("Escape")
        until("it goes", lambda: not desk.owner(small) and first.poll() is not None)
        until("another one waits in its place", desk.owner)
        until("what came of it is told", lambda: (n := desk.note(name)) and n["title"] == "Forge is done", 40)
        assert desk.owner(), "somebody has to be there who hears what is pressed"
        desk.close(desk.note(name))
        until("once that is put away nobody is there anymore", lambda: not desk.owner(), 20)
    finally:
        ends(desk, first)


def raises(screen):
    """On GNOME as it is: what khorne tells is clicked, and its window comes to the front with the chat; and so it does when khorne is
    opened once more."""
    # What takes in what is told is a program of its own there, and nobody starts it on this bus.
    notes = subprocess.Popen(["gjs", "-m", "/usr/share/gnome-shell/org.gnome.Shell.Notifications"], stderr=subprocess.DEVNULL)
    screen.after = notes.kill
    until("GNOME takes in what is told", lambda: screen.owned("org.freedesktop.Notifications"))
    with screen.khorne(**on_its_bus()):
        screen.sees("the desktop is there", outside=lambda o: o.startswith("bus"))
        other = screen.cover()
        screen.sees("another window is in front", active=False)
        name = unique()
        made = asked_of("scribe", f"hello there, {name}")
        screen.sees("something came in", news=lambda n: "scribe" in n, seconds=15)
        # It is told two seconds later, if nobody has read it by then, and GNOME takes its time to show it.
        time.sleep(3.2)
        screen.shot("1-told", 0)
        screen.click(SIZE[0] / 2, 90)
        screen.sees("its window is in front, with the chat", active=True, chat=f"scribe/{made}")
        screen.shot("2-raised", 0.6)
        other.terminate()
        other.wait()
        other = screen.cover()
        screen.sees("another window is in front again", active=False)
        line, env = screen.around()
        # Whoever starts it from the desktop hands it a token. Here there is none, and GNOME only says that it is ready.
        assert subprocess.run(line, env=env, timeout=10).returncode == 0
        time.sleep(1)
        screen.shot("3-ready", 0)
        other.terminate()
        other.wait()


def ends(desk, *programs):
    """Ends every khorne there still is."""
    for name in (NAME, f"{NAME}.small"):
        if desk.owner(name):
            os.kill(desk.ask("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "GetConnectionUnixProcessID", GLib.Variant("(s)", (name,)))[0], signal.SIGTERM)
    for p in programs:
        p.terminate()
        p.wait(10)


def heeds(screen):
    """Calls an agent with its words, talks with it, and calls it once more."""
    desk = Desktop()
    small = f"{NAME}.small"
    notes = OUT / f"{screen.name}.tells"
    with screen.khorne(**on_its_bus(), KHORNE_TELL=str(notes)):
        screen.sees("the desktop is there", outside="bus tray")
        screen.key("Ctrl", ",")
        screen.press("part:elsewhere")
        screen.move(900, 600)
        screen.wheel(12)
        screen.press("wish:heeds")
        screen.sees("it listens for the words", watchword="On")
        assert "enabled: true" in (HOME / "config.yaml").read_text().split("wake_word:")[1][:200]
        screen.shot("1-listens", 0.6)
        big = screen.tell_file
        screen.says("nothing to see here. ")
        time.sleep(1)
        assert not desk.owner(small), "it came although nobody has called"
        for turn, words in enumerate(("what is new?", "and what else?")):
            notes.with_name(notes.name + ".small").unlink(missing_ok=True)
            screen.says("hey hermes ")
            until("the small window comes", lambda: desk.owner(small))
            screen.tell_file = big
            screen.sees("and nobody listens for the words meanwhile", watchword="Called")
            screen.tell_file = notes.with_name(notes.name + ".small")
            screen.sees("it listens", talk=True, voice="Listening", seconds=10)
            time.sleep(0.4)
            screen.says(words)
            screen.sees("it was understood, and answered", said=lambda n: n > 1, seconds=20)
            screen.shot(f"{turn + 2}-talks", 0)
            screen.sees("it listens again", talk=True, voice="Listening", seconds=30)
            time.sleep(0.4)
            screen.says("that is all.")
            until("it goes when that was all", lambda: not desk.owner(small), 15)
            screen.tell_file = big
            screen.sees("and is listened for again", watchword="On")
        assert "log" in screen.heard(), screen.heard()[:80]
        screen.press("wish:heeds")
        screen.sees("it does not listen anymore", watchword="Off")
        until("which Hermes has written down", lambda: "enabled: false" in (HOME / "config.yaml").read_text().split("wake_word:")[1][:200])


def rekeys(screen):
    """Gives shortcuts other keys, takes some away, and has them back; and chooses other letters."""
    with screen.khorne():
        screen.key("F1")
        screen.sees("its page is there", setup="keys")
        screen.shot("1-keys", 0.5)
        screen.press("key:find")
        screen.sees("it asks for new ones", rekeying="find")
        screen.key("k")
        screen.sees("a letter alone is none", rekeying=lambda r: "Ctrl or Alt" in r)
        screen.key("Ctrl", "c")
        screen.sees("and neither is what everybody copies with", rekeying=lambda r: "needed" in r)
        screen.shot("2-asks", 0.3)
        screen.key("Ctrl", "Alt", "p")
        screen.sees("these are fine", keymap="find=Ctrl Alt P", rekeying="")
        screen.key("Ctrl", "k")
        time.sleep(0.4)
        assert not screen.told()["palette"], "the old keys still work"
        screen.key("Ctrl", "Alt", "p")
        screen.sees("they find everything", palette=True)
        screen.key("Escape")
        screen.sees("and are left again", palette=False)
        # These are those of something else.
        screen.press("key:new")
        screen.key("Ctrl", "g")
        screen.sees("they change hands", keymap="find=Ctrl Alt P | groups= | new=Ctrl G", toast=lambda t: "no keys anymore" in t)
        screen.shot("3-changed", 0.3)
        screen.press("toast-does")
        screen.sees("and can go back", keymap="find=Ctrl Alt P")
        screen.press("key:library")
        screen.key("Backspace")
        screen.sees("something can have none", keymap="find=Ctrl Alt P | library=")
        screen.press("part:look")
        screen.move(900, 600)
        screen.wheel(6)
        screen.press("letters:text:other")
        screen.sees("there are the fonts of this computer", palette=True, finds=lambda n: n > 5)
        screen.write("DejaVu Sans")
        screen.sees("one is found by its name", named=lambda n: n.startswith("DejaVu Sans"))
        screen.key("Enter")
        screen.sees("everything is written in it", letters="DejaVu Sans|", palette=False)
        screen.shot("4-letters", 0.6)
        screen.press("letters:code:other")
        screen.write("DejaVu Sans Mono")
        screen.key("Enter")
        screen.sees("and code in another one", letters="DejaVu Sans|DejaVu Sans Mono")
        screen.key("Ctrl", "Shift", "e")
        screen.sees("a terminal is a key away", beside="Side.Terminal", terms="[shell]")
        screen.write("echo iiii; echo mmmm")
        screen.key("Enter")
        screen.shot("5-terminal", 0.8)
        time.sleep(3.5)
    with screen.khorne(remember=True):
        screen.sees("it still knows all of it", keymap="find=Ctrl Alt P | library=", letters="DejaVu Sans|DejaVu Sans Mono")
        screen.key("Ctrl", ",")
        screen.press("part:keys")
        screen.press("keys:plain")
        screen.sees("they are as they were", keymap="")
        screen.press("part:look")
        screen.move(900, 600)
        screen.wheel(6)
        screen.press("letters:text:own")
        screen.press("letters:code:own")
        screen.sees("and so are the letters", letters="|")


def commits(screen):
    """Commits what was changed, hands it on, begins branches, works in a folder of its own, and asks others to take it over."""
    box = HOME.parent / f"repo-{unique()}"
    near, stubs = box / "near", box / "stubs"
    stubs.mkdir(parents=True)
    sh = lambda script, at=box: subprocess.run(["sh", "-ec", script], cwd=at, check=True, capture_output=True, text=True).stdout
    sh("""git init -q --bare -b main far.git; git init -q -b main near; cd near
        git config user.name Nobody; git config user.email nobody@example.org; git config commit.gpgsign false
        echo ten > boxes.txt; echo a > shelf.txt; mkdir deep; echo b > deep/map.txt; git add -A; git commit -qm "The attic as it is"
        git remote add origin https://github.com/nobody/attic.git; git remote set-url --push origin ../far.git
        git config url."$PWD/../far.git".insteadOf https://github.com/nobody/attic.git; git push -qu origin main; git remote set-head origin main""")
    # What GitHub would say.
    (stubs / "gh").write_text(f"""#!/bin/sh
echo "$@" >> {box}/gh.log
case "$2" in
create) echo https://github.com/nobody/attic/pull/12; touch {box}/asked;;
view) test -e {box}/asked || exit 1; echo '{{"number":12,"title":"Count the boxes in the attic","url":"https://github.com/nobody/attic/pull/12","state":"OPEN","isDraft":false,"statusCheckRollup":[{{"status":"COMPLETED","conclusion":"SUCCESS"}}]}}';;
esac
""")
    (stubs / "gh").chmod(0o755)
    said = lambda what="%s", at=near: sh(f"git log -1 --format={what}", at).strip()
    with screen.khorne(PATH=f"{stubs}:{os.environ['PATH']}"):
        made = gateway("", ("session.create", {"request_id": unique(), "source": "gui", "cwd": str(near), "cwd_explicit": True}))[0]["session_id"]
        name = unique()
        gateway("", ("session.resume", {"session_id": made, "omit_messages": True}), ("prompt.submit", {"session_id": made, "submission_id": unique(), "text": f"hello from the attic {name}", "surface": "desktop"}))
        until("it is over", lambda: busy(made) == "idle")
        goes_to(screen, name)
        sh("echo twelve > boxes.txt; echo new > list.txt; git mv shelf.txt shelves.txt; echo x >> deep/map.txt; echo KEY=1 > .env", near)
        screen.key("Ctrl", "d")
        screen.sees("it says which branch it is, and what was changed, without the file with a key", beside="Side.Changes", git="main: The same as origin/main", commit="||4", seconds=8)
        screen.press("part:deep/map.txt")
        screen.sees("one of them can wait", commit="||3")
        screen.press("git:write")
        screen.sees("somebody says it in words", commit="docs(attic): count the boxes|There were ten, and now there are twelve.|3", seconds=15)
        screen.shot("1-worded", 0.5)
        screen.press("git:do-commit")
        screen.sees("it is committed, and not handed on yet; what was left out stays out", git="main: 1 commit not pushed yet", commit="||0", seconds=10)
        assert said("%B") == "docs(attic): count the boxes\n\nThere were ten, and now there are twelve.", said("%B")
        assert "shelves.txt" in sh("git ls-files", near) and "shelf.txt" not in sh("git ls-files", near) and "deep/map.txt" in sh("git diff --name-only", near) and "?? .env" in sh("git status --porcelain", near)
        screen.press("restore:deep/map.txt")
        screen.sees("it asks before something is lost", doubt=True)
        screen.press("sure")
        until("the other one is as it was", lambda: not sh("git diff --name-only", near).strip(), 8)
        assert any(f.read_text() == "b\nx\n" for f in (HOME.parent / ".local/share/Trash/files").glob("map*.txt")), "what was changed cannot be found again"
        # Somebody has gone to another branch while this one is on the screen.
        sh("git switch -qc elsewhere", near)
        screen.press("git:push")
        screen.sees("it does not hand on what nobody has seen", **{"git-says": "By now “elsewhere” is open there. Look at it again."}, git=lambda g: g.startswith("elsewhere:"), seconds=8)
        assert "elsewhere" not in sh("git branch -r", near)
        sh("git switch -q main; git branch -qd elsewhere", near)
        screen.press("git:again")
        screen.sees("it is looked at again", git="main: 1 commit not pushed yet", **{"git-says": ""}, seconds=8)
        screen.press("git:push")
        screen.sees("it is handed on", git="main: The same as origin/main", seconds=10)
        assert sh("git log -1 --format=%s", box / "far.git").strip() == said()
        # A branch, and what others are asked for.
        screen.press("git:branch")
        screen.shot("2-branches", 0.3)
        screen.press("choice:new_branch")
        screen.write("tidy the attic")
        screen.key("Enter")
        screen.sees("another branch is open", git="tidy-the-attic: Nobody else has this branch yet", seconds=8)
        sh("echo more >> boxes.txt", near)
        screen.press("git:again")
        screen.sees("there is something to commit again", commit="||1")
        screen.press("git:subject")
        screen.write("Tidy it")
        screen.press("git:do-push")
        screen.sees("it is committed and handed on at once", git="tidy-the-attic: The same as origin/tidy-the-attic", seconds=10)
        screen.press("git:ask")
        screen.press("git:write")
        time.sleep(1.5)
        screen.shot("3-asks", 0.3)
        screen.press("git:do-yes")
        screen.sees("others are asked, and it says how it fares", merge="#12 Count the boxes in the attic OPEN Checks.Fine", seconds=15)
        assert "pr create --title Count the boxes in the attic --body There are twelve" in (box / "gh.log").read_text(), (box / "gh.log").read_text()
        screen.shot("4-asked", 0.5)
        # A folder of its own, in which a new chat works.
        screen.press("git:branch")
        screen.press("choice:new_branch_in_a_folder_of_its_own")
        screen.write("shelves")
        screen.shot("5-apart", 0.3)
        screen.key("Enter")
        until("it is there", lambda: (box / "near-shelves/boxes.txt").exists())
        chat = begun_here(screen, f"hello from the shelves {unique()}")
        screen.sees("a new chat works in it", git=lambda g: g.startswith("shelves:"), seconds=12)
        # Others were faster.
        sh("git clone -q far.git other; cd other; git config user.name Other; git config user.email o@example.org; echo o > other.txt; git add -A; git commit -qm Others; git push -q")
        sh("git switch -q main; git fetch -q", near)
        goes_to(screen, name)
        screen.press("git:again")
        screen.sees("it says that there is something to fetch", git="main: 1 commit to fetch", seconds=8)
        screen.press("git:pull")
        screen.sees("it is fetched", git="main: The same as origin/main", seconds=8)
        assert (near / "other.txt").exists()
        screen.move(1100, 500)
        screen.wheel(5)
        screen.shot("6-trees", 0.5)
        screen.press("tree-fell:1")
        screen.press("sure")
        until("the folder is cleared away again", lambda: not (box / "near-shelves").exists())
        assert any((f / "boxes.txt").exists() for f in (HOME.parent / ".local/share/Trash/files").glob("near-shelves*")), "the folder cannot be found again"
    shutil.rmtree(box)


def scribes(screen):
    """Changes a file by hand beside the chat: writes, takes back, finds, saves, and is not run over by somebody who changes it too."""
    box = HOME.parent / f"desk-{unique()}"
    box.mkdir(parents=True)
    file = box / "notes.md"
    file.write_text("# Notes\n\nBuy bread.\nWater the plants.\n")
    (box / "sort.py").write_text("def sort(boxes):\n    for b in boxes:\n        print(b)\n" + "".join(f"# line {n}\n" for n in range(4, 200)))
    (box / "raw.txt").write_bytes(b"caf\xe9 au lait\n")
    with screen.khorne():
        name = unique()
        made = gateway("", ("session.create", {"request_id": unique(), "source": "gui", "cwd": str(box), "cwd_explicit": True}))[0]["session_id"]
        gateway("", ("session.resume", {"session_id": made, "omit_messages": True}), ("prompt.submit", {"session_id": made, "submission_id": unique(), "text": f"hello from the desk {name}", "surface": "desktop"}))
        until("it is over", lambda: busy(made) == "idle")
        goes_to(screen, name)
        screen.key("Ctrl", "d")
        screen.press("side:files")
        screen.press("leaf:notes.md")
        screen.sees("the page is beside the chat", beside=str(file))
        screen.press("pen")
        screen.sees("it can be changed", script="notes.md 1:1 of 5", keys="Aim.Script")
        screen.shot("1-pen", 0.4)
        for k in ["Down", "Down", "End"]: screen.key(k)
        screen.key("Enter")
        screen.write("And butter.")
        screen.sees("what is typed is in it", script="notes.md 4:12 of 6, changed", scripted=lambda t: "Buy bread.\nAnd butter.\nWater" in t)
        assert file.read_text() == "# Notes\n\nBuy bread.\nWater the plants.\n"
        screen.key("Ctrl", "z")
        screen.sees("it can be taken back, word by word", script="notes.md 4:4 of 6, changed")
        for _ in range(2): screen.key("Ctrl", "z")
        screen.sees("all of it", script="notes.md 3:11 of 5")
        for _ in range(3): screen.key("Ctrl", "Shift", "z")
        screen.sees("and be done again", script="notes.md 4:12 of 6, changed")
        screen.key("Ctrl", "s")
        until("it is in the file", lambda: file.read_text() == "# Notes\n\nBuy bread.\nAnd butter.\nWater the plants.\n")
        screen.sees("and it says so", script="notes.md 4:12 of 6")
        # The clipboard: a word goes, and comes back at the end of the line.
        screen.key("Ctrl", "Shift", "Left")
        screen.sees("a word is selected", pulled="butter.")
        screen.key("Ctrl", "x")
        screen.write("jam and ")
        screen.key("Ctrl", "v")
        screen.sees("it was cut out and put in again", scripted=lambda t: "And jam and butter.\n" in t)
        # An agent changes it as well, while there is something in it that is not saved.
        file.write_text("# Notes\n\nBuy nothing.\n")
        screen.sees("it says so", script=lambda x: x.endswith("changed by somebody else meanwhile"), seconds=8)
        screen.shot("2-meanwhile", 0.4)
        screen.key("Ctrl", "s")
        time.sleep(0.8)
        assert file.read_text() == "# Notes\n\nBuy nothing.\n", "it was run over"
        screen.press("script:mine")
        until("unless one wants it so", lambda: "jam and butter" in file.read_text())
        screen.sees("then all is well", script=lambda x: x.startswith("notes.md 4:") and x.endswith("of 6"))
        # With nothing unsaved it simply follows.
        file.write_text("# Notes\n\nBuy nothing at all.\n")
        screen.sees("it follows what others do", scripted=lambda t: "Buy nothing at all." in t, seconds=8)
        # Another file, while this one waits.
        screen.press("script")
        screen.write("x")
        screen.sees("something is not saved", script=lambda x: x.endswith("changed"))
        screen.press("side:files")
        screen.press("leaf:sort.py")
        screen.sees("another file is beside the chat", beside=str(box / "sort.py"))
        screen.shot("3-waits", 0.4)
        screen.press("pen")
        screen.sees("it asks what is to become of the first", doubt=True)
        screen.shot("4-asks", 0.4)
        screen.press("drop")
        screen.sees("this one can be changed now", script="sort.py 1:1 of 200", doubt=False, keys="Aim.Script")
        assert file.read_text() == "# Notes\n\nBuy nothing at all.\n"
        screen.key("Ctrl", "f")
        screen.write("line 150")
        screen.sees("it is found", script="sort.py 150:11 of 200", pulled="line 150")
        screen.shot("5-found", 0.4)
        screen.key("Escape")
        screen.sees("and the keys are in it again", keys="Aim.Script")
        screen.write("the last of them")
        screen.sees("what is typed takes its place", scripted=lambda t: True, script="sort.py 150:19 of 200, changed")
        screen.key("Escape")
        screen.sees("it asks before it is lost", doubt=True)
        screen.key("Enter")
        until("it is saved", lambda: "# the last of them\n" in (box / "sort.py").read_text())
        screen.sees("and it is a page again", script="", beside=str(box / "sort.py"))
        # A long line is broken where the window ends, and the caret goes from row to row in it.
        (box / "long.md").write_text("# Long\n\n" + " ".join(f"word{n}" for n in range(60)) + "\n\nThe end.\n")
        screen.press("side:files")
        screen.press("leaf:long.md")
        screen.sees("a long one", beside=str(box / "long.md"))
        screen.press("pen")
        screen.sees("it is open", script="long.md 1:1 of 6")
        for _ in range(4): screen.key("Down")
        screen.sees("the caret is in the third row of the same line", script=lambda x: x.startswith("long.md 3:") and int(x.split(":")[1].split()[0]) > 60)
        screen.key("Ctrl", "Shift", "Right")
        screen.shot("6-rows", 0.4)
        screen.key("Escape")
        screen.sees("it is a page again", script="")
        # What is not only text is not touched.
        screen.press("side:files")
        screen.press("leaf:raw.txt")
        screen.sees("a file in another writing", beside=str(box / "raw.txt"))
        screen.press("pen")
        screen.sees("it says why it cannot be changed here", notice=lambda x: "not only text" in x, script="")
        assert (box / "raw.txt").read_bytes() == b"caf\xe9 au lait\n"
    shutil.rmtree(box)


def wakes(screen):
    """Keeps the computer awake while an agent works, follows it into the light, and has a key that works from anywhere."""
    desk = Desktop(tray=False, light=True)
    with screen.khorne(**on_its_bus()):
        screen.sees("it knows that there is no tray", outside="bus")
        assert desk.apps == ["khorne"], desk.apps
        until("nobody is at work", lambda: not desk.awake, 40)
        chat = begun(screen, "please go step by step")
        until("the computer stays awake", lambda: list(desk.awake.values()) == ["An agent is at work"], 10)
        until("the agent is done", lambda: busy(chat) == "idle", 30)
        until("and it may sleep again", lambda: not desk.awake)
        screen.key("Ctrl", ",")
        screen.press("part:elsewhere")
        screen.press("awake:always")
        until("it stays awake as long as khorne is open", lambda: list(desk.awake.values()) == ["khorne is open"])
        screen.press("awake:never")
        until("or never", lambda: not desk.awake)
        screen.move(900, 600)
        screen.wheel(12)
        screen.press("wish:ask")
        screen.sees("the desktop gives it a key", outside=lambda o: o.endswith("Super+K"))
        assert desk.keys == [("ask", "Ask an agent something", "LOGO+k")], desk.keys
        screen.shot("1-key", 0.6)
        screen.press("ask:other")
        until("another one can be chosen", lambda: "ConfigureShortcuts" in desk.calls)
        screen.press("wish:ask")
        until("and it can be given back", lambda: not desk.keys)
        screen.move(900, 600)
        screen.wheel(-12)
        screen.press("try-telling")
        until("what it tells can be looked at", lambda: desk.note("This is how khorne tells you something"))
        # It is as light as the computer, at once.
        screen.press("part:look")
        screen.press("bright:along")
        screen.sees("it is light like the computer", look=lambda l: l == "Look.Sun")
        desk.shine(False)
        screen.sees("and becomes dark with it", look=lambda l: l == "Look.Loud", seconds=1)
        screen.press("part:elsewhere")
        screen.press("wish:begins")
        entry = HOME.parent / ".config/autostart/khorne.desktop"
        until("it begins with the computer", entry.exists)
        print("     ", [line for line in entry.read_text().split("\n") if line.startswith("Exec=")])
        assert entry.read_text().count("--wait") == 1
        screen.press("wish:begins")
        until("or not", lambda: not entry.exists())


def pastes(screen):
    """Sends pictures: one from the clipboard, one picked with the dialog."""
    box = HOME.parent
    stubs = box / "stubs"
    stubs.mkdir(exist_ok=True)
    subprocess.run(["magick", "-size", "640x420", "gradient:#b3122e-#ffd7a8", str(box / "clip.png")], check=True)
    subprocess.run(["magick", "-size", "500x500", "radial-gradient:#ffb199-#30060c", str(box / "picked.png")], check=True)
    # The dialog of the desktop, which is not khorne's to try.
    (stubs / "zenity").write_text(f"#!/bin/sh\necho {box}/picked.png\n")
    (stubs / "zenity").chmod(0o755)
    with screen.khorne(PATH=f"{stubs}:{os.environ['PATH']}"):
        env = {**os.environ, "WAYLAND_DISPLAY": os.environ.get("KHORNE_SCREEN", ""), "XDG_SESSION_TYPE": "wayland"}
        subprocess.run(["wl-copy", "-t", "image/png"], stdin=open(box / "clip.png", "rb"), env=env, check=True, timeout=10)
        time.sleep(0.5)
        screen.press("writer")
        screen.key("Ctrl", "v")
        screen.shot("1-pasted", 1.2)
        screen.sees("it is with the message", enclosed=1)
        screen.press("attach")
        screen.sees("a second one is", enclosed=2)
        screen.shot("2-picked", 1.2)
        # They stay with what is being written.
        screen.press("agent:scribe")
        screen.key("Alt", "Down")
        screen.sees("another chat has none", enclosed=0, chat=lambda c: c.startswith("scribe/"))
        goes_to(screen, "new chat with hermes")
        words = f"what is in these {unique()}"
        before = set(chats(""))
        screen.write(words)
        screen.shot("3-written", 0.3)
        screen.key("Enter")
        chat = until("it was begun", lambda: [i for i, c in chats("").items() if i not in before and words in (c["preview"] or c["title"])])[0]
        until("it is over", lambda: busy(chat) == "idle")
        screen.shot("4-sent", 1)
        rows = gateway("", ("session.transcript", {"session_id": chat, "order": "latest", "limit": 50}))[0]["rows"]
        print("     ", [{k: v for k, v in r.items() if k in ("attachments", "images", "text")} for r in rows if r.get("role") == "user"])


def deletes(screen):
    """Deletes a chat with the menu of its line, after a question."""
    with screen.khorne():
        screen.press("agent:scribe")
        words = f"hello {unique()}"
        chat = begun(screen, words, "scribe")
        until("it is over", lambda: busy(chat, "scribe") == "idle")
        screen.key("Ctrl", "f")
        screen.write(words)
        screen.press(f"chat:scribe/{chat}", button=0x111)
        screen.shot("1-menu", 0.4)
        screen.press("choice:delete")
        screen.sees("it is asked first", doubt=True, menu=False)
        screen.shot("2-sure", 0.4)
        screen.key("Escape")
        screen.sees("Escape takes it back", doubt=False)
        assert chat in chats("scribe"), "Escape has deleted it"
        screen.press(f"chat:scribe/{chat}", button=0x111)
        screen.press("choice:delete")
        screen.press("sure")
        until("Hermes has deleted it", lambda: chat not in chats("scribe"))
        screen.shot("5-gone", 0.5)


def thinks(screen):
    """Has the agent think longer, picked with the keys, and makes room beside the chat."""
    with screen.khorne():
        chat = begun(screen, f"hello {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        screen.press("effort")
        screen.sees("a menu opens", menu=True)
        screen.shot("1-menu", 0.4)
        screen.key("Escape")
        screen.sees("Escape closes it", menu=False)
        screen.press("effort")
        for _ in range(5):
            screen.key("Down")
        screen.key("Enter")
        until("Hermes thinks longer", lambda: gateway("", ("session.resume", {"session_id": chat, "omit_messages": True}))[0].get("info", {}).get("reasoning_effort") == "high")
        screen.key("Ctrl", "e")
        screen.sees("there is something beside it", width=lambda w: w > 400)
        screen.shot("2-beside", 0.8)
        was = screen.told()["width"]
        # Its edge is where it begins.
        edge = screen.corner[0] + screen.told()["margin"] + int(screen.told()["size"].split("x")[0]) - was
        screen.drag(edge, 70 + (820 + 36) / 2, edge + 100, 500)
        screen.sees("its edge can be pulled", width=lambda w: was - 112 < w < was - 88)
        screen.shot("3-narrower", 0.5)
        screen.key("Ctrl", "e")
        screen.sees("it is away", width=0)
        was = screen.told()["list_width"]
        x, y = screen.place("list-seam")
        screen.drag(x, y, x + 70, y + 40)
        screen.sees("and so can the edge of the list", list_width=lambda w: was + 60 < w < was + 80)
        screen.shot("4-wider", 0.5)
        screen.click(*screen.place("list-seam"), times=2)
        screen.sees("two clicks put it back", list_width=was)


def starts(screen):
    """Finds no Hermes, starts it once by itself, and then leaves that to the person."""
    empty = HOME.parent / "nowhere"
    empty.mkdir(exist_ok=True)
    told = empty / "told"
    told.unlink(missing_ok=True)
    stub = empty / "hermes"
    stub.write_text(f'#!/bin/sh\necho "$@" >> {told}\necho "no such thing here" >&2\nexit 3\n')
    stub.chmod(0o755)
    (empty / "logs").mkdir(exist_ok=True)
    (empty / "logs" / "agent.log").write_text("2026-10-02 08:15:00,001 ERROR gateway.run: the port is taken\n")
    calls = lambda: told.read_text().splitlines() if told.exists() else []
    with screen.khorne(HERMES_HOME=str(empty), KHORNE_HERMES=str(stub)):
        until("Hermes is started once", lambda: calls() == ["gateway ensure --json --timeout 60"], 5)
        time.sleep(2)
        screen.shot("1-away", 0)
        assert len(calls()) == 1, f"it is started again and again: {calls()}"
        screen.press("start:default")
        until("and again when somebody wants it", lambda: len(calls()) == 2, 5)
        screen.shot("2-why", 1)
        # Its log is a file here, so it can be read without anybody to ask.
        screen.press("settings")
        screen.press("part:log")
        screen.sees("what it has written can be read all the same", setup="logs", says=says("record: the port is taken"), trouble="Hermes is not running")
        screen.shot("3-log")


def returns(screen):
    """Hermes goes away and comes back while a chat is open."""
    with screen.khorne():
        chat = begun(screen, f"hello {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        box = subprocess.Popen([sys.executable, str(HOME.parent.parent.parent / "tools" / "sandbox.py"), "bounce"])
        screen.shot("1-away", 2)
        screen.sees("it says that nobody is there", up=0)
        screen.write("are you there")
        screen.key("Enter")
        screen.sees("what cannot be sent stays, and it says why", draft="are you there", notice=lambda n: "still there" in n)
        assert box.wait(60) == 0
        screen.sees("all of them are back by themselves", up=3, notice="", seconds=30)
        screen.shot("2-back", 0)
        screen.key("Enter")
        until("the message arrived", lambda: any("are you there" in str(m) for m in transcript(chat)))
        until("it is over", lambda: busy(chat) == "idle")
        screen.shot("3-answered", 0.8)
        # As when the power goes in the middle of an answer. Nothing more would ever be answered here.
        for again in (True, False):
            screen.write("tell me a story")
            screen.key("Enter")
            until("it tells", lambda: busy(chat) != "idle")
            time.sleep(1.5)
            box = subprocess.run([sys.executable, str(HOME.parent.parent.parent / "tools" / "sandbox.py"), "crash"], timeout=60)
            assert box.returncode == 0
            screen.sees("it says that the answer was cut off", up=3, asks=1, running=False, seconds=30)
            screen.shot("4-cut-off", 0.6)
            if again:
                screen.press("ask:0")
                until("it is told once more", lambda: busy(chat) == "working", 10)
                screen.sees("and nothing is asked anymore", asks=0, running=True)
                screen.key("Escape")
                until("it stops", lambda: busy(chat) == "idle", 10)
            else:
                screen.write("never mind, hello")
                screen.key("Enter")
                screen.sees("somebody goes on with something else", asks=0)
                until("and has an answer", lambda: "never mind" in str(transcript(chat)[-2]) and "I found" in str(transcript(chat)[-1]), 15)

def at_setup(screen, agent, part):
    """Goes to a page of the settings of an agent."""
    if not screen.told()["settings"]:
        screen.press("settings")
        screen.sees("the settings are open", settings=True)
    if screen.told()["whose"] != agent:
        screen.press(f"whose:{agent}")
        screen.sees(f"they are about {agent}", whose=agent)
    screen.press(f"part:{part}")
    screen.sees(f"the page is read: {part}", whose=agent, setup={"connections": "servers", "models": "minds", "safety": "rules", "self": "person", "log": "logs", "passwords": "vault"}.get(part, part), asked=0, reading=False, slats=lambda n: n > 0, seconds=15)


def brings(screen, name, tries=30):
    """Turns the page until that is where it can be pressed."""
    screen.move(900, 600)
    for _ in range(tries):
        at = screen.told()["at"].get(name)
        if at and 280 < at[1] < 740: break
        screen.wheel(-2 if at and at[1] <= 280 else 2)
        time.sleep(0.15)
    return screen.place(name)


def says(*parts):
    """Passes when all of these stand on the page."""
    return lambda t: all(p in t for p in parts)


def insists(screen):
    """Lets files go that have passed over a window which is slow to say that it does not take them. It says so before they
    are let go, or after. The compositor takes that for khorne's own answer."""
    box = HOME.parent / "passing"
    box.mkdir(exist_ok=True)
    (box / "a letter.md").write_text("It is on its way.\n")
    with screen.khorne() as app:
        screen.press("agent:default")
        screen.sees("a chat", home=False)
        with screen.files(box / "a letter.md") as files, screen.sleeper() as other:
            writer = screen.place("writer")
            for late in (False, True):
                other.send_signal(signal.SIGSTOP)
                screen.carry(files, (750, files[1]), (750, writer[1]))
                screen.sees("they are over khorne", carried=True)
                if not late:
                    other.send_signal(signal.SIGCONT)
                    time.sleep(0.5)
                else:
                    # Then nothing of them comes before that.
                    screen.source.send_signal(signal.SIGSTOP)
                screen.put()
                if late:
                    other.send_signal(signal.SIGCONT)
                    time.sleep(0.4)
                    screen.source.send_signal(signal.SIGCONT)
                screen.sees("refused late, and there all the same" if late else "refused early, and there all the same", draft=lambda d: "a letter.md" in d, notice="", seconds=8)
                assert app.poll() is None
                screen.click(*writer)
                screen.key("Ctrl", "a")
                screen.key("Backspace")
                screen.sees("away with it", draft="")


def speaks(screen):
    """Speaks instead of writing: with the button and with the key, with all three kinds of ears an agent may have."""
    with screen.khorne():
        screen.press("agent:default")
        screen.key("Ctrl", "n")
        screen.write("Please:")
        screen.press("speak")
        screen.sees("it listens", voice="Listening", deaf=False)
        time.sleep(0.4)
        screen.says("what is new in the log?")
        screen.sees("what it understood so far stands in the message", composing=lambda t: t.startswith(" What is new"), draft="Please:", loud=lambda n: n > 5, seconds=8)
        screen.shot("1-listens", 0)
        screen.key("Enter")
        screen.sees("and is written down", voice="Idle", draft="Please: What is new in the log?", composing="", seconds=10)
        screen.shot("2-written")
        # Whoever holds the key is done when they let go of it.
        screen.hold("Ctrl", "t")
        screen.sees("it listens while the key is held", voice="Listening")
        time.sleep(0.4)
        screen.says("and why?")
        screen.let_go("t", "Ctrl")
        screen.sees("and only then", voice="Idle", draft="Please: What is new in the log? And why?", seconds=10)
        screen.key("Ctrl", "t")
        screen.sees("it listens again", voice="Listening")
        screen.says("never mind")
        screen.key("Escape")
        screen.sees("what is taken back is forgotten", voice="Idle", composing="", draft="Please: What is new in the log? And why?")
        screen.key("Ctrl", "a")
        screen.key("Backspace")
        # Live, and sent as soon as it is said.
        screen.press("agent:scribe")
        screen.key("Ctrl", "n")
        before = set(chats("scribe"))
        screen.key("Ctrl", "t")
        screen.sees("it listens for another agent", voice="Listening", spot="scribe")
        time.sleep(0.4)
        screen.says(f"look at this {(word := unique())}")
        screen.sees("and understands while it is said", composing=lambda t: word in t, seconds=8)
        screen.key("Ctrl", "Enter")
        until("it was sent without a key", lambda: [c for i, c in chats("scribe").items() if i not in before and word in (c["preview"] or c["title"])])
        screen.sees("and nothing is left of it", draft="", voice="Idle")
        # Words belong where they were said.
        screen.press("agent:forge")
        screen.key("Ctrl", "n")
        screen.key("Ctrl", "t")
        screen.sees("it listens for the third", voice="Listening", spot="forge")
        time.sleep(0.4)
        screen.says("for a new chat")
        # What others do moves the list, and a press while it moves is none. A person would press again.
        for _ in range(3):
            screen.press(screen.listed()[0])
            if screen.told()["chat"] != "forge/":
                break
        screen.sees("somebody goes somewhere else", chat=lambda c: c not in ("", "forge/"), draft="", composing="")
        screen.key("Ctrl", "t")
        screen.sees("it is written down for where it was said", voice="Idle", draft="", seconds=10)
        screen.key("Ctrl", "n")
        screen.sees("and is there", draft="For a new chat")


# Between two sentences the made-up voice leaves no room.
SAID = "here is what i found. the log grew because nothing rotated it. journalctl keeps its own copy, so the file is a duplicate. here is some code. here is a table. nothing else needs a change.".replace(" ", "")


def tells(screen):
    """Has an answer read aloud, and silences it."""
    with screen.khorne():
        screen.press("agent:default")
        screen.press(next(c for c in screen.listed() if c.startswith("chat:default/made-up")))
        screen.sees("the chat is open", said=4)
        screen.over("said:3/0")
        screen.press("listen:3")
        screen.sees("it reads", voice="Reading", loud=lambda n: n > 3, seconds=10)
        screen.shot("1-reads", 0)
        screen.sees("until it is done", voice="Idle", seconds=20)
        assert screen.heard().replace(" ", "") == SAID, screen.heard()
        screen.speaker.write_bytes(b"")
        screen.wheel(-20)
        screen.over("said:1/0")
        screen.press("listen:1")
        screen.sees("it reads another one", voice="Reading", loud=lambda n: n > 3, seconds=10)
        # Somewhere else the bar says so.
        screen.press("home")
        screen.sees("on the first page, too", home=True, voice="Reading")
        screen.over("reads")
        screen.shot("2-elsewhere", 0.2)
        screen.press("reads")
        screen.sees("it is silent", voice="Idle")
        time.sleep(0.4)
        was = screen.heard().replace(" ", "")
        time.sleep(0.6)
        assert SAID.startswith(was[:20]) and len(was) < len(SAID) and screen.heard().replace(" ", "") == was, (was, screen.heard())
        # The key that stops an agent first silences it.
        screen.press("agent:default")
        screen.press(next(c for c in screen.listed() if c.startswith("chat:default/made-up")))
        screen.over("said:3/0")
        screen.press("listen:3")
        screen.sees("it reads again", voice="Reading", loud=lambda n: n > 3, seconds=10)
        screen.key("Escape")
        screen.sees("and is silent with a key", voice="Idle")


def converses(screen):
    """Talks with an agent, without a key or a click between the first and the last word."""
    with screen.khorne():
        screen.press("agent:scribe")
        screen.key("Ctrl", "n")
        screen.press("talk")
        screen.sees("it listens", talk=True, voice="Listening")
        time.sleep(0.5)
        screen.says("what is new?")
        screen.shot("1-listens", 0)
        screen.sees("silence is enough for an end", voice="Reading", said=lambda n: n >= 2, seconds=15)
        screen.shot("2-speaks", 0.5)
        screen.sees("then it listens again", talk=True, voice="Listening", running=False, seconds=25)
        assert screen.heard().replace(" ", "") == SAID, screen.heard()
        screen.speaker.write_bytes(b"")
        time.sleep(0.3)
        screen.says("look at the log.")
        screen.sees("it goes on", said=lambda n: n >= 4, voice="Reading", seconds=15)
        # Whoever has heard enough presses the bar.
        screen.key(" ")
        screen.sees("it is silent, and listens", voice="Listening", talk=True)
        time.sleep(0.4)
        screen.says("stop.")
        screen.sees("and that was all", talk=False, voice="Idle", seconds=15)
        screen.sees("the message is there again", draft="")


def tunes(screen):
    """Chooses how an agent hears and speaks, and hears what that sounds like."""
    ears = lambda: asks("/api/config", agent="forge")["stt"]
    with screen.khorne():
        at_setup(screen, "forge", "voice")
        # Its ears belong to a service khorne has never heard of. That is among the others all the same.
        assert says("How it hears you", "robot", "How it speaks")(screen.told()["says"]), screen.told()["says"]
        assert ears()["provider"] == "robot"
        screen.press("do:rule:stt.language/2")
        until("it knows which language to expect", lambda: ears().get("language") == "it")
        screen.press("do:rule:stt.language/0")
        until("or it is to find out", lambda: ears().get("language") == "")
        screen.press("flip:rule:stt.streaming")
        until("the words appear while one speaks", lambda: ears().get("streaming") is True)
        screen.press("flip:rule:stt.streaming")
        until("or once one is done", lambda: ears().get("streaming") is False)
        assert ears()["provider"] == "robot" and "robot" in ears()["providers"], ears()
        screen.shot("1-ears")
        # The button is at the end of the page.
        screen.wheel(20)
        screen.press("do:try/0")
        screen.sees("it says something", voice="Reading", loud=lambda n: n > 3, seconds=10)
        screen.shot("2-says", 0)
        screen.sees("until it is done", voice="Idle", seconds=20)
        said = screen.heard().replace(" ", "")
        assert said == "iamforge,andthisishowisound.whatshouldbedone?", said


def convenes(screen):
    """Has several agents talk with each other: chooses who, names one of them, gives leave, stops them, has another one come,
    and ends it. A group that is made elsewhere comes up as well."""
    has = lambda *lines: lambda t: all(any(x.startswith(line) for x in t.split("\n")) for line in lines)
    rooms = lambda: gateway("", ("groups.list_all", {}), scope="host")[0]["rooms"]
    with screen.khorne():
        screen.press("to")
        screen.sees("whom to write to", menu=True)
        n = max(int(k[5:]) for k in screen.those("menu:"))
        screen.press(f"menu:{n}")
        screen.sees("everybody sits at the table", spot="@groups", chat="@groups/", seats=lambda t: t.count(":") == 3, keys="Aim.Writer")
        screen.shot("1-who")
        screen.press("chair:scribe")
        screen.press("chair:forge")
        screen.sees("one of them only", seats="hermes:Idle")
        screen.write("Hello?")
        screen.key("Enter")
        screen.sees("that is no group", notice=lambda t: "two of them" in t, draft="Hello?")
        screen.press("chair:forge")
        screen.sees("two of them", seats="hermes:Idle forge:Idle", notice="")
        screen.key("Ctrl", "a")
        words = f"Where should it all go {unique()}"
        screen.write(words)
        screen.key("Enter")
        screen.sees("it begins", chat=lambda c: c.startswith("@groups/khorne"), title=words, running=True, seconds=10)
        room = screen.told()["chat"].partition("/")[2]
        # On a busy computer both of them may be done before anybody looks.
        screen.sees("one speaks after the other", seats=lambda t: "Working" in t or t.count("Done") == 2, seconds=15)
        screen.shot("2-speaking", 0.2)
        screen.sees("they have answered each other", running=False, talk_of=has("you: Where should", "default: The cellar", "forge: I can print labels", "- They have heard each other", "default: Those with the photos"), seconds=30)
        screen.shot("3-round")
        # Only the one who is named.
        screen.write("@fo")
        screen.key("Tab")
        screen.sees("a name is completed", draft="@forge ")
        screen.write("have a look")
        screen.key("Enter")
        screen.sees("only Forge answers, and has done something for it", running=False, talk_of=has("you: @forge have a look", "(forge terminal)", "forge: Done."), seconds=30)
        assert screen.told()["talk_of"].split("\n")[-1].startswith("forge: Done."), screen.told()["talk_of"]
        # One of them needs leave, which can be given from the first page as well.
        screen.write("@hermes please remove the junk")
        screen.key("Enter")
        screen.sees("Hermes asks", asks=1, seats=lambda t: "hermes:Asking" in t, seconds=20)
        screen.shot("4-asks")
        screen.key("Ctrl", "0")
        # Others may be asked for the same agent just now: it is one after the other.
        screen.sees("the first page knows of it", home=True, needs=lambda t: f"default:@groups/{room}" in t.split(), seconds=30)
        screen.shot("5-home", 0.8)
        screen.press("no:default")
        screen.press("groups")
        # The other look has a group of its own in the same Hermes, which may be the newest.
        screen.sees("among the groups", home=False, chat=has("@groups/khorne"))
        screen.press(f"chat:@groups/{room}")
        screen.sees("back in the group", chat=f"@groups/{room}", asks=0)
        screen.sees("it goes on without", running=False, talk_of=lambda t: t.count("default: Done.") == 1, seconds=20)
        screen.write("@all tell me a story")
        screen.key("Enter")
        screen.sees("somebody begins to tell one", seats=lambda t: "Working" in t, seconds=15)
        screen.key("Escape")
        screen.sees("they are stopped", running=False, talk_of=has("- You have stopped them"), seconds=15)
        # Another one comes to the table.
        screen.press("tool:table")
        screen.sees("the page of the group", table=True)
        screen.press("chair:scribe")
        screen.press("table:purpose")
        screen.write("The house")
        screen.press("way:4")
        screen.sees("Scribe is to lead it", answers="Scribe first", seats=lambda t: "scribe" in t)
        screen.shot("6-table")
        screen.press("keep")
        screen.sees("it is kept", table=False, talk_of=has("- Scribe sits down at the table"), seconds=10)
        state = lambda: gateway("", ("groups.state", {"room_id": room}), scope="host")[0]
        until("Hermes knows of it", lambda: (s := state())["context"]["purpose"] == "The house" and s["context"]["lead_member_id"] == "scribe" and len(s["room"]["members"]) == 3, 8)
        # Somebody makes one elsewhere, and something is said in it.
        other = unique()
        member = lambda name: {"member_id": name, "profile": name, "handle": name, "target": {"kind": "local", "profile": name}, "display_name": name.title()}
        gateway("", ("groups.create", {"room_id": f"elsewhere-{other}", "name": f"Elsewhere {other}", "members": [member("scribe"), member("forge")]}),
                ("groups.send", {"room_id": f"elsewhere-{other}", "event_id": other, "payload": {"text": "who begins?", "thread_id": other}}), scope="host")
        screen.sees("it comes up here", groups=lambda n: n >= 2, seconds=15)
        screen.sees("and says when there is something new", news=lambda t: "@groups" in t, seconds=30)
        screen.shot("7-elsewhere")
        screen.press(f"chat:@groups/elsewhere-{other}")
        screen.sees("it can be read", title=f"Elsewhere {other}", talk_of=has("you: who begins?", "scribe: I would number", "forge: I can print"), seconds=10)
        # One is renamed and one is ended.
        screen.press("more")
        screen.press("menu:0")
        screen.sees("a new name", doubt=True)
        screen.key("Ctrl", "a")
        screen.write("The attic")
        screen.key("Enter")
        screen.sees("it is called like that", title="The attic", talk_of=has("- From here on it is called “The attic”"), seconds=10)
        screen.press("more")
        screen.press("menu:2")
        screen.sees("is it to end?", doubt=True)
        screen.shot("8-end", 0.3)
        screen.press("sure")
        until("it is over", lambda: f"elsewhere-{other}" not in {r["room_id"] for r in rooms()}, 10)
        screen.sees("and gone from the list", groups=lambda n: n == len(rooms()))
    # Only its own: the other look may still be talking in one.
    for r in rooms():
        if r["room_id"] in (room, f"elsewhere-{other}"):
            gateway("", ("groups.disband", {"room_id": r["room_id"], "cancel_id": unique()}), scope="host")


def gathers(screen):
    """Looks through everything the agents have made: by kind, by agent and by name, closely, and where it was made. What is
    made meanwhile comes up by itself."""
    made = HOME.parent / "made"
    # Pages of the web are opened with this instead of your browser.
    bin_, opened = OUT / f"{screen.name}.bin", OUT / f"{screen.name}.opened"
    bin_.mkdir(exist_ok=True)
    opened.unlink(missing_ok=True)
    (bin_ / "xdg-open").write_text(f'#!/bin/sh\nprintf "%s\\n" "$1" >> "{opened}"\n')
    (bin_ / "xdg-open").chmod(0o755)
    hangs = lambda *names: lambda t: all(n in t for n in names)
    with screen.khorne(PATH=f"{bin_}:{os.environ['PATH']}"):
        screen.press("library")
        screen.sees("everything hangs there", library=True, gathering=False, home=False, hung=hangs("offer.pdf", "letter.docx", "cover.png", "chapter.md", "rename.py+3", "found.csv", "What one may+2"))
        assert "was-here.png" not in screen.told()["hung"]
        screen.shot("1-everything")
        screen.press("kind:pictures")
        screen.sees("only pictures", hung=lambda t: "cover.png" in t and "chapter.md" not in t)
        screen.press("kind:pictures")
        screen.press("by:scribe")
        screen.sees("only what Scribe has made", hung=lambda t: "chapter.md" in t and "offer.pdf" not in t, line=hangs("by Scribe, since"))
        screen.sees("and how it looks", seen=hangs("cover.png", "banner.png", "chapter.md", "chapter.wav"))
        screen.shot("2-scribe")
        screen.press("thing:chapter.md")
        screen.sees("it is looked at closely", beside=str(made / "chapter.md"), picked="chapter.md", keys="Aim.Wall")
        screen.shot("3-closely")
        hung = [x for day in screen.told()["hung"].split(" | ")[1:] for x in day.split(", ")]
        after = hung[hung.index("chapter.md") + 1] if hung[-1] != "chapter.md" else hung[hung.index("chapter.md") - 1]
        screen.key("Right" if hung[-1] != "chapter.md" else "Left")
        screen.sees("the keys walk on, and what is looked at with them", picked=after, beside=str(made / after))
        screen.key("Escape")
        screen.sees("it is put away", beside="", library=True, picked=after)
        screen.press("by:everyone")
        screen.press("rummage")
        screen.write("offer")
        screen.sees("found by its name", hung=lambda t: "offer.pdf" in t and "cover.png" not in t)
        screen.sees("and by that of its chat", hung=hangs("letter.docx"), seen=hangs("offer.pdf", "letter.docx"))
        screen.shot("4-found")
        screen.press("thing:Quiet_ones")
        until("a page of the web goes to the browser", lambda: opened.exists() and opened.read_text() == "https://pumps.example/quiet-ones\n", 5)
        screen.press("thing:letter.docx", button=0x111)
        screen.sees("a menu", menu=True)
        screen.shot("5-menu", 0.2)
        screen.press("menu:0")
        screen.sees("where it was made", library=False, chat="default/made-default", title="An offer for the cellar")
        screen.key("Ctrl", "l")
        screen.sees("and back to what was looked for", library=True, line=hangs("offer"))
        screen.key("Escape")
        screen.sees("everything again", hung=hangs("rename.py+3"))
        screen.press("by:this-chat")
        screen.sees("only what was made in the open chat", hung=lambda t: "offer.pdf" in t and "letter.docx" in t and "chapter.md" not in t, line=hangs("from “An offer for the cellar”"))
        screen.shot("5-this-chat")
        screen.press("by:this-chat")
        screen.sees("and once more everything", hung=hangs("rename.py+3", "chapter.md"))
        # Somebody makes something meanwhile, which nobody here has asked for.
        name = unique()
        chat = gateway("forge", ("session.create", {"request_id": unique(), "source": "gui"}))[0]["session_id"]
        gateway("forge", ("session.resume", {"session_id": chat, "omit_messages": True}),
                ("prompt.submit", {"session_id": chat, "submission_id": unique(), "text": f"make a report in {name} now", "surface": "desktop"}))
        t = screen.sees("what is made now comes up by itself", hung=lambda t: "report.md" in t and "chart.svg" in t and t.startswith("Today:"), seconds=30)
        until("it is over", lambda: busy(chat, "forge") == "idle")
        screen.sees("with its picture", seen=hangs("chart.svg", "report.md"))
        screen.shot("6-new")
        screen.press("by:forge")
        # The old scripts are further down.
        for _ in range(20):
            if screen.told()["at"].get("thing:rename.py", (0, 9999))[1] < 700:
                break
            # The pointer is over one of the things.
            screen.move(300, 520)
            screen.wheel(3)
        screen.press("thing:rename.py")
        screen.sees("a pile is spread out", hung=lambda t: "sort.py" in t and "count.py" in t and "+3" not in t)
        screen.shot("7-spread")
        screen.key("Ctrl", "k")
        screen.write("chapter")
        screen.sees("it is found from anywhere", palette=True, finds=lambda n: n > 0)
        screen.shot("8-by-name", 0.4)
        n = next(i for i in range(12) if f"find:{i}" in screen.told()["at"] and screen.told()["named"].split(" | ")[i] == "chapter.md")
        screen.press(f"find:{n}")
        screen.sees("and shown", palette=False, library=True, picked="chapter.md", beside=str(made / "chapter.md"))
        screen.press("whence")
        screen.sees("its chat", library=False, spot="scribe", chat="scribe/made-scribe")
        screen.key("Ctrl", "l")
        screen.press("agent:default")
        screen.sees("an agent leads away from it", library=False, spot="default")


def narrows(screen):
    """In a narrow window whatever is looked at has all of the room, and the keys are there, too."""
    made = HOME.parent / "made"
    with screen.khorne(size=(640, 820)):
        assert screen.told()["size"] == "640x820", screen.told()["size"]
        screen.key("Ctrl", "l")
        screen.sees("the wall fits", library=True, gathering=False, hung=lambda t: "cover.png" in t)
        screen.shot("1-wall")
        # What others make meanwhile would hang above it.
        screen.write("offer")
        screen.sees("only what has to do with the offer", hung=lambda t: "chart.svg" not in t and "offer.pdf" in t)
        screen.press("thing:offer.pdf")
        screen.sees("it is all there is", beside=str(made / "offer.pdf"), keys="Aim.Wall", width=lambda n: n > 500)
        screen.shot("2-closely")
        hung = [x.partition("+")[0] for day in screen.told()["hung"].split(" | ") if not day.endswith(":") for x in day.split(", ")]
        before = hung[hung.index("offer.pdf") - 1]
        screen.key("Left")
        screen.sees("the keys go to what hangs beside it", picked=before, beside=str(made / before))
        screen.key("Escape")
        screen.sees("and back to the wall", beside="", library=True, picked=before)
        time.sleep(0.2)
        screen.key("Right")
        screen.key("Enter")
        screen.sees("where they are again", beside=str(made / "offer.pdf"))
        screen.key("Escape")
        # The same beside a chat.
        screen.press("agent:default")
        screen.sees("a chat", library=False, spot="default")
        screen.key("Ctrl", "e")
        screen.sees("its files take its place", beside=lambda t: t != "", width=lambda n: n > 500)
        # The keys have to go there first.
        time.sleep(0.3)
        screen.key("Escape")
        screen.sees("and one key brings it back", beside="", width=0)
        screen.write("Still here")
        screen.sees("with the message", draft="Still here")
        screen.shot("3-chat")


def tallies(screen):
    """Looks at what the agents have used, day by day, goes on to another one, and takes the numbers along."""
    month, week, letters = (asks(f"/api/analytics/usage?days={d}", agent=a)["totals"]["total_sessions"] for d, a in ((30, ""), (7, ""), (7, "scribe")))
    with screen.khorne():
        at_setup(screen, "default", "usage")
        # Others begin chats meanwhile, so what is shown is between what was there before and what is there now.
        many = lambda t: int(re.search(r"Chats ([\d ]+);", t)[1].replace(" ", ""))
        count = lambda days, agent="": asks(f"/api/analytics/usage?days={days}", agent=agent)["totals"]["total_sessions"]
        screen.sees("it says what Hermes says", says=lambda t: month <= many(t) <= count(30) and "share: Forge" in t and "Cost $" in t)
        screen.shot("1-month")
        x, y = screen.place("plot")
        wide = screen.told()["at"]["plot"][2]
        # The numbers stand right of the days.
        screen.move(x + wide / 2 - 66 - 8, y)
        screen.sees("the last bar is today", bar=29)
        screen.shot("2-today")
        screen.move(x - wide / 2 + 5, y)
        screen.sees("and the first a month ago", bar=0)
        screen.move(x, y - 160)
        screen.sees("away from it there is none", bar="")
        screen.press("tile:cost")
        screen.sees("it can be about the cost", says=lambda t: "bars: $" in t and "share: made-up-1 ($" in t)
        screen.press("pick:0")
        screen.sees("and about a week", says=lambda t: week <= many(t) <= count(7) and "Reading" not in t and many(t) < 999)
        screen.shot("3-week")
        screen.press("slat:share:agent/scribe")
        screen.sees("another agent, and the same week", whose="scribe", setup="usage", says=lambda t: letters <= many(t) <= count(7, "scribe") and "bars: $" in t)
        screen.wheel(30)
        screen.press("do:copy/0")
        screen.press("agent:scribe")
        screen.key("Ctrl", "v")
        screen.sees("the numbers can be taken along", setup="", draft=lambda d: d.startswith("Day") and "Altogether" in d and "made-up-1" in d)


def digs(screen):
    """Reads a log while it is written, looks for something old in it, and asks the agent about what broke."""
    logs, word, old = HOME / "profiles" / "forge" / "logs", unique(), "o" + unique()
    # What was put aside when the file got too long.
    (logs / "agent.log.1").write_text(f"2026-10-02 08:15:00,001 INFO garden: the {old} was planted\n" + "".join(f"2026-10-02 08:15:{i % 60:02},002 INFO garden: it grows, day {i}\n" for i in range(3000)))

    def note(level, text):
        with open(logs / "agent.log", "a") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + f",123 {level} {text}\n")
    with screen.khorne():
        at_setup(screen, "forge", "log")
        screen.shot("1-log")
        note("INFO", f"garden: {word} is watered")
        note("ERROR", f"garden: {word} broke\nTraceback (most recent call last):\n  File \"garden.py\", line 3, in water\nDrought: {word}")
        screen.sees("what is written comes up by itself", says=says(f"record: {word} is watered", f"record: {word} broke"), seconds=8)
        screen.press("pick:2")
        screen.sees("only what broke", says=lambda t: f"{word} broke" in t and "is watered" not in t, reading=False)

        def here():
            """Where that stands. Something else may break at any moment."""
            screen.press("sieve")
            screen.key("Ctrl", "a")
            screen.write(word)
            screen.sees("and nothing else", says=says(f"{word} broke"), slats=lambda n: n <= 2, reading=False)
            return screen.those("slat:log:")[0]
        screen.press(here())
        until("it is unfolded where it stands", lambda: any(k.startswith("do:log:") for k in screen.told()["at"]))
        screen.shot("2-unfolded")
        screen.press("pick:0")
        screen.press("sieve")
        screen.key("Ctrl", "a")
        screen.write(old)
        screen.sees("an old one is found where the log was put aside", says=lambda t: t.startswith("head: Friday, 2 October") and f"the {old} was planted" in t, reading=False, slats=2, seconds=8)
        screen.shot("3-found")
        screen.key("Escape")
        screen.press("pick:2")
        screen.sees("back to what broke", says=says(f"{word} broke"), reading=False)
        screen.press(here())
        screen.press(next(k for k in sorted(screen.those("do:log:")) if k.endswith("/1")))
        screen.sees("a chat begins with it", setup="", spot="forge", home=False, draft=says(f"garden: {word} broke", f"Drought: {word}", "What does it mean"))
        screen.shot("4-asked")


def renews(screen):
    """Updates Hermes: waits for whoever is at work and stops it, sees it break, and has a new one in the end. The update is
    made up; see GUARD in sandbox.py."""
    guard = HOME.parent / "guard"

    def will(*what):
        for name in ("waits", "fails", "updated", "leaves"):
            (guard / name).touch() if name in what else (guard / name).unlink(missing_ok=True)
    screen.after = will
    will("waits")
    # If this were not so, yours would be updated.
    assert asks("/api/hermes/update/check?force=true")["branch"] == "made-up"
    with screen.khorne():
        at_setup(screen, "scribe", "updates")
        screen.sees("it says what is new", says=says("banner: There is a newer Hermes (7 changes to get.", "head: New", "row: A table is read as one"))
        screen.shot("1-new")
        screen.press("do:release/0")
        screen.sees("it asks first", doubt=True)
        screen.press("sure")
        screen.sees("it waits for its turn", says=says("going: It waits for its turn"), seconds=10)
        screen.shot("2-waits")
        screen.press("do:progress/1")
        screen.sees("and can be stopped", says=says("banner: There is a newer Hermes (It was stopped"), renewal="", seconds=15)
        will("fails")
        screen.press("do:release/0")
        screen.press("sure")
        screen.sees("it is under way", says=says("going: Hermes is being updated"), renewal="Being updated")
        screen.sees("it says why it broke", says=says("banner: It did not work"), trouble="The attic has no more room", seconds=20)
        screen.shot("3-broke")
        will()
        screen.press("do:release/0")
        screen.press("sure")
        screen.sees("nobody is there while Hermes starts anew", up=0, renewal="Being updated", seconds=30)
        screen.shot("4-away", 0.3)
        screen.sees("Hermes is new", says=says("banner: Hermes is new"), renewal="", up=3, seconds=60)
        screen.shot("5-new")
        screen.press("do:release/0")
        screen.sees("and there is nothing newer", says=says("banner: Hermes is up to date"), asked=0, seconds=15)
        # Nothing looks after a Hermes that khorne has started. It stopped for the new one, and nobody started that.
        will("leaves")
        screen.press("do:release/0")
        screen.sees("there is another one", says=says("banner: There is a newer Hermes"), asked=0, seconds=15)
        screen.press("do:release/0")
        screen.press("sure")
        screen.sees("it is gone", up=0, renewal="Being updated", seconds=30)
        screen.sees("and khorne starts it", up=3, renewal="", seconds=90)
        # A page that is meant for the other one is not far.
        screen.bring_up("do:own/0")
        screen.press("do:own/0")
        screen.sees("from here one comes to the updates of khorne", setup="app", settings=True)
        screen.shot("6-khorne", 0.5)


def heals(screen):
    """Looks how Hermes is, has it look through everything, and starts it anew. The restart is played; see GUARD in sandbox.py."""
    with screen.khorne():
        at_setup(screen, "scribe", "updates")
        screen.sees("it says how Hermes is", says=says("row: Hermes is well", "row: Working memory (It takes", "row: Disk ("), seconds=10)
        screen.shot("1-well", 0.5)
        run = asks("/api/status")["memory"]["boot_id"]
        screen.press("do:health/0")
        screen.sees("it asks first", doubt=True)
        screen.shot("2-asks", 0.3)
        screen.press("sure")
        screen.sees("it is away for a while", says=says("row: Hermes starts anew"), seconds=10)
        screen.shot("3-anew", 0.6)
        screen.sees("and it is back", says=says("row: Hermes is well"), up=3, asked=0, seconds=60)
        assert asks("/api/status")["memory"]["boot_id"] != run
        screen.press("do:examine/0")
        screen.sees("it looks through everything", says=says("text: Hermes looks at itself"), seconds=5)
        screen.sees("and says what it found", says=says("things are as they should be", "head: What Hermes advises"), seconds=100)
        screen.move(900, 700)
        screen.wheel(6)
        screen.shot("4-found", 0.8)


def kindles(screen):
    """Fetches models for this computer, stops one on its way, thinks with one, and finds others. They are played; see GUARD in sandbox.py."""
    now = lambda: asks("/api/local-models/status", agent="scribe")
    settings = HOME / "profiles" / "scribe" / "config.yaml"
    was = settings.read_text()
    for m in now()["models"]: asks(f"/api/local-models/models/{m['id']}", "DELETE", agent="scribe")
    try:
        with screen.khorne():
            at_setup(screen, "scribe", "models")
            brings(screen, "do:local/0")
            screen.shot("1-minds", 0.5)
            screen.press("do:local/0")
            screen.sees("it says what fits this computer", says=says("row: Run models here", "head: Made for agents"), asked=0, seconds=30)
            screen.shot("2-hearth", 0.6)
            fits = [m for m in asks("/api/local-models/catalog", agent="scribe")["models"] if m["fits"]]
            best, other = next(m for m in fits if m["recommended"]), next(m for m in fits if not m["recommended"] and not m["needs_engine"])
            screen.press(f"do:fitting:{best['id']}/0")
            screen.sees("it asks before so much is fetched", doubt=True)
            screen.shot("3-asks", 0.3)
            screen.key("Escape")
            screen.press(f"do:fitting:{other['id']}/0")
            screen.sees("it is on its way", says=says(f"going: {other['display_name']}"), seconds=8)
            screen.shot("4-way", 0.8)
            errand = lambda: next(n for n in screen.told()["at"] if n.startswith("do:errand:"))
            screen.press(errand())
            screen.sees("it waits", says=says(" waits ("), seconds=8)
            screen.shot("5-waits", 0.4)
            screen.press(errand())
            screen.sees("it is here", says=says("head: Here already", other["model_id"].split("-")[0]), seconds=30)
            assert [m["id"] for m in now()["models"]] == [other["model_id"]], now()["models"]
            screen.press(f"do:model:{other['model_id']}/0")
            screen.sees("the agent thinks with it", says=says("(in use"), asked=0, seconds=20)
            assert now()["active_model_id"] == other["model_id"]
            screen.shot("6-here", 0.6)
            screen.press("sieve")
            screen.write("tiny")
            screen.sees("others have some, too", says=says("head: From others", "row: Tiny-2B-GGUF"), seconds=10)
            screen.shot("7-found", 0.4)
            screen.press("slat:hit:nobody/Tiny-2B-GGUF")
            screen.sees("in several sizes", says=says("row: Q4_K_M (2.4 GB; Fits into the graphics card.", "row: F16 (160 GB; Too large"), seconds=10)
            screen.shot("8-sizes", 0.4)
            screen.press("do:build:Q4_K_M/0")
            until("it is fetched as well", lambda: len(now()["models"]) == 2, 30)
            screen.key("Escape")
            screen.sees("both are here", says=says("row: Tiny 2B"), seconds=10)
            screen.press("do:model:Tiny-2B-Q4_K_M/1")
            screen.press("sure")
            until("it is gone again", lambda: len(now()["models"]) == 1, 10)
    finally:
        for m in now()["models"]: asks(f"/api/local-models/models/{m['id']}", "DELETE", agent="scribe")
        settings.write_text(was)


def pairs(screen):
    """Adds a second key of the same provider, and takes it away again."""
    pool = lambda: next((p["entries"] for p in asks("/api/credentials/pool", agent="scribe")["providers"] if p["provider"] == "openrouter"), [])

    def clear():
        for _ in pool(): asks("/api/credentials/pool/openrouter/1?profile=scribe", "DELETE", agent="scribe")
    clear()
    asks("/api/env", "PUT", {"key": "OPENROUTER_API_KEY", "value": "sk-or-v1-made-up-first-0001"}, "scribe")
    try:
        with screen.khorne():
            at_setup(screen, "scribe", "models")
            brings(screen, "do:purse/0")
            screen.press("do:purse/0")
            screen.sees("it asks of whom", says=says("chips: Of whom"))
            screen.press("do:purse.of/0")
            screen.sees("and for the key", says=says("field: The other key"))
            screen.press("do:form:purse/0")
            screen.sees("it is needed", trouble="Paste the key first.")
            screen.press("field:purse.key")
            screen.write("sk-or-v1-made-up-second-0002")
            screen.press("field:purse.name")
            screen.write("From work")
            screen.shot("1-form", 0.3)
            screen.press("do:form:purse/0")
            until("Hermes has both", lambda: len(pool()) == 2, 15)
            brings(screen, "do:purse/0")
            screen.sees("both are listed", says=says("row: From work (OpenRouter"), asked=0, seconds=15)
            assert "made-up-second" not in screen.told()["says"]
            screen.shot("2-both", 0.5)
            n = next(e["index"] for e in pool() if e["label"] == "From work")
            brings(screen, f"do:purse:openrouter/{n}/0")
            screen.press(f"do:purse:openrouter/{n}/0")
            screen.sees("it asks first", doubt=True)
            screen.press("sure")
            until("only the first one is there", lambda: len(pool()) == 1, 15)
    finally:
        clear()
        with contextlib.suppress(Exception): asks("/api/env", "DELETE", {"key": "OPENROUTER_API_KEY"}, "scribe")


SHED = """import json, os
from pathlib import Path
from agent.memory_provider import MemoryProvider
from hermes_constants import get_hermes_home

class Shed(MemoryProvider):
    name = "shed"
    def path(self): return Path(get_hermes_home()) / "shed.json"
    def told(self): return json.loads(self.path().read_text()) if self.path().exists() else {}
    def is_available(self): return bool(self.told().get("shelf"))
    def initialize(self, session_id, **_): pass
    def get_tool_schemas(self): return []
    def get_config_schema(self):
        return [{"key": "where", "label": "Where it is", "choices": ["here", "there"], "default": "here", "description": "In this house, or in another one"},
                {"key": "shelf", "label": "Which shelf", "required": True, "description": "Counted from below", "placeholder": "3"},
                {"key": "street", "label": "The street", "when": {"where": "there"}},
                {"key": "warm", "label": "Is it heated", "type": "boolean", "default": False}]
    def save_config(self, values, hermes_home): self.path().write_text(json.dumps({**self.told(), **values}))

def register(ctx):
    ctx.register_memory_provider(Shed())
"""


def shelves(screen):
    """Gives an agent a memory elsewhere: says what it has to be told, uses it, and goes back to the one that is here."""
    # Hermes keeps what it has read of a plugin, so each time it is another one.
    name = f"shed{unique()[1:]}"
    shed = HOME / "profiles" / "scribe" / "plugins" / name
    shed.mkdir(parents=True, exist_ok=True)
    (shed / "plugin.yaml").write_text(f'name: {name}\nversion: 1.0.0\ndescription: "Puts what is worth keeping into the shed"\ntype: memory\n')
    (shed / "__init__.py").write_text(SHED.replace("shed", name))
    now = lambda: asks("/api/memory", agent="scribe")
    try:
        with screen.khorne():
            at_setup(screen, "scribe", "memory")
            brings(screen, f"do:annex:{name}/0")
            screen.shot("1-memory", 0.4)
            screen.press(f"do:annex:{name}/0")
            screen.sees("it asks what it has to know", says=says("chips: Where it is (here", "field: Which shelf", "chips: Is it heated"), seconds=10)
            assert "The street" not in screen.told()["says"]
            screen.press("do:annex.where/1")
            screen.sees("in another house there is a street", says=says("field: The street"))
            screen.press("do:form:annex/0")
            screen.sees("what is needed is asked for", trouble=lambda t: "Which shelf" in t)
            screen.press("field:annex.shelf")
            screen.write("4")
            screen.press("field:annex.street")
            screen.write("Mill Lane")
            screen.shot("2-form", 0.4)
            screen.press("do:form:annex/0")
            until("it is in use", lambda: now()["active"] == name, 15)
            assert json.loads((shed.parents[1] / f"{name}.json").read_text())["street"] == "Mill Lane"
            screen.sees("and the page says so", says=says(f"row: {name.title()} (in use"), asked=0, seconds=15)
            brings(screen, "do:annex/0")
            screen.shot("3-used", 0.4)
            screen.press("do:annex/0")
            screen.sees("there are others", says=says("row: Honcho", "row: Mem0"), asked=0, seconds=30)
            screen.shot("4-others", 0.4)
            screen.key("Escape")
            brings(screen, f"do:annex:{name}/0")
            screen.press(f"do:annex:{name}/0")
            until("only here again", lambda: now()["active"] == "", 15)
    finally:
        with contextlib.suppress(Exception): asks("/api/memory/provider", "PUT", {"provider": ""}, "scribe")
        shutil.rmtree(shed)
        (shed.parents[1] / f"{name}.json").unlink(missing_ok=True)


def yards(screen):
    """Has the commands of an agent run in a box, on another computer, and here again. Neither is really there: ssh is a made-up one."""
    box = HOME.parent / f"yard-{unique()}"
    stubs = box / "bin"
    stubs.mkdir(parents=True)
    (stubs / "ssh").write_text(f"""#!/bin/sh
echo "$@" >> {box}/ssh.log
case "$*" in *nobody@*) echo "Permission denied (publickey)." >&2; exit 255;; esac
""")
    (stubs / "ssh").chmod(0o755)
    settings = HOME / "profiles" / "scribe" / "config.yaml"
    was = settings.read_text()
    now = lambda: asks("/api/config", agent="scribe")["terminal"]
    try:
        with screen.khorne(PATH=f"{stubs}:{os.environ['PATH']}"):
            at_setup(screen, "scribe", "safety")
            brings(screen, "slat:yard:docker")
            screen.sees("it runs them here", says=says("row: On this computer", "row: In a box on this computer"))
            screen.shot("1-yards", 0.4)
            screen.press("slat:yard:docker")
            until("they run in a box", lambda: now()["backend"] == "docker", 10)
            screen.sees("what the box may do can be said", says=says("row: The box may use the folder of the chat"), asked=0, seconds=15)
            brings(screen, "flip:rule:terminal.docker_network")
            screen.press("flip:rule:terminal.docker_network")
            until("it may not go on the web", lambda: now()["docker_network"] is False, 10)
            screen.shot("2-box", 0.5)
            brings(screen, "slat:yard:ssh")
            screen.press("slat:yard:ssh")
            screen.sees("it asks which other computer", says=says("field: The other computer"))
            brings(screen, "field:ssh.host")
            screen.press("field:ssh.host")
            screen.write("attic.example.org")
            screen.press("field:ssh.user")
            screen.write("nobody")
            brings(screen, "do:form:ssh/0")
            screen.press("do:form:ssh/0")
            screen.sees("it says that one is not let in", trouble=lambda t: "Permission denied" in t, seconds=10)
            screen.shot("3-ssh", 0.4)
            assert now()["backend"] == "docker"
            brings(screen, "field:ssh.user")
            screen.press("field:ssh.user")
            screen.key("Ctrl", "a")
            screen.write("somebody")
            brings(screen, "do:form:ssh/0")
            screen.press("do:form:ssh/0")
            until("they run there", lambda: now()["backend"] == "ssh" and now()["ssh_host"] == "attic.example.org", 10)
            screen.sees("and the page says so", says=says("row: On another computer (somebody@attic.example.org"), asked=0, seconds=15)
            brings(screen, "slat:yard:local")
            screen.shot("4-there", 0.4)
            screen.press("slat:yard:local")
            until("here again", lambda: now()["backend"] == "local", 10)
    finally:
        settings.write_text(was)
        shutil.rmtree(box)


def maybe(ask):
    """What Hermes answers, and nothing while it is away."""
    with contextlib.suppress(Exception):
        return ask()


def rings(screen):
    """Takes a ready-made routine, and makes an address that something else can call. Hermes begins anew for that, which is played."""
    settings = HOME / "config.yaml"
    was, jobs = settings.read_text(), lambda: asks("/api/cron/jobs?profile=default")
    jobs = lambda get=jobs: (lambda x: x["jobs"] if isinstance(x, dict) else x)(get())
    # Not where a real one listens.
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    asks("/api/config", "PUT", {"config": {"platforms": {"webhook": {"extra": {"host": "127.0.0.1", "port": port}}}}})
    try:
        with screen.khorne():
            at_setup(screen, "default", "routines")
            brings(screen, "do:begin/1" if not jobs() else "do:begin/0")
            screen.shot("1-routines", 0.4)
            screen.press("do:begin/1" if not jobs() else "do:begin/0")
            screen.sees("there are some to take", says=says("row: Morning briefing", "row: Weekly review"), asked=0, seconds=15)
            screen.shot("2-ready", 0.4)
            screen.press("slat:draft:morning-brief")
            screen.sees("it only has to be filled in", says=says("head: Morning briefing", "field: What time?"))
            screen.press("field:plan.time")
            screen.key("Ctrl", "a")
            screen.write("07:15")
            screen.shot("3-form", 0.4)
            screen.press("do:form:plan/0")
            until("it is a routine", lambda: any("15 7" in json.dumps(j) for j in jobs()), 15)
            screen.sees("and stands among the others", says=says("row: Morning briefing"), asked=0, seconds=10)
            brings(screen, "flip:bells")
            screen.press("flip:bells")
            screen.sees("it asks first", doubt=True)
            screen.press("sure")
            screen.sees("others may call it once Hermes is back", says=says("buttons: "), up=3, asked=0, seconds=60)
            until("Hermes listens", lambda: maybe(lambda: asks("/api/webhooks")["enabled"]), 20)
            brings(screen, "do:bell/0")
            screen.press("do:bell/0")
            screen.sees("it asks what calls", says=says("field: What calls"))
            screen.press("field:bell.name")
            screen.write("Door bell")
            screen.press("field:bell.prompt")
            screen.write("Tell me who it is.")
            screen.press("do:form:bell/0")
            screen.sees("the secret is shown", says=says("row: The secret", f"http://127.0.0.1:{port}/webhooks/door-bell"), asked=0, seconds=15)
            brings(screen, "do:bell-secret/0")
            screen.shot("4-made", 0.4)
            made = asks("/api/webhooks")["subscriptions"][0]
            assert made["prompt"].startswith("Tell me who it is.") and "{__raw__}" in made["prompt"], made
            screen.press("part:tools")
            screen.press("part:routines")
            screen.sees("and only once", says=lambda t: "row: The secret" not in t and "row: Door Bell" in t, asked=0, seconds=15)
            brings(screen, "do:bell:door-bell/1")
            screen.press("do:bell:door-bell/1")
            screen.press("sure")
            until("nobody is there anymore", lambda: not asks("/api/webhooks")["subscriptions"], 15)
    finally:
        for j in maybe(jobs) or []: maybe(lambda: asks(f"/api/cron/jobs/{j['id']}?profile=default", "DELETE"))
        settings.write_text(was)
        maybe(lambda: asks("/api/gateway/restart", "POST", {}))
        time.sleep(3)
        until("Hermes is as it was", lambda: maybe(lambda: asks("/api/status")), 40)


def carries(screen):
    """Brings a chat with Claude Code here, and takes over how that was set up. The second is played: the plugin for it is on the web."""
    logs, box, words = HOME.parent / ".claude" / "projects" / "-attic", HOME.parent / f"carry-{unique()}", unique()
    stubs = box / "bin"
    stubs.mkdir(parents=True)
    logs.mkdir(parents=True, exist_ok=True)
    ident = "3f0c1a52-0000-4000-8000-" + str(time.time_ns())[-12:]
    said = [("user", f"Where do the boxes go {words}?"), ("assistant", "Under the **window**, where it is dry."), ("user", "And the coats?"), ("assistant", "Beside them.")]
    lines = [{"type": who, "uuid": f"{ident[:-1]}{n}", "parentUuid": None, "sessionId": ident, "cwd": str(HOME.parent), "version": "2.1.0", "timestamp": f"2026-12-2{n + 1}T10:00:00.000Z",
              "message": {"role": who, "content": text if who == "user" else [{"type": "text", "text": text}]}} for n, (who, text) in enumerate(said)]
    (logs / f"{ident}.jsonl").write_text("\n".join(map(json.dumps, lines)) + "\n")
    (stubs / "hermes").write_text(f"""#!/bin/sh
echo "$@" >> {box}/log
case "$*" in
*"plugins install agent-importers"*) touch {box}/there; exit 0;;
*import-agent*) test -e {box}/there || {{ echo "import-agent moved to a plugin: hermes plugins install agent-importers" >&2; exit 2; }}
  echo "Import plan from ~/.claude"; echo "  + memory   CLAUDE.md"; echo "  + skill    sort-boxes"; exit 0;;
esac
exec {HOME.parent}/.local/bin/hermes "$@"
""")
    (stubs / "hermes").chmod(0o755)
    try:
        with screen.khorne(PATH=f"{stubs}:{HOME.parent}/.local/bin:{os.environ['PATH']}"):
            at_setup(screen, "forge", "chats")
            brings(screen, "do:strays/0")
            screen.shot("1-chats", 0.4)
            screen.press("do:strays/0")
            screen.sees("the chat is among them", says=says(f"Where do the boxes go {words}?"), asked=0, seconds=20)
            stray = next(n for n in screen.told()["at"] if n.startswith("slat:stray:"))
            screen.shot("2-strays", 0.4)
            screen.press(stray)
            screen.sees("it can be read first", doc=lambda t: "Under the **window**" in t, seconds=10)
            screen.shot("3-read", 0.6)
            screen.key("Escape")
            screen.press("do:" + stray[5:] + "/0")
            screen.sees("it is here", toast=lambda t: "is here now" in t, seconds=20)
            screen.press("toast-does")
            screen.sees("and can be gone on with", setup="", chat=lambda c: c.startswith("forge/"), seconds=15)
            screen.shot("4-here", 0.8)
            at_setup(screen, "forge", "chats")
            brings(screen, "do:former:claude-code/0")
            screen.press("do:former:claude-code/0")
            screen.sees("it says what it does first", doubt=True)
            screen.press("sure")
            screen.sees("it says what would come", doc=lambda t: "sort-boxes" in t, seconds=20)
            screen.shot("5-plan", 0.6)
            assert "--dry-run" in (box / "log").read_text() and "--yes" not in (box / "log").read_text()
            screen.key("Escape")
            brings(screen, "do:former-take:claude-code/0")
            screen.press("do:former-take:claude-code/0")
            until("it is brought here", lambda: "-p forge import-agent claude-code --yes" in (box / "log").read_text(), 15)
            screen.sees("and the page says so", says=says("(is here"), asked=0, seconds=15)
    finally:
        shutil.rmtree(HOME.parent / ".claude")
        shutil.rmtree(box)


def aides(screen):
    """Says how many helpers an agent may have at once, and whether those may have helpers of their own."""
    settings = HOME / "profiles" / "scribe" / "config.yaml"
    was = settings.read_text()
    now = lambda: asks("/api/config", agent="scribe")["delegation"]
    try:
        with screen.khorne():
            at_setup(screen, "scribe", "models")
            many = "do:rule:delegation.max_concurrent_children/2"
            brings(screen, many)
            screen.press(many)
            until("five at once", lambda: now()["max_concurrent_children"] == 5, 10)
            deep = "flip:rule:delegation.max_spawn_depth"
            brings(screen, deep)
            screen.press(deep)
            until("and they may have some of their own", lambda: now()["max_spawn_depth"] > 1, 10)
            screen.shot("1-helpers", 0.5)
            screen.press(deep)
            until("or not", lambda: now()["max_spawn_depth"] == 1, 10)
    finally:
        settings.write_text(was)


def restores(screen):
    """Makes a backup, has everything as it was then, and deletes it. Not while somebody is at work."""
    kept, you = HOME / "backups", HOME / "memories" / "USER.md"
    before = {*kept.glob("*.zip")}
    screen.after = lambda: [z.unlink() for z in {*kept.glob("*.zip")} - before]
    was = you.read_text()
    with screen.khorne():
        at_setup(screen, "forge", "backups")
        screen.shot("1-none")
        screen.press("do:backup/0")
        made = until("a backup is made", lambda: [*{*kept.glob("khorne-*.zip")} - before], 30)[0]
        screen.sees("and listed", says=says("banner: The last one: Today", "row: Today"), asked=0, seconds=30)
        screen.shot("2-made")
        you.write_text("Likes long answers.")
        # Somebody is at work: nothing is stopped, and nothing is changed.
        screen.press("agent:forge")
        chat = begun(screen, "tell me a story", "forge")
        until("somebody is at work", lambda: busy(chat, "forge") != "idle")
        at_setup(screen, "forge", "backups")
        screen.press(f"do:backup:{made}/0")
        screen.sees("it asks first", doubt=True)
        screen.press("sure")
        screen.sees("it does not interrupt anybody", trouble=lambda t: t.startswith("Somebody is at work"), up=3, asked=0, seconds=30)
        screen.shot("3-busy")
        assert you.read_text() == "Likes long answers." and busy(chat, "forge") != "idle"
        screen.press("agent:forge")
        screen.key("Escape")
        until("the story is over", lambda: busy(chat, "forge") == "idle", 40)
        at_setup(screen, "forge", "backups")
        screen.press(f"do:backup:{made}/0")
        screen.press("sure")
        screen.sees("everything goes back", says=says("going: Everything goes back to how it was"), renewal="Going back to a backup")
        screen.sees("Hermes is away for it", up=0, seconds=20)
        screen.shot("4-back", 0)
        screen.sees("and comes back", up=3, renewal="", asked=0, says=says("brought back"), seconds=60)
        screen.shot("5-there")
        assert you.read_text() == was, you.read_text()
        assert chat not in chats("forge"), "the chat from after the backup is still there"
        assert len([*{*kept.glob("before-restore-*.zip")} - before]) == 1, "what was there was not put away"
        screen.press(f"do:backup:{made}/1")
        screen.press("sure")
        until("it is deleted", lambda: not made.exists(), 10)
        screen.sees("and gone from the list", slats=lambda n: n > 0, says=lambda t: t.count("row: ") == len([*kept.glob("*.zip")]), trouble="")


def there(name, agent):
    """The skill of that name, as Hermes knows it."""
    return next((x for x in asks("/api/skills", agent=agent) if x["name"] == name), None)


def arms(screen):
    """Looks through an agent's skills, switches one off and on, and reads one."""
    with screen.khorne():
        at_setup(screen, "default", "skills")
        screen.shot("1-skills")
        all_of_them = screen.told()["slats"]
        assert all_of_them > 30, all_of_them
        screen.write("claude")
        screen.sees("the filter leaves what fits", slats=lambda n: 1 < n < 6)
        screen.press("flip:skill:claude-code")
        until("it is switched off with Hermes", lambda: there("claude-code", "")["enabled"] is False)
        screen.press("flip:skill:claude-code")
        until("and on again", lambda: there("claude-code", "")["enabled"] is True)
        screen.press("slat:skill:claude-code")
        screen.sees("its text is beside it", beside=lambda b: b.endswith("claude-code/SKILL.md"))
        screen.shot("2-read")
        screen.key("Escape")
        screen.sees("one step back closes it", beside="", setup="skills")
        screen.key("Escape")
        screen.sees("the next one the filter", slats=all_of_them)
        screen.press("whose:forge")
        screen.sees("another agent, the same page", whose="forge", setup="skills", asked=0, seconds=15)
        screen.press("agent:forge")
        screen.sees("from the rail one comes to its chats", spot="forge", setup="", home=False)
        screen.key("Ctrl", ",")
        screen.sees("and with the keys back to its settings", setup="skills", whose="forge")
        screen.key("Ctrl", "b")
        screen.sees("their list stays", narrow=False, setup="skills")
        screen.press("shut")
        screen.sees("a button leaves them for the chat that was open", spot="forge", setup="", home=False)


def pens(screen):
    """Begins a skill of its own, writes it where it is read, changes it again, and throws it away."""
    name = f"night-{unique()}"
    with screen.khorne():
        at_setup(screen, "forge", "skills")
        screen.press("add")
        screen.press("do:own/0")
        screen.sees("it asks what it is", setup="skills", says=lambda t: "When it is of use" in t)
        screen.press("do:form:skill/0")
        screen.sees("it needs a name", trouble="It needs a name.")
        screen.press("slat:skill.name")
        screen.write(name)
        screen.key("Tab")
        screen.write('Tells what "happened" over night')
        screen.shot("1-form", 0.3)
        screen.press("do:form:skill/0")
        screen.sees("it is begun, and can be written on", keys="Aim.Script", script=lambda x: x.startswith("SKILL.md 1:1 of"), scripted=lambda t: f"name: {name}" in t and 'description: "Tells what \\"happened\\" over night"' in t, seconds=15)
        path = HOME.parent / screen.told()["beside"]
        screen.key("Ctrl", "End")
        for k in ["Up", "End"]: screen.key(k)
        screen.write("Look at the log.")
        screen.shot("2-writes", 0.4)
        screen.key("Ctrl", "s")
        until("it is in its file", lambda: "1. Look at the log.\n" in path.read_text())
        screen.sees("and it is saved", script=lambda x: "changed" not in x)
        screen.key("Escape")
        screen.sees("it is read as a page again", script="", beside=str(path))
        known = there(name, "forge")
        assert known and known["description"] == 'Tells what "happened" over night', known
        screen.shot("3-page", 0.4)
        screen.key("Escape")
        screen.sees("and the page of all skills is there", beside="", setup="skills")
        screen.press("sieve")
        screen.write(name)
        screen.sees("it is among them", says=lambda t: name in t)
        screen.press(f"do:skill:{name}/0")
        screen.sees("it asks whether that is meant", doubt=True)
        screen.press("sure")
        until("it is in the trash", lambda: not path.exists())
        screen.sees("and not among them anymore", says=lambda t: "It has no skill like that." in t)
    until("Hermes knows nothing of it anymore", lambda: not there(name, "forge"))


SKY = {"office": ["pdf-report", "weekly-table", "letter-to-landlord", "receipts"], "devops": ["backup-check", "disk-watch", "router-reboot", "log-rotation", "certificates", "nas-health", "deploy-site"],
       "media": ["photo-dates", "subtitle-fix", "album-covers"], "home": ["heat-pump", "attic-boxes", "shopping-list", "plant-water"], "research": ["paper-digest", "price-compare", "rss-morning"],
       "creative": ["story-voice", "poster-lines"], "code": ["review-diff", "blood-build", "test-robot", "release-notes", "bisect"], "mail": ["inbox-triage", "invoice-find"]}


def learns(screen):
    """Looks at the map of what an agent has learned: finds its way in it, and reads a skill from there."""
    home = HOME / "profiles" / "scribe"
    skills, record, now = home / "skills", home / "skills" / ".usage.json", time.time()
    kept = record.read_text() if record.exists() else None
    usage, all_of_them = json.loads(kept) if kept else {}, [(g, n) for g, names in SKY.items() for n in names]
    made = []
    for i, (group, name) in enumerate(all_of_them):
        folder = skills / f"sky-{group}" / name
        folder.mkdir(parents=True, exist_ok=True)
        made.append(folder.parent)
        others = [n for n in SKY[group] if n != name][: i % 3]
        (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Knows all about {name.replace('-', ' ')}, and when it is of use.\ncategory: {group}\nrelated_skills: [{', '.join(others)}]\n---\n\n# {name}\n")
        ago = (0.2, 0.9, 3, 6, 12, 25, 40, 70, 110)[i * 5 % 9] * 86400 * (1 + i % 4 / 9)
        usage[name] = {"use_count": (0, 1, 2, 5, 9, 14, 30, 48, 77)[i * 7 % 9], "last_used_at": now - ago, "created_by": "agent" if i % 3 == 0 else None}
    record.write_text(json.dumps(usage))
    memory = home / "memories" / "MEMORY.md"
    was = memory.read_text() if memory.exists() else None
    memory.parent.mkdir(exist_ok=True)
    memory.write_text("\n§\n".join(["The attic is cold in winter.", "A backup-check runs every night at two.", "The build needs --jobs 2 here.", "The router stands behind the shelf.", "Photos are sorted by the day they were taken.", "The landlord answers on Mondays only.", "The heat-pump is louder below zero.", "Certificates end in March."]))
    try:
        with screen.khorne():
            at_setup(screen, "scribe", "memory")
            screen.press("slat:map")
            screen.sees("the map is there", says=lambda t: "sky" in t.lower(), sky=lambda t: "backup-check@" in t, asked=0, seconds=20)
            screen.move(700, 880)
            screen.shot("1-map", 0.8)
            places = dict(p.rsplit("@", 1) for p in screen.told()["sky"].split(" "))
            assert len(places) >= len(all_of_them) + 8, len(places)
            middle, size = screen.place("sky"), screen.told()["at"]["sky"][2:]
            left, top = middle[0] - size[0] / 2, middle[1] - size[1] / 2
            x, y = (int(n) for n in places["backup-check"].split(","))
            screen.move(left + x, top + y)
            screen.sees("what the pointer is at is told of", star=lambda t: t.startswith("backup-check:"))
            screen.shot("2-near", 0.6)
            screen.click(left + x, top + y)
            screen.move(700, 880)
            screen.sees("and picked it stays", star=lambda t: t.startswith("backup-check, held"))
            screen.shot("3-held", 0.6)
            screen.press("star:read")
            screen.sees("it is read beside it", beside=lambda b: b.endswith("/backup-check/SKILL.md"))
            screen.shot("4-read", 0.8)
            screen.key("Escape")
            screen.sees("back on the map", beside="", sky=lambda t: "backup-check@" in t)
            screen.press("sieve")
            screen.write("attic")
            screen.move(700, 880)
            screen.sees("what is looked for is lit, and nothing is held", star="")
            screen.shot("5-sought", 0.8)
            screen.key("Escape")
            screen.sees("one step back clears that", sky=lambda t: "backup-check@" in t)
            screen.shot("6-clear", 0.8)
            screen.key("Escape")
            screen.sees("the next one leads to the page about its memory", sky="", says=lambda t: "What it has learned" in t)
    finally:
        for folder in {*made}: shutil.rmtree(folder, ignore_errors=True)
        record.write_text(kept) if kept else record.unlink()
        memory.write_text(was) if was else memory.unlink()


def equips(screen):
    """Adds a skill of Hermes' makers, and removes it again."""
    ware = "ware:official/autonomous-ai-agents/antigravity-cli"
    with screen.khorne():
        at_setup(screen, "forge", "skills")
        screen.press("add")
        screen.sees("there is much to choose from", asked=0, slats=lambda n: n > 100, seconds=15)
        screen.shot("1-shop")
        screen.write("antigravity")
        screen.sees("others are asked, too", asked=lambda n: n > 0)
        screen.press("slat:" + ware)
        screen.sees("it can be read first", beside=lambda b: b.endswith("/antigravity-cli/SKILL.md"), seconds=20)
        screen.key("Escape")
        # See `APART`. Sometimes it goes well the next time.
        for _ in range(4):
            screen.press(f"do:{ware}/0")
            time.sleep(1)
            if until("it is there, or Hermes has lost track", lambda: there("antigravity-cli", "forge") and "there" or "profile-scoping bug" in screen.told()["trouble"], 40) == "there":
                break
            time.sleep(4)
        assert there("antigravity-cli", "forge")
        screen.sees("and nothing is under way anymore", asked=0, seconds=45)
        screen.shot("2-added")
        screen.key("Escape")
        screen.write("antigravity")
        screen.press("do:skill:antigravity-cli/0")
        screen.sees("it asks whether that is meant", doubt=True)
        screen.press("sure")
        until("it is gone", lambda: not there("antigravity-cli", "forge"), 40)


def plugs(screen):
    """Switches a plugin, adds one from this computer, and removes it. There are thousands more to look through."""
    plugins = lambda: {p["name"]: p for p in asks("/api/dashboard/plugins/hub", agent="forge")["plugins"]}
    on = lambda name: plugins()[name]["runtime_status"] == "enabled"
    source = f"file://{HOME.parent}/marks"
    if "marks" in plugins():
        asks("/api/dashboard/agent-plugins/marks", "DELETE", agent="forge")
    with screen.khorne():
        at_setup(screen, "forge", "plugins")
        screen.shot("1-plugins")
        was = on("disk-cleanup")
        screen.write("disk-clean")
        for want in (not was, was):
            screen.press("flip:plugin:disk-cleanup")
            until("it is on" if want else "it is off", lambda: on("disk-cleanup") == want)
        screen.press("do:more/0")
        screen.sees("there is much to choose from", asked=0, slats=lambda n: n > 0, seconds=30)
        screen.key("Ctrl", "a")
        screen.key("Backspace")
        screen.sees("far more than anybody reads", slats=lambda n: 200 < n < 900)
        screen.shot("2-shop")
        began = time.time()
        for c in "browser":
            screen.key(c, pause=0.012)
        screen.sees("few are left when one searches", slats=lambda n: 1 < n < 390)
        assert time.time() - began < 1.5, f"that took {time.time() - began:.1f} s"
        screen.key("Ctrl", "a")
        screen.write(source)
        screen.press(f"do:ware:{source}/0")
        screen.sees("what Hermes does not know it asks about", doubt=True)
        screen.shot("3-doubt")
        screen.press("sure")
        until("it is there", lambda: "marks" in plugins(), 40)
        screen.sees("and nothing is under way anymore", asked=0, seconds=20)
        screen.key("Escape")
        screen.key("Ctrl", "a")
        screen.write("marks")
        screen.sees("and in the list", slats=lambda n: 1 < n < 5)
        screen.shot("4-added")
        screen.press("do:plugin:marks/1")
        screen.press("sure")
        until("it is gone", lambda: "marks" not in plugins(), 20)


def hosts(screen):
    """Adds a place with a model, on this computer, has an agent think there, and forgets it."""
    places = lambda: {e["name"]: e for e in asks("/api/providers/custom-endpoints", agent="forge")["endpoints"]}
    url = next(line.split()[1] for line in (HOME / "config.yaml").read_text().splitlines() if "base_url" in line)
    screen.after = lambda: as_before("forge")
    if "Attic" in places():
        asks(f"/api/providers/custom-endpoints/{places()['Attic']['id']}", "DELETE", agent="forge")
    with screen.khorne():
        # The menu on an agent leads there, too.
        screen.sees("everybody is there", up=3)
        screen.press("agent:forge", button=0x111)
        screen.sees("a menu for the agent", menu=True)
        screen.shot("1-menu")
        screen.press("choice:settings_of_forge")
        screen.sees("it is set up", whose="forge", setup="skills", asked=0, seconds=10)
        at_setup(screen, "forge", "models")
        for _ in range(12):
            screen.key("PageDown")
        screen.press("do:place/0")
        screen.sees("a page for a new place", slats=5)
        screen.press("field:place.name")
        screen.write("Attic")
        screen.press("field:place.url")
        screen.write(url)
        screen.press("field:place.model")
        screen.write("attic-7b")
        screen.shot("2-form")
        screen.press("do:form:endpoint/0")
        until("Hermes knows it", lambda: "Attic" in places(), 20)
        screen.sees("and so does the page", asked=0, trouble="", slats=lambda n: n > 5, seconds=20)
        screen.write("attic")
        place = f"endpoint:{places()['Attic']['id']}"
        screen.press(f"do:{place}/0")
        until("it thinks there now", lambda: asks("/api/model/info", agent="forge")["model"] == "attic-7b", 20)
        screen.sees("which is told", asked=0, trouble="", seconds=10)
        screen.shot("3-used")
        screen.key("Escape")
        screen.press("slat:mind")
        screen.sees("it can be chosen for a chat, too", palette=True, finds=lambda n: n > 1, seconds=10)
        screen.write("attic-7b")
        screen.sees("by its name", finds=1)
        screen.key("Escape")
        screen.press("sieve")
        screen.write("attic")
        screen.press(f"do:{place}/0")
        screen.sees("it asks first", doubt=True)
        screen.shot("4-doubt")
        screen.press("sure")
        until("it is forgotten", lambda: "Attic" not in places(), 20)


def wields(screen):
    """Switches tools, chooses who does the work of one, and gives it a key."""
    with screen.khorne():
        at_setup(screen, "scribe", "tools")
        screen.shot("1-tools")
        tool = lambda n: next(t for t in asks("/api/tools/toolsets", agent="scribe") if t["name"] == n)
        screen.press("flip:tool:web")
        until("it is off", lambda: not tool("web")["enabled"])
        screen.press("flip:tool:web")
        until("it is on", lambda: tool("web")["enabled"])
        screen.press("slat:tool:web")
        screen.sees("who can do it", asked=0, slats=lambda n: 5 < n < 25, seconds=15)
        screen.press("slat:maker:Brave_Search_(Free)")
        maker = lambda: next(m for m in asks("/api/tools/toolsets/web/config", agent="scribe")["providers"] if m["name"] == "Brave Search (Free)")
        until("it is chosen", lambda: maker()["is_active"])
        screen.press("field:key:BRAVE_SEARCH_API_KEY")
        screen.write("made-up-key-1")
        screen.shot("2-key")
        screen.key("Enter")
        until("it has the key", lambda: maker()["env_vars"][0]["is_set"])
        screen.sees("nothing went wrong", trouble="", asked=0, seconds=10)


def connects(screen):
    """Adds an MCP server, looks at its tools, keeps one from the agent, and removes it."""
    servers = lambda: {x["name"]: x for x in asks("/api/mcp/servers", agent="scribe")["servers"]}
    if "clock" in servers():
        asks("/api/mcp/servers/clock", "DELETE", agent="scribe")
    with screen.khorne():
        at_setup(screen, "scribe", "connections")
        screen.press("add")
        screen.press("do:form:server/0")
        screen.sees("without a name it says so", trouble="It needs a name.")
        screen.write("clock")
        screen.press("field:server.how")
        screen.write(f"python3 {HOME.parent}/clock.py")
        screen.sees("and is content then", trouble="")
        screen.shot("1-form")
        screen.press("do:form:server/0")
        until("Hermes knows it", lambda: "clock" in servers())
        screen.press("slat:server:clock")
        screen.sees("it was asked for its tools", asked=0, slats=5, seconds=20)
        screen.shot("2-tools")
        screen.press("flip:offer:set_time")
        until("one is kept from the agent", lambda: (servers()["clock"]["tools"] or {}).get("exclude") == ["set_time"])
        screen.press("do:back/0")
        # It can be removed on both pages, but not at the same place.
        until("all of them are listed again", lambda: "slat:back" not in screen.told()["at"])
        screen.press("do:server:clock/0")
        screen.press("sure")
        until("it is gone", lambda: "clock" not in servers())


def plans(screen):
    """Makes a routine, has it run, changes it, stops it, and removes it."""
    # Others have routines there as well.
    name = f"Look around {unique()}"
    jobs = lambda: [j for j in asks("/api/cron/jobs?profile=scribe", agent="scribe") if j["name"] == name]
    with screen.khorne():
        at_setup(screen, "scribe", "routines")
        screen.press("add")
        screen.press("field:routine.name")
        screen.write(name)
        screen.press("field:routine.prompt")
        screen.write("Say hello.")
        screen.key("Enter")
        screen.write("Then say what time it is.")
        screen.press("do:routine.plan/some/0")
        screen.shot("1-form")
        screen.press("do:form:routine/0")
        until("it is planned", lambda: [j["prompt"] for j in jobs()] == ["Say hello.\nThen say what time it is."])
        job = f"routine:{jobs()[0]['id']}"
        screen.sees("and in the list", asked=0, at=lambda at: f"slat:{job}" in at, seconds=10)
        screen.press(f"do:{job}/0")
        until("it ran", lambda: jobs()[0]["last_run_at"], 60)
        screen.sees("which is told", asked=0, seconds=20)
        screen.shot("2-ran")
        screen.press(f"slat:{job}")
        screen.press("field:routine.plan")
        screen.key("Ctrl", "a")
        screen.write("not a time")
        screen.press("do:form:routine/0")
        screen.sees("what Hermes does not understand it says", trouble=lambda t: "not a time" in t, seconds=10)
        screen.press("do:routine.plan/some/2")
        screen.press("do:form:routine/0")
        until("it has another time", lambda: "monday" in jobs()[0]["schedule_display"])
        screen.press(f"flip:{job}")
        until("it is paused", lambda: jobs()[0]["state"] == "paused")
        screen.press(f"do:{job}/1")
        screen.press("sure")
        until("it is gone", lambda: jobs() == [])


def as_before(agent):
    """Has it think with the made-up model again."""
    url = next(line.split()[1] for line in (HOME / "config.yaml").read_text().splitlines() if "base_url" in line)
    asks("/api/config", "PUT", {"config": {"model": "made-up-1"}}, agent)
    (home := HOME / "profiles" / agent / "config.yaml").write_text(
        re.sub(r"(?m)^model:\n(  .*\n)*", f"model:\n  default: made-up-1\n  provider: custom\n  base_url: {url}\n", home.read_text()))


def unlocks(screen):
    """Puts a key in, has the agent think with a model that came with it, and takes the key out again."""
    key = lambda: asks("/api/env", agent="scribe")["OPENROUTER_API_KEY"]
    def after():
        as_before("scribe")
        if key()["is_set"]:
            asks("/api/env", "DELETE", {"key": "OPENROUTER_API_KEY"}, "scribe")
    screen.after = after
    after()
    with screen.khorne():
        at_setup(screen, "scribe", "models")
        screen.shot("1-models")
        screen.write("openrouter")
        screen.press("do:key:OPENROUTER_API_KEY/0")
        screen.write("sk-or-made-up-0123456789")
        screen.shot("2-hidden")
        screen.key("Enter")
        until("the key is there", lambda: key()["is_set"])
        screen.sees("the page is read again", asked=0, seconds=10)
        screen.shot("3-kept")
        screen.key("Escape")
        screen.press("slat:mind")
        screen.sees("models to choose from", palette=True, finds=lambda n: n > 3)
        screen.write("openai/gpt-5.5")
        screen.key("Enter")
        until("it thinks with one that came with the key", lambda: asks("/api/model/info", agent="scribe")["provider"] == "openrouter", 10)
        screen.sees("which is told", asked=0, trouble="", seconds=10)
        screen.shot("4-mind")
        screen.press("sieve")
        screen.write("openrouter")
        screen.press("do:key:OPENROUTER_API_KEY/1")
        screen.press("sure")
        until("the key is gone", lambda: not key()["is_set"])


def counts(screen):
    """Is counted once when it is new here, but not by those who do not want that."""
    got = []

    class Counter(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            got.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *_):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Counter)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    here = {"KHORNE_NO_PING": "", "DO_NOT_TRACK": "", "KHORNE_PING_URL": f"http://127.0.0.1:{server.server_port}/ping"}
    with screen.khorne(**here):
        screen.sees("it says so first", counting=True)
        screen.shot("1-asks", 0.5)
        assert not got, got
        screen.press("count:yes")
        screen.sees("and goes on", counting=False)
        until("it was told of", lambda: got)
        assert sorted(got[0]) == ["id", "os", "version"] and re.fullmatch("[0-9a-f]{32}", got[0]["id"]), got
        time.sleep(4)
        screen.key("Ctrl", ",")
        screen.press("part:app")
        screen.shot("2-settings", 0.6)
    with screen.khorne(remember=True, **here):
        screen.sees("it does not ask again", counting=False)
        time.sleep(1.5)
        assert len(got) == 1, got
    with screen.khorne(**here):
        screen.press("count:no")
        screen.sees("somebody turns it off", counting=False)
        time.sleep(1.5)
    with screen.khorne(**here | {"DO_NOT_TRACK": "1"}):
        time.sleep(1.5)
        screen.sees("or has said so for all programs", counting=False)
    assert len(got) == 1, got
    server.shutdown()


def inherits(screen):
    """Is told of the next khorne, and lets it take over. What is not what was published, or does not run here, is not taken."""
    shutil.rmtree(box := OUT / f"{screen.name}.heir", ignore_errors=True)
    # As in an AppImage: the program, and what it needs to be put among others.
    for part in ("usr/bin", "usr/share/applications", "usr/share/icons/hicolor/scalable/apps", "Downloads"):
        (box / part).mkdir(parents=True)
    os.link(os.environ.get("KHORNE_BIN", ROOT / "build" / "khorne"), box / "usr/bin/khorne")
    shutil.copy(ROOT / "assets/khorne.desktop", box / "usr/share/applications/")
    shutil.copy(ROOT / "assets/icon.svg", box / "usr/share/icons/hicolor/scalable/apps/khorne.svg")
    os.environ["KHORNE_BIN"] = str(box / "usr/bin/khorne")
    (file := box / "Downloads/khorne-x86_64.AppImage").write_text("the one before")
    came = box / "came"
    program = lambda version: (f'#!/bin/sh\n[ "$1" = --version ] && {{ echo "khorne {version}"; exit; }}\ntouch "{came}"\nexit\n# ' + "x" * 3_000_000).encode()
    heir = {"file": program("99.1"), "sum": None, "asked": 0}

    class Hub(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            if self.path == "/latest":
                heir["asked"] += 1
                sum_ = heir["sum"] or hashlib.sha256(heir["file"]).hexdigest()
                self.wfile.write(json.dumps({"tag_name": "v99.1", "html_url": "https://example.org/v99.1", "body": "New is:\n\n- **Everything** is new.\n- And nothing is lost.", "assets": [
                    {"name": "khorne-x86_64.AppImage", "size": len(heir["file"]), "digest": f"sha256:{sum_}", "browser_download_url": f"http://127.0.0.1:{self.server.server_port}/file"}]}).encode())
                return
            with contextlib.suppress(OSError):
                for i in range(0, len(heir["file"]), 100_000):
                    self.wfile.write(heir["file"][i:i + 100_000])
                    time.sleep(0.06)

        def log_message(self, *_):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Hub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    here = {"KHORNE_NO_UPDATE": "", "KHORNE_HEIR_URL": f"http://127.0.0.1:{server.server_port}/latest", "HOME": str(box), "XDG_DATA_HOME": str(box / "data")}

    def look():
        """That is beside the button that takes it."""
        asked = heir["asked"]
        screen.press("look")
        until("it asks again", lambda: heir["asked"] == asked + 1)
        time.sleep(0.4)
    kept = lambda: sorted(p.name for p in (OUT / f"{screen.name}.state" / "khorne").glob("heir.*"))
    with screen.khorne("--file", str(file), **here):
        screen.sees("it could be among the programs", seat=True)
        screen.press("seat:no")
        screen.sees("but nobody wants that", seat=False)
        screen.sees("there is a newer one", next="khorne 99.1 is out", seconds=10)
        screen.press("heir")
        screen.shot("1-out")
        heir["sum"] = "0" * 64
        look()
        screen.press("crown")
        screen.sees("it is on its way", next=lambda t: "%" in t and "0 %" not in t)
        screen.shot("2-coming", 0)
        screen.sees("what is not what was published is thrown away", crowning=lambda t: "not what was published" in t, next="khorne 99.1 is out", seconds=15)
        screen.shot("3-wrong")
        assert file.read_text() == "the one before" and kept() == ["heir.log"], kept()
        heir.update(sum=None, file=program("98"))
        look()
        screen.press("crown")
        screen.sees("what does not run here is not taken", crowning=lambda t: "does not run" in t, seconds=15)
        assert file.read_text() == "the one before" and kept() == ["heir.log"], kept()
        heir.update(file=program("99.1"))
        look()
        screen.key("Escape")
        screen.press("writer")
        screen.write("not sent yet")
        screen.press("heir")
        screen.press("crown")
        screen.sees("the right one is in its place", next="khorne 99.1 is ready", seconds=15)
        screen.shot("4-ready")
        assert file.read_bytes() == heir["file"] and os.access(file, os.X_OK) and [p.name for p in file.parent.iterdir()] == [file.name], [*file.parent.iterdir()]
        assert not came.exists()
        screen.press("reopen")
        until("it is opened", came.exists)
        until("and this one is gone", lambda: subprocess.run(["pgrep", "-f", str(box / "usr/bin/khorne")], capture_output=True).returncode == 1, 5)
    with screen.khorne("--file", str(file), remember=True, **here | {"KHORNE_NO_UPDATE": "1"}):
        screen.sees("what was not sent is there again, and nobody asks", draft="not sent yet", seat=False)
        screen.key("Ctrl", ",")
        screen.press("part:app")
        screen.shot("5-settings")
        screen.press("seat")
        until("it is among the programs", lambda: (box / ".local/bin/khorne").exists() and (box / "data/applications/khorne.desktop").exists() and not file.exists())
        assert f'Exec="{box}/.local/bin/khorne"' in (box / "data/applications/khorne.desktop").read_text() and (box / "data/icons/hicolor/scalable/apps/khorne.svg").exists()
    with screen.khorne("--file", str(box / ".local/bin/khorne"), **here | {"KHORNE_NO_UPDATE": "1"}):
        time.sleep(1)
        screen.sees("it knows that it is there", seat=False)
    server.shutdown()
    alone = lambda *a: subprocess.run([str(box / "usr/bin/khorne"), *a], env={**os.environ, "HOME": str(box), "XDG_DATA_HOME": str(box / "data")}, capture_output=True, text=True)
    assert re.fullmatch(r"khorne \d+\.\d+(\.\d+)?\n", alone("--version").stdout)
    assert alone("--remove").returncode == 0 and not (box / ".local/bin/khorne").exists() and not [*(box / "data").rglob("khorne.*")]
    file.write_text("a khorne")
    assert alone("--file", str(file), "--install").returncode == 0 and (box / ".local/bin/khorne").read_text() == "a khorne"
    # One that was built has nothing with it to be put among the programs; the one that is published has.
    packed = (box / "usr/bin/khorne").read_bytes()[8:11] == b"AI\x02"
    assert (alone("--install").returncode == 0) == packed


def rules(screen):
    """Changes what an agent may do without asking."""
    now = lambda: asks("/api/config", agent="scribe")
    with screen.khorne():
        at_setup(screen, "scribe", "safety")
        screen.press("slat:asks:smart")
        until("a model decides", lambda: now()["approvals"]["mode"] == "smart")
        screen.press("slat:asks:off")
        screen.sees("to let it do anything takes a second yes", doubt=True)
        screen.shot("1-doubt")
        screen.press("never")
        assert now()["approvals"]["mode"] == "smart"
        screen.press("slat:asks:manual")
        until("it asks again", lambda: now()["approvals"]["mode"] == "manual")
        screen.press("do:rule:approvals.timeout/3")
        until("for a quarter of an hour", lambda: now()["approvals"]["timeout"] == 900)
        asks("/api/config", "PUT", {"config": {"approvals": {"timeout": 120}, "command_allowlist": ["git status"]}}, "scribe")
        screen.shot("2-rules")


def recalls(screen):
    """Looks at what an agent has written down, and has it forget."""
    notes = HOME / "profiles" / "scribe" / "memories"
    with screen.khorne():
        at_setup(screen, "scribe", "memory")
        screen.sees("the map, three switches and what it knows", slats=13)
        screen.shot("1-memory")
        screen.press("do:memory:memory/0")
        screen.sees("the file itself", beside=lambda b: b.endswith("/MEMORY.md"))
        screen.key("Escape")
        screen.press("do:memory:user/1")
        screen.press("sure")
        until("it has forgotten", lambda: not (notes / "USER.md").exists())
        screen.sees("and the page knows", slats=10, seconds=10)
        assert (notes / "MEMORY.md").exists()


def recruits(screen):
    """Makes a new agent, gives it another name, and lets it go."""
    profiles = lambda: {p["name"]: p for p in asks("/api/profiles")["profiles"]}
    with screen.khorne():
        screen.press("birth")
        screen.sees("a page for a new one", setup="birth")
        screen.press("do:form:agent/0")
        screen.sees("it needs a name", trouble=lambda t: t.startswith("It needs a name"))
        screen.write("Atlas")
        screen.press("field:birth.about")
        screen.write("Plans trips")
        screen.press("field:birth.soul")
        screen.write("You are Atlas.")
        screen.shot("1-birth")
        screen.press("do:form:agent/0")
        until("Hermes has it", lambda: "atlas" in profiles(), 40)
        screen.sees("it is gone to", spot="atlas", home=False, setup="", agents=4, seconds=30)
        assert (HOME / "profiles/atlas/SOUL.md").read_text() == "You are Atlas."
        chat = begun(screen, "hello Atlas", "atlas")
        until("it answers", lambda: busy(chat, "atlas") == "idle", 30)
        screen.shot("2-atlas", 1)
        at_setup(screen, "atlas", "self")
        screen.shot("3-self")
        screen.press("field:form:soul")
        screen.key("Ctrl", "End")
        screen.write(" Be brief.")
        screen.press("do:form:soul/0")
        until("it is told how to be", lambda: (HOME / "profiles/atlas/SOUL.md").read_text() == "You are Atlas. Be brief.")
        screen.press("field:form:name")
        screen.key("Ctrl", "a")
        screen.write("Globe")
        screen.press("do:form:name/0")
        until("it has another name", lambda: "globe" in profiles() and "atlas" not in profiles(), 40)
        screen.sees("and is followed", whose="globe", seconds=40)
        at_setup(screen, "globe", "self")
        for _ in range(8):
            screen.key("PageDown")
        screen.wheel(40)
        screen.press("do:delete/0")
        screen.shot("4-doubt")
        screen.press("sure")
        until("it is gone", lambda: "globe" not in profiles(), 60)
        screen.sees("and the others are there", home=True, agents=3, setup="", seconds=20)


def packs(screen):
    """Puts an agent into a file, brings it along from there under another name, and lets it go."""
    profiles = lambda: {p["name"] for p in asks("/api/profiles")["profiles"]}
    box = HOME.parent / f"pack-{unique()}"
    stubs = box / "bin"
    stubs.mkdir(parents=True)
    (stubs / "zenity").write_text(f"#!/bin/sh\necho {box}/forge.tar.gz\n")
    (stubs / "zenity").chmod(0o755)
    with screen.khorne(PATH=f"{stubs}:{os.environ['PATH']}"):
        at_setup(screen, "forge", "self")
        for _ in range(8): screen.key("PageDown")
        screen.move(900, 700)
        screen.wheel(40)
        screen.shot("1-self", 0.5)
        screen.press("do:pack/0")
        until("it is in a file", lambda: (box / "forge.tar.gz").exists(), 30)
        screen.sees("and khorne says so", toast=lambda t: "forge.tar.gz" in t)
        inside = subprocess.run(["tar", "tzf", str(box / "forge.tar.gz")], capture_output=True, text=True).stdout
        assert "forge/SOUL.md" in inside and "auth.json" not in inside and "/.env\n" not in inside, inside[:2000]
        screen.press("home")
        screen.press("birth")
        screen.sees("a page for a new one", setup="birth")
        screen.shot("2-birth", 0.5)
        screen.press("do:form:agent/2")
        until("Hermes has it", lambda: "forge-2" in profiles(), 40)
        screen.sees("it is gone to", spot="forge-2", home=False, setup="", agents=4, seconds=30)
        screen.shot("3-there", 1)
        at_setup(screen, "forge-2", "self")
        for _ in range(8): screen.key("PageDown")
        screen.move(900, 700)
        screen.wheel(40)
        screen.press("do:delete/0")
        screen.press("sure")
        until("it is gone again", lambda: "forge-2" not in profiles(), 60)
        screen.sees("and the others are there", home=True, agents=3, setup="", seconds=20)
    shutil.rmtree(box)


def composes(screen):
    """Writes with an input method: a message, a search, and in a terminal. Then with a key that puts an accent on the next one."""
    box = HOME.parent
    typed = box / "typed"
    (box / "stubs").mkdir(exist_ok=True)
    shell = box / "stubs" / "listens"
    shell.write_text(f"#!/bin/sh\nexec cat > {typed}\n")
    shell.chmod(0o755)
    with screen.khorne(SHELL=str(shell)):
        screen.press("writer")
        screen.write("nihon")
        screen.sees("it is put together in its place, and is no part of the message yet", composing="にほん", draft="")
        screen.shot("1-composing", 0.2)
        screen.key(" ")
        screen.sees("the space bar makes words of it", composing="", draft="日本")
        screen.write("kana")
        screen.key("Enter")
        screen.sees("Enter takes it, and sends nothing", composing="", draft="日本かな")
        screen.write("ni")
        screen.key("Escape")
        screen.sees("Escape drops it", composing="", draft="日本かな")
        # A click elsewhere: what was seen stays, and is there once.
        screen.write("go")
        screen.sees("it goes on", composing="ご")
        x, y = screen.place("writer")
        screen.click(x - screen.told()["at"]["writer"][2] / 2 + 3, y)
        screen.sees("a click keeps it", composing="", draft="日本かなご")
        time.sleep(0.5)
        assert screen.told()["draft"] == "日本かなご"
        screen.write("ka")
        screen.sees("and it begins anew where that was", composing="か")
        screen.key("Enter")
        screen.sees("there", draft="か日本かなご")
        # While another window has the keys nothing is lost, and nothing comes twice.
        screen.write("na")
        with screen.cover():
            time.sleep(1.2)
            screen.key("Enter")
        screen.sees("back again", draft="かな日本かなご", composing="", seconds=8)
        # The fields of the toolkit, and the terminal.
        screen.press("agent:scribe")
        screen.key("Ctrl", "f")
        screen.write("kana")
        screen.shot("2-search", 0.2)
        screen.key(" ")
        screen.sees("a search has it, too", query="仮名")
        screen.key("Escape")
        screen.key("Ctrl", "e")
        screen.press("side:terminal")
        screen.sees("a terminal is there", keys="Aim.Term")
        time.sleep(0.5)
        screen.write("nihongo")
        screen.shot("3-terminal", 0.2)
        screen.key(" ")
        time.sleep(0.2)
        screen.key("Enter")
        screen.key("Ctrl", "d")
        until("so has the terminal", lambda: typed.exists() and typed.read_text() == "日本語\n", 5)
        # The other keyboard has dead keys. They come from the input method as well.
        screen.press("writer")
        screen.key("Ctrl", "a")
        screen.key("Super", " ")
        time.sleep(0.6)
        screen.write("perch")
        screen.key("dead acute")
        screen.key("e")
        screen.sees("dead keys work as ever", draft="perché", composing="")
        screen.shot("4-accent", 0.2)


def drops(screen):
    """Drags files into the window: into a message, on the first page, into a terminal, and where nothing takes them."""
    box = HOME.parent / "drag"
    box.mkdir(exist_ok=True)
    (box / "my notes.md").write_text("The key is under the third stone.\n")
    (box / "photos").mkdir(exist_ok=True)
    subprocess.run(["magick", "-size", "400x300", "gradient:#b3122e-#ffd7a8", str(box / "a.png")], check=True)
    typed = box / "typed"
    (box / "listens").write_text(f"#!/bin/sh\nexec cat > {typed}\n")
    (box / "listens").chmod(0o755)
    with screen.khorne(SHELL=str(box / "listens")):
        screen.press("agent:default")
        screen.sees("a chat", home=False)
        with screen.files(box / "my notes.md", box / "photos", box / "a.png") as files:
            message = screen.place("writer")
            screen.carry(files, message)
            screen.sees("it says what becomes of them", carried=True, draft="", enclosed=0)
            screen.shot("1-held")
            screen.put()
            named = f'@file:"{box}/my notes.md" @folder:{box}/photos '
            screen.sees("they are with the message", carried=False, draft=named, enclosed=1, notice="", seconds=12)
            screen.shot("2-there")
            # Away again without letting go of them.
            screen.carry(files, message)
            screen.move(4, 4)
            screen.sees("nothing is held anymore", carried=False)
            screen.put()
            screen.sees("and nothing was added", draft=named, enclosed=1)
            screen.press("settings")
            screen.sees("no message here", setup="skills")
            screen.carry(files, screen.place("part:memory"))
            screen.shot("3-nowhere")
            assert not screen.told()["carried"]
            screen.put()
            screen.press("shut")
            screen.sees("it is as it was", setup="", draft=named)
            screen.press("home")
            screen.sees("the first page", home=True)
            screen.carry(files, screen.place("writer"))
            screen.sees("it takes them as well", carried=True)
            screen.shot("4-home")
            screen.put()
            screen.sees("for whoever it is written to", home=True, enclosed=1, draft=lambda d: d.count("@file:") >= 1)
            screen.press("agent:scribe")
            goes_to(screen, "terminal")
            screen.sees("a terminal", keys="Aim.Term")
            time.sleep(0.5)
            before = screen.told()["draft"]
            screen.carry(files, (SIZE[0] - 300, 420))
            screen.shot("5-terminal")
            screen.put()
            # The keys are still with the window the files are from.
            screen.click(SIZE[0] - 300, 420)
            screen.key("Enter")
            screen.key("Ctrl", "d")
            until("the shell has their names", lambda: typed.exists() and typed.read_text() == f"'{box}/my notes.md' {box}/photos {box}/a.png \n", 5)
            assert screen.told()["draft"] == before
        # What was let go is what Hermes gets. There may be something new from it by now, which comes first.
        screen.press("agent:default")
        # The terminal has the keys until the next picture is drawn.
        screen.sees("the keys are with the message again", spot="default", keys="Aim.Writer")
        screen.key("Ctrl", "n")
        screen.sees("the message is still there", spot="default", chat=lambda c: c.endswith("/"), draft=lambda d: "my notes.md" in d)
        screen.press("writer")
        screen.key("End")
        words = f"what is in it {unique()}"
        screen.write(words)
        before = set(chats(""))
        screen.key("Enter")
        # Others may begin a chat at the same time, and Hermes may not have begun with ours yet.
        read = lambda i: [r["text"] for r in gateway("", ("session.transcript", {"session_id": i, "order": "latest", "limit": 50}))[0].get("rows", []) if r.get("role") == "user"]
        chat, said = until("Hermes has read it", lambda: [(i, t) for i in chats("") if i not in before for t in read(i) if words in t], 30)[0]
        until("it is over", lambda: busy(chat) == "idle", 60)
        assert "my notes.md" in said, said


def waits(screen):
    """Says more while the agent works. It waits for its turn, and can be said better, right away, or not at all."""
    with screen.khorne():
        chat = begun(screen, f"tell me a story {unique()}")
        screen.sees("it is telling it", running=True, seconds=15)
        for words in ("and a second one", "and a third one", "and a fourth one"):
            screen.write(words)
            screen.key("Enter")
        screen.sees("what is said meanwhile waits", waits="and a second one | and a third one | and a fourth one", said=lambda n: n == 2)
        pending = lambda: [p["text"] for p in gateway("", ("session.resume", {"session_id": chat, "omit_messages": True}))[0].get("pending", []) if p["status"] == "queued"]
        until("Hermes knows them", lambda: len(pending()) == 3)
        screen.shot("1-waiting", 0.4)
        screen.write("something else")
        screen.press("change:1")
        screen.sees("one is there to be said better", draft="and a third one", detour="reword")
        screen.write(", about boxes")
        screen.shot("2-better", 0.3)
        screen.key("Enter")
        screen.sees("it is, in its place, and nothing is lost", waits="and a second one | and a third one, about boxes | and a fourth one", detour="", draft="something else")
        until("Hermes has it like that", lambda: pending() == ["and a second one", "and a third one, about boxes", "and a fourth one"])
        screen.press("drop:0")
        screen.sees("another one is not said at all", waits="and a third one, about boxes | and a fourth one")
        until("neither is it to Hermes", lambda: pending() == ["and a third one, about boxes", "and a fourth one"])
        # The words that were being written are in the way of the arrow.
        screen.press("writer")
        screen.key("Ctrl", "a")
        screen.key("Backspace")
        screen.key("Up")
        screen.sees("the arrow up takes the last one that waits", draft="and a fourth one", detour="reword")
        screen.key("Escape")
        screen.sees("Escape leaves it as it was", detour="", draft="", waits="and a third one, about boxes | and a fourth one", running=True)
        screen.press("stop")
        screen.sees("whoever stops the agent has them go on waiting", running=False, held=True, waits="and a third one, about boxes | and a fourth one", seconds=8)
        screen.shot("3-held", 0.4)
        screen.press("release")
        screen.sees("until somebody says so", held=False, waits="", seconds=8)
        gateway("", ("session.resume", {"session_id": chat, "omit_messages": True}), ("session.interrupt", {"session_id": chat, "execution_generation": gateway("", ("session.resume", {"session_id": chat, "omit_messages": True}))[0]["execution_generation"]}))


def sends(screen):
    """An agent sends two helpers. They are seen, told something and called back, and what they bring is no message of a person."""
    with screen.khorne():
        word = unique()
        chat = begun(screen, f"send somebody for the boxes {word}")
        screen.sees("both are out", helpers=lambda t: t.count(": out") == 2, seconds=15)
        screen.press("fact:out")
        screen.sees("they are beside the chat", beside="Side.Helpers")
        screen.sees("with what they are doing", helpers=lambda t: "Terminal" in t, seconds=8)
        screen.shot("1-out", 0.4)
        screen.sees("the agent itself is at rest meanwhile", running=False, seconds=10)
        boxes = next(i for i, h in enumerate(screen.told()["helpers"].split("\n")) if "boxes" in h)
        screen.press(f"helper-look:{boxes}")
        screen.sees("one can look over the shoulder of one", beside=lambda b: b.startswith("helper:"), doc=lambda t: "seq 1 12" in t, seconds=8)
        screen.shot("2-over-the-shoulder", 0.4)
        screen.press("back")
        screen.press(f"helper-tell:{boxes}")
        screen.sees("and tell it something", detour="nudge")
        screen.write("only the red ones")
        screen.key("Enter")
        screen.sees("which it gets", detour="", draft="", problem="", notice="")
        screen.key("Ctrl", "0")
        screen.sees("the first page says that they are at work", home=True, at_work=lambda t: screen.look_of_it != "plain" or "helper" in t and word in t, seconds=12)
        screen.shot("3-first-page", 0.4)
        back_to(screen, chat, "work")
        # One that was back before anybody came here again is only in what was brought.
        screen.sees("they are back, and the agent goes on", steps=lambda t: "helpers are back" in t, helpers=lambda t: ": out" not in t, seconds=45)
        until("it is over", lambda: busy(chat) == "idle")
        said = screen.sees("nobody has said what they brought", said=lambda n: n >= 4, title=lambda t: True)
        rows = [r for r in gateway("", ("session.transcript", {"session_id": chat, "order": "latest", "limit": 50}))[0]["rows"] if r["role"] == "user"]
        assert len(rows) >= 2 and "[ASYNC" in str(rows[-1]["text"]), rows
        screen.shot("4-back", 0.6)
        # One of these is back in no time, and the other one is to be called back before it is.
        screen.key("Ctrl", "n")
        screen.write(f"send two for the shelf {unique()}")
        screen.key("Enter")
        screen.sees("two more are out", helpers=lambda t: t.count("\n") == 1 and any("boxes" in h and ": out" in h for h in t.split("\n")), seconds=20)
        screen.key("Ctrl", "h")
        n = next(i for i, h in enumerate(screen.told()["helpers"].split("\n")) if "boxes" in h)
        screen.press(f"helper-stop:{n}")
        screen.sees("one is called back", helpers=lambda t: "called back" in t or "failed" in t or t.count(": out") < 2, seconds=10)
        screen.shot("5-called-back", 0.5)


def tends(screen):
    """An agent leaves a command running. It is seen with what it says, from the first page as well, and can be ended."""
    with screen.khorne():
        word = unique()
        chat = begun(screen, f"watch the cellar {word}")
        screen.sees("a command goes on", commands=lambda t: ": on" in t, seconds=15)
        until("the agent is done", lambda: busy(chat) == "idle")
        screen.key("Ctrl", "h")
        screen.sees("it is beside the chat with what it says", beside="Side.Helpers", commands=lambda t: int(t.rsplit(", ", 1)[1].split()[0]) > 2, seconds=12)
        screen.shot("1-on", 0.4)
        screen.key("Ctrl", "0")
        screen.sees("the first page knows", home=True, behind=lambda t: screen.look_of_it != "plain" or word in t and "1 command running" in t, seconds=12)
        screen.shot("2-first-page", 0.4)
        back_to(screen, chat, "still")
        screen.sees("and leads there", home=False, chat=f"default/{chat}")
        screen.press("end:0")
        screen.sees("it is ended", commands=lambda t: ": on" not in t, seconds=12)
        screen.shot("3-ended", 0.4)


def folder_of(chat, agent=""):
    """Where a chat works, as Hermes has it."""
    return gateway(agent, ("session.resume", {"session_id": chat, "omit_messages": True}))[0]["info"].get("cwd")


def moves(screen):
    """Begins a chat in a folder that is typed in, from an agent and from the first page, and moves one to another folder."""
    for name in ("cellar", "attic"):
        (HOME.parent / "places" / name).mkdir(parents=True, exist_ok=True)
    cellar, attic = str(HOME.parent / "places" / "cellar"), str(HOME.parent / "places" / "attic")
    with screen.khorne():
        # One who has something new shows that first.
        screen.press("agent:scribe")
        screen.key("Ctrl", "n")
        screen.key("Ctrl", "o")
        screen.sees("folders are offered", palette=True, named=lambda t: t.startswith("Where it is by itself"))
        screen.write("~/places/ce")
        screen.sees("one that is typed is completed", named=lambda t: t.startswith("cellar"))
        screen.shot("1-typed", 0.3)
        screen.key("Enter")
        screen.sees("the next chat begins there", palette=False, place=cellar)
        screen.shot("2-chosen", 0.3)
        chat = begun_here(screen, f"hello {unique()}", "scribe")
        until("Hermes has begun it there", lambda: folder_of(chat, "scribe") == cellar)
        screen.sees("and it says so", place=cellar)
        until("it is over", lambda: busy(chat, "scribe") == "idle")
        screen.key("Ctrl", "o")
        screen.write("~/places/at")
        screen.sees("another one", named=lambda t: t.startswith("attic"))
        screen.key("Enter")
        screen.sees("a chat that is there already moves", place=attic, seconds=8)
        until("with Hermes as well", lambda: folder_of(chat, "scribe") == attic)
        screen.key("Ctrl", "0")
        screen.sees("on the first page it is about the next chat", home=True, place="")
        screen.press("place")
        screen.write("attic")
        screen.sees("a folder that was used is known by its name", named=lambda t: t.startswith("attic"))
        screen.key("Enter")
        screen.sees("and one stays there", home=True, place=attic, palette=False)
        other = begun_here(screen, f"hello {unique()}", "scribe")
        until("that one begins there, too", lambda: folder_of(other, "scribe") == attic and other != chat)
        until("it is over as well", lambda: busy(other, "scribe") == "idle")
        # A terminal beside it, and then a chat in another folder. That one gets a terminal of its own, and the keys are for the message.
        goes_to(screen, "terminal")
        screen.sees("a terminal has the keys", beside="Side.Terminal", keys="Aim.Term")
        time.sleep(0.5)
        screen.press("agent:default")
        screen.sees("somewhere else", spot="default", keys="Aim.Writer")
        time.sleep(0.8)
        screen.write("not for a shell")
        screen.sees("what is written there is for the agent", draft="not for a shell", keys="Aim.Writer")


def begun_here(screen, words, agent=""):
    """The same as `begun`, but for a chat that is open already and empty."""
    before = set(chats(agent))
    screen.write(words)
    screen.key("Enter")
    return until(f"'{words}' was begun", lambda: [i for i, c in chats(agent).items() if i not in before and words in (c["preview"] or c["title"])])[0]


def stows(screen):
    """Puts a chat away, thinks better of it, puts it away again, finds it among those, and brings it back."""
    away = lambda: {c["id"] for c in asks("/api/sessions?archived=only&order=recent&limit=100")["sessions"]}
    with screen.khorne():
        words = f"hello {unique()}"
        chat = begun(screen, words)
        until("it is over", lambda: busy(chat) == "idle")
        screen.press("more")
        screen.press("choice:put_it_away")
        screen.sees("it is said that it was put away", toast=lambda t: "put away" in t.lower())
        until("Hermes has put it away", lambda: chat in away())
        screen.shot("1-away", 0.3)
        screen.press("toast-does")
        until("it is brought back at once", lambda: chat not in away())
        screen.press(f"chat:default/{chat}", button=0x111)
        screen.press("choice:put_it_away")
        until("it is away again", lambda: chat in away())
        screen.sees("those have a heading of their own", headings=lambda t: "Put away+" in t, seconds=8)
        # The list glides on for a moment, and nobody clicks at what still moves.
        was = None
        for _ in range(30):
            now = screen.told()["at"].get("fold:put_away")
            if now and now == was:
                break
            was = now
            if not now:
                screen.move(400, 600)
                screen.wheel(12)
            time.sleep(0.2)
        screen.press("fold:put_away")
        screen.sees("it can be opened", headings=lambda t: "Put away" in t.split(" | "))
        # They come last in the list.
        screen.wheel(60)
        screen.press(f"chat:default/{chat}")
        screen.sees("and it is there", chat=f"default/{chat}")
        screen.shot("2-among-those", 0.5)
        screen.press("bring-back")
        until("a button brings it back", lambda: chat not in away())
        # It also comes back by itself when somebody goes on with it.
        screen.press("more")
        screen.press("choice:put_it_away")
        until("away once more", lambda: chat in away())
        screen.key("Ctrl", "k")
        screen.write(words)
        screen.sees("it is found as well", named=lambda t: words in t)
        screen.key("Enter")
        screen.sees("and opened", chat=f"default/{chat}", palette=False)
        screen.write("and on it goes")
        screen.key("Enter")
        until("going on with it brings it back", lambda: chat not in away())


def writes(screen):
    """Saves a chat as a page, as a text and as data."""
    box = HOME.parent / "written"
    stubs = box / "bin"
    stubs.mkdir(parents=True, exist_ok=True)
    # In the place of the dialog of the desktop: it notes what was proposed, and says where.
    (stubs / "zenity").write_text(f"#!/bin/sh\necho \"$@\" > {box}/asked\ncat {box}/where\n")
    (stubs / "zenity").chmod(0o755)
    with screen.khorne(PATH=f"{stubs}:{os.environ['PATH']}"):
        word = unique()
        chat = begun(screen, f"hello {word}")
        until("it is over", lambda: busy(chat) == "idle")
        for form, end, has in (("page", "html", "<html"), ("print", "pdf", ""), ("word", "docx", ""), ("text", "md", "| Service |"), ("data", "json", "\"messages\"")):
            out = box / f"{word}.{end}"
            (box / "where").write_text(f"{out}\n")
            screen.key("Ctrl", "s")
            screen.sees("it is asked as what", doubt=True)
            screen.press(f"as:{form}")
            screen.shot(f"1-{form}", 0.3)
            screen.press("sure")
            if not has:
                until(f"it is there as {end}", lambda: out.exists() and out.stat().st_size > 1000, 60)
                text = subprocess.run(["pdftotext", str(out), "-"] if end == "pdf" else ["unzip", "-p", str(out), "word/document.xml"], capture_output=True, text=True).stdout
                assert "Session ID" not in text and "Nothing else needs a change." in text and f"hello {word}".lower() in text.lower() and "local-" not in text.lower(), text[:900]
                if end == "pdf": shutil.copy(out, OUT / "writes.pdf")
            else:
                text = until(f"it is there as {end}", lambda: out.exists() and out.read_text())
            assert word in text and has.lower() in text.lower(), text[:600]
            assert f"hello {word}.{end}" in (box / "asked").read_text()
            screen.sees("and khorne says so", toast=lambda t: len(t) > 0, doubt=False)


REPORT = """---
title: ignored
---
# The attic, *counted*

It took **two days**. What came of it is in the [list](https://example.org/list), and how it was done in `sort.py`.

## What is there

| What | Boxes | Weight |
|:---|---:|---:|
| Books | 14 | 210.5 kg |
| Winter coats | 3 | 18 kg |

1. First the boxes near the door
   - those with a name
   - those without <one> & "others"
2. Then the rest

> [!WARNING]
> The floor on the left does not hold.

> It was dark, and nobody had been there for years.

![The plan](plan.png)

```python
def heavy(box):
    # More than one person can carry.
    return box.weight > 25  # kg
```

The area is $\\alpha^2 + 1$, and that is ~~all~~ enough. Ça suffit, 漢字 too.
"""


def prints(screen):
    """Hands on a report as a PDF, as a Word document and as a page of the web."""
    from PIL import Image
    box = HOME.parent / f"print-{unique()}"
    stubs = box / "bin"
    stubs.mkdir(parents=True)
    (stubs / "zenity").write_text(f"#!/bin/sh\necho \"$@\" > {box}/asked\ncat {box}/where\n")
    (stubs / "zenity").chmod(0o755)
    (box / "report.md").write_text(REPORT)
    Image.new("RGB", (900, 420), (196, 18, 43)).save(box / "plan.png")
    with screen.khorne(PATH=f"{stubs}:{os.environ['PATH']}"):
        name = unique()
        made = gateway("", ("session.create", {"request_id": unique(), "source": "gui", "cwd": str(box), "cwd_explicit": True}))[0]["session_id"]
        gateway("", ("session.resume", {"session_id": made, "omit_messages": True}), ("prompt.submit", {"session_id": made, "submission_id": unique(), "text": f"hello from the attic {name}", "surface": "desktop"}))
        until("it is over", lambda: busy(made) == "idle")
        goes_to(screen, name)
        screen.key("Ctrl", "d")
        screen.press("side:files")
        screen.press("leaf:report.md")
        screen.sees("the report is beside the chat", beside=str(box / "report.md"))
        for n, (end, choice) in enumerate((("pdf", "as_a_pdf"), ("docx", "as_a_word_document"), ("html", "as_a_web_page"))):
            out = box / f"out.{end}"
            (box / "where").write_text(f"{out}\n")
            screen.press("hand")
            screen.sees("it asks as what", menu=True)
            if n == 0: screen.shot("1-hand", 0.4)
            screen.press(f"choice:{choice}")
            until(f"it is there as {end}", lambda: out.exists() and out.stat().st_size > 1000, 60)
            assert f"report.{end}" in (box / "asked").read_text(), (box / "asked").read_text()
            screen.sees("and khorne says so", toast=lambda t: f"out.{end}" in t and "Saved" in t, seconds=10)
        text = subprocess.run(["pdftotext", "-layout", str(box / "out.pdf"), "-"], capture_output=True, text=True).stdout
        for has in ("THE ATTIC, COUNTED", "Winter coats", "210.5 kg", "those without <one> & \"others\"", "return box.weight > 25", "1/1", "漢字", "α² + 1"):
            assert has in text, (has, text)
        assert "ignored" not in text and "[!WARNING]" not in text, text
        words = subprocess.run(["unzip", "-p", str(box / "out.docx"), "word/document.xml"], capture_output=True, text=True).stdout
        assert "Winter coats" in words and "<w:tbl>" in words and "Heading1" in words and "&lt;one&gt;" in words and "ignored" not in words, words[:3000]
        page = (box / "out.html").read_text()
        assert "data:image/png;base64," in page and "file://" not in page and "font/ttf" in page
        shutil.copy(box / "out.pdf", OUT / "prints.pdf")
        shutil.copy(box / "out.docx", OUT / "prints.docx")
        shutil.copy(box / "out.html", OUT / "prints.html")
    shutil.rmtree(box)


AFAR = {
    "arabic": """# تقرير عن النسخ الاحتياطي

قرأ النسخ الاحتياطي الليلي **1.3 مليون صورة مصغّرة** يكتبها خادم الصور منذ الخميس، وفي المجلد `/srv/photos` منها 48 210 ملفًا (212 GB).

## ما الذي تغيّر

- أُضيف المجلد إلى قائمة ما يُستثنى.
- يعمل على Docker (الإصدار 27.1).

> لا حدّ لوقت النسخ حتى الآن.

| الليلة | الملفات | المدة |
|---|---:|---:|
| قبل ذلك | 48 210 | 20 دقيقة |
| أمس | 1 349 656 | 3 ساعات |

```sh
echo /srv/thumbnails >> exclude.txt
```

This paragraph was written in English, and it is long enough to be one of its own in the middle of the page.
""",
    "chinese": """# 备份报告

每晚的备份读取了**一百三十万张缩略图**，这些图片是相册服务器从星期四开始写入的。文件夹是 `/srv/photos`，共 48 210 个文件。

## 改动了什么

1. 这个文件夹已加入排除列表。
2. 上一个快照中释放了 88 GB。

> 备份还没有时间限制。

| 夜晚 | 文件 | 用时 |
|---|---:|---:|
| 之前 | 48 210 | 20 分钟 |
| 昨晚 | 1 349 656 | 3 小时 51 分 |
""",
    "russian": """# Отчёт о резервной копии

Ночная копия прочитала **1,3 миллиона миниатюр**, которые сервер фотографий пишет с четверга. *Их можно сделать снова в любой момент.*

## Что изменилось

- Папка `/srv/thumbnails` в списке исключений.
- Освободилось 88 GB.

| Ночь | Файлы | Время |
|---|---:|---:|
| Раньше | 48 210 | 20 мин |
| Вчера | 1 349 656 | 3 ч 51 |
""",
}


def sends_afar(screen):
    """Hands on reports that are written in other letters, one of them from right to left."""
    box = HOME.parent / f"afar-{unique()}"
    stubs = box / "bin"
    stubs.mkdir(parents=True)
    (stubs / "zenity").write_text(f"#!/bin/sh\ncat {box}/where\n")
    (stubs / "zenity").chmod(0o755)
    for name, text in AFAR.items():
        (box / f"{name}.md").write_text(text)
    with screen.khorne(PATH=f"{stubs}:{os.environ['PATH']}"):
        name = unique()
        made = gateway("", ("session.create", {"request_id": unique(), "source": "gui", "cwd": str(box), "cwd_explicit": True}))[0]["session_id"]
        gateway("", ("session.resume", {"session_id": made, "omit_messages": True}), ("prompt.submit", {"session_id": made, "submission_id": unique(), "text": f"hello from afar {name}", "surface": "desktop"}))
        until("it is over", lambda: busy(made) == "idle")
        goes_to(screen, name)
        screen.key("Ctrl", "d")
        screen.press("side:files")
        for which in AFAR:
            screen.press(f"leaf:{which}.md")
            screen.sees(f"the {which} one is beside the chat", beside=str(box / f"{which}.md"))
            screen.shot(f"1-{which}", 0.5)
            for end, choice in (("pdf", "as_a_pdf"), ("docx", "as_a_word_document")):
                out = box / f"{which}.{end}"
                (box / "where").write_text(f"{out}\n")
                screen.press("hand")
                screen.sees("it asks as what", menu=True)
                screen.press(f"choice:{choice}")
                until(f"it is there as {end}", lambda: out.exists() and out.stat().st_size > 1000, 60)
                screen.sees("and khorne says so", toast=lambda t: f"{which}.{end}" in t and "Saved" in t, seconds=10)
                shutil.copy(out, OUT / f"sends_afar-{which}.{end}")
            screen.key("Escape")
            screen.sees("back among the files", beside="Side.Files")
        words = {which: subprocess.run(["unzip", "-p", str(box / f"{which}.docx"), "word/document.xml", "word/styles.xml"], capture_output=True, text=True).stdout for which in AFAR}
        assert "<w:bidi" in words["arabic"] and "<w:bidi " not in words["russian"], words["arabic"][:2000]
        assert "Microsoft YaHei" in words["chinese"] and "Yu Gothic" in words["russian"]
        fonts = {which: subprocess.run(["pdffonts", str(box / f"{which}.pdf")], capture_output=True, text=True).stdout for which in AFAR}
        assert "Lalezar" in fonts["arabic"] or "Arabic" in fonts["arabic"], fonts["arabic"]
        assert "CJK" in fonts["chinese"], fonts["chinese"]
    shutil.rmtree(box)


def repeats(screen):
    """Takes out with the arrows what was said before, in this chat and in others."""
    with screen.khorne():
        first, second, last = (f"{w} {unique()}" for w in ("hello once", "hello twice", "hello again"))
        for words in (first, second):
            chat = begun(screen, words)
            until("it is over", lambda: busy(chat) == "idle")
        screen.write(last)
        screen.key("Enter")
        screen.sees("another one is said", said=lambda n: n >= 3)
        until("it is over", lambda: busy(chat) == "idle")
        for want, n in ((last, 0), (second, 1), (first, 2)):
            screen.key("Up")
            screen.sees(f"{n + 1} back", draft=want, recalled=n)
        screen.shot("1-back", 0.3)
        screen.key("Down")
        screen.sees("and forth", draft=second, recalled=1)
        screen.key("Down")
        screen.key("Down")
        screen.sees("to an empty message", draft="", recalled="")
        screen.key("Up")
        screen.write("!")
        screen.sees("what was changed is a message of its own", draft=f"{last}!", recalled="")
        screen.key("Enter")
        until("it is said", lambda: f"{last}!" in str(gateway("", ("session.transcript", {"session_id": chat, "order": "latest", "limit": 20}))[0]))
        listed = gateway("", ("prompt.history.list", {}))[0]["entries"]
        # Others may have said something meanwhile.
        at = [listed.index(words) for words in (f"{last}!", last, second, first)]
        assert at == sorted(at), listed[:9]


def undoes(screen):
    """Takes back what an agent has changed: the files of one message, and then what was said as well."""
    name = f"undo-{unique()}"
    work = HOME.parent.parent / os.environ.get("KHORNE_BOX", "sandbox") / "work" / name
    work.mkdir(parents=True)
    old = "Everything is as it was.\n"
    both = (work / "notes.txt", work / "list.txt")
    for f in both:
        f.write_text(old)
    are_old = lambda: all(f.read_text() == old for f in both)
    are_new = lambda: all(f.read_text() != old for f in both)
    asks("/api/config?profile=forge", "PUT", {"config": {"checkpoints": {"enabled": False}}}, "forge")
    with screen.khorne():
        # One who has something new shows that first.
        screen.press("agent:forge")
        screen.key("Ctrl", "n")
        screen.key("Ctrl", "o")
        screen.write(str(work))
        screen.key("Enter")
        screen.sees("the chat begins in the folder", place=str(work))
        plain = begun_here(screen, f"mend the notes in {name}", "forge")
        until("it is done", lambda: busy(plain, "forge") == "idle" and (work / "how.md").exists(), 30)
        screen.key("Ctrl", "e")
        screen.sees("as long as Hermes keeps no copies it says so", beside="Side.Changes", copies=lambda t: "off" in t.split(" "), seconds=10)
        screen.shot("1-no-copies", 0.4)
        screen.press("keep-copies")
        until("it is told to keep some", lambda: "enabled: true" in (HOME / "profiles" / "forge" / "config.yaml").read_text().split("checkpoints:")[-1][:80])
        (work / "how.md").unlink()
        for f in both:
            f.write_text(old)
        # The next chat begins where this one is not anymore.
        screen.key("Ctrl", "n")
        screen.key("Ctrl", "o")
        screen.write(str(work))
        screen.key("Enter")
        screen.sees("the next chat begins there as well", place=str(work))
        chat = begun_here(screen, f"mend them again in {name}", "forge")
        until("that is done", lambda: busy(chat, "forge") == "idle" and (work / "how.md").exists(), 30)
        assert are_new()
        screen.sees("there is a copy from before", copies="yes", turns=lambda t: all(n in t for n in ("notes.txt", "list.txt", "how.md")), seconds=10)
        screen.shot("2-copy", 0.4)
        # One file of them can go back alone. What was said since has nothing to do with that.
        ours = (work / "notes.txt").read_text()
        screen.press("back:notes.txt")
        screen.sees("it is asked about that one", doubt=True)
        time.sleep(0.4)
        screen.sees("and nothing else is offered", at=lambda at: "sure" in at and "sure-and-said" not in at)
        screen.shot("3-one", 0.2)
        screen.press("sure")
        until("that one is as it was", lambda: (work / "notes.txt").read_text() == old)
        assert (work / "how.md").exists() and (work / "list.txt").read_text() != old
        screen.sees("and it can come back", copies=lambda t: "undone" in t, notice="", seconds=8)
        screen.press("undone")
        screen.press("sure")
        until("it does", lambda: (work / "notes.txt").read_text() == ours)
        screen.sees("the message still has its way back", at=lambda at: "take-back:0" in at, notice="", seconds=8)
        screen.press("take-back:0")
        screen.sees("it is asked first", doubt=True)
        screen.shot("3-asked", 0.4)
        # Hermes turns away whoever comes to its copies while somebody else is there.
        with open(HOME / "profiles" / "forge" / ".checkpoints.lock") as there:
            fcntl.flock(there, fcntl.LOCK_EX)
            screen.press("sure")
            screen.sees("it is on its way", going_back=True, doubt=False)
            time.sleep(1.2)
            screen.sees("and waits until the other is done", going_back=True, notice="")
            screen.shot("3-waits", 0)
            assert are_new()
        until("the files are as they were", are_old)
        until("what was new is gone", lambda: not (work / "how.md").exists())
        assert list((HOME.parent / ".local/share/Trash/files").glob("how*")), "it is not in the trash"
        screen.sees("that can be taken back as well", copies=lambda t: "undone" in t, notice="", seconds=8)
        screen.press("undone")
        screen.press("sure")
        until("and all of it is there again", lambda: are_new() and (work / "how.md").exists())
        # Something else is said, and then all of it goes.
        screen.write("hello there")
        screen.key("Enter")
        screen.sees("something else is said", said=lambda n: n > 2, running=True)
        until("it is over", lambda: busy(chat, "forge") == "idle")
        screen.sees("and khorne knows", running=False)
        screen.press("take-back:0")
        screen.press("sure-and-said")
        until("the files are as they were once more", lambda: are_old() and not (work / "how.md").exists())
        users = lambda: [r["text"] for r in gateway("forge", ("session.transcript", {"session_id": chat, "order": "latest", "limit": 50}))[0]["rows"] if r["role"] == "user"]
        until("what was said since is forgotten, all of it", lambda: users() == [])
        screen.sees("and is there to be said better", draft=lambda d: d.startswith("mend them again"), notice="", seconds=8)
        screen.shot("4-all-of-it", 0.5)


def sorts(screen):
    """Makes a project of a folder, looks at nothing else, begins a chat in it, changes it, and forgets it."""
    word = unique()
    site, more = HOME.parent / "places" / f"site-{word}", HOME.parent / "places" / f"more-{word}"
    for f in (site, more):
        f.mkdir(parents=True)
    box = HOME.parent / f"sorted-{word}"
    stubs = box / "bin"
    stubs.mkdir(parents=True, exist_ok=True)
    (stubs / "zenity").write_text(f"#!/bin/sh\necho {more}\n")
    (stubs / "zenity").chmod(0o755)
    listed = lambda agent="": {p["name"]: p for p in gateway(agent, ("projects.list", {}))[0]["projects"]}
    with screen.khorne(PATH=f"{stubs}:{os.environ['PATH']}"):
        # One who has something new shows that first.
        screen.press("agent:scribe")
        screen.key("Ctrl", "n")
        screen.key("Ctrl", "o")
        screen.write(str(site))
        screen.key("Enter")
        screen.sees("a chat in a folder", place=str(site))
        chat = begun_here(screen, f"hello {word}", "scribe")
        until("it is over", lambda: busy(chat, "scribe") == "idle")
        screen.press("projects")
        screen.write(f"site-{word}")
        screen.sees("a folder that was used can become one", named=lambda t: f"site-{word}" in t)
        screen.press(f"entry:site-{word}")
        screen.sees("its page is open", plan=lambda t: str(site) in t and "scribe" in t)
        screen.press("field:plan")
        screen.key("Ctrl", "a")
        screen.write(f"The site {word}")
        screen.press("plan:default")
        screen.press("plan:add")
        screen.sees("with a name, two folders, and two who know of it", plan=f"The site {word}: {site} {more} (scribe default)")
        screen.shot("1-page", 0.4)
        screen.press("plan:keep")
        screen.sees("it is looked at as soon as it is there", lens=f"The site {word}", home=True, plan="", seconds=8)
        assert [f["path"] for f in listed("scribe")[f"The site {word}"]["folders"]] == [str(site), str(more)]
        quiet = screen.look_of_it == "plain"
        screen.sees("the first page is about nothing else", brief=lambda t: not quiet or t.startswith(f"The site {word} | "), place=str(site))
        screen.shot("2-first-page", 0.5)
        # Posters have no room for its folders. There is a list of them anywhere.
        if quiet:
            screen.press("into:1")
        else:
            screen.press("place")
            screen.write(f"more-{word}")
            screen.sees("its other folder is offered", named=lambda t: f"more-{word}" in t)
            screen.key("Enter")
        screen.sees("a chat can begin in its other folder", place=str(more), home=True)
        other = begun_here(screen, f"hello from more {word}", "scribe" if screen.told()["to"] == "scribe" else "")
        who = screen.told()["spot"]
        until("it does", lambda: folder_of(other, "" if who == "default" else who) == str(more))
        screen.press("agent:scribe")
        screen.sees("the list has what belongs to it, and nothing else", chats=lambda n: 1 <= n <= 2, lens=f"The site {word}")
        screen.shot("3-list", 0.4)
        # It is remembered.
    with screen.khorne(remember=True):
        screen.sees("the next time it is still looked at", lens=f"The site {word}", seconds=10)
        screen.press("unlens")
        screen.sees("a cross leads back to everything", lens="")
        screen.key("Ctrl", "p")
        screen.write(f"site {word}")
        screen.key("Enter")
        screen.sees("and a key to it again", lens=f"The site {word}", home=True)
        def change():
            if quiet:
                return screen.press("change-project")
            screen.key("Ctrl", "k")
            screen.write(f"change the site {word}")
            screen.sees("it is changed from there", named=lambda t: t.startswith("Change The site"))
            screen.key("Enter")
        change()
        screen.press("plan:drop:1")
        screen.press("plan:forge")
        screen.press("plan:keep")
        until("one folder less, and one more who knows of it", lambda: [f["path"] for f in listed("forge").get(f"The site {word}", {"folders": []})["folders"]] == [str(site)])
        # What is below its folders moves up when there is one less.
        screen.sees("its first page has followed", at=lambda at: not quiet or "into:1" not in at)
        change()
        screen.press("plan:forget")
        until("it is forgotten", lambda: f"The site {word}" not in listed("scribe"))
        screen.sees("and nothing is looked at anymore", lens="", projects=lambda t: word not in t, seconds=8)
        assert site.exists() and chat in chats("scribe"), "the folder or the chat went with it"


def keeps(screen):
    """Keeps a password for an agent to fill in, changes it, and throws it away. Nobody gets to read it."""
    kept = lambda: {i["label"]: i for i in gateway("scribe", ("vault.list", {}))[0]["items"]}
    with screen.khorne():
        at_setup(screen, "scribe", "passwords")
        name = f"Library {unique()}"
        screen.press("add")
        screen.sees("there is a form", says=says("Where", "The password"))
        for key, text in (("site", "library.example"), ("name", name), ("identifier", "me@example.org")):
            screen.press(f"field:login.{key}")
            screen.write(text)
        screen.press("do:form:login/0")
        screen.sees("without a password it says what is missing", trouble=lambda t: "The password" in t)
        screen.press("field:login.password")
        screen.write("s3cret-word")
        screen.shot("1-form", 0.4)
        screen.press("do:form:login/0")
        item = until("Hermes keeps it", lambda: kept().get(name))
        assert item["origin"] == "https://library.example" and "s3cret-word" not in json.dumps(item), item
        screen.sees("it is on the page, without what is secret of it", says=lambda t: name in t and "library.example" in t and "s3cret" not in t, asked=0, seconds=8)
        assert "s3cret" not in screen.tell_file.read_text()
        screen.shot("2-kept", 0.4)
        screen.press(f"do:login:{item['id']}/0")
        screen.press("field:login.name")
        screen.key("Ctrl", "a")
        screen.write(f"Old {name}")
        screen.press("do:form:login/0")
        until("it is called something else", lambda: f"Old {name}" in kept())
        screen.sees("here as well", says=lambda t: f"Old {name}" in t, asked=0, seconds=8)
        screen.press(f"do:login:{item['id']}/1")
        screen.sees("it is asked before it is thrown away", doubt=True)
        screen.press("sure")
        until("it is gone", lambda: f"Old {name}" not in kept())


def spares(screen):
    """Says who steps in when a model cannot be reached, and in which order, and who does the small jobs."""
    config = HOME / "profiles" / "scribe" / "config.yaml"
    was = config.read_text()

    def as_it_was():
        config.write_text(was)
    screen.after = as_it_was
    import yaml
    read = lambda: yaml.safe_load(config.read_text())
    with screen.khorne():
        at_setup(screen, "scribe", "models")
        screen.sees("nobody steps in", says=says("When that cannot be reached", "Small jobs"), seconds=15)
        screen.press("do:rule:fallback_providers/0")
        screen.sees("a model can be chosen", palette=True, finds=lambda n: n > 0)
        first = screen.told()["named"].split(" | ")[0]
        screen.key("Enter")
        until("Hermes has it", lambda: [f["model"] for f in read().get("fallback_providers") or []] == [first])
        screen.sees("it is on the page", says=lambda t: f"row: {first}" in t, asked=0, seconds=8)
        screen.shot("1-one", 0.4)
        screen.press("do:spare:0/0")
        until("and is taken out again", lambda: not read().get("fallback_providers"))
        job = next(n for n in screen.those("do:job:") if n.endswith("/0"))
        screen.press(job)
        screen.sees("a small job can be somebody else's", palette=True, finds=lambda n: n > 0)
        screen.key("Enter")
        which = job.split(":")[2].split("/")[0]
        until("Hermes knows", lambda: ((read().get("auxiliary") or {}).get(which) or {}).get("model"))
        screen.sees("the page as well", says=lambda t: "As before" in t or first in t, asked=0, seconds=8)
        screen.shot("2-job", 0.4)


def misses(screen):
    """Finds what routines have brought while khorne was closed. What somebody typed elsewhere was seen where it was typed."""
    (memory := OUT / f"{screen.name}.state" / "khorne").mkdir(parents=True, exist_ok=True)
    (memory / "window.json").write_text(json.dumps({"look": screen.look_of_it, "left": int(time.time()) - 1}))
    name, typed = f"Cellar {unique()}", f"peace {unique()}"
    made = gateway("scribe", ("session.create", {"request_id": unique(), "source": "gui"}))[0]["session_id"]
    gateway("scribe", ("session.resume", {"session_id": made, "omit_messages": True}), ("prompt.submit", {"session_id": made, "submission_id": unique(), "text": typed, "surface": "desktop"}))
    runs(name, "peace")
    until("the other is done as well", lambda: busy(made, "scribe") == "idle")
    with screen.khorne(remember=True):
        screen.sees("what the routine has brought is new", home=True, news=lambda t: "scribe" in t, came=lambda t: screen.look_of_it != "plain" or any(name in x and "The log grew" in x for x in t.split("\n")), seconds=10)
        screen.shot("1-new", 0.6)
        assert typed not in screen.told()["came"]


def shines(screen):
    """Makes khorne light, and finds it like that the next time."""
    with screen.khorne():
        screen.key("Ctrl", ",")
        screen.press("part:look")
        dark = sum(screen.pixel(520, 800))
        screen.press("bright:light")
        screen.sees("it is light", look=lambda l: l == "Look.Sun")
        screen.shot("1-light", 0.8)
        assert sum(screen.pixel(520, 800)) > 600 > 200 > dark, (dark, screen.pixel(520, 800))
        screen.key("Ctrl", "0")
        screen.shot("2-first-page", 0.8)
        screen.press("agent:default")
        screen.key("Ctrl", "e")
        screen.press("side:terminal")
        screen.sees("a terminal", beside="Side.Terminal", keys="Aim.Term")
        screen.shot("3-terminal", 1.2)
    with screen.khorne(remember=True, by_day=True):
        screen.sees("it still is", look=lambda l: l == "Look.Sun")
        screen.key("Ctrl", ",")
        screen.press("bright:dark")
        screen.sees("and can be dark again", look=lambda l: l == "Look.Loud")


def translates(screen):
    """Opens khorne on a computer that speaks Italian, and has it speak other languages."""
    with screen.khorne(LC_ALL="it_IT.UTF-8"):
        screen.sees("it speaks Italian, and says why", language="it", toast=lambda t: "language of your computer" in t)
        screen.shot("1-greeted", 0.4)
        screen.press("toast-does")
        screen.sees("it speaks English again", language="en", toast="")
        screen.key("Ctrl", ",")
        screen.press("part:look")
        screen.press("speak:de")
        screen.sees("it speaks German", language="de")
        screen.shot("2-german", 0.8)
        # Its settings are found in the language they are read in, and in English.
        for word in ("stimme", "voice"):
            screen.press("finder")
            screen.key("Ctrl", "a")
            screen.write(word)
            screen.sees(f"“{word}” finds the voice", sought=lambda s: s.startswith("Voice"))
        screen.key("Escape")
        screen.key("Ctrl", "0")
        screen.shot("3-first-page", 0.8)
        screen.press("agent:default")
        screen.key("Ctrl", "n")
        screen.write("Say hello")
        screen.key("Enter")
        screen.sees("an agent answers as before", running=False, said=lambda n: n > 1, seconds=20)
        screen.shot("4-chat", 0.6)
    with screen.khorne(remember=True, LC_ALL="it_IT.UTF-8"):
        screen.sees("it still speaks German, and does not greet again", language="de", toast="")
        screen.key("Ctrl", ",")
        screen.press("part:look")
        screen.press("speak:like")
        screen.sees("it speaks like the computer", language="it")
        screen.shot("5-italian", 0.8)


def weighs(screen):
    """Looks what fills the memory of a chat, and has it summarized from there."""
    with screen.khorne():
        chat = begun(screen, f"weigh {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        screen.sees("how full it is stands there", running=False, at=lambda at: "fact:memory" in at, seconds=10)
        screen.press("fact:memory")
        screen.sees("what fills it is counted", menu=True, fills=lambda t: "tool_definitions" in t and "system_prompt" in t and " of " in t, seconds=15)
        screen.shot("1-filled", 0.6)
        screen.key("Escape")
        screen.sees("it is shut with a key", menu=False)
        screen.press("fact:memory")
        screen.press("smaller")
        screen.sees("it is summarized from there", menu=False)


def recollects(screen):
    """Looks at what a file was before, compares it, brings it back, and asks about two of its lines."""
    name = f"then-{unique()}"
    work = HOME.parent.parent / os.environ.get("KHORNE_BOX", "sandbox") / "work" / name
    work.mkdir(parents=True)
    old = "The first line.\nEverything is as it was.\nThe last line.\n"
    for f in ("notes.txt", "list.txt"):
        (work / f).write_text(old)
    asks("/api/config?profile=scribe", "PUT", {"config": {"checkpoints": {"enabled": True}}}, "scribe")
    with screen.khorne():
        screen.press("agent:scribe")
        screen.key("Ctrl", "n")
        screen.key("Ctrl", "o")
        screen.write(str(work))
        screen.key("Enter")
        screen.sees("the chat begins in the folder", place=str(work))
        chat = begun_here(screen, f"mend the notes in {name}", "scribe")
        until("it is done", lambda: busy(chat, "scribe") == "idle" and (work / "how.md").exists(), 30)
        ours = (work / "notes.txt").read_text()
        assert ours != old
        screen.key("Ctrl", "e")
        screen.sees("what it has changed stands there", beside="Side.Changes", turns=lambda t: "notes.txt" in t, seconds=10)
        screen.press("wrote:notes.txt")
        screen.sees("the file is opened", beside=lambda b: b.endswith("notes.txt"), at=lambda at: "then" in at)
        screen.over("then")
        screen.press("then")
        screen.sees("there is one from before", menu=True, thens=lambda t: t.startswith("1 "), seconds=15)
        screen.shot("1-versions", 0.5)
        screen.press("menu:0")
        screen.sees("it is compared", thens=lambda t: "Everything is as it was." in t and "+Everything is as it is now." in t and "-Everything is as it was." in t, at=lambda at: "revive" in at, seconds=15)
        screen.shot("2-since", 0.5)
        screen.press("since:1")
        screen.shot("3-whole", 0.5)
        screen.press("now")
        screen.sees("one goes back to what it is", at=lambda at: "then" in at and "revive" not in at)
        screen.press("then")
        screen.sees("it is asked again", menu=True, thens=lambda t: t.startswith("1 "))
        screen.press("menu:0")
        screen.sees("and it is there again", at=lambda at: "revive" in at, seconds=15)
        screen.press("revive")
        screen.sees("it is asked first", doubt=True)
        screen.shot("4-asked", 0.4)
        # Somebody has written in it meanwhile. That is not thrown away.
        (work / "notes.txt").write_text(ours + "Somebody else was here.\n")
        screen.press("sure")
        screen.sees("what somebody else has written stays", notice=lambda n: "stays as it is" in n, seconds=20)
        assert "Somebody else" in (work / "notes.txt").read_text()
        screen.shot("5-refused", 0.4)
        screen.sees("it is compared anew", thens=lambda t: "+Somebody else was here." in t, seconds=15)
        screen.press("revive")
        screen.press("sure")
        until("it is as it was", lambda: (work / "notes.txt").read_text() == old, 20)
        screen.sees("and that is shown", at=lambda at: "revive" not in at and "then" in at, doc=lambda d: "as it was" in d, seconds=10)
        # What it was before that is kept as well.
        screen.press("then")
        screen.sees("there are more of them now", menu=True, thens=lambda t: int(t.split(" ")[0]) >= 2, seconds=15)
        screen.shot("6-more", 0.5)
        screen.key("Escape")
        screen.sees("the menu is shut", menu=False)
        # Two lines of it.
        assert screen.told()["beside"].endswith("notes.txt")
        if "differs:1" in screen.told()["at"]:
            screen.press("differs:1")
        time.sleep(0.5)
        at = screen.told()["at"]
        first = at["line:0"]
        x, y = screen.corner[0] + first[0] - first[2] / 2, screen.corner[1] + first[1]
        screen.drag(x + 60, y, x + 130, y + first[3])
        screen.sees("what can be done with it is there", at=lambda at: "ask-marked" in at)
        screen.shot("7-marked", 0.5)
        screen.press("ask-marked")
        screen.sees("the lines are in the message", draft=lambda d: d.strip().endswith("notes.txt:1-2"))
        screen.write("what is this?")
        screen.key("Enter")
        said = lambda: next((str(m) for m in reversed(said_in(chat, "scribe")) if "notes.txt:1-2" in str(m)), "")
        until("Hermes reads these two and no other", lambda: "The first line." in said() and "as it was" in said() and "The last line." not in said(), 15)


def trails(screen):
    """Goes from one of their own messages to the next in a long chat, with the keys and with the marks at its edge."""
    with screen.khorne():
        chat = begun(screen, f"hello {unique()}")
        for n in range(4):
            until("it is over", lambda: busy(chat) == "idle")
            screen.sees("the answer is there", running=False)
            screen.write(f"and number {n}")
            screen.key("Enter")
            screen.sees(f"number {n} is said", mine=n + 2)
        until("it is over", lambda: busy(chat) == "idle")
        screen.sees("one is at the last one", running=False, at_mine=4, at=lambda at: "trail" in at)
        screen.key("Ctrl", "Shift", "Up")
        screen.sees("a key goes back to it", at_mine=lambda n: n in (3, 4))
        for n in range(6):
            screen.key("Ctrl", "Shift", "Up")
        screen.sees("and on to the first one", at_mine=0)
        screen.shot("1-first", 0.8)
        screen.key("Ctrl", "Shift", "Down")
        screen.sees("and forward again", at_mine=1)
        screen.over("trail")
        screen.sees("all of them come out at the edge", trail=lambda t: t != "", at=lambda at: "mine:3" in at)
        screen.shot("2-trail", 0.5)
        screen.press("mine:3")
        screen.sees("a click goes there", at_mine=3, trail="")
        screen.move(700, 400)
        screen.over("trail")
        screen.sees("they come out once more", trail=lambda t: t != "")
        screen.move(700, 400)
        screen.sees("and go in when the pointer leaves", trail="")
        for n in range(3):
            screen.key("Ctrl", "Shift", "Down")
        screen.sees("after the last one comes the end", at_mine=4)


def ponders(screen):
    """Sees what an agent thinks while it does, and has it stand there afterwards as well."""
    with screen.khorne():
        words = f"ponder about {unique()}"
        begun(screen, words)
        screen.sees("it thinks", running=True, thought=lambda t: "runs by night" in t, seconds=15)
        screen.shot("1-thinks", 0.3)
        screen.sees("it is done", running=False, seconds=20)
        screen.shot("2-folded", 0.4)
        screen.key("Ctrl", ",")
        screen.press("part:look")
        brings(screen, "thoughts")
        screen.press("thoughts")
        screen.sees("its thoughts stay where they are", thoughts=True)
        screen.shot("3-setting", 0.4)
        screen.key("Escape")
        screen.sees("back in the chat", settings=False)
        screen.shot("4-stands", 0.5)
    with screen.khorne(remember=True):
        assert json.loads((OUT / f"{screen.name}.state" / "khorne" / "window.json").read_text())["thoughts"]


def veils(screen):
    """Puts an agent out of sight, thinks better of it, does it again, finds it in the settings, and has it back."""
    with screen.khorne():
        screen.sees("all of them are there", seen_agents=3, seconds=15)
        screen.press("agent:scribe", button=0x111)
        screen.press("choice:put_it_out_of_sight")
        screen.sees("it is gone", seen_agents=2, at=lambda at: "agent:scribe" not in at, toast=lambda t: "out of sight" in t)
        screen.shot("1-gone", 0.5)
        screen.press("toast-does")
        screen.sees("and comes back at once", seen_agents=3, at=lambda at: "agent:scribe" in at)
        screen.press("agent:scribe", button=0x111)
        screen.press("choice:put_it_out_of_sight")
        screen.sees("it is gone again", seen_agents=2)
        until("and that is written down", lambda: "scribe" in json.loads((OUT / f"{screen.name}.state" / "khorne" / "window.json").read_text())["hidden"])
    with screen.khorne(remember=True):
        screen.sees("and stays so", seen_agents=2, agents=3, seconds=15)
        # It can still be asked for something.
        goes_to(screen, "New chat with Scribe")
        screen.sees("one can write to it", spot="scribe")
        at_setup(screen, "scribe", "self")
        brings(screen, "flip:veil")
        screen.shot("2-switch", 0.5)
        screen.press("flip:veil")
        screen.sees("it is seen again", seen_agents=3)
        screen.key("Escape")
        screen.sees("where it was", at=lambda at: "agent:scribe" in at, settings=False)


def adjusts(screen):
    """Asks for a setting, and changes it right there in the answer."""
    value = lambda: asks("/api/config?profile=forge", agent="forge")["terminal"]["timeout"]
    with screen.khorne():
        screen.press("agent:forge")
        begun(screen, f"the setting terminal.timeout {unique()}", "forge")
        screen.sees("it stands in the answer", running=False, knobs=lambda t: "terminal.timeout=" in t, at=lambda at: "knob:1/3" in at, seconds=20)
        screen.shot("1-knob", 0.5)
        screen.press("knob:1/3")
        until("it is changed", lambda: value() == 1800)
        screen.sees("and says so", knobs=lambda t: "terminal.timeout=1800" in t)
        screen.shot("2-changed", 0.5)
        begun(screen, f"the setting memory.user_profile_enabled {unique()}", "forge")
        screen.sees("one is a switch", running=False, at=lambda at: "knob:1" in at, seconds=20)
        screen.press("knob:1")
        until("it is switched off", lambda: asks("/api/config?profile=forge", agent="forge")["memory"]["user_profile_enabled"] is False)
        screen.shot("3-switched", 0.5)
        # Who may be asked before something dangerous happens is not changed with a click in an answer.
        begun(screen, f"the setting approvals.mode {unique()}", "forge")
        screen.sees("for others there is only the way", running=False, at=lambda at: "way-to:1" in at and "knob:1" not in at, seconds=20)
        screen.shot("4-way", 0.5)
        screen.press("way-to:1")
        screen.sees("which leads to its page", settings=True, setup="rules", whose="forge")


ALL = ["opens", "talks", "approves", "settles", "refuses", "chooses", "whispers", "stops", "fails", "jumps", "switches", "plains", "drafts", "searches", "scrolls", "peeks", "frames", "fills", "copies", "pins", "views", "points", "unfolds", "answers", "stays", "wakes", "beckons", "lingers", "heeds", "raises", "rekeys", "commits", "scribes", "hunts", "stars", "stands", "pursues", "ticks", "picks", "offers", "shells", "renames", "branches", "commands", "edits", "reads", "selects", "shows", "kinds", "homes", "briefs:plain", "dresses", "sifts", "remembers", "follows", "swipes", "notifies", "pastes", "deletes", "thinks", "starts", "returns", "arms", "pens", "learns", "kindles", "pairs", "shelves", "yards", "rings", "carries", "aides", "equips", "plugs", "wields", "connects", "plans", "unlocks", "hosts", "counts", "inherits", "rules", "recalls", "recruits", "packs", "composes", "speaks", "tells", "converses", "tunes", "gathers", "narrows", "convenes", "drops", "insists", "tallies", "digs", "renews", "heals", "restores",
       "waits", "sends", "tends", "moves", "stows", "writes", "prints", "sends_afar", "repeats", "undoes", "misses", "sorts", "keeps", "spares", "shines", "translates", "weighs", "recollects", "trails", "ponders", "veils", "adjusts",
       # Seen in a mirror: what is read from right to left. Whatever is pointed at, pulled or let go has to be where it looks.
       "mirrors:ar", "points:ar", "frames:ar", "narrows:ar", "scrolls:ar", "drops:ar", "kinds:ar", "scribes:ar", "fills:ar", "homes:ar", "thinks:ar", "gathers:ar",
       # The plain one has another way to the agents, another bar, and another frame for the message.
       "trades:plain", "homes:plain", "switches:plain", "talks:plain", "approves:plain", "settles:plain", "selects:plain", "drafts:plain", "searches:plain", "narrows:plain", "stops:plain", "speaks:plain", "converses:plain", "gathers:plain", "points:plain:ar", "scrolls:plain", "drops:plain", "hunts:plain", "returns:plain", "branches:plain", "sorts:plain", "whispers:plain", "ticks:plain", "sends:plain", "tends:plain", "misses:plain", "branches:ar", "weighs:plain", "recollects:plain", "trails:plain", "ponders:plain", "adjusts:plain", "trails:ar", "recollects:ar"]
# These need GNOME Shell rather than its bare compositor.
SHELL = ["composes", "raises"]
# While these run, nothing else can. "raises" presses whatever GNOME has told last, which had best be its own.
ALONE = ["homes", "remembers", "returns", "recruits", "packs", "renews", "heals", "restores", "rings", "raises", "lingers", "kindles"]
# These two have a sandbox each. Once Hermes was given a key for one skill, it often loses track of whose keys it looks at while it adds
# another one, and says itself that this is a fault of its own.
APART = ("whispers", "equips")


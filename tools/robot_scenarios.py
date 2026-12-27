"""What `tools/robot.py` does with khorne. Most places are asked for by name; see `State.places`. Where a scenario
is about the window itself they are points of the screen: it is 1240 by 820 and in the middle, so its corner is at
130, 70."""
import os
import subprocess
import sys
import time

from robot import HOME, SIZE, chats, gateway, until

def begun(screen, words, agent=""):
    """Writes the first message of a new chat, and waits until Hermes has it."""
    before = set(chats(agent))
    screen.key("Ctrl", "n")
    screen.write(words)
    screen.key("Enter")
    # Others are begun at the same time.
    return until(f"'{words}' was begun", lambda: [i for i, c in chats(agent).items() if i not in before and words in (c["preview"] or c["title"])])[0]


def unique():
    return f"w{time.time_ns() // 1000000 % 1000000000}"


def busy(chat, agent=""):
    """What the gateway says the chat is doing."""
    for c in gateway(agent, ("session.active_list", {}))[0]["sessions"]:
        if c["id"] == chat:
            return c["status"]
    return "idle"


def opens(screen):
    """The window comes up with its own frame, and closes by its own button."""
    with screen.khorne("--demo", "chat") as app:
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
        screen.press("ask:1")
        until("it goes on", lambda: busy(chat) == "idle")
        screen.shot("2-done")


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
        screen.key("Ctrl", "f")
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
        screen.key("Ctrl", "k")
        screen.write("the long one")
        screen.key("Enter")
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
        for place, what in (("writer", "over the message"), ("effort", "over a button")):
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
    with screen.khorne("--demo", "chat"):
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


def copies(screen):
    """Copies code, pastes it, and edits what is written."""
    with screen.khorne():
        chat = begun(screen, "hello, copy this")
        until("it is over", lambda: busy(chat) == "idle")
        time.sleep(0.5)
        screen.press(next(n for n in screen.told()["at"] if n.startswith("take:")))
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
        screen.key("Ctrl", "e")
        screen.sees("what was changed is there", beside="Side.Changes")
        screen.shot("1-changes", 1)
        screen.press("strip:1")
        first = screen.sees("a file is open", beside=lambda p: p.startswith("/"))["beside"]
        screen.shot("2-diff", 0.8)
        screen.press("differs:1")
        screen.shot("2-whole", 0.8)
        screen.press("back")
        screen.sees("and the way back leads to all of them", beside="Side.Changes")
        for strip in ("strip:2", "strip:3"):
            screen.press(strip)
            if screen.sees("another one is open", beside=lambda p: p.startswith("/") and p != first)["beside"].endswith(".md"):
                break
            screen.press("back")
        screen.press("differs:1")
        screen.shot("3-page", 0.8)
        screen.key("Ctrl", "k")
        screen.write("files of this")
        screen.key("Enter")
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
        screen.press(next(n for n in screen.told()["at"] if n.startswith("steps:")))
        screen.sees("a click on the steps shows them whole", open=1)
        screen.shot("2-step", 0.8)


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
        screen.press("strip:1")
        screen.shot("1-diff", 0.8)
        screen.press("back")
        screen.press("strip:2")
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
        screen.key("Ctrl", "k")
        screen.write("terminal")
        screen.key("Enter")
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
        screen.shot("4-over", 0.8)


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
        screen.press("menu:2")
        new = until("there is a branch", lambda: [i for i in chats() if i not in before])[0]
        screen.shot("3-branched", 1.2)
        screen.press("more")
        screen.press("menu:3")
        until("it is archived", lambda: new not in chats())
        screen.shot("4-archived", 0.6)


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
        screen.key("Ctrl", "k")
        screen.write("everything")
        screen.key("Enter")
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
        code = screen.place(next(n for n in screen.told()["at"] if n.startswith("code:1/")))
        left = screen.corner[0] + screen.told()["at"]["said:1/0"][0] - screen.told()["at"]["said:1/0"][2] / 2
        screen.drag(left + 44, first[1], left + 160, code[1])
        screen.shot("1-marked", 0.3)
        screen.key("Ctrl", "c")
        screen.key("Ctrl", "v")
        screen.shot("2-pasted", 0.4)
        screen.key("Enter")
        until("the right text was copied", lambda: any("what I found:\n1. The log grew because nothing rotated it.\n2. journalctl keeps" in str(m) and "\n\nsudo systemctl r" in str(m) for m in transcript(chat)))
        until("it is over", lambda: busy(chat) == "idle")
        screen.click(left + 60, screen.place("said:3/0")[1], times=2)
        screen.shot("3-word", 0.4)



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


def dresses(screen):
    """Changes how khorne looks and who stands for whom, and finds it like that the next time."""
    with screen.khorne():
        screen.shot("1-before", 0.8)
        screen.key("Ctrl", ",")
        screen.sees("the settings are open", settings=True, look="Look.Quiet")
        screen.shot("2-settings", 0.6)
        screen.press("look:loud")
        screen.sees("it can be loud", look="Look.Loud")
        # The last agent is below the edge of the window, until the wheel brings it up.
        hidden = screen.told()["at"].get("figure:scribe/own", (0, 9999))[1]
        screen.move(750, 600)
        screen.wheel(5)
        screen.sees("the rest of it comes with the wheel", at=lambda at: "figure:scribe/own" in at and at["figure:scribe/own"][1] < min(hidden, 830))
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
        screen.press("look:quiet")
        screen.sees("and can be quiet again", look="Look.Quiet")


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
        screen.sees("F1 shows the keys", help=True)
        screen.shot("1-keys", 0.5)
        screen.key("Escape")
        screen.sees("Escape puts them away", help=False)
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
        screen.key("Ctrl", "k")
        screen.write("titles for the garden")
        screen.key("Enter")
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
        screen.key("Ctrl", "k")
        screen.write("the long one")
        screen.key("Enter")
        time.sleep(1)
        end = screen.sees("it is at its end", follow=True, scroll=lambda y: y > 5000)["scroll"]
        screen.move(940, 500)
        screen.swipe(-300)
        lifted = end - screen.told()["scroll"]
        time.sleep(1.5)
        rest = end - screen.told()["scroll"]
        print(f"      300 with the fingers: {lifted} when they are lifted, {rest} in the end")
        assert 240 <= lifted <= 420 and rest > lifted + 150, "it does not go with the fingers, or not on"
        time.sleep(0.3)
        assert end - screen.told()["scroll"] == rest, "it does not come to rest"
        # Slow ones leave the end too, and what rested does not go on.
        screen.key("Ctrl", "k")
        screen.write("the garden, chapter")
        screen.key("Enter")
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


def notifies(screen):
    """Tells the desktop what happened while another window is in front."""
    told = screen.listen()

    def heard(words):
        screen.pump()
        return next((t for t in told if words in t[0]), None)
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
        other.terminate()
        other.wait()
        screen.key("Ctrl", "0")
        screen.shot("2-needed", 0.9)
        screen.press("no:forge")
        until("it goes on", lambda: busy(made, "forge") == "idle")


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
        screen.key("Ctrl", "k")
        screen.write("new chat with hermes")
        screen.key("Enter")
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
        screen.press("menu:4")
        screen.sees("it is asked first", doubt=True, menu=False)
        screen.shot("2-sure", 0.4)
        screen.key("Escape")
        screen.sees("Escape takes it back", doubt=False)
        assert chat in chats("scribe"), "Escape has deleted it"
        screen.press(f"chat:scribe/{chat}", button=0x111)
        screen.press("menu:4")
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
        until("Hermes thinks longer", lambda: gateway("", ("session.resume", {"session_id": chat, "omit_messages": True}))[0]["info"].get("reasoning_effort") == "high")
        screen.key("Ctrl", "e")
        screen.sees("there is something beside it", width=lambda w: w > 400)
        screen.shot("2-beside", 0.8)
        was = screen.told()["width"]
        # Its edge is where it begins; in the loud look it leans, and half way down half of that.
        edge = screen.corner[0] + screen.told()["margin"] + int(screen.told()["size"].split("x")[0]) - was + (22 if screen.look_of_it == "loud" else 0)
        screen.drag(edge, 70 + (820 + 36) / 2, edge + 100, 500)
        screen.sees("its edge can be pulled", width=lambda w: was - 112 < w < was - 88)
        screen.shot("3-narrower", 0.5)


def starts(screen):
    """Finds no Hermes, starts it once by itself, and then leaves that to the person."""
    empty = HOME.parent / "nowhere"
    empty.mkdir(exist_ok=True)
    told = empty / "told"
    told.unlink(missing_ok=True)
    stub = empty / "hermes"
    stub.write_text(f'#!/bin/sh\necho "$@" >> {told}\necho "no such thing here" >&2\nexit 3\n')
    stub.chmod(0o755)
    calls = lambda: told.read_text().splitlines() if told.exists() else []
    with screen.khorne(HERMES_HOME=str(empty), KHORNE_HERMES=str(stub)):
        until("Hermes is started once", lambda: calls() == ["gateway ensure --json --timeout 60"], 5)
        time.sleep(2)
        screen.shot("1-away", 0)
        assert len(calls()) == 1, f"it is started again and again: {calls()}"
        screen.press("start:default")
        until("and again when somebody wants it", lambda: len(calls()) == 2, 5)
        screen.shot("2-why", 1)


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

ALL = ["opens", "talks", "approves", "settles", "refuses", "chooses", "stops", "fails", "jumps", "switches", "drafts", "searches", "scrolls", "peeks", "frames", "copies", "pins", "views", "points", "shells", "renames", "commands", "edits", "reads", "selects", "shows", "kinds", "homes", "dresses", "sifts", "remembers", "follows", "swipes", "notifies", "pastes", "deletes", "thinks", "starts", "returns",
       # The loud look has its own first page, rail, composer and paper; what they do is the same.
       "homes:loud", "switches:loud", "approves:loud", "settles:loud", "views:loud", "selects:loud", "thinks:loud", "jumps:loud", "copies:loud", "shows:loud"]
# While these run, nothing else can.
ALONE = ["homes", "remembers", "returns"]

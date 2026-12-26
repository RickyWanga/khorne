"""What `tools/robot.py` does with khorne. Places are points of the screen: the window is 1240 by 820 and in
the middle of it, so its corner is at 130, 70. The rail is 84 wide, the list 300."""
import os
import subprocess
import sys
import time

from robot import HOME, SIZE, chats, gateway, until

WRITER = (940, 814)
HERMES, FORGE, SCRIBE = (172, 194), (172, 266), (172, 338)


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
        screen.click(1343, 97)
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
        chat = begun(screen, "please remove the junk, one")
        until("it asks", lambda: busy(chat) == "waiting")
        screen.shot("1-asked")
        screen.click(628, 744)
        until("it goes on", lambda: busy(chat) == "idle")
        screen.shot("2-done")


def settles(screen):
    """Lets it run a command, from the card in the list, while another chat is open."""
    with screen.khorne():
        screen.click(*FORGE)
        chat = begun(screen, "please remove the junk, two", "forge")
        until("it asks", lambda: busy(chat, "forge") == "waiting")
        screen.key("Ctrl", "n")
        screen.shot("1-card", 1)
        screen.click(298, 383)
        until("it goes on", lambda: busy(chat, "forge") == "idle")
        screen.shot("2-done", 1)


def refuses(screen):
    """Does not let it, from the card."""
    with screen.khorne():
        screen.click(*SCRIBE)
        chat = begun(screen, "please remove the junk, three", "scribe")
        until("it asks", lambda: busy(chat, "scribe") == "waiting")
        screen.key("Ctrl", "n")
        time.sleep(1)
        screen.click(432, 383)
        until("it goes on", lambda: busy(chat, "scribe") == "idle")
        screen.shot("1-done", 1)


def chooses(screen):
    """Answers a question with one of its choices."""
    with screen.khorne():
        chat = begun(screen, "let me choose something")
        until("it asks", lambda: busy(chat) == "waiting")
        screen.shot("1-asked")
        screen.click(622, 716)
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
        screen.click(*FORGE)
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
        screen.sees("0 goes to all of them, and the chat stays", spot="all", chat=f"forge/{chat}")
        screen.shot("5-all", 0.4)


def drafts(screen):
    """What was typed for one chat is still there after a look at another."""
    with screen.khorne():
        screen.click(*SCRIBE)
        time.sleep(0.3)
        screen.click(330, 370)
        time.sleep(0.4)
        first = screen.sees("a chat is open", chat=lambda c: c.startswith("scribe/"))["chat"]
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
        screen.click(*SCRIBE)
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
        screen.click(*HERMES)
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
        screen.click(942, 758)
        screen.sees("a button goes back", follow=True, scroll=lambda y: abs(y - end) < 300)
        screen.shot("3-latest", 0.5)
        for _ in range(12):
            screen.key("PageUp", pause=0.03)
        screen.sees("pages go further", scroll=lambda y: y < end - 5000)
        screen.shot("4-pages", 0.5)
        for x, y, what in ((940, 820, "over the message"), (733, 847, "over a button")):
            was = screen.told()["scroll"]
            screen.move(x, y)
            screen.wheel(3)
            screen.sees(f"the wheel works {what}, too", scroll=lambda y: y > was + 150)
        screen.move(330, 500)
        screen.wheel(6)
        screen.sees("and over the list it moves that", list=lambda y: y > 300)
        screen.shot("5-list", 0.5)


def peeks(screen):
    """Shows what a chat is about when the pointer rests on it."""
    with screen.khorne():
        screen.click(*SCRIBE)
        screen.move(330, 370)
        first = screen.sees("a card comes up", peek=lambda c: c != "")["peek"]
        screen.shot("1-peek", 1)
        screen.move(330, 440)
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
        screen.click(1284, 321)
        screen.shot("1-copied", 0.2)
        screen.click(*WRITER)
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
        screen.click(*FORGE)
        screen.key("Ctrl", "f")
        screen.write("release")
        screen.move(330, 298)
        screen.shot("1-over", 0.3)
        chat, was = next((i, c["pinned"]) for i, c in chats("forge").items() if c["title"] == "Release notes for the parser")
        screen.click(486, 298)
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
        screen.click(1100, 200)
        screen.sees("a file is open", beside=lambda p: p.startswith("/"))
        screen.shot("2-diff", 0.8)
        screen.click(873, 146)
        screen.click(1100, 280)
        screen.click(1267, 146)
        screen.sees("another one is", beside=lambda p: p.endswith(".md"))
        screen.shot("3-page", 0.8)
        screen.key("Ctrl", "k")
        screen.write("files of this")
        screen.key("Enter")
        screen.sees("the files are there", beside="Side.Files")
        time.sleep(0.5)
        screen.click(930, 184)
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
        screen.click(700, 330)
        screen.shot("2-step", 0.8)


def shows(screen):
    """All of it at once, on the whole screen."""
    with screen.khorne():
        screen.click(*HERMES)
        chat = begun(screen, f"Please make the report about the disks in {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        screen.click(700, 90, times=2)
        time.sleep(0.6)
        screen.key("Ctrl", "e")
        time.sleep(0.8)
        screen.click(1250, 128)
        screen.shot("1-diff", 0.8)
        screen.click(990, 74)
        screen.click(1250, 224)
        screen.click(1397, 74)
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
        screen.click(*FORGE)
        screen.shot("drawer", 0.6)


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
        screen.click(1072, 97)
        screen.shot("1-menu", 0.4)
        screen.click(1110, 138)
        time.sleep(0.3)
        name = f"A better name {unique()}"
        screen.key("Ctrl", "a")
        screen.write(name)
        screen.shot("2-rename", 0.3)
        screen.key("Enter")
        until("Hermes knows the new name", lambda: chats()[chat]["title"] == name)
        before = set(chats())
        screen.click(1072, 97)
        screen.click(1110, 202)
        new = until("there is a branch", lambda: [i for i in chats() if i not in before])[0]
        screen.shot("3-branched", 1.2)
        screen.click(1072, 97)
        screen.click(1110, 234)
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
        screen.click(1191, 195)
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
        # From the middle of the first line to the code.
        screen.drag(612, 233, 700, 356)
        screen.shot("1-marked", 0.3)
        screen.key("Ctrl", "c")
        screen.key("Ctrl", "v")
        screen.shot("2-pasted", 0.4)
        screen.key("Enter")
        until("the right text was copied", lambda: any("what I found:\n1. The log grew because nothing rotated it.\n2. journalctl keeps" in str(m) and "\n\nsudo systemctl r" in str(m) for m in transcript(chat)))
        until("it is over", lambda: busy(chat) == "idle")
        screen.click(620, 715, times=2)
        screen.shot("3-word", 0.4)



def homes(screen):
    """The first page: picks whom to write to, answers a question, and opens what is new."""
    name = f"Evening letter {unique()}"
    gateway("scribe", ("cron.manage", {"action": "add", "name": name, "prompt": "Write the evening letter", "schedule": "30 20 * * *"}))
    with screen.khorne():
        screen.sees("the first page is there", home=True, to="default")
        screen.shot("1-home", 0.5)
        screen.click(940, 290)
        screen.sees("a card is a click away from a new chat", to="forge", home=True)
        words = f"please remove the junk, {unique()}"
        before = set(chats("forge"))
        screen.write(words)
        screen.shot("2-written", 0.3)
        screen.key("Enter")
        chat = until("Forge has got it", lambda: [i for i, c in chats("forge").items() if i not in before and words in (c["preview"] or c["title"])])[0]
        until("it asks", lambda: busy(chat, "forge") == "waiting")
        # Its chat is left for the first page.
        screen.key("Ctrl", "n")
        screen.sees("the first page is back", home=True, to="forge")
        screen.shot("3-asked", 0.6)
        screen.click(1140, 398)
        until("it was allowed from there", lambda: busy(chat, "forge") == "idle")
        screen.sees("and is new when it is done", news=1, seconds=8)
        screen.shot("4-new", 0.6)
        screen.click(800, 392)
        screen.sees("a click opens it", chat=f"forge/{chat}", home=False, news=0)
        screen.key("Ctrl", "n")
        screen.click(615, 847)
        screen.sees("whom it goes to can be picked below, too", menu=True)
        screen.shot("5-whom", 0.4)
        screen.key("Down")
        screen.key("Enter")
        screen.sees("with the keys as well", menu=False, to="default")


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
        screen.sees("what was finished meanwhile is new", news=1)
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
        screen.click(*FORGE)
        screen.shot("2-needed", 0.6)
        screen.click(432, 383)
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
        screen.click(*WRITER)
        screen.key("Ctrl", "v")
        screen.shot("1-pasted", 1.2)
        screen.sees("it is with the message", enclosed=1)
        screen.click(584, 847)
        screen.sees("a second one is", enclosed=2)
        screen.shot("2-picked", 1.2)
        # They stay with what is being written.
        screen.click(*SCRIBE)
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
        screen.click(*SCRIBE)
        words = f"hello {unique()}"
        chat = begun(screen, words, "scribe")
        until("it is over", lambda: busy(chat, "scribe") == "idle")
        screen.key("Ctrl", "f")
        screen.write(words)
        time.sleep(0.4)
        screen.click(330, 298, button=0x111)
        screen.shot("1-menu", 0.4)
        screen.click(400, 438)
        screen.sees("it is asked first", doubt=True, menu=False)
        screen.shot("2-sure", 0.4)
        screen.key("Escape")
        screen.sees("Escape takes it back", doubt=False)
        assert chat in chats("scribe"), "Escape has deleted it"
        screen.click(330, 298, button=0x111)
        screen.shot("3-menu", 0.4)
        screen.click(400, 438)
        screen.shot("4-again", 0.4)
        screen.click(902, 402)
        until("Hermes has deleted it", lambda: chat not in chats("scribe"))
        screen.shot("5-gone", 0.5)


def thinks(screen):
    """Has the agent think longer, picked with the keys, and makes room beside the chat."""
    with screen.khorne():
        chat = begun(screen, f"hello {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        screen.click(733, 847)
        screen.sees("a menu opens", menu=True)
        screen.shot("1-menu", 0.4)
        screen.key("Escape")
        screen.sees("Escape closes it", menu=False)
        screen.click(733, 847)
        for _ in range(5):
            screen.key("Down")
        screen.key("Enter")
        until("Hermes thinks longer", lambda: gateway("", ("session.resume", {"session_id": chat, "omit_messages": True}))[0]["info"].get("reasoning_effort") == "high")
        screen.key("Ctrl", "e")
        screen.shot("2-beside", 0.8)
        screen.drag(850, 500, 1000, 520)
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
        screen.click(292, 326)
        until("and again when somebody wants it", lambda: len(calls()) == 2, 5)
        screen.shot("2-why", 1)


def returns(screen):
    """Hermes goes away and comes back while a chat is open."""
    with screen.khorne():
        chat = begun(screen, f"hello {unique()}")
        until("it is over", lambda: busy(chat) == "idle")
        box = subprocess.Popen([sys.executable, str(HOME.parent.parent.parent / "tools" / "sandbox.py"), "bounce"])
        screen.shot("1-away", 2)
        assert box.wait(60) == 0
        time.sleep(3)
        screen.shot("2-back", 0)
        screen.write("are you there")
        screen.key("Enter")
        until("the message arrived", lambda: any("are you there" in str(m) for m in transcript(chat)))
        until("it is over", lambda: busy(chat) == "idle")
        screen.shot("3-answered", 0.8)

ALL = ["opens", "talks", "approves", "settles", "refuses", "chooses", "stops", "fails", "jumps", "switches", "drafts", "searches", "scrolls", "peeks", "frames", "copies", "pins", "views", "points", "shells", "renames", "commands", "edits", "reads", "selects", "shows", "kinds", "homes", "sifts", "remembers", "follows", "swipes", "notifies", "pastes", "deletes", "thinks", "starts", "returns"]
# While these run, nothing else can.
ALONE = ["homes", "remembers", "returns"]

#!/usr/bin/env python3
"""A disposable Hermes to try khorne on: the real gateway, with made-up agents and a made-up model.

    tools/sandbox.py start     start it (build/sandbox/.hermes), then return
    tools/sandbox.py stop      stop it and delete it
    tools/sandbox.py bounce    stop its gateway, wait a moment, and start it again
    tools/sandbox.py crash     the same, but it does not get to finish anything
    tools/sandbox.py ensure    start its gateway if there is none
    tools/sandbox.py serve     what `start` runs in the background

It shares nothing with your own Hermes: it has its own HOME and HERMES_HOME, an empty environment
and a model on this machine that answers from a script (see `reply`). Nothing that is said in it leaves the
computer: only the lists of skills, plugins and models are read from where Hermes has them (see `GUARD`).
It hears and speaks as robots do (see `robot_voice.py`): Scribe understands while one speaks, Hermes only for show, and Forge
once one is done. Only its code is yours, so an update that is asked for in here is made up as well (see `GUARD`). It has a `hermes`
command of its own, build/sandbox/.local/bin/hermes, which reaches nothing but the sandbox (see `COMMAND`).
"""
import base64
import json
import os
import re
import shlex
import shutil
import signal
import sqlite3
import struct
import subprocess
import sys
import threading
import time
import zipfile
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import robot_voice

ROOT = Path(__file__).resolve().parent.parent
# With KHORNE_BOX=sandbox-2 there is another one beside the first.
BOX = ROOT / "build" / os.environ.get("KHORNE_BOX", "sandbox")
HOME = BOX / ".hermes"
REAL = Path(os.environ.get("HERMES_REAL_HOME", Path.home() / ".hermes"))
AGENTS = {"": (0xB0, 0x12, 0x2A), "scribe": (0xC9, 0x9A, 0x3C), "forge": (0x4A, 0x6C, 0x8C)}

ANSWER = """Here is what I found:

1. **The log grew** because nothing rotated it.
2. `journalctl` keeps *its own* copy, so the file is a duplicate.

```sh
sudo systemctl restart logrotate.timer
```

| Service | Before | After |
|---|--:|--:|
| gateway | 4.1 GB | 12 MB |

Nothing else needs a change."""


STORY = " ".join(f"This is sentence {n} of a story that takes its time." for n in range(1, 200))

EVERYTHING = """# One of each

A paragraph with **bold**, *slanted*, ~~gone~~, `code` and [a link](https://example.org), long enough to be broken into more than one line on any window.

## A list in a list

- First
  - Second, inside, with `code in it` and enough words to need a second line when the window is narrow
    1. Third
    2. Fourth
- [x] Done
- [ ] Not done

> Somebody said this, and it takes
> two lines to say.

```python
def greet(name: str) -> str:
    \"\"\"Says hello.\"\"\"
    return f"Hello, {name}!"  # with a comment that goes on for so long that it does not fit into one line of the box
```

```diff
--- a/notes.txt
+++ b/notes.txt
@@ -1,2 +1,2 @@
-The old line
+The new line
 The same line
```

| Left | Middle | Right |
|:--|:-:|--:|
| a | b | 1 |
| a longer cell with `code` | **bold** | 12 345 |

---

Perché no? 日本語も大丈夫。 Это тоже. 🎉 ✅ done, ⚠️ careful, 👨‍👩‍👧 👍🏽 🇮🇹 1️⃣

> [!WARNING]
> The disk is nearly full. ⚠️

The area is $A = \\pi r^2$, and $\\sum_{i=1}^{n} x_i \\le \\frac{a}{b}$.

averyveryverylongwordthatdoesnotfitintooneline_averyveryverylongwordthatdoesnotfitintooneline_averyveryverylongword"""


REPORT = """# Disk report

| Disk | Used | Free |
|:--|--:|--:|
| fast | 412 GB | 88 GB |
| big | 3.1 TB | 0.9 TB |

- The fast one needs room **soon**.
- See `check.py` for how this was measured.

```python
print("hello")
```
"""

CHART = """<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" viewBox="0 0 640 360">
<rect width="640" height="360" fill="#160c0e"/>
<g fill="#d3122e"><rect x="80" y="60" width="90" height="240"/><rect x="230" y="140" width="90" height="160"/><rect x="380" y="200" width="90" height="100"/></g>
<text x="80" y="40" fill="#f3eae8" font-family="sans-serif" font-size="22">Used space</text>
</svg>
"""

CHECK = """import shutil


def used(path):
    \"\"\"How full the disk of `path` is, from 0 to 1.\"\"\"
    total, used, _ = shutil.disk_usage(path)
    return used / total


if __name__ == "__main__":
    print(f"{used('/'):.0%}")
"""


def make(name, done):
    """Writes a few files into the folder `name`, one after the other, and changes one of them."""
    work = BOX / "work" / name
    steps = [
        [("write_file", {"path": str(work / "check.py"), "content": CHECK})],
        [("write_file", {"path": str(work / "report.md"), "content": REPORT}), ("write_file", {"path": str(work / "chart.svg"), "content": CHART})],
        [("patch", {"mode": "replace", "path": str(work / "check.py"), "old_string": "    print(f\"{used('/'):.0%}\")", "new_string": "    for disk in (\"/\", \"/home\"):\n        print(f\"{disk}: {used(disk):.0%}\")"})],
    ]
    if done >= 4:
        return f"The report is in `{work}/report.md`, with a chart in [chart.svg]({work}/chart.svg).\n\n![Used space]({work}/chart.svg)\n\nRun `check.py` to measure again. The style follows [PEP 8](https://peps.python.org/pep-0008/).", []
    return ["I'll measure first.", "Now the report.", "One more disk to check."][min(done, 2)] if done != 2 else "", steps[{0: 0, 1: 1, 3: 2}.get(done, 1)]


# What it thinks before it answers.
THOUGHT = "**What could it be**\n\nThe disk fills by night, so it is something that runs by night. " + "The log is the first thing to look at, as nobody looks at it. " * 4 + "I will say so."


# What each says in a group when nothing else is asked for. Forge has a question for Hermes, who has spoken before, so they go
# round once more.
SAYS = {"hermes": "The cellar: it is dry, and the boxes are down there already.",
        "scribe": "I would number the boxes, and keep the list in **one place**.\n\n1. What is in it\n2. Where it stands", "forge": "I can print labels with the numbers on them, ten on a page. @hermes, which of them go first?"}


def in_a_group(asked):
    """What somebody in a group is asked: (words, or None when only the others have spoken; whether one of them has asked them; who it is)."""
    who = re.search(r"You are @([\w-]+)", asked)[1]
    lines = [line.strip() for line in asked.split("Rules for this Discussion:")[0].split("\n") if line.startswith("  ")]
    mine = [line.partition("User (user): ")[2] for line in lines if line.startswith("User (user): ")]
    return mine[-1] if mine else None, any(f"@{who}" in line for line in lines if not line.startswith("User (user): ")), who


# What it can send somebody else to do: the task, what they do for it, and what they come back with.
ERRANDS = [("Count the boxes in the cellar", "for box in $(seq 1 12); do echo \"box $box\"; sleep 2; done", "There are **12 boxes**, and one of them is empty."),
           ("Measure the shelf in the attic", "sleep 1; echo 184 cm", "It is 184 cm wide, and 60 cm deep.")]


# What it writes down to do when it is asked to go step by step, and what each step takes.
TASKS = ["Look at what is there", "Make room on the shelf", "Carry the boxes up", "Carry the first six", "Carry the other six", "Write down where each is"]


def tasks(done):
    """Goes through all of them, one after the other. Two are parts of the third, and one turns out not to be needed."""
    # With each of them it does something that takes a moment.
    done //= 2
    if done > len(TASKS):
        return "All of it is done: twelve boxes, and a list of them.", []
    states = ["completed" if i < done else "in_progress" if i == done else "pending" for i in range(len(TASKS))]
    if done > 1:
        states[1] = "cancelled"
    if done in (3, 4):
        states[2] = "in_progress"
    todos = [{"id": f"t{i}", "content": what, "status": states[i], **({"parent": "t2"} if i in (3, 4) else {})} for i, what in enumerate(TASKS)]
    return "", [("todo_list", {"todos": todos}), ("terminal", {"command": "sleep 1.4"})]


# How often somebody has looked at a goal, by what it says.
LOOKS = {}


def judged(asked):
    """Whether it is reached. The attic takes a while, the cellar needs somebody to open it, and all else is done at once."""
    goal = asked.partition("Goal:\n")[2].partition("\n\n")[0]
    LOOKS[goal] = LOOKS.get(goal, 0) + 1
    if "attic" in goal and LOOKS[goal] < 40:
        return {"verdict": "continue", "reason": f"{LOOKS[goal]} of 9 shelves are done so far."}
    if "cellar" in goal:
        return {"verdict": "needs_user", "reason": "Somebody has to unlock the cellar first."}
    return {"verdict": "done", "reason": "All of it is where it should be."}


def reply(messages):
    """What the model says to the last thing it was told: (text, tool calls)."""
    last = messages[-1] if messages else {}
    asked = next((m.get("content") for m in reversed(messages) if m.get("role") == "user"), "") or ""
    if isinstance(asked, list):
        asked = " ".join(p.get("text", "") for p in asked if isinstance(p, dict))
    # Hermes calls a picture that was sent by three common words, as in open-food-story.png, and nobody has asked for these.
    asked = re.sub(r"\S+/cache/documents/\S+", "", asked)
    says = ANSWER
    # What somebody may want to say next, and whether a goal is reached: Hermes asks for both by itself.
    if asked.startswith("Predict the next message"):
        return "And how full is the big disk?", []
    if "Is the goal satisfied" in asked or "Is the goal AND every additional criterion satisfied" in asked:
        return json.dumps(judged(asked)), []
    since = messages[max((i for i, m in enumerate(messages) if m.get("role") == "user"), default=0):]
    done = sum(m.get("role") == "tool" for m in since)
    if asked.startswith("[Continuing toward your standing goal]") or "tidy the attic" in asked:
        return ("Another shelf is done.", []) if done else ("", [("terminal", {"command": "sleep 1; echo one more shelf"})])
    if "step by step" in asked:
        return tasks(done)
    # What Hermes says before that to somebody who works by a schedule is not what was asked for.
    if asked.startswith("[IMPORTANT: You are running as a scheduled"):
        asked = asked.rpartition("\n\n")[2]
        if "nothing to tell" in asked:
            return "[SILENT]", []
    if asked.startswith("[Discussion: "):
        asked, called, who = in_a_group(asked)
        if asked is None:
            return "Those with the photos. They must not get damp." if called else "(pass)", []
        says = SAYS.get(who, ANSWER)
    # What Hermes says by itself when helpers are back or a command is over.
    # What Hermes has said in words for others, which is no part of a chat.
    told = next((str(m.get("content", "")) for m in messages if m.get("role") == "system"), "")
    if told.startswith("You write git commit messages"):
        return ("docs(attic): say it another way" if "want" in str(last.get("content", "")) and "already proposed" in str(last.get("content", "")) else "docs(attic): count the boxes\n\nThere were ten, and now there are twelve."), []
    if told.startswith("You write pull requests"):
        return "Count the boxes in the attic\n\nThere are twelve of them now, and all of them are written down.", []
    if asked.startswith("[ASYNC DELEGATION"):
        return "Both are back: there are 12 boxes, and the shelf is long enough for them.", []
    if asked.startswith("[IMPORTANT: Background process"):
        return "That is over now.", []
    for goal, command, result in ERRANDS:
        if goal in asked and "send" not in asked and not asked.startswith("["):
            return (result, []) if last.get("role") == "tool" else ("I'll go and look.", [("terminal", {"command": command})])
    if "send" in asked and last.get("role") != "tool":
        return "I'll send two for that.", [("delegate_task", {"tasks": [{"goal": goal, "context": "Nobody is at home."} for goal, _, _ in ERRANDS]})]
    if "watch" in asked and last.get("role") != "tool":
        return "I'll keep an eye on it.", [("terminal", {"command": "for i in $(seq 1 90); do echo \"$i: all quiet\"; sleep 1; done", "background": True})]
    if "show" in asked:
        if last.get("role") == "tool":
            return "There it is, on the right.", []
        # Hermes may have added something of its own to what was written.
        return "", [("desktop_preview", {"action": "open", "url": asked.split("show ", 1)[-1].split()[0]})]
    # Somebody wants another setting, and gets it in the answer.
    if (wanted := re.search(r"\bsetting ([\w.]+)", asked)):
        return f'It is here.\n\n::setting{{key="{wanted[1]}"}}', []
    if "mend" in asked:
        # What is there already is only changed by whoever knows it, so this is a patch.
        work = BOX / "work" / asked.split(" in ", 1)[-1].split()[0]
        return ("They are mended, and I have written down how.", []) if last.get("role") == "tool" else ("I'll mend them.", [
            *[("patch", {"mode": "replace", "path": str(work / name), "old_string": "as it was", "new_string": "as it is now"}) for name in ("notes.txt", "list.txt")], ("write_file", {"path": str(work / "how.md"), "content": "# How\n\nWith a needle.\n"})])
    # In the chat that is always there an agent can write to the others.
    if (tells := re.search(r"\btell (forge|scribe|hermes) (.+)", asked)) and not asked.startswith("["):
        return ("I have asked. The answer comes here.", []) if last.get("role") == "tool" else ("", [("message_agent", {"target": tells[1], "message": tells[2][0].upper() + tells[2][1:]})])
    if "labels with numbers" in asked:
        return "Ten of them fit on a page. I can print them tonight.", []
    if "lengthy" in asked:
        # More steps than fit beside the words, and a file so long that Hermes tells only of its first lines.
        since = messages[max(i for i, m in enumerate(messages) if m.get("role") == "user"):]
        work, done = BOX / "work" / asked.split(" in ", 1)[-1].split()[0], sum(m.get("role") == "tool" for m in since)
        if done < 7:
            return "", [("terminal", {"command": f"echo step {done + 1}: ça va"})]
        if done == 7:
            return "", [("write_file", {"path": str(work / "verify_charts.py"), "content": "\n".join(f"line_{n} = 'è {n}'  # …" for n in range(1, 220)) + "\n"})]
        return "It is written, all 219 lines of it.", []
    if "make" in asked:
        return make(asked.split(" in ", 1)[-1].split()[0], sum(m.get("role") == "tool" for m in messages[max(i for i, m in enumerate(messages) if m.get("role") == "user"):]))
    if last.get("role") == "tool":
        return "Done. " + ANSWER, []
    # Hermes may speak of the history of a chat, which is another word.
    if re.search(r"\bstory\b", asked):
        return STORY, []
    if "everything" in asked:
        return EVERYTHING, []
    if "choose several" in asked:
        return "One thing first.", [("clarify", {"questions": [{"question": "Which disks should I check?", "choices": ["The fast one", "The big one", "The one in the attic"], "multi_select": True}]})]
    if "choose" in asked:
        return "One thing first.", [("clarify", {"questions": [{"question": "Which **disk** should I check?", "choices": ["The fast one", "The big one", "Both"]}]})]
    if "remove" in asked:
        return "I need to delete a folder for that.", [("terminal", {"command": f"rm -r -- {BOX}/junk"})]
    if "look" in asked:
        return "Let me look.", [("terminal", {"command": "echo one"}), ("terminal", {"command": "echo two"})]
    if "unlock" in asked:
        return "I need the key for that.", [("skill_view", {"name": "lockbox"})]
    if "peek" in asked:
        return "Let me see what is on that page.", [("desktop_preview", {"action": "read"})]
    if "fail" in asked:
        return None, []
    return says, []


class Model(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"data": [{"id": "made-up-1"}]}')

    def do_POST(self):
        asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        text, calls = reply(asked.get("messages", []))
        if text is None:
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"error": {"message": "the made-up model refuses this"}}')
            return
        tools = [{"index": i, "id": f"call-{time.time_ns()}-{i}", "type": "function",
                  "function": {"name": n, "arguments": json.dumps(a)}} for i, (n, a) in enumerate(calls)]
        # What was read before is remembered: only then Hermes asks what could be said next.
        usage = {"prompt_tokens": 1200, "completion_tokens": 80, "total_tokens": 1280, "prompt_tokens_details": {"cached_tokens": 1000}}
        # It has read a lot.
        if "weigh" in str(asked["messages"][-1].get("content", "")):
            usage |= {"prompt_tokens": 42000, "total_tokens": 42080}
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream" if asked.get("stream") else "application/json")
        self.end_headers()
        finish = "tool_calls" if tools else "stop"
        if not asked.get("stream"):
            message = {"role": "assistant", "content": text, **({"tool_calls": tools} if tools else {})}
            self.wfile.write(json.dumps({"id": "x", "object": "chat.completion", "created": 1, "model": "made-up-1",
                                         "choices": [{"index": 0, "message": message, "finish_reason": finish}], "usage": usage}).encode())
            return
        slow = 0.1 if text is STORY else 0.03
        # It thinks first when it is asked to.
        ponders = text.startswith("Here is what I found") and "ponder" in str(asked["messages"][-1].get("content", ""))
        parts = [{"role": "assistant", "reasoning_content": THOUGHT[i:i + 12]} for i in range(0, len(THOUGHT), 12)] if ponders else []
        slow = 0.06 if ponders else slow
        parts += [{"role": "assistant", "content": text[i:i + 12]} for i in range(0, len(text), 12)]
        if tools:
            parts.append({"tool_calls": tools})
        for delta, end in [(p, None) for p in parts] + [({}, finish)]:
            frame = {"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "made-up-1",
                     "choices": [{"index": 0, "delta": delta, "finish_reason": end}]}
            if end:
                frame["usage"] = usage
            try:
                self.wfile.write(f"data: {json.dumps(frame)}\n\n".encode())
                self.wfile.flush()
            except OSError:
                return
            time.sleep(slow)
        self.wfile.write(b"data: [DONE]\n\n")


def listen(ws):
    """A service that understands while somebody speaks, as ElevenLabs offers one."""
    heard, told = bytearray(), 0.0
    for m in ws:
        m = json.loads(m)
        heard += base64.b64decode(m["audio_base_64"])
        if m["commit"] or time.time() - told > 0.25:
            told = time.time()
            text = robot_voice.written(robot_voice.letters(bytes(heard)))
            ws.send(json.dumps({"message_type": "committed_transcript" if m["commit"] else "partial_transcript", "text": text}))


def picture(path, color, w=160, h=160):
    """A PNG: a disc in `color` on black."""
    rows = b""
    for y in range(h):
        rows += b"\0"
        for x in range(w):
            d = ((x - w / 2) ** 2 + (y - h / 2) ** 2) ** 0.5
            k = max(0.25, 1.0 - d / (min(w, h) * 0.7))
            rows += bytes([*(int(c * k) for c in color), 255])
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


# A connection for it to try: an MCP server with two tools, which speaks over its standard input and output.
CLOCK = """import json, sys, time
TOOLS = [{"name": "get_time", "description": "Says what time it is", "inputSchema": {"type": "object", "properties": {}}},
         {"name": "set_time", "description": "Changes the clock", "inputSchema": {"type": "object", "properties": {"to": {"type": "string"}}}}]
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m:
        continue
    r = {"initialize": lambda: {"protocolVersion": m["params"]["protocolVersion"], "capabilities": {"tools": {}}, "serverInfo": {"name": "clock", "version": "1"}},
         "tools/list": lambda: {"tools": TOOLS}, "tools/call": lambda: {"content": [{"type": "text", "text": time.strftime("%H:%M")}]}}.get(m["method"], dict)()
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}), flush=True)
"""

# Hermes updates the folder its code is in, and that is yours. So in the gateway of the sandbox the command for that is another one,
# which only says what an update says, and whoever looks for what is new is told of made-up changes. These are only told of when the
# command is a made-up one: whoever tries the button has to see them first. The gateway runs this as it starts.
# It also lets nobody out but to where there are lists to look through. An agent may be told to think with a model that is elsewhere, and
# what it is asked would go there with all that Hermes tells it about this computer.
GUARD = """import array, importlib.util, os, socket, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
NEW = [("feat(gateway): chats that were begun on the phone show who began them", "somebody"), ("fix(cron): a routine that ran over midnight is not run twice", "somebody else"),
       ("feat(tools): a table is read as one, however wide it is", "somebody"), ("fix: the attic is spelled right", "nobody"), ("docs: how to keep a garden", "nobody")]

def guarded(root, args=(), **more):
    args = [str(a) for a in args]
    # Nor does it start itself anew: the script that has started it does that.
    if "gateway" in args[:3] and "restart" in args:
        return [sys.executable, "-I", "-c", f"import os, signal, time; print('Restarting', flush=True); time.sleep(0.5); os.kill({int((HERE.parent / 'pid').read_text())}, signal.SIGHUP)"]
    return [sys.executable, "-I", str(HERE / "updater.py"), *args] if "update" in args[:3] else guarded.real(root, args, **more)

def looked(**_):
    import hermes_cli._launchers as launchers
    if launchers.runtime_command is not guarded:
        raise RuntimeError("an update from here would be a real one")
    new = [] if (HERE / "updated").exists() else NEW
    return {"supported": True, "behind": len(new) + 2 if new else 0, "branch": "made-up", "commits": [{"sha": f"{i}" * 40, "summary": what, "author": who, "at": int(time.time() - 7200 * (i + 1)) * 1000} for i, (what, who) in enumerate(new)]}

def patch(name, module):
    if name == "hermes_cli._launchers":
        guarded.real, module.runtime_command = module.runtime_command, guarded
    elif name == "hermes_cli.gateway":
        # Its home is called like a real one, and so would its service be. It has none, and must not stop yours.
        module._installed_service_kind = lambda: None
    elif name == "speech.wake_word.listener":
        # What recognizes the words one calls an agent with would be fetched for your Hermes. Robots say them in tones.
        spec = importlib.util.spec_from_file_location("robot_voice", "ROBOT_VOICE")
        voice = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(voice)

        class Robot(module._Engine):
            def __init__(self, cfg):
                self.heard, self.loud = b"", False
            def process(self, frame):
                loud = max(map(abs, array.array("h", frame))) > 2000
                self.heard = (self.heard + frame)[-96000:]
                over, self.loud = self.loud and not loud, loud
                if over and "heyhermes" in voice.letters(self.heard).replace(" ", ""):
                    self.heard = b""
                    return True
                return False
            def reset(self):
                self.heard = b""
            def close(self):
                pass

        # As it is without what comes with a real one: that takes frames of numpy, and is silent where there is none.
        def feed(self, pcm):
            for i in range(0, len(pcm), 2560):
                self._audio_q.put(bytes(pcm[i:i + 2560]).ljust(2560, bytes(1)))
        module.WakeWordDetector.feed = feed
        module.WakeWordDetector._note_silence = lambda *_: None
        module._build_engine = Robot
        module.check_wake_word_requirements = lambda cfg=None, **_: {"available": True, "hint": "", "phrase": "hey hermes", "provider": "robot", "capture": (cfg or {}).get("capture", "client"), "local_input_available": False}
    elif name == "hermes_cli.web_routers.local_models":
        # Models are many gigabytes, and what runs them would take the graphics card. Here they come in a few seconds and are nothing.
        hub = module.hf_browse
        def fetched(job, plan):
            pause, all_of_it = module._RUNNING.get(job["job_id"], {}).get("pause"), sum(row[2] for row in plan) or 5_000_000_000
            tell = module._download_progress_hook(job)
            for n in range(int(job.get("done_bytes", 0) / all_of_it * 40), 41):
                if pause is not None and pause.is_set():
                    raise module.DownloadPaused("paused")
                tell(all_of_it * n // 40, all_of_it, {})
                time.sleep(0.12)
            for _, to, _ in plan:
                to.parent.mkdir(parents=True, exist_ok=True)
                to.write_text("not a model")
        module._download_job = fetched
        module._download_optional = lambda job, plan: True
        module._start_local_server = module._ensure_server = module._refresh_runtime = module._fetch_browsed_companions = lambda *_, **__: None
        hub.search_models = lambda q, limit=20: [hub.HFModelHit(f"nobody/{q.title()}-{n}B-GGUF", 90_000 // n, 10, "2026-12-01", n == 9) for n in (2, 4, 9)]
        hub.priced_repo_files = lambda repo, budget: tuple(hub.HFFileGroup(q, (f"{repo.split('/')[1].removesuffix('-GGUF')}-{q}.gguf",), size, fit)
                                                           for q, size, fit in (("Q4_K_M", 2_400_000_000, "fits-gpu"), ("Q8_0", 31_000_000_000, "needs-ram"), ("F16", 160_000_000_000, "too-big")))
    elif name == "agent.prompt_suggestion":
        # A model on this computer is not asked what could be said next, and the made-up one is on it.
        module._on_local_server = lambda agent: False
    else:
        module.check_for_updates = looked

class Guard:
    def find_spec(self, name, path=None, target=None):
        if name not in ("hermes_cli._launchers", "hermes_cli.source_check", "hermes_cli.gateway", "agent.prompt_suggestion", "speech.wake_word.listener", "hermes_cli.web_routers.local_models"):
            return None
        sys.meta_path.remove(self)
        try:
            spec = importlib.util.find_spec(name)
        finally:
            sys.meta_path.insert(0, self)
        run = spec.loader.exec_module
        spec.loader.exec_module = lambda module: (run(module), patch(name, module))[0]
        return spec

sys.meta_path.insert(0, Guard())

LISTS = ("hermes-assets.nousresearch.com", "browse.sh", "models.dev")
found, look_up = set(), socket.getaddrinfo

def looked_up(host, *rest, **more):
    name = (host.decode() if isinstance(host, bytes) else host or "").rstrip(".").lower()
    if name in LISTS:
        there = look_up(host, *rest, **more)
        found.update(x[4][0] for x in there)
        return there
    if name in ("", "localhost", "::1", "0.0.0.0", "::") or name.startswith("127.") or name in found:
        return look_up(host, *rest, **more)
    with open(HERE / "refused", "a") as f:
        f.write(name + chr(10))
    raise socket.gaierror(socket.EAI_NONAME, f"nothing goes from the sandbox to {name}")

socket.getaddrinfo = looked_up
"""
UPDATER = """import os, signal, sys, time
from pathlib import Path
HERE, HOME, ACTION = Path(__file__).resolve().parent, Path(os.environ["HERMES_HOME"]), os.environ.get("HERMES_ACTION_ID", "")
gate = HOME / "logs" / f".update-gate-{ACTION}"
say = lambda line, wait=0.35: (print(line, flush=True), time.sleep(wait))
say("Updating Hermes Agent...")
if (HERE / "waits").exists():
    say("  \u23f3 Waiting up to 60s for in-flight turns")
    for left in range(60, 0, -1):
        if gate.exists():
            sys.exit(print("Cancelled.") or 1)
        say(f"  \u23f3 still waiting for idle \u2014 {left}s left", 0.5)
for line in ("  \u23f8 Paused for the update: default", "\u2192 Fetching updates...", "\u2192 Resolving Python dependencies", "\u2192 Installing Python dependencies", "\u2192 Building the web UI"):
    say(line)
if (HERE / "fails").exists():
    sys.exit(print("\u2717 The attic has no more room", flush=True) or 1)
(HERE / "updated").touch()
say("\u2713 Code updated!")
with open(HOME / "logs" / "update.log", "a") as log:
    log.write(f"=== hermes-update completed {ACTION} ===\\n")
if (HERE / "leaves").exists():
    # As where nobody looks after it: it stops for the new one, and that is all.
    import json
    os.kill(json.loads((HOME / "gateway.pid").read_text())["pid"], signal.SIGTERM)
    sys.exit()
# Then the gateway is started anew.
os.kill(int((HERE.parent / "pid").read_text()), signal.SIGHUP)
"""

# What khorne runs when it wants something that is no request, such as a backup. A gateway is only ever started by this script:
# one that Hermes starts itself may do without what is in its environment here, and so without the guard.
COMMAND = """#!/bin/sh
if [ "$1 $2" = "gateway ensure" ]; then exec env KHORNE_BOX={box} {python} {script} ensure; fi
exec env -i {env} {hermes} -m hermes_cli.main "$@"
"""

# Chats from before: agent, how many hours ago, title, pinned.
BEFORE = [
    ("", 2, "Why did the backup take four hours", 0), ("", 5, "Rename the photos from Lisbon by date", 1), ("", 9, "Draft the reply to the landlord", 0),
    ("", 26, "Compare the two heat pump offers", 0), ("", 30, "Router drops the guest network at night", 0), ("", 33, "Everything Markdown can do", 0),
    ("", 60, "Plan the attic insulation", 1), ("", 84, "Translate the lease into Italian, and keep the numbers of the paragraphs", 0), ("", 120, "Which receipts are still missing", 0),
    ("", 150, "The long one", 0), ("", 200, "Weekly shopping from what is in the fridge", 0), ("", 300, "Fix the failing test in the parser", 0), ("", 420, "Summarize the energy bill", 0),
    ("", 700, "Reading list for the winter", 0), ("", 760, "Perché la caldaia fa rumore", 0), ("", 900, "Explain the tax letter", 0), ("", 1500, "Bike route along the river", 0),
    ("", 1900, "Compare phone plans", 0), ("", 7000, "Garden plan for spring", 0),
    ("scribe", 3, "Minutes of the club meeting", 0), ("scribe", 50, "Letter to the city", 1), ("scribe", 90, "The garden, chapter two", 0), ("scribe", 800, "Titles for the garden story", 0),
    ("forge", 6, "Release notes for the parser", 0), ("forge", 28, "Why is the build slow", 0), ("forge", 330, "Move the tests to the new runner", 0),
]


def remember():
    """Writes [[BEFORE]] where Hermes keeps its chats."""
    for name in AGENTS:
        path = (HOME / "profiles" / name if name else HOME) / "state.db"
        db = sqlite3.connect(path, timeout=20)
        for i, (agent, hours, title, pinned) in enumerate(BEFORE):
            if agent != name:
                continue
            at, ident = time.time() - hours * 3600, f"made-up-{i}"
            said = [(title + "?", EVERYTHING if title.startswith("Everything") else ANSWER)] * (60 if title == "The long one" else 2)
            if title == "The long one":
                # Something that was only said once, long ago, and in other letters.
                said[3] = ("And what about the café?", "The CAFÉ is closed on Mondays, and the **cafe** in the attic has never been open.")
            # Some of them with another model, and each with as much as it may have used.
            read, model = 20_000 + i * 7919 % 90_000, "made-up-1" if i % 3 else "made-up-1-mini"
            db.execute("insert into sessions (id, source, model, started_at, last_activity_at, message_count, title, cwd, profile_name, pinned, input_tokens, output_tokens, cache_read_tokens, estimated_cost_usd, api_call_count) "
                       "values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (ident, "cli", model, at - 600, at, 2 * len(said), title, str(BOX), name or "default", pinned, read, read // 25, read * 4, read * 1.5e-6, 2 + i % 7))
            for n, (ask, answer) in enumerate(said):
                when = at - 2 * (len(said) - n)
                for role, text in (("user", ask if n == 0 else f"And number {n + 1}?"), ("assistant", answer)):
                    db.execute("insert into messages (session_id, role, content, timestamp) values (?,?,?,?)", (ident, role, text, when))
        db.commit()
        db.close()


PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>>>>>>>endobj\n" \
      b"4 0 obj<</Length 88>>stream\nBT /F 42 Tf 60 740 Td (An offer) Tj 0 -60 Td /F 20 Tf (for a heat pump, and its costs) Tj ET\nendstream endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"

# What the agents have made so far: agent, how many hours ago, in which chat, and what: files, pages of the web, and one that is gone.
MADE = [
    ("", 52, "An offer for the cellar", ["offer.pdf", "letter.docx", "was-here.png", ("https://pumps.example/quiet-ones", "Quiet ones"), ("https://pumps.example/loud-ones", ""), ("https://www.council.example/what-one-may", "What one may")]),
    ("scribe", 53, "A cover, and something to hear", ["cover.png", "banner.png", "chapter.md", "chapter.wav"]),
    ("forge", 54, "Sort the old scripts", ["sort.py", "count.py", "clean.sh", "rename.py", "found.csv"]),
]


def fill_library():
    """Makes these things, and has their chats tell of them."""
    made = BOX / "made"
    made.mkdir()
    picture(made / "cover.png", (0xC9, 0x9A, 0x3C), 240, 340)
    picture(made / "banner.png", (0x3C, 0x8A, 0xA9), 420, 160)
    (made / "chapter.md").write_text("# The gate\n\nIt had been painted green once, by somebody who then went to sea.\n\n## In the morning\n\n- the gate was open\n- the hens knew\n")
    robot_voice.save(made / "chapter.wav", "the gate was open")
    for name in ("sort.py", "count.py", "rename.py"):
        (made / name).write_text(CHECK)
    (made / "clean.sh").write_text("#!/bin/sh\n# Takes away what nobody needs.\nfind . -name '*.bak' -delete\n")
    (made / "found.csv").write_text("name,lines,used\nsort.py,40,yes\ncount.py,12,no\nrename.py,33,yes\n")
    (made / "offer.pdf").write_bytes(PDF)
    with zipfile.ZipFile(made / "letter.docx", "w") as z:
        z.writestr("word/document.xml", "<w:document><w:p><w:t>Dear neighbours,</w:t></w:p><w:p><w:t>from Monday on there will be a hole in the street.</w:t></w:p></w:document>")
    for name, hours, title, things in MADE:
        db = sqlite3.connect((HOME / "profiles" / name if name else HOME) / "state.db", timeout=20)
        at, ident = time.time() - hours * 3600, f"made-{name or 'default'}"
        db.execute("insert into sessions (id, source, model, started_at, last_activity_at, message_count, title, cwd, profile_name) values (?,?,?,?,?,?,?,?,?)", (ident, "cli", "made-up-1", at - 600, at, len(things) + 1, title, str(made), name or "default"))
        say = lambda role, text, calls=None: db.execute("insert into messages (session_id, role, content, tool_calls, timestamp) values (?,?,?,?,?)", (ident, role, text, calls and json.dumps(calls), at))
        say("user", title + ", please")
        for i, x in enumerate(things):
            if isinstance(x, tuple):
                say("assistant", f"There is [{x[1]}]({x[0]})." if x[1] else f"And {x[0]} as well.")
            elif x.endswith((".png", ".wav")):
                say("assistant", f"Here it is.\n\nMEDIA:{made}/{x}")
            else:
                say("assistant", "", [{"id": f"c{i}", "type": "function", "function": {"name": "write_file", "arguments": json.dumps({"path": x, "content": "…"})}}])
        db.commit()
        db.close()


def python():
    """The interpreter Hermes installed for itself. Its `hermes` command refuses a home it does not know."""
    found = sorted(REAL.glob("installs/*/environments/*/venv/bin/python"), key=lambda p: p.parent.parent.stat().st_mtime)
    if not found:
        sys.exit(f"no Hermes is installed in {REAL}")
    return str(found[-1])


def lend_libraries():
    """Gives it a copy of what Hermes has installed for itself, which adding a skill needs. On most file systems for
    programmers that takes no room; where it would, it goes without."""
    was, to = REAL / "installs", HOME / "installs"
    if subprocess.run(["cp", "-rT", "--reflink=always", was, to], stderr=subprocess.DEVNULL).returncode:
        return shutil.rmtree(to, ignore_errors=True)
    for facts in to.glob("*/facts.json"):
        facts.write_text(facts.read_text().replace(str(was), str(to)))


VOICE = f"{shlex.quote(sys.executable)} {shlex.quote(str(ROOT / 'tools' / 'robot_voice.py'))}"


def environment():
    return {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "TZ": os.environ.get("TZ", "Europe/Rome"), "HOME": str(BOX),
            "HERMES_HOME": str(HOME), "HERMES_DISABLE_LAZY_INSTALLS": "1", "HERMES_LOCAL_STT_COMMAND": f"{VOICE} ear {{input_path}} {{output_dir}}/said.txt", "OPENAI_API_KEY": "made-up", "TERMINAL_ENV": "local",
            "PYTHONPATH": f"{BOX / 'guard'}:{REAL / 'hermes-agent'}", "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}


def serve():
    model = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=model.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{model.server_port}/v1"
    from websockets.sync.server import serve as serve_ws
    ears = serve_ws(listen, "127.0.0.1", 0)
    threading.Thread(target=ears.serve_forever, daemon=True).start()
    hears = {"": {"provider": "local_command"}, "scribe": {"provider": "elevenlabs", "streaming": True, "elevenlabs": {"base_url": f"http://127.0.0.1:{ears.socket.getsockname()[1]}/v1"}},
             "forge": {"provider": "robot", "providers": {"robot": {"type": "command", "command": f"{VOICE} ear {{input_path}} {{output_path}}"}}}}
    speaks = {"provider": "robot", "providers": {"robot": {"type": "command", "format": "wav", "command": f"{VOICE} mouth {{input_path}} {{output_path}}"}}}
    (BOX / "junk").mkdir(parents=True, exist_ok=True)
    (BOX / "work").mkdir(parents=True, exist_ok=True)
    for name, color in AGENTS.items():
        home = HOME / "profiles" / name if name else HOME
        home.mkdir(parents=True, exist_ok=True, mode=0o700)
        (home / "config.yaml").write_text(
            f"model:\n  default: made-up-1\n  provider: custom\n  base_url: {url}\n"
            "approvals:\n  mode: manual\n  timeout: 120\nstreaming:\n  enabled: true\n"
            "auxiliary:\n  title_generation:\n    enabled: false\n"
            # What is written in JSON is YAML as well.
            f"stt: {json.dumps(hears[name])}\ntts: {json.dumps(speaks)}\n")
        (home / ".env").write_text(f"ELEVENLABS_API_KEY=made-up\nOPENROUTER_BASE_URL={url}\n")
        picture(home / "assets" / "avatar.png", color)
        (home / "memories").mkdir(exist_ok=True)
        (home / "memories" / "MEMORY.md").write_text("The attic is cold in winter.\n§\nThe build needs --jobs 2 here.")
        (home / "memories" / "USER.md").write_text("Likes short answers.")
    # Whoever reads it is asked for a key first.
    (HOME / "skills" / "lockbox").mkdir(parents=True, exist_ok=True)
    (HOME / "skills" / "lockbox" / "SKILL.md").write_text("---\nname: lockbox\ndescription: Opens the box in the attic\nrequired_environment_variables:\n  - name: LOCKBOX_KEY\n    prompt: The key of the box in the attic\n---\n\nTurn it twice.\n")
    (BOX / "clock.py").write_text(CLOCK)
    (BOX / "guard").mkdir(exist_ok=True)
    (BOX / "guard" / "sitecustomize.py").write_text(GUARD.replace("ROBOT_VOICE", str(ROOT / "tools/robot_voice.py")))
    (BOX / "guard" / "updater.py").write_text(UPDATER)
    # A plugin to add from this computer. It does nothing.
    (marks := BOX / "marks").mkdir()
    (marks / "plugin.yaml").write_text('name: marks\nversion: 1.0.0\ndescription: "Does nothing, and does it well"\nauthor: nobody\n')
    (marks / "__init__.py").write_text("def register(ctx):\n    pass\n")
    for words in (["init", "-q"], ["add", "."], ["-c", "user.name=nobody", "-c", "user.email=nobody@example.org", "commit", "-qm", "Marks"]):
        subprocess.run(["git", *words], cwd=marks, env=environment(), check=True)
    lend_libraries()
    command = BOX / ".local" / "bin" / "hermes"
    command.parent.mkdir(parents=True, exist_ok=True)
    command.write_text(COMMAND.format(box=shlex.quote(BOX.name), python=shlex.quote(sys.executable), script=shlex.quote(str(Path(__file__).resolve())), hermes=shlex.quote(python()), env=" ".join(shlex.quote(f"{k}={v}") for k, v in environment().items())))
    command.chmod(0o755)
    launch = lambda: subprocess.Popen([python(), "-m", "hermes_cli.main", "gateway", "run", "--quiet"], env=environment(), cwd=BOX, start_new_session=True,
                                      stdin=subprocess.DEVNULL, stdout=open(BOX / "gateway.log", "ab"), stderr=subprocess.STDOUT)
    again = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    signal.signal(signal.SIGHUP, lambda *_: again.set())
    # As when the power goes: it does not get to finish anything.
    signal.signal(signal.SIGUSR1, lambda *_: (os.killpg(gateway.pid, signal.SIGKILL), again.set()))
    gateway, began = launch(), time.time()
    try:
        # One that was stopped on purpose is missed by nobody until it is asked for again; only one that never started is a mistake.
        while gateway.poll() is None or (HOME / "state.db").exists() and time.time() - began > 5:
            time.sleep(0.2)
            if again.is_set():
                if gateway.poll() is None:
                    end(gateway)
                    time.sleep(2)
                gateway, began = launch(), time.time()
                again.clear()
    finally:
        end(gateway)


def end(gateway):
    if gateway.poll() is None:
        os.killpg(gateway.pid, signal.SIGTERM)
        try:
            gateway.wait(15)
        except subprocess.TimeoutExpired:
            os.killpg(gateway.pid, signal.SIGKILL)


def bounce(how=signal.SIGHUP):
    was = (HOME / "gateway.pid").read_text() if (HOME / "gateway.pid").exists() else ""
    os.kill(keeper(), how)
    for _ in range(300):
        time.sleep(0.2)
        if (HOME / "gateway.pid").exists() and (HOME / "gateway.pid").read_text() != was and (HOME / "gateway.sock").exists():
            return time.sleep(1)
    sys.exit("the gateway did not come back")


def ensure():
    try:
        os.kill(json.loads((HOME / "gateway.pid").read_text())["pid"], 0)
    except (OSError, ValueError, KeyError):
        bounce()


def keeper():
    """The process that runs the sandbox. After the computer was restarted its number may be somebody else's."""
    pid = int((BOX / "pid").read_text())
    if b"sandbox.py" not in (command := Path(f"/proc/{pid}/cmdline").read_bytes()) or b"serve" not in command.split(b"\0"):
        raise ProcessLookupError(f"{pid} is not the sandbox")
    return pid


def stop():
    try:
        pid = keeper()
        os.kill(pid, signal.SIGTERM)
        # Until it is gone it goes on writing.
        for _ in range(100):
            os.kill(pid, 0)
            time.sleep(0.1)
    except (OSError, ValueError):
        pass
    # A gateway that somebody else has started here, as khorne may. It has to say itself that it is this one's.
    try:
        pid = json.loads((HOME / "gateway.pid").read_text())["pid"]
        if f"HERMES_HOME={HOME}".encode() in Path(f"/proc/{pid}/environ").read_bytes().split(b"\0"):
            os.kill(pid, signal.SIGTERM)
            for _ in range(100):
                os.kill(pid, 0)
                time.sleep(0.1)
    except (OSError, ValueError, KeyError):
        pass
    # Only what this script made: never follow the variable anywhere else.
    for _ in range(20):
        if BOX.exists() and BOX.parent == ROOT / "build" and BOX.name.startswith("sandbox"):
            shutil.rmtree(BOX, ignore_errors=True)
            time.sleep(0.1)


def start():
    stop()
    BOX.mkdir(parents=True, mode=0o700)
    child = subprocess.Popen([sys.executable, __file__, "serve"], start_new_session=True, stdin=subprocess.DEVNULL,
                             stdout=open(BOX / "serve.log", "ab"), stderr=subprocess.STDOUT)
    (BOX / "pid").write_text(str(child.pid))
    began = time.time()
    while time.time() - began < 60:
        if all((HOME / place / "state.db").exists() for place in (".", *(f"profiles/{a}" for a in AGENTS if a))) and ((HOME / "gateway.sock").exists() or (HOME / "gateway.sock.path").exists()):
            time.sleep(1)
            remember()
            fill_library()
            print(f"ready after {time.time() - began:.1f} s: HERMES_HOME={HOME}")
            return
        if child.poll() is not None:
            break
        time.sleep(0.2)
    sys.exit(f"it did not start; see {BOX}/gateway.log and {BOX}/serve.log")


if __name__ == "__main__":
    {"start": start, "stop": stop, "serve": serve, "bounce": bounce, "crash": lambda: bounce(signal.SIGUSR1), "ensure": ensure}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()

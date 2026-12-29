#!/usr/bin/env python3
"""Keeps what khorne says in other languages together with what it says in English.

    tools/words.py                   says what a language lacks, what it has too much of, and what cannot be right; and writes core/forms.blood
    tools/words.py --list            every sentence there is, as it stands in the code, with `{}` where something is put in
    tools/words.py --missing it      those that Italian lacks, by the file they are said in
    tools/words.py --fits it         draws every page in Italian and in English, and says what is cut off in the one and not in the other
    tools/words.py --fits marked     draws them so that what was translated can be told from what was not, and says what was not

What khorne says stands in the code in English, wherever it is said, and `core/language.blood` looks it up in `core/in_*.blood` right
before somebody gets to read it. So this goes through the code and finds what is for people. What only looks like that is in
`NOT_FOR_PEOPLE` below. To add a language, copy one of those files, and put it where `core/language.blood` names the others, and
into `LANGUAGES` here. The last two need build/khorne (tools/build.sh --dev), and take a minute or less for each language.
"""
import json
import math
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGUAGES = {"it": "italian", "de": "german", "es": "spanish", "fr": "french", "pt": "portuguese"}
# Tests, what is made up for pictures, and what speaks only to machines.
SKIPPED = r"_tests|demo|told|film|picture|package|emoji|formula|figure|forms|language|trove|habits|squire|in_(italian|german|spanish|french|portuguese)\.|prose\.|sift|draft"
# Sentences and words that nobody reads, or that are the same everywhere.
NOT_FOR_PEOPLE = r"""^\W*$|\{"|":|^\{\}[\W\d]*\{?\}?$|/api/|https?:|HTTP/|Sec-WebSocket|^--|^===|=== |^\\|\bcommand -v\b|^exec |^fetch\(|^\{\}fetch|^cd |^Exec=|^content-type|^Pages:$|^import |^\)|^, |^text = |^echo |^p=
^uint32|^BLOOD|^usage: khorne|^\{\} ms |^khorne \{\}\n$|^\{\} – khorne$|^khorne is (gone|among your programs now)|^agents$|^UklGR|^Output:$|^RIFF|^WAVE|^data$|^fmt
^(Hermes|Atlas|OpenAI|Groq|ElevenLabs|Mistral|Gemini|DeepInfra|xAI|Edge|Piper|KittenTTS|NeuTTS|MiniMax|English|Italiano|Deutsch|Español|Français|Português|Nederlands|Polski|Forge|Nobody Cares|KHORNE)$|^every (day at )?(\d+[ap]m|1h)$|^(weekdays at|every monday) 9am$|^in 1h$|^Hermes \{\}$|^\{\} has nothing for \{\}$|^\{\} for $
^(stop it|that's all|that is all|das ist alles|das war.s|auf wiedersehen|ya basta|eso es todo|c.est tout|au revoir|basta così|è tutto|é tudo|marked|MMMMMMMMMM)$|^files$|^\{\} token\{\}$|^\{\} chat\{\}$|^\{\} call\{\}$
^(Mon|Tue|Wed|Thu|Fri|Sat|Sun|January|February|March|April|May|June|July|August|September|October|November|December|Sunday|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday)$|^\{\} \{\}s?$|^1 \{\}$|^files\.\.\.$| files \.\.\.$|could not be added$
^(Issues|Timed Out|Failed)$|^\{\}/\{\}|^Content|^X-Hermes|^[a-z_]+=|^[a-z-]+: |\$0|\$1|^npx |^sudo |khorne\.desktop|^application/|^\{\} \{\}, \{\}$|^\{\}, \{\} \{\}$|^\{\} \{\} \{\}$|^\{\}, \{\}$|^\{\} and \{\}$|^\{\} · \{\}$|^\{\}: \{\}$|^\{\}, and \{\}$|^[A-Z][A-Z_]+$|^wait:|^word$|^Türkçe$"""
# What stands in the holes: `#` is a number, `@` a time, `&` names, `~` something khorne has said itself, `?` what it may have said,
# and `-` anything else.
KINDS = {
    "nothing since {}": "@", "next is {}, {}": "-@", "next {}, {}": "-@", "The next one is due {}": "@", "{} by {}, since {}": "~-@", "{} by your agents, since {}": "~@", "{} by your agent, since {}": "~@", "Earlier in {}": "@",
    "{} a day, most {}": "-~", "{} a week, most {}": "-~", "on {}": "@", "from {}": "@", "on weekdays at {}": "@", "every day at {}": "@", "every {} at {}": "@@", "{} ×{}": "~#", "went well {}": "@", "failed {}": "@", "{} ↑ and ↓ go through all of it.": "~", "{}. Hush": "~", "{}, {}. It picks one when it fits.": "~~", "{}, {} that come with Hermes": "~#", "{}, search to find one": "~", "{} wants the code it has sent you. {}": "~-",
    "What is there now could not be put away, so nothing was changed. {}": "?", "At work on {} things": "#", "Needs you {} times": "#", "Page {}": "#", "Line {}": "#", "Show all {}": "#", "used {} times": "#", "after {} steps": "#", "These are the newest {}. Search for words to find older ones.": "#",
    "{} read, {} written": "##", "On top of that {} tokens were read once more from what is kept of a chat, which is cheaper.": "#", "{} chats · {}": "#-", "Hermes takes {} pictures with a message at most": "#", "Hermes reads {} files for a message at most, so {} were left out. It can be told of their folder instead.": "##", "And {} before that.": "~", "The last one: {}": "@",
    "{} needs you": "&", "{} need you": "&", "{} is at work": "&", "{} are at work": "&", "{} is not connected": "&", "{} are not connected": "&", "{} are at it": "&", "{} sit down at the table": "&", "{} leave it": "&", "then {}": "&",
    "This is for {}": "&", "{} gives this to {}": "-&", "{} stay as they are: Hermes only keeps copies of what is in the folder of the chat.": "&", "{} were left alone: somebody else has changed them since.": "&", "Could not take back {}: {}": "&?",
    "{} out": "~", "{} running": "~", "{} it can fill in for you, and never reads": "~", "It has written down {}": "~", "{} it has written down about its work are gone for good.": "~", "{} it has written down about you are gone for good.": "~",
    "{} to get": "~", "{} within a day": "~", "It begins in {} at the latest.": "~", "It brings: {}.": "~", "Settings, {}": "~", "It needs a password that is in {}.": "~", "Using {}": "~", "Preparing {}": "~", "{} of {}": "##", "{} of {} files": "##", "{} of {} tools": "##", "{} of {} switched on": "##", "{} and {} more": "-#",
    "All agents get back the chats, memory, settings and keys they had then: {}. What has changed since is gone, but it is put into a backup of its own first. New skills and agents stay.": "@", "It is from: {}. It is gone for good.": "@", "To: {}. It goes on by itself, also when you close the window.": "@",
    "It understands {}": "?", "next {}": "@", "What you say goes to {}. Its key belongs under “Models and keys”.": "-", "Hermes {}, and {}": "-~", "{} times as much as before": "#", "{} to {}": "@@",
}
# These are said by their form and not looked for in a text, as others say much that looks like them.
BY_FORM = {"{} for {}", "read {}", "write {}", "edit {}", "find {}", "search {}"}
COUNTED = r" (skills|MCP servers|things|tools|changes|errors|warnings|backups|others|seconds|minutes|tokens|chats|calls|helpers|commands|messages|files|steps|pictures|documents|pages of the web|archives|recordings|days|hours|times|more|new answers|of them|ms|min|switched off|added|%|new files|have “)"
# Said by the code in a way this cannot see.
BESIDES = {
    "core/brief.blood": ["{} needs you", "{} need you", "{} is at work", "{} are at work", "{} is not connected", "{} are not connected", "{} of them", "{} uses {}"],
    "core/upkeep.blood": ["from {}", "1 token", "{} tokens", "1 chat", "{} chats", "1 call", "{} calls", "{} to {}", "today"],
    "core/thread.blood": ["{} ×{}", "Terminal", "Process", "Read File", "Write File", "Patch", "Search Files", "Web Search", "Web Extract", "Browser Navigate", "Delegate Task", "Memory", "Execute Code", "Image Generate", "Skill View", "Clarify", "Todo", "Vision Analyze", "Text To Speech", "read {}", "write {}", "edit {}", "find {}", "search {}"],
    "app/library_view.blood": ["Pictures", "Documents", "Code", "Sound and film", "Links", "Archives"],
    "app/window.blood": ["new", "need you", "needs you", "at work", "champions", "{} reads aloud", "Hush"],
    # What Hermes says when it asks for leave, those that are heard most. Whoever is to allow something should not have to guess.
    "core/link.blood": ["delete in root path", "recursive delete", "recursive delete (long flag)", "recursive delete of home directory", "recursive delete of system directory", "find -delete", "xargs with rm", "find -exec/-execdir rm",
        "stop/restart system service", "system shutdown/reboot", "force kill processes", "kill all processes", "overwrite system config", "overwrite system file via tee", "overwrite system file via redirection", "overwrite project env/config file",
        "pipe remote content to shell", "execute remote script via process substitution", "shell execution via heredoc", "chmod +x followed by immediate execution", "world/other-writable permissions", "recursive chown to root",
        "format filesystem", "disk copy", "SQL DROP", "SQL DELETE without WHERE", "SQL TRUNCATE", "package manager uninstall", "sudo with privilege flag (stdin/askpass/shell/list)",
        "git reset --hard (destroys uncommitted changes)", "git force push (rewrites remote history)", "git clean with force (deletes untracked files)", "git branch force delete",
        "docker restart/stop/kill (container lifecycle)", "docker/podman rm (container destruction)", "docker compose restart/stop/kill/down (container lifecycle)"],
    "core/pages.blood": ["paused", "next {}", "added", "official", "{}, trusted", "{}, verified", "set", "once",
        # What kinds of skills there are.
        "Autonomous AI agents", "Creative", "Data science", "Email", "Finance", "Gaming", "Home", "Media", "Note taking", "Office", "Productivity", "Research", "Smart home", "Social media", "Software", "Software development", "Web"],
    "core/heir.blood": ["It could not be fetched: {}", "It does not run on this computer: {}", "Its file could not be changed: {}", "It did not work: {}"],
    "core/voice_page.blood": ["every language"],
    "app/table.blood": ["at it", "next", "failed", "away", "passes", "stopped", "for the second time", "for the third time", "for the {}th time"],
    "app/upkeep_view.blood": ["error", "warning"],
}


def strings(text):
    """All literals of a file: where each begins, and what stands there, with `{}` for what is put in."""
    i, out, n = 0, [], len(text)

    def quoted(j):
        m = re.match(r"'(\\.|[^\\'])'", text[j:])
        return m.end() if m else 0

    def literal(i):
        j, said = i + 1, ""
        while text[j] != '"':
            c = text[j]
            if c == "\\":
                said += {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "$": "$"}.get(text[j + 1], text[j:j + 2])
                j += 2
            elif c == "$" and text[j + 1] == "{":
                depth, j = 1, j + 2
                while depth:
                    if quoted(j):
                        j += quoted(j)
                    elif text[j] == '"':
                        at = j
                        j, inner = literal(j)
                        out.append((at, inner))
                    else:
                        depth += {"{": 1, "}": -1}.get(text[j], 0)
                        j += 1
                said += "{}"
            elif c == "$" and re.match(r"[A-Za-z_]", text[j + 1]):
                j += re.match(r"\$\w+", text[j:]).end()
                said += "{}"
            else:
                said += c
                j += 1
        return j + 1, said
    while i < n:
        if text[i:i + 2] == "//":
            i = text.find("\n", i)
            if i < 0:
                break
        elif quoted(i):
            i += quoted(i)
        elif text[i] == '"':
            at = i
            i, said = literal(i)
            out.append((at, said))
        else:
            i += 1
    return out


def sentences():
    """What is for people, by the file it is said in."""
    none = [re.compile(x) for x in NOT_FOR_PEOPLE.split("\n")]
    out, known = {}, set()

    def take(name, said):
        if said not in known:
            known.add(said)
            out.setdefault(name, []).append(said)
    for f in sorted([*ROOT.glob("app/*.blood"), *ROOT.glob("core/*.blood")]):
        name = str(f.relative_to(ROOT))
        for said in BESIDES.get(name, []):
            take(name, said)
        if re.search(SKIPPED, f.name):
            continue
        text = f.read_text()
        for word in re.findall(r'\bcounted\([^"\n]*?"([^"]+)"\)', text):
            take(name, f"1 {word}")
            take(name, f"{{}} {word}s")
        for at, said in strings(text):
            line = text[text.rfind("\n", 0, at) + 1:text.find("\n", at)]
            before = text[max(0, at - 40):at]
            words = re.sub(r"\{\}", "", said)
            if not re.search(r"[A-Za-z]{2}", words) or not (re.match(r"[A-Z“]", said.strip()) or " " in said.strip() or "k.say(" in before):
                continue
            if "|" in said and name.endswith("vault_page.blood"):
                # What the fields of a form are called.
                for part in said.split(";"):
                    for x in part.split("|")[1:]:
                        if x:
                            take(name, x)
                continue
            if any(x.search(said) for x in none) or re.search(r'\bcounted\([^"\n]*?$', before) or "eprintln" in line or re.search(r"\b(split|contains|starts_with|ends_with|find|replace|opt_\w+|str_or|field|of_str)\($", before):
                continue
            take(name, said)
    return out


def kinds(form):
    n = form.count("{}")
    if form in KINDS:
        assert len(KINDS[form]) == n, form
        return KINDS[form]
    # What is counted, and at the end a reason, which is often one of khorne's own.
    out = ["#" if re.match(COUNTED, form[m.end():]) else "-" for m in re.finditer(r"\{\}", form)]
    return "".join(out[:-1]) + ("?" if re.search(r": \{\}$", form) else out[-1])


def dictionary(name):
    """What a language has, from its file."""
    f = ROOT / "core" / f"in_{name}.blood"
    pairs = [(a, b) for a, b in re.findall(r'^        ("(?:[^"\\]|\\.)*") => ("(?:[^"\\]|\\.)*")$', f.read_text(), re.M)]
    plain = lambda s: s[1:-1].replace("\\n", "\n").replace("\\t", "\t").replace('\\"', '"').replace("\\\\", "\\")
    return [(plain(a), plain(b)) for a, b in pairs]


# The made-up desks on which everything is seen once; see app/picture.blood.
PAGES = """home one away away-list many chat forge scribe question secret secret/key secret/code secret/lock secret/login search fresh
narrow group group/new group/table help birth heir/out heir/coming heir/ready heir/bar heir/seat speaking reading talk talk/speaks
library library/text library/picture library/find library/none carried composing peek palette projects places plan project project/list
jump beside undo undo/ask helpers overhear waits waits/changing held out save menu/chat menu/group menu/memory menu/effort menu/agents
menu/agent menu/thing menu/answers doubt/rename doubt/delete doubt/end""".split() + [f"setup-{x}" for x in """skills skills+ plugins
plugins+ tools connections connections+ routines routines+ models models+ voice safety passwords passwords+ memory self usage
usage/7-days log log/open updates updates/waits updates/going backups backups/going look look/find keys app""".split()]


def written(scene, box):
    """What stands on a page: for each text how wide and high its place is, how much it would need, how far it stands out, and itself."""
    f = Path(box) / (re.sub(r"\W", "_", scene) + ".txt")
    subprocess.run([ROOT / "build" / "khorne", "--demo", scene, "--shot", f, "--size", "1292x872"], capture_output=True, check=True)
    rows = [l.split("\t") for l in f.read_text().split("\n") if l.count("\t") == 7]
    return [([int(n) / 10 for n in r[2:7]], json.loads(r[7])) for r in rows]


def cut(row):
    """In which way a text is cut off, if it is."""
    (w, h, whole, line, out), _ = row
    if whole > w + 0.6 and h <= line + 0.4:
        return f"{whole:.0f} wide where there is room for {w:.0f}"
    # In several lines it needs more of them than there is room for.
    if w > 0 and whole > w and h > line + 0.4 and math.ceil(whole / w * 1.03) * line > h + line * 0.6:
        return f"{math.ceil(whole / w * 1.03)} lines where there is room for {h / line:.1f}"
    return f"stands out by {out:.0f}" if out > 2 else ""


def fits(code, only):
    """Whether everything fits in a language, or for `marked`, what is not translated."""
    made_up = "\n".join(s for f in [*ROOT.glob("core/demo*.blood"), ROOT / "app/picture.blood"] for _, s in strings(f.read_text())).lower()
    pages = [page + look for page in (only or PAGES) for look in ("", ":loud")]
    found = {}
    with tempfile.TemporaryDirectory() as box, ThreadPoolExecutor(16) as many:
        there = many.map(lambda page: written(f"{page}:{code}", box), pages)
        plain = many.map(lambda page: written(page, box) if code != "marked" else [], pages)
        for page, here, english in zip(pages, there, plain):
            if code == "marked":
                for _, text in here:
                    # Names, and what the made-up agents have said, stay as they are.
                    if ("¿" in text or not re.search("[‹›]", text)) and re.search(r"[A-Za-z]{2}", text) and not re.fullmatch(r"[~…]?[\w./+:-]*/[\w./+:-]*", text) and text.strip("¿?").lower() not in made_up:
                        found.setdefault(text, page)
                continue
            # What is cut off in English as well is meant to be, as the end of a long title.
            same = len(here) == len(english)
            for i, row in enumerate(here):
                if (how := cut(row)) and not (cut(english[i]) if same else any(row[1] == e[1] for e in english)):
                    found.setdefault(row[1], f"{page}: {how}")
    for text, where in found.items():
        print(f"    {text!r} ({where})")
    print(f"{code}: {len(found)} on {len(pages)} pages")
    return bool(found)


def main():
    if "--fits" in sys.argv:
        code, *only = sys.argv[sys.argv.index("--fits") + 1:]
        return int(fits(code, only))
    said = sentences()
    all_ = [s for x in said.values() for s in x]
    if "--list" in sys.argv:
        for name, x in said.items():
            print(f"## {name}")
            print("\n".join(s.replace("\n", "\\n") for s in x))
        return 0
    if "--missing" in sys.argv:
        has = {a for a, _ in dictionary(LANGUAGES[sys.argv[sys.argv.index("--missing") + 1]])}
        for name, x in said.items():
            if lacks := [s for s in x if s not in has]:
                print(f"## {name}")
                print("\n".join(s.replace("\n", "\\n") for s in lacks))
        return 0
    # The longer ones are tried first, as they say more exactly what they are.
    forms = sorted((s for s in all_ if "{}" in s and s not in BY_FORM), key=lambda s: (-len(s.replace("{}", "")), s))
    quote = lambda s: '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("\n", "\\n").replace("\t", "\\t") + '"'
    # A form with few words of its own, and with room for anything, could also be the beginning of what somebody else has said.
    short = lambda s: str(len(re.findall(r"[A-Za-z]", s.replace("{}", ""))) < 9 and any(k in "-&~?" for k in kinds(s))).lower()
    lines = "\n".join(f"    ({quote(s)}, \"{kinds(s)}\", {short(s)})" for s in forms)
    (ROOT / "core" / "forms.blood").write_text("/// What khorne says with something put into it. Written by tools/words.py; see there what stands in the holes. The last\n/// thing says whether it is so short that others could say something like it.\nnamespace hermes\n\n" f"const FORMS: [(str, str, bool); {len(forms)}] = [\n{lines}\n]\n")
    print(f"{len(all_)} sentences, {len(forms)} of them with something put in")
    bad = False
    for code, name in LANGUAGES.items():
        pairs = dictionary(name)
        has = [a for a, _ in pairs]
        lacks, extra, twice = [s for s in all_ if s not in {*has}], [a for a in has if a not in {*all_}], sorted({a for a in has if has.count(a) > 1})
        holes = lambda s: sorted(re.findall(r"\{\d?\}", s))
        end = lambda s: s[-1] if s[-1] in ".?:…" else ""
        odd = [a for a, b in pairs if len(holes(a)) != len(holes(b)) or any(h != "{}" for h in holes(b)) and sorted(holes(b)) != [f"{{{i + 1}}}" for i in range(len(holes(b)))] or end(a) != end(b) or a.count("|") != b.count("|")]
        print(f"{code}: {len(has)} known, {len(lacks)} missing, {len(extra)} left over" + (f", {len(twice)} twice" if twice else "") + (f", {len(odd)} that cannot be right" if odd else ""))
        for what, x in (("missing", lacks), ("left over", extra), ("twice", twice), ("odd", odd)):
            for s in x[:0 if "--quiet" in sys.argv else 12]:
                print(f"    {what}: {s!r}")
        bad |= bool(lacks or extra or twice or odd)
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())

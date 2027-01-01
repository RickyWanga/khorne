<img src="assets/banner.webp" alt="khorne: every agent a champion">

khorne is a desktop app for [Hermes](https://github.com/NousResearch/hermes-agent) agents, made for people who have
more than one. Every agent is a champion, and you see at a glance who is at work and who needs you.

![The first page: Hermes is at work, Forge asks for leave, Scribe is at rest](assets/home.webp)

*This is the loud look; there is a [quiet one](#quiet-or-loud-by-night-or-by-day), too, with which khorne begins. The pictures show made-up agents.*

It is written in [Blood](https://github.com/anomalyco/blood) and draws everything itself on the graphics card. There is
no browser inside: [it is one file of 12 MB](#get-it). It works with the Hermes that is already on the computer, and shares
its agents, chats, skills and settings with every other way you use them.

## Next to Hermes Desktop

| | khorne | Hermes Desktop | |
|---|--:|--:|--:|
| Everything is on the screen after | 0.5 s | 1.3 s | 2.7 × |
| Memory | 101 MB | 664 MB | 6.6 × |
| Processes | 1 | 13 | |
| Size on the disk | 27 MB | 338 MB | 13 × |

Both had the same Hermes and the same chats, and a window as large as the screen; the numbers are medians of five starts
each, in turn, on one computer (Core Ultra 9 275HX, GNOME on Wayland, khorne 0.6.3, Hermes Desktop built from
its newest code of 30 December 2026, which is a little ahead of 1.1.2). It has become much faster: 1.1.1 still took 3.3 s. Since 1.1.2 it
opens at once and no longer waits behind a loading screen. Memory is that of all processes, without what is on the graphics card.
What they share with other programs, such as its driver, is divided among all that use it, so both need less when more is open.
[`tools/compare.py`](tools/compare.py) measures all of it again on yours.

Hermes Desktop also does more. What khorne lacks is [further down](#what-it-does-not-do-yet).

## Quiet or loud, by night or by day

khorne begins with its quiet look. It has no engravings to speak of and nothing that shouts. The first page says in words what
there is to do, the agents are behind one name, and the chat has all the room. It began with a mockup by
[Christian Lutz](https://x.com/chrislutzxy):

![A chat in the quiet look: a list at the left, and the words in the middle](assets/plain.webp)

The loud one is in the settings (`Ctrl ,`), under *Look*, and most pictures here show it. It is loud where you choose, on the
first page and beside your chats, and calm where you read and write. Each can be dark or light, or as the computer is:

![Both looks in the light: a quiet chat on white, and the posters in print](assets/light.webp)

Whose champion is whose can be set there as well. An agent with a picture of its own can be engraved after that.

## What it does

- **A first page for all agents.** Who needs you comes first, and gets an answer right there. Below that is what came in and
  how it begins, what each agent is doing at this moment, down to the command, and what is planned next. In the loud look each
  agent has a poster there instead, in the color of how it is. A button that has only just come to be under the pointer does not
  count, so nothing is allowed by accident. `Ctrl J` goes from one that needs you to the next.
- **Agents are places.** Step inside, and the others stay at your side, small. The list belongs to the agent you are
  with, so nothing is mixed up. Branch a chat to try it another way, and the branch stands below the chat it comes from, as in
  a tree.
- **What was done stands in the margin**, next to the words it led to. A click shows all of it. What is still to do stands
  above the message, and how far it is; a goal or a loop can be paused, changed or ended there. What an agent thinks is seen
  while it does, and can stay above its answer.
- **What was done can be undone.** Beside the chat stands what each of your messages has changed in your files. Take
  it back, all or a single file, and what was said since as well if you like. Any file can be seen as it was before, with what
  has become of it since, and one of its older versions can take its place again.
- **Git, where the work is.** Next to that is what the whole folder has to commit. Have your agent find the line for it, commit,
  push, ask on GitHub for it to be taken over, or give a branch a folder of its own, in which another chat goes on. Nothing is
  pushed unless you press the button for it, a new file with keys in it is left out until you pick it, and what you take back
  goes into the trash.
- **You can lend a hand.** Files and skills are changed right where you read them, in their colors, with a way back for every
  step. When an agent writes the same file meanwhile you are told, and say whose it is to be.
- **Helpers are not out of sight.** When an agent sends some out, or leaves a command running, you see what each is doing at
  this moment. Look over its shoulder, tell it something, or call it back.
- **Work has a name.** A project is a folder, or several, with everything that is said there. Look at one, and khorne
  is about nothing else: its chats, its routines and its folders. A chat begins in the folder you choose.
- **Several at one table.** In a group your agents talk with you and with each other. Each one reads what the others have
  said, adds what is missing, and is silent when there is nothing to add. Name one with `@`, and only that one answers. Who
  is at work, who is next and who needs you stands above it.
- **A library of all they have made:** pictures, papers, tables, code, sounds, films and links, out of every chat there ever
  was, day by day, and each looks like what is in it. A click shows it beside the others, and another one goes to where it
  was made.
- **Speak instead of writing.** Hold `Ctrl T` while you speak, have an answer read to you, or talk with an agent, and
  nobody has to type until you have had enough. Who writes it down and whose voice it is can be chosen for each agent. Both
  can be this computer.
- **A viewer beside the chat** for what an agent has made: changes line by line, Markdown, code, tables, pictures, PDF
  and HTML. It follows along while the file changes. Mark some lines of it, and ask about just these. The files of the folder and
  terminals are there, too.
- **On paper.** A report or a whole chat becomes a PDF or a Word document, set like something that was printed, or a page for
  any browser.
- **Everything by its name.** `Ctrl K` finds chats, agents, things to do, and words in everything that was ever said,
  and goes to that very message. `Ctrl F` finds them in the open chat, and marks at the edge of a long one lead to each thing you
  have said in it.
- **Chats go on anywhere.** What is said on the phone or in a terminal shows up as it happens. What you have begun with Claude
  Code or Codex on this computer can be read, and gone on with. Those that were put away come back.
- **It is there when its window is not.** With a sign in the tray if you like, and with notes that can be answered right where
  they come up. A key opens a small window from anywhere: ask, read, and go back to what you were doing. “Hey Hermes” does so
  as well once you allow it. While an agent is at work the computer stays awake.
- **One place for all settings**, `Ctrl ,`. Those of your agents: skills, plugins, tools, MCP servers and routines, ready-made
  ones too, or begun by whoever calls an address; models, also on this computer, several accounts that take over from each
  other, and who goes on when a model cannot be reached; what they may do without asking, and whether their commands run here,
  in a box or on another computer; what they remember, here and elsewhere, a map of what they have learned, and how they should
  be. And those of khorne, with its keys and its fonts. Whatever you look for is found there by its name, and a click goes from
  one agent to the next. Or ask an agent to change one: its switch stands in the answer. An agent you seldom need can be out of
  sight, and still tells you when it needs you.
- **What is secret stays secret.** When an agent needs your password, a key or a code, it asks you, and you give it past the
  agent: the model does not get to read it, and it is not in the chat. Logins, cards and addresses are filled in on pages of
  the web the same way.
- **And what keeps them going.** What each agent has used, day by day, what that costs, how much is left of your plans, and
  what fills the memory of a chat. Its log, which can be searched, and read even when Hermes does not start; with one click the
  agent is asked about what broke. How Hermes is, and a button that starts it anew. Its updates, with what is new in them.
  Backups, which bring everything back to how it was, and one file with all that a single agent is.
- **Commands, skills and files** with `/` and `@`, files dropped on the window, pictures from the clipboard, another model or
  a longer think for any chat. Models stand below whoever offers them, with what is left of your plan there. While an agent
  is at work `/steer` tells it something, `/btw` asks something beside the conversation, and `/bg` begins another chat. What
  you send meanwhile waits for its turn, and can be changed until then.
- **Your language.** The window speaks English, Italian, German, Spanish, French, Portuguese, Russian, Arabic, Japanese, and
  Chinese in both ways of writing it, whichever the computer does. In Arabic all of it is read from right to left, and code and
  names within it are not. You can write in every other language as well: what an input method puts together stands in the
  message while you do.

`F1` shows all keys.

![A group of three agents about moving house. One of them asks for leave to send a mail](assets/group.webp)

![The library: pictures, papers, code, a table, sounds and links that were made today and yesterday](assets/library.webp)

![The settings: the skills of an agent, each with a switch, and beside them everything else](assets/setup.webp)

![What an agent has used in thirty days, next to what the others have used](assets/usage.webp)

![A chat, with the report it led to beside it](assets/chat.webp)

![A project, in the quiet look: what is new in it, who is at work, its folders and its routines](assets/project.webp)

![What an agent has changed, with a way back, and the same window in Italian](assets/undo.webp)

![Git beside a chat: two of three files are about to be committed, with a line about them, and a branch has a folder of its own](assets/git.webp)

<p align="center"><img src="assets/small.webp" width="400" alt="The small window that a key opens from anywhere: a question to Hermes, and the answer below it"></p>

![The window in Japanese, and in Arabic, which is read from right to left](assets/tongues.webp)

## Get it

It runs on Linux with Wayland and a graphics card that knows Vulkan, and needs Hermes on the same computer. All of it is in
[one file](https://github.com/RickyWanga/khorne/releases/latest/download/khorne-x86_64.AppImage):

```sh
curl -fLO https://github.com/RickyWanga/khorne/releases/latest/download/khorne-x86_64.AppImage
chmod +x khorne-x86_64.AppImage
./khorne-x86_64.AppImage
```

It offers to put itself among your programs, or does so without asking with `--install`; `khorne --remove` takes it away
again. When there is a newer one it says so, and fetches it if you like: it is checked against what was published, tried, and
only then put in the place of the old one. [What is new](NEWS.md) is written down for each version.

It is for x86-64, and for systems of 2022 or later: Ubuntu 22.04, Debian 12, Fedora 36, and whatever came after them. If it
says something about FUSE, install `fuse3`. Where it was made can be checked with
`gh attestation verify khorne-x86_64.AppImage -R RickyWanga/khorne`.

To look at it without Hermes, there are made-up agents: `./khorne-x86_64.AppImage --demo home`, or `--demo home:loud` for the loud look.

### Or build it

That takes

- [Blood](https://github.com/anomalyco/blood) 0.0.23, in `~/.blood`. If you have a newer one, it asks whether it may
  fetch that
- Clang 19 or newer, `patch`, and [wgpu-native](https://github.com/gfx-rs/wgpu-native/releases) unpacked in
  `~/.local/wgpu-native` (or wherever `WGPU_NATIVE` says)
- the headers of Wayland, xkbcommon, Fontconfig, FreeType and HarfBuzz

[The website](https://khorne.rickywanga.com/#get) has all of that as commands for Arch, Fedora and Ubuntu.

```sh
tools/build.sh                 # makes build/khorne-release
build/khorne-release

tools/install.sh               # or: puts it below ~/.local, with an icon and an entry among the programs
tools/install.sh --remove      # and takes it away again

tools/release.sh               # makes the one file, in a container
```

### What it uses

These programs are used when they are there, each for one thing: `python3` (searching what was said, and the library), `git`
(changes), `gh` (asking on GitHub for a branch to be taken over), `curl` or `wget` (the next khorne; counting installations takes
`curl`), `pdftoppm` (reading PDF), `rsvg-convert` (SVG), Chromium, Chrome, Brave or Edge (HTML, and making a PDF), `pandoc` (making a
Word document; LibreOffice does both, though not as well), `ffmpeg` (what a film or a sound looks like in the library), `zenity`
(choosing files), `wl-paste` (pasting pictures), `gio` (the trash), `systemd-inhibit` (staying awake), `setsid` (backups that go
on when the window is closed), `ssh` (trying another computer before commands run there), `xdg-open`. The microphone and the
loudspeaker are reached through PipeWire or PulseAudio.

Notes, the tray and the key from anywhere are up to the desktop. GNOME shows a tray with the extension AppIndicator. A desktop that
gives programs no keys can give one to `khorne --ask`, which opens the small window; `khorne --wait` begins without a window.
Chinese, Japanese and Korean are set in the fonts of the computer: Noto Sans CJK or Source Han Sans, and their serifs, look best.

If the window stays empty, `khorne --check` says what of Hermes can be reached.

## What leaves your computer

Nothing about you, your agents or your chats does so through khorne. What agents say goes wherever you have told Hermes, and
so does what you say to them: the page *Voice* of an agent tells where that is. The microphone is open while you see that it
is, and at no other time, unless you turn on “Hey Hermes”: then it listens for these two words all the time, which is done on
this computer, and nothing of it is kept. A memory elsewhere gets what is said, if you add one, and khorne shows what it says about
that before. What is pushed, or asked for on GitHub, is what you have pressed the button for. While you look at the changes of
a branch that is there, `gh` asks GitHub whether it is to be taken over by now.

khorne asks GitHub whether there is a newer one, when it is opened and once a day after that. There is a switch for it in the
settings, and `KHORNE_NO_UPDATE=1` does the same.

Installations are counted: once per version khorne tells its maker the version, "linux", and a random number that it made up for
itself. It says so on the window before anything is sent. To turn it off, press *Turn it off* there, use the switch in the
settings, or set `KHORNE_NO_PING=1` or `DO_NOT_TRACK=1`. [What is sent and what is kept](telemetry/README.md) is written down, and
so is the program that counts.

## What it does not do yet

Hermes Desktop can do these, and khorne cannot:

- Anything but Linux with Wayland, Hermes on another computer, and screen readers.
- Setting up Telegram and the like. Chats from there are shown.
- A browser in the window, and the screen of an agent.
- The Kanban board, and connected apps.
- Two chats side by side.

And of what it does:

- PDF and HTML are shown as pictures: their text cannot be selected.
- What Hermes, a skill or a plugin says about itself is in English, whichever language the window speaks.
- Files can be taken back only when they are in the folder of the chat, and from the first chat on that began after Hermes was
  told to keep copies.
- Displays with fractional scaling were not tried.

## How it is made

```
core/    talks to Hermes, and decides what everything means. It has no window, but tests.
app/     the window
assets/  the champions and the fonts, which are built into the program
design/  the mockups all of this follows, for a browser
film/    a film about it, with a voice and music, which is a program as well
site/    its website, https://khorne.rickywanga.com
tools/   building, and trying it out
telemetry/   counts how often khorne was installed
```

Blood's `ui` is fetched into `pkg/` by `tools/vendor-ui.sh`, with a patch: GNOME gives Wayland windows no frame, `ui` had
none of its own, text needed fonts for more than two scripts, and could only be read from left to right, the posters needed
slanted pictures, and it turned away input methods, and files dropped on a window.

```sh
blood test core && blood test app

tools/robot.py                 # uses khorne like a person would, on a screen nobody sees

tools/sandbox.py start         # a Hermes with made-up agents and a made-up model, to try something on it yourself
tools/sandbox.py stop
```

The robot clicks, types, speaks and scrolls through more than a hundred and fifty scenes, in both looks and in Arabic as well,
and compares what is on the window with what should be, in about five minutes, or ten when it is given only a few threads. It has such a Hermes of its own, and touches neither yours nor
your microphone or loudspeaker: a sandbox has its own `hermes` command, an update of it is made up, and what the two say to each
other are tones, one for each letter.

### In another language

What khorne says stands in the code in English, where it is said. `core/in_italian.blood` and its like have it in the other
languages, one line for each sentence, and they are looked up right before somebody gets to read them. So a sentence that
nobody has translated is still there, in English.

```sh
tools/words.py                 # says what a language lacks, and what cannot be right
tools/words.py --fits it       # draws every page in it, and says what does not fit
tools/robot.py talks:ar        # plays a scene in it
build/khorne --demo chat:it --shot chat.png        # a picture of a page
```

Where a word changes with how many there are, its forms stand side by side: `{} файл|{} файла|{} файлов`.

If something sounds wrong in your language, change that line. For a new one, copy one of these files; `core/language.blood` and
`tools/words.py` name them all.

## Where the champions come from

They are engravings by Hendrick Goltzius: *The Roman Heroes*, Haarlem, 1586. The Metropolitan Museum of Art gave its
pictures of them to everybody. Horatius Cocles held a bridge alone, Mucius Scaevola put his hand into the fire, Marcus
Curtius rode into the abyss, and Publius Horatius won a fight of one against three. They do well with cron jobs.

## No gods, only progress

<img src="assets/seal.webp" width="280" alt="khorne’s seal: a young man with long dark hair and one tear of blood. Around him stands: No gods, only progress.">

This is khorne’s seal. [`design/seal/`](design/seal) has it as a drawing, and what makes it.

khorne was built using [R3 Code](https://github.com/RickyWanga/r3code-releases).

khorne is under the [MIT license](LICENSE). What comes from others is in [NOTICES.md](NOTICES.md). It is an independent
project, and not made or endorsed by Nous Research.

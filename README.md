<img src="assets/banner.webp" alt="khorne: every agent a champion">

khorne is a desktop app for [Hermes](https://github.com/NousResearch/hermes-agent) agents, made for people who have
more than one. Every agent is a champion, and its state is its color: **dark** at rest, **blood** at work, **bone**
when it needs you. You can tell from across the room who is waiting.

![The first page: Hermes is at work, Forge asks for leave, Scribe is at rest](assets/home.webp)

*The pictures show made-up agents.*

It is written in [Blood](https://github.com/anomalyco/blood) and draws everything itself on the graphics card. There is
no browser inside: it is one program of 9 MB and a library for the graphics card of the same size. It is open in less
than half a second, and does next to nothing while you do nothing. It works with the Hermes that is already on the
computer, and shares its agents, chats and models with every other way you use them.

## Quiet or loud

The quiet look is the default. The other one is in the settings (`Ctrl ,`), and is not for libraries:

![The first page in the loud look: a poster for each agent](assets/loud.webp)

Whose champion is whose can be set there as well. An agent with a picture of its own can be engraved after that.

## What it does

- **A first page for all agents.** What each one is doing right now, what needs you, what came in while you were away,
  and what is planned next. Leave to run a command is given or refused right there. A button that has only just come to
  be under the pointer does not count, so nothing is allowed by accident.
- **Agents are places.** Step inside, and the others stay at your side, small. The list belongs to the agent you are
  with, so nothing is mixed up.
- **What was done stands in the margin**, next to the words it led to. A click shows all of it.
- **A viewer beside the chat** for what an agent has made: changes line by line, Markdown, code, tables, pictures, PDF
  and HTML. It follows along while the file changes. The files of the folder and a terminal are there, too.
- **Everything by its name.** `Ctrl K` finds chats, agents, things to do, and words in everything that was ever said,
  and goes to that very message.
- **Chats go on anywhere.** What is said on the phone or in a terminal shows up as it happens.
- **Commands, skills and files** with `/` and `@`, pictures from the clipboard, another model or a longer think for any
  chat.

`F1` shows all keys.

![A chat, with the report it led to beside it](assets/chat.webp)

## Start it

It runs on Linux with Wayland and a graphics card that knows Vulkan. It needs Hermes, and to be built:

- [Blood](https://github.com/anomalyco/blood) 0.0.23, in `~/.blood`
- Clang, and [wgpu-native](https://github.com/gfx-rs/wgpu-native/releases) unpacked in `~/.local/wgpu-native` (or
  wherever `WGPU_NATIVE` says)
- the headers of Wayland, xkbcommon, Fontconfig, FreeType and HarfBuzz

```sh
tools/build.sh                 # makes build/khorne-release
build/khorne-release

tools/install.sh               # or: puts it below ~/.local, with an icon and an entry among the programs
tools/install.sh --remove      # and takes it away again
```

To look at it without Hermes, there are made-up agents: `build/khorne-release --demo home`, or `--demo home:loud`.

These programs are used when they are there, each for one thing: `python3` (searching what was said), `git` (changes),
`pdftoppm` (PDF), `rsvg-convert` (SVG), Chromium, Chrome, Brave or Edge (HTML), `zenity` (choosing files), `wl-paste`
(pasting pictures), `notify-send` (telling you when an agent is done), `xdg-open`.

If the window stays empty, `khorne --check` says what of Hermes can be reached.

## What it does not do yet

- Anything but Linux with Wayland.
- Input methods, as for Chinese or Japanese. Dead keys work.
- Dropping files on the window. *Attach* below the message and `@` do the same.
- Screen readers.
- Hermes on another computer, group chats, and Hermes' settings.
- PDF and HTML are shown as pictures: their text cannot be selected.
- Displays with fractional scaling were not tried.

## How it is made

```
core/    talks to Hermes, and decides what everything means. It has no window, but tests.
app/     the window
assets/  the champions and the fonts, which are built into the program
design/  the mockups all of this follows, for a browser
film/    a film about it, with a voice and music, which is a program as well
tools/   building, and trying it out
```

Blood's `ui` is fetched into `pkg/` by `tools/vendor-ui.sh`, with a small patch: GNOME gives Wayland windows no frame,
`ui` had none of its own, text needed fonts for more than two scripts, and the posters needed slanted pictures.

```sh
blood test core && blood test app

tools/sandbox.py start         # a Hermes of its own, with made-up agents and a made-up model
tools/robot.py                 # uses khorne on it like a person would, on a screen nobody sees
tools/sandbox.py stop
```

The robot clicks, types and scrolls through some fifty scenes in both looks, and compares what is on the window with
what should be. Neither touches your own Hermes.

## Where the champions come from

They are engravings by Hendrick Goltzius: *The Roman Heroes*, Haarlem, 1586. The Metropolitan Museum of Art gave its
pictures of them to everybody. Horatius Cocles held a bridge alone, Mucius Scaevola put his hand into the fire, Marcus
Curtius rode into the abyss, and Publius Horatius won a fight of one against three. They do well with cron jobs.

khorne is under the [MIT license](LICENSE). What comes from others is in [NOTICES.md](NOTICES.md). It is an independent
project, and not made or endorsed by Nous Research.

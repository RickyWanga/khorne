<img src="assets/icon.svg" width="96" height="96" alt="">

# khorne

A desktop app for [Hermes](https://github.com/NousResearch/hermes-agent) agents, made for people who have more
than one. It is written in [Blood](https://github.com/anomalyco/blood) and draws everything itself on the
graphics card: no browser inside, one program of 8 MB and a library for the graphics card. It works with the Hermes that is already on the
computer and shares its agents, chats and models with every other way you use them.

![The first page](assets/home.webp)

*The pictures show made-up agents.*

## What it does

- **Agents are places.** A rail on the left has one spot for each agent. The list beside it belongs to the one
  you picked, so nothing is mixed up; "All" is a place too.
- **A first page for all of them.** What each agent is doing right now, what needs you, what came in while you
  were away, and what is planned next. Leave to run a command is given or refused right there.
- **Everything by its name.** `Ctrl K` finds chats, agents, things to do, and words in everything that was ever
  said, and goes to that very message.
- **A viewer beside the chat** for what an agent has written: changes line by line, Markdown, code, tables,
  pictures, PDF and HTML. It follows along while the file changes. The files of the folder and a terminal are
  there as well.
- **Chats go on anywhere.** What is said on the phone or in a terminal shows up as it happens.
- **Commands, skills and files** with `/` and `@`, pictures from the clipboard, another model or a longer think
  for any chat.

`F1` shows all keys.

![A chat](assets/chat.webp)

## Start it

It runs on Linux with Wayland and a graphics card that knows Vulkan. It needs Hermes, and:

- [Blood](https://github.com/anomalyco/blood) 0.0.23, in `~/.blood`
- Clang, and [wgpu-native](https://github.com/gfx-rs/wgpu-native/releases) unpacked in `~/.local/wgpu-native`
  (or wherever `WGPU_NATIVE` says)
- the headers of Wayland, xkbcommon, Fontconfig, FreeType and HarfBuzz

```sh
tools/build.sh                 # makes build/khorne-release
build/khorne-release

tools/install.sh               # or: puts it below ~/.local, with an icon and an entry among the programs
tools/install.sh --remove      # and takes it away again
```

These programs are used when they are there, each for one thing: `python3` (searching what was said), `git`
(changes), `pdftoppm` (PDF), `rsvg-convert` (SVG), Chromium, Chrome, Brave or Edge (HTML), `zenity` (choosing
files), `wl-paste` (pasting pictures), `notify-send` (telling you when an agent is done), `xdg-open`.

If the window stays empty, `khorne --check` says what of Hermes can be reached.

## What it does not do yet

- Input methods, as for Chinese or Japanese. Dead keys work.
- Dropping files on the window. The `+` below the message and `@` do the same.
- Screen readers.
- Hermes on another computer, group chats, and Hermes' settings.
- PDF and HTML are shown as pictures: their text cannot be selected.
- Displays with fractional scaling were not tried.

## How it is made

```
core/    talks to Hermes, and decides what everything means. It has no window, but tests.
app/     the window
tools/   building, and trying it out
```

Blood's `ui` is fetched into `pkg/` by `tools/vendor-ui.sh`, with a small patch: GNOME gives Wayland windows no
frame, `ui` had none of its own, and text needed fonts for more than two scripts.

```sh
blood test core && blood test app

tools/sandbox.py start         # a Hermes of its own, with made-up agents and a made-up model
tools/robot.py                 # uses khorne on it like a person would, on a screen nobody sees
tools/sandbox.py stop
```

The robot clicks, types and scrolls through some forty scenes, and compares what is on the window with what
should be. Neither touches your own Hermes.

See [NOTICES.md](NOTICES.md) for what comes from others.

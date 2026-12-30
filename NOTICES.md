# Notices

khorne is an independent project. It is not affiliated with Nous Research, who make Hermes, nor with Games Workshop, in
whose games Khorne is a name as well. Some of what it contains comes from others.

## The champions

`assets/champions/` was made from four engravings by Hendrick Goltzius, *The Roman Heroes*, 1586. The pictures are those
of [The Metropolitan Museum of Art](https://www.metmuseum.org/art/collection/search/343570), objects 343570 to 343573,
which it has dedicated to the public domain (CC0).

## The seal

The figure in `design/seal/`, `assets/seal.webp` and on the website was made with an image model,
[WAI-illustrious-SDXL](https://civitai.com/models/827184) v17, and worked over. Its maker allows the pictures it makes to be
used, and sold as well; the license of the model it is based on (Fair AI Public License 1.0-SD) does not cover them. The
letters are those of Noto Serif Display, The Noto Project Authors (SIL Open Font License 1.1). The model is not part of this
repository.

## Fonts

They are under the SIL Open Font License 1.1, reduced to what is needed, and built into the program.

| Files in `assets/fonts/` | Font | License |
|---|---|---|
| `league.ttf` | League Gothic, The League Gothic Project Authors | `OFL-leaguegothic.txt` |
| `hanken-*.ttf` | Hanken Grotesk, The Hanken Grotesk Project Authors | `OFL-hankengrotesk.txt` |
| `geistmono.ttf` | Geist Mono, The Geist Project Authors | `OFL-geistmono.txt` |
| `fell-italic.ttf` | Khorne Hand, after a font by Igino Marini | `OFL-imfellenglish.txt` |
| `cyrillic-regular.ttf`, `-medium`, `-strong`, `-italic` | Khorne Cyrillic, after Commissioner, The Commissioner Project Authors | `OFL-commissioner.txt` |
| `cyrillic-head.ttf` | Khorne Cyrillic Head, after Sofia Sans Extra Condensed, The Sofia Sans Project Authors | `OFL-sofiasans.txt` |
| `cyrillic-fell.ttf` | Khorne Cyrillic Fell, after Old Standard, The Old Standard Project Authors | `OFL-oldstandard.txt` |
| `arabic-regular.ttf`, `-medium`, `-strong` | Khorne Arabic, after a font by IBM Corp. | `OFL-ibmplexsansarabic.txt` |
| `arabic-head.ttf` | Khorne Arabic Head, after Lalezar, The Lalezar Project Authors | `OFL-lalezar.txt` |
| `arabic-fell.ttf` | Khorne Arabic Fell, after Amiri, The Amiri Project Authors | `OFL-amiri.txt` |

[`tools/letters.py`](tools/letters.py) makes those for Cyrillic and Arabic, and says what is changed. Chinese and Japanese are set in the fonts
of the computer; none of them comes along.

Those of the mockups are in `design/type/`, with their license.

## The film

What is said in `film/voice/` was spoken by [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) (Apache License 2.0), in a
voice that was made up from a description and is nobody's. The film is drawn by
[Bloodshot](https://github.com/anomalyco/bloodshot) (MIT), and its large letters are those of Noto Serif, The Noto
Project Authors (SIL Open Font License 1.1). Neither is part of this repository.

## agentblood

`core/prose.blood`, `core/draft.blood`, their tests and `tools/vendor-ui.sh` come from
[agentblood](https://github.com/phil65/agentblood); the window's main loop and the way the transcript is
drawn follow it.

```
MIT License

Copyright (c) 2026 Philipp Temminghoff

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Blood

`tools/vendor-ui.sh` fetches [Blood](https://github.com/anomalyco/blood)'s packages `ui` (with `ui.terminal`), `vt`,
`pty` and `abi` into `pkg/`, with their license. They are not part of this repository. `tools/ui.patch` changes `ui`,
and quotes a few of its lines.

## In the finished program

The AppImage contains more than this repository does. The conditions of all of it are inside, in `usr/share/doc/khorne`
(`khorne-x86_64.AppImage --appimage-extract` lays it open).

- [wgpu-native](https://github.com/gfx-rs/wgpu-native), Apache License 2.0 or MIT: the library that talks to the graphics card.
- Parts of [Blood](https://github.com/anomalyco/blood), MIT: its standard library and the packages named above, with what these
  contain from others.
- The [runtime](https://github.com/AppImage/type2-runtime) that starts an AppImage, MIT, by the AppImage project. It contains
  libfuse (LGPL 2.1), squashfuse (BSD 2-Clause), Zstandard (BSD 3-Clause) and zlib.

## Wayland

`tools/wayland/` is what `wayland-scanner` makes of `text-input-unstable-v3.xml` and `xdg-activation-v1.xml` from
[wayland-protocols](https://gitlab.freedesktop.org/wayland/wayland-protocols), so that nobody needs these to build
khorne. The first is copyright 2012, 2013 Intel Corporation, 2015, 2016 Jan Arne Petersen, 2017, 2018 Red Hat, Inc., 2018
Purism SPC, and the second 2020 Aleix Pol Gonzalez and Carlos Garnacho; their license stands in each file.

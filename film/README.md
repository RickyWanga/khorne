# The film

79 seconds about khorne, with a voice and music. Like khorne it is a program written in Blood; it is drawn and mixed by
[Bloodshot](https://github.com/anomalyco/bloodshot).

| | |
|---|---|
| `main.blood` | What is seen. The clock at the top says when each shot and each line begins |
| `sound.blood` | What is heard: music that the program plays itself, a few sounds, and the mix with the voice |
| `lines.txt`, `voice/` | What is said, and each line of it spoken |
| `takes/`, `takes.sh` | What khorne does in the recordings, and how they are made |
| `pictures.py` | The mark and the letters |
| `titles.py` | Writes subtitles, from the lines and the clock |
| `make.sh` | Makes the film from all of this |

The windows in it are khorne itself, with made-up agents. `khorne --demo SCENE --film SCRIPT` moves the mouse, types,
and lets agents talk as the script says, and writes out sixty pictures for each second of it. It takes as long as it
needs for them, so the film shows every one, and the same ones each time.

The race is another matter: that is how khorne and Hermes Desktop really opened, one after the other, while
[`tools/compare.py`](../tools/compare.py) measured them. The numbers in the film are its numbers. They stand at the top
of `main.blood`, and have to be changed there when the two are filmed anew.

## To make it

It needs what [khorne needs](../README.md#start-it), and

- a checkout of Bloodshot (it was made with `fa47898`)
- FFmpeg, `rsvg-convert`, and Python with fontTools
- [Noto Serif](https://github.com/notofonts/latin-greek-cyrillic/releases) as a variable font

```sh
tools/sandbox.py start && tools/compare.py HERMES_DESKTOP --loud     # films the race, and measures it

film/make.sh ../bloodshot NotoSerif.ttf              # makes build/film/khorne.mp4, and khorne.srt
DRAFT=1 film/make.sh ../bloodshot NotoSerif.ttf      # or build/film/draft.mp4: coarser, and much faster
```

The recordings and the pictures are used again the next time; to have them made anew, take away what is in
`build/film/`. If the computer has two graphics cards, `VK_DRIVER_FILES` says which one draws.

At the end it looks for flicker, which can give some people a seizure. A camera that flies along the posters is enough
for it to complain. That is why there are cuts and fades instead.

## The voice

It is nobody's voice. [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) made it up from a description, which is in
`voice.py`, and spoke the first film with it in one go. When words change, `again.py` speaks single lines in that same
voice, a few times each, and keeps the best:

```sh
python3 film/again.py half memory                    # speaks these two lines of lines.txt anew
```

For another voice altogether:

```sh
python3 film/voice.py build/voice 7 42 1586          # speaks lines.txt, once for each number
python3 film/cut.py build/voice/7.wav build/lines    # takes one of them apart, and says how well it was spoken
```

What is in `film/voice/` are such lines, as FLAC. They may as well be spoken by a person: what counts is the name of the
file. If a line gets longer, give it more time on the clock in `main.blood`.

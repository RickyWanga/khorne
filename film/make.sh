#!/bin/bash
# Makes the film: build/film/khorne.mp4. What it needs is in film/README.md.
#     film/make.sh BLOODSHOT [FONT]      a checkout of Bloodshot, and the font Noto Serif, which only the first time needs
#     DRAFT=1 film/make.sh BLOODSHOT     half of the pictures and no motion blur: build/film/draft.mp4
# AT_ONCE (4) says how many parts of it are drawn at the same time. More are not faster, unless the computer is.
set -euo pipefail
bloodshot="$(cd "${1:?where is Bloodshot?}" && pwd)"
font="${2:+$(realpath "$2")}"
cd "$(dirname "$0")/.."
root="$PWD" out="$PWD/build/film" pieces=24
export PATH="$HOME/.blood/bin:$PATH" BLOOD_CC="$PWD/tools/wgpu-cc" WGPU_HOME="${WGPU_NATIVE:-$HOME/.local/wgpu-native}"

# What was made once is used again. To have it made anew, take it away.
[ -x build/khorne ] || tools/build.sh --dev
mkdir -p "$out/voice"
[ -s "$out/race-hermes.mp4" ] || film/takes.sh
[ -s "$out/serif.ttf" ] || python3 film/pictures.py "${font:?where is Noto Serif?}"
for line in film/voice/*.flac; do ffmpeg -v error -y -i "$line" "$out/voice/$(basename "$line" .flac).wav"; done

# How long it is, in seconds; the clock in main.blood says so.
long="$(sed -n 's/^pub const END: u64 = \([0-9]*\)000$/\1/p' film/main.blood)"

cd "$bloodshot"
rm -rf src/examples/khorne assets/khorne target/khorne
mkdir -p src/examples/khorne target/khorne
cp "$root"/film/*.blood src/examples/khorne/
ln -s "$out" assets/khorne
./scripts/bloodshot build src/examples/khorne/main.blood
./target/main --audio-out target/khorne/mix.wav > target/khorne/sound.log

how=(--preset print) film=khorne
if [ -n "${DRAFT:-}" ]; then how=(--fps 30 --shutter-samples 1) film=draft; fi
for k in $(seq "$pieces"); do
    # Many small parts, as some shots take ten times as long as others.
    while [ "$(jobs -rp | wc -l)" -ge "${AT_ONCE:-4}" ]; do wait -n || true; done
    # Bloodshot's estimate of what is hard to read does not know these letters, so it is not asked for.
    SILENT=1 ./target/main -o "target/khorne/$k.mp4" --chunk "$k/$pieces" --no-verify --no-audio --backend ffmpeg "${how[@]}" > "target/khorne/$k.log" 2>&1 &
done
wait
for k in $(seq "$pieces"); do
    [ -s "target/khorne/$k.mp4" ] || { echo "part $k was not made:" >&2; tail -5 "target/khorne/$k.log" >&2; exit 1; }
    echo "file '$k.mp4'"
done > target/khorne/parts.txt
ffmpeg -v error -y -f concat -safe 0 -i target/khorne/parts.txt -i target/khorne.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k \
    -af "afade=out:st=$((long - 1)).3:d=0.7" -t "$long" -movflags +faststart "$out/$film.mp4"
python3 "$root/film/titles.py"
ls -l "$out/$film.mp4"

# There are people whom flicker hurts: no more than three flashes in a second, as WCAG 2.3.1 has it.
mkdir target/khorne/small
ffmpeg -v error -i "$out/$film.mp4" -fps_mode passthrough -vf scale=480:-1:flags=area target/khorne/small/%06d.png
./scripts/bloodshot qa --frames target/khorne/small --fps "$([ "$film" = draft ] && echo 30 || echo 60)"

#!/bin/sh
# Films khorne for the film: build/film/NAME-{l,m}.mp4, 2880 and 1920 pixels wide. Needs build/khorne and FFmpeg.
#     film/takes.sh [NAME...]
# How khorne and Hermes Desktop open cannot be played, only measured: tools/compare.py --loud leaves its recordings in
# build/compare/, and here they become build/film/race-{khorne,hermes}.mp4, as large as they are shown.
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/film
take() { # NAME SCENE
    # Two sizes, as fine lines shimmer when a picture is made smaller while it is drawn.
    build/khorne --demo "$2" --film "film/takes/$1.txt" --size 1440x900 | ffmpeg -v error -y -f rawvideo -pix_fmt bgra -s 2880x1800 -r 60 -i - \
        -filter_complex "[0]split=2[l][b];[b]scale=1920:1200:flags=lanczos[m]" \
        -map "[l]" -c:v libx264 -preset veryfast -crf 12 -pix_fmt yuv420p "build/film/$1-l.mp4" \
        -map "[m]" -c:v libx264 -preset veryfast -crf 10 -pix_fmt yuv420p "build/film/$1-m.mp4"
    echo "$1: $(ffprobe -v error -select_streams v -show_entries stream=nb_frames -of csv=p=0 "build/film/$1-m.mp4") frames"
}
race() { # NAME
    [ -s "build/compare/$1.mp4" ] || { echo "there is no build/compare/$1.mp4: run tools/compare.py --loud first" >&2; exit 1; }
    ffmpeg -v error -y -i "build/compare/$1.mp4" -vf scale=880:550:flags=lanczos -c:v libx264 -preset veryfast -crf 8 -pix_fmt yuv420p "build/film/race-$1.mp4"
    echo "race-$1"
}
# None of them needs another, so all are filmed at the same time.
for x in wall:home:loud allow:home:loud inside:home:loud setup:setup-skills:loud birth:home:loud find:chat:loud quieter:settings:loud; do
    name="${x%%:*}"
    case " ${*:-$name} " in *" $name "*) take "$name" "${x#*:}" & ;; esac
done
case " ${*:-race} " in *" race "*) race khorne & race hermes & ;; esac
wait

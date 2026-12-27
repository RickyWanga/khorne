#!/bin/sh
# Films khorne for the film: build/film/NAME-{l,m,s}.mp4, 2880, 1920 and 720 pixels wide. Needs build/khorne and FFmpeg.
#     film/takes.sh [NAME...]
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/film
take() { # NAME SCENE
    # Three sizes, as fine lines shimmer when a picture is made smaller while it is drawn.
    build/khorne --demo "$2" --film "film/takes/$1.txt" --size 1440x900 | ffmpeg -v error -y -f rawvideo -pix_fmt bgra -s 2880x1800 -r 60 -i - \
        -filter_complex "[0]split=3[l][b][c];[b]scale=1920:1200:flags=lanczos[m];[c]scale=720:450:flags=area[s]" \
        -map "[l]" -c:v libx264 -preset veryfast -crf 12 -pix_fmt yuv420p "build/film/$1-l.mp4" \
        -map "[m]" -c:v libx264 -preset veryfast -crf 10 -pix_fmt yuv420p "build/film/$1-m.mp4" \
        -map "[s]" -c:v libx264 -preset veryfast -crf 10 -pix_fmt yuv420p "build/film/$1-s.mp4"
    echo "$1: $(ffprobe -v error -select_streams v -show_entries stream=nb_frames -of csv=p=0 "build/film/$1-m.mp4") frames"
}
# None of them needs another, so all are filmed at the same time.
for x in wall:home:loud allow:home:loud inside:home:loud find:chat:loud quieter:settings:loud quiet:home; do
    name="${x%%:*}"
    case " ${*:-$name} " in *" $name "*) take "$name" "${x#*:}" & ;; esac
done
wait

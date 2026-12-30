#!/bin/sh
# Makes the recordings and the pictures of the website anew, with made-up agents: site/clips/. What happens in a recording
# stands in tools/clips/, and in NAME-small.txt where it is different on a narrow screen. Needs build/khorne-release
# (tools/build.sh), ImageMagick, and FFmpeg with x264.
#     tools/clips.sh [NAME...]
# How khorne and Hermes Desktop open cannot be played, only measured. tools/compare.py leaves its recordings in
# build/compare/ (RACE names another folder), and "race" makes the site's from them. khorne is to be in the look it
# starts with there, the moderate one, so without --loud. The times in site/index.html are those of the two recordings.
set -eu
cd "$(dirname "$0")/.."
out=site/clips
box="$(mktemp -d)"
trap 'rm -rf "$box"' EXIT
mkdir -p "$out"
# The red of a recording has to be the red of the page beside it, so it says which one it means.
red="out_color_matrix=bt709:out_range=tv,format=yuv420p"
film="-c:v libx264 -preset slow -crf 26 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart -an"
take() { # NAME SCENE WIDTHxHEIGHT of the window, WIDTH:HEIGHT of the recording, and the second its picture is from
    name="$1"
    [ "$4" = "${4#small}" ] || name="$1-small"
    script="tools/clips/$name.txt"
    [ -s "$script" ] || script="tools/clips/$1.txt"
    build/khorne-release --demo "$2" --film "$script" --size "$3" | ffmpeg -v error -y -f rawvideo -pix_fmt bgra \
        -s "$((${3%x*} * 2))x$((${3#*x} * 2))" -r 60 -i - -vf "scale=${4#small}:flags=lanczos:$red" $film "$out/$name.mp4"
    ffmpeg -v error -y -ss "$5" -i "$out/$name.mp4" -frames:v 1 "$box/$name.png"
    magick "$box/$name.png" -quality 86 "$out/$name.webp"
    ls -l "$out/$name.mp4" "$out/$name.webp"
}
shot() { # NAME SCENE WIDTHxHEIGHT of the window, and of the picture
    w="${3%x*}" h="${3#*x}"
    build/khorne-release --demo "$2" --shot "$box/$1.png" --size "$((w + 52))x$((h + 52))"
    # Only the window, without the room for its shadow.
    magick "$box/$1.png" -crop "$((w * 2))x$((h * 2))+52+52" +repage -resize "$4!" -quality 84 "$out/$1.webp"
    ls -l "$out/$1.webp"
}
race() { # NAME
    from="${RACE:-build/compare}/$1.mp4"
    [ -s "$from" ] || { echo "there is no $from: run tools/compare.py first" >&2; exit 1; }
    ffmpeg -v error -y -i "$from" -t 4.5 -vf "scale=1200:750:flags=lanczos:in_color_matrix=bt601:$red" $film "$out/race-$1.mp4"
    ffmpeg -v error -y -ss 4.4 -i "$out/race-$1.mp4" -frames:v 1 "$box/race-$1.png"
    magick "$box/race-$1.png" -quality 84 "$out/race-$1.webp"
    ls -l "$out/race-$1.mp4" "$out/race-$1.webp"
}
for what in ${*:-inside find setup group library voice project undo small tongues looks race}; do
    case "$what" in
    inside) take inside home:loud 1240x775 1860:1162 10.5; take inside home:loud 560x840 small840:1260 10.5 ;;
    find) take find question:loud 860x640 1290:960 3; take find question:loud 560x620 small840:930 3 ;;
    setup) take setup setup-skills:loud 860x640 1290:960 1.2; take setup setup-skills:loud 560x620 small840:930 1.2 ;;
    group) take group group/begins:loud 1240x775 1860:1162 11.3; take group group/begins:loud 560x840 small840:1260 11.3 ;;
    library) take library library:loud 860x640 1290:960 7.2; take library library:loud 560x620 small840:930 1.3 ;;
    voice) take voice chat:loud 860x640 1290:960 3.5; take voice chat:loud 560x620 small840:930 3.5 ;;
    project) shot project project:light 860x640 1290x960 ;;
    undo) shot undo undo/ask 860x640 1290x960 ;;
    small)
        # It lies over whatever somebody was doing.
        build/khorne-release --demo small/answer --shot "$box/small.png" --size 592x544
        magick "$box/small.png" -crop 1080x984+52+52 +repage \( -size 1080x984 xc:black -fill white -draw "roundrectangle 0,0 1079,983 24,24" \) -alpha off -compose CopyOpacity -composite -resize 900x "$box/window.png"
        magick -size 1290x960 radial-gradient:'#4a1620-#12070a' \( "$box/window.png" -background black -shadow 70x34+0+22 \) -gravity center -compose Over -composite "$box/window.png" -gravity center -compose Over -composite -quality 84 "$out/small.webp"
        ls -l "$out/small.webp" ;;
    tongues) shot tongues arabic/narrow:ar:light 1032x768 1290x960 ;;
    looks) shot loud home:loud 1240x775 1860x1162; shot moderate home 1240x775 1860x1162; shot quiet home:plain 1240x775 1860x1162 ;;
    race) race khorne; race hermes ;;
    esac
done

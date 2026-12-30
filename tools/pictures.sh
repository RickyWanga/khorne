#!/bin/sh
# Makes the pictures of the readme anew, with made-up agents: assets/{home,loud,plain,light,chat,group,library,project,undo,git,small,tongues,setup,usage,banner}.webp and
# assets/social.jpg, which is for the settings of the repository on GitHub. Needs build/khorne (tools/build.sh --dev), ImageMagick, and
# Chrome or Chromium for the banner.
#     tools/pictures.sh [NAME...]
set -eu
cd "$(dirname "$0")/.."
box="$(mktemp -d)"
trap 'rm -rf "$box"' EXIT
shot() {
    build/khorne --demo "$1" --shot "$box/$2.png" --size 1492x952
    # Only the window, without the room for its shadow, and with nothing behind its round corners.
    magick "$box/$2.png" -crop 2880x1800+52+52 +repage \( -size 2880x1800 xc:black -fill white -draw "roundrectangle 0,0 2879,1799 24,24" \) \
        -alpha off -compose CopyOpacity -composite -resize 2000x -quality 88 -define webp:alpha-quality=95 "assets/$2.webp"
}
# Two of them in one: the second behind a slanted cut.
split() {
    shot "$1" "$3"
    shot "$2" "$3-right"
    magick "assets/$3.webp" \( "assets/$3-right.webp" \( -size 2000x1250 xc:none -fill white -draw "polygon 1040,0 2000,0 2000,1250 960,1250" \) -compose DstIn -composite \) \
        -compose Over -composite -fill none -stroke '#070304' -strokewidth 7 -draw "line 1040,0 960,1250" -quality 88 -define webp:alpha-quality=95 "assets/$3.webp"
    rm "assets/$3-right.webp"
}
banner() {
    "$browser" --headless=new --hide-scrollbars --allow-file-access-from-files --user-data-dir="$box/browser" --force-device-scale-factor=2 --window-size="$1" \
        --virtual-time-budget=2500 --run-all-compositor-stages-before-draw --screenshot="$box/banner.png" "file://$PWD/design/banner.html$2" >/dev/null 2>&1
}
for what in ${*:-home loud plain light chat group library project undo git small tongues setup usage banner}; do
    case "$what" in
    home) shot home home ;;
    loud) shot home:loud loud ;;
    plain) shot chat:plain plain ;;
    light) split chat:light home:loud:light light ;;
    chat) shot beside:loud chat ;;
    group) shot group/asks group ;;
    library) shot library library ;;
    project) shot project project ;;
    undo) shot undo:it undo ;;
    git) shot git git ;;
    small)
        # As large beside the others as it is on a screen.
        build/khorne --demo small/answer --shot "$box/small.png" --size 592x544
        magick "$box/small.png" -crop 1080x984+52+52 +repage \( -size 1080x984 xc:black -fill white -draw "roundrectangle 0,0 1079,983 24,24" \) \
            -alpha off -compose CopyOpacity -composite -quality 88 -define webp:alpha-quality=95 assets/small.webp ;;
    tongues) split home:ja:loud arabic/narrow:ar:light tongues ;;
    setup) shot setup-skills setup ;;
    usage) shot setup-usage usage ;;
    banner)
        browser=
        for b in google-chrome-stable google-chrome chromium chromium-browser brave; do command -v "$b" >/dev/null && { browser="$b"; break; }; done
        [ -n "$browser" ] || { echo "no Chrome or Chromium: the banner stays as it is" >&2; continue; }
        banner 1600,640 ""
        magick "$box/banner.png" -resize 2400x -quality 90 assets/banner.webp
        banner 1280,640 "?social"
        magick "$box/banner.png" -resize 1280x -quality 92 assets/social.jpg ;;
    esac
done
ls -l assets/*.webp assets/social.jpg

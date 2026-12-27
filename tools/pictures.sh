#!/bin/sh
# Makes the pictures of the readme anew, with made-up agents: assets/{home,loud,chat,setup,banner}.webp and assets/social.jpg,
# which is for the settings of the repository on GitHub. Needs build/khorne (tools/build.sh --dev), ImageMagick, and
# Chrome or Chromium for the banner.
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
shot home home
shot home:loud loud
shot beside:loud chat
shot setup-skills setup
browser=
for b in google-chrome-stable google-chrome chromium chromium-browser brave; do command -v "$b" >/dev/null && { browser="$b"; break; }; done
[ -n "$browser" ] || { echo "no Chrome or Chromium: the banner stays as it is" >&2; exit; }
banner() {
    "$browser" --headless=new --hide-scrollbars --allow-file-access-from-files --user-data-dir="$box/browser" --force-device-scale-factor=2 --window-size="$1" \
        --virtual-time-budget=2500 --run-all-compositor-stages-before-draw --screenshot="$box/banner.png" "file://$PWD/design/banner.html$2" >/dev/null 2>&1
}
banner 1600,640 ""
magick "$box/banner.png" -resize 2400x -quality 90 assets/banner.webp
banner 1280,640 "?social"
magick "$box/banner.png" -resize 1280x -quality 92 assets/social.jpg
ls -l assets/*.webp assets/social.jpg

#!/bin/sh
# Builds khorne as build/khorne-release. With --dev it is build/khorne: made faster, and slower to run.
# Needs Blood (blood.dev), Clang and wgpu-native; see README.md.
set -eu
cd "$(dirname "$0")/.."
PATH="$HOME/.blood/bin:$PATH"
BLOOD_CC="$PWD/tools/wgpu-cc"
# Blood still changes with every version, so khorne is built with the one it was written for. Newer ones do not take
# that from workspace.blood, but this way: if it is not there yet, they ask, and then fetch it.
BLOOD_TOOLCHAIN="${BLOOD_TOOLCHAIN:-$(sed -n 's/.*toolchain: "\(.*\)".*/\1/p' workspace.blood)}"
export PATH BLOOD_CC BLOOD_TOOLCHAIN
# What `ui` finds no header for it leaves out without a word, even the window. So this looks before it builds.
missing=
for h in wayland-client.h xkbcommon/xkbcommon.h fontconfig/fontconfig.h ft2build.h hb.h webgpu/webgpu.h; do
    echo "#include <$h>" | "$BLOOD_CC" -I/usr/include/freetype2 -I/usr/include/harfbuzz -I/usr/local/include -E -x c - >/dev/null 2>&1 || missing="$missing $h"
done
[ -z "$missing" ] || { echo "khorne cannot be built without$missing: see \"Start it\" in README.md" >&2; exit 1; }
tools/vendor-ui.sh
blood pkg lock
if [ "${1:-}" = --dev ]; then blood build khorne.main --dev -o build/khorne; else blood build khorne.main --release -o build/khorne-release; fi

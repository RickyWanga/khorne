#!/bin/sh
# Fetches Blood's `ui`, and the terminal that is built on it, into pkg/, at the version in workspace.blood.
#
# As a normal dependency it does not build on Linux: fetched packages may not use inline assembly,
# and `ui` does (https://github.com/anomalyco/blood/issues/229). Members of the workspace may. Once
# that is fixed, `ui` and `ui.app` can be `.Blood` again and this script can go. The folder is called
# pkg/ because the manifests in it name their files that way.
#
# After phil65/agentblood's script of the same name (MIT, see NOTICES.md).
set -eu
cd "$(dirname "$0")/.."
tag="v$(sed -n 's/.*toolchain: "\(.*\)".*/\1/p' workspace.blood)"
patched="$tag $(cat tools/ui.patch tools/ui-fonts.c tools/ui-sound.c tools/wayland/* tools/vendor-ui.sh | cksum)"
# Fonts, figures and how a Word document looks are part of the program: this lists them for tools/ui-fonts.c. The checksum has them
# compiled again when one changes.
assets() {
    list=pkg/ui/linux/khorne_assets.h
    sum="// $(cat assets/fonts/*.ttf assets/champions/*.webp assets/paper/*.docx | cksum)"
    if [ "$(head -n 1 $list 2>/dev/null || true)" = "$sum" ]; then return; fi
    {
        echo "$sum"
        echo 'static const struct khorne_asset { const char *name; const unsigned char *at; unsigned long size; } khorne_assets[] = {'
        for file in assets/fonts/*.ttf assets/champions/*.webp assets/paper/*.docx; do
            echo "{ \"$(basename "$file")\", (const unsigned char[]){"
            echo "#embed \"../../../$file\""
            echo "}, $(wc -c < "$file") },"
        done
        echo '};'
    } > $list
}
if [ "$(cat pkg/VERSION 2>/dev/null || true)" = "$patched" ]; then assets; exit 0; fi
rm -rf pkg
git -c advice.detachedHead=false clone -q --depth 1 --branch "$tag" --filter=blob:none --sparse \
    https://github.com/anomalyco/blood pkg/blood
git -C pkg/blood sparse-checkout set --no-cone /LICENSE /pkg/ui/ /pkg/abi/ /pkg/vt/ /pkg/pty/ '!*_tests.blood' \
    '!/pkg/abi/export_tests/' '!/pkg/ui/examples/' '!/pkg/ui/inbox/' \
    '!/pkg/ui/android/' '!/pkg/ui/web/' '!/pkg/ui/desktop/'
mv pkg/blood/pkg/ui pkg/blood/pkg/abi pkg/blood/pkg/vt pkg/blood/pkg/pty pkg/blood/LICENSE pkg/
rm -rf pkg/blood
# Its tests are left out, so its manifests must not name them, nor what only they need.
find pkg -name package.blood -exec sed -i \
    -e '/^ *test_deps: \[.*\],\{0,1\}$/d' -e '/^ *test_deps: \[$/,/^ *\]/d' -e '/^ *Batch { .*include: \[[^]]*_tests\.blood"\].*},\{0,1\}$/d' {} +
# What the terminal needs besides comes with Blood.
sed -i -e 's/Dep { name: "\(image\|http\)"/Dep { name: "\1", source: .Blood/' pkg/ui/terminal/package.blood
# GNOME draws no frame around a Wayland window, and `ui` has none of its own yet: this adds what khorne
# needs to draw one and to be moved and resized by it. Text gets khorne's fonts and one for what they lack,
# pictures can be drawn in one color, files can be let go over the window, and it can hear and speak. Input methods are in `ui`, but only
# with the files wayland-scanner makes of their protocol, text-input-unstable-v3. With those of xdg-activation-v1 a
# window can come to the front.
[ "${1:-}" = --plain ] && exit 0
patch -s -p1 -d pkg < tools/ui.patch
cp tools/ui-fonts.c pkg/ui/linux/khorne_fonts.c
cp tools/ui-sound.c pkg/ui/linux/khorne_sound.c
cp tools/wayland/* pkg/ui/linux/third_party/
assets
sed -i 's|"linux/text_linux.c", |&"linux/khorne_fonts.c", "linux/khorne_sound.c", |' pkg/ui/package.blood
echo "$patched" > pkg/VERSION

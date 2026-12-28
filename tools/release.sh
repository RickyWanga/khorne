#!/bin/sh
# Makes khorne for everybody: build/release/khorne-x86_64.AppImage, one file with all it needs. It is made of what is
# committed, in a container with libraries of 2022, and runs wherever they are not older: on Ubuntu 22.04, Debian 12,
# Fedora 36 and whatever came after them.
#
#     tools/release.sh            makes it
#     tools/release.sh --draft    makes it of what lies here, committed or not
#     tools/release.sh --try      starts it on bare systems of several kinds, and has it draw a picture on each
#     tools/release.sh --news     says what is new in this version, from NEWS.md
#
# Needs Docker, or whatever DOCKER names. A tag like `v0.3` has GitHub do all three and publish it: see
# .github/workflows/release.yml.
set -eu
cd "$(dirname "$0")/.."
docker="${DOCKER:-docker}"
out="$PWD/build/release"
name=khorne-x86_64.AppImage
version="$(sed -n 's/^pub const VERSION: str = "\(.*\)"$/\1/p' core/heir.blood)"

case "${1:-}" in
--inside)
    # In the container, in a copy of what is committed.
    tools/build.sh
    app=/tmp/khorne.AppDir
    share="$app/usr/share"
    install -Dm755 build/khorne-release "$app/usr/bin/khorne"
    install -Dm755 "$HOME/.local/wgpu-native/lib/libwgpu_native.so" "$app/usr/lib/libwgpu_native.so"
    llvm-strip --strip-unneeded "$app/usr/lib/libwgpu_native.so"
    patchelf --set-rpath '$ORIGIN/../lib' "$app/usr/bin/khorne"
    install -m755 tools/release/AppRun "$app/AppRun"
    install -Dm644 assets/khorne.desktop "$share/applications/khorne.desktop"
    install -Dm644 assets/icon.svg "$share/icons/hicolor/scalable/apps/khorne.svg"
    ln -s usr/share/applications/khorne.desktop usr/share/icons/hicolor/scalable/apps/khorne.svg "$app/"
    rsvg-convert -w 256 -h 256 assets/icon.svg -o "$app/.DirIcon"
    # What others have made goes with their names and conditions.
    blood="$HOME/.blood/toolchains/v$(sed -n 's/.*toolchain: "\(.*\)".*/\1/p' workspace.blood)"
    install -Dm644 -t "$share/doc/khorne" LICENSE NOTICES.md assets/fonts/OFL-*.txt
    install -Dm644 "$blood/LICENSE" "$share/doc/khorne/blood/LICENSE"
    install -m644 -t "$share/doc/khorne/blood" "$blood/THIRD-PARTY-NOTICES.md" "$blood/UNICODE-LICENSE.txt"
    install -Dm644 -t "$share/doc/khorne/wgpu-native" "$HOME/.local/wgpu-native/LICENSE.MIT" "$HOME/.local/wgpu-native/LICENSE.APACHE"
    # An AppImage is a small program that starts what is packed behind it. Where the next one comes from is written into it,
    # for programs that look after AppImages.
    mksquashfs "$app" /tmp/khorne.squashfs -all-root -noappend -no-progress -quiet -comp zstd -Xcompression-level 19 -b 131072
    cat "$HOME/runtime" /tmp/khorne.squashfs > "/out/$name"
    at="$(llvm-readelf -SW "$HOME/runtime" | sed -n 's/.* \.upd_info *PROGBITS *[0-9a-f]* \([0-9a-f]*\) .*/\1/p')"
    printf 'gh-releases-zsync|RickyWanga|khorne|latest|%s.zsync' "$name" | dd of="/out/$name" bs=1 seek="$((0x$at))" conv=notrunc status=none
    chmod 755 "/out/$name"
    cd /out && zsyncmake -u "$name" -o "$name.zsync" "$name"
    ;;
--try)
    # A graphics card is made up as well.
    see='set -e; /k/'"$name"' --version; /k/'"$name"' --demo home --shot /out/$0.png --size 1240x820; test "$(wc -c < /out/$0.png)" -gt 100000; echo "$0: fine"'
    deb='apt-get -qq update && apt-get -qq install -y --no-install-recommends fuse3 libwayland-client0 libxkbcommon0 libxcb-randr0 libfontconfig1 libharfbuzz0b libvulkan1 mesa-vulkan-drivers'
    mkdir -p "$out/seen"
    failed=0
    try() {
        "$docker" run --rm --device /dev/fuse --cap-add SYS_ADMIN --security-opt apparmor:unconfined -e APPIMAGELAUNCHER_DISABLE=1 -v "$out:/k:ro" -v "$out/seen:/out" "$2" \
            sh -c "{ $3; } >/tmp/log 2>&1 || { tail -20 /tmp/log; exit 1; }; exec sh -c '$see' $1" > "$out/seen/$1.log" 2>&1
    }
    try ubuntu-22.04 ubuntu:22.04 "$deb" & a=$!
    try ubuntu-26.04 ubuntu:26.04 "$deb" & b=$!
    try debian-12 debian:12 "$deb" & c=$!
    try fedora fedora:latest 'dnf -qy install fuse3 libwayland-client libxkbcommon libxcb fontconfig harfbuzz vulkan-loader mesa-vulkan-drivers' & d=$!
    try arch archlinux:latest 'pacman -Syu --noconfirm --needed fuse3 wayland libxkbcommon libxcb fontconfig harfbuzz vulkan-icd-loader vulkan-swrast ttf-dejavu' & e=$!
    for x in "$a ubuntu-22.04" "$b ubuntu-26.04" "$c debian-12" "$d fedora" "$e arch"; do
        if wait "${x% *}"; then tail -n 1 "$out/seen/${x#* }.log"; else failed=1; echo "${x#* }: FAILED"; cat "$out/seen/${x#* }.log"; fi
    done
    exit $failed
    ;;
--news)
    awk -v v="## $version" '$0 == v { on = 1; next } /^## / { on = 0 } on' NEWS.md | sed -e '/./,$!d'
    ;;
''|--draft)
    from=HEAD
    if [ -n "${1:-}" ]; then
        # In an index of its own, so that yours stays as it is.
        index="$(mktemp -d)"
        trap 'rm -r "$index"' EXIT
        from="$(export GIT_INDEX_FILE="$index/index" && git read-tree HEAD && git add -A && git write-tree)"
    else
        git diff --quiet HEAD || echo "what is not committed is left out" >&2
    fi
    mkdir -p "$out"
    "$docker" build -q -t khorne-release --build-arg "BLOOD=$(sed -n 's/.*toolchain: "\(.*\)".*/\1/p' workspace.blood)" tools/release >/dev/null
    git archive "$from" | "$docker" run --rm -i --user "$(id -u):$(id -g)" -e "SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)" -v "$out:/out" khorne-release sh -c 'mkdir khorne && cd khorne && tar x && exec tools/release.sh --inside'
    ls -l "$out/$name"
    ;;
*)
    sed -n '2,/^[^#]/{/^#/s/^# \{0,1\}//p}' "$0"
    exit 2
    ;;
esac

# Where khorne is built for others: with libraries old enough that it runs on most of what people have.
FROM ubuntu:22.04
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git patch patchelf unzip file librsvg2-bin squashfs-tools zsync \
    libc6-dev libgcc-11-dev libwayland-dev libxkbcommon-dev libxcb1-dev libxcb-randr0-dev libfontconfig-dev libfreetype-dev libharfbuzz-dev
# Clang there is too old for #embed.
RUN curl -fsSL https://apt.llvm.org/llvm-snapshot.gpg.key -o /etc/apt/trusted.gpg.d/llvm.asc \
    && echo 'deb https://apt.llvm.org/jammy/ llvm-toolchain-jammy-20 main' > /etc/apt/sources.list.d/llvm.list \
    && apt-get update && apt-get install -y --no-install-recommends clang-20 lld-20 llvm-20 \
    && for t in clang ld.lld llvm-ar llvm-objcopy llvm-readelf llvm-strip; do ln -s ../lib/llvm-20/bin/$t /usr/bin/$t; done
ENV HOME=/build
WORKDIR /build
ARG BLOOD
RUN curl -fsSLO "https://github.com/anomalyco/blood/raw/v$BLOOD/tools/install/install.sh" && sh install.sh --version "$BLOOD" && rm install.sh
# What khorne draws with, and how an AppImage starts. Both are exactly these.
RUN fetch() { curl -fsSL "$2" -o "$3" && echo "$1  $3" | sha256sum -c -; } \
    && fetch 95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/wgpu-linux-x86_64-release.zip wgpu.zip \
    && mkdir -p .local/wgpu-native && unzip -q wgpu.zip -d .local/wgpu-native && rm wgpu.zip \
    && for l in MIT APACHE; do curl -fsSL "https://github.com/gfx-rs/wgpu-native/raw/v29.0.1.1/LICENSE.$l" -o ".local/wgpu-native/LICENSE.$l"; done \
    && fetch 2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64 runtime \
    && chmod -R a+rwX /build

#!/bin/sh
# Builds khorne and puts it where the desktop finds it: the program, its icon, and an entry in the list of
# programs, all below ~/.local (or PREFIX). `tools/install.sh --remove` takes the three away again.
set -eu
cd "$(dirname "$0")/.."
prefix="${PREFIX:-$HOME/.local}"
program="$prefix/bin/khorne"
icon="$prefix/share/icons/hicolor/scalable/apps/khorne.svg"
entry="$prefix/share/applications/khorne.desktop"
if [ "${1:-}" = --remove ]; then
    rm -f "$program" "$icon" "$entry"
    echo "removed; what khorne remembers is in ${XDG_STATE_HOME:-$HOME/.local/state}/khorne"
    exit
fi
tools/build.sh
install -Dm755 build/khorne-release "$program"
install -Dm644 assets/icon.svg "$icon"
# A desktop that is running looks for new icons only once the folder of the whole theme has changed, not the one
# the icon is in. It looks when the entry below is written.
touch "$prefix/share/icons/hicolor"
mkdir -p "$(dirname "$entry")"
cat > "$entry" <<END
[Desktop Entry]
Type=Application
Name=khorne
GenericName=Hermes client
Comment=Work with your Hermes agents
Exec="$program"
Icon=khorne
StartupWMClass=khorne
StartupNotify=true
Categories=Utility;
Keywords=agent;assistant;chat;ai;
END
command -v update-desktop-database >/dev/null && update-desktop-database -q "$(dirname "$entry")" || true
echo "installed as $program"

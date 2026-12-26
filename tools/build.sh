#!/bin/sh
# Builds khorne as build/khorne-release. With --dev it is build/khorne: made faster, and slower to run.
# Needs Blood (blood.dev), Clang and wgpu-native; see README.md.
set -eu
cd "$(dirname "$0")/.."
PATH="$HOME/.blood/bin:$PATH"
BLOOD_CC="$PWD/tools/wgpu-cc"
export PATH BLOOD_CC
tools/vendor-ui.sh
blood pkg lock
if [ "${1:-}" = --dev ]; then blood build khorne.main --dev -o build/khorne; else blood build khorne.main --release -o build/khorne-release; fi

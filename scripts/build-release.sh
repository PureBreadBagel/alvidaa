#!/usr/bin/env bash
# Build every release archive and its checksum into one directory.
# CI and local builds use this same script.
#   scripts/build-release.sh [output-dir]
# Set ALVIDAA_ARM_RUNTIME to reuse an existing Bootlin runtime.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$(mkdir -p "${1:-$ROOT/firmware/release}" && cd "${1:-$ROOT/firmware/release}" && pwd)"
RUNTIME="${ALVIDAA_ARM_RUNTIME:-$ROOT/firmware/arm-runtime}"
LANE4="$ROOT/backends/directfb-launcher"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

pack() { # <archive> <parent-dir> <member>...
    local archive=$1 parent=$2
    shift 2
    tar --sort=name --owner=0 --group=0 --numeric-owner --mtime=@0 -C "$parent" -cf - "$@" | gzip -n > "$OUT/$archive"
}

python3 "$LANE4/tv-runner/setup-arm-runtime.py" --output "$RUNTIME"

python3 "$LANE4/tv-runner/build-fmtv.py" --native-ui --arm-runtime "$RUNTIME" --output "$STAGE/ui"
python3 "$LANE4/tv-runner/build-fmtv.py" --supervisor --arm-runtime "$RUNTIME" --output "$STAGE/supervisor"
python3 "$LANE4/tv-runner/prepare-assets.py" --output "$STAGE/assets" --no-cjk --require-noto
python3 "$LANE4/tv-runner/install-standalone.py" package \
    --ui-dir "$STAGE/ui" --supervisor-dir "$STAGE/supervisor" --assets-dir "$STAGE/assets" \
    --output "$OUT/alvidaa-directfb-armv7.tar.gz"
python3 "$LANE4/tv-runner/install-standalone.py" doctor --bundle "$OUT/alvidaa-directfb-armv7.tar.gz"

python3 "$LANE4/launchers/build-launchers.py" --target armv7 --arm-runtime "$RUNTIME" --out "$STAGE/launchers"
pack alvidaa-launchers-armv7.tar.gz "$STAGE/launchers" tvos-exec deskbox-exec fmtv-exec

python3 "$LANE4/examples/launcher-starter/build.py" --arm-runtime "$RUNTIME" --output "$STAGE/launcher-starter-armv7"
pack launcher-starter-armv7.tar.gz "$STAGE" launcher-starter-armv7

python3 "$LANE4/examples/native-app-starter/build.py" --arm-runtime "$RUNTIME" --output "$STAGE/native-app-starter-armv7"
pack native-app-starter-armv7.tar.gz "$STAGE" native-app-starter-armv7

# Bare file names, so `sha256sum -c` works wherever the files are downloaded.
cd "$OUT"
for archive in alvidaa-directfb-armv7 alvidaa-launchers-armv7 launcher-starter-armv7 native-app-starter-armv7; do
    sha256sum "$archive.tar.gz" > "$archive.tar.gz.sha256"
done
sha256sum -c ./*-armv7.tar.gz.sha256

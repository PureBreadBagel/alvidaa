#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
out=${AMBILIGHT_BUILD_DIR:-"$repo/firmware/ambilight"}
mkdir -p "$out"
# Same pinned decoder used in tools/shotconv/build.sh.
if [ ! -f "$out/stb_image.h" ]; then
    curl -fsSL https://raw.githubusercontent.com/nothings/stb/c16853e213f8452670d8ca2cc96c76e80d5144db/stb_image.h -o "$out/stb_image.h"
fi
printf '%s  %s\n' 58e0521d7072fcbbb8cb9048ac0056a5908f00bc159c93757a43d22d63f5b904 "$out/stb_image.h" | sha256sum -c --quiet
flags=(-O2 -Wall -Wextra -Wno-unused-function -I"$out" "$here/ambilight.c" "$here/serial_output.c" -lm)
cc "${flags[@]}" -o "$out/alvidaa-ambilight-host"
cc -O2 -Wall -Wextra "$here/audio-levels.c" -ldl -lm -o "$out/audio-levels-host"
if command -v arm-linux-gnueabihf-gcc >/dev/null; then
    arm-linux-gnueabihf-gcc -static -march=armv7-a -mfpu=neon -mfloat-abi=hard "${flags[@]}" -o "$out/alvidaa-ambilight"
elif [ -x "$repo/firmware/toolchain/cc-wrapper.sh" ]; then
    "$repo/firmware/toolchain/cc-wrapper.sh" -static -mcpu=cortex_a7 "${flags[@]}" -o "$out/alvidaa-ambilight"
elif [ -x "$repo/firmware/arm-runtime/toolchain/bin/arm-buildroot-linux-gnueabihf-gcc" ]; then
    "$repo/firmware/arm-runtime/toolchain/bin/arm-buildroot-linux-gnueabihf-gcc" -static -march=armv7-a -mfpu=neon -mfloat-abi=hard "${flags[@]}" -o "$out/alvidaa-ambilight"
else
    echo 'ARMv7 cross-compiler missing; alvidaa-ambilight was not built' >&2
fi
file "$out/alvidaa-ambilight-host"
if [ -f "$out/alvidaa-ambilight" ]; then
    file "$out/alvidaa-ambilight"
fi
# The vendor DSO probe needs glibc (the sender above is standalone/static).
glibc_cc=${AMBILIGHT_GLIBC_CC:-"$repo/firmware/arm-runtime-sup/toolchain/bin/arm-buildroot-linux-gnueabihf-gcc"}
if [ ! -x "$glibc_cc" ] && [ -x "$repo/firmware/arm-runtime/toolchain/bin/arm-buildroot-linux-gnueabihf-gcc" ]; then
    glibc_cc="$repo/firmware/arm-runtime/toolchain/bin/arm-buildroot-linux-gnueabihf-gcc"
fi
if [ -x "$glibc_cc" ]; then
    "$glibc_cc" -O2 -Wall -Wextra "$here/hui-capabilities.c" -ldl -o "$out/hui-capabilities"
    "$glibc_cc" -O2 -Wall -Wextra "$here/audio-levels.c" -ldl -lm -o "$out/audio-levels"
    file "$out/hui-capabilities" "$out/audio-levels"
else
    echo 'glibc ARM SDK missing; hui-capabilities and audio-levels were not built' >&2
fi

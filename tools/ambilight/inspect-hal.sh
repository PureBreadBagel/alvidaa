#!/usr/bin/env bash
# Offline only. Point at copies of libraries pulled from the TV earlier.
set -euo pipefail
if [ "$#" -ne 1 ]; then
    echo "usage: $0 DIRECTORY_WITH_LIBHUI_AND_LIBMI" >&2
    exit 2
fi
for lib in libHui.so libmi.so; do
    path="$1/$lib"
    sha256sum "$path"
    readelf -Ws "$path" | c++filt | grep -E 'HUI_ScreenCapture|Mif_Video_ScreenCapture|MI_CAP_' || true
done
objdump=${ARM_OBJDUMP:-arm-none-eabi-objdump}
# Disassembly of the capability getter and capture wrapper on this exact ELF.
"$objdump" -d --disassemble=HUI_ScreenCaptureGetCapability "$1/libHui.so"
"$objdump" -d --disassemble=HUI_ScreenCapture "$1/libHui.so"

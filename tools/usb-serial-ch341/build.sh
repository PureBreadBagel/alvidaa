#!/usr/bin/env bash
# Build ch341.ko for the 43A5FE kernel (4.19.79+, V0000.09.09F.P0930).
# Usage: build.sh WORKDIR   (~2 GB; downloads are cached in WORKDIR/dl)
set -euo pipefail
[ $# = 1 ] || { echo "usage: $0 WORKDIR" >&2; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
mkdir -p "$1/dl"; W=$(cd "$1" && pwd)
# Google's merge of 4.19.79. NOT kernel.org 4.19.79: see README.md.
COMMIT=ef55d5261c0d5fbfc52b1abb1165a3468c2e9536
GCC=x86_64-gcc-4.9.4-nolibc-arm-linux-gnueabi.tar.xz
GCC_SHA=df4bbafb808f6d55dbcb983904193a54a90825153a355e74717fff9a30161630
fetch(){ [ -s "$W/dl/$2" ] || { curl -fsS --retry 2 -o "$W/dl/$2.part" "$1"; mv "$W/dl/$2.part" "$W/dl/$2"; }; }
fetch "https://android.googlesource.com/kernel/common/+archive/$COMMIT.tar.gz" android.tar.gz & a=$!
fetch "https://mirrors.edge.kernel.org/pub/tools/crosstool/files/bin/x86_64/4.9.4/$GCC" "$GCC" & b=$!
wait $a; wait $b
echo "$GCC_SHA  $W/dl/$GCC" | sha256sum -c --quiet
K=$W/linux
[ -d "$K" ] || { mkdir "$K.part"; tar xf "$W/dl/android.tar.gz" -C "$K.part"; mv "$K.part" "$K"; }
[ -d "$W/gcc49" ] || { mkdir "$W/gcc49.part"; tar xf "$W/dl/$GCC" -C "$W/gcc49.part"; mv "$W/gcc49.part" "$W/gcc49"; }
docker build -q -t alvidaa-kmod-build - < "$HERE/Dockerfile" >/dev/null
BIN=$W/gcc49/gcc-4.9.4-nolibc/arm-linux-gnueabi/bin
mk(){ docker run --rm -v "$W:$W" -w "$K" -e PATH="$BIN:/usr/bin:/bin" alvidaa-kmod-build \
  make ARCH=arm CROSS_COMPILE=arm-linux-gnueabi- HOSTCFLAGS="-O2 -fcommon -w" "$@"; }
# The vendor's ARCH_MSTAR platform is not public; stand in a bare ARMv7 platform
# without the options that would change structures or vermagic.
python3 - "$K/arch/arm/Kconfig" <<'P'
import sys
p=sys.argv[1]; s=open(p).read(); i=s.index('config ARCH_MULTIPLATFORM\n'); j=s.index('\nconfig ',i+5)
open(p,'w').write(s[:i]+s[i:j].replace('\tselect ARM_PATCH_PHYS_VIRT\n','')+s[j:])
P
cp "$HERE/43A5FE-4.19.79.config" "$K/.config"
(cd "$K" && ./scripts/config -d GCC_PLUGINS -e ARCH_MULTIPLATFORM -e ARCH_MULTI_V7 -d ARCH_VIRT -d CACHE_L2X0 \
  -m USB_SERIAL_CH341 -d CFG80211 -e EXPERT -e EMBEDDED -d ARM_PATCH_PHYS_VIRT --set-val PHYS_OFFSET 0x20200000)
mk olddefconfig >/dev/null
mk -j8 modules_prepare >/dev/null
mk SUBDIRS=drivers/usb/serial modules >/dev/null
OUT=$ROOT/firmware/usb-serial-ch341; mkdir -p "$OUT"
"$BIN/arm-linux-gnueabi-strip" --strip-debug -o "$OUT/ch341-43A5FE-4.19.79+.ko" "$K/drivers/usb/serial/ch341.ko"
v=$(strings "$OUT/ch341-43A5FE-4.19.79+.ko" | grep '^vermagic=')
[ "$v" = "vermagic=4.19.79+ SMP preempt mod_unload ARMv7 " ] || { echo "wrong $v" >&2; exit 1; }
sha256sum "$OUT/ch341-43A5FE-4.19.79+.ko"

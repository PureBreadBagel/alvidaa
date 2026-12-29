#!/bin/sh
# ch341.ko on the 43A5FE. load/unload use /tmp and do not survive a reboot;
# install/uninstall add or remove the boot autostart.
# Usage: TV_HOST=<ip> load.sh load|unload|status|install|uninstall
set -eu
HERE=$(cd "$(dirname "$0")" && pwd); TV=$HERE/../../server/tv; KO=$HERE/../../firmware/usb-serial-ch341/ch341-43A5FE-4.19.79+.ko
export NT="$HERE/../launcher-host/never-touch.cjs"
case "${1:-}" in
load)
  "$TV" 'umask 077; mkdir -p /tmp/alvidaa-ch341 && cat > /tmp/alvidaa-ch341/ch341.ko' < "$KO"
  # Exact running build only: the module is matched to this kernel's structures.
  "$TV" 'case "$(cat /proc/version)" in "Linux version 4.19.79+ (gfkfcmo@49ed99b3b196)"*"Tue Sep 30 05:42:42 CST 2025"*) ;; *) echo "refusing: different kernel build" >&2; exit 1;; esac
    grep -q "^ch341 " /proc/modules && { echo "already loaded"; exit 0; }
    insmod /tmp/alvidaa-ch341/ch341.ko && echo loaded' ;;
unload) "$TV" 'rmmod ch341 && rm -rf /tmp/alvidaa-ch341 && echo unloaded' ;;
status) "$TV" 'cat /var/local/alvidaa-ch341/status 2>/dev/null; grep "^ch341 " /proc/modules || echo "not loaded"; ls -l /sys/bus/usb-serial/devices; dmesg | grep -iE "ch341|ttyUSB" || true' ;;
install)
  node -e 'for(const p of process.argv.slice(1))require(process.env.NT).assertSafe(p)' /var/local/alvidaa-ch341/ch341.ko /var/local/otaTest.sh
  sh -n "$HERE/boot-apply.sh"
  "$TV" 'umask 077; mkdir -p /var/local/alvidaa-ch341 && cat > /var/local/alvidaa-ch341/ch341.ko' < "$KO"
  "$TV" 'umask 077; cat > /var/local/alvidaa-ch341/apply.sh && chmod 700 /var/local/alvidaa-ch341/apply.sh' < "$HERE/boot-apply.sh"
  "$TV" 'set -e; D=/var/local/alvidaa-ch341; H=/var/local/otaTest.sh; N=$H.new-ch341
    [ "$(md5sum < $D/ch341.ko)" = "'"$(md5sum < "$KO")"'" ] || { echo "transfer mismatch" >&2; exit 1; }
    md5sum < $D/ch341.ko > $D/ch341.md5; rm -f $D/disabled $D/attempts
    if grep -q "BEGIN ALVIDAA_CH341_V1" $H; then echo "autostart already in the hook; files refreshed"; sync; exit 0; fi
    [ -e $H.pre-ch341 ] || cp -p $H $H.pre-ch341
    cp -p $H $N
    cat >> $N <<"FRAG"

# BEGIN ALVIDAA_CH341_V1
if [ -x /var/local/alvidaa-ch341/apply.sh ] && [ ! -e /var/local/alvidaa-ch341/disabled ]; then
    /var/local/alvidaa-ch341/apply.sh </dev/null >/dev/null 2>&1 &
fi
# END ALVIDAA_CH341_V1
FRAG
    sh -n $N; mv $N $H; sync; echo installed' ;;
uninstall)
  "$TV" 'set -e; H=/var/local/otaTest.sh; N=$H.new-ch341
    if grep -q "BEGIN ALVIDAA_CH341_V1" $H; then
      cp -p $H $N; sed "/^# BEGIN ALVIDAA_CH341_V1/,/^# END ALVIDAA_CH341_V1/d" $H > $N; sh -n $N; mv $N $H
    fi
    ! grep -q "^ch341 " /proc/modules || rmmod ch341
    rm -rf /var/local/alvidaa-ch341; sync; echo "uninstalled (hook backup kept: $H.pre-ch341)"' ;;
*) echo "usage: $0 load|unload|status|install|uninstall" >&2; exit 2 ;;
esac

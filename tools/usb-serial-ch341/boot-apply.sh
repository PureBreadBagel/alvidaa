#!/bin/sh
# Loads ch341.ko at boot on the 43A5FE. Installed by load.sh install; see README.md.
# Off switch: touch /var/local/alvidaa-ch341/disabled
set -u
D=${ALVIDAA_CH341_DIR:-/var/local/alvidaa-ch341}
P=${ALVIDAA_CH341_PROC:-/proc}
DELAY=${ALVIDAA_CH341_DELAY:-10}; SETTLE=${ALVIDAA_CH341_SETTLE:-20}
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin:/var/local/tvtools/bin
log() { echo "$1" > "$D/status"; }

[ ! -e "$D/disabled" ] || exit 0
grep -q '^ch341 ' "$P/modules" && { log "already loaded"; exit 0; }

# Boots that died while loading leave a count behind; stop after two in a row.
n=0; [ ! -f "$D/attempts" ] || n=$(cat "$D/attempts")
case "$n" in ''|*[!0-9]*) n=0 ;; esac
if [ "$n" -ge 2 ]; then
  touch "$D/disabled"; rm -f "$D/attempts"; sync
  log "disabled: two boots in a row ended while loading the driver"; exit 1
fi

# The module matches one exact kernel build. A firmware update must not load it.
case "$(cat "$P/version")" in
  "Linux version 4.19.79+ (gfkfcmo@49ed99b3b196)"*"Tue Sep 30 05:42:42 CST 2025"*) ;;
  *) log "refused: different kernel build"; exit 1 ;;
esac
[ "$(md5sum < "$D/ch341.ko")" = "$(cat "$D/ch341.md5")" ] || { log "refused: module file changed"; exit 1; }

sleep "$DELAY"   # let SSH start first, so a bad module can still be switched off
[ ! -e "$D/disabled" ] && [ ! -e /var/local/hook.off ] || exit 0
echo $((n + 1)) > "$D/attempts"; sync
if insmod "$D/ch341.ko" 2> "$D/error"; then
  sleep "$SETTLE"; rm -f "$D/attempts" "$D/error"; sync; log "loaded"
else
  rm -f "$D/attempts"; log "insmod failed, see $D/error"; exit 1
fi

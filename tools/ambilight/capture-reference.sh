#!/bin/sh
# Run manually on the TV later. One stock capture at a time; stop on failure.
# Optional arguments after COUNT are the renderer path, LEDs and destination.
set -eu
if [ "$#" -ne 1 ] && [ "$#" -ne 7 ] && [ "$#" -ne 8 ]; then
    echo "usage: $0 COUNT [RENDERER TOP RIGHT BOTTOM LEFT DEST [PORT|BAUD]]" >&2
    exit 2
fi
count=$1
shift
case "$count" in ''|*[!0-9]*) exit 2;; esac
[ "$count" -ge 1 ] && [ "$count" -le 30 ] || exit 2
bb=${AMBILIGHT_BUSYBOX:-/var/local/tvtools/busybox}
screenshot=${AMBILIGHT_SCREENSHOT:-/usr/local/bin/screenshot}
if [ ! -x "$bb" ]; then
    if command -v busybox >/dev/null 2>&1; then
        bb=busybox
    else
        bb=''
    fi
fi
run_bb() {
    if [ -n "$bb" ]; then
        "$bb" "$@"
    else
        "$@"
    fi
}
dir=$(run_bb mktemp -d /tmp/alvidaa-ambilight.XXXXXX)
trap 'run_bb rm -rf "$dir"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
# The vendor capture service writes the PNG asynchronously under its own UID.
if [ -n "${AMBILIGHT_CAPTURE_OWNER:-}" ]; then
    run_bb chown "$AMBILIGHT_CAPTURE_OWNER" "$dir"
fi
printf 'frame,start_uptime_s,complete_uptime_s,bytes\n' >&2
render_frame() {
    renderer=$1
    shift
    "$renderer" --png "$path" "$@"
}
i=1
while [ "$i" -le "$count" ]; do
    name="capture-$i.png"
    path="$dir/$name"
    read -r start rest < /proc/uptime
    run_bb timeout 5 "$screenshot" "$dir" "$name" >/dev/null 2>&1 || {
        echo 'stock capture request failed; stopping' >&2
        exit 1
    }
    polls=0
    while :; do
        # A complete PNG ends with the IEND chunk and fixed CRC.
        if [ -s "$path" ] && [ "$(run_bb tail -c 12 "$path" | run_bb od -An -tx1 | run_bb tr -d ' \n')" = 0000000049454e44ae426082 ]; then
            break
        fi
        if [ "$polls" -ge 200 ]; then
            echo 'no complete stock frame after 20 seconds; stopping' >&2
            exit 1
        fi
        run_bb sleep 0.1
        polls=$((polls + 1))
    done
    read -r end rest < /proc/uptime
    bytes=$(run_bb wc -c < "$path")
    printf '%s,%s,%s,%s\n' "$i" "$start" "$end" "$bytes" >&2
    if [ "$#" -gt 0 ]; then
        render_frame "$@"
    fi
    run_bb rm -f "$path"
    i=$((i + 1))
done

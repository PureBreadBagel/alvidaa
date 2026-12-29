#!/bin/sh
# Run inside the private temporary deployment directory on the 43A5FE.
# Stop with SIGTERM to this supervisor; capture exits after the current frame.
set -u
bb=/var/local/tvtools/busybox
dir=$1
destination=$2
top=${3:-45} right=${4:-30} bottom=${5:-45} left=${6:-30}
case "$dir" in /tmp/alvidaa-hui-live.??????) ;; *) exit 2 ;; esac
capture_pid=
renderer_pid=
cleanup() {
    trap '' TERM INT HUP
    if [ -n "$capture_pid" ]; then
        kill -TERM "$capture_pid" 2>/dev/null || true
        wait "$capture_pid" 2>/dev/null || true
    fi
    exec 3>&- 4>&-
    if [ -n "$renderer_pid" ]; then
        wait "$renderer_pid" 2>/dev/null || true
    fi
    "$bb" rm -rf "$dir"
}
trap 'exit 0' TERM INT HUP
trap cleanup EXIT
export LD_LIBRARY_PATH=/usr/local/lib/:/opt/lib:/lib:/basic/lib:/vendor/lib:/vendor/lib/appipc:/vendor/lib/utopia:/vendor/lib/utopia/mi_ipc_client:/vendor/lib/directfb:/mslib
"$bb" mkfifo "$dir/frames" "$dir/messages" || exit 1
# The vendor library logs two harmless lines per frame; keep them out of tmpfs.
"$bb" grep -v MsOS_ReadMemory < "$dir/messages" &
exec 3> "$dir/messages"
printf 'live supervisor pid=%s directory=%s\n' "$$" "$dir"
start_renderer() {
    "$dir/alvidaa-ambilight" --raw 160 90 "$top" "$right" "$bottom" "$left" "$destination" < "$dir/frames" 3>&- &
    renderer_pid=$!
    exec 4> "$dir/frames" # keeps the renderer running while capture restarts
}
start_renderer
while :; do
    "$dir/hui-capabilities" --stream 0 > "$dir/frames" 2>&3 3>&- 4>&- &
    capture_pid=$!
    wait "$capture_pid"
    result=$?
    capture_pid=
    # 3: one capture failed after a good run. A new process recovers in about 0.1 s.
    [ "$result" -ne 3 ] || continue
    exec 4>&-
    wait "$renderer_pid" || true
    renderer_pid=
    printf 'capture ended status=%s; checking availability again in 1 second\n' "$result"
    "$bb" sleep 1
    start_renderer
done

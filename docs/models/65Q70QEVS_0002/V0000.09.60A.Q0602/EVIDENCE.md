# 65Q70QEVS_0002 V0000.09.60A.Q0602 (65Q70QEVS_0002) — evidence ledger

| Claim | Evidence | Source |
| --- | --- | --- |
| FaaS `fetcher.fetchFile` writes as uid 314 | Measured: written file's owner checked over the root shell after the write, before any privilege escalation step | own testing |
| `superwatch` 83/82 reaches the root socket and installs the IPK | Measured: install/uninstall commands observed to change `opkg`'s package list; confirmed over the established root shell | own testing |
| `postinst` runs as uid 0, full capabilities | Measured: `id`/`cat /proc/self/status` (CapEff) captured from inside the postinst script during a proof run, then reverted | own testing |
| Proof-and-revert leaves no state | Measured: sha256 checksums of the three marker files and the app-list file taken before install and after removal, identical except the markers' own absence | own testing |
| Persistence survives a real reboot | Measured: checksums of `serviceList.json` and the service directory taken before and after one owner-approved power cycle, root shell (Dropbear :2222) reachable again afterward with no manual step | own testing |
| Active channel directory is named `current`, not `CHA`/`CHB` | Measured: `ls` of `/APPS/pkgs/tv.vidaa.jsservice.basic/` over the root shell | own testing |
| `ROOT_BASIC_JS` env var required, value not guessable from layout | Measured: read from `/proc/<pid>/environ` of the running vendor service process; the service failed silently with a hard-coded path until this was read | own testing |
| Removal (both paths) restores the pre-install state | Measured: checksums identical to the pre-install baseline after each of the two teardown paths | own testing |
| DirectFB sideload joins the running session without stopping the vendor UI | Measured: the unmodified `native-app-starter` example ran to completion twice (6 s, 30 s) while the vendor Home process was never signalled; no leftover window or process after either run | own testing |
| Sideload window renders and takes remote input | Owner-observed on screen: window and tiles visible, arrow keys moved the on-screen tile, OK triggered an audible chime (18 key presses on the 30 s run) | owner observation |
| Unit's libc caps out below the cross toolchain's default baseline | Measured: `grep -ao GLIBC_2.[0-9]* /lib/libc.so.6` on the unit listed up to `GLIBC_2.32`; a binary built against the toolchain's default (newer) baseline failed to start with a missing-version linker error before this was pinned down | own testing |
| A 3840x2160 window is accepted | Measured: the example's hard-coded `desc.width`/`desc.height` raised from 1920x1080 to 3840x2160 (native panel resolution), rebuilt unchanged otherwise; the unit accepted it (logged `ready 3840x2160`) and a 10 s run with remote input and audio behaved the same as at 1080p. Whether all 4K pixels reach the panel (rather than being scaled or clipped) was not checked. | own testing |

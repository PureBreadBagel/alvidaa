# 43A5FE V0000.09.09F.P0930 — evidence ledger

All rows **verified** on the reporter's own unit (2026-12-16, with a
follow-up chunk-staging probe 2026-12-17), LAN-local, via
`server/vidaa_server.py` serving read-only probe pages (`fingerprint-full.html`,
`recon.html`'s auto-run, and three purpose-built scratch pages,
`probes/rc-local-readonly.html`, `probes/filewrite-size-probe.html`, and the
`c.html` chunk-staging probe, all containing no `fileWrite` call to any path
outside scratch files that are emptied before exit). In the original session no
`otaTest.sh` hook or any file outside the scratch probes was written. **The
2026-12-17 follow-up did install a root hook** (fetch lane) and is recorded
separately below.

| Claim | Evidence | Source |
| --- | --- | --- |
| `Hisense_GetFirmWareVersion` = `V0000.09.09F.P0930` | direct call return | `fingerprint-full.html` report |
| `Hisense_GetChipSetName` = `MTK9602` | direct call return | `fingerprint-full.html` report |
| `Hisense_GetModelName` = `43A53FEVS_0004` | direct call return | `fingerprint-full.html` report |
| `Hisense_GetSerialType` = `43A5FE` | direct call return | `fingerprint-full.html` report |
| `Hisense_GetRegion` = `EU_A` | direct call return | `fingerprint-full.html` report |
| `Hisense_GetOSVersion` = `U09.09`, `Hisense_GetApiVersion` = `3.0.1` | direct call return | `fingerprint-full.html` report |
| Browser: Chromium `111.0.0.0`, `armv7l` | `navigator.userAgent` | `fingerprint-full.html` report |
| SSDP `:3366/dd.xml` reports `modelName=43A5FE` (older schema, no `transport_protocol` field) | raw HTTP GET | manual `curl` against the TV from the LAN host |
| SSDP `:38400/MediaServer/rendererdevicedesc.xml` `modelDescription`: `transport_protocol=3290`, `macWifi=<redacted>`, `macEthernet=<redacted>`, `region=0`, `platform=1`, `voice=2` | raw HTTP GET + SSDP M-SEARCH discovery | manual probe against the TV from the LAN host |
| `fileRead` with `../` traversal from `/APPS` reads absolute paths outside the chroot | 6 successful reads (`rc.local`, two `start-*.sh` scripts, `OEMfacstart.sh`, `startgui.sh`, `/proc/uptime`); correct `ENOENT` for paths that don't exist on this build (`/etc/init.d/rc.local`, `/usr/local/bin/openssh/*`, `/usr/local/bin/start-hisense.sh`) | `recon.html` auto-run + `probes/rc-local-readonly.html` reports |
| `/etc/rc.d/rc.local` execs `/var/local/otaTest.sh` as root if present | full file contents read verbatim (quoted in README) | `probes/rc-local-readonly.html` report |
| `/var/local` is the rw ext4 partition `mmcblk0p39`, `chmod 777` at boot | read from `/usr/local/scripts/start-hisense.sh` | `probes/rc-local-readonly.html` report |
| `icmp_echo_ignore_all` is set to `1` explicitly at boot | read from the same script | `probes/rc-local-readonly.html` report |
| No existing root hook on this unit at time of testing | `fileRead` on `otaTest.sh`, `otaTest.log`, `hook.off` all `ENOENT` | `probes/rc-local-readonly.html` report |
| `fileWrite`/`fileRead` round-trip the full `0x00`–`0xFF` byte range exactly, at 256 B–49,152 B | byte-for-byte comparison in-page, both directions, two separate runs | `probes/filewrite-size-probe.html` reports |
| 65,536 B write/readback is inconsistent run-to-run (one run: +1 byte on readback; repeat run at the same size: clean) | two separate test runs at the identical size, differing results | `probes/filewrite-size-probe.html` reports, run 1 vs. run 2 |
| 262,144 B readback returns 3 extra bytes | byte-for-byte comparison in-page | `probes/filewrite-size-probe.html` report, run 1 |
| 1,048,576 B write reports success but immediate readback fails outright | `fileRead` call itself returned not-ok | `probes/filewrite-size-probe.html` report, run 1 |
| 1,966,080 B `fileWrite` call itself fails | `fileWrite` call returned not-ok | `probes/filewrite-size-probe.html` report, run 1 |
| Chunked staging at 48 KiB is **not** reliably byte-exact under load: 3 of 13 parts (indices 1, 6, 8) corrupted on readback — same length, wrong bytes, `write_ok` and `read_ok` both true; 466,944 / 614,400 B staged clean (~23 % part failure) | per-part byte-for-byte comparison in-page, 600 KB payload split into 48 KiB parts | `c.html` chunk-staging report, 2026-12-17 |
| Browser tool-presence check (`sh`, `cat`, `busybox`, `sha256sum`, `md5sum`, `wget`, `curl`) inconclusive for all — read-existence check returns neither data nor ENOENT for these paths | `fileRead` existence probe | `c.html` chunk-staging report, 2026-12-17 |
| MQTT pairing rejected on all four auth profiles (modern/middle/standard/legacy), `rc=None` (no CONNACK at all) | `server/pair.py` run against the unit, self-signed fallback cert | pairing session log |
| TLS handshake itself fails with `TLSV1_ALERT_UNKNOWN_CA` for a self-signed client cert (isolates the rejection to the TLS layer, not MQTT auth) | raw `ssl`/`socket` probe against `:36669`, bypassing `paho-mqtt` | manual Python TLS probe |

## Follow-up session (2026-12-17): root install + OTA freeze

All rows **verified** on the same owner's unit, LAN-local, via a root shell.

| Claim | Evidence | Source |
| --- | --- | --- |
| Root hook written to `/var/local/otaTest.sh` byte-exact via the file bridge (backup first; read-back compared equal on try 1) | `write_ok`+`read_ok`+`byte_exact` all true, 1 attempt | `hookinstall-43A5FE` report |
| On boot, `rc.local` runs the hook as root; it fetches `tvtools.tar.gz` over bash `/dev/tcp`, untars to `/var/local/tvtools`, starts dropbear `:2222` | `:2222` opened ~138 s after reboot; `host_ed25519` present (dropbearkey ran) | port probe + on-device `ls` |
| Pubkey root login works; **`Uid: 0 Gid: 0`** | read `/proc/self/status` over the SSH session | on-device |
| Stripped `armv7` static-PIE binaries execute natively on MTK9602 | `dropbearkey` generated the host key and `dropbear` serves on-device | on-device |
| No interactive TTY: kernel has no `devpts` (`mount -t devpts` → "unknown filesystem type") and no legacy BSD ptys; root shell is the `rootlogin.sh` gate | `/proc/mounts`, `mount` rc=32, `/dev` listing, `/etc/passwd` | on-device |
| No-PTY pipe shell (`exec /bin/sh`, no PTY request) runs commands as root | returned `uid 0` + directory listings over a piped session | on-device |
| First `tvtools` busybox built minimal (16 applets — telnetd + deps); `cat`/`grep`/`tail`/`id`/`sha256sum` absent | "applet not found" for each | on-device |
| Rebuilt busybox 1.36.1 from `defconfig` (static `armv7`, zig/musl), **401 applets**, pushed over SSH and applet-symlinked into `/var/local/tvtools/bin`; hook self-heals the symlinks each boot | `busybox --list \| wc -l` = 401; bare `cut`/`sed`/`id`/`sha256sum` run on-device | on-device |
| Persistence: `/var/local` is `/dev/mmcblk0p39` `ext4` (flash, not tmpfs); `rc.local` contains the stock `otaTest.sh` exec; hook + binaries + keys all on that partition | `/proc/mounts`, `/etc/rc.d/rc.local`, `ls -l` | on-device |
| OTA freeze L1: TV uses Google DoH (`8.8.8.8`/`8.8.4.4:443`) for `*.vidaahub.com`; `iptables OUTPUT` REJECT applied live + in hook | `iptables -L OUTPUT` shows both REJECT rules | on-device |
| OTA freeze L2: `/etc/hosts` → `/tmp/hosts` (writable tmpfs), `nsswitch` `hosts: files dns`; update hosts null-routed to `0.0.0.0` (re-applied each boot) | `/tmp/hosts` contents, `nsswitch.conf`, symlink target | on-device |
| **Native C++ DirectFB launcher (Lane 4) — ABI gate passes**: TV `libstdc++.so.6` provides GLIBCXX up to `3.4.28` and CXXABI up to `1.3.12`, above the bundle's `≤3.4.22`/`≤1.3.9` ceiling; SELinux Permissive, so stock UI restores in place (no reboot) | `strings /lib/libstdc++.so.6`, `getenforce` | on-device |
| `install-standalone.py doctor` auto-probed the unit and matched the **verified** `mtk9602-hisenseui` profile (`lmq` IPC, `lomodelrpc`, hotkeys `application-config-eu-au.ini`, in-place restore) | runner `doctor` JSON, all checks green with `--bundle` | on-device |
| **60 s RAM trial** ran the native launcher: `first-frame` ~0.8 s after `ownership-granted`, ~59 s on-screen, then clean in-place restore (stock `hisenseUI` pid live, `/dev/shm/alvidaa-trial` gone, nothing persisted) | runner `trial` telemetry + post-check | on-device |
| **Persistent install** to `/APPS/alvidaa/directfb` (immutable folder protection), boot autostart hooked into our `/var/local/otaTest.sh` root lane (not `/APPS/installer.ipk`, which is absent), boot tweaks = launcher-boot-curtain + boot-animation-maxtime | runner `status`: `enabled/hookIntact/filesIntact/bootTweaksIntact` all true; `otaTest.sh` carries the fragment + all root bits, `sh -n` OK | on-device |
| **Reboot-persistence confirmed**: a full power cycle (vendor `/bin/reboot`→`/basic/mtk_reboot`) cold-booted and the launcher **auto-started** via the hook — fresh uptime 62 s, dropbear up, supervisor+UI running, `first-frame` in the boot log, OTA freeze re-applied | post-boot SSH checks + supervisor log | on-device |
| **Power/standby fix (model profile)**: the generic `auto-hisenseui` profile renders but the power key does not enter standby; the stock verified `mtk9602-hisenseui` profile won't start (`preparation-error: unsupported firmware or Plex profile` — its SHA pins are `P1015`-specific). A relaxed-pin derivative `mtk9602-hisenseui-09f` (`ipcQueue: lmq`, `modelRpc: lomodelrpc`, `skipFirmwarePins: true`, empty Plex/secureExec pins) starts clean **and the power button enters standby — owner-confirmed** | runner install/`status`, supervisor log `first-frame`, physical remote test | on-device |
| Reboot method: busybox `reboot` (first on the login `PATH`) is ignored by this vendor init; the working reboot is `/bin/reboot`→`/basic/mtk_reboot` **run attached in the foreground** (detached/`setsid` invocations are reaped). `iptables` is at `/usr/local/bin/iptables`, off the bare dropbear `PATH` | repeated reboot attempts + `find` | on-device |

Bundle provenance: `alvidaa-directfb-armv7.tar.gz` from the `carteakey/alvidaa`
`v4.0` release, sha256 `1efc0e13350db22c60bcfcb9ab0b3c6594ed117fbf85dde6e0db8f2e48ef59cf`
(matches the shipped `.sha256`).

Three runner gotchas logged while installing:

1. The runner forces `StrictHostKeyChecking=yes`, so `--known-hosts /dev/null`
   aborts with `Cannot check existence of …` (ssh rc 255). Pass a real
   `known_hosts` (e.g. from `ssh-keyscan -p 2222 <ip>`).
2. `--auto-hook` only looks for `/APPS/installer.ipk` or
   `/var/local/{alvidaa/,}boot-hook.sh`; this unit has none, so the hook came
   back `null` (install otherwise complete, but no boot autostart). Use
   `--hook-script /var/local/otaTest.sh` to reuse the existing root boot lane.
3. `install` refuses to reuse an existing tree (`mkdir` of the install dir
   fails), so it is **not** idempotent for adding a hook; `uninstall` first, or
   install clean. A failed `--hook-script` re-install rolled back
   transactionally — `operation-ui/.../app.js` restored to its original sha
   (`42ff3268…`), boot tweaks reverted — leaving only an empty `/APPS/alvidaa`
   residue dir, which was removed before the clean reinstall.

## What was not tested

- Root install, boot hook, SSH/telnet — done in the 2026-12-17 follow-up (above);
  telnet on `:2323` is started by the hook but was not exercised (no-PTY limits
  apply there too).
- Pairing with the real `CN=VidaaAppAndroidV01` certificate.
- `devtools_forge`, `identity_gate`, `euladpp_untar` — all untested on this unit.
- Chunked file-bridge writes with per-chunk verification, as a workaround for
  the size-limit finding above, were executed (`c.html`, 2026-12-17) and found
  unreliable (~23 % part corruption). A write-verify-**retry** variant, and a
  smaller chunk size, were not tested — the chain pivoted to the fetch lane.

## "This app cannot be launched right now" after boot (2026-12-21)

After a power cycle every launch was refused (a sideloaded tile three times, YouTube
once). The `native-launch-refused` rows had every gate true except
`idleStatus`: the shared status slot held `Youtube/registered` while the
source was `None` and the resident apps were stopped. The broker's idle list
named exact app/state pairs, and this pair was not on it; the previous
refusal (browser or teletext in `finish_suspend`) was the same fault.

For the `mtk9602-hisenseui-09f` profile the rule is now about the state, not
the app: with source `None` and resident apps idle, `registered`, `paused`,
`background`, `finish_suspend`, `stopped` and `failed` are all accepted from
any app. `started`, `resumed`, unknown states and any active source still
refuse. Broker tests cover both sides.

Installed as a supervisor swap on the same boot (md5
`a323c2eb0be78a1bc35550f4bce03318`); the launcher returned with
`ui-ready-notified`. Launching after a cold boot, the condition that caused
the refusal, is not yet confirmed. Rollback: with the launcher stopped through
the `disabled` marker, restore
`bin/alvidaa-supervisor.bak-pre-passive-status43`, remove the marker and run
`boot.sh`.

## Miracast under the replacement launcher (2026-12-23, read-only survey)

The survey itself changed nothing on the TV. A live phone test followed, below.

Observed with the replacement launcher running:

- `wpa_supplicant` manages `p2p0`, which is idle (`DISCONNECTED`).
  `wifi_display` is 1 and WFD subelement 0 is `0006001100000064`: primary
  sink, session available. Actual phone discovery is untested.
- Strings in `tvmain` show the Miracast service, RTSP client and player live
  there. `tvmain` runs under the replacement launcher.

Stock contract, read from `/APPS/channelA/system-ui/apps/miracast` and `sdk.js`:

| Model key | Role |
| --- | --- |
| `kilby.sl2.i32.miracast.switchToMiracastRequest` | becomes 1 when a phone wants the screen |
| `kilby.sl2.i32.miracast.switchToMiracast` | UI reply: 1 allows, 0 refuses |
| `kilby.sl2.i32.miracast.status` | 6 connected, 14 playing, 7 connect failed, 10 disconnected, 18 stopped |
| `kilby.sl2.action.miracast.stop` | `"2"` disconnects, `"3"` stops |
| `kilby.sl2.vint32.miracast.p2pconfig` | `[supported, switch]` |

On a request the stock UI checks EULA and blocking pages, switches the source
to `miracast`, waits up to 5 s for that source to become current, then replies
1. The replacement launcher observes none of these keys, and
`native_source::physical` admits only TV, AVS and HDMI1-3. Expected result,
not yet tested: a phone's request goes unanswered, and a Screen Sharing input
cannot be opened from Home.

### Live phone test (2026-12-23, OnePlus Nord AC2003)

- As found, the phone could not see the TV. `p2p0` had received 0 packets.
- `wpa_cli -i p2p0 p2p_ext_listen 300 1000` made the TV visible as
  `Smart TV`. Station Wi-Fi was still connected 8 s later. The setting is
  runtime only; the test scheduled a bare `p2p_ext_listen` 300 s later to
  cancel it.
- Tapping the TV reached it: the peer record showed
  `flags=[REPORTED][PEER_WAITING_RESPONSE]`, `status=1`. No group formed and
  no RTSP connection was seen, so nothing on the TV accepted the request.
- `kilby.sl2.vint32.miracast.p2pconfig` reads `[0,0]`: this model does not
  offer the always-on switch, so Screen Sharing has to be opened first. The
  switch was not written. `miracast.status` was 0 (idle).
- Stock start, from `537.js` and `sdk.js` (run in the next section): action
  `kilby.sl2.action.source.switch` with `[timestamp, 4, payload]`, payload id
  and name `miracast`, `appType` `uiAppType`, `reloadTV` `"0"`.
- TV name: `kilby.str.system.machinename` changed from `Hisense VIDAA TV` to
  `Hisense TV` at the owner's request, and read back. The Wi-Fi Direct name
  still read `Smart TV` about 40 s later. Rollback: write the old name back.
- The test tool is local, in `firmware/directfb-launcher/miracast43/`. Its TV
  copy is in `/dev/shm/alvidaa-mirctl` and is gone after a reboot.

### Miracast session reached playback (2026-12-23)

`mirctl cast` sent the stock start for 120 s with the replacement launcher
still drawing. The OnePlus Nord AC2003 connected.

| Time | Observation |
| --- | --- |
| 09:59:49 | status 2 (started), path `miracast`, app `miracast/started`; input stays `HDMI3` |
| 09:59:50 | `wlan0` DISCONNECTED; Wi-Fi Direct name becomes `Hisense TV` |
| 10:00:03 | group interface `p2p1` appears |
| 10:00:05 | status 6 (connected) |
| 10:00:10 | status 14 (playing), held until the timed stop at 10:01:49 |
| 10:01:52 | `wlan0` COMPLETED again, 3 s after the stop |
| 10:01:56 | status 18 (stopped), source `None`, path `HDMI3`, `miracast/stopped` |

- The owner saw no picture. Likely cause: the launcher surface covered the
  video plane. Not yet confirmed with the launcher's graphics released.
- `switchToMiracastRequest` stayed 0: opening Screen Sharing first needs no
  UI reply.
- The TV leaves its Wi-Fi network for the whole session, SSH included.
- `NativeModelService::policy()` requires
  `kilby.sl2.i32.local.network.available` to be 1, and `exit_to_input` calls
  it. A Screen Sharing route must therefore stop Miracast first and wait for
  Wi-Fi before the normal return, or use its own return path.

### Screen Sharing in the launcher (2026-12-23)

Phone test with the new launcher: the owner confirmed the phone picture is
visible on the TV.

The first session reached status 14 (playing) but the owner saw no picture. The
suspected cause is the launcher's opaque window covering the video plane; this
is not yet confirmed.

Launcher change (`native_model_service.hpp`, `native_replacement.cpp`):

- `Screen Sharing` tile (`MIRACAST`) at the end of the inputs list, offered only
  when the model exposes `miracast.status` and `miracast.stop`.
- The tile starts the source. At status 14 the launcher window goes to opacity 0,
  the same mechanism as a live input. It also adopts a session started elsewhere.
- Back, Home or Exit sends `miracast.stop "3"`, waits 3 s, then restores the
  previous input. The same happens after 120 s without video, or 5 s after
  playing video is lost.

Installed UI md5 `42de897d79f84ce4212d28d1a01721eb`; first frame seen after the
swap, same boot. The previous binary (`c71fd3f51879adc4fe49e9e188048d3b`, which
rebuilt byte-identical from the source before this change) is
`bin/alvidaa-ui.bak-pre-share43`. Rollback: `disabled` flag, wait for the PID
file to go, copy the backup over `bin/alvidaa-ui`, remove the flag, run `boot.sh`.

Tests: the native launcher modules give the same results before and after the
change, including failures in navigation, parity, plex-finish, source-signal and
supervisor-broker that were already there.

Recorded session: started 10:12:07 (status 2), connected 10:12:25 (6), playing
10:12:30 (14), stopped with Back 10:13:33 (18). The owner confirmed the picture
and the return to the home screen. Same launcher PID and boot ID throughout, no
new supervisor log lines, and `wlan0` COMPLETED at 10:14:10. Not yet tested: the
120 s and 5 s time limits, volume keys during a cast, and the restored input.

The installed build also applies volume keys while the launcher is hidden, by
calling `adjust_setting` directly. `test_native_navigation` forbids that call in
`native_replacement.cpp`, so the piece is left out of the committed version until
it goes through the settings adapter. A build of the commit therefore differs
from the installed one.

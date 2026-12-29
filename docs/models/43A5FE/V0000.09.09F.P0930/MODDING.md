# 43A5FE V0000.09.09F.P0930 — modding notes

**Root achieved** on this unit in a follow-up session (2026-12-17), on the
owner's own device, LAN-local. The read-only primitive recorded in the
original session (2026-12-16, see [README.md](README.md)) was taken through to
a working, persistent root shell. Architecture and evidence below; the literal
hook script, key material, and host addresses are intentionally left out, as
with the sibling `43A6K` / `43E7HQ` guides.

## Lane 1 (no-root launcher)

Still blocked — MQTT pairing fails at the TLS layer (`TLSV1_ALERT_UNKNOWN_CA`)
with a self-signed client certificate; this build validates the client cert's
CA, so pairing needs the real `CN=VidaaAppAndroidV01` certificate from the
official VIDAA Smart TV Android app (not attempted here). See
[01-mqtt-bridge.md](../../50A51HUV/09.01O.P0813/findings/01-mqtt-bridge.md).

## Root lane — what worked

The file-bridge binary-staging route does **not** work on this build (chunked
48 KiB writes corrupt ~23 % of parts under load — see [EVIDENCE.md](EVIDENCE.md)).
The route that worked is the **fetch lane**:

1. Write only the small text hook to `/var/local/otaTest.sh` through the file
   bridge, with a **byte-exact read-back-and-retry** (a single ~6–8 KB write is
   inside the reliable band; the retry covers the intermittent corruption).
2. `rc.local` execs the hook as root at boot. It pulls a `tvtools.tar.gz`
   bundle (busybox + static dropbear + dropbearkey) over bash `/dev/tcp` from a
   LAN host, untars to `/var/local/tvtools`, and starts dropbear on `:2222`
   (pubkey-only) and telnetd on `:2323`. No binary ever crosses the file bridge.

**Binaries:** static-PIE `armv7` (ELF32 ARM v7, EABI5 hard-float, musl, built
with `zig cc -target arm-linux-musleabihf`). They execute natively on this
MTK9602 — `dropbearkey` generated the host key on-device and `dropbear` serves,
confirming the arch is correct. Strip them (`-s` at link) before bundling:
unstripped they were ~2.5 MB each and pushed the bundle to ~1.9 MB, right into
this build's file-bridge failure zone; stripped, the whole bundle is ~650 KB.

### No interactive TTY on this firmware

The kernel has **no `devpts`** (`mount -t devpts` → "unknown filesystem type")
and **no legacy BSD ptys**, so dropbear/telnet cannot allocate a pseudo-terminal
— an interactive login fails with `PTY allocation request failed` /
`shell request failed`. Root's login shell is also a gate
(`/usr/local/scripts/rootlogin.sh`), not `/bin/sh`.

Workaround: a **no-PTY pipe shell**. Connect without requesting a PTY and force
the shell, e.g. `ssh … root@tv 'exec /bin/sh'`, then type commands over the
pipe (export `PATH` first — dropbear sessions start with none). Fully functional
for running commands; no prompt, history, job control, or `Ctrl-C`. A TTY would
need a kernel/dropbear-side change (devpts isn't compiled in) and isn't worth it
for command execution.

### On-TV tooling (busybox)

The first `tvtools` bundle shipped a minimal busybox (telnetd + a handful of
applets — no `cat`/`grep`/`sha256sum`/etc.). It was rebuilt from `defconfig`
(busybox 1.36.1, same `armv7`/musl/`zig cc` toolchain, static, `WERROR`/`TC`
off for a clean cross-build) to **401 applets**, pushed over the root SSH lane
(the update channel once root is up — no fetch host, no reboot), with its applet
symlinks installed into `/var/local/tvtools/bin`. The hook re-runs
`busybox --install -s /var/local/tvtools/bin` each boot so the symlinks
self-heal. Put that dir first on `PATH` and the full coreutils set works as bare
commands:

```sh
export PATH=/var/local/tvtools/bin:/usr/local/bin:/usr/local/scripts:/bin:/usr/bin:/sbin:/usr/sbin:$PATH
```

### Persistence

Confirmed across reboots. `/var/local` is `/dev/mmcblk0p39` (`ext4`, persistent
flash, not tmpfs); the stock `/etc/rc.d/rc.local` runs `/var/local/otaTest.sh`
as root every boot; the hook relaunches the services and an immortal watchdog
resurrects them. The kill-switch (`touch /var/local/hook.off`) and full teardown
(`rm -rf /var/local/otaTest.sh /var/local/tvtools /var/local/roothome`) both work.
Does **not** depend on the fetch host staying up after the first boot — the
binaries persist on flash; a failed re-fetch just logs `FETCH-FAILED` and the
existing `tvtools` are used.

## OTA freeze (stop firmware updates)

Updating this firmware is the main threat to a persistent install, and plain
LAN DNS blocking is defeated because the TV does **DNS-over-HTTPS to Google
(`8.8.8.8` / `8.8.4.4` on `:443`)** for `*.vidaahub.com`. Two layers, both
applied live and baked into the hook so they re-apply each boot:

**Layer 1 — kill the DoH bypass:**

```sh
iptables -I OUTPUT 1 -d 8.8.8.8 -p tcp --dport 443 -j REJECT
iptables -I OUTPUT 1 -d 8.8.4.4 -p tcp --dport 443 -j REJECT
```

**Layer 2 — null-route the update hosts.** `/etc/hosts` is a symlink to
`/tmp/hosts` (writable tmpfs) and `nsswitch.conf` is `hosts: files dns` — so a
hosts entry beats DNS *and* the DoH path. Since `/tmp` is tmpfs, the hook
re-writes these each boot:

```
0.0.0.0 ota-tv.vidaahub.com
0.0.0.0 upgrade-plc-tv-eu.vidaahub.com
0.0.0.0 upgrade-plc-tv-ee.vidaahub.com
0.0.0.0 upgrade-cus.prod-eu-c.az.vidaahub.com
```

(`ota-tv` and `upgrade-plc-tv-eu` are the two listed in this unit's
`/APPS/domain/domain_list.json`; the `-ee` and Azure-CDN hosts are added from
the cross-model endpoint set for safety. IP-level blocking is avoided — the
Azure CDN rotates addresses.) This is network-layer only; `/OAD` and the OTA
flag are never touched (`never-touch.json`).

## Native C++ launcher (Lane 4, DirectFB)

With root up, the native DirectFB launcher
([guide](../../../launcher/DIRECTFB-NATIVE-LAUNCHER.md)) runs here: it replaces
`hisenseUI` as the home, UID 311, straight on the TV's DirectFB/Fusion layer —
no browser. This unit auto-matched the **verified** `mtk9602-hisenseui` profile
(same SoC family as the proven `55A7KAU`/`50A51HUV` units), the libstdc++ ABI
gate passes (GLIBCXX `3.4.28` / CXXABI `1.3.12` ≥ the bundle's `3.4.22`/`1.3.9`
ceiling), and SELinux is Permissive so the stock UI restores in place with no
reboot.

Install is driven entirely from the host by
`backends/directfb-launcher/tv-runner/install-standalone.py` over the root SSH
lane. The ARMv7 bundle (`alvidaa-directfb-armv7.tar.gz`) was the
`carteakey/alvidaa` `v4.0` release asset, sha256-verified against its shipped
`.sha256`. Flow used:

```sh
KH=/path/to/known_hosts   # ssh-keyscan -p 2222 <tv-ip> > "$KH"  (runner forces StrictHostKeyChecking=yes)
RUN='python3 backends/directfb-launcher/tv-runner/install-standalone.py'
A="--host <tv-ip> --port 2222 --key server/keys/roothome/tv_root_ed25519 --known-hosts $KH"

$RUN doctor --bundle alvidaa-directfb-armv7.tar.gz $A     # readiness: all checks green
$RUN trial  --bundle alvidaa-directfb-armv7.tar.gz --trial-seconds 60 --execute $A   # reversible RAM trial
$RUN install --bundle alvidaa-directfb-armv7.tar.gz --hook-script /var/local/otaTest.sh --execute $A
$RUN status --execute $A                                  # enabled/hookIntact/filesIntact/bootTweaksIntact = true
```

Two unit-specific choices worth repeating:

- **Boot autostart = `--hook-script /var/local/otaTest.sh`, not `--auto-hook`.**
  `--auto-hook` only finds `/APPS/installer.ipk` or a `boot-hook.sh`; this unit
  has neither, so it returns `hook: null` (files land but nothing starts at
  boot). Pointing `--hook-script` at the existing root boot hook reuses the
  proven `rc.local → otaTest.sh` lane: the installer appends a delimited,
  removable fragment that starts the supervisor, and all the root/OTA bits in
  `otaTest.sh` are left intact (`sh -n` clean after).
- **`install` is not idempotent** — it refuses to reuse an existing install
  tree. To change the hook, `uninstall` first (needs the `manifest.json` +
  `backup/hook.orig` the install writes) or install clean. A failed re-install
  rolls back transactionally (stock `app.js` restored, boot tweaks reverted),
  leaving only an empty `/APPS/alvidaa` to `rmdir`.

### Model profile: power/standby needs `lmq`/`lomodelrpc`, pins must be relaxed

With **no** `--model-profile`, the installer auto-probes to a generic
`auto-hisenseui` profile (`ipcQueue: auto`, `modelRpc: auto`). The launcher
renders fine on it, **but the power key no longer enters standby** — the
`auto` model-RPC binding doesn't reach the vendor power path.

The stock **verified** `mtk9602-hisenseui` profile has the right bindings
(`ipcQueue: lmq`, `modelRpc: lomodelrpc` — and standby is verified on the
55A7KAU that profile was tuned on), but installing it here makes the supervisor
refuse to start with `preparation-error: "unsupported firmware or Plex
profile"`: its firmware/Plex/secureExec SHA pins are `P1015`-specific and don't
match this `09.09F` build.

The fix is a profile that keeps the verified bindings but relaxes those pins
(exactly what the auto profile does): `skipFirmwarePins: true`,
`plexProfileSha256: ""`, `pinSecureExec: false`, `secureExecSha256: ""`,
`browserFirmwarePins: []`, and `restoreStrategy: in-place`. That profile,
`mtk9602-hisenseui-09f`, is checked in next to this guide as
[`directfb-models.json`](directfb-models.json) and installs with:

```sh
$RUN install --bundle alvidaa-directfb-armv7.tar.gz \
  --models-json docs/models/43A5FE/V0000.09.09F.P0930/directfb-models.json \
  --model-profile mtk9602-hisenseui-09f \
  --hook-script /var/local/otaTest.sh --execute $A
```

With it, the launcher starts (`first-frame`, no `preparation-error`) **and the
power button enters standby normally** (owner-confirmed). It could be upstreamed
into `backends/directfb-launcher/models.json` as the `09.09F` profile.

### Reboot on this firmware

`reboot` is served by busybox on `/var/local/tvtools/bin` (first on our login
`PATH`), and this vendor init ignores it. The working reboot is the vendor
binary `/bin/reboot` → `/basic/mtk_reboot`, **run attached in the foreground**
— detached/backgrounded (`setsid`/`&`) invocations get reaped before they take
effect. `mtk_reboot` powers the set fully off (standby) rather than warm-boots,
so the TV comes back on a cold power-on; the `otaTest.sh` hook then re-runs
(dropbear + OTA freeze + the DirectFB `boot.sh` autostart), confirmed across the
cycle. Note `iptables` lives at `/usr/local/bin/iptables`, not on the bare
dropbear `PATH` — check the OTA-freeze rules with the full path or they look
(falsely) absent.

### Power-off timing (measured) — why the screen lags before going black

One power-key cycle captured in `/var/log/log.txt.1` (uptime seconds,
owner-observed "significant delay till the screen goes black"):

| t | event | source |
| --- | --- | --- |
| 9984.29 | RC5 `0xf00f` (`DIKS_POWER`) received; `KeyEventDispatcher::isKeyDiscard()` "Receive Power Key, start to proc"; `onKeyEvent OFF keyState=0x1 switchOffMode=0` | systemserver |
| 9984.40 | key-up (type 0x2), `keyState=0x8 switchOffMode=1` → `onActionSwitchOff reason 1` → `PUBLIC_EVENT_TYPE_CMD_SYSTEM_SHUTDOWN` | systemserver → tvmain |
| 9986.41 | `onClosingCurtainTimerEvent(): Switch off now.` — a **~2.0 s curtain timer** in tvmain (`model-systemctrl-impl.cpp:7365`) | tvmain |
| 9986.41 | `switchOff(): switch off hsr` / `switch off backlight` — panel dark | tvmain |
| 9986.43 | `delaySwitchOff(): fake standby Mode is enabled` (`config.ini [PowerOnOff] FakeStandby=1`, stock) | tvmain |
| 10286.43 | `onDelaySwitchOffTimerEvent(): Now we really switch off this TV.` — **exactly 300 s** later → pucman system suspend (STR) | tvmain |

So: **screen-black = key press + ~2 s** (the stock "closing curtain" fade
timer) + panel fade-out; the *system* then stays awake for another 300 s
(FakeStandby) before real STR. The curtain timer is configurable through
the vendor model property described below; the 300 s comes from the stock `[PowerOnOff] FakeStandby=1`
flag. The 85U7SE shows the same class of vendor standby delay (6–8 s,
its EVIDENCE.md) — this is firmware design, not a regression.

**Not caused by our mod.** The launcher/supervisor never sees the power
key: systemserver/tvmain (APM) owns it, and our only involvement is
`notify_ui_ready()` setting `kilby.sl2.i32.system.gui.loop.finished` so
`isKeyDiscard()` stops discarding `DIKS_POWER` (that's what fixed the
"power key does nothing" on the generic auto profile — see above). The
boot-curtain tweak is an uptime-gated splash in the *browser* launcher's
`app.js` — unrelated to power-off. Verified: the hook fragment only
starts `boot.sh`, and no installer transform touches the power path.

A second live capture on 2026-12-19, after installing the day/night
wallpaper build, confirms the timing. At uptime 42251.642685 the remote
power-down event arrived, at 42251.813347 `tvmain` received the shutdown
action, and at 42253.813897 the closing-curtain timer expired. The
backlight-off request followed at 42253.815595 (2.173 s after key-down).
The next power key arrived at 42257.242926, canceled fake standby at
42257.255287, and requested backlight-on at 42257.457038 (0.214 s after
key-down). Both sequences are logged in the stock systemserver and
tvmain services. No launcher or firmware changes were needed for this
measurement.

#### Permanent fast power-off setting (2026-12-19)

Offline disassembly of stock `tvmain` (SHA-256
`7135eec1f8ef7b83ee4bee8f947467659ca0f64c3dfe92c60211315af9c9e10c`)
identified the integer model property `kilby.sl2.i32.gui.curtain.ms`.
`switchOffWrapper` calls `getCurtainDurationMs()` and branches directly
to the shutdown path when the value is zero. `onSetCurtainDuration`
updates the model value through the normal vendor setter. A UID 311
model-RPC diagnostic using the existing lmq/lomodelrpc ABI reported
type 1, current 1000, minimum 0 and maximum 5000. Setting it to 0
returned success, and a fresh connection read back 0.

The owner's physical test confirmed the power-off improvement. The
power key arrived at uptime 42546.043677, the shutdown action at
42546.194258, and the backlight-off request at 42546.195212. That is
0.152 seconds from key-down, or 0.001 seconds after the shutdown action.
The subsequent wake issued backlight-on after 0.217 seconds. Fake standby
remained in use, and the property remained zero after waking.

The vendor's persistent registry `/var/local/kilby/loreg-kilby0.dat`
contains `closeduration 0`, while the previous registry copy
`loreg-kilby1.dat` contains `closeduration 1000`. This confirms the
normal vendor setter saved the value to persistent storage. Cold boot
readback has not been measured. No boot-hook or stock firmware changes
are needed. The installed diagnostic at
`/APPS/alvidaa/directfb/bin/curtain-probe` can read the property without
arguments or reverse the change with `curtain-probe 0 1000` (expected
current value followed by desired value). It uses the same vendor RPC
transport as the launcher and has no APM registration.

Side observation: 5 s after STR the log shows `resume from suspend
wakeupReason 6 ir key.command: 10` — an IR wake shortly after the cycle
(likely the remote being picked up / a second press); worth a second
capture if a spurious self-wake is ever suspected.

Teardown: `install-standalone.py uninstall --execute …` restores stock
`hisenseUI`, reverts the boot tweaks, removes the fragment from `otaTest.sh`,
and clears the immutable flag on `/APPS/alvidaa`.

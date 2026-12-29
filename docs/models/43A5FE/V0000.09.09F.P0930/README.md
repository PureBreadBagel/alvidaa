# 43A5FE / V0000.09.09F.P0930 — root achieved + OTA frozen (MTK9602, EU_A)

**Status:** Identity, file-bridge traversal, and the `rc.local` root primitive
are **verified** by direct, on-device reads. In the original session (2026-12-16)
**no write was made beyond a scratch probe** — root was not attempted. In a
follow-up session (**2026-12-17**, same owner, LAN-local) the primitive was
taken through to a **working, persistent root shell**, and firmware OTA was
frozen. MQTT pairing (Lane 1) remains **blocked** on this build. A notable
result along the way: the file-bridge write primitive has an inconsistent size
ceiling well under what a real payload needs — see below.

> **Follow-up (2026-12-17) — root + OTA freeze.** The fetch lane (not
> file-bridge binary staging, which corrupts under load) was used: a small text
> hook written byte-exact via the bridge, which on boot pulls a stripped
> `armv7` static-PIE `tvtools` bundle over `/dev/tcp` and starts dropbear on
> `:2222`. Root login confirmed (`Uid: 0`). Persistence verified across reboots
> (`/var/local` = `mmcblk0p39` ext4; `rc.local` runs the hook each boot). No
> interactive TTY is possible (kernel lacks `devpts`/legacy ptys) — a no-PTY
> pipe shell is used instead. OTA frozen at the network layer (Google-DoH block
> + `/tmp/hosts` null-route of the update hosts). Method and caveats in
> [MODDING.md](MODDING.md); evidence in [EVIDENCE.md](EVIDENCE.md).

> **Applies to `43A5FE`** (owner-reported / SSDP friendly model and
> `Hisense_GetSerialType`; internal `Hisense_GetModelName` is
> `43A53FEVS_0004`) **running `V0000.09.09F.P0930`**, MTK9602, VIDAA `U09.09`,
> region `EU_A`. This is a different
> firmware build from the existing `43A5FE` guide at
> [`V0010.09.09A.P0930`](../V0010.09.09A.P0930/README.md) (VIDAA `U07.51`) —
> same retail model name, different build, not assumed identical.

> **Contributed by gh:krisstakos**, on their own device, LAN-local, 2026-12-16.

## What the chain rests on

Same family as [`43A6K` / `V0000.09.09C.P0930`](../../43A6K/V0000.09.09C.P0930/README.md)
and [`43E7HQ` / `V0000.09.09G.P0930`](../../43E7HQ/V0000.09.09G.P0930/README.md) —
all three share internal model prefix `43A53FEVS_*` and the `09.09` branch.

1. **The browser file bridge escapes its own chroot.** `HiUtils_createRequest`
   `fileRead`/`fileWrite` with mode 6 is rooted at `/APPS/`, but a `../`-prefixed
   path resolves outside it to the real filesystem root — read and write both,
   subject to normal Unix permissions.
2. **`/etc/rc.d/rc.local` runs as root at boot and already has a hook point.**
   Verbatim, read from this unit:
   ```sh
   #Add the interface for OTA auto test.
   if [ -e /var/local/otaTest.sh ]; then
       chmod +x /var/local/otaTest.sh
       /var/local/otaTest.sh &
   fi
   ```
   This is stock vendor code, not something installed — it is intended for
   factory OTA test automation and happens to be a general-purpose root hook.
3. **`/var/local` is writable and world-writable by firmware design.**
   `start-hisense.sh` mounts it read-write from `/dev/mmcblk0p39` and runs
   `chmod 777 /var/local` unconditionally during boot.

The same primitive, confirmed independently on a third firmware string in
this family. The sequence that would use it is intentionally not included
here — see [What this guide leaves out](#what-this-guide-includes-and-leaves-out).

## What was measured

| Claim | Evidence | Source |
| --- | --- | --- |
| Identity (model/firmware/SoC/region) | verified | `Hisense_Get*` calls from a loaded page; cross-checked against SSDP `:3366/dd.xml` and `:38400/MediaServer/rendererdevicedesc.xml` |
| `transport_protocol` is `3290` (modern/2024+ MQTT auth generation) | verified | `modelDescription` field of the UPnP MediaRenderer descriptor |
| File-bridge traversal (`fileRead`, `../` from `/APPS`) works | verified | read `/etc/rc.d/rc.local`, `/usr/local/scripts/start-hisense.sh`, `/usr/local/scripts/start-superwatch.sh`, `/usr/local/scripts/OEMfacstart.sh`, `/opt/hisenseUI/startgui.sh`, `/proc/uptime` |
| `rc.local` execs `/var/local/otaTest.sh` as root if present | verified | full `rc.local` contents read via the bridge, quoted above |
| No existing hook on this unit | verified | `fileRead` on `/var/local/otaTest.sh`, `otaTest.log`, `hook.off` all returned `ENOENT` |
| File-bridge write is binary-safe | verified | a scratch file at `/var/local/alvidaa-sizetest.bin` round-tripped the full `0x00`–`0xFF` byte range exactly at every size tested |
| File-bridge write has an inconsistent size ceiling well under ~1 MB | verified | see table below |
| MQTT pairing (Lane 1) is blocked by client-cert CA validation | verified | TLS-layer probe (not MQTT CONNECT) returns `TLSV1_ALERT_UNKNOWN_CA` for a self-signed client cert |
| Root achieved | **not claimed** | not attempted — see scope |

### File-bridge write: size behavior (new finding)

Every size below was written to the same scratch path, read back
immediately, and compared byte-for-byte; the path was emptied after each
test and again before ending the session.

| Payload size | Result |
| --- | --- |
| 256 B – 49,152 B (tested at 256, 4096, 8192, 16384, 24576, 32768, 49152) | exact byte match, every time, across two separate test runs |
| 65,536 B (64 KiB) | **inconsistent**: one run returned 1 extra byte on readback (content mismatch); a repeat run at the identical size was clean |
| 262,144 B (256 KiB) | readback returned 3 extra bytes (content mismatch), in the one run it was tested |
| 1,048,576 B (1 MiB) | the write call reported success, but the immediate `fileRead` of the same path **failed outright** |
| 1,966,080 B (≈1.9 MiB — the size of a realistic static-binary bundle) | the **write call itself failed** |

This was not isolated further (browser-bridge IPC framing near a 64 KiB
boundary is a plausible guess, not a confirmed cause). The practical
takeaway for anyone building on this chain: **do not trust a single large
`fileWrite` on this build above roughly 50 KiB without reading the result
back and verifying it** — and note that even the "safe" range showed the
problem appear and then not reproduce at the same size, so this isn't a
hard, static ceiling you can just stay under once and trust.

### Chunked staging does not rescue it (new finding, 2026-12-17)

A follow-up probe (`c.html`) tested the obvious workaround: split a 600 KB
payload into 48 KiB parts (the "safe" single-write size above), write each
with a plain `fileWrite`, and byte-compare each part on readback. It does
**not** hold up under load: of 13 parts, **3 came back corrupted** (parts 1,
6, and 8 — `write_ok` and `read_ok` both reported true, same length, wrong
bytes), a **~23 % per-part failure rate** at a size that round-trips cleanly
as a single isolated write. Only 466,944 / 614,400 B staged byte-exact. So
the corruption is not a simple size ceiling — it is intermittent and
reproduces mid-stream even within the "safe" band. The tool-presence check
in the same probe was inconclusive for every tool (`sh`, `cat`, `busybox`,
`sha256sum`, `wget`, `curl`), so no assemble/fetch lane could be confirmed
from the browser.

Practical takeaway: any file-bridge staging needs per-part
write-verify-**retry**, not just per-part verification. This moved the chain
to the **fetch lane** — the root hook pulls the payload over `/dev/tcp`,
performing no binary `fileWrite` at all; the only file-bridge write is the
small, easily verified text hook script.

## What this guide includes and leaves out

| Included | Left out |
| --- | --- |
| the fingerprint and firmware constants | working payloads |
| the chain at the architecture level (what rc.local does, why /var/local is writable) | the exact command sequence to install a hook |
| the evidence for each claim above | any hook script, binary, or key material |
| the file-bridge size-limit finding in full, and why the fetch lane was used instead | the literal hook, the fetch-host address, and key material |
| that root was achieved and OTA frozen, at the method level ([MODDING.md](MODDING.md)) | a copy-paste exploit sequence |

The original session stopped at verifying the primitive; the 2026-12-17
follow-up completed the chain (fetch-lane hook, persistent root, OTA freeze),
documented at the architecture/method level like the sibling `43A6K`/`43E7HQ`
guides — not as a copy-paste sequence, and without the hook script, host
address, or key material.

## Teardown

Root **was** installed in the follow-up session. To remove it:

```sh
touch /var/local/hook.off                 # disarm the hook + watchdog (reversible)
rm -rf /var/local/otaTest.sh /var/local/tvtools /var/local/roothome   # full removal
```

The OTA-freeze rules (iptables `OUTPUT` DoH REJECT + `/tmp/hosts` null-routes)
are re-applied by the hook each boot, so disarming/removing the hook also stops
re-applying them; the live rules clear on the next reboot, or drop them by hand
(`iptables -D OUTPUT …`, edit `/tmp/hosts`). The original session's only write
was a scratch file (`/var/local/alvidaa-sizetest.bin`), emptied before it ended.

## Open items

- **Root achieved (2026-12-17 follow-up).** Fetch-lane hook, persistent root
  shell (`Uid: 0`), OTA frozen. No interactive TTY (kernel lacks `devpts`);
  no-PTY pipe shell used. busybox was rebuilt from minimal to a full 401-applet
  set (pushed over SSH, applet-symlinked, hook self-heals on boot).
  See [MODDING.md](MODDING.md).
- **Native C++ launcher (Lane 4) installed (2026-12-17 follow-up).** The
  DirectFB native launcher matched the **verified** `mtk9602-hisenseui`
  profile; a 60 s RAM trial rendered on-panel (first frame ~0.8 s) and
  restored stock cleanly, then it was installed persistently to
  `/APPS/alvidaa/directfb` with boot autostart hooked into the existing
  `/var/local/otaTest.sh` root lane (SELinux Permissive → in-place restore).
  **Persistence confirmed across a full power cycle** (launcher auto-started on
  cold boot, OTA freeze re-applied). Needs the relaxed-pin
  [`mtk9602-hisenseui-09f`](directfb-models.json) profile (`lmq`/`lomodelrpc`
  bindings) — the stock verified profile's `P1015` firmware pins block startup,
  and the generic auto profile breaks the power/standby key; with the adapted
  profile **power/standby works (owner-confirmed)**. ABI gate passes (TV
  GLIBCXX `3.4.28` / CXXABI `1.3.12`). Bundle: `carteakey/alvidaa` `v4.0`
  release, sha256 `1efc0e13…48ef59cf`. See [MODDING.md](MODDING.md) and the
  [DirectFB launcher guide](../../../launcher/DIRECTFB-NATIVE-LAUNCHER.md).
- **File-bridge write size limit not root-caused.** Worth isolating whether
  it's `HiUtils_createRequest`'s own JSON/string marshalling, a phoenix IPC
  frame size, or something else. Chunked writes with per-chunk verification
  were tested (`c.html`, 2026-12-17) and are **not** reliable as-is: ~23 % of
  48 KiB parts corrupted on readback, so a write-verify-retry loop is
  required if the file-bridge lane is used at all. The chain pivoted to the
  fetch lane instead.
- **Pairing (Lane 1) not retried with the real cert.** Blocked by
  `TLSV1_ALERT_UNKNOWN_CA` against a self-signed client certificate; the real
  `CN=VidaaAppAndroidV01` certificate from the official VIDAA Smart TV Android
  app (see [01-mqtt-bridge.md](../../50A51HUV/09.01O.P0813/findings/01-mqtt-bridge.md))
  was not tried against this unit.
- **DevTools forge, identity gate, euladpp untar** — all untested on this
  unit; out of scope for this session.

## Cross-reference

- Same primitive, completed chain: [`43A6K` / `V0000.09.09C.P0930`](../../43A6K/V0000.09.09C.P0930/README.md), [`43E7HQ` / `V0000.09.09G.P0930`](../../43E7HQ/V0000.09.09G.P0930/README.md)
- Same model name, different (older) firmware: [`43A5FE` / `V0010.09.09A.P0930`](../V0010.09.09A.P0930/README.md)
- Stricter pairing CA validation, same pattern: [`55A7KAU` / `V0000.09.09O.P1015`](../../55A7KAU/V0000.09.09O.P1015/EVIDENCE.md), [`55A56FEVS` / `V0000.06.12K.N1213`](../../55A56FEVS/V0000.06.12K.N1213/EVIDENCE.md)
- Method catalogue: [EXPLOITS.md](https://github.com/carteakey/alvidaa/blob/main/docs/research/EXPLOITS.md)
- Publication policy: [DISCLOSURE.md](https://github.com/carteakey/alvidaa/blob/main/docs/DISCLOSURE.md)

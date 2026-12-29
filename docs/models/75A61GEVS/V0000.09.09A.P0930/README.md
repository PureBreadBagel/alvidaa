# 75A61GEVS / V0000.09.09A.P0930 — root via the stock `otaTest.sh` hook, Lane 4 DirectFB launcher installed (MTK9602, EU)

A 75" Hisense (retail `75A61GEVS`, Europe) on the MTK9602 / P0930 family. Root
was reached with the same chain already recorded for the sibling MTK9602 P0930
units (`43A6K`, `43E7HQ`): a browser file-bridge `../` write plants
`/var/local/otaTest.sh`, which the stock `rc.local` runs as uid 0 at every
boot. On top of that, the **Lane 4 DirectFB C++/GLES launcher** was installed
and runs, cold-boot persistent — the first entry for this model, and another
MTK9602 / P0930 unit on which Lane 4 works.

This report is docs only: no hook script, no payload, no keys, no device
identifiers. The chain is described at the architecture level, the same as the
`43A6K` and `43E7HQ` guides.

- **Model:** 75A61GEVS (retail, Europe)
- **Firmware:** V0000.09.09A.P0930
- **SoC:** MTK9602 (armv7l; `ModelInfo.ini` `SocModel = MTK9602`, `SocYear 2017`)
- **VIDAA OS:** U09.09, UI engine `hisenseUI` (`/opt/hisenseUI/bin/hisenseUI`)
- **Region:** EU
- **Reported by:** gh:fernandesyuri33

## What the chain rests on

Same architecture as `43A6K` (V0000.09.09C.P0930) and `43E7HQ`
(V0000.09.09G.P0930), re-confirmed on this unit:

- The stock `rc.local` runs `/var/local/otaTest.sh` as uid 0, early at boot.
- `/var/local` is ext4, read-write, no `noexec`; the hook is planted there from
  a page through the browser file bridge with a `../` write that escapes `/APPS`.
- SELinux is **Permissive** (`/sys/fs/selinux/enforce` = `0`), confirmed on this
  unit on 2026-12-28.
- Root persists across a cold boot (mains pull ~30 s) and a software reboot.

The exact write sequence, the page used, and the hook script stay out of this
guide, as in the sibling model guides.

## The one adaptation vs. the 43E7HQ template

The stock launcher bundle is **byte-identical** to the `43E7HQ` / `43A56FEVS`
one:

- Path: `/APPS/channelA/operation-ui/apps/launcher/js/app.js`
- Stock size 293,330 bytes, **md5 `e988dfe7992a8d2eecea72c24896de05`** — the
  same `STOCK_MD5` as `43E7HQ`, owner `305:305`.

The only difference is the file mode: this unit ships the bundle **mode 0775**,
not 0664. A Lane 3 swap based on `switch-home-43e7hq.sh` therefore needs its
`chmod 0664` changed to `chmod 0775` in both the install and rollback branches;
every other constant (paths, `STOCK_MD5`, owner, engine detection, cache paths)
is identical. (Lane 3 was verified first; the unit now runs Lane 4, below.)

## Lanes

| Lane | Status on this unit |
| --- | --- |
| 1 — RemoteNow pairing | **working** (2024 app certificate, profile `modern`; the TV is paired and driven over MQTT) |
| 3 — native Home in `operation-ui` | **working** (component swap in the stock `app.js`, the 0775 adaptation above; rendered, apps launched, returned with Home) |
| 4 — DirectFB C++/GLES standalone launcher | **working, cold-boot persistent** (own build on the v4.1 DirectFB stack; Home / Input / HDMI / AirPlay / stock TV Settings reachable; returns to stock `hisenseUI` on failure, on *disable* and on *uninstall*) |

## What was measured

See [EVIDENCE.md](EVIDENCE.md) for the claim-by-claim ledger and
[MODDING.md](MODDING.md) for the install timeline and teardown.

Headline, all verified on this unit:

- Root uid 0 via `rc.local` → `/var/local/otaTest.sh`, persistent across cold boot.
- SELinux Permissive.
- Stock `app.js` md5 `e988dfe7…`, byte-identical to `43E7HQ`, but **mode 0775**.
- Lane 4 DirectFB launcher installs, runs, and survives a mains pull, returning
  to stock when it cannot start.

## Caveats and honesty

- `transport_protocol` is **not confirmed** on this unit: the SSDP descriptors
  on `:18400/MediaServer/rendererdevicedesc.xml` and `:3366/dd.xml` returned
  empty, as reported for `43E7HQ`.
- Browser user agent was **not re-read** this session; the MTK9602 P0930 family
  reports Chromium 111 "odin" (armv7l).
- `build_date` `2025-09-30` is the P0930 branch family date, not independently
  confirmed on this unit.
- Own-hardware research, LAN-local, reversible. No DRM circumvention. No OTA
  accepted (the update endpoint is blocked at the network layer for safety).

## What this guide includes and leaves out

| Included | Left out |
| --- | --- |
| fingerprint and firmware constants | the hook script and any payload |
| the chain at the architecture level (same as 43A6K / 43E7HQ) | the exact write sequence and the page used to plant the hook |
| the stock-bundle md5 and the single 0775 adaptation | the SSH keys, pairing tokens, serials, MAC and device identifiers |
| that Lane 3 and Lane 4 run, and the lanes reachable | the Lane 4 launcher's own source (a separate project) |
| teardown | vendor bundles |

## Teardown

Remove the boot hook and the staged artifacts under `/var/local`; the TV
returns to its stock state at the next boot. The Lane 4 launcher has its own
*disable* (back to stock now and at every boot) and *uninstall* (also restores
the stock `app.js` splash line). See [MODDING.md](MODDING.md).

## Open items

- `transport_protocol` not confirmed — re-read it from the SSDP descriptor on a
  later session.
- Browser user agent not re-read on this unit (family value assumed).
- Whether other MTK9602 P0930 units also ship the launcher bundle mode 0775
  rather than 0664 (the one adaptation here).
- Happy to send a `tools/launcher-host/switch-home-75a61gevs.sh` (the two-line
  0775 adaptation) as a separate tools PR if useful, and to add the MTK9602
  0775 note to the `switch-home-43e7hq.sh` header so the next 09.09A/P0930
  person finds it faster.

## Cross-reference

- `43A6K` — V0000.09.09C.P0930 (MTK9602, same root chain)
- `43E7HQ` — V0000.09.09G.P0930 (MTK9602, same `app.js`, mode 0664)
- `43A5FE` — V0010.09.09A.P0930 (MTK9602, same P0930 base firmware, different unit)

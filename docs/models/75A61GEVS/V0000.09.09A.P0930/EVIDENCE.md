# 75A61GEVS V0000.09.09A.P0930 — evidence ledger

All rows observed on the owner's own unit. "verified" = seen directly on this
TV; "family" = a constant carried from the sibling MTK9602 P0930 guides and not
re-measured here.

| Claim | Evidence | Status |
| --- | --- | --- |
| Model `75A61GEVS`, SoC `MTK9602` | `/APPS/ModelInfo.ini`: `SocModel = MTK9602`, `SocYear 2017` | verified |
| Firmware `V0000.09.09A.P0930`, VIDAA `U09.09` | reported by the TV at setup; UI engine `/opt/hisenseUI/bin/hisenseUI` present | verified |
| Stock `app.js` byte-identical to `43E7HQ`, md5 `e988dfe7992a8d2eecea72c24896de05`, 293,330 bytes, owner `305:305` | md5 of the stock bundle backup | verified |
| Stock `app.js` ships **mode 0775**, not 0664 | `ls -l` of the stock bundle | verified |
| `rc.local` runs `/var/local/otaTest.sh` as uid 0, early | hook log line `Uid: 0 0 0 0`, `CapEff 0000003fffffffff` | verified |
| `/var/local` is ext4, read-write, no `noexec` (hook executes from there) | the hook ran from `/var/local` | verified |
| Root persists across a cold boot (mains pull ~30 s) and a software reboot | key-only SSH on :2222 answered after each | verified |
| SELinux **Permissive** | `/sys/fs/selinux/enforce` = `0` (2026-12-28) | verified |
| RemoteNow pairing works (2024 app certificate, profile `modern`) | paired; the TV is driven over MQTT | verified |
| Lane 3 native Home renders and launches apps | component swap in the stock `app.js` (0775), apps launched, returned with Home | verified |
| Lane 4 DirectFB launcher installs, runs, returns to stock on failure | the supervisor took over `hisenseUI`, drew first frame, and fell back to stock when it could not start | verified |
| Lane 4 survives a cold boot | after a mains pull the launcher came back on its own | verified |
| `transport_protocol` | SSDP descriptors on :18400 and :3366 returned empty | not confirmed |
| Browser Chromium 111 "odin" (armv7l) | not re-read this session; family value | family |

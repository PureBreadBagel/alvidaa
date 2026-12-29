# Launcher architecture

**Status** · Maintained<br>
**Applies to** · Architecture and compatibility reference

The public guides use product names. Engineering notes also use the original
lane numbers so older reports remain easy to follow.

- [External Launcher](EXTERNAL-LAUNCHER.md) (Lane 1) uses a LAN host and the TV browser.
- [Native Launcher](NATIVE-LAUNCHER.md) (Lane 4) runs DirectFB on supported rooted TVs.
  The 100U7SAU result covers a trial only.
- [Legacy Native Home](../../tools/launcher-host/IMPLEMENTATIONS.md) (Lane 3) remains a compatibility option.
- [On-TV Bridge](BRIDGE_DEPLOY.md) (Lane 2) remains available as an optional daemon and Homebrew host.

## At a glance

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../img/lanes-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="../img/lanes.svg">
  <img alt="alvidaa launcher architecture: two primary lanes — Lane 1 external bridge (no root default) and Lane 4 DirectFB C++ (rooted flagship), plus a compact footer noting legacy Lane 3 Native Home fallback and Lane 2 on-TV bridge daemon." src="../img/lanes.svg" width="100%">
</picture>

| Dimension | Primary Lane A — Lane 1 (Unrooted) | Primary Lane B — Lane 4 (Rooted Flagship) | Compatibility Fallback — Lane 3 (Rooted Vue/DOM) | Legacy Daemon — Lane 2 (`bridge/`) |
|---|---|---|---|---|
| **Status** | **Primary default (no root)** | **Primary flagship (rooted)** | **Maintenance / Compatibility Fallback** | **Retired as launcher** (daemon + Homebrew host only) |
| **TV prerequisites** | Paired cert + tokens only | Root + DirectFB/Fusion + GLES3 (`models.json`) | Root + writable `hisenseUI` / `SystemUI` bundle | Root hook (`/var/local/otaTest.sh`) |
| **Runtime host** | Pi / Mac / PC (`server/vidaa_server.py`) | On-TV C++ supervisor + UID 311 `alvidaa-ui` (`backends/directfb-launcher/`) | Stock `hisenseUI` / `SystemUI` `/Launcher` route swap (`tools/launcher-host/`) | On-TV Go daemon (`bridge/` → `alvidaa-bridge`) |
| **IPC / MQTT link** | LAN TLS to `tv:36669`, paired identity | Native `lmq`/`kmq` + `lomodelrpc`/`kimodelrpc` | Vendor Vue SDK adapter inside stock shell | Loopback `127.0.0.1:36669` |
| **Screen takeover** | Installed "Home" web app → browser loads `http://<server>:8770` | Stops stock UI; GLES3 DirectFB UI + `app.json` native sideloading | Replaces `route[0].component` for `/Launcher` in stock bundle | *(Retired)* formerly watcher-bounced `http://127.0.0.1:8770` |
| **External dependency** | Server box must stay up | None — standalone appliance | None — standalone appliance | None — optional on-TV daemon |
| **Reversibility** | Uninstall web app / stop server | `uninstall` / `disable` + stock UI restore / `restoreStrategy` | `native-install.cjs rollback` restores pinned stock bundle | `hook.off` kill-switch; pristine `.alvidaa-bak` |

## Primary Lane A — Lane 1: external server (unrooted)

- `server/vidaa_server.py` (port 8770 prod, 8765 dev) does everything: MQTT/TLS
  bridge to RemoteNow (token auth + auto-refresh), HTTP static + WebSocket,
  `/icon/*` proxy, config-driven allowlist, and the home watcher.
- **Configurable launcher views (`homeView`):** `server/config.json` selects
  what `/` serves via an allowlisted `"homeView"` key:
  - `"next"` *(default)* → `launcher/next/app.html` (two-row launcher with
    remote-navigable `/settings.html` gear)
  - `"minimal"` → `launcher/next/minimal.html` (flat matte-dark, low-allocation
    D-pad UI)
  - `"canvas"` → `launcher/index.html` (1920×1080 single-canvas layout)
  - `"arcglass"` → `launcher/arcglass/index.html` (wallpaper-backed 6-app dock)
- **TV installation:** the TV gets one installed web app ("Home", `vidaa-home`)
  whose URL points at the server.
  - On older firmware (`09.01` / `09.09`), open `http://<server>:<port>/` in
    the TV browser and click `+ INSTALL AS APP`.
  - If the TV returns `503 appconfig`, stop and check the exact model guide.
    The [55A6NV procedure](ALVIDAA-HOME-INSTALL.md) covers only
    `V0000.09.60L.Q0623` on that model.
- **Home-button return:** when the watcher sees the VIDAA home state it
  (re)launches `vidaa-home`. The ~1s stock-home flash before the bounce is
  inherent to this lane. `watcher.enabled: true` in `server/config.json` turns
  it on (shipped `false` by default); `/settings.html` lets you adjust the
  Home-button delay or pause/resume the watcher with the TV remote.
- Config keys: `homeView`, `serverUrl`, `only`, `hidden`, `rename`, `inputs`,
  `shortcuts`, `watcher` (`enabled`, `app`, `interval`, `cooldown`).
- Pairing (`server/pair.py`) and Pi/systemd deployment are covered in
  [DEPLOY.md](DEPLOY.md).

## Primary Lane B — Lane 4: DirectFB C++/GLES3 native launcher (rooted flagship)

Lane 4 ([DIRECTFB-NATIVE-LAUNCHER.md](DIRECTFB-NATIVE-LAUNCHER.md),
`backends/directfb-launcher/`) is the flagship rooted architecture going forward:

- **Zero browser/DOM overhead:** Stops `hisenseUI` / `SystemUI` and runs a
  standalone C++ root supervisor (`alvidaa-supervisor`) plus unprivileged UID 311
  UI (`alvidaa-ui`) directly over DirectFB/Fusion + Mali GLES3 (`~17 ms` warm
  focus frames on MTK9602, compressed `FRA2` on-disk assets, HDMI1–HDMI4 inputs).
- **Prebuilt deployment:** Releases ship `alvidaa-directfb-armv7.tar.gz` so no
  cross-compiler is needed. `install-standalone.py` auto-probes the TV over SSH
  and runs a zero-write RAM `trial` before a 1-command persistent `install`
  (installing under `/APPS/alvidaa/directfb`).
- **Hardware coverage** · See the [Native Launcher column](../research/TESTED-MODELS.md)
  for results by model and firmware. Check the details for trial limitations.
- **Native `app.json` sideloading & Homebrew unification:** Launches ARMv7
  native binaries (`runAs: "ui"` with DirectFB + ALSA permissions, or `"root"`)
  as `native_<id>` tiles directly from the Apps grid, unifying with the
  [VIDAA Homebrew Channel](../../tools/homebrew/README.md) (`tools/homebrew/`,
  including `vidaa-doom`, `vidaa-gzdoom`, `vidaa-livetv-hdhr`, and
  `native-starter`) and `sdl2-vidaa` (Discussion #162).
- **Reversibility:** `trial` runs bounded in RAM with watchdog recovery to stock
  UI; persistent installs support `disable`/`enable`/`uninstall` with verified
  file/mount restoration (and marker-guarded reboot restore where stock
  `SystemUI` cannot restart in place).

## Maintenance / Compatibility Fallback — Lane 3: Native Home inside `hisenseUI` / `SystemUI`

Lane 3 ([IMPLEMENTATIONS.md](../../tools/launcher-host/IMPLEMENTATIONS.md),
[VARIANTS.md](../../tools/launcher-host/VARIANTS.md)) swaps `route[0].component`
for `/Launcher` inside the writable vendor `hisenseUI` / `SystemUI` bundle. It
is in **Maintenance / Compatibility Fallback** rather than active flagship
expansion:

- **Where it stays essential today:**
  - SoCs where Lane 4 is not yet hardware-verified: **MTK9618**, **Novatek
    `NT72690`**, and **HiSilicon** models.
  - Owners who prefer Vue/DOM variants inside the stock shell (**`Free My TV`**,
    **`deskbox-home`**, **`tvOS`**, or **`native-alvidaa`**) — managed via
    `tools/launcher-host/native-install.cjs` (including SSH-less rooted sets
    using [vidaa-su](../../tools/vidaa-su/README.md)).
- **Explicit archiving criteria:** `tools/launcher-host/` will move to archived
  status only once:
  1. Lane 4 passes persistent boot-hook verification on **MTK9655** (`100U7SAU`)
     — enforcing-SELinux `runAs: "ui"` `app.json` sideloading (`doom` +
     `gzdoom`) is already live-verified by `@rtype-cpu` in Discussion #103; and
  2. **MTK9618** and non-MTK SoCs (**Novatek `NT72690`**, **HiSilicon**) have
     either completed Lane 4 hardware verification or been formally classified as
     requiring Lane 3 permanently.

## Legacy / Daemon-Only — Lane 2: on-TV bridge (`bridge/`, retired as launcher)

**Status:** **Retired as a launcher lane.** Do not add new browser-watcher bounce
launcher features here. `bridge/` (`alvidaa-bridge`, static ARMv7 Go built via
`tools/build-bridge.sh`) remains maintained strictly as an optional **on-TV
loopback MQTT/HTTP daemon and Homebrew host** serving `/status.html`,
`/homebrew.html`, and local MQTT/HTTP endpoints (`/api/health`, `/api/state`,
`/api/launch`, `/api/source`, `/api/open`). See [BRIDGE_DEPLOY.md](BRIDGE_DEPLOY.md).

<details>
<summary>Historical Lane 2 boot-chain, cache, and maintenance notes (for existing bridge setups)</summary>

- **Boot chain (hook v14, `tools/otaTest-hook.sh`):** network wait → `tvtools`
  (static busybox/dropbear) → dropbear on `:2222` → `alvidaa-bridge` reading
  `/var/local/alvidaa/config.json`, keys in `/var/local/alvidaa/keys/`, static
  assets in `/var/local/alvidaa/launcher/`, log at `/var/local/alvidaa/bridge.log`.
- **No `hisenseUI` shell injection:** The reference MTK9602 Cobalt build has no
  `HTMLCanvasElement` ([findings 12 §7](../models/50A51HUV/09.01O.P0813/findings/12-overlay-and-cobalt-runtime.md)),
  so `/APPS/channelA/hisenseUI/index.html` must stay pristine (backup kept in
  `index.html.alvidaa-bak`). `launcher/alvidaa-remote.js` and
  `tools/deploy-overlay.sh` are retired legacy artifacts — neither Lane 1 nor
  `bridge/` loads `alvidaa-remote.js`.
- **Loopback bounce & `watcher.enabled`:** Legacy Lane 2 setups point `vidaa-home`
  at `http://127.0.0.1:8770/` with `watcher.enabled: true` in
  `/var/local/alvidaa/config.json`. `bridge/state.go` prefers the loopback URL
  so a stale external-server entry on the same port cannot win; re-pointing
  `vidaa-home` takes effect after a reboot (`/var/local/tvtools/busybox reboot -f`).
- **Compiled-JS cache trap:** Odin/Cobalt caches compiled JS by URL; after
  updating files under `/var/local/alvidaa/launcher/`, clear
  `/var/local/hisenseUI/cobalt_home/*` and reboot.
- **One MQTT session per credential set:** Never run `server/vidaa_server.py`
  and on-TV `alvidaa-bridge` with the same paired identity simultaneously.

</details>

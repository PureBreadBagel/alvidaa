# 43A5FE / V0000.09.09F.P0930 — disabling the built-in voice assistant (mic privacy)

**Date:** 2026-12-20 · **Unit:** 43A5FE, board **M7332** (MStar/MediaTek,
armv7l), `VoiceControl=2` · **Verified boot:** stays `green` throughout.

## Finding: the only on-TV voice assistant is Amazon Alexa (far-field)

- The set has a **built-in 4-mic far-field array**:
  `/vendor/tvconfig/config/voc/voc.ini` → `VOICE = 1`, `MIC_NUM = 4`, plus
  `KEY_FARFIELD_VOICE` in `mufirkeymap`.
- The sole always-listening consumer is **`avsservice`** = **Amazon Alexa Voice
  Service**. Evidence: `/usr/local/opt/avsservice/`,
  `AlexaClientSDKConfig_his_AUS_farfield.json` (clientId
  `amzn1.application-oa2-client…`, productId `vidaa_au_72671_farfield_dev`),
  `libloic_mic.so`. Runs as user **`UhisAvs` = uid 326**.
- **No Google assistant exists** on VIDAA (that's an Android/Google-TV thing);
  no `google`/`gva`/`hotword` daemon or start script. `startHiAvs.sh` (Hisense
  AVS) is empty on this unit.
- **Not voice:** `/opt/hisense_aipq/{vidaa_ai_service,ai_manager,run_aiservice.sh}`
  are **AI Picture Quality** (video), left untouched.

### Traps / dead ends

- `/dev/mik/*` is **not** a mic subsystem — it's the MStar SoC driver node set
  (`disp,video,audio,tuner,hdmi,pcm,…`) held open by nearly every media app
  (netflix, youtube, browser, phoenix). `/dev/mik/pcm` is the **shared** audio
  node; chmod-ing it would kill all TV audio. Do not.
- The clean off-flag (`isKeepAlive`/autostart for the avs app) lives in
  `/usr/local/etc/apm/application-config-eu-au.ini` — on **`/dev/dm-4`, ro ext4
  under dm-verity**. Read-only + `never-touch` (`system-usr-local`). Not editable
  on disk; a bind-mount override would alter the stock boot chain (rejected).
- `avsservice` is supervised by **`systemserver` (PID 306)** with
  `isKeepAlive = true` / `restore_time_when_crash = 50`; killing it **respawns in
  ~2 s**. A kill-watchdog therefore thrashes and is unusable.

## Mitigation (chosen): firewall uid 326 off the network — reversible

Owner-match egress block, PID-independent, survives respawn, touches nothing
under `/usr/local`. Loopback IPC is preserved so avsservice does **not**
crash-loop (its live sockets are all `127.0.0.1` → systemserver/log bus).

- Payload: `/var/local/alvidaa-voiceoff/apply.sh` (`apply` | `watch` | `remove`).
- iptables chain `ALVIDAA_VOICE`: `-o lo -j RETURN`; `tcp -j REJECT
  --reject-with tcp-reset`; `-j DROP`. Jump: `OUTPUT -m owner --uid-owner 326 -j
  ALVIDAA_VOICE`.
- Persistence: guarded `# BEGIN/END ALVIDAA_VOICEOFF_V1` block appended to the
  boot hook `/var/local/otaTest.sh` (backup: `otaTest.sh.pre-voiceoff`); starts
  `apply.sh watch` at boot to re-assert if the chain is ever flushed.

**Verified:** after bouncing avsservice, it returns with loopback-only sockets,
**zero WAN** connections; `OUTPUT` jump present; `verifiedbootstate=green`.
Counters on REJECT/DROP are 0 because Alexa is idle/unprovisioned (not even
attempting Amazon) — the block still catches any future attempt.

### Teardown (re-enable Alexa)

```sh
touch /var/local/alvidaa-voiceoff/disabled        # stop the re-assert watch
/var/local/alvidaa-voiceoff/apply.sh remove        # drop the firewall rules
# remove the ALVIDAA_VOICEOFF_V1 block from /var/local/otaTest.sh
#   (or restore /var/local/otaTest.sh.pre-voiceoff); gone after next boot.
rm -rf /var/local/alvidaa-voiceoff                 # full removal
```

## Telemetry gap-block (2026-12-20) — endpoints the DNS filter was missing

A live 80 s capture caught `app_upgrade` reaching the vidaahub cloud
(`131.189.128.123:443`, Azure `prod-eu-c`) — a device check-in the 53-domain
blocklist did not cover (store/update hosts resolve to that range). Cross-checked
against `/APPS/domain/domain_list.json` (this unit ships `dohServers:""`, so no
DoH bypass; no hardcoded public IPs found in iot/dial/reggie binaries).

Added **16 domains** to `/var/local/alvidaa-privacy/dnsmasq.conf` inside a
`# BEGIN/END ALVIDAA_PRIVACY_GAPBLOCK` marker (backup:
`dnsmasq.conf.pre-gapblock`), then restarted the resolver via the privacy
subsystem's own `apply.sh`:

- **app-store / update:** `appstore-vidaa`, `odinstore-vidaa`, `tvmodules-vidaa`
- **promo messaging:** `hub-msg`, `prmandroid-msg-eu`, `params-msg-eu`
- **iot cloud:** `base-iot`, `iot-voice-eu`
- **voice clouds:** `voice-eu`, `vidaa-voice-eu`, `tts-voice-eu`, `google-voice`,
  `amazon-voice`, `partners-voice`
- **e-commerce:** `device-ecom`, `web-ecom`

Verified each resolves to `0.0.0.0`; non-blocked `oauth-auth-eu` still resolves.
Persists across reboot: the resolver is started from this conf by
`otaTest.sh` → `alvidaa-privacy/apply.sh watch` (lines 128-129).

**Functional cost (accepted):** the VIDAA app store, the phone-app remote
(`base-iot`), promo notifications, and voice features stop working. The existing
`ALVIDAA_PRIVACY` chain already IP-REJECTs `131.189.128.123`/`.69.51` and
uid 306 (systemserver) — note `oauth-auth-eu` also resolves to
`131.189.128.123`, so **account/login may already be blocked at the IP layer**
by the prior session's backstop (pre-existing; flagged, not changed here).

Teardown: remove the `ALVIDAA_PRIVACY_GAPBLOCK` block from `dnsmasq.conf` (or
restore `dnsmasq.conf.pre-gapblock`) and restart the resolver.

## Note: system load

At the time of this change the unit showed **load avg ~47 on 4 cores** with
netflix/youtube/browser/phoenix/ai-services all resident (apm keepalive bg
apps). This predates and is unrelated to the firewall (one idempotent iptables
check / 15 s). Flagged for follow-up; not caused by this change.

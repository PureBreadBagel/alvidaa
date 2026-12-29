---
name: Compatibility question (not a model report)
about: Ask a question after checking the Compatibility Explorer — submit tested TV reports via PR instead
title: "Compatibility question: <Model> / <SoC> / <Firmware>"
---

> **Already tested your TV?** Please submit a **docs + JSON pull request** instead of an issue — see [CONTRIBUTING.md](https://github.com/carteakey/alvidaa/blob/main/CONTRIBUTING.md#report-your-tv).
> First check the [Compatibility Explorer](https://carteakey.github.io/alvidaa/docs/compatibility.html) for your exact model and firmware string.

## TV details

- **Retail model & region:** (e.g. `55U7KQ`, `EU_A / DEU`)
- **Firmware string:** (exact `Hisense_GetFirmWareVersion()` or TV About screen)
- **SoC / VIDAA OS:** (e.g. `MTK9618`, `VIDAA U09.60`)
- **Goal:** (External Launcher / Native Launcher / Legacy Native Home / read-only check)

## Read-only fingerprint (recommended, zero writes)

Serve `launcher/` (`python3 -m http.server 8765 --directory launcher`), open `http://<pc-ip>:8765/fingerprint-full.html` in the TV browser, and paste the sanitized summary below (redact any real MAC address or device serial):

```text
(paste sanitized fingerprint output here)
```

## What you already tried

<!-- e.g. TCP 36669 reachable, MQTT pairing result, existing model guide you compared against -->

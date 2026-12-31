# Documentation

## Choose a launcher

Use the [Compatibility Explorer](compatibility.md) or [full table](research/TESTED-MODELS.md) to find your exact
model and firmware. Read [security and recovery precautions](../SECURITY.md)
before making changes.

| Goal | Guide |
|---|---|
| Keep the TV on stock firmware | [External Launcher setup](launcher/EXTERNAL-LAUNCHER.md) · [Interactive demo](demo.md) · [Pi service](launcher/DEPLOY.md) |
| Run on a supported rooted TV | [Native Launcher setup](launcher/NATIVE-LAUNCHER.md) · [DirectFB reference](launcher/DIRECTFB-NATIVE-LAUNCHER.md) |
| Maintain a 55A6NV on V0000.09.60L.Q0623 | [Install or remove](launcher/ALVIDAA-HOME-INSTALL.md) · [Change server](launcher/ALVIDAA-HOME-SERVER-MIGRATION.md) |
| Explore apps | [Homebrew Channel](../tools/homebrew/README.md) |
| Find recovery instructions | [External Launcher](launcher/EXTERNAL-LAUNCHER.md#return-to-stock-home) · [Native Launcher](launcher/NATIVE-LAUNCHER.md#restore-stock-home) |

## Development

See the [proposed roadmap](project/ROADMAP.md) for priorities, the
[architecture](launcher/LANES.md) for how the launchers work, and the
[contribution guide](../CONTRIBUTING.md) for how to help.

| Component | Source and reference |
|---|---|
| External Launcher | [TV web files](../launcher/README.md) · [Python server](../server/) |
| Native Launcher | [DirectFB, supervisor and emulator](../backends/directfb-launcher/README.md) · [Executable launchers](launcher/EXECUTABLE-LAUNCHER-LAYER.md) |
| Legacy Native Home | [Compatibility implementations](../tools/launcher-host/IMPLEMENTATIONS.md) |
| On-TV Bridge | [Go daemon](../bridge/README.md) · [Deployment](launcher/BRIDGE_DEPLOY.md) |
| Utilities and add-ons | [Tools index](../tools/README.md) |

## Research and community

- [Model and firmware guides](models/README.md) · [Report a TV](../CONTRIBUTING.md#report-your-tv)
- [Publication policy](DISCLOSURE.md) · [Project history](project/STORY.md)
- [Contributors](../CONTRIBUTORS.md) · [Documentation decisions](project/DOCUMENTATION.md)

## Cross-model references

- [`research/inventory.json`](research/inventory.json) — firmware compatibility data (single source of truth)
- [`research/exploits.json`](research/exploits.json) — method catalogue data
- [`research/EXPLOITS.md`](research/EXPLOITS.md) — generated method inventory
- [`research/TESTED-MODELS.md`](research/TESTED-MODELS.md) — how to report a TV
- [`research/10-patched-firmware-playbook.md`](research/10-patched-firmware-playbook.md) — generations where the `../` bridge route is closed
- [`research/11-screen-capture.md`](research/11-screen-capture.md) — how the vendor screen capture works, what it can capture, HDR, timing

Both JSON files are the source; the tables are generated. Edit the JSON and run
`scripts/gen-inventory.py` / `scripts/gen-exploits.py`, then `scripts/check.sh`.

See [SECURITY.md](../SECURITY.md) for the disclosure stance and
[AGENTS.md](../AGENTS.md) for the rules an AI session follows.

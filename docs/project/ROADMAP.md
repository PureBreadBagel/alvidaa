# Proposed roadmap after v4.3

**Start with HDMI fullscreen recovery on the 50A51HUV.** Then use the next
signed release to verify that an owner can install the fix with the remote
and return to a working Home screen.

The version numbers below suggest an order for the work.
[GitHub Issues](https://github.com/carteakey/alvidaa/issues) tracks commitments
and current status.

## v4.4 · Everyday reliability

### Restore fullscreen HDMI

On the 50A51HUV running `V0000.09.01O.P0813`, the Native Launcher can take
over while stock Home is showing a small Recent Input preview. The picture
can stay that size across input changes and standby until a cold reboot.
See [#183](https://github.com/carteakey/alvidaa/issues/183).

Reproduce the transition with the preview visible. Verify that HDMI fills
the screen immediately, after switching inputs, and after waking from
standby. Confirm that returning to stock Home still works. Record the model,
firmware and results before extending the claim to other TVs.

### Verify the first update from the remote

[v4.3](https://github.com/carteakey/alvidaa/releases/tag/v4.3) shipped signed
updates from a computer and from Home settings. The [on-TV tests](https://github.com/carteakey/alvidaa/pull/245)
used a local server and started the updater over SSH. They demonstrated
rollback on a 50A51HUV. The remaining checks cover the owner's full journey.

- Once a newer signed release is available, use **Home settings → Software
  update** on a supported TV running v4.3. Verify discovery, installation
  with the physical remote, the installed version, saved settings and HDMI.
- Simulate interrupted installation in the test environment. Check that
  the [documented recovery steps](../launcher/NATIVE-LAUNCHER.md#update)
  work and distinguish automatic rollback from recovery using a computer.
- Decide whether daily checks should require consent.
  [#181](https://github.com/carteakey/alvidaa/issues/181) proposed opt-in
  checks. v4.3 asks GitHub daily by default and requires confirmation to
  install. Keep the setting, tests and guide consistent with the decision.

### Make setup failures easier to resolve

- **External Launcher** — Investigate the Toshiba pairing rejections in
  [#194](https://github.com/carteakey/alvidaa/issues/194) and
  [#214](https://github.com/carteakey/alvidaa/issues/214). Verify each
  affected build separately and give owners a useful next step when
  pairing returns `rc=135`.
- **Native Launcher** — [Prebuilt bundles](../launcher/NATIVE-LAUNCHER.md#prepare-the-bundle)
  are available. Review the remaining setup work in
  [#180](https://github.com/carteakey/alvidaa/issues/180), especially
  detecting existing installations and explaining how to restore stock Home.

## v4.5 · Homebrew and community launchers

The [Homebrew Channel](../../tools/homebrew/README.md#on-tv-pages) already
has a read-only catalog and health dashboard. Extend the catalog so owners
can install, update and remove one verified native app with the remote.
Check that upgrades preserve app data and removal leaves other apps intact.
Consider Moonlight and Ambilight once their hardware tests are documented.

Use the [experimental launcher support](../launcher/EXECUTABLE-LAUNCHER-LAYER.md)
to distribute community home screens independently. Split shared features
from [PR #230](https://github.com/carteakey/alvidaa/pull/230) into focused
changes for volume controls, the keyboard, gamepad navigation and widgets.
Verify that the built-in launcher returns if a community launcher fails.

## v5.0 · Guided setup across models

Connect TV discovery, the [Compatibility Explorer](../compatibility.md) and
the existing [External Launcher wizard](../launcher/EXTERNAL-LAUNCHER.md#guided-setup-recommended).
Show what owners have verified on the exact model and firmware, distinguishing
a successful trial from a persistent installation and an unconfirmed report
([#147](https://github.com/carteakey/alvidaa/issues/147)). Expand coverage
as owners report results on more hardware.

Other candidates include [custom web app tiles](https://github.com/carteakey/alvidaa/issues/43)
and [Home Assistant integration](https://github.com/carteakey/alvidaa/issues/18).

# Set up the Native Launcher

**Status** · Maintained<br>
**Applies to** · Already rooted VIDAA TVs with a verified DirectFB profile<br>
**Recovery** · [Restore stock Home](#restore-stock-home)

The Native Launcher runs directly on the TV. If you have a stock TV, use
the [External Launcher](EXTERNAL-LAUNCHER.md).

## Check support

1. Match your full model and firmware in the [Native Launcher column](../research/TESTED-MODELS.md).
   Read the [model guide](../models/README.md) and [OTA precautions](../../SECURITY.md).
2. Check that you have a working recovery connection and know whether the
   profile restores stock Home in place or requires a reboot. For SSH, use
   your configured port. Common defaults are `2222` for `otaTest` and `8008`
   for `re_sshd`.
3. **Stop at trial on 100U7SAU with V02.09.50U.Q0311.** A temporary run and
   reboot recovery were observed. Persistent startup remains unverified.

## Prepare the bundle

Download `alvidaa-directfb-armv7.tar.gz` and its matching checksum from
[Releases](https://github.com/carteakey/alvidaa/releases/latest). From a
matching repository checkout with the downloads in its root, run these
local checks before connecting to the TV.

```sh
sha256sum -c alvidaa-directfb-armv7.tar.gz.sha256
python3 backends/directfb-launcher/tv-runner/install-standalone.py doctor \
  --bundle alvidaa-directfb-armv7.tar.gz
```

## Try it before installing

Follow the bounded trial in the [DirectFB deployment guide](DIRECTFB-NATIVE-LAUNCHER.md#deployment).
Use the connection method and restore settings for your profile. Check the
remote, inputs, app launch and Home return. Let the trial finish and confirm
that the stock interface returns.

Only proceed to the guide's persistent install on a build with evidence for
that step. If a check fails, keep stock Home and record the failure.

## Update

Once the launcher is installed, update your checkout and run one command:

```sh
git pull
./alvidaa update --host <tv-ip> --port <port> --key <ssh-key> --known-hosts <known_hosts>
```

After that, `./alvidaa update` is enough: it remembers the address and the key's
location in `~/.config/alvidaa/tv.json`, never the key itself.

It downloads the latest release, checks that it was signed with an
[alvidaa release key](../../backends/directfb-launcher/release-keys/README.md)
and asks before changing anything. It then returns to stock Home, installs the new
version, starts it and waits for its first picture. If that fails, it puts the
previous version back and starts that instead. Your settings, apps and boot hook
are kept. Expect stock Home on screen for about a minute.

- **Go back to an older release:** `./alvidaa update --release <tag>` installs
  any older signed release (`v4.3` and later). For earlier unsigned releases
  such as `v4.1`, download the bundle manually and use `disable`, `upgrade`,
  and `enable`.
- **If the update is interrupted:** the launcher stays off and the TV uses stock
  Home. Run the same command again to finish.
- **TVs that restore stock Home by rebooting** (MTK9655) are not supported,
  because the check cannot continue across a reboot. Use the installer's
  `disable`, `upgrade` and `enable` actions.

### From the TV

From v4.3 on, **Home settings → Software update** installs later releases without
a computer. Choose **Check now**, then **Install**.

- The TV downloads the release while Home stays open, and checks the same
  signature. If you open an app, it waits until you are back on Home.
- Home then closes for about a minute. If the new version does not start or keeps
  crashing, the previous one returns and a message says why.
- Home asks GitHub for the latest version once a day. It never installs by
  itself. Turn **Check every day** off to stop the daily request.
- The row is missing on TVs that cannot check signatures, and on those that
  restore stock Home by rebooting. Update those from a computer.
- If the TV loses power during the switch and Home does not come back, run
  `./alvidaa update` on a computer.

## Restore stock Home

Review [teardown precautions](../../backends/directfb-launcher/README.md)
before the trial. Use the installer's `disable` action to turn off startup or
`uninstall` to remove the installation. Reboot profiles require explicit
reboot consent. Verify that stock Home returns before closing the recovery
connection. If restoration fails, stop and consult the model guide.

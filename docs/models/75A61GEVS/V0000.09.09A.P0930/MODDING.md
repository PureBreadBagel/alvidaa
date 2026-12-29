# 75A61GEVS V0000.09.09A.P0930 — modding notes

Architecture-level only. The hook script, the exact write sequence, the page
used to plant it, the SSH keys and any device identifier are deliberately left
out, as in the `43A6K` and `43E7HQ` guides.

## Install timeline (as done on this unit)

1. **Root** via the stock `rc.local` → `/var/local/otaTest.sh` hook, planted
   with a browser file-bridge `../` write into `/var/local` (ext4, rw, no
   `noexec`). The hook runs as uid 0 at every boot.
2. **SSH** — a static ARMv7 Dropbear (2022.83), key-only on :2222, started from
   the hook, with a small watchdog.
3. **eMMC backup** over SSH before any change (whole-disk warm image plus
   per-partition `dd` + checksum round-trip).
4. **Lane 3** native Home: a component swap in the stock
   `/APPS/channelA/operation-ui/apps/launcher/js/app.js`. The bundle is
   byte-identical to `43E7HQ` (md5 `e988dfe7…`) but **mode 0775**, so a swap
   based on `switch-home-43e7hq.sh` needs its `chmod 0664` changed to
   `chmod 0775` in both the install and rollback branches.
5. **Lane 4** DirectFB C++/GLES standalone launcher (own build on the v4.1
   stack), installed with `install-standalone.py` through the root SSH lane.
   The supervisor takes over `hisenseUI`, and the stock engine is restored on
   failure, on *disable* and on *uninstall*.
6. **Cold boot** (mains pull ~30 s) verified: root, SSH and the Lane 4 launcher
   all come back on their own.

## Single adaptation vs. `switch-home-43e7hq.sh`

```diff
-  /bin/chmod 0664 "$tmp" || fail "cannot set mode 0664"
+  /bin/chmod 0775 "$tmp" || fail "cannot set mode 0775"
```

Everything else — paths, `STOCK_MD5`, owner `305:305`, engine detection via
`/proc/*/exe` → `/opt/hisenseUI/bin/hisenseUI`, cache paths — is identical.

## Traps worth knowing on this build

- APM did **not** respawn `hisenseUI` after a clean `SIGTERM`, only after a
  crash; restart manually with `secure_exec hisenseUI /opt/hisenseUI/startgui.sh`
  (same note as `43E7HQ`).
- The `hisenseUI` Cobalt cache
  (`/var/local/hisenseUI/cobalt_home/.cache/cobalt/{compiled_js,uncompiled_js}`,
  uid 311) needs resetting at a Lane 3 swap; later launches reuse it fine.
- BusyBox here lacks `cut`, `tr`, `tail`, `wc`, `stat`, `seq`, `timeout`,
  `sha256sum` (has `md5sum`); `/bin/sh` is bash.

## Teardown

- **Lane 4:** its *disable* returns to stock `hisenseUI` now and at every boot;
  *uninstall* also restores the stock `app.js`.
- **Root:** remove `/var/local/otaTest.sh` and the staged artifacts under
  `/var/local`; the TV boots stock again. A full factory reset also clears it
  but may re-enable OTA, so it was not used here.

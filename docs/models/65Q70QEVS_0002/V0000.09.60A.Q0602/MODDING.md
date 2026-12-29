# 65Q70QEVS_0002 V0000.09.60A.Q0602 (65Q70QEVS_0002) — modding notes

This unit was used for SSH/terminal/firewall access, not this repo's own
launcher. The launcher lane (`pairing`, `launcher`, `native_home`,
`directfb`) was not exercised here and is left `untested` in the
inventory row rather than guessed — someone picking up this firmware next
should still expect the fetcher/superwatch root chain documented in the
[model README](README.md) to apply, since it matches the 65A85QEVS and
55U65QEVS reports on the same firmware id.

Two points worth carrying into any launcher work on this firmware:

- `/var/local` is mounted `noexec` on this unit; `/APPS` is not. Anything
  meant to execute (not just store data) belongs under `/APPS`.
- `/APPS` itself is mode `0777` without the sticky bit, so any installed
  app could replace a directory there. Do not execute something from
  `/APPS` as root at boot without checking its owner and checksum first —
  this is what the boot script added on this unit does before starting
  Dropbear.

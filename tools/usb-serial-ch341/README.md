# CH340/CH341 USB serial driver (43A5FE)

Kernel module adding `/dev/ttyUSB*` for CH340/CH341 boards (most Nano clones).
Built only for 43A5FE `V0000.09.09F.P0930`, kernel `4.19.79+` of 2025-09-30.
A firmware update needs a new build and a new layout check.

```sh
tools/usb-serial-ch341/build.sh /path/to/workdir
TV_HOST=<ip> tools/usb-serial-ch341/load.sh load|status|unload      # until reboot
TV_HOST=<ip> tools/usb-serial-ch341/load.sh install|uninstall       # every boot
```

`load` uses `/tmp` and is gone after a reboot.

`install` puts the module and `boot-apply.sh` in `/var/local/alvidaa-ch341` and
appends an `ALVIDAA_CH341_V1` block to `/var/local/otaTest.sh` (backup:
`otaTest.sh.pre-ch341`). The driver loads about a minute after the hook runs.
It refuses another kernel build or a changed module file, and disables itself
after two boots in a row that end while it is loading. The result is in
`/var/local/alvidaa-ch341/status`.

- Off switch: `touch /var/local/alvidaa-ch341/disabled`
- Remove: `load.sh uninstall` (deletes only this block; later hook edits stay)

## Why not kernel.org 4.19.79

The vendor kernel is based on Google's `android-4.19`, which added a
`sync_state` callback to `struct device_driver`. Every `usb_serial_driver`
callback sits 4 bytes later than in mainline. A mainline build has a matching
version tag, and with `MODVERSIONS` off nothing would reject it, but the kernel
would call the wrong functions. `build.sh` uses the matching merge,
`ef55d5261c0d`.

`check-layout.py WORKDIR WORKDIR/linux` compares the callback slots of the TV's
built-in serial drivers with ours. It needs `tv/Image` (unpacked from the `KL`
partition) and `tv/kallsyms` in WORKDIR, and `cp210x.o`, `pl2303.o` and
`f81232.o` built in the tree. `pl2303_calc_num_ports` is a known mismatch: the
TV's driver does not have that function.

## Status (2026-12-21)

- Verified on the TV: three loads and two unloads, no kernel errors.
- Second CH340 board (Nano-type, ATmega328P): stable for 158 s before the driver was loaded, then through all tests. At 115200 baud the Optiboot bootloader identified itself (`1e 95 0f`) and answered 200 of 200 round trips and 16 of 16 128-byte flash reads.
- First board: attached and accepted writes, never replied usefully, dropped off USB after about two minutes and was found burned (cause unknown).
- Autostart confirmed after a real power-on: module loaded by itself, board attached (`status`: loaded).
- 500000 baud LED frames at 20 per second work from the TV. The board was also flashed and verified through the TV at 115200 baud.
- Not tested: long runs, standby/resume.

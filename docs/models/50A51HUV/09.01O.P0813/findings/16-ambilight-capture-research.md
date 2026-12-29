# 16 — Linux display capture for an Ambilight daemon (43A5FE)

2026-12-20, live 43A5FE / V0000.09.09F.P0930 (M7332, four ARMv7 Cortex-A53 cores). Read-only SSH inspection and offline ELF analysis while another session worked on the launcher. No capture commands, driver configuration or persistent TV changes were made in this session. This is cross-model follow-up to [screen capture research](../../../../research/11-screen-capture.md).

## Observed Linux interfaces

| Interface | Observation |
| --- | --- |
| DRM/KMS | `/sys/class/drm` contains only `version`; `/dev/dri` absent. No exposed KMS writeback connector. |
| V4L2 | `/dev/video0` exists (81:0), but `/sys/class/video4linux` is empty. The node's capabilities are unverified. |
| fbdev | `mstar_fbdev_mi`, `MStar FB0`, 1920×3240 virtual geometry, 32 bpp, stride 7680. The earlier 50A51HUV tests found no whole-screen readback through fbdev. |
| Vendor capture | `/dev/mik/cap` major 248 minor 19, owned by root:mi, mode 0660; `/sys/class/mik/mik!cap/uevent` reports `DEVNAME=mik/cap`. The `mik` kernel module is loaded. |
| Local dimming | `/sys/class/localdimming/localdimming` exposes only generic device metadata. No public RGB zone data was found. |

## Vendor capture implementation

The installed `/usr/local/bin/screenshot` is 112152 bytes. The local copy of `tvmain` contains `sysctrlservice::screencapture::do_capture`, `checkSupport`, `checkAvailable` and `PictureGenerator::generatePNG`. `/usr/local/lib/libloport.so` exports `lo::port::ScreenCapture`. The older firmware's separate `libcapture-screen` and `/usr/local/bin/capture` are absent on the 43A5FE.

`/usr/local/lib/libHui.so` exports `HUI_ScreenCaptureGetCapability`, `HUI_ScreenCaptureAvaliable` (vendor spelling), and `HUI_ScreenCapture`. The last calls the vendor Mif capture functions. Disassembly confirms the video capture function initializes the capture client, connects an input, requests one frame using `MI_CAP_CaptureOne`, copies the result, releases the buffer using `MI_CAP_ProcessBufDone`, disconnects and deinitializes. Its diagnostic strings include capture width and height. The normal screenshot path adds PNG encoding afterwards.

`/mslib/libmi.so` implements the `MI_CAP_*` entry points and contains the `/dev/mik/cap` device name. The library exports `MI_CAP_CaptureStart`, `MI_CAP_CaptureStop`, `MI_CAP_RegisterCallback` and `MI_CAP_ProcessBufDone` in addition to the single-frame API. These exports establish that a streaming interface exists. The supported pixel formats, hardware scaling limits, buffer ownership and achievable frame rate have not been verified. A separate copy of libmi is installed in `/vendor/lib/utopia`; the running client variant should be confirmed before a runtime test.

Binary fingerprints (SHA-256):

- `libHui.so`: `4f49f87649ab473c5b5726ae2f50f1513ecf4f5581313701a6e33d2a2e69c485`
- `libloport.so`: `57c9a91be3a71aec4facd0bd4bdd0c86e2494ada80ebbeeddf1e58edb6b70d84`
- `/mslib/libmi.so`: `ebdc7782da20352e607b19edfee46c196f82c936bada720ccac258865d2cbf49`

## Implementation direction

Use the supported vendor capture path, including its availability and protection checks. First recover the matching capture structure and initialization requirements for the HUI API and test one small frame from the launcher or an unprotected HDMI test pattern. Measure capture latency independently of image encoding. If it is fast enough, capture repeatedly into memory. For a sustained capture session, investigate the supported streaming interface with its availability checks and buffer release lifecycle. If the stock path denies capture, stop sampling and fade the lights. Do not select alternate capture points to obtain restricted content.

For lighting, 160×90 RGB24 at 30 fps is 1.30 MB/s of raw pixels (8.29 MB per single 1920×1080 RGBA frame). A native daemon can average edge regions, apply smoothing and send just the LED RGB values. For example, 150 LEDs at 30 fps is 13.5 KB/s of RGB payload before network overhead. Aim initially for 15–30 fps and less than 100 ms acquisition-to-LED latency, measured under playback and launcher load. These are engineering targets, not measurements. Respect the vendor's capture size/stride alignment and colour format. HDR screenshots on the previously measured 55U61KEVS retain PQ; check HDR conversion for each model before selecting the RGB mapping.

A runtime probe needs a quiet display session because the capture hardware is shared with the stock TV process. Validate one capture, release all resources, then measure a bounded sequence and compare frame timing and TV playback load. The existing PNG screenshot path remains useful for reference frames; previous measurements on 55U61KEVS found 0.3–0.45 fps due to serialized PNG compression.

## USB serial transport (43A5FE, same day)

Read-only live kernel inventory on Linux 4.19.79+ confirmed `/sys/bus/usb-serial/drivers` contains `cp210x`, `ftdi_sio`, `pl2303` and `f81232`. `/proc/config.gz` reports `CONFIG_USB_SERIAL=y` and all four chipset drivers built in. `CONFIG_USB_ACM`, `CONFIG_USB_SERIAL_CH341` and `CONFIG_USB_SERIAL_GENERIC` are disabled. Thus a CP210x/FTDI USB-to-TTL UART adapter is the preferred transport to an Arduino; CH340/CH341 clones and CDC ACM Arduino USB ports lack matching stock drivers. No `/dev/ttyUSB*` or `/dev/ttyACM*` was present at inspection time. Actual device enumeration and serial transfer remain untested on the TV. No modules or configuration were changed.

## PC preview validation (same day)

The host renderer's DRGB UDP output was routed into the [browser preview](../../../../../tools/ambilight/README.md#live-browser-preview-pc). A 160×90 RGB24 FFmpeg test pattern at 25 fps produced 150 LED colors, and a WebSocket client received the 451-byte preview message (one live-status byte and 450 RGB bytes). The five existing renderer tests also passed. This validates the PC transport and renderer integration; TV acquisition and hardware output remain untested.

## Live 43A5FE stock capture to PC preview (same day)

The stock screenshot RPC connected and returned zero, but `tvmain` logged `storeCapture(): ERROR: can't generatePNG` when the script used a root-owned mode-0700 directory. On this model `tvmain` runs as `UhisTvm` (303). With `AMBILIGHT_CAPTURE_OWNER=UhisTvm`, the script gives the private temporary capture directory to that UID and the same stock screenshot path succeeds. The ARM renderer sends DRGB directly to the PC preview over UDP, and a WebSocket client verified three live frames with all 150 LEDs nonblack. Initial captures took 8.10–8.21 seconds each and produced roughly 1.30 MB PNGs. The browser's Hold last capture option keeps the previous sample visible between these slow captures. No persistent TV configuration changes were made.

## Low-resolution HUI capture on the 43A5FE (same day)

The stock `tvmain` maps `/vendor/lib/utopia/libmi.so` (SHA-256 `90d43ee6b9efd5dce67c648b758260ab4517661d815580f5879dd15f55c46d05`). The driver `/basic/modules/mik.ko` hashes to `49ada648bc027af513de9bd8337689e4a80111481eec0eaad8176c9f1a5c44db`. HUI capability returns success and words `0x1e,0x1`; the first word contains capture-type bits, including composed VIDEO_OSD (16). A standalone availability query initially returned `MI_DISP kernel module hasn't been opened`. Calling `MI_DISP_Init(NULL)` initially returned 4 because the process-local handle manager was uninitialized. Offline analysis verified that `mi_hm_Init` creates a process-private pthread mutex and handle table. Initializing that table before `MI_DISP_Init(NULL)` allowed the standalone availability query to return zero. The kernel's NULL attach waits for the existing initialized display and does not add a global init reference. Do not call `MI_DISP_DeInit` on that borrowed display, as it can tear down the shared display. Process exit closes the descriptor; the kernel release frees private events.

The user confirmed the launcher was onscreen. Two native 160×90 captures returned success in 34.21 ms and 28.95 ms. Pixel statistics confirmed nonblank channels and 14,400 opaque alpha values. Stock PNG generator disassembly confirms BGRA input is reordered to RGBA. The HUI call logs `MsOS_ReadMemory: Need to init` and `ioctl fail` even with successful return and valid pixels; the vendor function proceeds with its normal buffer copy and release. A bounded 600-frame stream, with availability checked before every frame, returned all 600 frames at 19.97 FPS (28.01 ms average acquisition). The PC WebSocket delivered 42 live updates in 2.03 seconds and all 150 LEDs had nonzero RGB samples. The producer emits 160×90 RGB24 over a local pipe to the existing renderer, which sends DRGB at approximately 9 KB/s of RGB data. No PNG encoding or persistent TV configuration changes. This is measured launcher performance; sustained movie playback, CPU utilization, source switching, protection behavior and the vendor diagnostic require further validation.

A second bounded 6,000-frame interactive launcher run was started for the PC preview. A `/proc` sample over 4.02 seconds showed capture process CPU time advancing by 30 ticks and renderer by 2 ticks (100 ticks/s), about 8% of one core combined or 2% of the four-core TV's total CPU capacity. Capture resident memory was about 2.2 MiB. This is a short process-level sample on the launcher; it excludes shared kernel/hardware activity and playback load.

The 6,000-frame interactive run stopped early after 2,517 frames (19.96 FPS, 28.69 ms average), following `MI_CAP_CaptureOne: Error 0x3: failed to ioctl(MI_DEV_IOC_CAP_CAPTURE_ONE)`. The cause of the driver refusal is unverified. In response to the request for an ongoing preview, the producer gained `--stream 0` and graceful signal handling. A temporary supervisor restarts the normal capture client five seconds after it exits, rechecking vendor availability before sending more LED samples. The PC discards the expired sample after one second. The first restart logged display-handle and callback diagnostics, then availability returned zero; the PC received 42 live updates in two seconds. The supervisor is LAN-local, runs via an active SSH session, and cleans its private temporary directory on shutdown. No persistent TV configuration changes.

At the user’s request, the continuous session was gracefully stopped. The capture log recorded 82,215 frames across 14 reported runs. The longest run produced 72,228 frames at 19.97 FPS (28.40 ms mean acquisition), approximately one hour of uninterrupted acquisition. Intermittent capture ioctl failures were recovered by the supervisor. The last run captured 843 frames at 19.98 FPS and exited on SIGTERM. Verified the temporary TV deployment was removed, the capture and renderer processes exited, and the PC HTTP and UDP sockets were closed.

## Capture ioctl failures and the LED strip test (43A5FE, 2026-12-21)

A 92-LED strip on a PC-attached Arduino followed the live TV capture at about 20 FPS with no rejected serial frames. Trap: `MI_CAP_CaptureOne: Error 0x3` recurs during app use (runs ended after 1062, 238, 392, 16 and 767 frames). Its trigger is unverified; two screenshots taken during capture did not cause it. In the one observed case, 40 retries over about four seconds in the same process all failed, while a new process captured again after the restart. A new process needs about 0.1 s to deliver its first frame. The producer therefore exits with status 3 on this error and `live-preview.sh` replaces it at once, keeping the renderer running. No failure has occurred since that change, so the quick restart is untested against a real one.

## Ambilight app running on the TV (43A5FE, 2026-12-21)

The [app](../../../../../tools/ambilight/app/README.md) drives the CH340 board from the TV itself: 90 LEDs at 20 frames per second during YouTube playback. Load average reads above 40 while the CPU is about two thirds idle: some 50 vendor driver threads wait in state D, so load is not a measure of CPU use on this TV. Avrdude can flash the board through the TV with a small TCP-to-serial bridge that pulses DTR/RTS on connect.

Trap: after the power key the TV runs on for 300 s (FakeStandby) and capture keeps delivering the picture, so the LEDs stayed lit. `/sys/class/backlight/backlight/{brightness,actual_brightness,bl_power}` and `/proc/mstar_lp_standby` do not change with the panel. The `tvmain` lines `powerdevicefunctions.cpp ... Switch backlight off` / `on` in `/var/log/log.txt` do (about 0.65 s and 0.2 s after the key), and the app follows them. A power key can be injected by writing `EV_KEY` 116 to `/dev/input/event1`. Waking from real suspend is untested. BusyBox `sv` has no `force-exit`; use `exit`.

## CH340/CH341 kernel module (43A5FE, 2026-12-21)

The kernel accepts unsigned modules (`MODULE_SIG` and `MODVERSIONS` off). Trap: it is based on `android-4.19` at the 4.19.79 merge (`ef55d5261c0d`), not mainline; the extra `device_driver.sync_state` shifts all `usb_serial_driver` callbacks by 4 bytes. Found by comparing compiled serial drivers with the unpacked `KL` image. The module built from the matching tree loaded three times and unloaded twice without kernel errors. One CH340 board (`1a86:7523`) then attached as `ttyUSB0` and accepted an open, baud changes and writes, but sent no usable reply, dropped off the bus after about two minutes and was found burned; the cause is unknown. A second board (ATmega328P, Optiboot) on the same TV then worked both ways at 115200 baud: signature `1e 95 0f`, 200/200 round trips and 16/16 128-byte flash reads, with no USB drops. Sustained LED streaming is untested. `/dev/mem` and `/proc/kcore` are unavailable on this kernel. Build and load: [tools/usb-serial-ch341](../../../../../tools/usb-serial-ch341/README.md).

## Audio capture through MI_ACAP (43A5FE, 2026-12-23)

The TV's sound can be read on this model. ALSA was only tested on the 50A51HUV (dead there, see [firmware notes](11-firmware-notes.md)); the 43A5FE also has `/dev/mik/acap` (248:24), reached through `MI_ACAP_*` in `/vendor/lib/utopia/libmi.so`. No process had it open.

Call order: `Init(zeroed bytes)` (0, or 2 when already initialised), `Open({char *name, u32 type}, &handle)`, `Start(handle, zeroed bytes)`, `Read(handle, {void *buf, u32 size}, {u32 size, pad, u64 pts})`, `Stop`, `Close`. The format is 48 kHz S16LE stereo, set by the driver. A 2048-byte read returned every 10.7 ms and never failed.

One run of 1.6 s per type with music playing:

| Type | Result |
| --- | --- |
| 0 | Full signal, about -12 dBFS, first block after 24 ms |
| 1 | Signal about 35 dB lower |
| 2 | Digital silence |

Which physical output each type taps is unverified. The playing source was not recorded; HDMI, tuner, Bluetooth output and protected apps are untested, as is the effect of TV volume and mute.

Traps, from disassembly of `mik.ko`: there are two capture slots with unique names, and closing the device file does not call `MI_ACAP_Close`, so a killed process appears to keep its slot until reboot. Always close on SIGTERM. `MI_ACAP_DeInit` calls `mi_pipe_DeInit`, which other modules share, so `audio-levels` does not call it.

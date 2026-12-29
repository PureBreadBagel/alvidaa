# alvidaa Ambilight prototype

PC-prepared tools for the 43A5FE (M7332, ARMv7). See the [capture research](../../docs/models/50A51HUV/09.01O.P0813/findings/16-ambilight-capture-research.md) and [earlier source tests](../../docs/research/11-screen-capture.md). The stock screenshot-to-UDP path has been tested on the 43A5FE; the vendor HUI single-frame path has also sustained 20 FPS at 160×90 in a bounded launcher test.

The [TV app](app/README.md) runs everything on the TV with a remote-friendly settings page. The tools below are the separate building blocks and the PC preview.

## Assembly order (end to end)

The pipeline is **capture → per-edge RGB → transport → LEDs**: the TV grabs the screen, the renderer averages a band along each edge into LED colours, and a controller lights the strip. Two controller options exist — an Arduino/NeoPixel board over USB serial, or a [WLED](https://kno.wled.ge/) (ESP8266/ESP32) controller over UDP. Build it in this order:

1. **Flash the controller.**
   - *Arduino:* flash `arduino/arduino.ino` onto a 16 MHz ATmega328P board — see [Flashing the Arduino](#flashing-the-arduino) below.
   - *WLED:* flash stock WLED onto the ESP and set its LED count and colour order; no sketch from this repo is needed.
2. **Wire the LEDs and the data link.** Glue the strip with its **DI (data-in) end at the top-left corner** (front view), running clockwise: top, right, bottom, left. Power the strip from its **own** 5 V (or 12 V) supply sized for the LED count, tie that supply's **ground to the controller ground**, and feed the controller's data pin to the strip's data-in. For an Arduino, connect the TV's USB-serial adapter to the board's hardware UART (**TX↔RX, shared ground**); the TV USB port carries only serial. See [NeoPixel wiring](https://learn.adafruit.com/adafruit-neopixel-uberguide/basic-connections) and [power sizing](https://learn.adafruit.com/adafruit-neopixel-uberguide/powering-neopixels).
3. **Enable the USB-serial chip on the TV (Arduino path only).** CP210x / FTDI / PL2303 / F81232 adapters work with the stock kernel. A **CH340/CH341** board needs the [add-on kernel module](../usb-serial-ch341/README.md) built and loaded first. Confirm the board enumerates as `/dev/ttyUSB0`.
4. **Install the TV app.** The [on-TV app](app/README.md) runs capture, the renderer and the serial/UDP output as one auto-starting service with a remote-friendly settings page: `TV_HOST=<ip> tools/ambilight/app/install.sh install` (prerequisites and tuning in its README).
5. **Tune.** Set the per-edge LED counts, start corner and direction, brightness, saturation and smoothing from the settings page — or validate the layout first on the PC with the [live browser preview](#live-browser-preview-pc).

Everything up to step 4 can be bench-tested from a PC (see the renderer and preview sections below) before anything runs on the TV.

## Build and test on the PC

```sh
./tools/ambilight/build.sh
python3 tools/ambilight/test_ambilight.py
```

The build outputs go to `firmware/ambilight/` (ignored by Git). The host executable and static ARMv7 executable are built from the same source. The optional `hui-capabilities` executable uses the existing glibc ARM SDK and requires the vendor libraries on the TV. The pinned PNG decoder is the same one used by `tools/shotconv`.

To inspect copies of the vendor libraries offline:

```sh
./tools/ambilight/inspect-hal.sh /tmp/alvidaa-capture-43
```

## Renderer

The renderer accepts a stream of tightly packed RGB24 frames or one PNG. It averages a 10% deep region along each screen edge, walking clockwise from the top-left (top, right, bottom, left). Each edge takes a separate LED count, including zero. Raw streams use a simple per-frame colour smoothing filter. The caller supplies frame pacing. Set destination to `-` to write complete binary WLED packets to stdout without opening a socket. For example, with a local video file:

```sh
ffmpeg -v error -i sample.mp4 -vf 'scale=160:90,fps=25' -pix_fmt rgb24 -f rawvideo - | \
    firmware/ambilight/alvidaa-ambilight-host --raw 160 90 45 30 45 30 - > /tmp/ambilight-packets.bin
```

A destination IPv4 address sends UDP to port 21324 (or the optional final port argument). Packet output uses [WLED DRGB](https://kno.wled.ge/interfaces/udp-realtime/) with up to 490 LEDs and a one-second expiry. A stopped stream therefore returns the controller to its normal preset. The renderer also accepts a `serial:/dev/ttyUSB0` destination for the Arduino transport below. It does not output LED data when a frame is incomplete. HDR RGB still needs model-specific tone mapping.

## USB Arduino / NeoPixel transport

The live 43A5FE kernel (4.19.79+) has the following USB serial drivers compiled in. A board or USB-to-UART adapter using a supported chipset should enumerate as `/dev/ttyUSB0` (or another ttyUSB number). Actual enumeration has yet to be tested.

| USB chipset or interface | Stock kernel |
| --- | --- |
| Silicon Labs CP210x (CP2102/CP2104) | Built in |
| FTDI FT232 | Built in |
| Prolific PL2303 | Built in |
| Fintek F81232 | Built in |
| CH340/CH341 (many Nano/Uno clones) | Disabled; [add-on module](../usb-serial-ch341/README.md) loads at boot; tested with a board |
| USB CDC ACM (e.g. official Uno USB port) | Disabled |

Use a supported USB-to-TTL adapter wired to the Arduino hardware UART (TX to RX, RX to TX, shared ground). Select an adapter or level shifter compatible with the board's UART logic voltage. The CP210x and FTDI drivers were also visible under `/sys/bus/usb-serial/drivers`.

Open `arduino/arduino.ino` in Arduino IDE with the Adafruit NeoPixel library installed. Defaults are 150 RGB WS2812-compatible pixels on pin 6, 500000 baud and brightness 128/255. The count is the longest supported strip; frames may address fewer LEDs. Change the count, pin, brightness and baud to match your hardware. The optional local AVR build script uses an existing Arduino AVR core and NeoPixel library and does not flash a board:

```sh
./tools/ambilight/build-arduino.sh
```

Set `ALVIDAA_LED_COUNT`, `ALVIDAA_LED_PIN`, `ALVIDAA_BAUD`, `ALVIDAA_BRIGHTNESS` or `ALVIDAA_COLOR_ORDER` in the environment to override the sketch defaults. The 43A5FE setup (12 V strip with DI/BI inputs, 29+17+29+17) uses `ALVIDAA_LED_COUNT=92 ALVIDAA_COLOR_ORDER=NEO_RGB`. If the strip stays dark and its data pad pulls the signal low once powered, the data wire is on the DO/BO output end.

This builds the 16 MHz ATmega328P variant into `firmware/ambilight/arduino-uno/`. Tested from a PC on a CH340 ATmega328P board (2026-12-21) with 92 pixels at 500000 baud. The first version lost every full-speed frame because its per-byte CRC loop and 16-bit divisions took longer than the 20 us between bytes; both were replaced. The TV-to-board stream works at 20 frames per second (2026-12-21). `avr-size` reports static RAM usage; allow an additional three bytes per NeoPixel for the library's dynamic RGB buffer, plus stack and heap overhead.

### Flashing the Arduino

`build-arduino.sh` only compiles; flashing is a separate step. Either open `arduino/arduino.ino` in the Arduino IDE (with Adafruit NeoPixel installed) and click **Upload**, or flash the `.hex` the build script produced with `avrdude`:

```sh
avrdude -c arduino -p atmega328p -P /dev/ttyUSB0 -b 115200 \
    -U flash:w:firmware/ambilight/arduino-uno/alvidaa-ambilight.hex:i
```

The upload rate is the **bootloader's** baud (`-b 115200` for an Uno/Optiboot board, `-b 57600` for an older Nano bootloader) and is independent of the sketch's 500000-baud runtime link. `avrdude` resets the board into its bootloader by pulsing DTR/RTS, so the USB-serial adapter's DTR (or RTS) line must reach the board's reset pin — through the usual 100 nF capacitor on a bare adapter; if it is not wired, tap the board's reset button the instant the upload begins.

The board can also be flashed **from the TV itself** over the installed serial link, by running `avrdude` against a small TCP-to-serial bridge that pulses DTR/RTS on connect. This was verified on the 43A5FE (signature read `1e 95 0f` and 16/16 flash-page reads at 115200 baud), but no bridge helper ships in this repo, so PC flashing is the supported path. See the [capture research](../../docs/models/50A51HUV/09.01O.P0813/findings/16-ambilight-capture-research.md).

For a future test with the renderer and capture backend on the TV, send raw RGB24 frames at the agreed size and baud:

```sh
alvidaa-ambilight --raw 160 90 45 30 45 30 serial:/dev/ttyUSB0 500000
```

This example has 45 LEDs on top, 30 on the right, 45 on the bottom and 30 on the left. The serial protocol uses the ASCII `ALV1` header, a 16-bit big-endian LED count, RGB triples, and CRC-16/CCITT-FALSE covering the count and payload. The sketch acknowledges a frame after writing the LEDs, preventing the next transmission from overflowing the AVR serial buffer during NeoPixel timing. It rejects bad checksums and counts above its maximum and turns off the LEDs after one second without an accepted frame. At 150 LEDs and 30 fps the serial bandwidth is roughly 13.7 KB/s, or 137.4 kbit/s with 8N1 framing. A baud rate of 500000 leaves ample transport bandwidth; 115200 is available for slower initial tests if the sketch is configured to match. The renderer exits on disconnect or missing/rejected acknowledgement and must be restarted when the device returns.

Power the LED strip from a separate appropriately sized 5 V supply and connect its ground to the Arduino ground. The TV USB port is for the serial interface. See [NeoPixel wiring](https://learn.adafruit.com/adafruit-neopixel-uberguide/basic-connections) and [power sizing](https://learn.adafruit.com/adafruit-neopixel-uberguide/powering-neopixels) for wiring and current requirements.

## TV runtime testing

Stage the files in an executable location for that model, using a distinct temporary directory. The scripts do not install services, change TV configuration or write to firmware partitions.

1. Run `AMBILIGHT_CAPTURE_OWNER=UhisTvm capture-reference.sh 3` on the 43A5FE to measure the stock capture latency and PNG size. It uses unique files, waits for the PNG end marker and stops at the first failed request. The script deletes its temporary captures on exit. On the 43A5FE, the vendor service runs as `UhisTvm` and needs ownership of the private capture directory to write the PNG. The stock capture API is asynchronous; use a quiet display session.
2. Optionally supply the ARM renderer and the LED layout to exercise the complete stock screenshot-to-LED path. Example on the TV, with output discarded locally: `capture-reference.sh 3 ./alvidaa-ambilight 45 30 45 30 - > /dev/null`. The PNG path serves as a timing and colour reference and is expected to be slow, with the WLED one-second expiry potentially occurring between frames.
3. For the exact inspected 43A5FE firmware, `hui-capabilities` queries the vendor capture capability by default. `--available` checks availability; `--attach-display` initializes the local handle manager and attaches to the existing display before checking availability. `--one-frame` measures a 160×90 capture and `--stream FRAMES` emits bounded RGB24 frames at up to 20 FPS. Confirm the vendor library and driver fingerprints in the research before use.
4. The HUI implementation checks availability before every frame and stops on refusal, unexpected dimensions or invalid pixel data. The 600-frame launcher run averaged 28.01 ms per capture and 19.97 FPS end to end. The vendor logs a memory-read initialization diagnostic despite returning valid BGRA pixels. Playback load, source switching, HDR and long-duration stability remain to be tested.

## Expected sources

Previous measurements on related MediaTek firmware showed composed TV UI, native YouTube video and unencrypted HDMI capture. Browser and other VIDAA app UI should be tested on this model. Protected video (including HDCP/DRM playback) may deny the whole capture request. Capture support depends on what the manufacturer's existing capture path permits. Test a browser colour pattern and an unprotected HDMI desktop first, then confirm normal source switching and playback performance.

## Live browser preview (PC)

The preview acts as a virtual WLED receiver and shows each NeoPixel in the renderer's clockwise order. It uses binary WebSocket frames, defaults to the Arduino's 128/255 brightness, and clears the display one second after the last packet. The brightness checkbox displays the original renderer RGB values when unchecked. For slow stock captures, enable Hold last capture (or open <http://127.0.0.1:8765/?hold=1>) to keep the last sampled colors visible between packets.

The page numbers every LED in data order and marks where to start gluing: the strip's DI end goes at the top-left corner as seen from the front, then clockwise. Tick **View from behind the TV** (or open `/?back=1`) while gluing, since left and right swap there.

Start the PC preview and open <http://127.0.0.1:8765/>:

```sh
python3 tools/ambilight/preview.py --counts 45 30 45 30
```

The UDP listener accepts packets on port 21324 from the LAN; the webpage listens only on the PC loopback interface. Match `--counts` and `--brightness` to the actual strip configuration. For a local test pattern generated through the existing renderer:

```sh
ffmpeg -v error -re -f lavfi -i 'testsrc2=size=160x90:rate=25' -pix_fmt rgb24 -f rawvideo - | \
  firmware/ambilight/alvidaa-ambilight-host --raw 160 90 45 30 45 30 127.0.0.1
```

To preview a TV capture stream, use the PC's LAN IPv4 address as the renderer destination instead of a WLED controller. For the bounded stock screenshot test, use `AMBILIGHT_CAPTURE_OWNER=UhisTvm ./capture-reference.sh 3 ./alvidaa-ambilight 45 30 45 30 PC_IP`. Stop the test feed before sending TV packets. Stop the preview with Ctrl+C.

### Low-resolution live TV preview

On the fingerprinted 43A5FE, place the two ARM executables in a temporary directory on the TV and invoke them with the stock vendor library search path. The following example streams 600 frames (about 30 seconds) at a maximum of 20 FPS. Use the PC's LAN IP and start `preview.py` first.

```sh
export LD_LIBRARY_PATH=/usr/local/lib/:/opt/lib:/lib:/basic/lib:/vendor/lib:/vendor/lib/appipc:/vendor/lib/utopia:/vendor/lib/utopia/mi_ipc_client:/vendor/lib/directfb:/mslib
./hui-capabilities --stream 600 | ./alvidaa-ambilight --raw 160 90 45 30 45 30 PC_IP
```

The producer sends RGB24 over the local pipe and the renderer sends 450 bytes of LED RGB per frame over UDP. The capture process releases the vendor frame on every call and exits after the requested frame count. Use this experimental path only on an unprotected launcher or test source while verifying playback impact and vendor diagnostics.

For an ongoing session, `--stream 0` has no frame limit. `live-preview.sh` is a temporary TV-side supervisor that runs the producer and renderer in a private `/tmp/alvidaa-hui-live.XXXXXX` directory (created with `mktemp -d`). Copy the two binaries and the script there, then invoke `sh "$dir/live-preview.sh" "$dir" PC_IP [TOP RIGHT BOTTOM LEFT]`. Add `--serial /dev/ttyUSB0` to `preview.py` to drive a board on the PC from the same feed (needs pyserial). A single capture sometimes fails during playback and then keeps failing in that process, so the script starts a new capture process at once (about 0.1 s) and keeps the renderer running. After any other exit it waits one second before reopening the normal vendor capture path if the producer exits. Send SIGTERM to the supervisor PID printed at startup to stop the session and remove its temporary files. The browser expires the LED data while capture is unavailable.

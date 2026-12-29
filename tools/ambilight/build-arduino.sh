#!/usr/bin/env bash
# Offline compile only, for a 16 MHz ATmega328P Uno/Nano-class board.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
out=${AMBILIGHT_BUILD_DIR:-"$repo/firmware/ambilight"}/arduino-uno
arduino_data=${ARDUINO_DATA_DIR:-"$HOME/.arduino15"}
arduino_libraries=${ARDUINO_LIBRARIES_DIR:-"$HOME/Arduino/libraries"}
avr_platform=${ARDUINO_AVR_PLATFORM:-$(find "$arduino_data/packages/arduino/hardware/avr" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -n 1)}
avr_bin=${ARDUINO_AVR_BIN:-$(find "$arduino_data/packages/arduino/tools/avr-gcc" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -n 1)/bin}
neo="$arduino_libraries/Adafruit_NeoPixel"
core="$avr_platform/cores/arduino"
variant="$avr_platform/variants/standard"
mkdir -p "$out"
common=(-c -Os -g -mmcu=atmega328p -DF_CPU=16000000L -DARDUINO=10819 -DARDUINO_AVR_UNO -DARDUINO_ARCH_AVR -ffunction-sections -fdata-sections -flto -I"$core" -I"$variant" -I"$neo")
# Optional overrides, for example ALVIDAA_LED_COUNT=92 (defaults are in arduino.ino).
for name in ALVIDAA_LED_COUNT ALVIDAA_LED_PIN ALVIDAA_BAUD ALVIDAA_BRIGHTNESS ALVIDAA_COLOR_ORDER; do
    [ -z "${!name:-}" ] || common+=("-D$name=${!name}")
done
cpp=(-std=gnu++11 -fno-exceptions -fno-threadsafe-statics)
objects=()
for source in "$core"/*.c "$core"/*.cpp "$core"/*.S; do
    obj="$out/$(basename "$source").o"
    case "$source" in
        *.c) "$avr_bin/avr-gcc" "${common[@]}" -std=gnu11 "$source" -o "$obj";;
        *.cpp) "$avr_bin/avr-g++" "${common[@]}" "${cpp[@]}" "$source" -o "$obj";;
        *.S) "$avr_bin/avr-gcc" "${common[@]}" -x assembler-with-cpp "$source" -o "$obj";;
    esac
    objects+=("$obj")
done
"$avr_bin/avr-gcc-ar" rcs "$out/core.a" "${objects[@]}"
"$avr_bin/avr-g++" "${common[@]}" "${cpp[@]}" -Wall -Wextra -x c++ "$here/arduino/arduino.ino" -o "$out/sketch.o"
"$avr_bin/avr-g++" "${common[@]}" "${cpp[@]}" "$neo/Adafruit_NeoPixel.cpp" -o "$out/neopixel.o"
"$avr_bin/avr-gcc" -mmcu=atmega328p -Os -flto -fuse-linker-plugin -Wl,--gc-sections -o "$out/alvidaa-ambilight.elf" "$out/sketch.o" "$out/neopixel.o" "$out/core.a" -lm
"$avr_bin/avr-objcopy" -O ihex -R .eeprom "$out/alvidaa-ambilight.elf" "$out/alvidaa-ambilight.hex"
"$avr_bin/avr-size" -C --mcu=atmega328p "$out/alvidaa-ambilight.elf"
printf 'Built %s\n' "$out/alvidaa-ambilight.hex"

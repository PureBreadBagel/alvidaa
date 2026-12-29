#include <Adafruit_NeoPixel.h>
#include "serial_protocol.h"
#include <util/crc16.h>

// Largest supported strip. Frames may address fewer LEDs; the rest stay dark.
#ifndef ALVIDAA_LED_COUNT
#define ALVIDAA_LED_COUNT 150
#endif
#ifndef ALVIDAA_LED_PIN
#define ALVIDAA_LED_PIN 6
#endif
#ifndef ALVIDAA_BAUD
#define ALVIDAA_BAUD 500000
#endif
#ifndef ALVIDAA_BRIGHTNESS
#define ALVIDAA_BRIGHTNESS 128
#endif
// NEO_GRB suits most WS2812B strips; some WS2815 strips need NEO_RGB.
#ifndef ALVIDAA_COLOR_ORDER
#define ALVIDAA_COLOR_ORDER NEO_GRB
#endif
static_assert(ALVIDAA_LED_COUNT > 0 && ALVIDAA_LED_COUNT <= ALV_SERIAL_MAX_LEDS,
              "unsupported LED count");

static Adafruit_NeoPixel strip(ALVIDAA_LED_COUNT, ALVIDAA_LED_PIN, ALVIDAA_COLOR_ORDER + NEO_KHZ800);
static const unsigned long frameTimeoutMs = 250;
static const unsigned long lightTimeoutMs = 1000;
static uint8_t syncBytes = 0;
static uint16_t position = 0, count = 0, crc = 0xffff, receivedCrc = 0;
static uint8_t rgb[3];
static uint8_t channel = 0;
static uint16_t pixel = 0;
static unsigned long lastByte = 0, lastFrame = 0;
static bool frameDisplayed = false;
static uint16_t shownCount = 0;

// At 500000 baud a byte arrives every 20 us (320 cycles). The portable CRC loop and
// 16-bit divisions for the pixel index did not fit, and whole frames were lost.
// _crc_xmodem_update is the same polynomial in optimized assembly.
static inline uint16_t crcUpdate(uint16_t value, uint8_t byte) {
    return _crc_xmodem_update(value, byte);
}

static void resetParser() {
    syncBytes = 0;
    position = 0;
    count = 0;
    crc = 0xffff;
    receivedCrc = 0;
    channel = 0;
    pixel = 0;
}

static void consume(uint8_t value) {
    if (syncBytes < ALV_SERIAL_MAGIC_SIZE) {
        if (value == alv_serial_magic[syncBytes]) ++syncBytes;
        else syncBytes = value == alv_serial_magic[0] ? 1 : 0;
        return;
    }
    if (position < 2) {
        count = (uint16_t)((count << 8) | value);
        crc = crcUpdate(crc, value);
        ++position;
        if (position == 2 && (count == 0 || count > ALVIDAA_LED_COUNT)) {
            resetParser();
            Serial.write(ALV_SERIAL_NAK);
        }
        return;
    }
    const uint16_t payloadEnd = 2 + 3 * count;
    if (position < payloadEnd) {
        rgb[channel] = value;
        crc = crcUpdate(crc, value);
        if (++channel == 3) {
            channel = 0;
            // Prepare strip memory as we receive bytes; show only after CRC.
            strip.setPixelColor(pixel++, rgb[0], rgb[1], rgb[2]);
        }
        ++position;
        return;
    }
    if (position == payloadEnd) {
        receivedCrc = (uint16_t)value << 8;
        ++position;
        return;
    }
    receivedCrc |= value;
    bool valid = receivedCrc == crc;
    const uint16_t frameCount = count;
    resetParser();
    if (valid) {
        // A shorter strip setting must not leave the old tail lit.
        for (uint16_t i = frameCount; i < shownCount; ++i) strip.setPixelColor(i, 0);
        shownCount = frameCount;
        strip.show();
        lastFrame = millis();
        frameDisplayed = true;
    }
    // The host waits for this acknowledgement before sending another frame.
    Serial.write(valid ? ALV_SERIAL_ACK : ALV_SERIAL_NAK);
}

void setup() {
    strip.begin();
    strip.setBrightness(ALVIDAA_BRIGHTNESS);
    strip.clear();
    strip.show();
    Serial.begin(ALVIDAA_BAUD);
}

void loop() {
    unsigned long now = millis();
    if (syncBytes && now - lastByte >= frameTimeoutMs) resetParser();
    while (Serial.available() > 0) {
        lastByte = millis();
        consume((uint8_t)Serial.read());
    }
    // A disconnected or stopped capture stream must not leave the old scene lit.
    if (!syncBytes && frameDisplayed && millis() - lastFrame >= lightTimeoutMs) {
        strip.clear();
        strip.show();
        shownCount = 0;
        frameDisplayed = false;
    }
}

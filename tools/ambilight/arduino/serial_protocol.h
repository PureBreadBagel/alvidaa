#ifndef ALVIDAA_AMBILIGHT_SERIAL_PROTOCOL_H
#define ALVIDAA_AMBILIGHT_SERIAL_PROTOCOL_H
#include <stdint.h>

#define ALV_SERIAL_ACK 0x06
#define ALV_SERIAL_NAK 0x15
#define ALV_SERIAL_MAX_LEDS 490
#define ALV_SERIAL_MAGIC_SIZE 4
#define ALV_SERIAL_HEADER_SIZE 6
#define ALV_SERIAL_CRC_SIZE 2
static const uint8_t alv_serial_magic[ALV_SERIAL_MAGIC_SIZE] = {'A', 'L', 'V', '1'};

/* CRC-16/CCITT-FALSE: count bytes followed by RGB payload. */
static inline uint16_t alv_crc16_update(uint16_t crc, uint8_t byte) {
    crc ^= (uint16_t)byte << 8;
    for (uint8_t bit = 0; bit < 8; ++bit) {
        crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
    }
    return crc;
}
#endif

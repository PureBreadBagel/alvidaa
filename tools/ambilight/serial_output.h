#ifndef ALVIDAA_SERIAL_OUTPUT_H
#define ALVIDAA_SERIAL_OUTPUT_H
#include <stdint.h>

int serial_output_open(const char *device, unsigned baud);
int serial_output_frame(int fd, const uint8_t *rgb, unsigned count);
#endif

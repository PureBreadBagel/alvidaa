#define _POSIX_C_SOURCE 200809L
#include "serial_output.h"
#include "arduino/serial_protocol.h"

#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

static int64_t now_ms(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) < 0) return -1;
    return (int64_t)ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
}

static int wait_ready(int fd, short events, int64_t deadline) {
    for (;;) {
        int64_t now = now_ms();
        if (now < 0) return 0;
        if (now >= deadline) {
            errno = ETIMEDOUT;
            return 0;
        }
        struct pollfd poll_fd = {.fd = fd, .events = events};
        int status = poll(&poll_fd, 1, (int)(deadline - now));
        if (status < 0 && errno == EINTR) continue;
        if (status < 0) return 0;
        if (status == 0) {
            errno = ETIMEDOUT;
            return 0;
        }
        if (poll_fd.revents & (POLLERR | POLLHUP | POLLNVAL)) {
            errno = EIO;
            return 0;
        }
        if (poll_fd.revents & events) return 1;
    }
}

int serial_output_open(const char *device, unsigned baud) {
    speed_t speed;
    switch (baud) {
        case 115200: speed = B115200; break;
        case 500000: speed = B500000; break;
        default: errno = EINVAL; return -1;
    }
    int fd = open(device, O_RDWR | O_NOCTTY | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) return -1;
    struct termios options;
    if (tcgetattr(fd, &options) < 0) goto fail;
    options.c_iflag = 0;
    options.c_oflag = 0;
    options.c_lflag = 0;
    options.c_cflag = CS8 | CLOCAL | CREAD;
    options.c_cc[VMIN] = 0;
    options.c_cc[VTIME] = 0;
    if (cfsetispeed(&options, speed) < 0 || cfsetospeed(&options, speed) < 0 ||
        tcsetattr(fd, TCSANOW, &options) < 0) goto fail;
    /* Allow an Arduino bootloader to finish after a serial-open reset. */
    struct timespec delay = {.tv_sec = 2, .tv_nsec = 0};
    while (nanosleep(&delay, &delay) < 0) {
        if (errno != EINTR) goto fail;
    }
    if (tcflush(fd, TCIOFLUSH) < 0) goto fail;
    return fd;
fail: {
        int saved = errno;
        close(fd);
        errno = saved;
        return -1;
    }
}

int serial_output_frame(int fd, const uint8_t *rgb, unsigned count) {
    if (!count || count > ALV_SERIAL_MAX_LEDS) {
        errno = EINVAL;
        return 0;
    }
    uint8_t data[ALV_SERIAL_HEADER_SIZE + 3 * ALV_SERIAL_MAX_LEDS + ALV_SERIAL_CRC_SIZE];
    memcpy(data, alv_serial_magic, ALV_SERIAL_MAGIC_SIZE);
    data[4] = (uint8_t)(count >> 8);
    data[5] = (uint8_t)count;
    size_t body_end = ALV_SERIAL_HEADER_SIZE + 3 * count;
    memcpy(data + ALV_SERIAL_HEADER_SIZE, rgb, 3 * count);
    uint16_t crc = 0xffff;
    for (size_t i = ALV_SERIAL_MAGIC_SIZE; i < body_end; ++i) crc = alv_crc16_update(crc, data[i]);
    data[body_end] = (uint8_t)(crc >> 8);
    data[body_end + 1] = (uint8_t)crc;
    size_t sent = 0, size = body_end + ALV_SERIAL_CRC_SIZE;
    int64_t start = now_ms();
    if (start < 0) return 0;
    int64_t deadline = start + 1000;
    while (sent < size) {
        if (!wait_ready(fd, POLLOUT, deadline)) return 0;
        ssize_t n = write(fd, data + sent, size - sent);
        if (n < 0 && (errno == EAGAIN || errno == EINTR)) continue;
        if (n <= 0) return 0;
        sent += (size_t)n;
    }
    /* The receiver replies only after NeoPixel.show() completes, avoiding
     * UART overruns on AVR boards while that function masks interrupts. */
    for (;;) {
        if (!wait_ready(fd, POLLIN, deadline)) return 0;
        uint8_t response;
        ssize_t n = read(fd, &response, 1);
        if (n < 0 && (errno == EAGAIN || errno == EINTR)) continue;
        if (n < 0) return 0;
        if (n == 0) continue;
        if (response == ALV_SERIAL_ACK) return 1;
        if (response == ALV_SERIAL_NAK) {
            errno = EPROTO;
            return 0;
        }
    }
}

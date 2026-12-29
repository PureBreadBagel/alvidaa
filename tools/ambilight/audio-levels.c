/* Reads the TV's mixed sound (43A5FE) and writes loudness per frequency band.
 * One record is BANDS bytes: 0 is -84 dB or quieter, 255 is full scale.
 * The sound itself stays in this process and is overwritten by the next block.
 * --file reads raw 48 kHz S16LE stereo instead, for tests on a PC. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <math.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

enum { RATE = 48000, WINDOW = 2048, HOP = 1024, BANDS = 16, BLOCK = 512 };

static volatile sig_atomic_t stopping;
static void stop(int n) { (void)n; stopping = 1; }

static float history[WINDOW], window[WINDOW], cosine[WINDOW / 2], sine[WINDOW / 2];
static int edge[BANDS + 1];

static void prepare(void) {
    for (int i = 0; i < WINDOW; ++i) window[i] = 0.5f - 0.5f * cosf(2 * (float)M_PI * i / WINDOW);
    for (int i = 0; i < WINDOW / 2; ++i) {
        cosine[i] = cosf(2 * (float)M_PI * i / WINDOW);
        sine[i] = -sinf(2 * (float)M_PI * i / WINDOW);
    }
    for (int b = 0; b <= BANDS; ++b) { /* 40 Hz to 14 kHz in equal musical steps */
        edge[b] = (int)lround(40 * pow(350, (double)b / BANDS) * WINDOW / RATE);
        if (b && edge[b] <= edge[b - 1]) edge[b] = edge[b - 1] + 1;
    }
}

static void analyse(uint8_t out[BANDS]) {
    static float re[WINDOW], im[WINDOW];
    for (unsigned i = 0, j = 0; i < WINDOW; ++i) {
        re[j] = history[i] * window[i];
        im[j] = 0;
        unsigned bit = WINDOW >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j |= bit;
    }
    for (int size = 2; size <= WINDOW; size *= 2)
        for (int start = 0; start < WINDOW; start += size)
            for (int k = 0; k < size / 2; ++k) {
                int a = start + k, b = a + size / 2, t = k * (WINDOW / size);
                float r = re[b] * cosine[t] - im[b] * sine[t], i = re[b] * sine[t] + im[b] * cosine[t];
                re[b] = re[a] - r; im[b] = im[a] - i;
                re[a] += r; im[a] += i;
            }
    for (int b = 0; b < BANDS; ++b) {
        double power = 0;
        for (int k = edge[b]; k < edge[b + 1]; ++k) power += re[k] * re[k] + im[k] * im[k];
        /* A full-scale sine under a Hann window has a power sum of 1.5 * (WINDOW/4)^2. */
        double db = 10 * log10(power / (1.5 * (WINDOW / 4.0) * (WINDOW / 4.0)) + 1e-12);
        double v = (db + 84) * 255 / 84;
        out[b] = v < 0 ? 0 : v > 255 ? 255 : (uint8_t)(v + 0.5);
    }
}

/* Returns -1 when the reader is gone. */
static int feed(const int16_t *pcm, unsigned frames, int out) {
    static unsigned fresh;
    for (unsigned i = 0; i < frames; ++i) {
        history[WINDOW - HOP + fresh] = (pcm[2 * i] + pcm[2 * i + 1]) / 65536.0f;
        if (++fresh < HOP) continue;
        uint8_t record[BANDS];
        analyse(record);
        memmove(history, history + HOP, (WINDOW - HOP) * sizeof *history);
        fresh = 0;
        if (write(out, record, BANDS) != BANDS) return -1;
    }
    return 0;
}

static int from_file(const char *path, int out) {
    int16_t pcm[2 * BLOCK];
    size_t n;
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); return 1; }
    while (!stopping && (n = fread(pcm, 4, BLOCK, f)) > 0 && !feed(pcm, (unsigned)n, out)) {}
    fclose(f);
    return 0;
}

/* The driver has two capture slots and frees one only on Close, not when the
 * process dies, so every way out of the loop below has to reach Close.
 * MI_ACAP_DeInit is left out on purpose: it tears down a pipe shared with
 * other modules, and Init reports 2 (already done) next time. */
static int from_tv(int out) {
    void *mi = dlopen("/vendor/lib/utopia/libmi.so", RTLD_NOW | RTLD_GLOBAL);
    if (!mi) { fprintf(stderr, "libmi: %s\n", dlerror()); return 1; }
    struct { void *data; uint32_t size; } in;
    struct { uint32_t size, reserved; uint64_t pts; } got;
    int (*init)(const void *) = (int (*)(const void *))dlsym(mi, "MI_ACAP_Init");
    int (*open_)(const void *, uint32_t *) = (int (*)(const void *, uint32_t *))dlsym(mi, "MI_ACAP_Open");
    int (*start)(uint32_t, const void *) = (int (*)(uint32_t, const void *))dlsym(mi, "MI_ACAP_Start");
    int (*read_)(uint32_t, const void *, void *) = (int (*)(uint32_t, const void *, void *))dlsym(mi, "MI_ACAP_Read");
    int (*stop_)(uint32_t) = (int (*)(uint32_t))dlsym(mi, "MI_ACAP_Stop");
    int (*close_)(uint32_t) = (int (*)(uint32_t))dlsym(mi, "MI_ACAP_Close");
    if (!init || !open_ || !start || !read_ || !stop_ || !close_) { fputs("audio capture missing\n", stderr); return 1; }

    const uint8_t zero[64] = {0};
    char name[32];
    snprintf(name, sizeof name, "alvidaa%d", (int)getpid()); /* names must be unique */
    /* Type 0 carried the full mix in the test on 2026-12-23; type 1 was about 35 dB lower, type 2 silent. */
    struct { const char *name; uint32_t type; } request = {name, 0};
    uint32_t handle = 0;
    int status = init(zero);
    if (status && status != 2) { fprintf(stderr, "audio init: %d\n", status); return 1; }
    if ((status = open_(&request, &handle))) { fprintf(stderr, "audio open: %d\n", status); return 1; }
    if ((status = start(handle, zero))) {
        fprintf(stderr, "audio start: %d\n", status);
    } else {
        static int16_t pcm[2 * BLOCK];
        int idle = 0;
        while (!stopping && idle < 250) { /* about one second without data */
            in.data = pcm; in.size = sizeof pcm;
            memset(&got, 0, sizeof got);
            if (read_(handle, &in, &got) || !got.size || got.size > sizeof pcm) {
                ++idle;
                usleep(4000);
                continue;
            }
            idle = 0;
            if (feed(pcm, got.size / 4, out)) break;
        }
        if (idle) { fputs("audio stopped arriving\n", stderr); status = 1; }
        stop_(handle);
    }
    close_(handle);
    return status != 0;
}

int main(int argc, char **argv) {
    struct sigaction action = {.sa_handler = stop};
    sigaction(SIGINT, &action, NULL);
    sigaction(SIGTERM, &action, NULL);
    sigaction(SIGHUP, &action, NULL);
    signal(SIGPIPE, SIG_IGN);
    int out = dup(STDOUT_FILENO); /* the vendor library prints to stdout */
    if (out < 0 || dup2(STDERR_FILENO, STDOUT_FILENO) < 0) return 1;
    prepare();
    if (argc == 3 && !strcmp(argv[1], "--file")) return from_file(argv[2], out);
    if (argc == 1) return from_tv(out);
    fprintf(stderr, "usage: %s [--file 48k-stereo-s16le.raw]\n", argv[0]);
    return 2;
}

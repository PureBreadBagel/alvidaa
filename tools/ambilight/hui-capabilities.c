/* Model-specific vendor capture probe and RGB24 stream. */
#define _POSIX_C_SOURCE 200809L
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>
#include <errno.h>
#include <signal.h>
#include <inttypes.h>

static volatile sig_atomic_t stopping;

static void stop_capture(int signal_number) {
    (void)signal_number;
    stopping = 1;
}

int main(int argc, char **argv) {
    int stream = argc == 3 && strcmp(argv[1], "--stream") == 0;
    int capture = stream || (argc == 2 && strcmp(argv[1], "--one-frame") == 0);
    int attach = capture || (argc == 2 && strcmp(argv[1], "--attach-display") == 0);
    if ((!stream && argc > 2) || (argc == 2 && !attach && strcmp(argv[1], "--available") != 0)) {
        fprintf(stderr, "usage: %s [--available|--attach-display|--one-frame|--stream FRAMES]\n", argv[0]);
        return 2;
    }
    unsigned frames = 1;
    FILE *output = NULL;
    if (stream) {
        char *end;
        unsigned long parsed = strtoul(argv[2], &end, 10);
        if (!*argv[2] || *end || parsed > 12000) return 2;
        frames = (unsigned)parsed;
        signal(SIGINT, stop_capture);
        signal(SIGTERM, stop_capture);
        int wire = dup(STDOUT_FILENO);
        if (wire < 0 || dup2(STDERR_FILENO, STDOUT_FILENO) < 0) return 1;
        output = fdopen(wire, "wb");
        if (!output) return 1;
    }
    void *mi = dlopen("/vendor/lib/utopia/libmi.so", RTLD_LAZY | RTLD_GLOBAL);
    if (!mi) {
        fprintf(stderr, "libmi: %s\n", dlerror());
        return 1;
    }
    void *hui = dlopen("/usr/local/lib/libHui.so", RTLD_LAZY | RTLD_GLOBAL);
    if (!hui) {
        fprintf(stderr, "libHui: %s\n", dlerror());
        dlclose(mi);
        return 1;
    }
    typedef int (*CapabilityGetter)(uint32_t *);
    CapabilityGetter capability = (CapabilityGetter)dlsym(hui, "HUI_ScreenCaptureGetCapability");
    if (!capability) {
        fprintf(stderr, "capability getter: %s\n", dlerror());
        dlclose(hui);
        dlclose(mi);
        return 1;
    }
    uint32_t words[2] = {0, 0};
    int status = capability(words);
    printf("capability_status=%d words=0x%08x,0x%08x\n", status, words[0], words[1]);
    if (!status && attach) {
        /* On the fingerprinted driver, NULL waits for the existing display
         * initialization and returns MI_ERR_ALREADY_INIT (2). The userspace
         * wrapper opens its own descriptor and treats that result as success.
         * Never call MI_DISP_DeInit on this borrowed global display; process
         * exit closes the descriptor (the kernel release frees private events).
         */
        typedef int (*DisplayInit)(const void *);
        DisplayInit handle_init = (DisplayInit)dlsym(mi, "mi_hm_Init");
        uint32_t handle_config = 0;
        status = handle_init ? handle_init(&handle_config) : 1;
        printf("handle_init_status=%d\n", status);
        DisplayInit display_init = (DisplayInit)dlsym(mi, "MI_DISP_Init");
        if (!status) status = display_init ? display_init(NULL) : 1;
        printf("display_attach_status=%d\n", status);
    }
    typedef int (*Availability)(unsigned);
    Availability available = (Availability)dlsym(hui, "HUI_ScreenCaptureAvaliable");
    if (!status && argc >= 2) {
        /* The capability is a mask of capture types, not a frame rate.
         * 16 is the vendor VIDEO_OSD (composed picture) capture type. */
        if (!available || !(words[0] & 16)) {
            fprintf(stderr, "composed capture unavailable\n");
            status = 1;
        } else {
            status = available(16);
            printf("availability_status=%d\n", status);
        }
    }
    if (!status && capture) {
        /* Match the four-word ARM request; reserve the stock maximum size. */
        struct { void *pixels; uint32_t reserved, width, height; } request = {
            calloc(1, 8 * 1024 * 1024 + 4096), 0, 160, 90
        };
        typedef int (*Capture)(unsigned, void *);
        Capture get_frame = (Capture)dlsym(hui, "HUI_ScreenCapture");
        if (!request.pixels || !get_frame) {
            status = 1;
        } else {
            struct timespec begin, finish;
            clock_gettime(CLOCK_MONOTONIC, &begin);
            uint64_t sent = 0;
            double total_ms = 0;
            for (uint64_t frame = 0; !stopping && (!frames || frame < frames); ++frame) {
                struct timespec start, end;
                clock_gettime(CLOCK_MONOTONIC, &start);
                if (frame && (status = available(16)) != 0) {
                    fprintf(stderr, "availability_status=%d\n", status);
                    break;
                }
                request.width = 160;
                request.height = 90;
                memset(request.pixels, 0, 160 * 90 * 4);
                status = get_frame(16, &request);
                clock_gettime(CLOCK_MONOTONIC, &end);
                double elapsed = (end.tv_sec - start.tv_sec) * 1000.0 + (end.tv_nsec - start.tv_nsec) / 1e6;
                total_ms += elapsed;
                if (!stream || status)
                    printf("capture_status=%d dimensions=%ux%u elapsed_ms=%.2f\n", status, request.width, request.height, elapsed);
                if (stream && status && sent) {
                    /* A failed capture stays failed in this process, but a new process
                     * works at once. Exit code 3 asks the supervisor for one. */
                    status = 3;
                    break;
                }
                if (status || request.width != 160 || request.height != 90) {
                    status = 1;
                    break;
                }
                const unsigned char *pixels = request.pixels;
                unsigned char rgb[160 * 90 * 3];
                unsigned alpha = 0;
                for (unsigned i = 0; i < 160 * 90; ++i) {
                    /* Stock PNG generator converts BGRA to RGBA in this order. */
                    rgb[3*i] = pixels[4*i+2];
                    rgb[3*i+1] = pixels[4*i+1];
                    rgb[3*i+2] = pixels[4*i];
                    alpha += pixels[4*i+3] != 0;
                }
                if (!alpha) {
                    fprintf(stderr, "capture returned no valid alpha samples\n");
                    status = 1;
                    break;
                }
                if (stream && (fwrite(rgb, 1, sizeof(rgb), output) != sizeof(rgb) || fflush(output))) {
                    status = 1;
                    break;
                }
                ++sent;
                if (!stream) {
                    printf("valid_alpha_samples=%u\n", alpha);
                    break;
                }
                /* 20 FPS maximum, including capture time; no catch-up bursts. */
                start.tv_nsec += 50000000;
                if (start.tv_nsec >= 1000000000) {
                    start.tv_nsec -= 1000000000;
                    ++start.tv_sec;
                }
                while (!stopping && clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &start, NULL) == EINTR) {}
            }
            clock_gettime(CLOCK_MONOTONIC, &finish);
            double seconds = finish.tv_sec - begin.tv_sec + (finish.tv_nsec - begin.tv_nsec) / 1e9;
            if (sent) printf("frames=%" PRIu64 " average_capture_ms=%.2f fps=%.2f\n", sent, total_ms / sent, sent / seconds);
        }
        free(request.pixels);
    }
    if (output) fclose(output);
    dlclose(hui);
    dlclose(mi);
    return status == 3 ? 3 : status != 0;
}

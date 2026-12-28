// A PulseAudio for tests: khorne finds it with KHORNE_PULSE. What the microphone hears is read from the file
// KHORNE_ROBOT_MIC, which may still grow, and what would be heard goes into KHORNE_ROBOT_SPEAKER. It takes as long as it
// would, KHORNE_ROBOT_PACE times as fast. Compiled by tools/robot.py.
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

typedef struct { int fd, record; uint32_t rate; struct timespec due; } pa_simple;
struct spec { int format; uint32_t rate; uint8_t channels; };

static double pace(void) {
    const char *p = getenv("KHORNE_ROBOT_PACE");
    return p ? atof(p) : 1.0;
}

static void wait_for(pa_simple *s, size_t bytes) {
    long ns = (long)((double)bytes / 2.0 / s->rate / pace() * 1e9);
    s->due.tv_nsec += ns % 1000000000L;
    s->due.tv_sec += ns / 1000000000L + s->due.tv_nsec / 1000000000L;
    s->due.tv_nsec %= 1000000000L;
    clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &s->due, NULL);
}

pa_simple *pa_simple_new(const char *server, const char *name, int dir, const char *dev, const char *stream, const struct spec *spec, const void *map, const void *attr, int *error) {
    (void)server; (void)name; (void)dev; (void)stream; (void)map; (void)attr;
    const char *path = getenv(dir == 2 ? "KHORNE_ROBOT_MIC" : "KHORNE_ROBOT_SPEAKER");
    int fd = path ? open(path, dir == 2 ? O_RDONLY : O_WRONLY | O_CREAT | O_APPEND, 0600) : -1;
    if (fd < 0) { if (error) *error = 5; return NULL; }
    pa_simple *s = calloc(1, sizeof(*s));
    s->fd = fd;
    s->record = dir == 2;
    s->rate = spec->rate;
    // What was said before nobody has heard.
    if (s->record) (void)lseek(fd, 0, SEEK_END);
    clock_gettime(CLOCK_MONOTONIC, &s->due);
    return s;
}

int pa_simple_read(pa_simple *s, void *data, size_t bytes, int *error) {
    (void)error;
    wait_for(s, bytes);
    size_t got = 0;
    while (got < bytes) {
        ssize_t n = read(s->fd, (char *)data + got, bytes - got);
        if (n <= 0) break;
        got += (size_t)n;
    }
    // A room is never quite silent.
    for (size_t i = got / 2; i < bytes / 2; i++) ((int16_t *)data)[i] = (int16_t)(rand() % 7 - 3);
    return 0;
}

int pa_simple_write(pa_simple *s, const void *data, size_t bytes, int *error) {
    (void)error;
    if (write(s->fd, data, bytes) < 0) return -1;
    wait_for(s, bytes);
    return 0;
}

int pa_simple_drain(pa_simple *s, int *error) { (void)s; (void)error; return 0; }
int pa_simple_flush(pa_simple *s, int *error) { (void)s; (void)error; return 0; }
uint64_t pa_simple_get_latency(pa_simple *s, int *error) { (void)s; (void)error; return 0; }
void pa_simple_free(pa_simple *s) { close(s->fd); free(s); }
const char *pa_strerror(int error) { return error == 5 ? "No such entity" : "Made up"; }

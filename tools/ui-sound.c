// What khorne adds to Blood's `ui` so that it can hear and speak: the microphone and the loudspeaker of whoever uses it.
// PulseAudio's library is asked for them, to which PipeWire answers as well. It is looked for when it is needed and not
// before, so khorne is built and runs where there is none. Nothing here waits: each of the two has a thread of its own, and
// one of khorne's tasks looks in on it. tools/vendor-ui.sh puts this beside the toolkit's own files.
#include <dlfcn.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// pulse/simple.h, as far as it is needed. It has not changed since 2007.
typedef struct pa_simple pa_simple;
struct pulse_spec { int format; uint32_t rate; uint8_t channels; };
struct pulse_attr { uint32_t maxlength, tlength, prebuf, minreq, fragsize; };
enum { S16LE = 3, PLAY = 1, RECORD = 2 };

static struct {
    pa_simple *(*open)(const char *, const char *, int, const char *, const char *, const struct pulse_spec *, const void *, const struct pulse_attr *, int *);
    int (*read)(pa_simple *, void *, size_t, int *);
    int (*write)(pa_simple *, const void *, size_t, int *);
    int (*drain)(pa_simple *, int *);
    int (*flush)(pa_simple *, int *);
    uint64_t (*latency)(pa_simple *, int *);
    void (*close)(pa_simple *);
    const char *(*why)(int);
} pulse;

enum { NONE = 0, OPENING = 1, OPEN = 2, BROKEN = 3 };

// One use of one of them, from when it is opened until its thread is done with it.
struct sound {
    pthread_mutex_t lock;
    pthread_cond_t more;
    int which;
    uint32_t rate;
    // What was heard and not taken yet, or is still to be played.
    unsigned char *bytes;
    size_t room, from, len;
    // How much of what was handed on has not reached the loudspeaker yet.
    uint64_t late;
    int state, stop, last;
    char why[200];
};

// The microphone and the loudspeaker as they are used now.
static struct sound *now[2];
static pthread_mutex_t door = PTHREAD_MUTEX_INITIALIZER;

static const char *find_pulse(void) {
    static void *lib;
    if (lib) return NULL;
    const char *other = getenv("KHORNE_PULSE");
    void *l = dlopen(other && *other ? other : "libpulse-simple.so.0", RTLD_NOW | RTLD_LOCAL);
    if (!l) return "There is no PulseAudio here, nor PipeWire in its place";
#define FIND(name, symbol) if (!(*(void **)&pulse.name = dlsym(l, symbol))) return "The library of PulseAudio is not one khorne knows"
    FIND(open, "pa_simple_new");
    FIND(read, "pa_simple_read");
    FIND(write, "pa_simple_write");
    FIND(drain, "pa_simple_drain");
    FIND(flush, "pa_simple_flush");
    FIND(latency, "pa_simple_get_latency");
    FIND(close, "pa_simple_free");
    *(void **)&pulse.why = dlsym(l, "pa_strerror");
    lib = l;
    return NULL;
}

static void say(struct sound *s, int state, const char *why, int error) {
    pthread_mutex_lock(&s->lock);
    s->state = state;
    if (why) snprintf(s->why, sizeof(s->why), "%s", why);
    else if (error) snprintf(s->why, sizeof(s->why), "%s", pulse.why ? pulse.why(error) : "It does not work");
    pthread_mutex_unlock(&s->lock);
}

// Room for `n` more bytes. What was taken from the front is closed up first.
static int make_room(struct sound *s, size_t n) {
    if (s->from > 0 && s->from + s->len + n > s->room) {
        memmove(s->bytes, s->bytes + s->from, s->len);
        s->from = 0;
    }
    if (s->from + s->len + n <= s->room) return 1;
    size_t room = s->room ? s->room : 65536u;
    while (room < s->len + n) room *= 2u;
    unsigned char *b = realloc(s->bytes, room);
    if (!b) return 0;
    s->bytes = b;
    s->room = room;
    return 1;
}

static void hear(struct sound *s, pa_simple *d, unsigned char *b, size_t step) {
    int wrong = 0;
    // What nobody takes for this long is forgotten.
    const size_t most = (size_t)s->rate * 2u * 30u;
    for (;;) {
        if (pulse.read(d, b, step, &wrong) < 0) { say(s, BROKEN, NULL, wrong); return; }
        pthread_mutex_lock(&s->lock);
        const int stop = s->stop;
        if (!stop && make_room(s, step)) {
            memcpy(s->bytes + s->from + s->len, b, step);
            s->len += step;
            if (s->len > most) { s->from += s->len - most; s->len = most; }
        }
        pthread_mutex_unlock(&s->lock);
        if (stop) return;
    }
}

static void speak(struct sound *s, pa_simple *d, unsigned char *b, size_t step) {
    int wrong = 0;
    for (;;) {
        pthread_mutex_lock(&s->lock);
        while (!s->stop && !s->last && s->len == 0) pthread_cond_wait(&s->more, &s->lock);
        const int stop = s->stop;
        const size_t n = s->len < step ? s->len : step;
        if (n > 0) memcpy(b, s->bytes + s->from, n);
        s->from += n;
        s->len -= n;
        // It counts as not played yet until it is known how late it is.
        s->late += n;
        pthread_mutex_unlock(&s->lock);
        if (stop) { (void)pulse.flush(d, &wrong); return; }
        if (n == 0) break;
        if (pulse.write(d, b, n, &wrong) < 0) { say(s, BROKEN, NULL, wrong); return; }
        const uint64_t late = pulse.latency(d, &wrong) * s->rate / 1000000u * 2u;
        pthread_mutex_lock(&s->lock);
        s->late = late;
        pthread_mutex_unlock(&s->lock);
    }
    (void)pulse.drain(d, &wrong);
    pthread_mutex_lock(&s->lock);
    s->late = 0;
    pthread_mutex_unlock(&s->lock);
}

static void drop(struct sound *s) {
    pthread_mutex_destroy(&s->lock);
    pthread_cond_destroy(&s->more);
    free(s->bytes);
    free(s);
}

static void *work(void *p) {
    struct sound *s = p;
    pthread_mutex_lock(&door);
    const char *lacks = find_pulse();
    pthread_mutex_unlock(&door);
    if (lacks) say(s, BROKEN, lacks, 0);
    else {
        int wrong = 0;
        const struct pulse_spec spec = { S16LE, s->rate, 1u };
        // A fiftieth of a second at a time; of what is played a fifth of a second is under way.
        const size_t step = (size_t)s->rate / 50u * 2u;
        const uint32_t any = UINT32_MAX;
        const struct pulse_attr attr = { any, (uint32_t)step * 10u, any, any, (uint32_t)step };
        pa_simple *d = pulse.open(NULL, "khorne", s->which == 0 ? RECORD : PLAY, NULL, s->which == 0 ? "Listening" : "Reading aloud", &spec, NULL, &attr, &wrong);
        unsigned char *b = malloc(step);
        if (!d || !b) say(s, BROKEN, NULL, wrong);
        else {
            say(s, OPEN, NULL, 0);
            if (s->which == 0) hear(s, d, b, step); else speak(s, d, b, step);
        }
        if (d) pulse.close(d);
        free(b);
    }
    // Whoever has opened it may still want to know how it went. The one who is second puts it away.
    pthread_mutex_lock(&s->lock);
    const int gone = s->stop;
    s->stop = 2;
    pthread_mutex_unlock(&s->lock);
    if (gone) drop(s);
    return NULL;
}

// Lets go of one of them. What is still to be played is not.
uint64_t blood_ui_sound_close(uint64_t which) {
    pthread_mutex_lock(&door);
    struct sound *s = which < 2u ? now[which] : NULL;
    if (s) now[which] = NULL;
    pthread_mutex_unlock(&door);
    if (!s) return 0;
    pthread_mutex_lock(&s->lock);
    const int done = s->stop == 2;
    if (!done) s->stop = 1;
    pthread_cond_signal(&s->more);
    pthread_mutex_unlock(&s->lock);
    if (done) drop(s);
    return 1;
}

// Opens the microphone (0) or the loudspeaker (1), for one channel of `rate` samples a second, 16 bit each.
uint64_t blood_ui_sound_open(uint64_t which, uint64_t rate) {
    if (which > 1u || rate < 8000u || rate > 192000u) return 0;
    (void)blood_ui_sound_close(which);
    struct sound *s = calloc(1, sizeof(*s));
    if (!s) return 0;
    pthread_mutex_init(&s->lock, NULL);
    pthread_cond_init(&s->more, NULL);
    s->which = (int)which;
    s->rate = (uint32_t)rate;
    s->state = OPENING;
    pthread_t t;
    pthread_attr_t a;
    pthread_attr_init(&a);
    pthread_attr_setdetachstate(&a, PTHREAD_CREATE_DETACHED);
    const int wrong = pthread_create(&t, &a, work, s);
    pthread_attr_destroy(&a);
    if (wrong) { drop(s); return 0; }
    pthread_mutex_lock(&door);
    now[which] = s;
    pthread_mutex_unlock(&door);
    return 1;
}

// How it is: 0 not in use, 1 being opened, 2 at work, 3 broken.
uint64_t blood_ui_sound_state(uint64_t which) {
    pthread_mutex_lock(&door);
    struct sound *s = which < 2u ? now[which] : NULL;
    uint64_t state = NONE;
    if (s) {
        pthread_mutex_lock(&s->lock);
        state = (uint64_t)s->state;
        pthread_mutex_unlock(&s->lock);
    }
    pthread_mutex_unlock(&door);
    return state;
}

// Why it is broken. Answers how long that is.
uint64_t blood_ui_sound_why(uint64_t which, uint8_t *out, uint64_t cap) {
    uint64_t n = 0;
    pthread_mutex_lock(&door);
    struct sound *s = which < 2u ? now[which] : NULL;
    if (s) {
        pthread_mutex_lock(&s->lock);
        n = strlen(s->why);
        if (n > cap) n = cap;
        memcpy(out, s->why, n);
        pthread_mutex_unlock(&s->lock);
    }
    pthread_mutex_unlock(&door);
    return n;
}

// Takes what was heard since the last time, as much as there is room for. Answers how much that is.
uint64_t blood_ui_sound_take(uint8_t *out, uint64_t cap) {
    uint64_t n = 0;
    pthread_mutex_lock(&door);
    struct sound *s = now[0];
    if (s) {
        pthread_mutex_lock(&s->lock);
        n = s->len < cap ? s->len : cap;
        n -= n % 2u;
        if (n > 0) memcpy(out, s->bytes + s->from, n);
        s->from += n;
        s->len -= n;
        pthread_mutex_unlock(&s->lock);
    }
    pthread_mutex_unlock(&door);
    return n;
}

// Has something played after what is played already; with `last` nothing comes after it. Answers how much is still to be heard.
uint64_t blood_ui_sound_give(const uint8_t *in, uint64_t len, uint64_t last) {
    uint64_t left = 0;
    pthread_mutex_lock(&door);
    struct sound *s = now[1];
    if (s) {
        pthread_mutex_lock(&s->lock);
        if (len > 0 && s->state != BROKEN && make_room(s, len)) {
            memcpy(s->bytes + s->from + s->len, in, len);
            s->len += len;
        }
        if (last) s->last = 1;
        left = s->state == BROKEN ? 0 : s->len + s->late;
        pthread_cond_signal(&s->more);
        pthread_mutex_unlock(&s->lock);
    }
    pthread_mutex_unlock(&door);
    return left;
}

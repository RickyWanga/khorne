// What khorne adds to the way Blood's `ui` draws text on Linux: a font for every character some font on this
// computer has, and emoji in their colors. tools/vendor-ui.sh puts it beside the toolkit's own files.
#include "ui_linux.h"
#include <math.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <fontconfig/fontconfig.h>
#include <ft2build.h>
#include FT_FREETYPE_H
#include <hb.h>
#include <hb-ft.h>

#define MOST_FACES 12u
#define PATH_BYTES 1024u

static bool answer(FcPattern *m, char *path, size_t cap, int *index) {
    FcChar8 *file = NULL;
    if (!m || FcPatternGetString(m, FC_FILE, 0, &file) != FcResultMatch || !file) return false;
    if (FcPatternGetInteger(m, FC_INDEX, 0, index) != FcResultMatch) *index = 0;
    snprintf(path, cap, "%s", (const char *)file);
    return true;
}

// The font file for a character that the toolkit's own two fonts lack. Files named once are asked first, as
// looking into one is far quicker than asking Fontconfig. Drawing and measuring share it: they must agree.
bool ui_linux_face_for(uint32_t cp, char *path, size_t cap, int *index) {
    static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
    static FT_Library ft;
    static struct { char path[PATH_BYTES]; int index; FT_Face face; } known[MOST_FACES];
    static uint32_t n, nowhere[256];
    bool ok = false;
    pthread_mutex_lock(&mu);
    if (!ft && (!FcInit() || FT_Init_FreeType(&ft) != 0)) ft = NULL;
    for (uint32_t i = 0; ft && !ok && i < n; i++) {
        if (FT_Get_Char_Index(known[i].face, cp) == 0) continue;
        snprintf(path, cap, "%s", known[i].path);
        *index = known[i].index;
        ok = true;
    }
    uint32_t *none = &nowhere[(cp * 2654435761u) >> 24];
    if (ft && !ok && *none != cp && n < MOST_FACES) {
        FcPattern *want = FcPatternCreate();
        FcCharSet *set = FcCharSetCreate();
        if (want && set) {
            FcCharSetAddChar(set, cp);
            FcPatternAddString(want, FC_FAMILY, (const FcChar8 *)"sans-serif");
            FcPatternAddCharSet(want, FC_CHARSET, set);
            FcPatternAddBool(want, FC_SCALABLE, FcTrue);
            FcPatternAddBool(want, FC_COLOR, FcFalse);
            FcConfigSubstitute(NULL, want, FcMatchPattern);
            FcDefaultSubstitute(want);
            FcResult res = FcResultNoMatch;
            FcPattern *m = FcFontMatch(NULL, want, &res);
            FcCharSet *has = NULL;
            // It answers something even when no font has the character.
            if (m && FcPatternGetCharSet(m, FC_CHARSET, 0, &has) == FcResultMatch && FcCharSetHasChar(has, cp) &&
                answer(m, known[n].path, PATH_BYTES, &known[n].index) &&
                FT_New_Face(ft, known[n].path, known[n].index, &known[n].face) == 0) {
                snprintf(path, cap, "%s", known[n].path);
                *index = known[n].index;
                n++;
                ok = true;
            }
            if (m) FcPatternDestroy(m);
        }
        if (set) FcCharSetDestroy(set);
        if (want) FcPatternDestroy(want);
        if (!ok) *none = cp;
    }
    pthread_mutex_unlock(&mu);
    return ok;
}

// Draws one emoji, of however many characters, in its colors into 'out': 'px' by 'px' pixels of straight
// RGBA. Answers 1, or 0 when no font here has it.
uint64_t blood_ui_emoji(const uint8_t *text, uint64_t len, uint64_t px, uint8_t *out, uint64_t cap) {
    static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
    static FT_Library ft;
    static FT_Face face;
    static hb_font_t *hb;
    static bool tried;
    if (!text || len == 0 || len > 256 || !out || px < 4 || px > 256 || cap < px * px * 4u) return 0;
    uint64_t done = 0;
    pthread_mutex_lock(&mu);
    if (!tried) {
        tried = true;
        char path[PATH_BYTES];
        int index = 0;
        FcPattern *want = FcInit() ? FcNameParse((const FcChar8 *)"emoji:color=true") : NULL;
        FcResult res = FcResultNoMatch;
        if (want) {
            FcConfigSubstitute(NULL, want, FcMatchPattern);
            FcDefaultSubstitute(want);
        }
        FcPattern *m = want ? FcFontMatch(NULL, want, &res) : NULL;
        if (answer(m, path, sizeof(path), &index) && FT_Init_FreeType(&ft) == 0 && FT_New_Face(ft, path, index, &face) == 0) {
            int best = 0;
            for (int i = 1; i < face->num_fixed_sizes; i++) if (face->available_sizes[i].height > face->available_sizes[best].height) best = i;
            if (face->num_fixed_sizes > 0) FT_Select_Size(face, best); else FT_Set_Pixel_Sizes(face, 0, 128);
            hb = hb_ft_font_create_referenced(face);
        }
        if (m) FcPatternDestroy(m);
        if (want) FcPatternDestroy(want);
    }
    hb_buffer_t *buf = hb ? hb_buffer_create() : NULL;
    if (buf) {
        hb_buffer_add_utf8(buf, (const char *)text, (int)len, 0, (int)len);
        hb_buffer_guess_segment_properties(buf);
        hb_shape(hb, buf, NULL, 0);
        unsigned int n = 0;
        const hb_glyph_info_t *info = hb_buffer_get_glyph_infos(buf, &n);
        FT_UInt gid = 0;
        for (unsigned int i = 0; i < n && gid == 0; i++) gid = info[i].codepoint;
        if (gid && FT_Load_Glyph(face, gid, FT_LOAD_DEFAULT | FT_LOAD_COLOR) == 0 && FT_Render_Glyph(face->glyph, FT_RENDER_MODE_NORMAL) == 0) {
            const FT_Bitmap *bm = &face->glyph->bitmap;
            if (bm->pixel_mode == FT_PIXEL_MODE_BGRA && bm->width > 0 && bm->rows > 0 && bm->pitch > 0) {
                // It is fitted into the square, each pixel being the mean of those it covers.
                float side = (float)(bm->width > bm->rows ? bm->width : bm->rows), step = side / (float)px;
                float ox = (side - (float)bm->width) * 0.5f, oy = (side - (float)bm->rows) * 0.5f;
                for (uint64_t y = 0; y < px; y++) for (uint64_t x = 0; x < px; x++) {
                    int x0 = (int)floorf((float)x * step - ox), x1 = (int)ceilf((float)(x + 1u) * step - ox);
                    int y0 = (int)floorf((float)y * step - oy), y1 = (int)ceilf((float)(y + 1u) * step - oy);
                    uint32_t b = 0, g = 0, r = 0, a = 0, k = 0;
                    for (int yy = y0; yy < y1; yy++) for (int xx = x0; xx < x1; xx++) {
                        k++;
                        if (xx < 0 || yy < 0 || xx >= (int)bm->width || yy >= (int)bm->rows) continue;
                        const uint8_t *p = bm->buffer + (size_t)yy * (size_t)bm->pitch + (size_t)xx * 4u;
                        b += p[0]; g += p[1]; r += p[2]; a += p[3];
                    }
                    uint8_t *o = out + (y * px + x) * 4u;
                    memset(o, 0, 4);
                    if (a == 0 || k == 0) continue;
                    // FreeType's colors are multiplied by their alpha.
                    uint32_t c[3] = { r * 255u / a, g * 255u / a, b * 255u / a };
                    for (int i = 0; i < 3; i++) o[i] = (uint8_t)(c[i] > 255u ? 255u : c[i]);
                    o[3] = (uint8_t)(a / k);
                }
                done = 1;
            }
        }
        hb_buffer_destroy(buf);
    }
    pthread_mutex_unlock(&mu);
    return done;
}

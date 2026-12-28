// What khorne adds to the way Blood's `ui` draws text on Linux: its own fonts, which are in the program, a font
// for every character some font on this computer has, emoji in their colors, and names large enough for a
// poster. tools/vendor-ui.sh puts it beside the toolkit's own files, with a list of what is in assets/.
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "ui_linux.h"
#include <math.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <fontconfig/fontconfig.h>
#include <ft2build.h>
#include FT_FREETYPE_H
#include <hb.h>
#include <hb-ft.h>

// `khorne_assets`: name, bytes and size of each file of assets/fonts and assets/champions.
#include "khorne_assets.h"

#define MOST_FACES 12u
#define PATH_BYTES 1024u

// What khorne was begun with stays with khorne. An AppImage is there for as long as anybody holds on to it, and what is
// begun from in here, such as Hermes, may go on for days.
__attribute__((constructor)) static void keep_to_itself(void) { (void)close_range(3u, ~0u, CLOSE_RANGE_CLOEXEC); }

static const struct khorne_asset *asset(const char *name, size_t len) {
    for (size_t i = 0; i < sizeof(khorne_assets) / sizeof(khorne_assets[0]); i++) {
        if (strlen(khorne_assets[i].name) == len && memcmp(khorne_assets[i].name, name, len) == 0) return &khorne_assets[i];
    }
    return NULL;
}

// Copies the file 'name' that is in the program into 'out', when it is big enough. Answers how big the file
// is; 0 when there is none.
uint64_t blood_ui_asset(const uint8_t *name, uint64_t len, uint8_t *out, uint64_t cap) {
    const struct khorne_asset *a = asset((const char *)name, (size_t)len);
    if (!a) return 0;
    if (out && cap >= a->size) memcpy(out, a->at, a->size);
    return a->size;
}

// FT_New_Face, for which "khorne:/league.ttf" is a font in the program.
FT_Error ui_linux_open_face(FT_Library ft, const char *path, FT_Long index, FT_Face *face) {
    static const char own[] = "khorne:/";
    if (strncmp(path, own, sizeof(own) - 1u) != 0) return FT_New_Face(ft, path, index, face);
    const struct khorne_asset *a = asset(path + sizeof(own) - 1u, strlen(path) - sizeof(own) + 1u);
    return a ? FT_New_Memory_Face(ft, a->at, (FT_Long)a->size, index, face) : FT_Err_Cannot_Open_Resource;
}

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

// Draws a word in the font for headlines into 'out', white on nothing, capitals 'cap_px' pixels high and cut
// close on all sides. Answers its width << 32 | height, also when 'cap' bytes are too few for it: ask first,
// then draw. A character the font lacks comes from another one of the same height.
uint64_t blood_ui_letters(const uint8_t *text, uint64_t len, uint64_t cap_px, uint8_t *out, uint64_t cap) {
    static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
    static FT_Library ft;
    static FT_Face own;
    if (!text || len == 0 || len > 256 || cap_px < 8 || cap_px > 1024) return 0;
    uint64_t answer_size = 0;
    pthread_mutex_lock(&mu);
    if (!ft && FT_Init_FreeType(&ft) != 0) ft = NULL;
    if (ft && !own && ui_linux_open_face(ft, "khorne:/league.ttf", 0, &own) != 0) own = NULL;
    hb_buffer_t *buf = own ? hb_buffer_create() : NULL;
    if (buf) {
        // Two rounds: the first finds out how large it is.
        FT_Set_Pixel_Sizes(own, 0, 1000);
        FT_Load_Char(own, 'H', FT_LOAD_DEFAULT | FT_LOAD_NO_HINTING);
        double high = (double)own->glyph->metrics.horiBearingY / 64.0;
        FT_Set_Char_Size(own, 0, (FT_F26Dot6)(1000.0 * (double)cap_px / (high > 0 ? high : 700.0) * 64.0), 72, 72);
        hb_font_t *hb = hb_ft_font_create_referenced(own);
        hb_buffer_add_utf8(buf, (const char *)text, (int)len, 0, (int)len);
        hb_buffer_guess_segment_properties(buf);
        hb_shape(hb, buf, NULL, 0);
        unsigned int n = 0;
        const hb_glyph_info_t *info = hb_buffer_get_glyph_infos(buf, &n);
        const hb_glyph_position_t *pos = hb_buffer_get_glyph_positions(buf, NULL);
        int x0 = 1 << 24, y0 = 1 << 24, x1 = -(1 << 24), y1 = -(1 << 24);
        for (int round = 0; round < 2; round++) {
            int w = x1 - x0, h = y1 - y0;
            if (round == 1) {
                if (w <= 0 || h <= 0 || w > 16384 || h > 4096) break;
                answer_size = ((uint64_t)w << 32) | (uint64_t)h;
                if (!out || cap < (uint64_t)w * (uint64_t)h * 4u) break;
                for (uint64_t i = 0; i < (uint64_t)w * (uint64_t)h; i++) { memset(out + i * 4u, 255, 3); out[i * 4u + 3u] = 0; }
            }
            double pen = 0;
            for (unsigned int i = 0; i < n; i++) {
                FT_Face face = own, other = NULL;
                FT_UInt gid = info[i].codepoint;
                double step = (double)pos[i].x_advance / 64.0;
                if (gid == 0) {
                    char path[PATH_BYTES];
                    int index = 0;
                    hb_codepoint_t cp = 0;
                    const uint8_t *c = text + info[i].cluster;
                    cp = c[0] < 0x80 ? c[0] : c[0] < 0xe0 ? (c[0] & 31u) << 6 | (c[1] & 63u) : c[0] < 0xf0 ? (c[0] & 15u) << 12 | (c[1] & 63u) << 6 | (c[2] & 63u) : (c[0] & 7u) << 18 | (c[1] & 63u) << 12 | (c[2] & 63u) << 6 | (c[3] & 63u);
                    if (!ui_linux_face_for(cp, path, sizeof(path), &index) || FT_New_Face(ft, path, index, &other) != 0) continue;
                    FT_Set_Pixel_Sizes(other, 0, (FT_UInt)((double)cap_px * 1.38));
                    face = other;
                    gid = FT_Get_Char_Index(face, cp);
                }
                if (FT_Load_Glyph(face, gid, FT_LOAD_DEFAULT | FT_LOAD_NO_HINTING) == 0 && FT_Render_Glyph(face->glyph, FT_RENDER_MODE_NORMAL) == 0) {
                    const FT_Bitmap *bm = &face->glyph->bitmap;
                    int left = (int)floor(pen + (double)pos[i].x_offset / 64.0) + face->glyph->bitmap_left, top = -face->glyph->bitmap_top;
                    if (other) step = (double)face->glyph->metrics.horiAdvance / 64.0;
                    if (round == 0 && bm->width > 0 && bm->rows > 0) {
                        if (left < x0) x0 = left;
                        if (top < y0) y0 = top;
                        if (left + (int)bm->width > x1) x1 = left + (int)bm->width;
                        if (top + (int)bm->rows > y1) y1 = top + (int)bm->rows;
                    }
                    if (round == 1 && bm->pixel_mode == FT_PIXEL_MODE_GRAY && bm->pitch > 0) {
                        for (unsigned int y = 0; y < bm->rows; y++) for (unsigned int x = 0; x < bm->width; x++) {
                            uint8_t *o = out + ((uint64_t)(top - y0 + (int)y) * (uint64_t)w + (uint64_t)(left - x0 + (int)x)) * 4u + 3u;
                            unsigned int a = *o + bm->buffer[y * (unsigned int)bm->pitch + x];
                            *o = (uint8_t)(a > 255u ? 255u : a);
                        }
                    }
                }
                pen += step;
                if (other) FT_Done_Face(other);
            }
        }
        hb_font_destroy(hb);
        hb_buffer_destroy(buf);
    }
    pthread_mutex_unlock(&mu);
    return answer_size;
}

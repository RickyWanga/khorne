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
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>
#include <fontconfig/fontconfig.h>
#include <ft2build.h>
#include FT_FREETYPE_H
#include <hb.h>
#include <hb-ft.h>

// `khorne_assets`: name, bytes and size of each file of assets/fonts, assets/champions and assets/paper.
#include "khorne_assets.h"

#define MOST_FACES 72u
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

// What stands in for letters khorne's own fonts lack. For Cyrillic, Greek and Arabic there are some in the program that go with each of its
// styles (tools/letters.py). For Chinese, Japanese and Korean there are too many characters for that, so it takes the best this computer
// has, in the way they are written where khorne is read. Everything else is left to Fontconfig.
enum { PLAIN, MEDIUM, STRONG, SLANTED, HEAD, MONO, FELL, STYLES };
enum { ANY_SCRIPT, CYRILLIC, ARABIC, HAN, HANGUL };
enum { ZH, TW, JA, KO };

// The slots are those of app/theme.blood.
static int style_of(uint32_t slot) {
    if (slot >= 16u && slot < 16u + STYLES) return (int)slot - 16;
    return slot == 4u || slot == 6u ? MONO : (slot == 1u ? MEDIUM : (slot == 2u || slot == 3u ? STRONG : PLAIN));
}

static int script_of(uint32_t c) {
    if (c < 0x370u) return ANY_SCRIPT;
    if (c < 0x530u || c == 0x2116u) return CYRILLIC;
    if ((c >= 0x600u && c < 0x780u) || (c >= 0x8A0u && c < 0x900u) || (c >= 0xFB50u && c < 0xFE00u) || (c >= 0xFE70u && c < 0xFEFFu)) return ARABIC;
    if ((c >= 0x1100u && c < 0x1200u) || (c >= 0x3130u && c < 0x3190u) || (c >= 0xAC00u && c < 0xD7B0u)) return HANGUL;
    if ((c >= 0x2E80u && c < 0xA000u) || (c >= 0xF900u && c < 0xFB00u) || (c >= 0xFE30u && c < 0xFE50u) || (c >= 0xFF00u && c < 0xFFF0u) || (c >= 0x20000u && c < 0x40000u)) return HAN;
    return ANY_SCRIPT;
}
bool ui_linux_has_stand_in(uint32_t cp) { return script_of(cp) != ANY_SCRIPT; }

static const char *const brought[3][STYLES] = {
    [CYRILLIC] = { "khorne:/cyrillic-regular.ttf", "khorne:/cyrillic-medium.ttf", "khorne:/cyrillic-strong.ttf", "khorne:/cyrillic-italic.ttf", "khorne:/cyrillic-head.ttf", "khorne:/cyrillic-regular.ttf", "khorne:/cyrillic-fell.ttf" },
    [ARABIC] = { "khorne:/arabic-regular.ttf", "khorne:/arabic-medium.ttf", "khorne:/arabic-strong.ttf", "khorne:/arabic-regular.ttf", "khorne:/arabic-head.ttf", "khorne:/arabic-regular.ttf", "khorne:/arabic-fell.ttf" },
};
#define MOST_FAMILIES 12u
static const char *const families[4][MOST_FAMILIES] = {
    [ZH] = { "Noto Sans CJK SC", "Source Han Sans SC", "Source Han Sans CN", "Noto Sans SC", "HarmonyOS Sans SC", "MiSans", "PingFang SC", "Microsoft YaHei", "Sarasa UI SC", "WenQuanYi Micro Hei", "WenQuanYi Zen Hei" },
    [TW] = { "Noto Sans CJK TC", "Source Han Sans TC", "Source Han Sans TW", "Noto Sans TC", "Noto Sans CJK HK", "Source Han Sans HC", "PingFang TC", "Microsoft JhengHei", "Sarasa UI TC", "WenQuanYi Micro Hei", "WenQuanYi Zen Hei" },
    [JA] = { "Noto Sans CJK JP", "Source Han Sans JP", "Source Han Sans", "Noto Sans JP", "IPAexGothic", "IPAGothic", "VL PGothic", "TakaoPGothic", "Hiragino Sans", "Yu Gothic", "Meiryo" },
    [KO] = { "Noto Sans CJK KR", "Source Han Sans KR", "Source Han Sans K", "Noto Sans KR", "Pretendard", "NanumGothic", "Nanum Gothic", "Malgun Gothic", "UnDotum" },
};
// With the feet of a brush, for what khorne says in the letters of an old book.
static const char *const with_feet[4][MOST_FAMILIES] = {
    [ZH] = { "Noto Serif CJK SC", "Source Han Serif SC", "Source Han Serif CN", "Noto Serif SC", "FandolSong", "AR PL New Sung", "AR PL UMing CN" },
    [TW] = { "Noto Serif CJK TC", "Source Han Serif TC", "Source Han Serif TW", "Noto Serif TC", "AR PL UMing TW" },
    [JA] = { "Noto Serif CJK JP", "Source Han Serif JP", "Source Han Serif", "Noto Serif JP", "IPAexMincho", "IPAMincho", "TakaoPMincho", "Yu Mincho" },
    [KO] = { "Noto Serif CJK KR", "Source Han Serif KR", "Source Han Serif K", "Noto Serif KR", "NanumMyeongjo", "Nanum Myeongjo", "UnBatang" },
};

static pthread_mutex_t spoken_mu = PTHREAD_MUTEX_INITIALIZER;
static int speaks = -1;
static uint32_t spoken_n = 1u;
static int spoken_by(const char *code) {
    return strncmp(code, "ja", 2) == 0 ? JA : (strncmp(code, "ko", 2) == 0 ? KO : (strncmp(code, "zh", 2) != 0 ? -1 : (strcasestr(code, "tw") || strcasestr(code, "hk") || strcasestr(code, "mo") || strcasestr(code, "hant") ? TW : ZH)));
}
// The language khorne is read in, as `ja` or `zh-tw`. In any other one it goes by what this computer is set to.
uint64_t blood_ui_speak(const uint8_t *code, uint64_t len) {
    char own[16] = { 0 };
    memcpy(own, code, len < sizeof(own) - 1u ? (size_t)len : sizeof(own) - 1u);
    int now = spoken_by(own);
    static const char *const where[] = { "LC_ALL", "LC_CTYPE", "LANG", "LANGUAGE" };
    for (size_t i = 0; now < 0 && i < sizeof(where) / sizeof(where[0]); i++) { const char *v = getenv(where[i]); if (v) now = spoken_by(v); }
    pthread_mutex_lock(&spoken_mu);
    if (now < 0) now = ZH;
    if (now != speaks) { speaks = now; spoken_n++; }
    pthread_mutex_unlock(&spoken_mu);
    return 0;
}
uint32_t ui_linux_spoken(void) {
    pthread_mutex_lock(&spoken_mu);
    uint32_t n = spoken_n;
    pthread_mutex_unlock(&spoken_mu);
    return n;
}

// What the fonts of this computer have between them, and which of the families above are among them. To ask Fontconfig takes long, and for a
// character that no font has it would be asked about each family in turn.
static FcCharSet *in_any;
static bool is_here[2][4][MOST_FAMILIES];
static void look_around(void) {
    in_any = FcCharSetCreate();
    for (int set = FcSetSystem; set <= FcSetApplication; set++) {
        FcFontSet *all = FcConfigGetFonts(NULL, (FcSetName)set);
        for (int i = 0; all && i < all->nfont; i++) {
            FcCharSet *has = NULL;
            if (in_any && FcPatternGetCharSet(all->fonts[i], FC_CHARSET, 0, &has) == FcResultMatch && !FcCharSetMerge(in_any, has, NULL)) {
                FcCharSetDestroy(in_any);
                in_any = NULL;
            }
            FcChar8 *name = NULL;
            for (int n = 0; FcPatternGetString(all->fonts[i], FC_FAMILY, n, &name) == FcResultMatch; n++) {
                for (int of = 0; of < 8; of++) for (uint32_t f = 0; f < MOST_FAMILIES; f++) {
                    const char *family = (of < 4 ? with_feet : families)[of % 4][f];
                    if (family && strcasecmp((const char *)name, family) == 0) is_here[of / 4][of % 4][f] = true;
                }
            }
        }
    }
}

static int heavy_as(int style) { return style == HEAD ? FC_WEIGHT_BLACK : (style == STRONG ? FC_WEIGHT_BOLD : (style == MEDIUM ? FC_WEIGHT_MEDIUM : FC_WEIGHT_REGULAR)); }

// The file of a font that has 'cp', of 'family' if there is one and only of that.
static bool from_system(const char *family, uint32_t cp, int style, char *path, int *index) {
    FcPattern *want = FcPatternCreate();
    FcCharSet *set = FcCharSetCreate();
    bool ok = false;
    if (want && set) {
        FcCharSetAddChar(set, cp);
        FcPatternAddString(want, FC_FAMILY, (const FcChar8 *)(family ? family : (style == FELL ? "serif" : "sans-serif")));
        FcPatternAddInteger(want, FC_WEIGHT, heavy_as(style));
        FcPatternAddCharSet(want, FC_CHARSET, set);
        FcPatternAddBool(want, FC_SCALABLE, FcTrue);
        FcPatternAddBool(want, FC_COLOR, FcFalse);
        FcConfigSubstitute(NULL, want, FcMatchPattern);
        FcDefaultSubstitute(want);
        FcResult res = FcResultNoMatch;
        FcPattern *m = FcFontMatch(NULL, want, &res);
        FcCharSet *has = NULL;
        // It answers something even when no font has the character, or when there is no such family.
        ok = m && FcPatternGetCharSet(m, FC_CHARSET, 0, &has) == FcResultMatch && FcCharSetHasChar(has, cp);
        if (ok && family) {
            FcChar8 *name = NULL;
            ok = false;
            for (int i = 0; !ok && FcPatternGetString(m, FC_FAMILY, i, &name) == FcResultMatch; i++) ok = strcasecmp((const char *)name, family) == 0;
        }
        ok = ok && answer(m, path, PATH_BYTES, index);
        if (m) FcPatternDestroy(m);
    }
    if (set) FcCharSetDestroy(set);
    if (want) FcPatternDestroy(want);
    return ok;
}

// Files named once are asked first, as looking into one is far quicker than asking Fontconfig. Drawing and measuring share it: they must agree.
bool ui_linux_stand_in(uint32_t cp, uint32_t slot, UiLinuxStandIn *out) {
    static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
    static FT_Library ft;
    static bool looked;
    static struct { char path[PATH_BYTES]; int index, style, script, whose; float scale; FT_Face face; } known[MOST_FACES];
    static uint32_t n;
    static uint64_t nowhere[1024];
    int style = style_of(slot), script = script_of(cp), whose = 0;
    if (script == HAN) {
        pthread_mutex_lock(&spoken_mu);
        whose = speaks < 0 ? ZH : speaks;
        pthread_mutex_unlock(&spoken_mu);
    } else if (script == HANGUL) whose = KO;
    uint64_t asked = (uint64_t)cp + 1u + ((uint64_t)style << 24) + ((uint64_t)whose << 32);
    bool ok = false;
    pthread_mutex_lock(&mu);
    if (!ft && (!FcInit() || FT_Init_FreeType(&ft) != 0)) ft = NULL;
    for (uint32_t i = 0; ft && !ok && i < n; i++) {
        if (known[i].style != style || known[i].script != script || known[i].whose != whose || FT_Get_Char_Index(known[i].face, cp) == 0) continue;
        *out = (UiLinuxStandIn){ .index = known[i].index, .scale = known[i].scale };
        snprintf(out->path, sizeof(out->path), "%s", known[i].path);
        ok = true;
    }
    uint64_t *none = &nowhere[(asked * 11400714819323198485ull) >> 54];
    if (ft && !ok && *none != asked && n < MOST_FACES) {
        char *path = known[n].path;
        int *index = &known[n].index;
        *index = 0;
        FT_Face face = NULL;
        if (!looked) { looked = true; look_around(); }
        bool some = !in_any || FcCharSetHasChar(in_any, cp);
        // Characters that fill a square stand as high as the capitals beside them only when they are smaller.
        float scale = (script == HAN || script == HANGUL) && style == HEAD ? 0.82f : 1.0f;
        if (script == CYRILLIC || script == ARABIC) {
            snprintf(path, PATH_BYTES, "%s", brought[script][style]);
            if (ui_linux_open_face(ft, path, 0, &face) == 0 && FT_Get_Char_Index(face, cp) == 0) { FT_Done_Face(face); face = NULL; }
        } else if (some && (script == HAN || script == HANGUL)) {
            for (int round = style == FELL ? 0 : 1; !face && round < 2; round++) {
                for (uint32_t i = 0; !face && i < MOST_FAMILIES; i++) {
                    const char *family = (round == 0 ? with_feet : families)[whose][i];
                    if (!family || !is_here[round][whose][i] || !from_system(family, cp, style, path, index)) continue;
                    if (FT_New_Face(ft, path, *index, &face) != 0) face = NULL;
                }
            }
        }
        if (!face && (!some || !from_system(NULL, cp, style, path, index) || FT_New_Face(ft, path, *index, &face) != 0)) face = NULL;
        if (face) {
            known[n].face = face;
            known[n].style = style;
            known[n].script = script;
            known[n].whose = whose;
            known[n].scale = scale;
            *out = (UiLinuxStandIn){ .index = *index, .scale = scale };
            snprintf(out->path, sizeof(out->path), "%s", path);
            n++;
            ok = true;
        } else *none = asked;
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
// then draw. Letters the font lacks come from the one that stands in for it.
#define WORD_FACES 6
typedef struct { FT_Library ft; FT_Face face[WORD_FACES]; hb_font_t *hb[WORD_FACES]; UiLinuxStandIn from[WORD_FACES]; int n; double px; } WordFaces;
static int face_of_word(void *p, uint32_t cp) {
    WordFaces *w = p;
    if (FT_Get_Char_Index(w->face[0], cp)) return 0;
    UiLinuxStandIn x;
    if (!ui_linux_stand_in(cp, 20u, &x)) return 0;
    for (int i = 1; i < w->n; i++) if (w->from[i].index == x.index && strcmp(w->from[i].path, x.path) == 0) return i;
    if (w->n == WORD_FACES || ui_linux_open_face(w->ft, x.path, x.index, &w->face[w->n]) != 0) return 0;
    FT_Set_Char_Size(w->face[w->n], 0, (FT_F26Dot6)(w->px * (double)x.scale * 64.0), 72, 72);
    w->hb[w->n] = hb_ft_font_create_referenced(w->face[w->n]);
    w->from[w->n] = x;
    return w->n++;
}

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
        FT_Set_Pixel_Sizes(own, 0, 1000);
        FT_Load_Char(own, 'H', FT_LOAD_DEFAULT | FT_LOAD_NO_HINTING);
        double high = (double)own->glyph->metrics.horiBearingY / 64.0;
        WordFaces w = { .ft = ft, .face = { own }, .n = 1, .px = 1000.0 * (double)cap_px / (high > 0 ? high : 700.0) };
        FT_Set_Char_Size(own, 0, (FT_F26Dot6)(w.px * 64.0), 72, 72);
        w.hb[0] = hb_ft_font_create_referenced(own);
        UiLinuxSpan spans[32];
        uint32_t parts = ui_linux_spans(text, (uint32_t)len, face_of_word, &w, spans, 32u);
        if (!parts) spans[parts++] = (UiLinuxSpan){ .from = 0u, .to = (uint32_t)len };
        int x0 = 1 << 24, y0 = 1 << 24, x1 = -(1 << 24), y1 = -(1 << 24);
        // Two rounds: the first finds out how large it is.
        for (int round = 0; round < 2; round++) {
            int wide = x1 - x0, tall = y1 - y0;
            if (round == 1) {
                if (wide <= 0 || tall <= 0 || wide > 16384 || tall > 4096) break;
                answer_size = ((uint64_t)wide << 32) | (uint64_t)tall;
                if (!out || cap < (uint64_t)wide * (uint64_t)tall * 4u) break;
                for (uint64_t i = 0; i < (uint64_t)wide * (uint64_t)tall; i++) { memset(out + i * 4u, 255, 3); out[i * 4u + 3u] = 0; }
            }
            double pen = 0;
            for (uint32_t k = 0; k < parts; k++) {
                FT_Face face = w.face[spans[k].face];
                hb_buffer_clear_contents(buf);
                hb_buffer_add_utf8(buf, (const char *)text, (int)len, spans[k].from, (int)(spans[k].to - spans[k].from));
                hb_buffer_set_direction(buf, spans[k].leftward ? HB_DIRECTION_RTL : HB_DIRECTION_LTR);
                hb_buffer_guess_segment_properties(buf);
                hb_shape(w.hb[spans[k].face], buf, NULL, 0);
                unsigned int n = 0;
                const hb_glyph_info_t *info = hb_buffer_get_glyph_infos(buf, &n);
                const hb_glyph_position_t *pos = hb_buffer_get_glyph_positions(buf, NULL);
                for (unsigned int i = 0; i < n; i++) {
                    if (FT_Load_Glyph(face, info[i].codepoint, FT_LOAD_DEFAULT | FT_LOAD_NO_HINTING) == 0 && FT_Render_Glyph(face->glyph, FT_RENDER_MODE_NORMAL) == 0) {
                        const FT_Bitmap *bm = &face->glyph->bitmap;
                        int left = (int)floor(pen + (double)pos[i].x_offset / 64.0) + face->glyph->bitmap_left, top = -face->glyph->bitmap_top - (int)lround((double)pos[i].y_offset / 64.0);
                        if (round == 0 && bm->width > 0 && bm->rows > 0) {
                            if (left < x0) x0 = left;
                            if (top < y0) y0 = top;
                            if (left + (int)bm->width > x1) x1 = left + (int)bm->width;
                            if (top + (int)bm->rows > y1) y1 = top + (int)bm->rows;
                        }
                        if (round == 1 && bm->pixel_mode == FT_PIXEL_MODE_GRAY && bm->pitch > 0) {
                            for (unsigned int y = 0; y < bm->rows; y++) for (unsigned int x = 0; x < bm->width; x++) {
                                uint8_t *o = out + ((uint64_t)(top - y0 + (int)y) * (uint64_t)wide + (uint64_t)(left - x0 + (int)x)) * 4u + 3u;
                                unsigned int a = *o + bm->buffer[y * (unsigned int)bm->pitch + x];
                                *o = (uint8_t)(a > 255u ? 255u : a);
                            }
                        }
                    }
                    pen += (double)pos[i].x_advance / 64.0;
                }
            }
        }
        for (int i = 0; i < w.n; i++) { hb_font_destroy(w.hb[i]); if (i) FT_Done_Face(w.face[i]); }
        hb_buffer_destroy(buf);
    }
    pthread_mutex_unlock(&mu);
    return answer_size;
}

// Directions. Arabic and Hebrew are written from right to left, and numbers and Latin words within them from left to right. This is what
// the Unicode standard says about that (UAX 9), except that a sign stays with the number behind it, and what belongs to a command or a path
// with that: `/steer`, `~/.local/bin`, `C++`. So does a number with gaps in it, and its unit: `48 210`, `212 GB`. core/turns.blood does the same, and
// core/turns_tests.blood has some of what this finds.
static uint32_t letter_at(const uint8_t *s, uint32_t len, uint32_t i, uint32_t *next) {
    uint32_t b = s[i], n = b < 0x80u ? 1u : (b >= 0xF0u ? 4u : (b >= 0xE0u ? 3u : 2u));
    if (i + n > len) n = len - i;
    uint32_t cp = n == 1u ? b : b & (n == 4u ? 0x07u : (n == 3u ? 0x0Fu : 0x1Fu));
    for (uint32_t k = 1u; k < n; k++) cp = (cp << 6) | (s[i + k] & 0x3Fu);
    *next = i + n;
    return cp;
}

enum { NEUTRAL, RIGHTWARD, LEFTWARD, DIGIT, BETWEEN_DIGITS, SIGN, ONTO };

static uint8_t kind_of_letter(uint32_t c) {
    if (c < 0x80u) {
        if (c >= '0' && c <= '9') return DIGIT;
        if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')) return RIGHTWARD;
        if (c == '.' || c == ',' || c == ':' || c == '/') return BETWEEN_DIGITS;
        return c == '+' || c == '-' || c == '%' || c == '$' || c == '#' ? SIGN : NEUTRAL;
    }
    if ((c >= 0x300u && c <= 0x36Fu) || (c >= 0x591u && c <= 0x5BDu) || (c >= 0x610u && c <= 0x61Au) || (c >= 0x64Bu && c <= 0x65Fu) || c == 0x670u || (c >= 0x6D6u && c <= 0x6DCu) || c == 0x200Du || c == 0xFE0Fu) return ONTO;
    if ((c >= 0x660u && c <= 0x669u) || (c >= 0x6F0u && c <= 0x6F9u) || c == 0x66Bu || c == 0x66Cu) return DIGIT;
    if (c == 0x60Cu || c == 0xA0u) return BETWEEN_DIGITS;
    if (c == 0x2212u || c == 0xB0u || c == 0xB1u || c == 0x66Au || (c >= 0x20A0u && c <= 0x20CFu) || (c >= 0xA2u && c <= 0xA5u)) return SIGN;
    if (c == 0x200Fu || c == 0x61Cu || (c >= 0x590u && c <= 0x8FFu) || (c >= 0xFB1Du && c <= 0xFDFFu) || (c >= 0xFE70u && c <= 0xFEFEu)) return LEFTWARD;
    if (c == 0x200Eu) return RIGHTWARD;
    if ((c >= 0x2000u && c <= 0x2BFFu) || (c >= 0xA1u && c <= 0xBFu && c != 0xAAu && c != 0xB5u && c != 0xBAu) || (c >= 0x3000u && c <= 0x3004u) || (c >= 0x1F000u && c <= 0x1FAFFu) || c == 0xD7u || c == 0xF7u) return NEUTRAL;
    return RIGHTWARD;
}

static uint8_t bracket_of(uint8_t c) { return c == '(' ? 1u : (c == ')' ? 2u : (c == '[' ? 3u : (c == ']' ? 4u : (c == '{' ? 5u : (c == '}' ? 6u : 0u))))); }

// What stays with a Latin word: 1 before it, 2 behind it, and 3 on both sides.
static uint8_t clings(uint8_t c) {
    if (c == '/' || c == '#' || c == '+' || c == '_' || c == '*' || c == '=' || c == '$' || c == '\\') return 3u;
    return c == '~' || c == '.' || c == '@' || c == '-' || c == '&' || c == '<' ? 1u : 0u;
}
static bool is_word(uint8_t k) { return k == LEFTWARD || k == RIGHTWARD || k == DIGIT; }

// The direction that counts beside 'k'; a number stands like what is written from right to left.
static uint8_t side(uint8_t k) { return k == DIGIT ? LEFTWARD : k; }

#define MOST_LETTERS 4096u
uint32_t ui_linux_turns(const uint8_t *s, uint32_t len, UiLinuxTurn *out, uint32_t cap, bool *leftward) {
    bool any = false;
    // Most text has none of it, and that is quickly seen. U+200F says it of what has no letters.
    for (uint32_t i = 0; !any && i < len; i++) any = (s[i] >= 0xD6u && s[i] <= 0xE0u) || s[i] == 0xEFu || (s[i] == 0xE2u && i + 2u < len && s[i + 1u] == 0x80u && s[i + 2u] == 0x8Fu);
    if (!any || cap == 0u) return 0u;
    // Letter by letter: what it is, at first alone and then by what is around it.
    static _Thread_local uint8_t kind[MOST_LETTERS];
    static _Thread_local uint32_t at[MOST_LETTERS + 1u];
    uint32_t n = 0u, i = 0u;
    int base = -1;
    any = false;
    while (i < len && n < MOST_LETTERS) {
        uint32_t next;
        uint32_t c = letter_at(s, len, i, &next);
        at[n] = i;
        kind[n] = kind_of_letter(c);
        if (kind[n] == ONTO) kind[n] = n ? kind[n - 1] : NEUTRAL;
        if (kind[n] == LEFTWARD) any = true;
        if (base < 0 && (kind[n] == LEFTWARD || kind[n] == RIGHTWARD)) base = kind[n] == LEFTWARD;
        i = next;
        n++;
    }
    at[n] = i;
    if (!any || i < len) return 0u;
    *leftward = base == 1;
    uint8_t own = base == 1 ? LEFTWARD : RIGHTWARD, last = own;
    // `/steer`, `~/.local/bin`, `C++` and `main()`
    static _Thread_local uint8_t was[MOST_LETTERS];
    memcpy(was, kind, n);
    for (i = 0; i < n; i++) {
        if (was[i] != RIGHTWARD) continue;
        if (!i || was[i - 1] != RIGHTWARD) {
            uint32_t j = i;
            while (j && (clings(s[at[j - 1]]) & 1u)) j--;
            if (j < i && (!j || !is_word(was[j - 1]))) for (uint32_t k = j; k < i; k++) kind[k] = RIGHTWARD;
        }
        if (i + 1u < n && was[i + 1] != RIGHTWARD) {
            uint32_t j = i + 1u;
            while (j < n && (clings(s[at[j]]) & 2u)) j++;
            if (j == i + 1u && j + 1u < n && bracket_of(s[at[j]]) == 1u && bracket_of(s[at[j + 1u]]) == 2u) j += 2u;
            if (j == n || !is_word(was[j])) for (uint32_t k = i + 1u; k < j; k++) kind[k] = RIGHTWARD;
        }
    }
    // `48 210`, and then `212 GB`: a gap before three digits, and one before a short word behind a number.
    for (i = 1u; i < n; i++) {
        uint32_t next, c = letter_at(s, len, at[i], &next), digits = i + 1u, letters = i + 1u;
        if ((c != ' ' && c != 0x202Fu && c != 0x2009u) || was[i - 1] != DIGIT) continue;
        while (digits < n && was[digits] == DIGIT) digits++;
        while (letters < n && was[letters] == RIGHTWARD) letters++;
        if (digits == i + 4u) kind[i] = DIGIT;
        else if (letters > i + 1u && letters < i + 5u && (letters == n || !is_word(was[letters]))) kind[i] = RIGHTWARD;
    }
    // `12.50` and `10:30` are one number, and `-5` and `12 %` as well.
    for (i = 0; i < n; i++) {
        bool before = i && kind[i - 1] == DIGIT, after = i + 1u < n && kind[i + 1] == DIGIT;
        if (kind[i] == BETWEEN_DIGITS) kind[i] = before && after ? DIGIT : NEUTRAL;
        else if (kind[i] == SIGN) kind[i] = before || (after && (!i || kind[i - 1] == NEUTRAL)) ? DIGIT : NEUTRAL;
    }
    // A number belongs to the Latin word before it.
    for (i = 0; i < n; i++) {
        if (kind[i] == LEFTWARD || kind[i] == RIGHTWARD) last = kind[i];
        else if (kind[i] == DIGIT && last == RIGHTWARD) kind[i] = RIGHTWARD;
    }
    // Both brackets of a pair go the same way: that of the whole if anything within them does, or else that of what is before them.
    uint32_t open[64], opened = 0u, first[64], second[64], pairs = 0u;
    for (i = 0; i < n; i++) {
        uint8_t b = bracket_of(s[at[i]]);
        if (!b) continue;
        if (b % 2u) { if (opened < 64u) open[opened++] = i; continue; }
        uint32_t k = opened;
        while (k && bracket_of(s[at[open[k - 1]]]) + 1u != b) k--;
        if (!k || pairs == 64u) continue;
        opened = k - 1u;
        uint32_t to = pairs++;
        while (to && first[to - 1] > open[k - 1]) { first[to] = first[to - 1]; second[to] = second[to - 1]; to--; }
        first[to] = open[k - 1];
        second[to] = i;
    }
    for (uint32_t p = 0; p < pairs; p++) {
        bool same = false, other = false;
        for (i = first[p] + 1u; i < second[p]; i++) { if (side(kind[i]) == own) same = true; else if (kind[i] != NEUTRAL) other = true; }
        if (!same && !other) continue;
        uint8_t to = own;
        if (!same) {
            i = first[p];
            while (i && kind[i - 1] == NEUTRAL) i--;
            to = i ? side(kind[i - 1]) : own;
        }
        kind[first[p]] = kind[second[p]] = to;
    }
    // A mark or a space goes with what is on both sides of it, or with the whole.
    for (i = 0; i < n;) {
        if (kind[i] != NEUTRAL) { i++; continue; }
        uint32_t j = i;
        while (j < n && kind[j] == NEUTRAL) j++;
        uint8_t before = i ? side(kind[i - 1]) : own, after = j < n ? side(kind[j]) : own;
        for (uint32_t k = i; k < j; k++) kind[k] = before == after ? before : own;
        i = j;
    }
    // Levels: 0 from left to right, 1 from right to left, 2 from left to right within that.
    uint32_t parts = 0u;
    uint8_t level[UI_LINUX_TURNS];
    for (i = 0; i < n; i++) {
        uint8_t l = kind[i] == LEFTWARD ? 1u : (kind[i] == DIGIT || base == 1 ? 2u : 0u);
        if (parts && level[parts - 1] == l) { out[parts - 1].to = at[i + 1]; continue; }
        if (parts >= cap || parts >= UI_LINUX_TURNS) return 0u;
        out[parts] = (UiLinuxTurn){ .from = at[i], .to = at[i + 1], .first = at[i], .leftward = l == 1u };
        level[parts++] = l;
    }
    for (uint32_t k = 0; k < parts; k++) {
        for (i = out[k].from; i < out[k].to;) {
            uint32_t next, c = letter_at(s, len, i, &next);
            uint8_t what = kind_of_letter(c);
            if ((what == LEFTWARD || what == RIGHTWARD) && c != 0x200Fu && c != 0x200Eu) { out[k].first = i; break; }
            i = next;
        }
    }
    // The deepest first: each row of parts that are at least that deep is turned around.
    for (uint8_t l = 2u; l >= 1u; l--) {
        for (i = 0; i < parts;) {
            if (level[i] < l) { i++; continue; }
            uint32_t j = i;
            while (j < parts && level[j] >= l) j++;
            for (uint32_t a = i, b = j - 1u; a < b; a++, b--) {
                UiLinuxTurn x = out[a]; out[a] = out[b]; out[b] = x;
                uint8_t y = level[a]; level[a] = level[b]; level[b] = y;
            }
            i = j;
        }
    }
    return parts;
}

uint32_t ui_linux_spans(const uint8_t *s, uint32_t len, UiLinuxFaceOf face_of, void *ctx, UiLinuxSpan *out, uint32_t cap) {
    uint32_t i = 0u;
    while (i < len && s[i] < 0x80u) i++;
    if (i == len) return 0u;
    UiLinuxTurn turns[UI_LINUX_TURNS];
    bool leftward = false;
    uint32_t parts = ui_linux_turns(s, len, turns, UI_LINUX_TURNS, &leftward), n = 0u;
    bool other = parts > 0u;
    if (!parts) turns[parts++] = (UiLinuxTurn){ .from = 0u, .to = len };
    for (uint32_t p = 0u; p < parts; p++) {
        uint32_t begin = n;
        // The font of what stands before, and of the last word: a dot behind it is not of that font, but the space behind the dot is.
        int now = -1, word = 0;
        for (i = turns[p].from; i < turns[p].to;) {
            uint32_t next, c = letter_at(s, len, i, &next), after;
            int face;
            // What is put onto a letter stays with it, and so does what nobody sees.
            if (now >= 0 && (kind_of_letter(c) == ONTO || (c >= 0x200Cu && c <= 0x200Fu) || c == 0x61Cu)) face = now;
            // A space goes with the words on both of its sides when these are of one font.
            else if (c == ' ' || c == 0xA0u) face = word > 0 && next < turns[p].to && s[next] >= 0x80u && face_of(ctx, letter_at(s, len, next, &after)) == word ? word : 0;
            else {
                face = c < 0x80u ? 0 : face_of(ctx, c);
                if (c >= 0x80u || (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z')) word = face;
            }
            if (face != now) {
                if (n == cap) return 0u;
                out[n++] = (UiLinuxSpan){ .from = i, .to = next, .face = face, .leftward = turns[p].leftward };
                now = face;
                other = other || face != 0;
            } else out[n - 1u].to = next;
            i = next;
        }
        if (turns[p].leftward) for (uint32_t a = begin, b = n - 1u; n > begin && a < b; a++, b--) { UiLinuxSpan x = out[a]; out[a] = out[b]; out[b] = x; }
    }
    return other ? n : 0u;
}

// The same as core/breaks.blood.
static bool is_wide(uint32_t c) { return (c >= 0x2E80u && c <= 0x9FFFu) || (c >= 0xF900u && c <= 0xFAFFu) || (c >= 0xFF00u && c <= 0xFFEFu) || (c >= 0x20000u && c <= 0x3FFFFu); }
bool ui_linux_may_break(const uint8_t *s, uint32_t len, uint32_t i) {
    if (i == 0u || i >= len || s[i] <= 32u || s[i - 1] <= 32u || (s[i - 1] < 0x80u && s[i] < 0xE2u)) return false;
    uint32_t from = i - 1u, next;
    while (from > 0u && (s[from] & 0xC0u) == 0x80u) from--;
    uint32_t a = letter_at(s, len, from, &next), b = letter_at(s, len, i, &next);
    if (!is_wide(a) && !is_wide(b)) return false;
    static const uint32_t not_first[] = { 0x3001, 0x3002, 0xFF0C, 0xFF0E, 0x30FB, 0xFF1A, 0xFF1B, 0xFF1F, 0xFF01, 0xFF09, 0x300D, 0x300F, 0x3011, 0x3009, 0x300B, 0x3005, 0x30FC, 0x201D, 0x2019, 0x2026, 0x3063, 0x3083, 0x3085, 0x3087, 0x30C3, 0x30E3, 0x30E5, 0x30E7, 0x30A1, 0x30A3, 0x30A5, 0x30A7, 0x30A9, ',', '.', ':', ';', '?', '!', ')', ']', '%' };
    static const uint32_t not_last[] = { 0xFF08, 0x300C, 0x300E, 0x3010, 0x3008, 0x300A, 0x201C, 0x2018, '(', '[' };
    for (size_t k = 0; k < sizeof(not_first) / sizeof(not_first[0]); k++) if (b == not_first[k]) return false;
    for (size_t k = 0; k < sizeof(not_last) / sizeof(not_last[0]); k++) if (a == not_last[k]) return false;
    return true;
}

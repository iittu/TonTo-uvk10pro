/* Olafi / losehu glyph geometry in the F4HWN K10 framebuffer. */
#include "ui/k10_zh.h"
#include "driver/st7565.h"
#include "font.h"
#include "k10_font_resource.h"
#include "apps/app_overlay.h"
#include "driver/py25q16.h"
#include <string.h>
#include "ui/language.h"

/* Keep the bilingual renderer within the K10's 120 KiB firmware window. */
#pragma GCC optimize ("Oz")

uint8_t gK10EnglishPreference;
static bool font_pack_ready;

void ZH_RefreshLanguage(void)
{
    app_header_t h;
    PY25Q16_ReadBuffer(APP_SLOT_BASE(K10_FONT_SLOT), &h, sizeof(h));
    bool known = h.code_crc32 == ZH_FONT_CODE_CRC && h.asset_crc == ZH_FONT_ASSET_CRC;
#if ZH_FONT_COMPAT_11
    known |= h.code_crc32 == 0x75034373u && h.asset_crc == 0xf922u;
#endif
    font_pack_ready = h.magic == APP_MAGIC && (h.flags & APP_FLAG_COMMITTED) && known;
    gK10English = gK10EnglishPreference;
    if (!font_pack_ready && !gK10English) {
        uint32_t factory_glyph;
        /* Check the center stroke of 中 in the factory GB2312 table. */
        PY25Q16_ReadBufferPhysical(0x7e0a8u, &factory_glyph, sizeof(factory_glyph));
        gK10English = factory_glyph != 0x080808feu;
    }
}

bool __attribute__((noinline)) ZH_IsPair(const uint8_t *p)
{
    return p[0] >= 0xa1 && p[0] <= 0xf7 && p[1] >= 0xa1 && p[1] <= 0xfe;
}

bool ZH_HasText(const char *text)
{
    for (const uint8_t *p = (const uint8_t *)text; *p; ++p)
        if (*p >= 0x80) return true;
    return false;
}

static unsigned text_width(const char *text, unsigned pitch, unsigned zh_pitch)
{
    unsigned w = 0;
    for (const uint8_t *p = (const uint8_t *)text; *p; ++p) {
        if (ZH_IsPair(p)) { w += zh_pitch; ++p; }
        else w += pitch;
    }
    return w;
}

static bool glyph(const uint8_t *p, uint8_t rows[18])
{
    uint16_t key = ((unsigned)p[0] << 8) | p[1];
    unsigned block = 0;
    while (block + 1 < sizeof(zh_blocks)/sizeof(*zh_blocks) && zh_blocks[block+1] <= key)
        block++;
    uint16_t keys[16];
    unsigned start = block * 16, count = ZH_FONT_COUNT - start < 16 ? ZH_FONT_COUNT - start : 16;
    PY25Q16_ReadBuffer(APP_SLOT_BASE(K10_FONT_SLOT) + APP_CODE_OFFSET + ZH_FONT_INDEX +
                       2u * start, keys, count * sizeof(*keys));
    for (unsigned i = 0; i < count; i++) {
        if (keys[i] == key) {
            unsigned idx = start + i;
            uint32_t offset = idx < ZH_FONT_FIRST ? APP_ASSET_OFFSET + 18u * idx :
                APP_CODE_OFFSET + 2u + 18u * (idx - ZH_FONT_FIRST);
            PY25Q16_ReadBuffer(APP_SLOT_BASE(K10_FONT_SLOT) + offset, rows, 18);
            return true;
        }
    }
    return false;
}

enum { ZH_PITCH = 12, ZH_SMALL_PITCH = 9 };

unsigned ZH_Width(const char *text, unsigned pitch)
{
    return text_width(text, pitch, ZH_PITCH);
}

unsigned ZH_WidthSmall(const char *text, unsigned pitch)
{
    return text_width(text, pitch, ZH_SMALL_PITCH);
}

/* All callers check the complete glyph box before writing any pixels. */
static void draw_column(unsigned x, unsigned y, unsigned ink)
{
    ink <<= y & 7u;
    for (unsigned page = y / 8; ink; ++page, ink >>= 8)
        gFrameBuffer[page][x] |= ink;
}

static void draw_glyph(const uint8_t *p, unsigned x, unsigned y, bool small)
{
    uint8_t raw[32];
    uint16_t column[12] = {0};
    if (font_pack_ready && glyph(p, raw)) {
        for (unsigned row = 0; row < 12; row++) {
            const uint8_t *pair = raw + 3u * (row / 2u);
            unsigned bits = (row & 1u) ? ((pair[1] & 15u) << 8 | pair[2])
                                       : (pair[0] << 4 | pair[1] >> 4);
            for (unsigned col = 0; col < 12; col++)
                if (bits & (0x800u >> col)) column[col] |= 1u << row;
        }
    } else {
        /* Fold the outer strokes of the factory 16x16 glyph into 12x12. */
        unsigned index = (p[0] - 0xa1u) * 94u + p[1] - 0xa1u;
        PY25Q16_ReadBufferPhysical(0x56c00u + 32u * index, raw, sizeof(raw));
        raw[13] |= raw[14];
        raw[29] |= raw[30];
        for (unsigned i = 0; i < 12; ++i) {
            unsigned ink = raw[i + 2] | (raw[i + 18] << 8);
            column[i] = ink == 0xffffu ? 0x801u : ((ink >> 2) & 0xfffu) |
                        ((ink >> 1) & 1u) | ((ink >> 3) & 0x800u);
        }
    }

    if (!small) {
        /* Keep a one-column gutter even with factory or K10Font 1.1 rows. */
        column[10] |= column[11];
        for (unsigned i = 0; i < 11; ++i)
            draw_column(x + i, y, column[i]);
        return;
    }

    /* Map every three source rows/columns to two, keeping thin strokes. */
    for (unsigned i = 0; i < 8; ++i) {
        unsigned col = i + (i + 1) / 2;
        unsigned ink = column[col];
        if (!(i & 1u)) ink |= column[col + 1];
        unsigned compact = 0;
        for (unsigned row = 0; row < 8; row += 2, ink >>= 3)
            compact |= (((ink | ink >> 1) & 1u) | ((ink >> 1) & 2u)) << row;
        draw_column(x + i, y, compact);
    }
}

static void draw_text(const char *text, unsigned x, unsigned end, unsigned y,
                      unsigned pitch, bool small)
{
    const unsigned height = small ? 8 : 12;
    const unsigned advance = small ? ZH_SMALL_PITCH : ZH_PITCH;
    if (x >= LCD_WIDTH || y > FRAME_LINES * 8u - height) return;
    const unsigned limit = end > x && end < LCD_WIDTH ? end + 1 : LCD_WIDTH;
    if (end > x) {
        const unsigned width = text_width(text, pitch, advance);
        if (width < limit - x) x += (limit - x - width) / 2;
    }
    for (const uint8_t *p = (const uint8_t *)text; *p; ++p) {
        if (ZH_IsPair(p)) {
            if (x + advance - 1 > limit) break;
            draw_glyph(p++, x, y, small);
            x += advance;
        } else {
            if (x + 5 > limit) break;
            if (*p > ' ' && *p < 127) {
                const uint8_t *g = gFontSmallK10[*p - 33];
                for (unsigned col = 0; col < 5; col++)
                    draw_column(x + col, y + (small ? 0u : 2u), g[col]);
            }
            x += pitch;
        }
    }
}

void ZH_Draw(const char *text, unsigned x, unsigned end, unsigned y, unsigned pitch)
{
    draw_text(text, x, end, y, pitch, false);
}

void ZH_DrawSmall(const char *text, unsigned x, unsigned end, unsigned y, unsigned pitch)
{
    draw_text(text, x, end, y, pitch, true);
}

#include "ui/k10_labels.inc"

void K10_ReadLabel(char *dst, const char *src, uint32_t size)
{
    if (!size) return;
    const uint8_t tag = (uint8_t)src[0];
    if (tag && tag < 32u) {
        src = k10_labels + (tag - 1u) * 256u + (uint8_t)src[1];
        if (!gK10English) src += strlen(src) + 1u;
    }
    strncpy(dst, src, size - 1u);
    dst[size - 1u] = 0;
}

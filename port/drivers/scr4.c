/* scr4.c: the screen page in the GIME's format (scr4.h; ports/coco3, step C7a1, docs/PHASE-C7a1.md). */
#include "scr4.h"

#ifdef TC_SCREEN4
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define SET_SIZE 2336u
#define LIB_HEAD 16u
#define LIB_ENTRY 3104u

/* the palette set's tables (tools/palset.py), and the registers' colours, as the set was made */
static u8 s_regs[16], s_near[256], s_back[4][256], s_view[4][256];
static s16 s_vr[4], s_br[4];
static u8 s_inv[16];                    /* the DAC index nearest each register's colour */
static int s_have;
static int s_entry = -1;
static u8 *s_lib;
static size_t s_lib_len;

#ifdef TC_SCREEN4_VERIFY
u8 scr4_suspend;
static u8 s_nib[SCR4_BYTES];            /* the nibble screen, in the host's memory */
static u8 s_carried[SCR4_PIXELS];       /* the pixel was not drawn since the last change of set */
#endif

/* ---- the nibble screen ------------------------------------------------------------------------ */

u8 scr4_get(u16 i)
{
#ifdef TC_SCREEN4_VERIFY
    return s_nib[i];
#else
    u8 v;
    tc_scr4_raw = 1;
    v = tc_ld_byte(0xA0000u + SCR4_BASE + i);
    tc_scr4_raw = 0;
    return v;
#endif
}

void scr4_put(u16 i, u8 b)
{
#ifdef TC_SCREEN4_VERIFY
    s_nib[i] = b;
#else
    tc_scr4_raw = 1;
    tc_st_byte(0xA0000u + SCR4_BASE + i, b);
    tc_scr4_raw = 0;
#endif
}

/* ---- the tables ------------------------------------------------------------------------------- */

static void gime_rgb(u8 v, int *r, int *g, int *b)
{
    static const int lv[4] = {0, 85, 170, 255};
    *r = lv[((v >> 5) & 1) * 2 + ((v >> 2) & 1)];
    *g = lv[((v >> 4) & 1) * 2 + ((v >> 1) & 1)];
    *b = lv[((v >> 3) & 1) * 2 + (v & 1)];
}

static int s_inside(const s16 *r, int x, int y)
{
    return r[0] <= x && x <= r[2] && r[1] <= y && y <= r[3];
}

static u8 s_nibble(int x, int y, u8 v)
{
    int pos = (y & 1) * 2 + (x & 1);
#ifdef SCR4_PLANT            /* a planted error (scripts/scr4check.sh PLANT=1): the view's odd columns through the even ones */
    if (s_inside(s_vr, x, y)) {
        return s_view[pos & 2][v];
    }
#endif
    if (s_inside(s_vr, x, y)) {
        return s_view[pos][v];
    }
    if (s_inside(s_br, x, y)) {
        return s_back[pos][v];
    }
    return s_near[v];
}

void scr4_use_set(const u8 *set, const u8 *dac)
{
    int k, i;
    memcpy(s_regs, set, 16);
    memcpy(s_near, set + 16, 256);
    memcpy(s_back, set + 272, 1024);
    memcpy(s_view, set + 1296, 1024);
    for (k = 0; k < 4; k++) {
        s_vr[k] = (s16)((set[2320 + 2 * k] << 8) | set[2321 + 2 * k]);
        s_br[k] = (s16)((set[2328 + 2 * k] << 8) | set[2329 + 2 * k]);
    }
    for (k = 0; k < 16; k++) {
        int r, g, b, best = 0x7FFFFFFF;
        gime_rgb(s_regs[k], &r, &g, &b);
        s_inv[k] = 0;
        for (i = 0; i < 256; i++) {
            int dr = (dac[3 * i] << 2 | dac[3 * i] >> 4) - r, dg = (dac[3 * i + 1] << 2 | dac[3 * i + 1] >> 4) - g,
                db = (dac[3 * i + 2] << 2 | dac[3 * i + 2] >> 4) - b;
            int d = dr * dr + dg * dg + db * db;
            if (d < best) {
                best = d;
                s_inv[k] = (u8)i;
            }
        }
    }
    s_have = 1;
}

static void lib_load(void)
{
    const char *path = getenv("TC_PALSETS");
    FILE *f;
    if (s_lib) {
        return;
    }
    f = fopen(path ? path : "PALSETS.BIN", "rb");
    if (!f) {
        tc_fail(78, "scr4: no palette library (PALSETS.BIN, or $TC_PALSETS)");
    }
    fseek(f, 0, SEEK_END);
    s_lib_len = (size_t)ftell(f);
    fseek(f, 0, SEEK_SET);
    s_lib = malloc(s_lib_len);
    if (fread(s_lib, 1, s_lib_len, f) != s_lib_len || memcmp(s_lib, "PSET", 4) != 0) {
        tc_fail(78, "scr4: the palette library is not a PSET file");
    }
    fclose(f);
}

void scr4_palette(const u8 *dac)
{
    int n, k, best = -1;
    unsigned least = 0xFFFFFFFFu;
    u8 old[16], map[16];
    int had = s_have;
    lib_load();
    n = s_lib[5];
    for (k = 0; k < n; k++) {
        const u8 *d = s_lib + LIB_HEAD + (size_t)k * LIB_ENTRY;
        unsigned sum = 0;
        int i;
        for (i = 0; i < 768; i++) {
            int a = dac[i] & 0x3F;
            sum += (unsigned)(a > d[i] ? a - d[i] : d[i] - a);
        }
        if (sum < least) {
            least = sum;
            best = k;
        }
        if (sum == 0) {
            break;
        }
    }
    if (best < 0 || (had && best == s_entry)) {
        return;
    }
    memcpy(old, s_regs, 16);
    scr4_use_set(s_lib + LIB_HEAD + (size_t)best * LIB_ENTRY + 768, dac);
    s_entry = best;
    if (!had) {
        return;
    }
    /* the nibbles on the screen: each old register's colour to the new set's nearest register */
    for (k = 0; k < 16; k++) {
        int r, g, b, i, bd = 0x7FFFFFFF;
        gime_rgb(old[k], &r, &g, &b);
        map[k] = 0;
        for (i = 0; i < 16; i++) {
            int r2, g2, b2, d;
            gime_rgb(s_regs[i], &r2, &g2, &b2);
            d = (r - r2) * (r - r2) + (g - g2) * (g - g2) + (b - b2) * (b - b2);
            if (d < bd) {
                bd = d;
                map[k] = (u8)i;
            }
        }
    }
    for (k = 0; k < (int)SCR4_BYTES; k++) {
        u8 b = scr4_get((u16)k);
        scr4_put((u16)k, (u8)((map[b >> 4] << 4) | map[b & 15]));
    }
#ifdef TC_SCREEN4_VERIFY
    memset(s_carried, 1, sizeof s_carried);
#endif
}

static void ensure(void)
{
    if (!s_have) {
        u8 zero[768];
        memset(zero, 0, sizeof zero);
        scr4_palette(zero);
    }
}

/* ---- stores and loads ------------------------------------------------------------------------- */

void scr4_st(u16 off, u8 v)
{
    u16 y, x, i;
    u8 n, b;
#ifdef TC_SCREEN4_VERIFY
    s_carried[off] = 0;
    if (scr4_suspend) {
        return;
    }
#endif
    ensure();
    y = (u16)(off / 320u);
    x = (u16)(off % 320u);
    n = s_nibble(x, y, v);
    i = (u16)(y * 160u + (x >> 1));
    b = scr4_get(i);
    b = (x & 1u) ? (u8)((b & 0xF0u) | n) : (u8)((b & 0x0Fu) | (u8)(n << 4));
    scr4_put(i, b);
}

/* the runs (scr4.h): the model is the stores one by one */
void scr4_stos(u16 off, u16 n, u8 v0, u8 v1)
{
    u16 i;
    for (i = 0; i < n; i++) {
        scr4_st((u16)(off + i), (i & 1u) ? v1 : v0);
    }
}

void scr4_movs(u16 off, u16 n, u16 seg, u16 soff)
{
    u16 i;
    for (i = 0; i < n; i++) {
        scr4_st((u16)(off + i), tc_ld_u8(TC_MKFP(seg, (u16)(soff + i))));
    }
}

u8 scr4_ld(u16 off)
{
    u16 y = (u16)(off / 320u), x = (u16)(off % 320u);
    u8 b;
    ensure();
    b = scr4_get((u16)(y * 160u + (x >> 1)));
    return s_inv[(x & 1u) ? (b & 15u) : (b >> 4)];
}

/* ---- saved rectangles and copies ---------------------------------------------------------------- */

#ifdef TC_SCREEN4_VERIFY
/* the nibble copies of the buffers the 8-bit SaveRect filled, by the buffer's address */
#define NBUF 64
static struct { u16 seg, off, n; u8 *d; } s_bufs[NBUF];
static int s_nb;
void scr4_note_buffer(u16 seg, u16 off, const u8 *nib, u16 n)
{
    int i;
    for (i = 0; i < s_nb; i++) {
        if (s_bufs[i].seg == seg && s_bufs[i].off == off) {
            break;
        }
    }
    if (i == s_nb) {
        if (s_nb == NBUF) {
            i = 0;                      /* the oldest goes: the game keeps few at once */
            free(s_bufs[0].d);
            memmove(s_bufs, s_bufs + 1, sizeof s_bufs - sizeof s_bufs[0]);
            i = NBUF - 1;
            s_nb = NBUF - 1;
        }
        s_nb++;
    } else {
        free(s_bufs[i].d);
    }
    s_bufs[i].seg = seg;
    s_bufs[i].off = off;
    s_bufs[i].n = n;
    s_bufs[i].d = malloc((size_t)n * 3u);               /* the nibbles, then each pixel's carried flag */
    memcpy(s_bufs[i].d, nib, (size_t)n * 3u);
}
const u8 *scr4_find_buffer(u16 seg, u16 off)
{
    int i;
    for (i = s_nb - 1; i >= 0; i--) {
        if (s_bufs[i].seg == seg && s_bufs[i].off == off) {
            return s_bufs[i].d;
        }
    }
    return 0;
}
#endif

u16 scr4_save(u16 col, u16 y, u16 cols, u16 rows, u16 seg, u16 off)
{
    u16 r, k, n = 0;
#ifdef TC_SCREEN4_VERIFY
    u8 *tmp = malloc((size_t)cols * rows * 4u * 3u);
#endif
    ensure();
    for (r = 0; r < rows; r++) {
        for (k = 0; k < cols * 4u; k++) {
            u8 b = scr4_get((u16)((y + r) * 160u + col * 4u + k));
#ifdef TC_SCREEN4_VERIFY
            {
                u16 pix = (u16)(((y + r) * 320u) + col * 8u + k * 2u);
                tmp[n] = b;
                tmp[(size_t)cols * rows * 4u + 2u * n] = s_carried[pix];
                tmp[(size_t)cols * rows * 4u + 2u * n + 1u] = s_carried[pix + 1u];
            }
#else
            tc_st_u8(TC_MKFP(seg, (u16)(off + n)), b);
#endif
            n++;
        }
    }
#ifdef TC_SCREEN4_VERIFY
    scr4_note_buffer(seg, off, tmp, (u16)(n));
    free(tmp);
#endif
    return n;
}

static u8 buf_byte(u16 seg, u16 off, u16 i)
{
#ifdef TC_SCREEN4_VERIFY
    const u8 *d = scr4_find_buffer(seg, off);
    if (!d) {
        tc_fail(78, "scr4: a rectangle restored from %04X:%04X that no SaveRect filled", seg, off);
    }
    return d[i];
#else
    return tc_ld_u8(TC_MKFP(seg, (u16)(off + i)));
#endif
}

void scr4_restore(u16 col, u16 y, u16 cols, u16 rows, u16 seg, u16 off)
{
    u16 r, k, n = 0;
    ensure();
    for (r = 0; r < rows; r++) {
#ifdef SCR4_PLANT2           /* a planted error (PLANT=2): the last byte of each row of a restored rectangle left out */
        for (k = 0; k + 1u < cols * 4u; k++) {
#else
        for (k = 0; k < cols * 4u; k++) {
#endif
            u16 i = (u16)((y + r) * 160u + col * 4u + k);
            scr4_put(i, buf_byte(seg, off, n));
#ifdef TC_SCREEN4_VERIFY
            {   /* the pixels are as carried as they were when saved */
                const u8 *d = scr4_find_buffer(seg, off);
                size_t base = (size_t)cols * rows * 4u;
                s_carried[(i / 160u) * 320u + (i % 160u) * 2u] = d[base + 2u * n];
                s_carried[(i / 160u) * 320u + (i % 160u) * 2u + 1u] = d[base + 2u * n + 1u];
            }
#endif
            n++;
        }
    }
}

void scr4_restore_to_page(u16 col, u16 y, u16 cols, u16 rows, u16 bseg, u16 boff, u16 pseg)
{
    u16 r, k, n = 0;
    ensure();
    for (r = 0; r < rows; r++) {
        for (k = 0; k < cols * 4u; k++) {
            u8 b = buf_byte(bseg, boff, n++);
            u16 o = (u16)((y + r) * 320u + col * 8u + k * 2u);
            tc_st_u8(TC_MKFP(pseg, o), s_inv[b >> 4]);
            tc_st_u8(TC_MKFP(pseg, (u16)(o + 1u)), s_inv[b & 15]);
        }
    }
}

void scr4_copy(u16 sx, u16 sy, u16 dx, u16 dy, u16 cols, u16 rows)
{
    u16 r, k;
    ensure();
    for (r = 0; r < rows; r++) {
        for (k = 0; k < cols * 4u; k++) {
            u16 d = (u16)((dy + r) * 160u + dx * 4u + k);
            scr4_put(d, scr4_get((u16)((sy + r) * 160u + sx * 4u + k)));
#ifdef TC_SCREEN4_VERIFY
            s_carried[(d / 160u) * 320u + (d % 160u) * 2u] = s_carried[(d / 160u) * 320u + (d % 160u) * 2u + 1u] = 0;
#endif
        }
    }
}

void scr4_copy_to_page(u16 sx, u16 sy, u16 dx, u16 dy, u16 cols, u16 rows, u16 pseg)
{
    u16 r, k;
    ensure();
    for (r = 0; r < rows; r++) {
        for (k = 0; k < cols * 4u; k++) {
            u8 b = scr4_get((u16)((sy + r) * 160u + sx * 4u + k));
            u16 o = (u16)((dy + r) * 320u + dx * 8u + k * 2u);
            tc_st_u8(TC_MKFP(pseg, o), s_inv[b >> 4]);
            tc_st_u8(TC_MKFP(pseg, (u16)(o + 1u)), s_inv[b & 15]);
        }
    }
}

#ifdef TC_SCREEN4_VERIFY
void scr4_verify(const char *where)
{
    u32 i, bad = 0, first = 0xFFFFFFFFu;
    if (!s_have) {
        return;
    }
    for (i = 0; i < SCR4_PIXELS; i++) {
        u16 y = (u16)(i / 320u), x = (u16)(i % 320u);
        u8 want, got, b;
        if (s_carried[i]) {
            continue;
        }
        want = s_nibble(x, y, tc_mem[0xA0000u + i]);
        b = s_nib[y * 160u + (x >> 1)];
        got = (x & 1u) ? (u8)(b & 15u) : (u8)(b >> 4);
        if (got != want) {
            if (!bad) {
                first = i;
            }
            bad++;
        }
    }
    if (bad) {
        tc_fail(78, "scr4: after %s the nibble screen differs from the 8-bit page in %u pixels, the first at (%u, %u)",
                where, (unsigned)bad, (unsigned)(first % 320u), (unsigned)(first / 320u));
    }
}
#endif

#endif /* TC_SCREEN4 */

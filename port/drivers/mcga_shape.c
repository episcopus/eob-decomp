/* mcga_shape.c: MCGA.OVL in C, DrawShape and its mirror (playbook 80, M4; src/drivers/MCGA.ASM, mcga.h).

   DrawShape(page, void far *shape, x, y) draws a shape at pixel (x, y) of a page, clipped to the
   region SetRegion sets (cs:00CA: columns of 8 pixels, then lines); DrawShapeFlipped draws it mirrored
   left to right. A shape begins with four bytes: its format, its rows, its width / 8, one byte not
   read. Format 0 (first byte 0): rows of 8-bit pixels, where 0 and a count is a run of transparent
   pixels. Any other first byte: a 16-byte colour table of the shape's own, then two pixels a byte (the
   high nibble first), a pixel transparent when the table gives it colour 0.

   Each routine follows the source's labels: clip (top, bottom, left, right), set up, then the row loop
   and the pixel loop, on 16-bit variables named for what the source keeps in its registers. DrawShape
   keeps its state on its stack ([bp-2] to [bp-18h]), which is C locals here; DrawShapeFlipped keeps it
   in the driver's variables (cs:00D2 to cs:00F5), written here where the source writes them, since the
   game and the per-function test see them. Every pointer is an offset that wraps within its segment;
   a run's count or a clip that does not line up with the rows walks on as the source walks. */
#include "mcga.h"

/* the format-0 run walker (L_1D45, L_1DF6, L_1E36 and the mirror's): passes over cx pixels of a
   format-0 shape at seg:*p, a 0 and its count being count pixels. `xor ax,ax` sets ZF before `repne
   scasb`, so a cx of 0 (no compare) takes `je` to the count as if a 0 were found. Each loop goes on
   while the count left is nonzero (`jne`), or while it is above 0 (`jg`, signed: the left skip), and
   leaves the count left (0, or below 0 when a run goes past the pixels skipped). */
static u16 skip_pixels(u16 seg, u16 *p, u16 cx, int while_above_zero)
{
    for (;;) {
        u16 count;
        int zf = x86_rep_scasb(0, seg, p, &cx, 0, 1);
        if (!zf && cx == 0) {               /* jcxz: no 0 in the pixels skipped */
            return cx;
        }
        count = x86_lodsb(seg, p);          /* mov al,es:[di]; inc di */
        cx = (u16)(cx + 1u);                /* the 0 was not a pixel */
        if (while_above_zero) {
            int above = (s16)cx > (s16)count;  /* jg after sub cx,ax */
            cx = (u16)(cx - count);
            if (!above) {
                return cx;
            }
        } else {
            cx = (u16)(cx - count);
            if (cx == 0) {
                return cx;
            }
        }
    }
}

/* a 4-bit pixel: `xlat` through the shape's colour table at seg:table (the offset wraps), colour 0
   transparent (`inc di`), else `stosb` */
static void put_nibble(u16 seg, u16 table, u16 es, u16 *di, u8 nibble)
{
    u8 c = tc_ld_u8(TC_MKFP(seg, (u16)(table + nibble)));
    if (c != 0) {
        x86_stosb(es, di, c);
    } else {
        *di = (u16)(*di + 1u);
    }
}

/* `jle` after `add cx,ax`: the sum, as signed words, is 0 or below */
static int sum_at_most_zero(u16 a, u16 b)
{
    return (s32)(s16)a + (s32)(s16)b <= 0;
}

#ifdef TC_FASTSHAPE
/* ---- by rows (TC_FASTSHAPE, the CoCo port) ---------------------------------------------------------

   The same bytes as the row loops below, but a row's pixels of the page move as one block (tc_get,
   then tc_put) and the shape is read through a buffer of FS_SRC bytes, not a byte at a time through
   the accessors. The clipping and the set up stay the source's. Every offset still wraps within its
   segment: the reader refills at the wrap, and fs_get and fs_put split a block there, so the quirks
   above (a run that walks on, 0 rows) draw as they do. A row wider than FS_ROW pixels takes the loop
   below, and so does a draw to page 0: on the CoCo it is the GIME's screen, which the byte stores
   reach through the display (TC_SCREEN4) and tc_put does not. The host's check (TC_FASTSHAPE_CHECK) draws each shape both ways and compares the page and
   the driver's variables. */
#define FS_ROW 324u                     /* the screen's 320 pixels and an odd one at each end */
#define FS_SRC 64u
void tc_put(farptr dst, const u8 *src, u16 n);
void tc_get(u8 *dst, farptr src, u16 n);
#ifdef TC_FASTSHAPE_CHECK
static int fs_on, fs_inner;
static u32 fs_both(int flipped, const u8 *arg, tc_regs *r);
#define FS_FAST fs_on
#else
#define FS_FAST 1
#endif
#define FS_PAGE(es) ((es) != mcga_PageSeg(0))

typedef struct {
    u16 seg, off;                       /* the offset of b[0] */
    u8 i, n;
    u8 b[FS_SRC];
} fs_rd;

static void fs_open(fs_rd *s, u16 seg, u16 off)
{
    s->seg = seg;
    s->off = off;
    s->i = 0;
    s->n = 0;
}

/* the next FS_SRC bytes, or those up to the offset's wrap, and the first of them */
static u8 fs_fill(fs_rd *s)
{
    u16 n;
    s->off = (u16)(s->off + s->n);
    n = (u16)(0u - s->off);
    if (n == 0u || n > FS_SRC) {
        n = FS_SRC;
    }
    tc_get(s->b, TC_MKFP(s->seg, s->off), n);
    s->n = (u8)n;
    s->i = 1;
    return s->b[0];
}
#define FS_GET(s) ((s)->i < (s)->n ? (s)->b[(s)->i++] : fs_fill(s))

/* n bytes at seg:off, the offset wrapping */
static void fs_get(u8 *d, u16 seg, u16 off, u16 n)
{
    u16 k = (u16)(0u - off);
    if (k != 0u && k < n) {
        tc_get(d, TC_MKFP(seg, off), k);
        d += k;
        n = (u16)(n - k);
        off = 0;
    }
    if (n != 0u) {
        tc_get(d, TC_MKFP(seg, off), n);
    }
}

static void fs_put(u16 seg, u16 off, const u8 *d, u16 n)
{
    u16 k = (u16)(0u - off);
#ifdef TC_FASTSHAPE_PLANT                       /* a planted error (the check must stop): a row's last pixel not drawn */
    n = (u16)(n - 1u);
#endif
    if (k != 0u && k < n) {
        tc_put(TC_MKFP(seg, off), d, k);
        d += k;
        n = (u16)(n - k);
        off = 0;
    }
    if (n != 0u) {
        tc_put(TC_MKFP(seg, off), d, n);
    }
}

/* skip_pixels through the reader */
static u16 fs_skip(fs_rd *s, u16 cx, int while_above_zero)
{
    for (;;) {
        u16 count;
        if (cx != 0u) {                     /* repne scasb; a cx of 0 compares nothing and finds a 0 */
            u8 b;
            do {
                b = FS_GET(s);
                cx--;
            } while (b != 0u && cx != 0u);
            if (b != 0u) {
                return 0;                   /* jcxz */
            }
        }
        count = FS_GET(s);
        cx = (u16)(cx + 1u);
        if (while_above_zero) {
            int above = (s16)cx > (s16)count;
            cx = (u16)(cx - count);
            if (!above) {
                return cx;
            }
        } else {
            cx = (u16)(cx - count);
            if (cx == 0u) {
                return cx;
            }
        }
    }
}

/* format 0's rows (DrawShape L_1DE9, flip: DrawShapeFlipped L_17BF): `rows` rows (0 is 65536) of `visible`
   pixels, the first at es:lo; the pixels skipped first are skip_first, those after skip_last. The page's row
   is read when the row's first pixel is drawn and written back after it. */
static void fs_rows0(u16 seg, u16 si, u16 es, u16 lo, u16 rows, u16 skip_first, u16 visible, u16 skip_last,
                     int flip)
{
    fs_rd s;
    u8 d[FS_ROW];
    fs_open(&s, seg, si);
    do {
        u16 cx = skip_first, at;
        int got = 0;
        if (cx != 0u) {
            cx = fs_skip(&s, cx, 1);
        }
        at = (u16)(0u - cx);                /* a run past the skip: its pixels on */
        {
            int none = sum_at_most_zero(cx, visible);
            cx = (u16)(cx + visible);
            if (!none) {
                for (;;) {
                    u8 al = FS_GET(&s);
                    if (al != 0u) {
                        if (!got) {
                            fs_get(d, es, lo, visible);
                            got = 1;
                        }
                        d[flip ? (u16)(visible - 1u - at) : at] = al;
                        at++;
                        if (--cx == 0u) {
                            break;
                        }
                    } else {
                        u16 count = FS_GET(&s);
                        int above = (s16)cx > (s16)count;
                        at = (u16)(at + count);
                        cx = (u16)(cx - count);
                        if (!above) {
                            break;
                        }
                    }
                }
            }
        }
        if (got) {
            fs_put(es, lo, d, visible);
        }
        cx = (u16)(cx + skip_last);
        if (cx != 0u) {
            fs_skip(&s, cx, 0);
        }
        lo = (u16)(lo + SCREEN_WIDTH);
    } while (--rows != 0u);
}

/* one row of format 4 from its bytes p: the low nibble of the first alone when lead, then two pixels a byte,
   then the high nibble of one more when tail; rev reads p backward with each byte's nibbles swapped (the
   mirror's cs:00F6) */
#if defined(_CMOC_VERSION_)
/* fs_pairs(o, p, tab, cx, rev): fs_row4's middle in 6809 (step C13): cx bytes from p (rev: backward, each byte's
   nibbles swapped), two pixels each through tab to o, a 0 leaving o's byte. X the table, U the bytes, Y the row; the
   count's place on the stack holds the end of the bytes. About 50 cycles a byte. */
asm void fs_pairs(u8 *o, const u8 *p, const u8 *tab, u16 cx, u16 rev)
{
    asm {
        pshs    u,y
* the frame: 0 y, 2 u, 4 the return, 6 o, 8 p, 10 tab, 12 cx (then the end), 14 rev (15 its low byte)
        ldy     6,s
        ldu     8,s
        ldx     10,s
        ldd     12,s
        beq     fp_out
        tst     15,s
        bne     fp_rv
        addd    8,s
        std     12,s
fp_f    ldb     ,u                      forward: the high nibble left
        lsrb
        lsrb
        lsrb
        lsrb
        lda     b,x
        beq     fp_f1
        sta     ,y
fp_f1   ldb     ,u+
        andb    #$0F
        lda     b,x
        beq     fp_f2
        sta     1,y
fp_f2   leay    2,y
        cmpu    12,s
        bne     fp_f
        bra     fp_out
fp_rv   ldd     8,s                     backward: the low nibble left
        subd    12,s
        std     12,s
fp_r    ldb     ,u
        andb    #$0F
        lda     b,x
        beq     fp_r1
        sta     ,y
fp_r1   ldb     ,u
        lsrb
        lsrb
        lsrb
        lsrb
        lda     b,x
        beq     fp_r2
        sta     1,y
fp_r2   leay    2,y
        leau    -1,u
        cmpu    12,s
        bne     fp_r
fp_out  puls    u,y,pc
    }
}
#ifdef TC_FASTSHAPE_ASM_CHECK
/* the CoCo's proof (scripts/c7link.sh FS_CHECK=1): every pixel the 6809 made, made again in C from the row as it was;
   a difference stops the run (76). FS_PLANT=1: the 6809 is told the other way (a forward row backward). */
void rt_stop(unsigned char code);
u16 fs_checked;
static void fs_pairs_chk(u8 *o, const u8 *p, const u8 *tab, u16 cx, u16 rev)
{
    u8 was[FS_ROW], b, l, r, w;
    u16 k;

    for (k = 0; k < 2u * cx; k++) {
        was[k] = o[k];
    }
#ifdef TC_FASTSHAPE_ASM_PLANT                   /* a row drawn the other way: forward rows come in every session */
    fs_pairs(o, p, tab, cx, rev ^ 1u);
#else
    fs_pairs(o, p, tab, cx, rev);
#endif
    for (k = 0; k < cx; k++) {
        b = rev ? *(p - k) : p[k];
        l = tab[rev ? (u8)(b & 0x0Fu) : (u8)(b >> 4)];
        r = tab[rev ? (u8)(b >> 4) : (u8)(b & 0x0Fu)];
        w = was[2u * k];
        if (l == 0u) {
            l = w;
        }
        w = was[2u * k + 1u];
        if (r == 0u) {
            r = w;
        }
        w = o[2u * k];                          /* each compared from a variable: CMOC's CMPB D,X bug */
        if (w != l) {
            rt_stop(76);
        }
        w = o[2u * k + 1u];
        if (w != r) {
            rt_stop(76);
        }
    }
    fs_checked++;
}
#endif
#endif

static void fs_row4(u8 *o, const u8 *p, const u8 *tab, u16 cx, int lead, int tail, int rev)
{
    u8 b, c;
#define FS_BYTE(v) do { if (rev) { v = *p--; v = (u8)((u8)(v << 4) | (u8)(v >> 4)); } else { v = *p++; } } while (0)
    if (lead) {
        FS_BYTE(b);
        c = tab[b & 0x0Fu];
        if (c != 0u) {
            *o = c;
        }
        o++;
        cx--;
    }
#if defined(_CMOC_VERSION_)
    if (cx != 0u) {
#ifdef TC_FASTSHAPE_ASM_CHECK                   /* called by name: tools/banks.py renames functions in a #define too */
        fs_pairs_chk(o, p, tab, cx, rev ? 1u : 0u);
#else
        fs_pairs(o, p, tab, cx, rev ? 1u : 0u);
#endif
        o += cx << 1;
        p = rev ? p - cx : p + cx;
        cx = 0;
    }
#endif
    while (cx != 0u) {
        FS_BYTE(b);
        c = tab[b >> 4];
        if (c != 0u) {
            o[0] = c;
        }
        c = tab[b & 0x0Fu];
        if (c != 0u) {
            o[1] = c;
        }
        o += 2;
        cx--;
    }
    if (tail) {
        FS_BYTE(b);
        c = tab[b >> 4];
        if (c != 0u) {
            *o = c;
        }
    }
#undef FS_BYTE
}

/* format 4's rows (DrawShape L_1F78, and the mirror's L_19CD with rev): each row reads row_bytes + tail bytes
   (rev: after si += src_start, backward from si) and draws 2 * row_bytes - lead + tail pixels from di; then
   si += src_skip, di += dst_skip. *rows counts down as the source's. */
static void fs_rows4(u16 seg, u16 si, u16 table, u16 es, u16 di, u16 *rows, u16 row_bytes, int lead, int tail,
                     u16 src_start, u16 src_skip, u16 dst_skip, int rev)
{
    u8 d[FS_ROW], src[FS_ROW / 2u + 2u], tab[16];
    u16 nsrc = (u16)(row_bytes + (tail ? 1u : 0u));
    u16 npix = (u16)(2u * row_bytes - (lead ? 1u : 0u) + (tail ? 1u : 0u));
    fs_get(tab, seg, table, 16u);
    for (;;) {
        si = (u16)(si + src_start);
        fs_get(src, seg, rev ? (u16)(si - nsrc + 1u) : si, nsrc);
        fs_get(d, es, di, npix);
        fs_row4(d, rev ? src + nsrc - 1u : src, tab, row_bytes, lead, tail, rev);
        fs_put(es, di, d, npix);
        si = rev ? (u16)(si - nsrc) : (u16)(si + nsrc);
        si = (u16)(si + src_skip);
        di = (u16)(di + npix + dst_skip);
        if (--*rows == 0u) {
            return;
        }
    }
}

/* the mirror's nibble swap table is each byte with its nibbles swapped (fs_row4 computes it) */
static int fs_swap_plain(void)
{
    u8 t[256];
    u16 k;
    fs_get(t, mcga_cs, G_NIBBLE_SWAP, 256u);
    for (k = 0; k < 256u; k++) {
        if (t[k] != (u8)((u8)(k << 4) | (u8)(k >> 4))) {
            return 0;
        }
    }
    return 1;
}
#endif

/* ---- DrawShape ------------------------------------------------------------------------------------- */

/* MCGA.OVL 1CAB (export 31, gDrawShape): DrawShape(page, void far *shape, x, y), clipped to the
   region. QUIRK 1FEF: `pop bp; retf` after the last jump is never reached. QUIRKs the C keeps: a shape
   of 0 rows that is not clipped at the top draws 65536 rows (`dec; jne`); in format 4, a row of 0
   bytes with an odd x clipped on the left ends the draw (`jcxz L_1FD8`), and the line is found by `mul`
   (y * 320, its low word), not by the row table. */
static u32 DrawShape(const u8 *arg, tc_regs *r)
{
    farptr shape = arg_far(arg, 8);
    u16 es, di = 0, si = TC_OFF(shape), seg = TC_SEG(shape);
    u16 x, y = arg_word(arg, 14), cols, ax;
    u16 rows, width, full_width, skip_left, skip_right;
    u16 top = cs16(G_REGION_TOP), bottom = cs16(G_REGION_BOTTOM);
    (void)r;
#ifdef TC_FASTSHAPE_CHECK
    if (!fs_inner) {
        return fs_both(0, arg, r);
    }
#endif

    es = mcga_PageSeg(arg_word(arg, 6));
    ax = (u16)(cs16(G_REGION_LEFT) << 3);
    di = (u16)(di + ax);                                    /* the region's left edge */
    x = (u16)(arg_word(arg, 12) - ax);                      /* [bp-10h]: x from it */
    cols = (u16)(cs16(G_REGION_RIGHT) - cs16(G_REGION_LEFT));  /* [bp-0Eh] */

    if (x86_lodsb(seg, &si) == 0) {
        /* ---- format 0 (L_1D01) */
        u16 visible, row_start, dx;
        ax = x86_lodsw(seg, &si);
        si = (u16)(si + 1u);
        rows = (u16)(ax & 0xFFu);
        width = full_width = (u16)((ax >> 8) << 3);

        /* the top: skip the rows above it, run by run */
        ax = (u16)(y - top);
        if (ax & 0x8000u) {
            rows = (u16)(rows + ax);
            if ((s16)rows <= 0) {                           /* jg after add */
                return 0;
            }
            dx = (u16)-ax;
            do {
                skip_pixels(seg, &si, width, 0);            /* [bp-6] = the width */
            } while (--dx != 0);
            y = top;
        }
        /* the bottom */
        ax = (u16)(bottom - y);
        if ((s16)ax <= 0) {                                 /* js, je */
            return 0;
        }
        if (ax < rows) {
            rows = ax;
        }
        /* the left */
        skip_left = 0;
        if (x & 0x8000u) {
            width = (u16)(width + x);
            ax = (u16)-x;
            skip_left = ax;
            if (ax >= full_width) {
                return 0;
            }
            x = 0;
        }
        /* the right */
        skip_right = 0;
        ax = (u16)((u16)(cols << 3) - x);
        if ((s16)ax <= 0) {
            return 0;
        }
        if (ax < width) {
            width = ax;
            skip_right = (u16)(full_width - skip_left - width);
        }

        /* set up (L_1DC3) */
        di = (u16)(di + (u16)(row_offset(y) + x));
        row_start = di;                                     /* [bp-16h] */
        visible = width;                                    /* [bp-2] */
        dx = rows;
#ifdef TC_FASTSHAPE
        if (FS_FAST && visible <= FS_ROW && FS_PAGE(es)) {
            fs_rows0(seg, si, es, row_start, dx, skip_left, visible, skip_right, 0);
            return 0;
        }
#endif

        /* the rows (L_1DE9) */
        do {
            u16 cx = skip_left;
            if (cx != 0) {
                cx = skip_pixels(seg, &si, cx, 1);
            }
            di = (u16)(di - cx);                            /* a run past the skip: its pixels on */
            {
                int none = sum_at_most_zero(cx, visible);
                cx = (u16)(cx + visible);
                if (!none) {
                    /* the pixels (L_1E18) */
                    for (;;) {
                        u8 al = x86_lodsb(seg, &si);
                        if (al != 0) {
                            x86_stosb(es, &di, al);
                            if (--cx == 0) {                /* loop */
                                break;
                            }
                        } else {
                            u16 count = x86_lodsb(seg, &si);
                            int above = (s16)cx > (s16)count;
                            di = (u16)(di + count);
                            cx = (u16)(cx - count);
                            if (!above) {                   /* jg */
                                break;
                            }
                        }
                    }
                }
            }
            cx = (u16)(cx + skip_right);                    /* L_1E29: a run past the edge counts */
            if (cx != 0) {
                skip_pixels(seg, &si, cx, 0);
            }
            row_start = (u16)(row_start + SCREEN_WIDTH);
            di = row_start;
        } while (--dx != 0);
        return 0;
    }

    /* ---- format 4 (L_1E68) */
    {
        u16 table, odd_x, dst_skip, row_bytes, used;
        ax = x86_lodsw(seg, &si);
        si = (u16)(si + 1u);
        table = si;                                         /* bx: the colour table */
        si = (u16)(si + 0x10u);
        rows = (u16)(ax & 0xFFu);
        width = full_width = (u16)((ax >> 8) << 3);

        /* the top: skip whole rows, width / 2 bytes each */
        ax = (u16)(y - top);
        if (ax & 0x8000u) {
            ax = (u16)-ax;
            if (ax >= rows) {
                return 0;
            }
            si = (u16)(si + (u16)(ax * (u16)(width >> 1)));
            ax = (u16)((u16)(rows + y) - top);
            if (ax & 0x8000u) {
                return 0;
            }
            rows = ax;
            y = top;
        }
        /* the bottom */
        ax = (u16)(bottom - y);
        if ((s16)ax <= 0) {
            return 0;
        }
        if (ax < rows) {
            rows = ax;
        }
        /* the left: skip_left is 1 when clipped; the bytes skipped are added before the test */
        skip_left = 0;
        odd_x = (u16)(x & 1u);                              /* [bp-2] */
        if (x & 0x8000u) {
            width = (u16)(width + x);
            ax = (u16)-x;
            si = (u16)(si + (u16)(ax >> 1));
            if (ax >= full_width) {
                return 0;
            }
            x = 0;
            skip_left++;
        }
        /* the right: skip_right is 1 when clipped */
        skip_right = 0;
        ax = (u16)((u16)(cols << 3) - x);
        if ((s16)ax <= 0) {
            return 0;
        }
        if (ax < width) {
            width = ax;
            skip_right++;
        }

        /* set up (L_1F23) */
        di = (u16)(di + (u16)((u16)(y * SCREEN_WIDTH) + x));
        dst_skip = (u16)(SCREEN_WIDTH - width);             /* [bp-12h] */
        row_bytes = (u16)(width >> 1);                      /* [bp-0Ah] */
        full_width = (u16)(full_width >> 1);                /* [bp-8] */
        used = row_bytes;                                   /* [bp-18h]: the bytes a row reads */
        if (skip_left != 0 && (odd_x & 1u)) {
            used++;
            full_width++;
            if (skip_right == 0) {
                dst_skip = (u16)(dst_skip + 2u);
            } else {
                used++;                                     /* L_1F6E */
            }
        } else if (skip_right != 0 && (odd_x & 1u)) {
            used++;
        }
#ifdef TC_FASTSHAPE
        {
            int lead = skip_left != 0 && odd_x != 0, tail = skip_right != 0 && odd_x != 0;
            if (lead && row_bytes == 0) {
                return 0;                                   /* jcxz L_1FD8 on the first row */
            }
            if (FS_FAST && (u16)(2u * row_bytes + 1u) <= FS_ROW && FS_PAGE(es)) {
                fs_rows4(seg, si, table, es, di, &rows, row_bytes, lead, tail, 0, (u16)(full_width - used), dst_skip,
                         0);
                return 0;
            }
        }
#endif

        /* the rows (L_1F78) */
        for (;;) {
            u16 cx = row_bytes;
            if (skip_left != 0 && odd_x != 0) {
                u8 b;
                if (cx == 0) {
                    return 0;                               /* jcxz L_1FD8: the draw ends */
                }
                b = x86_lodsb(seg, &si);                    /* its low nibble only */
                put_nibble(seg, table, es, &di, (u8)(b & 0x0Fu));
                cx--;
            }
            while (cx != 0) {                               /* L_1F90 */
                u8 b = x86_lodsb(seg, &si);
                put_nibble(seg, table, es, &di, (u8)(b >> 4));
                put_nibble(seg, table, es, &di, (u8)(b & 0x0Fu));
                cx--;
            }
            if (skip_right != 0 && odd_x != 0) {            /* L_1FAD: a last high nibble */
                u8 b = x86_lodsb(seg, &si);
                u8 c = tc_ld_u8(TC_MKFP(seg, (u16)(table + (u8)(b >> 4))));
                if (c != 0) {
                    x86_st8(es, di, c);
                }
                di = (u16)(di + 1u);
            }
            si = (u16)(si + full_width - used);
            di = (u16)(di + dst_skip);
            if (--rows == 0) {
                return 0;
            }
        }
    }
}

/* ---- DrawShapeFlipped ------------------------------------------------------------------------------ */

/* MCGA.OVL 1639 (export 24, gDrawShapeFlipped): DrawShape mirrored left to right, both formats; its
   state in the driver's variables. A row is read from its start and drawn from its right end leftward,
   so the pixels skipped first are those past the region's right edge (gSkipRight) and the last those
   past its left (gSkipLeft). gSkipLeft holds the width while the top rows are skipped, and gShapeY
   becomes the line step in format 4. QUIRKs the C keeps: as in DrawShape, 0 rows draws 65536 and a
   row of 0 bytes with an odd x clipped on the left ends the draw (`jcxz L_19F7`); format 4 reads each
   byte through the nibble-swap table (cs:00F6) and finds the line by the row table. */
static u32 DrawShapeFlipped(const u8 *arg, tc_regs *r)
{
    farptr shape = arg_far(arg, 8);
    u16 es, di = 0, si = TC_OFF(shape), seg, ax, dx;
    (void)r;
#ifdef TC_FASTSHAPE_CHECK
    if (!fs_inner) {
        return fs_both(1, arg, r);
    }
#endif

    set_cs16(G_SKIP_LEFT, 0);
    es = mcga_PageSeg(arg_word(arg, 6));
    set_cs16(G_DST_SEG, es);
    set_cs16(G_SHAPE_SEG, TC_SEG(shape));
    set_cs16(G_SHAPE_Y, arg_word(arg, 14));
    ax = (u16)(cs16(G_REGION_LEFT) << 3);
    di = (u16)(di + ax);
    set_cs16(G_SHAPE_UNUSED, 0);
    set_cs16(G_SHAPE_X, (u16)(arg_word(arg, 12) - ax));
    set_cs16(G_REGION_COLS, (u16)(cs16(G_REGION_RIGHT) - cs16(G_REGION_LEFT)));
    seg = cs16(G_SHAPE_SEG);

    if (x86_lodsb(seg, &si) == 0) {
        /* ---- format 0 (L_16A5) */
        u16 bp;
        ax = x86_lodsw(seg, &si);
        si = (u16)(si + 1u);
        set_cs16(G_SHAPE_ROWS, (u16)(ax & 0xFFu));
        set_cs16(G_SHAPE_WIDTH, (u16)((ax >> 8) << 3));
        set_cs16(G_SHAPE_FULL_WIDTH, (u16)((ax >> 8) << 3));

        /* the top */
        ax = (u16)(cs16(G_SHAPE_Y) - cs16(G_REGION_TOP));
        if (ax & 0x8000u) {
            u16 rows = (u16)(cs16(G_SHAPE_ROWS) + ax);
            set_cs16(G_SHAPE_ROWS, rows);
            if ((s16)rows <= 0) {
                return 0;
            }
            dx = (u16)-ax;
            set_cs16(G_SKIP_LEFT, cs16(G_SHAPE_WIDTH));
            do {
                skip_pixels(seg, &si, cs16(G_SKIP_LEFT), 0);
            } while (--dx != 0);
            set_cs16(G_SHAPE_Y, cs16(G_REGION_TOP));
        }
        /* the bottom */
        ax = (u16)(cs16(G_REGION_BOTTOM) - cs16(G_SHAPE_Y));
        if ((s16)ax <= 0) {
            return 0;
        }
        if (ax < cs16(G_SHAPE_ROWS)) {
            set_cs16(G_SHAPE_ROWS, ax);
        }
        /* the left */
        set_cs16(G_SKIP_LEFT, 0);
        ax = cs16(G_SHAPE_X);
        if (ax & 0x8000u) {
            set_cs16(G_SHAPE_WIDTH, (u16)(cs16(G_SHAPE_WIDTH) + ax));
            ax = (u16)-ax;
            set_cs16(G_SKIP_LEFT, ax);
            if (ax >= cs16(G_SHAPE_FULL_WIDTH)) {
                return 0;
            }
            set_cs16(G_SHAPE_X, 0);
        }
        /* the right */
        set_cs16(G_SKIP_RIGHT, 0);
        ax = (u16)((u16)(cs16(G_REGION_COLS) << 3) - cs16(G_SHAPE_X));
        if ((s16)ax <= 0) {
            return 0;
        }
        if (ax < cs16(G_SHAPE_WIDTH)) {
            set_cs16(G_SHAPE_WIDTH, ax);
            set_cs16(G_SKIP_RIGHT,
                     (u16)(cs16(G_SHAPE_FULL_WIDTH) - cs16(G_SKIP_LEFT) - cs16(G_SHAPE_WIDTH)));
        }

        /* set up (L_178F): di at the row's last visible pixel */
        di = (u16)(di + (u16)(row_offset(cs16(G_SHAPE_Y)) + cs16(G_SHAPE_X)));
        set_cs16(G_VISIBLE_WIDTH, cs16(G_SHAPE_WIDTH));
        di = (u16)(di + cs16(G_SHAPE_WIDTH) - 1u);
        bp = di;
        dx = cs16(G_SHAPE_ROWS);
#ifdef TC_FASTSHAPE
        if (FS_FAST && cs16(G_VISIBLE_WIDTH) <= FS_ROW && FS_PAGE(es)) {
            fs_rows0(seg, si, es, (u16)(bp - cs16(G_VISIBLE_WIDTH) + 1u), dx, cs16(G_SKIP_RIGHT),
                     cs16(G_VISIBLE_WIDTH), cs16(G_SKIP_LEFT), 1);
            return 0;
        }
#endif

        /* the rows (L_17BF) */
        do {
            u16 cx = cs16(G_SKIP_RIGHT);
            if (cx != 0) {
                cx = skip_pixels(seg, &si, cx, 1);
            }
            di = (u16)(di + cx);                            /* a run past the skip: its pixels on */
            {
                u16 visible = cs16(G_VISIBLE_WIDTH);
                int none = sum_at_most_zero(cx, visible);
                cx = (u16)(cx + visible);
                if (!none) {
                    /* the pixels (L_17F2), leftward */
                    for (;;) {
                        u8 al = x86_lodsb(seg, &si);
                        if (al != 0) {
                            x86_st8(es, di, al);
                            di = (u16)(di - 1u);
                            if (--cx == 0) {
                                break;
                            }
                        } else {
                            u16 count = x86_lodsb(seg, &si);
                            int above = (s16)cx > (s16)count;
                            di = (u16)(di - count);
                            cx = (u16)(cx - count);
                            if (!above) {
                                break;
                            }
                        }
                    }
                }
            }
            cx = (u16)(cx + cs16(G_SKIP_LEFT));             /* L_1806 */
            if (cx != 0) {
                skip_pixels(seg, &si, cx, 0);
            }
            bp = (u16)(bp + SCREEN_WIDTH);
            di = bp;
        } while (--dx != 0);
        return 0;
    }

    /* ---- format 4 (L_1843): si walks each row backward from its last byte */
    {
        u16 table;
        ax = x86_lodsw(seg, &si);
        si = (u16)(si + 1u);
        table = si;
        si = (u16)(si + 0x10u);
        set_cs16(G_SHAPE_ROWS, (u16)(ax & 0xFFu));
        set_cs16(G_SHAPE_WIDTH, (u16)((ax >> 8) << 3));
        set_cs16(G_SHAPE_FULL_WIDTH, (u16)((ax >> 8) << 3));

        /* the top */
        ax = (u16)(cs16(G_SHAPE_Y) - cs16(G_REGION_TOP));
        if (ax & 0x8000u) {
            ax = (u16)-ax;
            if (ax >= cs16(G_SHAPE_ROWS)) {
                return 0;
            }
            si = (u16)(si + (u16)(ax * (u16)(cs16(G_SHAPE_WIDTH) >> 1)));
            ax = (u16)((u16)(cs16(G_SHAPE_ROWS) + cs16(G_SHAPE_Y)) - cs16(G_REGION_TOP));
            if (ax & 0x8000u) {
                return 0;
            }
            set_cs16(G_SHAPE_ROWS, ax);
            set_cs16(G_SHAPE_Y, cs16(G_REGION_TOP));
        }
        /* the bottom */
        ax = (u16)(cs16(G_REGION_BOTTOM) - cs16(G_SHAPE_Y));
        if ((s16)ax <= 0) {
            return 0;
        }
        if (ax < cs16(G_SHAPE_ROWS)) {
            set_cs16(G_SHAPE_ROWS, ax);
        }
        /* the left (the row's end, nothing to skip in si) */
        set_cs16(G_SKIP_LEFT, 0);
        ax = cs16(G_SHAPE_X);
        set_cs16(G_ODD_X, (u16)(ax & 1u));
        if (ax & 0x8000u) {
            set_cs16(G_SHAPE_WIDTH, (u16)(cs16(G_SHAPE_WIDTH) + ax));
            ax = (u16)-ax;
            if (ax >= cs16(G_SHAPE_FULL_WIDTH)) {
                return 0;
            }
            set_cs16(G_SHAPE_X, 0);
            set_cs16(G_SKIP_LEFT, (u16)(cs16(G_SKIP_LEFT) + 1u));
        }
        /* the right (the row's start: skip its bytes) */
        set_cs16(G_SKIP_RIGHT, 0);
        ax = (u16)((u16)(cs16(G_REGION_COLS) << 3) - cs16(G_SHAPE_X));
        if ((s16)ax <= 0) {
            return 0;
        }
        if (ax < cs16(G_SHAPE_WIDTH)) {
            dx = cs16(G_SHAPE_WIDTH);
            set_cs16(G_SHAPE_WIDTH, ax);
            si = (u16)(si + (u16)(dx >> 1) - (u16)(ax >> 1));
            set_cs16(G_SKIP_RIGHT, (u16)(cs16(G_SKIP_RIGHT) + 1u));
        }

        /* set up (L_192A) */
        di = (u16)(di + row_offset(cs16(G_SHAPE_Y)));
        di = (u16)(di + cs16(G_SHAPE_X));
        set_cs16(G_SHAPE_Y, (u16)(SCREEN_WIDTH - cs16(G_SHAPE_WIDTH)));   /* the line step */
        set_cs16(G_SHAPE_WIDTH, (u16)(cs16(G_SHAPE_WIDTH) >> 1));
        set_cs16(G_SHAPE_FULL_WIDTH, (u16)(cs16(G_SHAPE_FULL_WIDTH) >> 1));
        si = (u16)(si - 1u);
        set_cs16(G_ROW_BYTES, cs16(G_SHAPE_WIDTH));
        set_cs16(G_SRC_ROW_START, cs16(G_SHAPE_WIDTH));
        if (cs16(G_SKIP_LEFT) != 0 && (cs16(G_ODD_X) & 1u)) {
            set_cs16(G_SHAPE_FULL_WIDTH, (u16)(cs16(G_SHAPE_FULL_WIDTH) - 1u));
            set_cs16(G_SHAPE_Y, (u16)(cs16(G_SHAPE_Y) + 2u));
            set_cs16(G_SRC_ROW_START, (u16)(cs16(G_SRC_ROW_START) + 1u));
            if (cs16(G_SKIP_RIGHT) != 1u) {
                goto rows;
            }
            set_cs16(G_SHAPE_Y, (u16)(cs16(G_SHAPE_Y) - 2u));
        }
        if (cs16(G_SKIP_RIGHT) != 0 && (cs16(G_ODD_X) & 1u)) {     /* L_198F */
            set_cs16(G_SRC_ROW_START, (u16)(cs16(G_SRC_ROW_START) + 1u));
            si = (u16)(si - 1u);
        }
    rows:
        set_cs16(G_SRC_ROW_SKIP, cs16(G_SHAPE_FULL_WIDTH));       /* L_19A6 */
        set_cs16(G_DST_ROW_SKIP, cs16(G_SHAPE_Y));
        set_cs16(G_ROWS_LEFT, cs16(G_SHAPE_ROWS));
        es = cs16(G_DST_SEG);
        seg = cs16(G_SHAPE_SEG);
#ifdef TC_FASTSHAPE
        {
            u16 row_bytes = cs16(G_ROW_BYTES), rows = cs16(G_ROWS_LEFT);
            int lead = cs16(G_SKIP_LEFT) != 0 && cs16(G_ODD_X) != 0, tail = cs16(G_SKIP_RIGHT) != 0 && cs16(G_ODD_X) != 0;
            if (FS_FAST && !(lead && row_bytes == 0) && (u16)(2u * row_bytes + 1u) <= FS_ROW && FS_PAGE(es)
                && fs_swap_plain()) {
                fs_rows4(seg, si, table, es, di, &rows, row_bytes, lead, tail, cs16(G_SRC_ROW_START),
                         cs16(G_SRC_ROW_SKIP), cs16(G_DST_ROW_SKIP), 1);
                set_cs16(G_ROWS_LEFT, rows);
                return 0;
            }
        }
#endif

        /* the rows (L_19CD): each byte's nibbles swapped (cs:00F6), so the low one is drawn first */
        for (;;) {
            u16 cx = cs16(G_ROW_BYTES);
            u8 b;
            si = (u16)(si + cs16(G_SRC_ROW_START));
            if (cs16(G_SKIP_LEFT) != 0 && cs16(G_ODD_X) != 0) {
                if (cx == 0) {
                    return 0;                               /* jcxz L_19F7: the draw ends */
                }
                b = cs8((u16)(G_NIBBLE_SWAP + (u16)tc_ld_u8(TC_MKFP(seg, si))));
                si = (u16)(si - 1u);
                put_nibble(seg, table, es, &di, (u8)(b & 0x0Fu));
                cx--;
            }
            while (cx != 0) {                               /* L_19FC */
                b = cs8((u16)(G_NIBBLE_SWAP + (u16)tc_ld_u8(TC_MKFP(seg, si))));
                si = (u16)(si - 1u);
                put_nibble(seg, table, es, &di, (u8)(b >> 4));
                put_nibble(seg, table, es, &di, (u8)(b & 0x0Fu));
                cx--;
            }
            if (cs16(G_SKIP_RIGHT) != 0 && cs16(G_ODD_X) != 0) {    /* L_1A3A: a last pixel */
                u8 c;
                b = cs8((u16)(G_NIBBLE_SWAP + (u16)tc_ld_u8(TC_MKFP(seg, si))));
                si = (u16)(si - 1u);
                c = tc_ld_u8(TC_MKFP(seg, (u16)(table + (u8)(b >> 4))));
                if (c != 0) {
                    x86_st8(es, di, c);
                }
                di = (u16)(di + 1u);
            }
            si = (u16)(si + cs16(G_SRC_ROW_SKIP));
            di = (u16)(di + cs16(G_DST_ROW_SKIP));
            set_cs16(G_ROWS_LEFT, (u16)(cs16(G_ROWS_LEFT) - 1u));
            if (cs16(G_ROWS_LEFT) == 0) {
                return 0;
            }
        }
    }
}

#ifdef TC_FASTSHAPE_CHECK
/* ---- the host's proof (TC_FASTSHAPE_CHECK) -------------------------------------------------------------

   Each draw by rows, then the page's 64 KB and the driver's variables (cs:00D2 to cs:00F5) put back and the
   draw as the source does it: the page, the variables and the return the same, or 74. TC_FASTSHAPE_LOG
   names a file that gets one line a draw compared. */
#include <stdio.h>
#include <stdlib.h>
static u32 fs_both(int flipped, const u8 *arg, tc_regs *r)
{
    const char *name = flipped ? "DrawShapeFlipped" : "DrawShape";
    static u8 before[65536], fast[65536];
    static unsigned long draws;
    u8 cv[0x24], fcv[0x24];
    u16 es = mcga_PageSeg(arg_word(arg, 6)), k;
    u32 a, b;
    unsigned long i;
    tc_get(before, TC_MKFP(es, 0), 0x8000u);
    tc_get(before + 0x8000, TC_MKFP(es, 0x8000u), 0x8000u);
    tc_get(cv, CS(G_SHAPE_SEG), 0x24u);
    fs_inner = 1;
    fs_on = 1;
    a = flipped ? DrawShapeFlipped(arg, r) : DrawShape(arg, r);
    tc_get(fast, TC_MKFP(es, 0), 0x8000u);
    tc_get(fast + 0x8000, TC_MKFP(es, 0x8000u), 0x8000u);
    tc_get(fcv, CS(G_SHAPE_SEG), 0x24u);
    tc_put(TC_MKFP(es, 0), before, 0x8000u);
    tc_put(TC_MKFP(es, 0x8000u), before + 0x8000, 0x8000u);
    tc_put(CS(G_SHAPE_SEG), cv, 0x24u);
    fs_on = 0;
    b = flipped ? DrawShapeFlipped(arg, r) : DrawShape(arg, r);
    fs_inner = 0;
    tc_get(before, TC_MKFP(es, 0), 0x8000u);
    tc_get(before + 0x8000, TC_MKFP(es, 0x8000u), 0x8000u);
    tc_get(cv, CS(G_SHAPE_SEG), 0x24u);
    for (i = 0; i < 65536ul; i++) {
        if (before[i] != fast[i]) {
            fprintf(stderr, "TC_FASTSHAPE_CHECK: %s, draw %lu: the page differs at %04X:%04lX\n", name, draws + 1, es, i);
            tc_fail(74, "TC_FASTSHAPE_CHECK: the page differs");
        }
    }
    for (k = 0; k < 0x24u; k++) {
        if (cv[k] != fcv[k]) {
            fprintf(stderr, "TC_FASTSHAPE_CHECK: %s, draw %lu: cs:%04X differs\n", name, draws + 1, G_SHAPE_SEG + k);
            tc_fail(74, "TC_FASTSHAPE_CHECK: a variable differs");
        }
    }
    if (a != b) {
        tc_fail(74, "TC_FASTSHAPE_CHECK: the return differs");
    }
    draws++;
    if (getenv("TC_FASTSHAPE_LOG")) {         /* appended: the playtests run in parallel */
        FILE *f = fopen(getenv("TC_FASTSHAPE_LOG"), "a");
        if (f) {
            fprintf(f, "fastshape: %s format %u draw %lu the same, page %u\n", name,
                    (unsigned)tc_ld_u8(arg_far(arg, 8)), draws, (unsigned)arg_word(arg, 6));
            fclose(f);
        }
    }
    return b;
}
#endif

/* ---- the table ------------------------------------------------------------------------------------ */

/* offset, name, C, argument bytes read, bytes of DX:AX returned, other registers answered */
const tc_driver_routine mcga_shape_routines[] = {
    {0x1639, "DrawShapeFlipped", DrawShapeFlipped, 10, 0, 0},
    {0x1CAB, "DrawShape", DrawShape, 10, 0, 0},
};
const unsigned mcga_shape_count = sizeof mcga_shape_routines / sizeof mcga_shape_routines[0];
#ifdef TC_BANKED
/* the routines of this file, registered from mcga_register (mcga.c): the table is in bss, filled by this bank's
   initgl with the routines' resident stubs, and the bank's constants are not mapped from another bank */
void mcga_shape_register(u16 seg)
{
    unsigned i;
    for (i = 0; i < mcga_shape_count; i++) {
        tc_code_register_args(TC_MKFP(seg, mcga_shape_routines[i].off), mcga_shape_routines[i].fn, mcga_shape_routines[i].name);
    }
}
#endif

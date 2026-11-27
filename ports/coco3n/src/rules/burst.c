/* burst.c: the spells' particles (step N5h, the common bank): src/E0EF3.C AnimateEffect's burst (0EF3:00CD: a missile
   bursting where it hit) through AnimateParticleBurst (0EF3:2A53), and Cone of Cold's (CastConeOfCold 0EF3:18D8,
   AnimateConeOfCold 0EF3:2EBC). Each particle's speeds and frame step are drawn from the dice as the PC's (both
   builds: the randomness is the rules'); on the CoCo the kernel then draws them as the PC's loop does (src/kern/fx.asm
   fpart: a pixel each on the screen on view, put back the pass after, where the hidden screen, the mask, has nothing:
   the view cleared and its slots from the burst's row drawn, src/rules/rcom.asm k_mask), in the colours of the level
   nearest the frame table's (L_FXC, tools/nbake.py); the clock stopped meanwhile, as the PC's (K_CLK bit 1 after).
   The particles' rows are in the low RAM the next view draws again (the draw list, OLIST, and the view's map, MAP:
   src/kern/n1.asm), 300 bytes a row. The host build draws nothing */
#include "rules.h"

#ifdef RULES_HOST
static s16 b_rows[8][150];
#define ROW(k) (b_rows[k])
#else
#define ROW(k) ((s16 *)((k) < 5 ? 0x0200 + (k) * 300 : 0x0C00 + ((k) - 5) * 300))
#endif

static const s16 floor_y[4] = {119, 103, 79, 63};       /* gBurstFloorY (ds:579B) */

#ifndef RULES_HOST
/* the kernel's block (fx.asm fpart): the op, the particles, the positions' shift, the floor, the origin, the colours'
   table (16) and the level's for them (16) */
static u8 fb[41];

static void draw(u8 op, u8 count, u8 shift, s16 bound, s16 ox, s16 oy, const s8 *table, u8 n)
{
    u8 i;

    fb[0] = op;
    fb[1] = count;
    fb[2] = shift;
    fb[3] = (u8)((u16)bound >> 8);
    fb[4] = (u8)bound;
    fb[5] = (u8)((u16)ox >> 8);
    fb[6] = (u8)ox;
    fb[7] = (u8)((u16)oy >> 8);
    fb[8] = (u8)oy;
    for (i = 0; i < 16; i++) {
        fb[9 + i] = i < n ? (u8)table[i] : 0;
        fb[25 + i] = K_FXC[i];
    }
    k_fx(fb);
    *K_CLK |= 2;                                /* (the PC's clock stopped: gTimerEnableFlags bit 1) */
}
#endif

/* AnimateParticleBurst: `scale` the burst's depth (the cell's row), `spread` the speeds' range, `count` particles,
   `divisor` the frame step's, `falloff` the upward bias's shift, `table` the colours (gAnimTable's, 0 ends), from
   (ox, oy) */
void r_burst(u8 scale, s16 spread, u8 count, s16 divisor, u8 falloff, const s8 *table, s16 ox, s16 oy)
{
    s16 *r0, *r1, *r2, *r3, *r5, *r6;
    u8 i;
#ifndef RULES_HOST
    s16 bound;
#endif

    r0 = ROW(0);
    r1 = ROW(1);
    r2 = ROW(2);
    r3 = ROW(3);
    r5 = ROW(5);
    r6 = ROW(6);
#ifndef RULES_HOST
    bound = floor_y[scale];
#endif
    if (scale) {
        scale--;
    }
    if (count > 0x96) {
        count = 0x96;
    }
    for (i = 0; i < count; i++) {
        r0[i] = r1[i] = 0;
        r2[i] = (s16)r_range(0, (u16)spread) - (spread >> 1);
        r3[i] = (s16)r_range(0, (u16)spread) - (spread >> 1) - (spread >> (8 - falloff));
        r5[i] = (s16)r_range((u16)(0x400 / divisor), (u16)(0x800 / divisor));
        r6[i] = (s16)((u16)scale << 8);
    }
#ifndef RULES_HOST
    draw(8, count, (u8)(6 + scale), bound, ox, oy, table, 13);
#else
    (void)table;
    (void)ox;
    (void)oy;
#endif
}

/* AnimateEffect's burst (0EF3:00CD, after the view without the missile and the clock brought up to then: spellhit.c):
   on the CoCo the missile posted again (it is drawn in the mask), the mask made from the burst's row's first slot in
   the draw order (gDepthFirstDrawSlot); the burst from the slot's centre, 30h down, its colours by the missile's mode
   (gModeRampIndex, gAnimTable): rows 0 to 2 (the farthest first) 35 particles, smaller the farther, row 3 (the
   party's own) 50 */
void r_animate(u8 slot, u8 row, u8 mode)
{
    const s8 *table;
    s16 ox;
    u8 k;

#ifdef RULES_HOST
    k_burst(mode);
#else
    r_fpost();
    k_clrview();
    k_mask((u8)g_depth_first[row]);
#endif
    k = (u8)g_mode_ramp[mode];
    table = k == 0 ? g_anim0 : (k == 1 ? g_anim1 : g_anim2);
    ox = g_posx[slot] + 0x58;
    if (row < 3) {
        r_burst((u8)(3 - row), 0x93, 0x23, 0x14, 7, table, ox, 0x30);
    } else if (row == 3) {
        r_burst(0, 0x1CC, 0x32, 0x14, 4, table, ox, 0x30);
    }
}

/* RandomByte (1D8C:0000, src/E1D8C.ASM): the cone's own generator, three bytes (34h, 12h, 76h as the program starts:
   set at the first call, the rules' variables being zeroed) */
static u8 rb[3], rb_set;

static u8 random_byte(void)
{
    u8 a, c, c2;

    if (!rb_set) {
        rb[0] = 0x34;
        rb[1] = 0x12;
        rb[2] = 0x76;
        rb_set = 1;
    }
    c = (u8)((rb[0] >> 1) & 1);
    a = (u8)(rb[0] >> 2);
    c2 = (u8)(rb[2] >> 7);
    rb[2] = (u8)((rb[2] << 1) | c);
    c = (u8)(rb[1] >> 7);
    rb[1] = (u8)((rb[1] << 1) | c2);
    a = (u8)(a - rb[0] - (c ^ 1));
    rb[0] = (u8)((rb[0] >> 1) | ((a & 1) << 7));
    return (u8)(rb[0] ^ rb[1]);
}

/* AnimateConeOfCold (0EF3:2EBC), as CastConeOfCold (0EF3:18D8) calls it: 150 particles from the view's centre (58h,
   30h), each at a random reach on one of four edges (RandomByte), moving back across it, held a random number of
   passes first; drawn where the mask (the slots from the eighth place of the draw order) has nothing once 25 passes
   have gone, everywhere before; a pass each of the PC's frames. Not clipped to the view (as the PC's) */
void r_cone(void)
{
    s16 *r0, *r1, *r2, *r3, *r5, *r6, *r7;
    s16 radius, speed, total, step;
    u8 i, c;
    const s16 spread = 0x32 << 6;

#ifndef RULES_HOST
    r_fpost();
    k_clrview();
    k_mask(7);
#endif
    r0 = ROW(0);
    r1 = ROW(1);
    r2 = ROW(2);
    r3 = ROW(3);
    r5 = ROW(5);
    r6 = ROW(6);
    r7 = ROW(7);
    step = 0x0A;
    for (i = 0; i < 0x96; i++) {
        radius = (s16)r_range((u16)(spread >> 2), (u16)spread);
        speed = total = 0;
        while (total < radius) {
            speed += step;
            total += speed;
        }
        c = (u8)(random_byte() & 3);
        r0[i] = c == 0 || c == 2 ? 0x20 : (c == 1 ? total : -total);
        r1[i] = c == 1 || c == 3 ? 0x20 : (c == 0 ? total : -total);
        r2[i] = c == 0 || c == 2 ? speed : 0;
        r3[i] = c == 1 || c == 3 ? speed : 0;
        if (random_byte() & 1) {
            r2[i] = -r2[i];
            r3[i] = -r3[i];
        }
        r5[i] = (s16)r_range(0x400 / 0x64, 0x800 / 0x64);
        r6[i] = 0;
        r7[i] = (s16)r_range(0, 0x64 >> 2);
    }
#ifndef RULES_HOST
    draw(9, 0x96, 6, 0, 0x58, 0x30, g_cone_cols, 8);
#endif
}

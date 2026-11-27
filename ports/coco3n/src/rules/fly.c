/* fly.c: the things in flight drawn (step N5h, bank 3): src/EOV4.C DrawSlotProjectiles (ovl4:19C4), which
   DrawViewSlots (ovl4:1E18) runs for every slot after its monsters. Here the rules work out what it draws for the
   view the kernel is about to draw (the party's cell and facing, n1.asm's view cells) and post it in low RAM
   (F_LIST, src/rules/rules.inc): for each slot in order, each sprite's picture entry (I_PICS: the picture at its size,
   in the window), whether it is mirrored, its x and its y; the kernel adds them to the slot's draws after its
   monsters, clipped to the view (src/rules/rcom.asm's low code, copied to $0140 at the boot, which the slot pass
   calls). The pictures a level's pack lacks (THROWN's twelve rows, nslots.THROWN, and most items') are read into
   the pictures' cache first (src/kern/fx.asm, op 1). Posted after the rules' pass (r_press) and before a view the
   rules draw (k_view) while a thing flies, and by the kernel's draw when the party turned or moved since (the
   post's cell and facing, F_CELL and F_DIR). Proven against the PC's shots by tools/nfx.py flights. The host build
   draws nothing */
#include "rules.h"

#ifndef RULES_HOST
static u8 fxb[2];

/* the cache holds picture p (fx.asm mpic) */
static void want(u8 p)
{
    fxb[0] = 1;
    fxb[1] = p;
    k_fx(fxb);
}

static void fpost(void);

/* the view's cell `slot` for the party's cell and facing now (ds:199D: the kernel's view cells are its last draw's) */
static s16 vcell(u8 slot)
{
    return (s16)((*K_CELL + (s16)g_fly_vcell[(*K_DIR & 3) * 18 + slot]) & 0x3FF);
}

/* the post, and when a picture emptied the cache (F_EVICT: src/kern/fx.asm mevict), the floor's lists posted again
   (their pictures read again first) and the post again */
void r_fpost(void)
{
    fpost();
    if (*F_EVICT) {
        *F_EVICT = 0;
        r_post();
        fpost();
    }
}

static void fpost(void)
{
    struct Flight *arr[5];
    struct Flight *rec;
    u8 i, slot, n, d, k, p, fl, any, w, h, base, tile, kind, side;
    s16 cell, x, y;
    u16 ent;
    u8 *o;

    d = *K_DIR;
    any = 0;
    for (i = 0; i < 10; i++) {
        any |= (u8)(r_flights[i].active != 0);
    }
    *F_ANY = any;
    *F_CELL = *K_CELL;
    *F_DIR = d;
    n = 0;
    o = F_LIST;
    for (slot = 0; any && slot < 18; slot++) {
        cell = vcell(slot);
        tile = K_MAZE[(u16)cell * 4 + ((d + 2) & 3)];
        if (((u8 *)L_VMPSET)[tile] != 0 && !(K_FLAGS[tile] & 0x80)) {
            continue;
        }
        for (i = 0; i < 5; i++) {
            arr[i] = 0;
        }
        for (i = 0; i < 10; i++) {
            rec = &r_flights[i];
            if (rec->active != 0 && rec->cell == cell) {
                arr[(u8)g_fly_order[d * 5 + (rec->m06 & 3)]] = rec;
            }
        }
        for (i = 0; i < 5; i++) {
            rec = arr[i];
            if (rec == 0) {
                continue;
            }
            base = (u8)g_fly_rel[d * 4 + (rec->m06 & 3)];
            x = g_fly_x[slot * 4 + base];
            y = g_fly_y[(u8)g_fly_row[slot] * 4 + base];
            if (g_fly_frame[slot * 4 + base] < 0) {
                continue;
            }
            k = (u8)g_fly_frame[slot * 4 + base];
            if (rec->active == 1) {
                kind = (u8)g_icon_pic[(u8)G->items[rec->item].icon];
                side = rec->dir == d ? 0 : (rec->dir == (d ^ 2) ? 1 : 0xFF);
                if (side != 0xFF && g_fly_thrown[kind + side * 0x2D] != -1) {
                    p = (u8)(FLY_THROWN + g_fly_thrown[kind + side * 0x2D]);
                    fl = (u8)g_fly_flip[rec->dir * 4 + rec->m06];
                } else {
                    p = kind;
                    fl = (u8)(rec->dir == ((d + 1) & 3));
                }
                if (p >= 15) {                  /* ITEMS1's and THROWN's widths: gProjectileFixWidth's */
                    x += g_fly_fixx[k];
                }
            } else {
                p = (u8)(FLY_THROWN + rec->m0A);
                fl = (u8)g_fly_flip[rec->dir * 4 + rec->m06];
                if (rec->m0C & 0x40) {
                    w = g_fly_size[k * 2];
                    h = g_fly_size[k * 2 + 1];
                    x = g_posx[slot] + 0x58 - ((s16)w << 2);
                    y = 0x2C - (h >> 1);
                }
            }
            want(p);
            ent = I_PICS + (u16)p * 20 + k * 5;
            o[0] = slot;
            o[1] = (u8)(ent >> 8);
            o[2] = (u8)ent;
            o[3] = fl ? 0x80 : 0;
            o[4] = (u8)((u16)x >> 8);
            o[5] = (u8)(x & 0xFE);          /* DrawShapeClipped: x even */
            o[6] = (u8)((u16)y >> 8);
            o[7] = (u8)y;
            o += 8;
            n++;
        }
    }
    *F_N = n;
}

/* the harness's check (lua/n1.lua N1_FLIGHTS, H_RUL 132): ten things in flight from buf, 8 bytes each (active, the
   view slot of its cell, its quarter, its heading from the party's facing, the item, a spell's THROWN row, its
   flags), then the party's facing (left so: the harness's last set turns it back); the view drawn with them (and the flights' effect disarmed, so that none moves or lands before the shot,
   nor after: the clock's and monsters' checks start their own); buf then holds the ten records as the rules have them (tools/n1check.py models
   the shot from them). A buf of zeros leaves nothing in flight */
u16 r_ftest(u8 *buf)
{
    u8 i;
    struct Flight *rec;

    *K_DIR = buf[80];
    for (i = 0; i < 10; i++, buf += 8) {
        rec = &r_flights[i];
        r_zero((u8 *)rec, sizeof(struct Flight));
        rec->active = (s8)buf[0];
        rec->cell = vcell(buf[1]);
        rec->m06 = (s8)buf[2];
        rec->dir = (s8)((*K_DIR + buf[3]) & 3);
        rec->item = (s16)(((u16)buf[4] << 8) | buf[5]);
        rec->m0A = (s8)buf[6];
        rec->m0C = buf[7];
    }
    r_arm(1, 0);                                /* (they stay where they are: the flights' effect disarmed) */
    k_view(0);
    r_copy(buf - 80, (u8 *)r_flights, sizeof r_flights);
    return 0;
}

/* the harness's check of a burst (lua/n1.lua N1_BURSTS, H_RUL 133): buf the random state (two words), then the view
   slot of the missile's cell, its mode (the flight's item: gModeRampIndex), the pass to pause after (F_SNAP) and its
   THROWN row, the party's facing meanwhile (a slot of 0FFh: the cone instead): the
   missile put in flight 0, the view drawn without it, then AnimateEffect's burst (src/rules/burst.c r_animate); the
   flight then cleared. buf then holds the slot's row and the view's slot cell */
u16 r_btest(u8 *buf)
{
    struct Flight *rec;
    u8 slot, d;

    r_srand(((u16)buf[0] << 8) | buf[1], ((u16)buf[2] << 8) | buf[3]);
    d = *K_DIR;
    *K_DIR = buf[8];
    slot = buf[4];
    rec = &r_flights[0];
    r_zero((u8 *)r_flights, sizeof r_flights);
    rec->cell = slot == 0xFF ? 0 : vcell(slot);
    rec->item = buf[5];
    rec->m0A = (s8)buf[7];
    rec->dir = (s8)*K_DIR;
    *F_SNAP = buf[6];
    k_view(0);
    rec->active = 2;
    if (slot == 0xFF) {                         /* (Cone of Cold's: r_cone) */
        rec->active = 0;
        r_cone();
    } else {
        r_animate(slot, (u8)g_fly_row[slot], buf[5]);
    }
    *F_SNAP = 0;
    rec->active = 0;
    *K_DIR = d;
    k_view(0);
    buf[0] = slot == 0xFF ? 0 : (u8)g_fly_row[slot];
    return 0;
}
#endif

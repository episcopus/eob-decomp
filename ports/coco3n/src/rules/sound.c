/* sound.c (step N8a, bank 1): the game's sounds as the PC's front end makes them on the speaker card
   (src/E177D.C): PlaySound (177D:0070) starts the driver sound a game sound maps to (PCGAMESN.DAT's map, gsnd.c),
   none for a value from 96h; PlaySoundAtCell (177D:0106) starts the sound the call before it recorded (its QUIRK:
   one call late, as on the PC, so the map loop's PlaySoundDefault(0) each pass starts the pass's last), then records
   its own and its distance from the party; PlaySoundDefault (177D:00F3) is that at the party's cell. The speaker
   card has no volume: on the CoCo's DAC a sound has its distance's level, 2.95 dB a cell, as the DOS port's Tandy
   player gives the AdLib's fade (177D:01AF), and from 11 cells none (docs/PLAN.md 4.8). k_snd asks the kernel's
   player for it (src/kern/snd.inc S_REQ: the song's address in the player's page, S_LEV its level), which starts it
   at its next frame as StartSound (1948:0418) at the driver's next tick; of two asked for in a frame the louder,
   the later of two the same (the PC's driver: the last) */
#include "rules.h"
#include "state.h"

extern const u8 g_snd_map[120];
extern const u16 g_snd_song[67];

/* the DAC's value for the high half at each distance, 0 to 10 cells: 2 + 8A (the low half 2, src/kern/snd.inc
   SND_LOW), A 28 at 0 and 1 cell */
static const u8 g_snd_lev[11] = {2 + 8 * 28, 2 + 8 * 28, 2 + 8 * 20, 2 + 8 * 14, 2 + 8 * 10,
                                 2 + 8 * 7, 2 + 8 * 5, 2 + 8 * 4, 2 + 8 * 3, 2 + 8 * 2, 2 + 8 * 1};

u8 r_snd_cur;                                   /* gCurSound (ds:5E22): the driver sound recorded */
u8 r_snd_att;                                   /* gCurAttenuation (ds:5E24): its distance */
u32 r_amb_tick;                                 /* gNextRandomSoundTick (ds:FC5A) */

void k_snd(u8 song, u8 dist)
{
    u8 lev;

    if (dist > 10) {
        return;
    }
    lev = g_snd_lev[dist];
#ifdef RULES_HOST
    h_snd(song, dist);
    (void)lev;
#else
    if (*(u16 *)0x0069 != 0xFFFF && lev < *(u8 *)0x006E) {
        return;
    }
    *(u8 *)0x006E = lev;
    *(u16 *)0x0069 = g_snd_song[song];
#endif
}

/* gSoundOn (ds:80E6) as the camp's Preferences leave it: the kernel's P_PREFS bit 1 (src/kern/menu.asm), which r_sync
   sets from the save's and the save takes back. (The state's copy, G->options, changes only when the game is saved:
   the sounds went on after Preferences turned them off, after the host's second play) */
#define SOUND_ON (K_PARTY[195] & 2)

void r_play(u8 sound)
{
    u8 d;

#ifdef RULES_HOST
    h_call(0, sound, 0);
    r_sound_now(sound);                         /* (the PC's clock ran while its driver worked: level D's; the CoCo's
                                                   asking takes no time) */
#endif
    if (!SOUND_ON) {
        return;
    }
    d = g_snd_map[sound];
    if (d < 0x96) {
        k_snd((u8)(d & 0x7F), 0);
    }
}

void r_play_at(u8 sound, s16 cell)
{
#ifdef RULES_HOST
    h_call(1, sound, cell);
    r_sound_now(sound);
#endif
    if (!SOUND_ON) {
        return;
    }
    if (r_snd_cur) {
        k_snd((u8)(r_snd_cur & 0x7F), r_snd_att);
    }
    r_snd_att = cell ? r_distance(r_party_cell, cell) : 0;
    r_snd_cur = g_snd_map[sound];
}

void r_play_def(u8 sound)
{
    r_play_at(sound, r_party_cell);
}

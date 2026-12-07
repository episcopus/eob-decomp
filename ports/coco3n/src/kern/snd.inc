* snd.inc: the sound's direct page (step N8a: src/kern/snd.asm, the FIRQ; src/kern/sndp.asm, the player; the boot's
* measure, src/rules/rcom.asm calib). The direct page below $78 was Disk BASIC's; calib clears $00 to $77.
SND_PAGE        EQU     $19             the player's physical block (the levels' pool's last: nbake.py SND_ROOM)
SND_BASE        EQU     $6D44           where it runs, its block in slot 3 (the block window, BWINREG)
SND_BORDER      EQU     SND_BASE        the vertical border's part (from irq)
SPLIT_LINE      EQU     182             the split's line from the timeline's start (n1.asm's SPLIT_LINES 180 until N8,
*                                       its writes in line 121 of the guard lines 120 to 123, measured in MAME): the
*                                       frame's first expiry is at line 2, the samples every 3 lines from there
LAST_LINE       EQU     260             the frame's last expiry (sample 86); the next is the next frame's line 2
LA              EQU     $00             the FIRQ's two lists, a frame each (48 bytes: the first interval's count, then
LB              EQU     $30             the records, sndp.asm frame)
s_n             EQU     $60             the expiries to the next with records
s_lp            EQU     $61             word: the list's next record
s_ph            EQU     $63             word: the tone's phase
s_busy          EQU     $65             ptr.asm's stick has the DAC
s_mark          EQU     $66             1 from the frame's last expiry to the next frame's first (the border is between)
s_k             EQU     $67             the lines the GIME's timer counts beyond its count
s_syncs         EQU     $68             the timeline's starts (for the harness)
S_REQ           EQU     $69             word: a song asked for (the rules' k_snd): its address in the player's page;
*                                       $FFFF none
s_tph           EQU     $6B             word: the player's next tick, 12.4 lines from the next frame's start
s_frm           EQU     $6D             the frames the player built (for the harness)
S_LEV           EQU     $6E             its level (the DAC's value for the high half)
s_nst           EQU     $6F             the songs started (for the harness)
s_lb            EQU     $70             word: the list the player fills next (LA or LB)
s_f16           EQU     $72             word: F, the frame's lines (12.4)
s_wrap          EQU     $74             the count from the frame's last expiry to the next frame's first (F - 258 lines)
s_c3            EQU     $75             the counts of 3 lines, of 78 (the split to the last), of 180 (the first to the
s_c78           EQU     $76             split)
s_c180          EQU     $77
s_dac           EQU     $7C             the DAC's last sample (sfree gives it back after the stick's reads)
SND_LOW         EQU     $02             the tone's low half and silence: the DAC's bottom, the level a muted sound
*                                       has, so that muting it for the stick (sbusy) is no step (step N8, the host's
*                                       listening: a 60 Hz buzz from silence at the DAC's middle)
CAL1            EQU     $40             calib's measures, for the harness (words: the expiries in 8 frames at counts
CAL6            EQU     $42             1 and 6), in list B's room until it is first filled

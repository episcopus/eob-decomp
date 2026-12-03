/* save.c: Quit Game's ShutdownGame (step N7a, bank 3 since N9b, docs/PLAN.md 4.7). The camp's saving and loading: savef.c
   (bank 13) and camp.c; the members dropped: drop.c */
#include "rules.h"

/* ShutdownGame from Quit Game: the CoCo started again (Disk BASIC's cold start). From this bank, below $8000 and in a
   block below $3C (a block from $3C reads the ROM in the ROM mode), as the ROM mode puts the ROM over $8000 to $FEFF:
   interrupts off, the MMU's other slots as BASIC has them, the Multi-Pak's two selects on slot 4 again (step N7d2:
   boot1 put the I/O select on the IDE card's slot 1, so Disk BASIC's floppy reads went to the card: ?IO ERROR at the
   next LOADM), $71 cleared (a cold start), the ROM mapped, a 6309 back in the 6809's mode (k_cpu, boot1.asm: Disk
   BASIC's NMI handler drops a 6809's frame, poolrad's port's step 8.9h; LDMD #0, whose bytes CMOC's assembler is
   given), through the reset vector. (Step N9a) On a card for HDB-DOS both selects go to the SuperIDE's slot instead
   (scripts/n1.sh card IDE_SLOT=n: MPI_QUIT, as boot1.asm's MPI_RUN), whose ROM is HDB-DOS: Quit Game ends at HDB-DOS's
   OK. (Release 1.0) From a CoCo SDC (SDC_QUIT) the Multi-Pak is left alone, and "EO" at $0E10 (a graphics page BASIC's
   cold start does not clear) tells AUTOEXEC.BAS (tools/sdcimg.py), which the cold start runs again, to stop at BASIC's
   OK instead of starting the game */
#ifndef MPI_QUIT
#define MPI_QUIT 51                             /* $33 */
#endif
void r_quit(void)
{
#ifdef RULES_HOST
    k_quit = 1;
#else
    asm {
        orcc    #$50
        clr     $FF91
        lda     #$38
        sta     $FFA0
        inca
        sta     $FFA1
        inca
        sta     $FFA2
        lda     #$3C
        sta     $FFA4
        inca
        sta     $FFA5
        inca
        sta     $FFA6
        inca
        sta     $FFA7
#ifdef SDC_QUIT
        ldd     #$454F
        std     $0E10
#else
        lda     #MPI_QUIT
        sta     $FF7F
#endif
        clr     $0071
        sta     $FFDE
        tst     $007D
        beq     *+5
        fcb     $11,$3D,$00
        jmp     [$FFFE]
    }
#endif
}


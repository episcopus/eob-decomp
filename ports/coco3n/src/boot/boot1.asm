* boot1.asm (from ports/coco3, step C9c, unchanged): the CoCo's start from the card (step C9c). A tiny program that Disk BASIC loads from a disk
* (LOADM"BOOT":EXEC; scripts/c9boot.sh makes BOOT.DSK; HDB-DOS on the SuperIDE reads the same file from a drive on
* the CompactFlash): it takes the machine over, reads the game's resident part
* (GAME.BIN, a DECB binary) and the arena's start image (START.IMG) from the IDE card and enters the game
* where boot.asm does. Nothing else loads the game: no harness writes memory.
*
* The card is the image of tools/card.py from sector 0: sector 1 is the directory, whose first entry is
* GAME.BIN and the second START.IMG (a name, the first sector from the image's, the length, the room in
* sectors, flags; 32 bytes, the numbers big-endian). START.IMG's first sector is a header: the number of
* blocks and each one's physical block; then 16 sectors a block, in that order, each to the physical block
* through the data window (slot 6, $C000).
        INCLUDE rt.inc

BUF             EQU     $7200           a sector: the directory, then START.IMG's header
TMP             EQU     $8000           GAME.BIN as the card has it (all-RAM mode: the RAM under the ROM)

        SECTION start
        EXPORT  boot1
        IMPORT  ide_init
        IMPORT  ide_read
boot1   orcc    #$50
        lds     #$7BF0
        clra
        tfr     a,dp
        sta     $FFD9                   1.79 MHz
        lda     $FF01                   the interrupt sources off, as boot.asm
        anda    #$FE
        sta     $FF01
        lda     $FF03
        anda    #$FE
        sta     $FF03
        lda     $FF21
        anda    #$FE
        sta     $FF21
        lda     $FF23
        anda    #$FE
        sta     $FF23
        lda     $FF00
        lda     $FF02
        lda     $FF20
        lda     $FF22
        clr     $FF92
        clr     $FF93
        lda     $FF92
        lda     $FF93
        sta     $FFDF                   all-RAM mode
        clr     $FF40                   the floppy drive's motor off (Disk BASIC left it on; nothing there without a controller)
        lda     #$30                    a Multi-Pak: the IDE in slot 1 for $FF40-$FF5F, the ROM slot 4 as it was (nothing there without one)
        sta     $FF7F
        lda     #$4C                    GIME mode, MMU on, constant page at $FE00
        sta     $FF90
        clr     $FF91                   task 0
        ldd     #$3839
        std     $FFA0
        ldd     #$3A3B
        std     $FFA2
        ldd     #$3C3D
        std     $FFA4
        ldd     #$3E3F
        std     $FFA6
        lbsr    ide_init
        lbcs    fail
        clr     <ide_lba                the directory, sector 1
        clr     <ide_lba+1
        lda     #1
        sta     <ide_lba+2
        ldx     #BUF
        ldb     #1
        lbsr    ide_read
        lbcs    fail
        lda     BUF+32+13               START.IMG's first sector (the low three bytes)
        sta     simg
        ldd     BUF+32+14
        std     simg+1
        lda     BUF+13                  GAME.BIN: its sectors into TMP
        sta     <ide_lba
        ldd     BUF+14
        std     <ide_lba+1
        ldb     BUF+21
        ldx     #TMP
        lbsr    ide_read
        lbcs    fail
        ldx     #TMP                    its blocks: 00 len addr data, then FF 0000 entry
@rec    lda     ,x+
        bne     @end
        ldd     ,x++
        ldu     ,x++
        tfr     d,y
@cp     lda     ,x+
        sta     ,u+
        leay    -1,y
        bne     @cp
        bra     @rec
@end    ldd     2,x
        std     entry
        lda     simg                    START.IMG's header
        sta     <ide_lba
        ldd     simg+1
        std     <ide_lba+1
        ldx     #BUF
        ldb     #1
        lbsr    ide_read
        lbcs    fail
        ldx     #BUF
        lda     ,x+
        sta     cnt
        stx     plist
        ldd     <ide_lba+1              the blocks follow the header
        addd    #1
        std     <ide_lba+1
        bcc     @blk
        inc     <ide_lba
@blk    ldx     plist
        lda     ,x+
        stx     plist
        sta     $FFA6                   the physical block in slot 6
        ldx     #$C000
        ldb     #16
        lbsr    ide_read
        lbcs    fail
        ldd     <ide_lba+1
        addd    #16
        std     <ide_lba+1
        bcc     @n
        inc     <ide_lba
@n      dec     cnt
        bne     @blk
        lda     #$3E
        sta     $FFA6                   slot 6 as it was
        jmp     [entry]
fail    clr     $FFD8
@h      bra     @h

entry   RMB     2
simg    RMB     3
plist   RMB     2
cnt     RMB     1
        ENDSECTION

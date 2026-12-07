* boot1.asm (from ports/coco3, step C9c): the CoCo's start from the card. A tiny program that Disk BASIC loads from a disk
* (LOADM"BOOT":EXEC; scripts/n1.sh makes BOOT.DSK; HDB-DOS on the SuperIDE reads the same file from a drive on
* the CompactFlash): it takes the machine over, reads the game's resident part
* (GAME.BIN, a DECB binary) and the arena's start image (START.IMG) from the IDE card and enters the game
* where boot.asm does. Nothing else loads the game: no harness writes memory.
*
* The card is the image of tools/card.py from sector 0: sectors 1 and 2 are the directory, whose first entry is
* GAME.BIN and the second START.IMG (a name, the first sector from the image's, the length, the room in
* sectors, flags; 32 bytes, the numbers big-endian). START.IMG's first sector is a header: the number of
* blocks and each one's physical block; then 16 sectors a block, in that order, each to the physical block
* through the data window (slot 6, $C000).
*
* The start's screen (after the host's first play, as poolrad's port's step 8.9i): LOADM shows BOOT.BIN's first record,
* a title on BASIC's text screen (tools/nboot.py). Here, before anything changes, a test that this is a CoCo 3 with
* 512 KB, else a message through BASIC and back to it; a Hitachi 6309 is put in its native mode; then a text screen of
* the GIME's in colour (src/kern/splash.inc): what was found, and a bar that the reads move, to the intro's first
* picture (src/kern/intro.asm ends it). START.IMG's screens ($30 to $37) are not read when the card has the intro:
* its op stream fills them and its end reads them back, so the loading screen lives in block $37.
        INCLUDE rt.inc
        INCLUDE splash.inc
        INCLUDE version.inc             (release 1.0) the version's text, VERTXT (scripts/n1.sh, from VERSION)
* (step N9a) The Multi-Pak's slots ($FF7F: the ROM's in bits 5 and 4, the I/O's in 1 and 0): the emulators' boot disk
* has the IDE in slot 1 and Disk BASIC's ROM in slot 4, $30; a card for HDB-DOS (scripts/n1.sh card IDE_SLOT=n) both
* on the SuperIDE's slot, so that HDB-DOS's ROM is there again after Quit Game (src/rules/save.c MPI_QUIT)
        IFNDEF  MPI_RUN
MPI_RUN         EQU     $30
        ENDC

BUF             EQU     $7200           two sectors: the directory; then INTRO.DAT's header, START.IMG's
TMP             EQU     $8000           GAME.BIN as the card has it (all-RAM mode: the RAM under the ROM)
SPL             EQU     $A000           the loading screen's block, in slot 5 while boot1 runs
F_INTRO         EQU     21              INTRO.DAT's entry in the directory (src/rules/startc.c)

        SECTION start
        EXPORT  boot1
        IMPORT  ide_init
        IMPORT  ide_read
boot1   orcc    #$50
*       A CoCo 3 with 512 KB? With BASIC's map in place, the MMU's slot 4 ($8000) points at four blocks 128 KB apart and
*       a byte goes to each: on a CoCo 1 or 2 (no MMU) they are all the same byte, on a CoCo 3 with 128 KB the blocks
*       repeat every 16. (poolrad's port's boot.asm, step 8.9i, which ran it on a stock CoCo 3)
        sta     $FFDF                   all-RAM mode
        ldx     #t_512
        ldb     #4
        lbsr    probe
        lbne    nomem
        ldb     #$3C
        stb     $FFA4                   BASIC's block in slot 4 again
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
        clr     $FF40                   the floppy drive's motor off (Disk BASIC left it on; nothing there without a controller)
        IFNDEF  SDC                     (release 1.0) the SDC's slot is the one this was loaded from: left as it is
        lda     #MPI_RUN                a Multi-Pak: the IDE's slot for $FF40-$FF5F (nothing there without one)
        sta     $FF7F
        ENDC
*       A Hitachi 6309 runs in its native mode: the same instructions in fewer cycles. The test: W set to $1234 (TFR D,W,
*       which a 6809, with no W, ignores), then read back (TFR W,Y: $FFFF on a 6809). Poolrad's step 8.9h read W alone,
*       taking it to be 0 after the reset: XRoar's 6309 powers up with W = $FFFF, and that test took it for a 6809.
        ldd     #$1234
        fcb     $1F,$06                 TFR D,W
        ldy     #0
        fcb     $1F,$62                 TFR W,Y
        cmpy    #$1234
        bne     @c9
        fcb     $11,$3D,$01             LDMD #1: native mode
        inc     cpu
@c9     lda     cpu                     (for the kernel and the rules: k_cpu, which their clears of the direct page keep)
        sta     <k_cpu
        lda     #$CC                    MMU on, BASIC's video still, constant page at $FE00
        sta     $FF90
        clr     $FF91                   task 0: BASIC's blocks, and the loading screen's in slot 5
        ldd     #$3839
        std     $FFA0
        ldd     #$3A3B
        std     $FFA2
        ldd     #$3C37
        std     $FFA4
        ldd     #$3E3F
        std     $FFA6
        lbsr    screen
        lbsr    ide_init
        bcc     @ok
        ldy     #l_noide
        lbsr    puts
        lbra    stop
@ok     ldy     #l_ide8
        IFNDEF  SDC
        tst     <ide_mode
        bne     @m
        ldy     #l_ide16
        ENDC
@m      lbsr    puts
        clr     <ide_lba                the directory, sectors 1 and 2
        clr     <ide_lba+1
        lda     #1
        sta     <ide_lba+2
        ldx     #BUF
        ldb     #2
        lbsr    ide_read
        lbcs    fail
        ldd     BUF                     (step N9a) the directory's first name is GAME.BIN: else the card has no game where
        cmpd    #$4741                  "GA": this build looks (CARD_BASEH, CARD_BASEL: src/kern/ide.asm)
        bne     @nd
        ldd     BUF+2
        cmpd    #$4D45                  "ME"
        beq     @gd
@nd     ldy     #l_nodat
        lbsr    puts
        lbra    stop
@gd     ldd     #2                      the sectors to the intro's first picture: these
        std     tot
        lda     BUF+F_INTRO*32+22       the intro on the card: its header's blocks, and the screens are not read
        anda    #1
        sta     intro
        beq     @ni
        lda     BUF+F_INTRO*32+13
        sta     <ide_lba
        ldd     BUF+F_INTRO*32+14
        std     <ide_lba+1
        ldx     #BUF+1024
        ldb     #1
        lbsr    ide_read
        lbcs    fail
        ldb     BUF+1024+6              the op stream's blocks and the sound's (intro.asm H_OPSN, H_SNDN)
        addb    BUF+1024+9
        lda     #16
        mul
        addd    #1+17+16+1              this header, the kernel's saved game (n1.asm lsave), the player, its header
        addd    tot
        std     tot
@ni     lda     BUF+32+13               START.IMG's first sector (the low three bytes)
        sta     simg
        ldd     BUF+32+14
        std     simg+1
        lda     BUF+13                  GAME.BIN: its sectors into TMP
        sta     <ide_lba
        ldd     BUF+14
        std     <ide_lba+1
        ldb     BUF+21
        stb     gsec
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
        ldx     #BUF                    the blocks it will read: 16 sectors each
        ldb     ,x+
        stb     cnt
        stx     plist
@t      lda     ,x+
        lbsr    skip
        beq     @s
        ldd     tot
        addd    #16
        std     tot
@s      dec     cnt
        bne     @t
        ldb     gsec                    with GAME.BIN and START.IMG's header: the bar's sectors a cell, (tot + 31) / 32
        clra
        addd    #1+31
        addd    tot
        lsra
        rorb
        lsra
        rorb
        lsra
        rorb
        lsra
        rorb
        lsra
        rorb
        stb     SPL+SP_K
        ldd     #$5350                  "SP": the bar runs
        std     SPL+SP_MAG
        clr     SPL+SP_CNT
        clr     SPL+SP_N
        ldb     gsec                    the reads so far: the directory, the intro's header, GAME.BIN, START.IMG's
        addb    #2+1
        tst     intro
        beq     @b0
        incb
@b0     lbsr    sbump
        lda     BUF                     the block count again
        sta     cnt
        ldd     <ide_lba+1              the blocks follow the header
        addd    #1
        std     <ide_lba+1
        bcc     @blk
        inc     <ide_lba
@blk    ldx     plist
        lda     ,x+
        stx     plist
        lbsr    skip
        beq     @nx
        sta     $FFA6                   the physical block in slot 6
        ldx     #$C000
        ldb     #16
        lbsr    ide_read
        lbcs    fail
        ldb     #16
        lbsr    sbump
@nx     ldd     <ide_lba+1
        addd    #16
        std     <ide_lba+1
        bcc     @n
        inc     <ide_lba
@n      dec     cnt
        bne     @blk
        tst     cpu                     a 6309: its versions of the busiest copies over the 6809's (src/boot/p6309.asm)
        beq     @go
        lbsr    p63
@go     lda     #$3E
        sta     $FFA6                   slot 6 as it was
        lda     #$3D
        sta     $FFA5                   and slot 5
        jmp     [entry]

* p63: the 6309's patches (p6309.bin: src/boot/p6309.asm, its DECB records; tools/n6309.py list): each written
* through slot 6 into the block that holds its address while the game runs (places: the first address, the one past
* the last, the block, the block's address)
p63     ldx     #pbin
@r      lda     ,x+
        bne     @e
        ldd     ,x++                    the length
        std     plen
        ldd     ,x++                    the address
        ldy     #places
@p      cmpd    ,y
        blo     @nx
        cmpd    2,y
        blo     @f
@nx     leay    7,y
        bra     @p
@f      subd    5,y
        addd    #$C000
        tfr     d,u
        lda     4,y
        sta     $FFA6
        ldy     plen
@c      lda     ,x+
        sta     ,u+
        leay    -1,y
        bne     @c
        bra     @r
@e      rts

places  FDB     $E000,$FE00             the kernel
        FCB     $3F
        FDB     $E000
        FDB     $3800,$4000             its banked code (tools/bank.py BANKS): the text's and the pointer's
        FCB     $2A
        FDB     $2000
        FDB     $4000,$4900             the inventory's
        FCB     $29
        FDB     $4000
        FDB     $4900,$5000             the effects'
        FCB     $2F
        FDB     $4000
        FDB     $5340,$6000             the camp menu's
        FCB     $28
        FDB     $4000
        FDB     $8000,$A000             the rules' common bank (tools/nrules.py BANKS "com")
        FCB     $1F
        FDB     $8000
        FDB     $FFFF,$FFFF             (tools/n6309.py refused any other place)

pbin    INCLUDEBIN p6309.bin

* skip: A = a block of START.IMG: Z set when it is not read (a screen's, and the intro is on the card)
skip    tst     intro
        beq     @r
        cmpa    #$30
        blo     @r
        cmpa    #$37
        bhi     @r
        orcc    #4
        rts
@r      andcc   #$FB
        rts

* sbump: B sectors more were read: the bar's cells for them
sbump   addb    SPL+SP_CNT
@l      cmpb    SPL+SP_K
        blo     @x
        subb    SPL+SP_K
        lda     SPL+SP_N
        cmpa    #SPL_W
        bhs     @l
        inc     SPL+SP_N
        lsla
        ldx     #SPL+SPL_BAR+1
        pshs    b
        ldb     #A_FULL
        stb     a,x
        puls    b
        bra     @l
@x      stb     SPL+SP_CNT
        rts

fail    ldy     #l_err
        lbsr    puts
stop    clr     $FFD8
@h      bra     @h

* screen: the loading screen drawn in its block (slot 5), its colours, then the GIME's text mode on it: 40 by 24
* cells with attributes, 8 lines a row
screen  ldx     #SPL
        ldd     #$2008                  a space, white on black
@c      std     ,x++
        cmpx    #SPL+1920
        blo     @c
        clr     SPL+SP_MAG              (the bar not running yet)
        ldx     #SPL+SPL_BAR+1          the bar's cells to do
        ldb     #SPL_W
        lda     #A_TODO
@b      sta     ,x++
        decb
        bne     @b
        ldy     #l_head
        bsr     puts
        ldy     #l_6809
        tst     cpu
        beq     @p
        ldy     #l_6309
@p      bsr     puts
        ldx     #pal
        ldu     #$FFB0
@k      lda     ,x+
        sta     ,u+
        cmpu    #$FFC0
        blo     @k
        ldd     #$0305                  text, 8 lines a row; 192 lines, 40 cells with attributes
        std     $FF98
        clr     $FF9A                   the border black
        clr     $FF9C
        ldd     #SPL_VOFF
        std     $FF9D
        clr     $FF9F
        lda     #$4C                    the GIME's own video
        sta     $FF90
        rts

* puts: Y -> texts: the cell's offset (a word, $FFFF ends), the attribute, the characters to a 0
puts    ldx     ,y++
        cmpx    #$FFFF
        beq     @e
        leax    SPL,x
        lda     ,y+
@c      ldb     ,y+
        beq     puts
        stb     ,x+
        sta     ,x+
        bra     @c
@e      rts

* (the GIME's RGB: bits 5 to 0 R1 G1 B1 R0 G0 B0) cells: 0 black, 1 dark grey, 2 gold; characters: 9 white, 10 gold,
* 11 light grey, 12 light blue, 13 red
pal     fcb     $00,$07,$34,$00,$00,$00,$00,$00
        fcb     $00,$3F,$34,$38,$1D,$24,$12,$00

T_WHITE EQU     $08
T_GOLD  EQU     $10
T_GREY  EQU     $18
T_BLUE  EQU     $20
T_RED   EQU     $28

l_head  fdb     3*80+10*2
        fcb     T_GOLD
        fcc     "Eye of the Beholder"
        fcb     0
        fdb     5*80+12*2
        fcb     T_BLUE
        fcc     "Color Computer 3"
        fcb     0
        fdb     22*80+4*2
        fcb     T_GREY
        VERTXT
        fcb     0
        fdb     9*80+4*2
        fcb     T_GREY
        fcc     "Computer"
        fcb     0
        fdb     9*80+15*2
        fcb     T_WHITE
        fcc     "Color Computer 3, 512K"
        fcb     0
        fdb     11*80+4*2
        fcb     T_GREY
        fcc     "Processor"
        fcb     0
        fdb     13*80+4*2
        fcb     T_GREY
        fcc     "Storage"
        fcb     0
        fdb     17*80+4*2
        fcb     T_GREY
        fcc     "Loading"
        fcb     0
        fdb     $FFFF
l_6809  fdb     11*80+15*2
        fcb     T_WHITE
        fcc     "Motorola 6809"
        fcb     0
        fdb     $FFFF
l_6309  fdb     11*80+15*2
        fcb     T_WHITE
        fcc     "Hitachi 6309 (native)"
        fcb     0
        fdb     $FFFF
        IFDEF   SDC
l_ide8  fdb     13*80+15*2
        fcb     T_WHITE
        fcc     "CoCo SDC"
        fcb     0
        fdb     $FFFF
l_noide fdb     13*80+15*2
        fcb     T_RED
        fcc     "no CoCo SDC answers"
        fcb     0
        fdb     $FFFF
        ELSE
l_ide8  fdb     13*80+15*2
        fcb     T_WHITE
        fcc     "IDE, 8-bit transfers"
        fcb     0
        fdb     $FFFF
l_ide16 fdb     13*80+15*2
        fcb     T_WHITE
        fcc     "IDE, 16-bit transfers"
        fcb     0
        fdb     $FFFF
l_noide fdb     13*80+15*2
        fcb     T_RED
        fcc     "no IDE card answers"
        fcb     0
        fdb     $FFFF
        ENDC
l_nodat fdb     17*80+4*2
        fcb     T_RED
        IFDEF   SDC
        fcc     "Mount EOB.DSK as drive 0"
        ELSE
        fcc     "No game data at this card's place"
        ENDC
        fcb     0
        fdb     $FFFF
l_err   fdb     17*80+4*2
        fcb     T_RED
        fcc     "Loading failed: card read error"
        fcb     0
        fdb     $FFFF

* probe: X -> pairs (block, byte), B pairs. Each block is mapped into slot 4 and its byte written at $8000, then every block is
* read back; Z is set when every one holds its own byte.
probe   pshs    b,x
        ldy     #$8000
        ldb     ,s
        ldx     1,s
@w      lda     ,x+
        sta     $FFA4
        lda     ,x+
        sta     ,y
        decb
        bne     @w
        ldb     ,s
        ldx     1,s
@r      lda     ,x+
        sta     $FFA4
        lda     ,x+
        cmpa    ,y
        bne     @x
        decb
        bne     @r
@x      puls    b,x,pc

t_512   fcb     $00,$21,$10,$41,$20,$61,$30,$81     four blocks 128 KB apart: a 512 KB machine has all of them

* nomem: not a CoCo 3 with 512 KB: BASIC's slot, its ROM mode and its screen again, the message through its own output
* routine, and back to it (EXEC called boot1: the stack is BASIC's)
nomem   ldb     #$3C
        stb     $FFA4
        sta     $FFDE                   ROM mode: BASIC again
        clr     <$6F                    the device is the screen
        ldx     #$0400                  the text screen cleared, BASIC's cursor at its top
        lda     #$60
@k      sta     ,x+
        cmpx    #$0600
        bne     @k
        ldx     #$0400
        stx     <$88
        ldx     #m_mem
@l      lda     ,x+
        beq     @d
        jsr     [$A002]
        bra     @l
@d      lda     #13
        jsr     [$A002]
        andcc   #$AF
        rts

m_mem   fcc     "EYE OF THE BEHOLDER NEEDS"
        fcb     13
        fcc     "A COCO 3 WITH 512K RAM"
        fcb     0

entry   RMB     2
simg    RMB     3
plist   RMB     2
cnt     RMB     1
gsec    RMB     1
tot     RMB     2
intro   RMB     1
plen    RMB     2
cpu     FCB     0
        ENDSECTION

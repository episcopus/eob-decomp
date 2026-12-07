* ide.asm (from ports/coco3, step C5g, unchanged): sectors from an IDE interface by programmed I/O (step C5g), for the bank loader (far.asm).
* The Glenside IDE and the Cloud-9 SuperIDE, at $FF50 as shipped (assembled with --define=IDE_ADDR=n
* for another base); XRoar's `-cart ide` and MAME's `-ext ide` are the Glenside. Adapted from the
* driver of the poolrad port (its src/engine/ide_xfer.asm), whole 512-byte sectors; the writes and
* the C entries card_read and card_write are step C6c's (the game's files, src/engine/files.c).
* The registers:
*   +0 data   +1 error (read) / features (write)   +2 sector count   +3 LBA 7..0   +4 LBA 15..8
*   +5 LBA 23..16   +6 device ($E0: the master, LBA mode)   +7 status (bit 7 busy, bit 6 ready, bit 3
*   data request, bit 0 error) / command   +8 the latch: the high byte of a word
* Two ways to read a sector (ide_mode, from ide_init):
*   0  words: a read of +0 gives the low byte and latches the high byte, read from +8
*   1  bytes: SET FEATURES $01 (8 bit transfers) was accepted; every read of +0 is the next byte
* A write is the same the other way: words, the high byte to the latch (+8) and then the low byte to
* +0, which sends both; bytes, every write of +0 the next byte.
* Interrupts stay as the caller has them (the runtime's programs run masked).
        INCLUDE rt.inc
        IFNDEF  IDE_ADDR
IDE_ADDR        EQU     $FF50
        ENDC
D_DATA          EQU     IDE_ADDR
D_FEAT          EQU     IDE_ADDR+1
D_CNT           EQU     IDE_ADDR+2
D_LBA0          EQU     IDE_ADDR+3
D_LBA1          EQU     IDE_ADDR+4
D_LBA2          EQU     IDE_ADDR+5
D_HEAD          EQU     IDE_ADDR+6
D_CMD           EQU     IDE_ADDR+7
D_LATCH         EQU     IDE_ADDR+8
* (step N9a) The card's base: the card sector of the image's sector 0, added to every sector read or written (setlba). 0
* on the emulators' cards; on a CompactFlash card that HDB-DOS also uses, the first sector of the HDB-DOS virtual drive
* after the boot drive (scripts/n1.sh card: CARD_BASEH, the bits 23 to 16, and CARD_BASEL, the bits 15 to 0)
        IFNDEF  CARD_BASEH
CARD_BASEH      EQU     0
CARD_BASEL      EQU     0
        ENDC

        SECTION code
        EXPORT  ide_init
        EXPORT  ide_read
        EXPORT  ide_write
        EXPORT  _card_read
        EXPORT  _card_write
        EXPORT  _card_init

* ide_init: the master in LBA mode, 8 bit transfers if the card takes them. Carry clear: ready (B = 0);
* set: B = the status it stayed at (no interface, no card). Takes D, X, Y.
ide_init
        clr     <ide_mode
        lda     #$E0
        sta     D_HEAD
        lbsr    ready
        bcs     @x
        lda     #$01                    SET FEATURES: 8 bit transfers
        sta     D_FEAT
        lda     #$EF
        sta     D_CMD
        lbsr    ready
        bcs     @x
        ldb     D_CMD
        andb    #1
        bne     @w                      refused: words through the latch
        inc     <ide_mode
@w      clrb
@x      rts

* ide_read: B sectors (1 to 255) from LBA ide_lba (3 bytes, big-endian) to X. Carry clear: done, X past
* the data; set: B = the status (the error bit, or $80: busy too long). Takes D, X, Y.
ide_read
        pshs    b
        lbsr    ready
        lbcs    @e
        lda     #$E0
        sta     D_HEAD
        lda     ,s
        sta     D_CNT
        lbsr    setlba
        lda     #$20                    READ SECTORS
        sta     D_CMD
@s      lbsr    drq
        lbcs    @e
        ldy     #32                     512 bytes, 16 a turn
        tst     <ide_mode
        bne     @b
@wl     lda     D_DATA                  words: the low byte, then the latched high byte
        ldb     D_LATCH
        std     ,x++
        lda     D_DATA
        ldb     D_LATCH
        std     ,x++
        lda     D_DATA
        ldb     D_LATCH
        std     ,x++
        lda     D_DATA
        ldb     D_LATCH
        std     ,x++
        lda     D_DATA
        ldb     D_LATCH
        std     ,x++
        lda     D_DATA
        ldb     D_LATCH
        std     ,x++
        lda     D_DATA
        ldb     D_LATCH
        std     ,x++
        lda     D_DATA
        ldb     D_LATCH
        std     ,x++
        leay    -1,y
        bne     @wl
        bra     @n
h63ide          EQU     *               (boot1's own copy, IDE_6309, interrupts masked: a TFM; the kernel's: no patch, p6309.asm)
        IFDEF   IDE_6309                (boot1's copy, assembled --6309: on a 6309 the sector by TFM, as the patch)
        tst     <k_cpu
        beq     @b
        ldy     #D_DATA
        ldw     #512
        tfm     y,x+
        bra     @n
        ENDC
@b      lda     D_DATA                  bytes: two reads of the data register, one store
        ldb     D_DATA
        std     ,x++
        lda     D_DATA
        ldb     D_DATA
        std     ,x++
        lda     D_DATA
        ldb     D_DATA
        std     ,x++
        lda     D_DATA
        ldb     D_DATA
        std     ,x++
        lda     D_DATA
        ldb     D_DATA
        std     ,x++
        lda     D_DATA
        ldb     D_DATA
        std     ,x++
        lda     D_DATA
        ldb     D_DATA
        std     ,x++
        lda     D_DATA
        ldb     D_DATA
        std     ,x++
        leay    -1,y
        bne     @b
h63idee         EQU     *
@n      dec     ,s
        lbne    @s
        puls    b
        clrb
        rts
@e      leas    1,s
        rts

* setlba: ide_lba plus the card's base (CARD_BASEH, CARD_BASEL) to the LBA registers. Takes D.
setlba  ldd     <ide_lba+1
        addd    #CARD_BASEL
        stb     D_LBA0
        sta     D_LBA1
        lda     <ide_lba
        adca    #CARD_BASEH
        sta     D_LBA2
        rts

* ide_write: one sector from X to LBA ide_lba. Carry clear: written, X past the data; set: B = the
* status. Takes D, X, Y.
ide_write
        lbsr    ready
        bcs     @e
        lda     #$E0
        sta     D_HEAD
        lda     #1
        sta     D_CNT
        lbsr    setlba
        lda     #$30                    WRITE SECTORS
        sta     D_CMD
        lbsr    drq
        bcs     @e
        ldy     #128                    512 bytes, 4 a turn
        tst     <ide_mode
        bne     @b
@wl     ldd     ,x++                    words: the second byte (the high one) to the latch first
        stb     D_LATCH
        sta     D_DATA
        ldd     ,x++
        stb     D_LATCH
        sta     D_DATA
        leay    -1,y
        bne     @wl
        bra     @d
@b      ldd     ,x++
        sta     D_DATA
        stb     D_DATA
        ldd     ,x++
        sta     D_DATA
        stb     D_DATA
        leay    -1,y
        bne     @b
@d      lbsr    ready                   the card has the sector: not busy, no error
        bcs     @e
        ldb     D_CMD
        bitb    #1
        bne     @f
        clrb
        rts
@f      orcc    #1
@e      rts

* u8 card_init(void): 0 the card answers (ide_init), else its status
_card_init
        pshs    y
        jsr     ide_init
        puls    y,pc

* u8 card_read(u8 *buf, u32 lba), u8 card_write(const u8 *buf, u32 lba): one sector; 0, or the card's
* status (CMOC: buf at 2,S, the long big-endian at 4,S; B the result; U and Y kept)
_card_read
        pshs    y
        bsr     lba
        jsr     ide_read
        puls    y,pc
_card_write
        pshs    y
        bsr     lba
        jsr     ide_write
        puls    y,pc
lba     ldd     10,s                    (the return here, Y, the return to the caller: buf at 6,S, the
        std     <ide_lba+1              long at 8,S, its low three bytes the sector)
        lda     9,s
        sta     <ide_lba
        ldx     6,s
        ldb     #1
        rts

* (carry clear) not busy and ready; (carry set) B = the status it stayed at, about 2 s. Keeps X
ready   pshs    x
        ldy     #3
@o      ldx     #0
@i      ldb     D_CMD
        andb    #$C0
        cmpb    #$40
        beq     @ok
        leax    -1,x
        bne     @i
        leay    -1,y
        bne     @o
        ldb     D_CMD
        orb     #$80                    (a status of 0 would read as success)
        orcc    #1
        puls    x,pc
@ok     clrb
        puls    x,pc

* (carry clear) a data request; (carry set) B = the status: the error bit, or $80 when it stayed busy. Keeps X
drq     pshs    x
        ldy     #3
@o      ldx     #0
@i      ldb     D_CMD
        bmi     @bsy
        bitb    #1
        bne     @err
        bitb    #8
        bne     @ok
@bsy    leax    -1,x
        bne     @i
        leay    -1,y
        bne     @o
        ldb     #$80
@err    orcc    #1
        puls    x,pc
@ok     clrb
        puls    x,pc
        ENDSECTION

* sdc.asm (release 1.0): the card's sectors from a CoCo SDC, in the place of ide.asm (the same exports; scripts/n1.sh sdc
* assembles this file into ide.o and ideb.o). The CoCo SDC's command mode, as the poolrad port's driver has it (its step
* 8.10b, src/engine/sdc.asm):
*   $FF40  control latch: $43 turns command mode on, 0 off
*   $FF48  command (write), status (read): bit 0 busy, bit 1 ready for a transfer, bit 7 failed
*   $FF49  the sector number's bits 23..16; $FF4A:$FF4B bits 15..0, and in a transfer the two data registers, a word
*          at $FF4A two bytes
*   $80 + drive reads a sector of 256 bytes, $A0 + drive writes one
* The image is the file mounted as drive 0 (tools/sdcimg.py): a disk of 35 tracks that Disk BASIC reads (BOOT.BIN and
* AUTOEXEC.BAS), 630 sectors of 256 bytes, then the card image (tools/card.py, "EOBK"), whose 512-byte sector n is the
* file's sectors 2 * (n + SDC_BASE) and the next.
* Interrupts stay as the caller has them, as in ide.asm: the SDC waits for the CPU between two words, and nothing the
* interrupts run touches $FF40 to $FF4F (the floppy controller's halt and NMI are not used in command mode). The
* Multi-Pak's select is left alone: the slot BOOT.BIN was loaded from is the SDC's (boot1.asm, SDC).
        INCLUDE rt.inc
SDC_BASE        EQU     315             the disk's 630 sectors of 256 bytes, in sectors of 512
S_LATCH         EQU     $FF40
S_CMD           EQU     $FF48
S_LSN2          EQU     $FF49
S_DATA          EQU     $FF4A
SC_READ         EQU     $80             (drive 0)
SC_WRITE        EQU     $A0

        SECTION code
        EXPORT  ide_init
        EXPORT  ide_read
        EXPORT  ide_write
        EXPORT  _card_read
        EXPORT  _card_write
        EXPORT  _card_init

* ide_init: command mode answers (not busy). Carry clear: ready (B = 0); set: B = the status. Takes D, X.
ide_init
        clr     <ide_mode
        lda     #$43
        sta     S_LATCH
        lbsr    idle
        lbra    off

* ide_read: B sectors of 512 bytes (1 to 255) from the card's sector ide_lba (3 bytes, big-endian) to X. Carry clear:
* done, X past the data; set: B = the status. Takes D, X, Y.
ide_read
        pshs    b,u
        lbsr    first
@s      lda     #SC_READ
        lbsr    cmd
        bcs     @e
        ldb     #16                     256 bytes, 16 a turn
@l      ldu     ,y
        stu     ,x++
        ldu     ,y
        stu     ,x++
        ldu     ,y
        stu     ,x++
        ldu     ,y
        stu     ,x++
        ldu     ,y
        stu     ,x++
        ldu     ,y
        stu     ,x++
        ldu     ,y
        stu     ,x++
        ldu     ,y
        stu     ,x++
        decb
        bne     @l
        lbsr    idle
        bcs     @e
        lbsr    next
        bne     @s                      (its second half)
        dec     ,s
        bne     @s
        clrb
@e      leas    1,s
        puls    u
off     clr     S_LATCH                 command mode off (CLR clears the carry: B says it, 0 or a status)
        tstb
        beq     @k
        orcc    #1
@k      rts

* ide_write: one sector of 512 bytes from X to the card's sector ide_lba. Carry clear: written, X past the data; set:
* B = the status. Takes D, X, Y.
ide_write
        pshs    b,u
        lbsr    first
@s      lda     #SC_WRITE
        lbsr    cmd
        bcs     @e
        ldb     #32                     256 bytes, 8 a turn
@l      ldu     ,x++
        stu     ,y
        ldu     ,x++
        stu     ,y
        ldu     ,x++
        stu     ,y
        ldu     ,x++
        stu     ,y
        decb
        bne     @l
        lbsr    idle
        bcs     @e
        lbsr    next
        bne     @s
        clrb
@e      leas    1,s
        puls    u
        lbra    off

* first: command mode on; Y = the data registers; the first half's sector, 2 * (ide_lba + SDC_BASE), in lsn
first   lda     #$43
        sta     S_LATCH
        ldy     #S_DATA
        ldd     <ide_lba+1
        addd    #SDC_BASE
        std     lsn+1
        lda     <ide_lba
        adca    #0
        sta     lsn
        lsl     lsn+2
        rol     lsn+1
        rol     lsn
        rts

* next: the next sector of 256 bytes; Z set when it is a 512-byte sector's first
next    inc     lsn+2
        bne     @o
        inc     lsn+1
        bne     @o
        inc     lsn
@o      lda     lsn+2
        bita    #1
        rts

* cmd: A = the command, on the sector lsn. Carry clear: ready for the transfer; set: B = the status
cmd     bsr     idle                    (a card still busy with the last command)
        bcs     @x
        ldb     lsn
        stb     -1,y
        ldu     lsn+1
        stu     ,y
        sta     -2,y
        exg     d,d                     (some time before the status is the command's)
@r      pshs    x
        lda     #3
        ldx     #0
@l      ldb     S_CMD
        bmi     @bad
        bitb    #2
        bne     @ok
        bitb    #1
        beq     @none                   done, and no data
        leax    -1,x
        bne     @l
        deca
        bne     @l
        ldb     #$81
        bra     @bad
@none   ldb     #$82
@bad    orcc    #1
        puls    x,pc
@ok     andcc   #$FE
        puls    x,pc
@x      rts

* idle: carry clear: not busy (B = 0); set: B = the status (failed) or $81 (busy too long, about 3 s). Keeps A and X
idle    pshs    a,x
        lda     #5
        ldx     #0
@l      ldb     S_CMD
        bmi     @bad
        lsrb
        bcc     @ok
        leax    -1,x
        bne     @l
        deca
        bne     @l
        ldb     #$81
@bad    orcc    #1
        puls    a,x,pc
@ok     clrb
        puls    a,x,pc

* u8 card_init(void): 0 the card answers (ide_init), else its status
_card_init
        pshs    y
        jsr     ide_init
        puls    y,pc

* u8 card_read(u8 *buf, u32 lba), u8 card_write(const u8 *buf, u32 lba): as ide.asm's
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
lba     ldd     10,s
        std     <ide_lba+1
        lda     9,s
        sta     <ide_lba
        ldx     6,s
        ldb     #1
        rts

lsn     FCB     0,0,0
        ENDSECTION

* n1.asm: step N1 of the native port, the dungeon's view on its own (docs/PLAN.md). The party walks
* level 1's maze; the view is drawn by the native renderer from the baker's tables (tools/nbake.py).
* Nothing is computed that the baker could compute: the program builds a map of 330 block numbers
* (the floor's parity picks one of two backgrounds, then each of BuildViewBlockMap's 25 placements
* stores its run of blocks for the wall set it draws), and copies 330 blocks of 32 bytes to the
* hidden screen, which is shown at the next vertical sync.
*
* Boot: boot1 (src/boot/boot1.asm, from ports/coco3) loads this program (GAME.BIN) and START.IMG,
* whose blocks it puts in physical memory: the native blocks from $00, the level's tables at $20 and
* $21, the piece runs at $22 to $24, the play screen in both screens ($30 to $33, $34 to $37).
*
* The CPU's map while the game runs:
*   $0000-$00FF  direct page: variables (ide.asm keeps $78 to $7B), the harness's words at $F0 to $FF
*   $0100-$0BFF  stack
*   $0C00-$0FFF  the view's map: 330 block numbers (physical block, 32-byte slot)
*   $1000-$1FFF  this program
*   $2000-$5FFF  the level's tables (physical $20, $21)
*   $6000-$7FFF  the window a native block is read through (one physical block of 256 blocks)
*   $8000-$DFFF  the piece runs while the map is built, then the hidden screen's first 24 KB
*   $E000-$FFFF  as boot1 left it ($3F, the vectors)
* Colours (tools/npal.py): two palettes a frame. The vertical border's interrupt (irq) sets the
* level's eleven own registers above the split and starts the GIME's timer, counting lines; its
* interrupt (firq) sets the interface's eleven below the split, during lines 120 to 123, which use only
* the five registers both palettes share. irq also shows a screen draw asked for, and counts frames.
* The level is a pack on the card (LEVELS.PAK, tools/nbake.py levels): loadlvl reads one into the
* physical blocks START.IMG filled for level 1, its native blocks, tables and piece runs. irq reads the
* palettes from copies in the direct page (palt, palb), so a level loading under the screen on view
* does not change its colours; the new level's are copied when its first view is shown.
* Keys: UP forward, DOWN back, LEFT and RIGHT step sideways, F1 and F2 turn (as the PC's arrows and
* the port's turn keys); N and P the next and the previous level (until the stairs' scripts, N6).
* Built by scripts/n1.sh: lwasm -fobj, linked with ide.asm by lwlink (src/kern/n1.link) at $1000.

        INCLUDE rt.inc                  ide_mode, ide_lba (ide.asm)
        INCLUDE level.inc               the baker's symbols (L_MAZE, L_PIECES0, L_INFO, ...)

        SECTION code
        EXPORT  start
        IMPORT  ide_read

MAP             EQU     $0C00
BUF             EQU     $0400           a sector: the card's directory, LEVELS.PAK's index, a pack's header
BWIN            EQU     $6000
BWINREG         EQU     $FFA3
SWIN            EQU     $8000

* direct page
cell            EQU     $80             word: the party's cell, 0 to 1023
dir             EQU     $82             byte: its facing, 0 north to 3 west
front           EQU     $83             the cell sides that face the party, are on its right, on its left
right           EQU     $84
left            EQU     $85
parity          EQU     $86
ptab            EQU     $87             word: L_PIECES0 or L_PIECES1
curpg           EQU     $89             the physical block in the block window
rowc            EQU     $8A
colc            EQU     $8B
tmp             EQU     $8C
shown           EQU     $8D             the screen on view: 0 A, 1 B
keys            EQU     $8E             the keys down: bit 0 UP, 1 DOWN, 2 LEFT, 3 RIGHT, 4 F1, 5 F2, 6 N, 7 P
prev            EQU     $8F
hold            EQU     $90
level           EQU     $91
k1              EQU     $92
k2              EQU     $93
flipto          EQU     $94             word: the screen draw asks irq to show (its $FF9D value), 0 none
vcell           EQU     $A0             18 words: the maze address of each view cell (to $C3)
palt            EQU     $C4             16: the registers above the split (irq), from L_PALTOP
palb            EQU     $D4             16: below it (firq), from L_PALBOT
newpal          EQU     $E4             irq copies the level's palette when it shows the next screen
pakbase         EQU     $E5             3 bytes: LEVELS.PAK's first sector
want            EQU     $E8             the level loadlvl reads
lcount          EQU     $E9
lptr            EQU     $EA             word
* the harness's words (lua/n1.lua): written for it, read by nothing here
H_STARTED       EQU     $F0             a draw starts: the count
H_DRAWN         EQU     $F1             a draw is on screen: the count
H_CELL          EQU     $F2
H_DIR           EQU     $F4
H_FRAMES        EQU     $F6             word: vertical syncs seen
H_MAGIC         EQU     $FE             "N1" once the first view is shown

start   orcc    #$50
        lds     #$0C00
        clra
        tfr     a,dp
        ldx     #$0080                  the variables at zero (ide.asm's $78 to $7B are below)
@z      clr     ,x+
        cmpx    #$0100
        bne     @z
        lda     #PHYS_LEVEL             the level's tables
        sta     $FFA1
        inca
        sta     $FFA2
        lda     #$FF
        sta     <curpg
        lda     #$80                    graphics, one line a row
        sta     $FF98
        lda     #$3E                    200 lines, 160 bytes a line, 16 colours
        sta     $FF99
        clr     $FF9A                   border black
        clr     $FF9C
        clr     $FF9F
        ldx     #L_PALTOP               the palettes' copies, and the level's 16 colours
        ldu     #palt
@c      lda     ,x+
        sta     ,u+
        cmpu    #palb+16
        bne     @c
        ldx     #palt
        ldu     #$FFB0
@p      lda     ,x+
        sta     ,u+
        cmpu    #$FFC0
        bne     @p
        lda     #$7E                    JMP: the vectors in the constant page ($FEF4 FIRQ, $FEF7 IRQ)
        sta     $FEF4
        sta     $FEF7
        ldx     #firq
        stx     $FEF5
        ldx     #irq
        stx     $FEF8
        clr     $FF94                   the timer stopped
        clr     $FF95
        lda     #$7C                    GIME mode, MMU on, constant page, the GIME's IRQ and FIRQ on
        sta     $FF90
        lda     #$08                    IRQ: the vertical border
        sta     $FF92
        lda     #$20                    FIRQ: the timer (counting lines: $FF91 bit 5 is 0)
        sta     $FF93
        lda     $FF92                   nothing pending
        lda     $FF93
        andcc   #$AF                    IRQ and FIRQ on
        ldd     #PHYS_SCRA*$400         screen A on view
        std     $FF9D
        clr     <shown
        lbsr    arrive
        lbsr    draw
        ldd     #$4E31                  "N1"
        std     <H_MAGIC

* the loop: a frame at a time, a key acted on when it goes down, and again every 10 frames it is held
loop    lbsr    vsync
        lbsr    scan
        lda     <keys
        beq     @none
        eora    <prev
        anda    <keys                   the keys that went down
        bne     @act
        inc     <hold
        lda     <hold
        cmpa    #10
        blo     @next
        lda     <keys
@act    clr     <hold
        lbsr    act
        lbsr    draw
        bra     @next
@none   clr     <hold
@next   lda     <keys
        sta     <prev
        bra     loop

* act: A = keys; the first of them moves or turns the party, or changes the level
act     bita    #$40
        beq     @l1
        lda     <level                  N: the next level
        inca
        cmpa    #13
        blo     newlvl
        lda     #1
        bra     newlvl
@l1     bita    #$80
        beq     @l2
        lda     <level                  P: the previous level
        deca
        bne     newlvl
        lda     #12
        bra     newlvl
@l2     bita    #$10
        beq     @a1
        lda     <dir                    F1: turn left
        deca
        anda    #3
        sta     <dir
        rts
@a1     bita    #$20
        beq     @a2
        lda     <dir                    F2: turn right
        inca
        anda    #3
        sta     <dir
        rts
@a2     ldb     <dir
        bita    #$01
        bne     step                    UP: forward
        addb    #2
        bita    #$02
        bne     step                    DOWN: back
        addb    #1
        bita    #$04
        bne     step                    LEFT: dir + 3
        addb    #2
        bita    #$08
        bne     step                    RIGHT: dir + 1 (+ 5)
        rts

* step: B = a heading (any multiple of 4 added): StepIfOpen (0D1C:0080) without the monsters: the
* target cell's side that faces the mover must let the party through (flag bit 0)
step    andb    #3
        stb     <tmp
        lslb
        ldx     #L_DIROFF
        ldd     b,x
        addd    <cell
        anda    #3                      & $3FF
        std     <k1                     the target
        lslb                            its maze address: L_MAZE + 4 * cell
        rola
        lslb
        rola
        addd    #L_MAZE
        tfr     d,x
        ldb     <tmp
        addb    #2
        andb    #3
        lda     b,x                     the side that faces the mover
        ldx     #L_FLAGS
        lda     a,x
        bita    #1
        beq     @no
        ldd     <k1
        std     <cell
@no     rts

* newlvl: A = a level, 1 to 12: its pack read, the party where it starts there, its colours shown
* with its first view
newlvl  lbsr    loadlvl
        inc     <newpal
* arrive: the level, the party's cell and facing from the level's L_INFO
arrive  lda     L_INFO
        sta     <level
        ldd     L_INFO+1
        std     <cell
        lda     L_INFO+3
        sta     <dir
        rts

* loadlvl: A = a level: its pack from LEVELS.PAK (the card directory's third entry) into its physical
* blocks, through the block window; the window then holds nothing known
loadlvl sta     <want
        clr     <ide_lba                the directory, sector 1
        clr     <ide_lba+1
        lda     #1
        sta     <ide_lba+2
        lbsr    rd1
        lda     BUF+64+13               LEVELS.PAK's first sector (its low three bytes)
        sta     <pakbase
        sta     <ide_lba
        ldd     BUF+64+14
        std     <pakbase+1
        std     <ide_lba+1
        lbsr    rd1                     its index
        ldb     <want
        lslb
        ldx     #BUF
        abx
        ldd     ,x                      the pack's first sector in the file
        addd    <pakbase+1
        std     <ide_lba+1
        lda     <pakbase
        adca    #0
        sta     <ide_lba
        lbsr    rd1                     the pack's header: the count, the physical blocks
        ldx     #BUF
        lda     ,x+
        sta     <lcount
        stx     <lptr
@blk    lbsr    inclba
        ldx     <lptr
        lda     ,x+
        stx     <lptr
        sta     BWINREG
        ldx     #BWIN
        ldb     #16
        lbsr    ide_read
        bcs     lfail
        ldd     <ide_lba+1              16 sectors on (the loop adds the 16th)
        addd    #15
        std     <ide_lba+1
        bcc     @n
        inc     <ide_lba
@n      dec     <lcount
        bne     @blk
        lda     #$FF
        sta     <curpg
        rts
rd1     ldx     #BUF                    one sector to BUF, or stop
        ldb     #1
        lbsr    ide_read
        bcs     lfail
        rts
inclba  ldd     <ide_lba+1
        addd    #1
        std     <ide_lba+1
        bcc     @x
        inc     <ide_lba
@x      rts
lfail   lda     #$24                    the card failed: a red border, stopped
        sta     $FF9A
@h      bra     @h

* vsync: wait for the next vertical border (irq counts them)
vsync   ldd     <H_FRAMES
@w      cmpd    <H_FRAMES
        beq     @w
        rts

* irq: the vertical border. The level's registers back above the split, the screen asked for shown,
* the timer started for the split, a frame counted. SPLIT_LINES puts firq's writes in line 121 (the
* guard lines are 120 to 123): measured in MAME (lua/n1.lua's taps, docs/PLAN.md section 4.1), a count
* of 183 wrote line 124, 186 lines after the border.
SPLIT_LINES     EQU     180
irq     lda     $FF92                   acknowledge
        ldd     <flipto
        beq     @nf
        std     $FF9D                   the screen asked for
        clr     <flipto
        clr     <flipto+1
        tst     <newpal
        beq     @nf
        clr     <newpal                 with it, the new level's colours
        ldx     #L_PALTOP
        ldu     #palt
@c      ldd     ,x++
        std     ,u++
        cmpu    #palt+16
        bne     @c
@nf     ldx     #palt+NSHARED
        ldu     #$FFB0+NSHARED
        ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        lda     ,x
        sta     ,u
        ldd     #SPLIT_LINES
        stb     $FF95                   LSB first: writing the MSB starts the count with both
        sta     $FF94
        ldd     <H_FRAMES
        addd    #1
        std     <H_FRAMES
        rti

* firq: the timer, at the split. The interface's registers; the timer stopped until the next border.
firq    pshs    d,x,u
        lda     $FF93                   acknowledge
        ldu     #palb+NSHARED
        pulu    d,x
        std     $FFB0+NSHARED
        stx     $FFB2+NSHARED
        pulu    d,x
        std     $FFB4+NSHARED
        stx     $FFB6+NSHARED
        pulu    d
        std     $FFB8+NSHARED
        lda     ,u
        sta     $FFBA+NSHARED           the eleventh, $FFBF
        clra                            the timer stopped: a count of 0, LSB first
        sta     $FF95
        sta     $FF94
        puls    d,x,u
        rti

* scan: the keys this program uses, from the matrix, to `keys`
scan    clrb
        lda     #$FE                    column 0: P (row 2)
        sta     $FF02
        lda     $FF00
        bita    #$04
        bne     @s0
        orb     #$80
@s0
        lda     #$F7                    column 3: UP (row 3)
        sta     $FF02
        lda     $FF00
        bita    #$08
        bne     @s1
        orb     #$01
@s1     lda     #$EF                    column 4: DOWN
        sta     $FF02
        lda     $FF00
        bita    #$08
        bne     @s2
        orb     #$02
@s2     lda     #$DF                    column 5: LEFT (row 3), F1 (row 6)
        sta     $FF02
        lda     $FF00
        bita    #$08
        bne     @s3
        orb     #$04
@s3     bita    #$40
        bne     @s4
        orb     #$10
@s4     lda     #$BF                    column 6: RIGHT (row 3), F2 (row 6), N (row 1)
        sta     $FF02
        lda     $FF00
        bita    #$08
        bne     @s5
        orb     #$08
@s5     bita    #$40
        bne     @s51
        orb     #$20
@s51    bita    #$02
        bne     @s6
        orb     #$40
@s6     lda     #$FF
        sta     $FF02
        stb     <keys
        rts

* draw: the view at cell and dir into the hidden screen, then shown at the next vertical sync
draw    inc     <H_STARTED
        ldd     <cell
        std     <H_CELL
        lda     <dir
        sta     <H_DIR
        lbsr    build
        lbsr    blit
        lda     <shown                  show the screen just drawn, at the next vertical border
        eora    #1
        sta     <shown
        beq     @a
        ldd     #PHYS_SCRB*$400
        bra     @s
@a      ldd     #PHYS_SCRA*$400
@s      std     <flipto
@w      ldd     <flipto                 irq clears it once shown
        bne     @w
        inc     <H_DRAWN
        rts

* build: the map of 330 block numbers (BuildViewBlockMap, src/EOV4.C:468, by the baker's pieces)
build   lda     <dir
        adda    #2
        anda    #3
        sta     <front
        lda     <dir
        inca
        anda    #3
        sta     <right
        adda    #2
        anda    #3
        sta     <left
        ldd     <cell                   the parity: (cell >> 5) + (cell & 31) + dir
        lslb
        rola
        lslb
        rola
        lslb
        rola                            A = cell >> 5
        sta     <tmp
        ldb     <cell+1
        andb    #31
        addb    <tmp
        addb    <dir
        andb    #1
        stb     <parity
        ldx     #L_BG0                  the background of the parity
        ldy     #L_PIECES0
        tstb
        beq     @p0
        ldx     #L_BG1
        ldy     #L_PIECES1
@p0     sty     <ptab
        ldu     #MAP
        ldy     #165                    660 bytes
@bg     ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        leay    -1,y
        bne     @bg
        ldx     #L_VIEWOFF              the 18 view cells (InitViewSlots, ovl4:0000)
        lda     <dir
        ldb     #18
        mul
        abx
        ldu     #vcell
        ldy     #18
@vc     ldb     ,x+
        sex
        addd    <cell
        anda    #3
        lslb
        rola
        lslb
        rola
        addd    #L_MAZE
        std     ,u++
        leay    -1,y
        bne     @vc
        lda     #PHYS_PIECES            the piece runs in slots 4 to 6
        sta     $FFA4
        inca
        sta     $FFA5
        inca
        sta     $FFA6
* the placements, in BuildViewBlockMap's order
W       MACRO                           A = the wall type on side \2 of view cell \1
        ldx     <vcell+2*\1
        ldb     <\2
        lda     b,x
        ENDM
        W       0,right
        beq     @o1
        ldb     #0
        lbsr    put
@o1     W       6,left
        beq     @o2
        ldb     #1
        lbsr    put
@o2     W       2,front                 a door ahead on the right takes the jamb (slot 2's front)
        sta     <k2
        W       1,right
        ldb     #2
        lbsr    pair
        W       4,front
        sta     <k2
        W       5,left
        ldb     #3
        lbsr    pair
        W       2,right
        beq     @o4
        ldb     #4
        lbsr    put
@o4     W       4,left
        beq     @o5
        ldb     #5
        lbsr    put
@o5     W       1,front
        ldb     #6
        lbsr    putlive
        W       5,front
        ldb     #7
        lbsr    putlive
        W       2,front
        ldb     #8
        lbsr    putlive
        W       4,front
        ldb     #9
        lbsr    putlive
        W       3,front
        beq     @o10
        ldb     #10
        lbsr    put
@o10    W       7,right
        beq     @o11
        ldb     #11
        lbsr    put
@o11    W       11,left
        beq     @o12
        ldb     #12
        lbsr    put
@o12    W       8,right
        beq     @o13
        ldb     #13
        lbsr    put
@o13    W       10,left
        beq     @o14
        ldb     #14
        lbsr    put
@o14    W       8,front
        ldb     #15
        lbsr    putlive
        W       10,front
        ldb     #16
        lbsr    putlive
        W       9,front
        beq     @o17
        ldb     #17
        lbsr    put
@o17    W       12,right
        beq     @o18
        ldb     #18
        lbsr    put
@o18    W       14,left
        beq     @o19
        ldb     #19
        lbsr    put
@o19    W       12,front                drawn unless a door
        ldb     #20
        lbsr    putnodoor
        W       14,front
        ldb     #21
        lbsr    putnodoor
        W       13,front
        beq     @o22
        ldb     #22
        lbsr    put
@o22    W       17,left                 the sides of the party's own row, with the levels' rule
        sta     <k2
        W       15,right
        sta     <k1
        lda     <level
        cmpa    #6
        bls     @r1
        cmpa    #10
        bhs     @r1
        lda     <k2                     levels 7 to 9: no left piece of type 17h or 18h
        cmpa    #$17
        beq     @r0
        cmpa    #$18
        bne     @r3
@r0     clr     <k2
        bra     @r3
@r1     cmpa    #3
        bls     @r3
        lda     <k1                     levels 4 to 6, 10 to 12: no right 18h, no left 17h
        cmpa    #$18
        bne     @r2
        clr     <k1
@r2     lda     <k2
        cmpa    #$17
        bne     @r3
        clr     <k2
@r3     lda     <k1
        beq     @o23
        ldb     #23
        lbsr    put
@o23    lda     <k2
        beq     @o24
        ldb     #24
        lbsr    put
@o24    rts

* putlive: A = a wall type, B = an op: put when the type is not 0 and not a door (IsSlotLive)
putlive tsta
        beq     pret
* putnodoor: put unless the type is a door (flag bit 3)
putnodoor
        ldx     #L_FLAGS
        pshs    b
        ldb     a,x
        bitb    #8
        puls    b
        bne     pret
        bra     put
* pair: A = the side's type, k2 = the front type of the cell beside, B = an op: nothing when A is 0;
* the front type when it is a door (its jamb); else A unless A is a door
pair    tsta
        beq     pret
        pshs    a,b
        lda     <k2
        ldx     #L_FLAGS
        ldb     a,x
        bitb    #8
        puls    a,b
        beq     putnodoor
        lda     <k2
* put: A = a wall type, B = an op: store the op's runs for the type's wall set into the map
put     ldx     #L_VMPSET
        lda     a,x
        beq     pret
        lsla                            the table's word: (op * 8 + set) * 2
        sta     <tmp
        lda     #16
        mul
        addb    <tmp
        adca    #0
        ldx     <ptab
        ldx     d,x
        beq     pret
@run    ldb     ,x+                     a run: the count, the map offset, the blocks
        beq     pret
        ldu     ,x++
        leau    MAP,u
@cp     ldy     ,x++
        sty     ,u++
        decb
        bne     @cp
        bra     @run
pret    rts

* blit: the map's 330 blocks to the hidden screen's view (176 by 120 at the top left)
blit    lda     <shown                  the hidden screen's first three blocks in slots 4 to 6
        ldb     #PHYS_SCRB
        tsta
        beq     @b
        ldb     #PHYS_SCRA
@b      stb     $FFA4
        incb
        stb     $FFA5
        incb
        stb     $FFA6
        ldx     #MAP
        ldu     #SWIN
        lda     #15
        sta     <rowc
@row    lda     #22
        sta     <colc
@col    ldd     ,x++                    A the physical block, B the slot
        cmpa    <curpg
        beq     @same
        sta     BWINREG
        sta     <curpg
@same   pshs    x
        lda     #32
        mul
        adda    #BWIN/256
        tfr     d,x
        ldd     ,x
        std     ,u
        ldd     2,x
        std     2,u
        ldd     4,x
        std     160,u
        ldd     6,x
        std     162,u
        ldd     8,x
        std     320,u
        ldd     10,x
        std     322,u
        ldd     12,x
        std     480,u
        ldd     14,x
        std     482,u
        ldd     16,x
        std     640,u
        ldd     18,x
        std     642,u
        ldd     20,x
        std     800,u
        ldd     22,x
        std     802,u
        ldd     24,x
        std     960,u
        ldd     26,x
        std     962,u
        ldd     28,x
        std     1120,u
        ldd     30,x
        std     1122,u
        puls    x
        leau    4,u
        dec     <colc
        lbne    @col
        leau    1280-88,u               the next row of blocks
        dec     <rowc
        lbne    @row
        rts

        ENDSECTION

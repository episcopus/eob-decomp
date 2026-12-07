* n1.asm: step N1 of the native port, the dungeon's view on its own (docs/PLAN.md). The party walks
* level 1's maze; the view is drawn by the native renderer from the baker's tables (tools/nbake.py).
* Nothing is computed that the baker could compute: the program builds a map of 330 block numbers
* (the floor's parity picks one of two backgrounds, then each of BuildViewBlockMap's 25 placements
* stores its run of blocks for the wall set it draws), and copies 330 blocks of 32 bytes to the
* hidden screen, which is shown at the next vertical sync.
*
* Boot: boot1 (src/boot/boot1.asm, from ports/coco3) loads this program (GAME.BIN) and START.IMG, the
* play screen in both screens ($30 to $33, $34 to $37); the program reads level 1's pack itself: the
* native blocks and sprites from $00, the level's tables at $20 and $21, the window from $22.
*
* The CPU's map while the game runs:
*   $0000-$00FF  direct page: variables (ide.asm keeps $78 to $7B), the harness's words at $F0 to $FF
*   $0100-$0BFF  stack
*   $0C00-$0FFF  the view's map: 330 block numbers (physical block, 32-byte slot); $0FD3-$0FFF the keyboard's queue (inv.inc)
*   $1000-$10FF  variables (ui.asm's from $1030, the harness's flags at $10F0 to $10FB)
*   $1100-$11FF  SWAP, the nibble-swap table; $1200-$16FF the level's interface tables (ui.asm)
*   $1700-$17C3  the party's table (ui.asm); $1800-$190F the message window's state (text.asm)
*   $1910-$19EE  the party's inventories and the inventory's state (inv.inc, inv.asm)
*   $1A00-$1AFF  the harness's message (H_TBUF); $1B00-$1ED2 the pointer's state (ptr.asm)
*   $1F00-$1F9B  the party's character information (inv.inc INFO); $1FA0-$1FA6 the camp menu's (menu.inc)
*   $1FA7-$1FA8  mrules' return (step N5g); $1FC0-$1FFF  a message from the rules (src/rules/rules.inc K_MBUF,
*                k_msg); $1FA9-$1FAA a key for the rules (step N5b7: inv.asm pkey), $1FAB-$1FAC the effects' page's
*                routine kfxj jumps to (K_FXJ); $1FAD a move blocked (K_BLOCKED, step N8a); $1FAE, $1FAF free
*   $2000-$5FFF  the level's tables (physical $20, $21); while the interface draws, $2000 the interface's
*                data page (PHYS_UI) with its banked code at $3800 (text.asm, ptr.asm), $4000 the
*                inventory's page (PHYS_UIC, $29: inv.asm and its data, mapped by bank) or a shape's page
*   $6000-$7FFF  the window a native block or a sprite is read through
*   $6000-$DFFF  while the rules run (rcall, kserv): a switched bank, the common bank at $8000, the game state at
*                $A000 (src/rules/rules.inc: CMOC's C, step N5a)
*   $6000-$DFFF  while the map is built: the window (tools/nbake.py level_image), the draw lists from
*                PHYS_WIN, then the piece runs from L_PWIN; then the hidden screen's first 24 KB at $8000
*   $E000-$FDFF  this program (physical $3F, where Disk BASIC's copy of the ROM was)
*   $FE00-$FFFF  the constant page (the vectors' jumps) and the I/O
* Colours (tools/npal.py): two palettes a frame. The vertical border's interrupt (irq) sets the
* level's ten own registers above the split and starts the GIME's timer, counting lines; its
* interrupt (firq) sets the interface's ten below the split, during lines 120 to 123, which use only
* the six registers both palettes share. irq also shows a screen draw asked for, and counts frames.
* The level is a pack on the card (LEVELS.PAK, tools/nbake.py levels): loadlvl reads one into the
* physical blocks START.IMG filled for level 1, its native blocks, tables and piece runs. irq reads the
* palettes from copies in the direct page (palt, palb), so a level loading under the screen on view
* does not change its colours; the new level's are copied when its first view is shown.
* Keys: UP forward, DOWN back, LEFT and RIGHT step sideways, F1 and F2 turn (as the PC's arrows and
* the port's turn keys); N and P the next and the previous level, for the harness alone (its clock stopped). The
* mouse (step N4c, ptr.asm): the right joystick port moves the game's pointer, and a press of a button
* is offered to the screen's nodes as the PC's DispatchNodeEvent does (the arrows walk and turn, a face
* opens its member's inventory, step N4d: inv.asm, drawn by panel).
* Built by scripts/n1.sh: lwasm -fobj, linked with ide.asm by lwlink (src/kern/n1.link) at $E000.

        INCLUDE rt.inc                  ide_mode, ide_lba (ide.asm)
        INCLUDE level.inc               the baker's symbols (L_MAZE, L_PIECES0, L_INFO, ...)
        INCLUDE ui.inc                  the interface's (tools/nui.py ui_bake)
        INCLUDE inv.inc                 the inventory's RAM (inv.asm)
        INCLUDE menu.inc                the camp menu's RAM (menu.asm)
        INCLUDE rules.inc               the rules' banks and state (CMOC's C, step N5a)
SND_PAGE        EQU     $19             (step N8a) the sound's player: src/kern/snd.inc
SND_BORDER      EQU     $6D44
p_btn           EQU     $1B03           ptr.inc's: the buttons down at the last look (ptick's or the irq's)
p_lat           EQU     $1ED3           and the presses the irq saw since ptick's last look
c_ptr           EQU     $1EEE           fx.asm's: the floor pictures' cache's bytes used (mfit)
mi_ent          EQU     $1EF1           and the picture's entries in I_PICS
K_BLOCKED       EQU     $1FAD           MoveBlocked's sound asked for (src/rules/kern.c r_press)
SND_ROOMS       EQU     7               the sectors of SND_PAGE a level's pack fills (tools/nbake.py SND_ROOM)

        SECTION code
        EXPORT  start
        IMPORT  ide_read
        IMPORT  uion,uioff,uilevel,uiinit,uparty,ucopyp,umsg,m_block,m_step,umask
        IMPORT  pinit,ptick,pnew,pold,pshoff,pshon,pcut,mitems,mlsave
        IMPORT  mcamp,spanel,sclose,mserv,mlrd
        EXPORT  mrules
        EXPORT  pbtn,mfit
        EXPORT  rcall,slots,monst,span,kfxj,slotsb,bmap,ovl,spr,kkey
        IMPORT  pkey,kscan
        EXPORT  mpanel
        EXPORT  loadlvl                 (step N6c: menu.asm mlvl, a level's pack loaded for the rules)
        IMPORT  iinit,idraw,irest,itails
u_scr           EQU     $103D           ui.asm's: the screen the interface draws on
u_from          EQU     $1088           and the one ucopyp copies from
H_TXT           EQU     $10F4           the harness's: 1, the message at H_TBUF to be printed at the next key
H_TBUF          EQU     $1A00           (to $1AFF)
H_MSG           EQU     $10F6           written for the harness: 1 while a message is printed, then 0
H_PT            EQU     $10F7           written for the harness: 1 while the pointer's frame work runs, then 0
H_PF            EQU     $10F8           and 1 while draw moves it to the screen drawn, then 0
H_PLACE         EQU     $10FC           the harness's: 1, the party's cell set by it (a POKE, a door's or the monsters'
*                                       shot): the rules take the place without MoveParty (src/rules/kern.c r_press)
H_RUL           EQU     $10FB           the harness's: n, the dice rolled n times (rtest) from the state at H_TBUF;
*                                       128, the party's check
uidirty         EQU     $10F0           a level change: 2, the party blocks to draw on the hidden screen before
*                                       it is shown; 1, to copy from it to the other once it is

MAP             EQU     $0C00
BUF             EQU     $0400           a sector: the card's directory, LEVELS.PAK's index, a pack's header
OLIST           EQU     $0200           what the slots draw this frame, in order: sprite commands of 11 bytes
*                                       (spr); an address of 0 ends
OLIST_END       EQU     $0800           (139 commands; BUF is used only while a level loads)
M_RET           EQU     $1FA7           (step N5g) mrules: the camp's return (word)
SWAP            EQU     $1100           256 bytes: at SWAP+128+b (b signed), b's two pixels the other way round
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
kk_cur          EQU     $8F             (after the host's play of 1.1.0) the kernel's key this pass (inv.inc kk_ev)
level           EQU     $91
ST_HDR          EQU     $A5B2           (step N7e) the state's header (src/rules/state.h, PHYS_STATE at $A000)
k1              EQU     $92
k2              EQU     $93
flipto          EQU     $94             word: the screen draw asks irq to show (its $FF9D value), 0 none
optr            EQU     $96             word: the next free entry of OLIST
swp             EQU     $98             word: the slot's 18 span adjustments (L_SPANW)
sdp             EQU     $9A             word: the slot's 18 span bounds (L_SPAND)
sface           EQU     $9C             the slot pass: the slot's first list, slot * NFACE
oi              EQU     $9E             the slot pass: the place in the draw order
oslot           EQU     $9F             the slot
ofi             EQU     $EC             its list: 0 the first face drawn (B), 1 the second (A), 2 its door
sdone           EQU     $ED             the slot's span is computed
sleft           EQU     $EE             the span: its columns, sleft to sright - 1
sright          EQU     $EF
si              EQU     rowc            span: the view cell
* spr's, over the slot pass's (it runs after the map is built and blitted)
sx              EQU     $96             word: the sprite's first byte column (x / 2, signed)
sy              EQU     $98             word: its first line
sca             EQU     $9A             word: the first byte column drawn
scb             EQU     $9C             word: the column after the last
sra             EQU     $9E             word: the first line drawn
srb             EQU     $EC             word: the line after the last
stmp            EQU     $EE             word
swb             EQU     $8A             its width in bytes
srows           EQU     $8B
slo             EQU     $8C             the clip's first byte of the sprite's
shi             EQU     $92             and the byte after its last
rl              EQU     $93             the line's first byte drawn
rc0             EQU     $9D             the line's bytes drawn: rc0 to rc1 - 1
rc1             EQU     $F5
smir            EQU     $86             spr's, over build's parity: bit 7 set, the sprite is drawn mirrored
spx             EQU     $87             the mirrored line: a byte's pixels
scnt            EQU     $88             its bytes left
shead           EQU     colc            span: its front wall type
vcell           EQU     $A0             18 words: the maze address of each view cell (to $C3)
palt            EQU     $C4             16: the registers above the split (irq), from L_PALTOP
palb            EQU     $D4             16: below it (firq), from L_PALBOT
newpal          EQU     $E4             irq copies the level's palette when it shows the next screen
pakbase         EQU     $E5             3 bytes: LEVELS.PAK's first sector
want            EQU     $E8             the level loadlvl reads
lcount          EQU     $E9
lptr            EQU     $EA             word
cdir            EQU     $F8             2: the facing the compass shows on screen A, on B ($FF: none yet)
* the slot pass's items (extended addressing, in the free RAM at $1000)
it_tile         EQU     $1000           the slot's front wall type
it_flags        EQU     $1001           its flags ($80 for the party's own slot)
it_count        EQU     $1002           the items left in the cell
it_tmp          EQU     $1004           word
it_c0           EQU     $1006           the item's clip: columns c0 to c1 - 1
it_c1           EQU     $1007
it_x            EQU     $1008           word
it_y            EQU     $100A           word
it_ptr          EQU     $100C           word: the item's entry
it_pos          EQU     $100E           word: its I_POS entry
* the slot pass's monsters
mn_arr          EQU     $1010           5 words: the monster drawn in each place, far half first (0 none)
mn_cell         EQU     $101A           word
mn_steps        EQU     $101C           the slot's shrink steps
mn_p            EQU     $101D
mn_tf           EQU     $101E           the monster's type bits
sfl             EQU     $101E           spr's (after the slot pass): bit 7, the sprite drawn as a flash
mn_spr          EQU     $101F           its shape, negative mirrored
mn_abs          EQU     $1020
mn_x            EQU     $1022           word
mn_y            EQU     $1024           word
mn_ent          EQU     $1026           word: its sprite's entry in M_SPR
* the harness's words (lua/n1.lua): written for it, read by nothing here
H_STARTED       EQU     $F0             a draw starts: the count
H_DRAWN         EQU     $F1             a draw is on screen: the count
H_CELL          EQU     $F2
H_DIR           EQU     $F4
H_FRAMES        EQU     $F6             word: vertical syncs seen (since N5c also the rules' clock: kern.c r_clock)
H_MAGIC         EQU     $FE             "N1" once the first view is shown

start   orcc    #$50
        lds     #$0C00
        clra
        tfr     a,dp
        ldx     #$0080                  the variables at zero (ide.asm's $78 to $7B are below)
@z      clr     ,x+
        cmpx    #$0100
        bne     @z
        lda     #PHYS_LEVEL             the level's tables (SWAP, spr's nibble-swap table, is the rules' r_enter's)
        sta     $FFA1
        inca
        sta     $FFA2
        lda     #$FF
        sta     <curpg
        lda     #PHYS_STATE             the game state in slots 5 and 6 (the rules' variables are cleared by
        sta     $FFA5                   r_enter: CMOC's C has no start-up of its own here, src/rules/rules.inc)
        inca
        sta     $FFA6
        lbsr    lsave                   the saved game into the state (step N5b)
        ldx     #R_CALIB                (step N8b) the timer measured, the sound's state (src/rules/rcom.asm calib)
        lbsr    rcall
        ldx     #R_TITLE                (step N7d1) the title's menu, before the first level: the start's banks read
        lbsr    rcall                   into the level's pool (src/rules/startc.c r_title, title.c)
        lda     #PHYS_STATE             (step N7e) the game's place from the state's header (state.h struct GameHdr at
        sta     $FFA5                   $A5B2, its words big-endian): the saved game's or the new party's, as the
        inca                            PC's EnterMapScreen takes gCurLevel, gPartyCell and gPartyDir
        sta     $FFA6
        lda     ST_HDR+1                curLevel
        sta     <level
        ldd     ST_HDR+2                partyCell
        std     <cell
        lda     ST_HDR+5                partyDir
        sta     <dir
        ldd     #$3D3E                  (the slots as Disk BASIC left them)
        sta     $FFA5
        stb     $FFA6
        clr     K_MBUF
        clr     H_RUL
        lda     <level                  the level's pack from LEVELS.PAK (START.IMG has the screens and the interface)
        lbsr    loadlvl
        clr     p_icn                   the arrow until the rules say (kptr), cut by pinit below
        clr     p_live
        ldx     #R_ENTER                the map screen entered: the kernel's party, inventories and information
        lbsr    rcall                   from the state, the carried item (src/rules/party.c r_enter); the blocks
*                                       are drawn below, so not asked for
        ldd     #$3D3E
        sta     $FFA5
        stb     $FFA6
        lbsr    uilevel
        clr     uidirty
        clr     H_TXT
        lda     #PHYS_SCRA              the party's state, then its blocks on both screens (step N4a)
        sta     u_scr
        lbsr    uion
        lbsr    uiinit
        lbsr    pinit                   the pointer (ptr.asm): where the stick is, drawn with the first view
        clr     c_req                   no camp asked for, none up (menu.asm)
        clr     c_on
        lda     #PHYS_UIC               the party's inventories (inv.asm)
        sta     $FFA2
        lbsr    iinit
        lbsr    uparty
        lda     #PHYS_SCRA              then copied to screen B
        sta     u_from
        lda     #PHYS_SCRB
        sta     u_scr
        lbsr    ucopyp
        lda     #$FF
        sta     <curpg
        ldx     #R_BOOT                 the video mode, the palettes, the vectors, the GIME's interrupts, IRQ and
        lbsr    rcall                   FIRQ on (src/rules/rcom.asm r_boot: the rules' common bank, step N5e)
        ldd     #$3D3E
        sta     $FFA5
        stb     $FFA6
        ldd     #PHYS_SCRA*$400         screen A on view
        std     $FF9D
        clr     <shown
        lda     #$FF
        sta     <cdir
        sta     <cdir+1
        lbsr    draw
        ldd     #$4E31                  "N1"
        std     <H_MAGIC

* the loop: a frame at a time, a key acted on when it goes down (the queue's, in order), and again every 10 frames
* it is held
loop    lbsr    vsync
        tst     H_RUL                   the harness's check of the rules' dice (lua/n1.lua N1_RULES)
        beq     @nr
        lbsr    rtest
@nr     inc     H_PT
        clr     kk_ev                   (a key of the kernel's the rules' waits took is not this pass's)
        ldx     #ptick                  the pointer moved, a press offered to the nodes: a move or a turn
        lbsr    bank
        clr     H_PT
        ldb     kk_ev                   (after the host's play of 1.1.0) a key of the kernel's own from the queue (irq
        stb     <kk_cur                 inv.asm kscan, pkey): one a pass, in the order pressed
        pshs    a                       the rules: the clock and its effects, and a press (step N5c; a hand,
        lbsr    hand                    ClickHandSlot, since N5b3)
        puls    a
        tst     i_req                   the inventory opened, stepped or closed: the right part again
        beq     @nq
        pshs    a
        lbsr    panel
        puls    a
@nq     tst     c_req                   the camp icon pressed: the camp menu (menu.asm)
        beq     @nc
        lbsr    camp
        bra     loop
@nc     tsta
        beq     @kb
        bsr     mvact
@kb     lda     <kk_cur                 SPACE went down: ActivateWallAhead, the rules' (step N6d: src/rules/wall.c, kind
        cmpa    #3*8+7                  19; not with the spell panel up, whose node takes it: src/kern/inv.asm pkey)
        bne     @sp
        tst     $1EFD
        bne     @sp
        lda     #19
        sta     h_req
@sp     ldb     $1EFD                   (step N9b) lists 4 and 5 have no moves (K_SMODE: a member being moved, the
        cmpb    #4                      target's prompt)
        bhs     @none
        ldx     #kmove                  the key from the queue: its bit in keys
        lda     #1
        ldb     <kk_cur
        beq     @rep
@km     cmpb    ,x++
        beq     @new
        lsla
        bne     @km
@rep    ldb     kb_rx                   none: the key last acted on, while it is held (kscan's matrix), again 10
        ldx     #kb_new                 frames after its act
        lda     b,x
        anda    kb_rm
        beq     @none
        lda     <H_FRAMES+1
        suba    kb_t
        cmpa    #10
        blo     @next
        lda     kb_rk
        bra     @act
@new    andb    #7
        stb     kb_rx
        ldb     -1,x
        stb     kb_rm
@act    sta     kb_rk
        bsr     mvact
        lda     <H_FRAMES+1
        sta     kb_t
        bra     @next
@none   clr     kb_rm
@next   lbra    loop
* the move keys, by their bits in keys (UP, DOWN, LEFT, RIGHT, F1, F2, N, P): each its matrix entry and its row's bit
kmove   FCB     3*8+3,8,3*8+4,8,3*8+5,8,3*8+6,8,6*8+5,$40,6*8+6,$40,1*8+6,2,2*8+0,4

* mvact: A = keys: act, then (step N6) the rules' pass first, MoveParty's scripts, before the view's one draw
mvact   bsr     act
        inc     K_VDIRTY
        lbra    hand

* act: A = keys; the first of them moves or turns the party, or changes the level (a message the harness
* asked for printed first)
act     tst     H_TXT
        beq     @k
        clr     H_TXT
        pshs    a
        ldx     #H_TBUF
        lbsr    say
        puls    a
@k      ldb     K_CLK                   (release 1.0) N and P are the harness's: only with its clock stopped (bit 0)
        bitb    #1
        beq     @l2
        bita    #$40
        beq     @l1
        lda     <level                  N: the next level
        inca
        cmpa    #13
        lblo    newlvl
        lda     #1
        lbra    newlvl
@l1     bita    #$80
        beq     @l2
        lda     <level                  P: the previous level
        deca
        lbne    newlvl
        lda     #12
        lbra    newlvl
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

* step: B = a heading (any multiple of 4 added): StepIfOpen (0D1C:0080): the target cell's side that faces the
* mover must let the party through (flag bit 0) and no monster stand in it (step N5d); MoveParty's new line
* or MoveBlocked's message after it (step N4b)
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
        ldx     #L_MONS+2               and no monster there (step N5d: the rules' records, gMaze +4's count)
        lda     #30
@m      ldy     ,x
        cmpy    <k1
        beq     @no
        leax    10,x
        deca
        bne     @m
        ldd     <k1
        std     <cell
        ldx     #m_step                 MoveParty's new line
        bra     say
@no     inc     K_BLOCKED               (step N8a: its sound, the rules' r_press)
        ldx     #m_block                MoveBlocked's message
* say: X = a message to the message window (ui.asm umsg); the block window then holds nothing known
say     inc     H_MSG
        lbsr    umsg
        clr     H_MSG
        lda     #$FF
        sta     <curpg
        rts

* newlvl: A = a level, 1 to 12: its pack read, the party where it starts there, its colours shown
* with its first view
newlvl  lbsr    loadlvl
        lbsr    uilevel
        inc     <newpal
        lda     #2                      the blocks' portraits and icons in the new level's colours
        sta     uidirty
        bsr     arrive
        clra                            the rules: the level's item lists (src/rules/floor.c r_level)
        ldb     <level
        pshs    d
        ldx     #R_LEVEL
        lbsr    rcall
        leas    2,s
        rts
* arrive: the level, the party's cell and facing from the level's L_INFO
arrive  lda     L_INFO
        sta     <level
        ldd     L_INFO+1
        std     <cell
        lda     L_INFO+3
        sta     <dir
        rts

* lsave: the saved game into the state's pages (fx.asm mlsave, in the effects' page, mapped at $4000 for it)
lsave   lda     #PHYS_FX
        sta     $FFA2
        jmp     mlsave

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
        cmpa    #SND_PAGE               (step N8a: the sound's player above SND_ROOMS sectors)
        bne     @r
        ldb     #SND_ROOMS
@r      lbsr    ide_read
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

* compass: DrawCompass (ovl4:1EDE) on the hidden screen when it shows another facing: three rectangles of
* the baker's (tools/nbake.py compass_bin), each its offset in the screen, width, lines and bytes; the
* icons are in the screen's third and fourth blocks, put in slots 4 and 5. Not while the spell panel is up
* (K_SMODE), as DrawViewFrame (ovl4:1F51) calls it only when gFlag is 0; sclose (menu.asm) asks both screens for one
* again
compass tst     $1EFD
        bne     @x
        ldb     <shown
        eorb    #1
        ldx     #cdir
        abx
        lda     <dir
        cmpa    ,x
        beq     @x
        sta     ,x
        lda     #PHYS_UI                the icons' bytes are in the interface's data page
        sta     $FFA1
        lda     <shown
        ldb     #PHYS_SCRB+2
        tsta
        beq     @b
        ldb     #PHYS_SCRA+2
@b      stb     $FFA4
        incb
        stb     $FFA5
        ldb     <dir
        lslb
        ldx     #ctab
        ldx     b,x
        lda     #3
        sta     <tmp
@r      ldd     ,x++
        addd    #$8000-$4000
        tfr     d,u
        ldd     ,x++                    A the width, B the lines
        sta     <colc
        stb     <rowc
h63cmp          EQU     *               (src/boot/p6309.asm: a 6309's patch from here to h63cmpe)
@row    pshs    u
        ldb     <colc
@by     lda     ,x+
        sta     ,u+
        decb
        bne     @by
        puls    u
        leau    160,u
        dec     <rowc
        bne     @row
h63cmpe         EQU     *
        dec     <tmp
        bne     @r
        lda     #PHYS_LEVEL
        sta     $FFA1
@x      rts
ctab    FDB     U_CDATA,U_CDATA+476,U_CDATA+952,U_CDATA+1428

* vsync: wait for the next vertical border (irq counts them)
vsync   ldd     <H_FRAMES
@w      cmpd    <H_FRAMES
        beq     @w
        rts

* irq: the vertical border. The level's registers back above the split, the screen asked for shown, the GIME's timer
* (step N8a, src/kern/snd.asm: the split and the sound on one timeline) checked and wrapped, a frame counted; then the
* sound's player works out the next frame (src/kern/sndp.asm, its block in the block window's slot meanwhile)
irq     lda     $FF92                   acknowledge
        ldd     <flipto
        lbeq    @nf
        std     $FF9D                   the screen asked for
        clr     <flipto
        clr     <flipto+1
        tst     <newpal
        lbeq    @nf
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
        ldd     ,x++                    (the ten after the six shared: tools/npal.py NSHARED)
        std     ,u++
        ldd     <H_FRAMES
        addd    #1
        std     <H_FRAMES
        lda     BWINREG
        anda    #$3F
        pshs    a
        lda     #SND_PAGE
        sta     BWINREG
        jsr     SND_BORDER
        ldb     $FF02                   (after the host's play of 1.1.0) the keys newly down queued: inv.asm kscan, in the
        clr     $FF02                   inventory's page, here in the block window; not while no key is down and none
        lda     $FF00                   was (one look at every column, the keyboard's column given back: kscan's 750
        stb     $FF02                   cycles a frame slowed Cone of Cold's 200 passes by 3 %)
        coma
        anda    #$7F
        ora     >kb_any
        beq     @nk
        lda     #PHYS_UIC
        sta     BWINREG
        jsr     kscan+$2000
@nk     puls    a
        sta     BWINREG
        bsr     pbtn                    the buttons (after the host's second play): a press kept in p_lat for ptick,
        orb     p_lat                   so that a press made and let go while the rules run (a monster's attack)
        stb     p_lat                   is not lost; after the sound's work (before it, its timeline slipped)
        rti

* mfit (fx.asm mload, in its bank, which has no room for it): U = the picture's record in I_PSRC (its count at 2,u),
* mi_ent its entries in I_PICS: carry clear when the picture fits in the cache after c_ptr. A picture past I_PICS's 51,
* or with no sectors or more than the cache's 16, is refused as one that does not fit (the item not drawn). (After
* the host's second play: a stray icon's picture, I_PICS + 115 * 20, read its count from past I_PSRC as 0, which the
* card takes as 256 sectors: 128 KB read from $A000 over the state, the rules and the kernel. The check's level 5
* panel and the levels after it crashed so, now and then, by the timing.)
mfit    ldd     mi_ent
        subd    #I_PICS
        cmpd    #I_PSRC-I_PICS
        bhs     @no
        ldb     2,u                     the sectors, 512 bytes each: the cache's bytes after them (step N5h: B *
        beq     @no                     512, not B * 2, which put a second picture over the first)
        cmpb    #16
        bhi     @no
        lslb
        tfr     b,a
        clrb
        addd    c_ptr
        cmpd    #$2000
        bls     @ok
@no     orcc    #1
        rts
@ok     andcc   #$FE
        rts

* pbtn: B = the presses, the buttons newly down since the last look (ptick's, src/kern/ptr.asm, or irq's), which
* p_btn keeps (bit 0 the left: the right port's button 1, PA0; bit 1 the right: its button 2, PA2, or (after the host's
* play of 1.1.0, a one-button stick in each port) either button of the left port, PA1 and PA3; low when down, every
* column high); the keyboard's column given back (the main code may be between its write and its read)
pbtn    lda     $FF02
        ldb     #$FF
        stb     $FF02
        ldb     $FF00
        sta     $FF02
        comb
        andb    #$0F
        bitb    #$0E
        beq     @b1
        andb    #$01                    PA1, PA2, PA3 to bit 1
        orb     #$02
@b1     lda     p_btn
        stb     p_btn
        coma
        pshs    a
        andb    ,s+
        rts

* rcall: X = an entry of the rules (rules.inc R_), the arguments on the stack as CMOC takes them (words, the first
* on top, popped by the caller); D is the answer. The rules' map (rules.inc): the level's tables in slots 1 and 2,
* the first switched bank in slot 3 and farcall's stack empty, the common bank in slot 4, the game state in 5 and 6.
* The C may change X, Y and D; slots 3 to 6 are left holding the rules' (every phase of the kernel maps its own),
* the block window's to be mapped again (curpg)
rcall   lda     #PHYS_RB1
        bsr     rmap
        sta     R_CUR
        ldd     #R_BSTK
        std     R_BSP
        jmp     ,x

* kserv: a service of the kernel's for the rules (src/rules/rcom.asm): Y = the routine, X its argument; the routine
* may map anything but the kernel's own RAM and this page. The rules' map back after it, D kept (its answer)
kserv   lda     R_CUR
        pshs    a,u
        jsr     ,y
        pshs    d
        lda     2,s
        bsr     rmap
        puls    d
        leas    1,s
        puls    u,pc

* kitems: the rules' k_items (src/rules/rcom.asm, through kserv): X = the view's item lists (src/rules/floor.c
* r_post), copied into the window by fx.asm mitems (in the effects' page, mapped at $4000 for it)
kfxj    lda     #PHYS_FX                (step N5h) the rules' k_items, k_end, k_mread, k_fx: the effects' page
        sta     $FFA2                   (src/kern/fx.asm) at $4000, then the routine there the rules named (mitems,
        jmp     [$1FAB]                 mlrd, fxserv: K_FXJ), through kserv (src/rules/rcom.asm)

* kspan, kspoff (step N5f): the rules' k_spell_panel and k_spell_unpanel (src/rules/rcom.asm, through kserv): the spell
* panel drawn from X's rows, or the area under it put back (menu.asm spanel, sclose, in the camp's page at $4000)
kspan   lda     #PHYS_MENU
        sta     $FFA2
        jmp     spanel
kspoff  lda     #PHYS_MENU
        sta     $FFA2
        jmp     sclose

* kcamp (step N5g): the rules' k_camp (src/rules/rcom.asm, through kserv): X = their block, drawn by menu.asm mserv
* (the camp's page at $4000). mrules: rcall from the camp's page: X = an entry, its arguments above the caller's
* return; the interface and the camp's page mapped again after (rcall maps the level's tables there), D kept
kcamp   lda     #PHYS_MENU
        sta     $FFA2
        jmp     mserv
mrules  ldd     ,s++
        std     M_RET
        lbsr    rcall
        pshs    d
        lbsr    uion
        lda     #PHYS_MENU
        sta     $FFA2
        puls    d
        jmp     [M_RET]

* kptr: the rules' k_pointer (src/rules/rcom.asm, through kserv): X = an item icon, the pointer's shape (0 the arrow;
* ptr.asm p_icn), cut and drawn again on the screen on view once the pointer is up (p_live), else only kept
kptr    tfr     x,d
        stb     p_icn
        tst     p_live
        beq     @x
        lbsr    uion
        lbsr    pshoff
        lbsr    pcut
        lbsr    pshon
        lbra    uioff
@x      rts

* rmap: the rules' map, A the switched bank for slot 3 (A kept)
rmap    pshs    a
        ldd     #PHYS_LEVEL*256+PHYS_LEVEL+1
        sta     $FFA1
        stb     $FFA2
        ldd     #PHYS_STATE*256+PHYS_STATE+1
        sta     $FFA5
        stb     $FFA6
        puls    a
        ldb     #PHYS_RCOM
        sta     $FFA3
        stb     $FFA4
        ldb     #$FF
        stb     <curpg
        rts

* kkey (step N5b7): the end of ptick's frame with no press (src/kern/ptr.asm): a key for the rules or the camp's loop
* (inv.asm pkey, in the inventory's page, which bank maps at $4000; while the camp's loop runs, c_on, its page is
* there: mapped back after)
kkey    lda     #PHYS_UIC               (the camp's page there then: inv.asm's mapped for pkey, and back)
        sta     $FFA2
        jsr     pkey
        ldb     #PHYS_UIC
        tst     c_on
        beq     @s
        ldb     #PHYS_MENU
@s      stb     $FFA2
        clra
        rts


* rtest: the harness's checks of the rules (H_RUL, lua/n1.lua N1_RULES): the random state set from the four bytes at
* H_TBUF (big-endian), then for H_RUL 1 to 127, H_RUL rolls of r_selftest's dice into H_TBUF as words; for 128,
* r_ptest's party (the six members' hit points into H_TBUF as words; src/rules/party.c). The state's high word
* after them at H_TBUF+$FE
rtest   ldd     #H_TBUF
        pshs    d
        clra
        ldb     H_RUL
        pshs    d
        ldx     #R_TEST                 (src/rules/kern.c r_test)
        lbsr    rcall
        leas    4,s
        std     H_TBUF+$FE
        clr     H_RUL
        rts

* bank: X = a routine of the interface's banked code (ptr.asm), run in interface mode; A is its answer
bank    pshs    x
        lbsr    uion
        lda     #PHYS_UIC               the inventory's page at $4000 (its code, list 2b)
        sta     $FFA2
        puls    x
        jsr     ,x
        pshs    a
        lbsr    uioff
        lda     #$FF
        sta     <curpg
        puls    a,pc

* draw: the view at cell and dir into the hidden screen, then shown at the next vertical sync
draw    inc     <H_STARTED
        ldd     <cell
        std     <H_CELL
        lda     <dir
        sta     <H_DIR
        lbsr    build
        lbsr    blit
        lbsr    ovl
        lbsr    compass
        lda     uidirty                 the blocks again on the screen drawn, before it is shown
        cmpa    #2
        bne     @nu
        lbsr    blocks
@nu     inc     H_PF
        ldx     #pnew                   the pointer on it too (ptr.asm)
        lbsr    bank
        clr     H_PF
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
        ldx     #pold                   and off the other
        lbsr    bank
        lda     uidirty                 and copied to the other, now hidden
        cmpa    #1
        bne     @nd
        lbsr    blocks
@nd     inc     <H_DRAWN
        rts
* hand: once a pass, the rules' r_press (src/rules/kern.c): the clock, its effects once one is due (step N5c), and
* the press pdisp left (h_req: a hand, ClickHandSlot; a place, the eat box, the floor; 0 none); then the view if it
* changed, the inventory's right part if its member's table changed, else the blocks the rules changed drawn again
* on both screens, the pointer off the one on view meanwhile (the PC draws the block on page 2 and copies it).
* uidirty is the level change's (blocks): the rules leave it
hand    lda     #1                      (for the harness: busy, as panel is)
        sta     H_PNL
        clr     uimask
        clra                            src/rules/kern.c r_press(the kind, the slot, the line, the button)
        ldb     h_btn
        pshs    d
        ldb     h_y
        pshs    d
        ldb     h_slot
        pshs    d
        ldb     h_req
        pshs    d
        clr     h_req
        ldx     #R_PRESS
        lbsr    rcall
        leas    8,s
        tst     K_VDIRTY                the view changed (the floor: gViewDirty)
        beq     @vd
        clr     K_VDIRTY
        lbsr    draw
@vd
@dn     ldd     #$3D3E
        sta     $FFA5
        stb     $FFA6
        lda     #$FF
        sta     <curpg
        tst     i_mode                  the inventory up: drawn again when its table changed (panel)
        beq     @bl
        lda     uimask
        bpl     @z
        lda     #1
        sta     i_req
@z      clr     uimask
        bra     @x
@bl     bsr     kblk
@x      clr     H_PNL
        rts

* kblk: the blocks the rules changed (uimask, src/rules/sync.c k_member) drawn again on both screens, the pointer off
* the one on view meanwhile; also the rules' k_blocks (step N5g, through kserv)
kblk    lda     uimask
        anda    #$3F
        beq     @z
        ldx     #pshoff
        lbsr    bank
        lbsr    hidscr
        pshs    b
        sta     u_scr
        lbsr    umask
        puls    a
        sta     u_scr
        lbsr    umask
        ldx     #pshon
        lbsr    bank
@z      clr     uimask
        rts

* panel: the screen's right part drawn again (i_req, set by ptr.asm pdisp: the inventory opened, another
* member's, or closed): on the hidden screen (its view does not reach x 176), the inventory (idraw) or the
* play screen's own pixels and the blocks (irest, uparty), then copied to the screen on view, the pointer off
* it meanwhile, as the PC draws on page 2 and copies the area
panel   lda     #1
        sta     H_PNL
        clr     i_req
        lbsr    hidscr
        stb     u_scr
        ldx     #idraw
        tst     i_mode
        bne     @d
        ldx     #irest
        lbsr    bank
        lbsr    uparty
        ldx     #itails
        lbsr    bank
        bra     @c
@d      lbsr    bank
@c      ldx     #pshoff
        lbsr    bank
        lbsr    hidscr
        sta     u_scr
        stb     u_from
        lbsr    ucopyp
        ldx     #pshon
        lbsr    bank
        clr     H_PNL
        rts

* camp: RunCampMenu (ovl1:1ACD): its loop runs in the camp's page (menu.asm mcamp, mapped at $4000) until an
* Exit leaves it; then the view drawn again (DrawViewFrame). mpanel: the blocks drawn again for it (the bar graphs
* toggled), the camp's page mapped back after
camp    clr     c_req
        lbsr    uion
        lda     #PHYS_MENU
        sta     $FFA2
        jsr     mcamp
        lbsr    uioff
        lda     #$FF
        sta     <curpg
        lbra    draw
mpanel  lbsr    panel
        lbsr    uion
        lda     #PHYS_MENU
        sta     $FFA2
        rts

* hidscr: A = the screen on view's first block, B = the hidden one's
hidscr  ldb     #PHYS_SCRB
        lda     #PHYS_SCRA
        tst     <shown
        beq     @x
        exg     a,b
@x      rts

* blocks: uidirty 2, the party blocks (or the inventory) drawn on the hidden screen; 1, copied from the
* screen on view to the hidden one
blocks  lda     uidirty
        cmpa    #2
        beq     @b0
        ldx     #pshoff                 a copy: the pointer off the screen copied from, while it is
        lbsr    bank
@b0     ldb     #PHYS_SCRB
        lda     #PHYS_SCRA
        tst     <shown
        beq     @b
        exg     a,b
@b      stb     u_scr
        sta     u_from
        lda     uidirty
        cmpa    #2
        bne     @cp
        tst     i_mode
        bne     @iv
        lbsr    uparty
        bra     @d
@iv     ldx     #idraw
        lbsr    bank
        bra     @d
@cp     lbsr    ucopyp
        ldx     #pshon
        lbsr    bank
@d      dec     uidirty
        lda     #$FF
        sta     <curpg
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
h63bg           EQU     *               (src/boot/p6309.asm: a 6309's patch from here to h63bge)
        ldu     #MAP
        ldy     #165                    660 bytes
@bg     ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        leay    -1,y
        bne     @bg
h63bge          EQU     *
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
        lda     L_PWIN                  the piece runs in slots 3 to 6
        sta     $FFA3
        inca
        sta     $FFA4
        inca
        sta     $FFA5
        inca
        sta     $FFA6
        lda     #$FF                    the block window holds nothing known after
        sta     <curpg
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
@o24    jmp     LOWC                    (step N5h) the low code (src/rules/rcom.asm lowc): the things in flight
*                                       posted again if the party turned or moved since, then slots

* slots: DrawViewSlots (ovl4:1E18), the decorations, items, doors and monsters: for each slot in the draw
* order, its three draw lists (its two faces' decorations, its door) for the wall type on each one's side
* (the baker's, tools/nbake.py bake_decor), each draw a sprite command into OLIST, its clip narrowed to the
* slot's span. slotsb (step N5h): from place B of the draw order (DrawViewSlots(start), the bursts' mask)
slots   clrb
slotsb  stb     <oi
        lda     #PHYS_WIN               the draw lists in slots 3 to 6, where the piece runs were
        sta     $FFA3
        inca
        sta     $FFA4
        inca
        sta     $FFA5
        inca
        sta     $FFA6
        ldd     #OLIST
        std     <optr
@s      ldx     #L_ORDER
        ldb     <oi
        lda     b,x
        sta     <oslot
        ldb     #NFACE
        mul
        stb     <sface
        clr     <sdone
        clr     <ofi
@f      lda     <ofi
        cmpa    #2
        bne     @fd
        lbsr    items                   before the door: the cell's items; carry: the slot is not seen
        lbcs    @ns
@fd     lda     <sface                  the list: slot * NFACE + ofi
        adda    <ofi
        ldx     #L_FACES
        ldb     a,x                     the direct page byte that holds its side, 0: none
        lbeq    @nf
        ldx     #0
        abx
        lda     ,x                      the side
        ldb     <oslot
        lslb
        ldu     #vcell
        ldx     b,u
        ldb     a,x                     the wall type there
        ldx     #L_DECK
        abx
        ldb     ,x                      its row, 0: no decorations
        lbeq    @nf
        stb     <tmp
        lda     <sface
        adda    <ofi
        ldb     #DK_ROW
        mul
        addb    <tmp
        adca    #0
        lslb
        rola
        ldx     #L_DEC
        ldx     d,x                     the list
        lbeq    @nf
        tst     <sdone
        bne     @have
        pshs    x
        ldb     <oslot
        lbsr    span
        inc     <sdone
        puls    x
@have   lda     <sright
        cmpa    <sleft
        lblt    @ns                     nothing of the slot is seen
        ldb     ,x+                     the draws (DrawSlotDecorations, DrawSlotDoor), each a sprite with its clip
        stb     <tmp
        ldu     <optr
@dc     cmpu    #OLIST_END-12
        bhs     @dd
        ldd     ,x                      its address (and mirror bit), its physical block
        std     ,u++
        lda     2,x
        sta     ,u+
        ldd     3,x                     x, y
        std     ,u++
        ldd     5,x
        std     ,u++
        lda     7,x                     the clip's columns, within the slot's span
        cmpa    <sleft
        bhs     @x0
        lda     <sleft
@x0     sta     ,u+
        lda     8,x
        cmpa    <sright
        bls     @x1
        lda     <sright
@x1     sta     ,u+
        ldd     9,x                     its lines
        std     ,u++
        leax    11,x
        dec     <tmp
        lbne    @dc
@dd     stu     <optr
@nf     inc     <ofi
        lda     <ofi
        cmpa    #NFACE
        lblo    @f
        jsr     LOWC+3                  after the door: the monsters (monst), then (step N5h) the things in flight
@ns     inc     <oi
        lda     <oi
        cmpa    #18
        lblo    @s
        ldx     <optr
        clr     ,x+
        clr     ,x
        rts

* span: B = a slot: ComputeViewSpan (ovl4:0097), its columns into sleft and sright (sright < sleft:
* none). Each view cell's front wall narrows it: a door by its two bounds (L_SPAND), any other wall
* with a picture by its adjustment (L_SPANW): -40 none, -41 nothing seen, above 0 the right edge,
* below 0 the left
span    clr     <sleft
        lda     #22
        sta     <sright
        lda     #18
        mul
        tfr     d,y
        leax    L_SPANW,y
        stx     <swp
        tfr     y,d
        lslb
        rola
        addd    #L_SPAND
        std     <sdp
        clr     <si
@i      ldb     <si
        lslb
        ldu     #vcell
        ldx     b,u
        ldb     <front
        ldb     b,x                     the cell's front wall type
        stb     <shead
        ldx     #L_FLAGS
        abx
        lda     ,x
        bita    #8
        bne     @door
        ldx     #L_VMPSET
        ldb     <shead
        abx
        tst     ,x
        beq     @next                   no picture
        ldx     <swp
        ldb     <si
        lda     b,x                     the adjustment
        cmpa    #-40
        beq     @next
        cmpa    #-41
        bne     @adj
        lda     #22
        sta     <sleft
        clr     <sright
        rts
@adj    tsta
        beq     @next
        bmi     @neg
        cmpa    <sright
        bge     @next
        sta     <sright
        bra     @chk
@neg    nega
        cmpa    <sleft
        ble     @next
        sta     <sleft
        bra     @chk
@door   ldx     <sdp
        ldb     <si
        lslb
        abx
        lda     ,x
        cmpa    <sleft
        ble     @d2
        sta     <sleft
@d2     lda     1,x
        cmpa    <sright
        bge     @chk
        sta     <sright
@chk    lda     <sright
        cmpa    <sleft
        blt     @x
@next   inc     <si
        lda     <si
        cmpa    #18
        blo     @i
@x      rts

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

* bmap: the hidden screen's first three blocks in slots 4 to 6 (step N5h: also the bursts' mask, rcom.asm lowc)
bmap    lda     <shown
        ldb     #PHYS_SCRB
        tsta
        beq     @b
        ldb     #PHYS_SCRA
@b      stb     $FFA4
        incb
        stb     $FFA5
        incb
        stb     $FFA6
        rts

* blit: the map's 330 blocks to the hidden screen's view (176 by 120 at the top left) (src/boot/p6309.asm: a 6309's
* patch from here to ovl)
blit    bsr     bmap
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

* ovl: OLIST's sprites onto the hidden screen (still in slots 4 to 6 after blit), in order
ovl     ldy     #OLIST
@o      ldd     ,y                      0 ends
        beq     @x
        lbsr    spr
        leay    11,y
        bra     @o
@x      rts

* spr: Y -> a sprite command (its address in the block window, bit 15 set to draw it mirrored; its
* physical block; x and y as signed words; the clip's columns x0 and x1 in 8-pixel columns, its lines y0
* and y1): the sprite onto the hidden screen inside the clip, each byte (screen AND mask) OR pixels
* (tools/nbake.py blit_sprite): each line of the sprite is its first byte drawn, the count, the (mask,
* pixels) pairs. Mirrored, a line is drawn from its last pair to its first, each byte's two pixels swapped
* through SWAP (a monster's mirrored frames, step M2). Keeps Y
spr     pshs    y
        lda     2,y
        cmpa    <curpg
        beq     @p
        sta     BWINREG
        sta     <curpg
@p      ldd     ,y                      the sprite: its width in bytes, its height, its rows
        sta     <smir
        anda    #$7F
        tfr     d,x
        ldd     3,y
        asra
        rorb
        std     <sx
        ldd     5,y
        std     <sy
        ldb     ,x
        stb     <swb
        lda     7,y                     the first column: x0 * 4 or the sprite's
        lsla
        lsla
        tfr     a,b
        clra
        cmpd    <sx
        bge     @a
        ldd     <sx
@a      std     <sca
        lda     8,y                     the column after the last: x1 * 4 or the sprite's
        lsla
        lsla
        tfr     a,b
        clra
        std     <scb
        ldb     <swb
        clra
        addd    <sx
        cmpd    <scb
        bge     @b
        std     <scb
@b      ldd     <scb
        cmpd    <sca
        lble    @none
        ldb     9,y                     the first line: y0 or the sprite's (y0's bit 7: the flash, step N5e)
        stb     sfl
        andb    #$7F
        clra
        cmpd    <sy
        bge     @c
        ldd     <sy
@c      std     <sra
        lda     10,y                    the line after the last: y1 or the sprite's
        tfr     a,b
        clra
        std     <srb
        ldb     1,x
        clra
        addd    <sy
        cmpd    <srb
        bge     @d
        std     <srb
@d      ldd     <srb
        cmpd    <sra
        lble    @none
        subd    <sra
        stb     <srows                  the lines to draw
        ldd     <sca                    the clip in the sprite's bytes: slo to shi - 1
        subd    <sx
        stb     <slo
        ldd     <scb
        subd    <sx
        stb     <shi
        leax    2,x                     its first line
        ldd     <sra                    the lines above the clip, skipped
        subd    <sy
        tstb
        beq     @r0
        tfr     b,a
@sk     ldb     1,x
        lslb
        addb    #2
        abx
        deca
        bne     @sk
@r0     lda     <sra+1                  the screen: $8000 + y0 * 160 + x / 2
        ldb     #160
        mul
        addd    #$8000
        addd    <sx
        std     <stmp
        ldy     #SWAP+128
@row    ldd     ,x                      the line: its first byte drawn, its count
        sta     <rl
        tst     <smir
        bmi     @mrow
        addb    <rl
        cmpb    <shi
        bls     @e1
        ldb     <shi
@e1     stb     <rc1
        cmpa    <slo
        bhs     @e2
        lda     <slo
@e2     sta     <rc0
        cmpa    <rc1
        bhs     @nx                     nothing of it in the clip
        pshs    x
        suba    <rl
        lsla
        adda    #2
        tfr     a,b
        abx
        ldu     <stmp
        ldb     <rc0
        leau    b,u
        ldb     <rc1
        subb    <rc0
        tst     sfl
        bmi     @fl
@byte   lda     ,u
        anda    ,x+
        ora     ,x+
        sta     ,u+
        decb
        bne     @byte
        bra     @pl
@fl     lda     ,x++                    the flash (FlashMonsterHit): every pixel drawn in colour 15
        coma
        ora     ,u
        sta     ,u+
        decb
        bne     @fl
@pl     puls    x
@nx     ldb     1,x                     the next line
        lslb
        addb    #2
        abx
        ldd     <stmp
        addd    #160
        std     <stmp
        dec     <srows
        bne     @row
@none   puls    y,pc
* a mirrored line: its bytes are at wb - left - n to wb - left - 1 on screen, the first from its last pair
@mrow   lda     <swb
        suba    <rl
        pshs    b
        suba    ,s+                     A: the first byte, mirrored; B: the count
        sta     <rc0
        addb    <rc0
        cmpb    <shi
        bls     @m1
        ldb     <shi
@m1     stb     <rc1
        cmpa    <slo
        bhs     @m2
        lda     <slo
@m2     sta     <rc0
        cmpa    <rc1
        bhs     @nx
        pshs    x
        lda     <swb                    after the pair drawn first: 2 + 2 * (wb - rc0 - left)
        suba    <rc0
        suba    <rl
        lsla
        adda    #2
        tfr     a,b
        abx
        ldu     <stmp
        ldb     <rc0
        leau    b,u
        ldb     <rc1
        subb    <rc0
        stb     <scnt
        tst     sfl
        bmi     @mf
@mb     ldb     ,-x                     the pixels, swapped
        lda     b,y
        sta     <spx
        ldb     ,-x                     the mask, swapped
        lda     b,y
        anda    ,u
        ora     <spx
        sta     ,u+
        dec     <scnt
        bne     @mb
        puls    x
        bra     @nx
@mf     leax    -1,x                    the flash, mirrored: the mask's pixels in colour 15
        ldb     ,-x
        lda     b,y
        coma
        ora     ,u
        sta     ,u+
        dec     <scnt
        bne     @mf
        puls    x
        bra     @nx

* items: DrawSlotItems (ovl4:0AD0) for the slot oslot, before its door: the cell's items (I_CELLS) as
* sprite commands into OLIST, each at the place, size and clip the baker's tables give for the facing,
* slot and its place in the cell, less half its width and its height, plus its jitter; not when the
* slot's front wall has a picture without flag bit 7 (the party's own slot: always). Carry set: the
* slot's span is empty, nothing of it is drawn.
items   ldb     <oslot
        lslb
        ldu     #vcell
        ldd     b,u                     the cell: (its maze address - L_MAZE) / 4
        subd    #L_MAZE
        lsra
        rorb
        lsra
        rorb
        lslb
        rola
        addd    #I_CELLS
        tfr     d,x
        ldx     ,x
        lbeq    @back
        stx     it_ptr
        ldb     <oslot
        lslb
        ldu     #vcell
        ldx     b,u
        ldb     <front
        ldb     b,x
        stb     it_tile
        lda     <oslot
        cmpa    #16
        bne     @fl
        lda     #$80
        bra     @g
@fl     ldx     #L_FLAGS
        abx
        lda     ,x
@g      sta     it_flags
        ldx     #L_VMPSET
        ldb     it_tile
        abx
        tst     ,x
        beq     @ok
        tst     it_flags
        lbpl    @back
@ok     tst     <sdone
        bne     @sp
        ldb     <oslot
        lbsr    span
        inc     <sdone
@sp     lda     <sright
        cmpa    <sleft
        bge     @vis
        orcc    #1                      nothing of the slot is seen
        rts
@vis
        ldx     it_ptr
        ldb     ,x+
        stb     it_count
@it     stx     it_ptr
        lda     ,x                      its place: 0 to 3, or 8 a niche (4 in I_POS)
        cmpa    #8
        bne     @n
        lda     #4
        bra     @c
@n      cmpa    #4
        lbhs    @inx
@c      pshs    a
        lda     <dir                    I_POS + ((dir * 18 + slot) * 5 + place) * 5
        ldb     #18
        mul
        addb    <oslot
        lda     #5
        mul
        addb    ,s+
        adca    #0
        std     it_tmp
        lslb
        rola
        lslb
        rola
        addd    it_tmp
        addd    #I_POS
        tfr     d,u
        stu     it_pos
        lda     ,u                      the size, -1 none
        lbmi    @inx
        ldb     <sleft                  the clip: the slot's span
        stb     it_c0
        ldb     <sright
        stb     it_c1
        clr     it_y
        ldb     3,u
        stb     it_y+1
        tst     4,u                     before a door: gItemClipSlot's span, 4 lines up
        beq     @pic
        lda     it_flags
        bita    #8
        beq     @pic
        ldd     it_y
        subd    #4
        std     it_y
        ldx     #I_CLIP
        ldb     <oslot
        lda     b,x
        bmi     @pic
        ldb     <sleft
        pshs    b
        ldb     <sright
        pshs    b
        tfr     a,b
        lbsr    span
        lda     <sleft
        sta     it_c0
        lda     <sright
        sta     it_c1
        puls    b
        stb     <sright
        puls    b
        stb     <sleft
        ldu     it_pos
@pic    ldx     it_ptr                  the picture's sprite at that size: page, address, width, height
        ldx     3,x
        lda     ,u
        ldb     #5
        mul
        abx
        ldd     1,u                     x: the place less half the width (its width in bytes), plus the jitter
        subb    3,x
        sbca    #0
        std     it_x
        ldu     it_ptr
        ldb     1,u
        sex
        addd    it_x
        std     it_x
        ldd     it_y                    y: less the height, plus the jitter
        subb    4,x
        sbca    #0
        std     it_y
        ldb     2,u
        sex
        addd    it_y
        std     it_y
        ldu     <optr
        cmpu    #OLIST_END-12
        bhs     @inx
        ldd     1,x                     a sprite command: the address, the physical block
        std     ,u++
        lda     ,x
        sta     ,u+
        ldd     it_x
        andb    #$FE                    DrawShapeClipped: x even
        std     ,u++
        ldd     it_y
        std     ,u++
        lda     it_c0
        sta     ,u+
        lda     it_c1
        sta     ,u+
        ldd     #120
        std     ,u++
        stu     <optr
@inx    ldx     it_ptr
        leax    5,x
        dec     it_count
        lbne    @it
@back   andcc   #$FE
        rts

* monst: DrawSlotMonsters (ovl4:0D1B) for the slot oslot, below 15, after its door: the 30 monsters
* (L_MONS, written by the rules: src/rules/monst.c r_mpost) in its cell, each in the place gMonsterDrawOrder gives its place in the cell for the facing
* (a later one over an earlier), drawn far half first as sprite commands: its shape by the walk phase,
* the facing and its own (the mirror-step table for its type's bit), the attack frames in the nearest
* row, at the size of the slot's row; at the place for the slot and its place in the cell, less half
* its width and its height, lower for its type's bit, plus its draw offset
monst   lda     <oslot
        cmpa    #15
        lbhs    @x
        ldb     <oslot
        lslb
        ldu     #vcell
        ldd     b,u
        subd    #L_MAZE
        lsra
        rorb
        lsra
        rorb
        std     mn_cell
        lbeq    @x
        ldx     #mn_arr
        ldb     #10
@cl     clr     ,x+
        decb
        bne     @cl
        ldy     #L_MONS
        lda     #30
        sta     mn_p
        clr     mn_steps                (any found)
@sc     ldd     2,y
        cmpd    mn_cell
        bne     @scn
        lda     <dir
        ldb     #5
        mul
        addb    4,y
        ldx     #M_ORDER
        ldb     b,x
        lslb
        ldx     #mn_arr
        sty     b,x
        inc     mn_steps
@scn    leay    10,y
        dec     mn_p
        bne     @sc
        tst     mn_steps
        lbeq    @x
        tst     <sdone
        bne     @sp
        ldb     <oslot
        lbsr    span
        inc     <sdone
@sp     lda     <sright
        cmpa    <sleft
        lblt    @x
        ldx     #M_SHRINK
        ldb     <oslot
        lda     b,x
        sta     mn_steps
        clr     mn_p
@p      ldb     mn_p
        lslb
        ldx     #mn_arr
        ldy     b,x
        lbeq    @pn
        ldb     ,y                      its type's bits
        ldx     #M_TYPE
        abx
        lda     ,x
        sta     mn_tf
        ldb     <dir                    (phase << 4) + facing * 4 + its facing
        lslb
        lslb
        addb    5,y
        lda     6,y
        lsla
        lsla
        lsla
        lsla
        pshs    a
        addb    ,s+
        ldx     #M_FRAMES
        lda     mn_tf
        bita    #2
        beq     @t
        leax    32,x
@t      lda     b,x
        tst     mn_steps                the nearest row: the attack frames
        bne     @na
        ldb     7,y
        cmpb    #$FE
        bne     @a2
        lda     #5
        bra     @na
@a2     cmpb    #$FF
        bne     @na
        lda     #6
@na     sta     mn_spr
        bpl     @pos
        nega
@pos    sta     mn_abs
        clrb                            the sprite: (((kind * 6 + shape - 1) * 3 + steps) * 2 + mirror) * 5
        tst     1,y
        beq     @k0
        ldb     #6
@k0     addb    mn_abs
        decb
        lda     #3
        mul
        addb    mn_steps
        lslb
        tst     mn_spr
        bpl     @nm
        incb
@nm     lda     #5
        mul
        addd    #M_SPR
        tfr     d,x
        tst     ,x
        lbeq    @pn
        stx     mn_ent
        lda     4,y                     the place: gViewRelativePos, or 4 the centre
        cmpa    #4
        beq     @b4
        ldb     <dir
        lslb
        lslb
        addb    4,y
        ldu     #M_REL
        lda     b,u
@b4     pshs    a
        lda     <oslot
        ldb     #5
        mul
        addb    ,s+
        lda     #3
        mul
        addd    #M_POS
        tfr     d,u
        ldd     ,u
        std     mn_x
        clr     mn_y
        ldb     2,u
        stb     mn_y+1
        lda     mn_tf                   lower for the type's bit, shapes 1, 4, 5, 6
        bita    #1
        beq     @ny
        lda     mn_abs
        cmpa    #1
        beq     @ya
        cmpa    #3
        bls     @ny
@ya     ldx     #M_YADJ
        ldb     mn_steps
        ldb     b,x
        clra
        addd    mn_y
        std     mn_y
@ny     ldx     mn_ent
        ldd     mn_x                    less half the width (its width in bytes), less the height
        subb    3,x
        sbca    #0
        std     mn_x
        ldd     mn_y
        subb    4,x
        sbca    #0
        std     mn_y
        lda     8,y                     plus the draw offset: x the high nibble, y the low
        lsra
        lsra
        lsra
        lsra
        tfr     a,b
        clra
        addd    mn_x
        std     mn_x
        lda     8,y
        anda    #$0F
        tfr     a,b
        clra
        addd    mn_y
        std     mn_y
        ldu     <optr
        cmpu    #OLIST_END-12
        bhs     @pn
        ldd     1,x                     the address (bit 15: mirrored), the physical block
        std     ,u++
        lda     ,x
        sta     ,u+
        ldd     mn_x
        andb    #$FE
        std     ,u++
        ldd     mn_y
        std     ,u++
        lda     <sleft
        sta     ,u+
        lda     <sright
        sta     ,u+
        ldb     #120
        lda     9,y                     y0 0, or $80 the flash (the rules' view record: step N5e)
        std     ,u++
        stu     <optr
@pn     inc     mn_p
        lda     mn_p
        cmpa    #5
        lblo    @p
@x      rts

        ENDSECTION

* splash.inc: the start's loading screen (src/boot/boot1.asm draws it, src/kern/intro.asm ends it). A GIME text
* screen of 40 by 24 cells with attributes in physical block SPL_BLK, which nothing else writes from boot1 to the
* intro's first picture (the intro's op stream fills $30 to $35; its end reads $30 to $37 back from START.IMG).
* An attribute: bits 5 to 3 the character's colour (palette 8 + n), bits 2 to 0 the cell's (palette n).
SPL_BLK         EQU     $37
SPL_VOFF        EQU     SPL_BLK*$400    the GIME's vertical offset ($FF9D): the block's address / 8
SPL_BAR         EQU     19*80+4*2       the bar: row 19, from column 4
SPL_W           EQU     32              its cells
SPL_ST          EQU     $0800           the bar's state, past the text (1,920 bytes):
SP_MAG          EQU     SPL_ST          "SP" while the bar runs
SP_K            EQU     SPL_ST+2        sectors a cell
SP_CNT          EQU     SPL_ST+3        sectors since the last cell
SP_N            EQU     SPL_ST+4        cells drawn
A_FULL          EQU     $02             a cell of the bar done (palette 2, gold), and to do (palette 1)
A_TODO          EQU     $01

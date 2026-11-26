* rules.inc: the rules' bank as the kernel calls it (step N5a, src/rules/rhead.asm, src/kern/n1.asm rcall)
PHYS_RULES      EQU     $1F             the bank's physical block (tools/nbake.py PHYS_RULES), at $6000 while it runs
R_SRAND         EQU     $6000           r_srand(hi, lo): the random state (src/rules/dice.c)
R_RAND          EQU     $6003           r_rand(): the next random number, 0 to 32767
R_ROLL          EQU     $6006           r_roll(count, sides, bonus): RollDice (082C:0458)
R_SELFTEST      EQU     $6009           r_selftest(out, n): the harness's check of the dice (lua/n1.lua)
R_BSS           EQU     $1FC0           the rules' variables, to $1FFF (src/rules/rules.link), cleared at boot

* rhead.asm: the head of the rules' bank (step N5a, docs/PLAN.md 4.5): a jump table at $6000, one LBRA an entry,
* in the order of src/rules/rules.inc, which the kernel calls through rcall (src/kern/n1.asm). The C behind it
* is CMOC's (src/rules/*.c): arguments pushed as words, the first on top; the answer in D (a byte in B); X, Y and
* D changed, U kept. CMOC's runtime (libcmoc-crt-void, libcmoc-std-void) is linked after the C in this bank.
        SECTION rhead
        IMPORT  _r_srand,_r_rand,_r_roll,_r_selftest
        lbra    _r_srand
        lbra    _r_rand
        lbra    _r_roll
        lbra    _r_selftest
        ENDSECTION

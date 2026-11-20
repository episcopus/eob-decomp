/* arena.c: the arena, the program loader and the code address table (tcport.h). */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#if defined(TC_DRVSTAT) || defined(TC_PALSTAT)
#include <unistd.h>
#endif

#include "tcport.h"
#include "driver.h"

u8 tc_mem[TC_MEM_SIZE] = {0};
#ifdef TC_SCREEN4
u8 tc_scr4_raw;
#endif

#ifdef TC_PTR_PROFILE
#include <unistd.h>
/* the CoCo port's pointer study (ports/coco3, step C5c; never in the shipped builds): for each
   target type the profile numbers (TC_PTR), how many dereferences went into DGROUP, the program's
   image below it, the far heap above it and anywhere else; written at exit to
   $TC_PTRPROF_OUT.<pid> as lines "type dgroup image heap other" */
static u32 tc_ptr_n[1024][4];
static void tc_ptr_dump(void)
{
    const char *prefix = getenv("TC_PTRPROF_OUT");
    char path[1024];
    FILE *f;
    if (!prefix) {
        return;
    }
    snprintf(path, sizeof path, "%s.%ld", prefix, (long)getpid());
    f = fopen(path, "w");
    if (!f) {
        return;
    }
    for (int i = 0; i < 1024; i++) {
        if (tc_ptr_n[i][0] | tc_ptr_n[i][1] | tc_ptr_n[i][2] | tc_ptr_n[i][3]) {
            fprintf(f, "%d %u %u %u %u\n", i, tc_ptr_n[i][0], tc_ptr_n[i][1], tc_ptr_n[i][2], tc_ptr_n[i][3]);
        }
    }
    fclose(f);
}
farptr tc_ptr_note(u16 type, farptr p)
{
    static int once;
    u16 seg = TC_SEG(p);
    int k = seg == tc_ds ? 0 : (seg >= tc_load_seg && seg < tc_ds) ? 1 : (seg > tc_ds && seg < 0xA000u) ? 2 : 3;
    if (!once) {
        once = 1;
        atexit(tc_ptr_dump);
    }
    if (type < 1024 && tc_ptr_n[type][k] != 0xFFFFFFFFu) {
        tc_ptr_n[type][k]++;
    }
    return p;
}
#endif

#ifdef TC_PROFILE
#include <unistd.h>
/* the counts of TC_PROFILE (tcport.h): reads and writes of each byte, written at exit to the file
   $TC_PROFILE_OUT.<pid> as four arrays of TC_MEM_SIZE little-endian u32: the game's reads and
   writes, then those of the files built with TC_PROF_ENGINE */
static u32 *tc_prof_n[4];
static void tc_prof_dump(void)
{
    const char *prefix = getenv("TC_PROFILE_OUT");
    char path[1024];
    FILE *f = NULL;
    if (prefix) {
        snprintf(path, sizeof path, "%s.%ld", prefix, (long)getpid());
        f = fopen(path, "wb");
    }
    if (f) {
        for (int k = 0; k < 4; k++) {
            fwrite(tc_prof_n[k], sizeof(u32), TC_MEM_SIZE, f);
        }
        fclose(f);
    }
}
void tc_prof(u32 a, int write)
{
    if (!tc_prof_n[0]) {
        for (int k = 0; k < 4; k++) {
            tc_prof_n[k] = calloc(TC_MEM_SIZE, sizeof(u32));
        }
        atexit(tc_prof_dump);
    }
    if (a < TC_MEM_SIZE && tc_prof_n[write][a] != 0xFFFFFFFFu) {
        tc_prof_n[write][a]++;
    }
}
#endif
u16 tc_load_seg;
u16 tc_ds;
u16 tc_ss;
u16 tc_sp;
u64 tc_state;
u32 tc_hot_reads;
u32 tc_accesses;
u8 tc_in_handler;
u8 tc_hot[TC_MEM_SIZE / 8u] = {0};
u8 tc_hot_watch;

/* a loop's idle turn outside a replay (the self-test, the per-function test): nothing to deliver */
__attribute__((weak)) void tc_spin_idle(void) {}
u8 tc_live;
u32 tc_turns;
u32 tc_poll_mask = 0xFFFFu;
__attribute__((weak)) void tc_live_poll(void) {}
/* the replay's trace of reads of handler-written bytes (irq.c); nothing outside it */
__attribute__((weak)) void tc_hot_read(u32 a) { (void)a; }

void (*tc_fail_hook)(int code, const char *msg);

void tc_fail(int code, const char *fmt, ...)
{
    char msg[256];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(msg, sizeof msg, fmt, ap);
    va_end(ap);
    if (tc_fail_hook != NULL) {
        tc_fail_hook(code, msg);
    }
    fprintf(stderr, "tcport: %s\n", msg);
    exit(code);
}

farptr tc_copy(farptr dst, farptr src, u16 n)
{
    u16 i;
    for (i = 0; i < n; i++) {
        tc_st_u8(tc_fp_add(dst, i), tc_ld_u8(tc_fp_add(src, i)));
    }
    return dst;
}

void tc_put(farptr dst, const u8 *src, u16 n)
{
    u16 i;
    for (i = 0; i < n; i++) {
        tc_st_u8(tc_fp_add(dst, i), src[i]);
    }
}

void tc_get(u8 *dst, farptr src, u16 n)
{
    u16 i;
    for (i = 0; i < n; i++) {
        dst[i] = tc_ld_u8(tc_fp_add(src, i));
    }
}

void tc_zero(farptr dst, u16 n)
{
    u16 i;
    for (i = 0; i < n; i++) {
        tc_st_u8(tc_fp_add(dst, i), 0);
    }
}

tc_frame tc_frame_enter(u16 size)
{
    tc_frame f;
    u16 need = (u16)((size + 1u) & ~1u);
    if (tc_ss == 0 || tc_sp < need) {
        tc_fail(70, "the arena stack (%04X:%04X) has no room for a frame of %u bytes", tc_ss, tc_sp, size);
    }
    f.sp = tc_sp;
    tc_sp = (u16)(tc_sp - need);
    f.base = TC_MKFP(tc_ss, tc_sp);
    return f;
}

#define CODE_MAX 4096u

static struct {
    farptr addr;
    tc_fn fn;
    const char *name;
} code[CODE_MAX];
static unsigned code_count;

void tc_code_register(farptr addr, tc_fn fn, const char *name)
{
    unsigned i;
    for (i = 0; i < code_count; i++) {
        if (code[i].addr == addr) {
            code[i].fn = fn;
            code[i].name = name;
            return;
        }
    }
    if (code_count == CODE_MAX) {
        tc_fail(70, "code table full at %s", name);
    }
    code[code_count].addr = addr;
    code[code_count].fn = fn;
    code[code_count].name = name;
    code_count++;
}

tc_fn tc_code_find(farptr addr)
{
    unsigned i;
    for (i = 0; i < code_count; i++) {
        if (code[i].addr == addr) {
            return code[i].fn;
        }
    }
    return 0;
}

/* the routines entered with their argument bytes (driver.h) */
static struct {
    farptr addr;
    tc_argfn fn;
    const char *name;
} argcode[CODE_MAX];
static unsigned argcode_count;

void tc_code_register_args(farptr addr, tc_argfn fn, const char *name)
{
    unsigned i;
    for (i = 0; i < argcode_count; i++) {
        if (argcode[i].addr == addr) {
            argcode[i].fn = fn;
            argcode[i].name = name;
            return;
        }
    }
    if (argcode_count == CODE_MAX) {
        tc_fail(70, "code table full at %s", name);
    }
    argcode[argcode_count].addr = addr;
    argcode[argcode_count].fn = fn;
    argcode[argcode_count].name = name;
    argcode_count++;
}

tc_argfn tc_code_find_args(farptr addr)
{
    unsigned i;
    for (i = 0; i < argcode_count; i++) {
        if (argcode[i].addr == addr) {
            return argcode[i].fn;
        }
    }
    return 0;
}

#ifdef TC_PALSTAT
/* Step C7a1a: at each SetPalette (MCGA.OVL 1BE3) the pixels of the screen page the game has not drawn
   again since: per palette change, how many pixels were carried over, and how many of those change
   colour (the DAC's entry for their index differs, old to new), at the next change, 200 and 1000 driver
   calls later. Written at exit to $TC_PALSTAT.<pid>. */
u8 tc_palcarry[64000];
#define PS_MAX 64
#define PS_H0 200u
#define PS_H1 1000u
static struct {
    u32 call, hash;
    u16 dac_changed;
    u8 idx[64000];
    u8 changed[256];
    u32 carried[3], stale[3], nonblack[3];
    u8 done[3];
} *ps_ev[PS_MAX];
static int ps_n;
static u8 ps_dac[768];
static u32 ps_calls;
static void ps_measure(int e, int h)
{
    u32 c = 0, st = 0, nb = 0;
    for (u32 i = 0; i < 64000u; i++) {
        if (tc_palcarry[i]) {
            c++;
            if (ps_ev[e]->changed[ps_ev[e]->idx[i]]) {
                st++;
            }
            if (ps_ev[e]->idx[i]) {
                nb++;
            }
        }
    }
    ps_ev[e]->carried[h] = c;
    ps_ev[e]->stale[h] = st;
    ps_ev[e]->nonblack[h] = nb;
    ps_ev[e]->done[h] = 1;
}
static void ps_dump(void)
{
    char pth[1024];
    FILE *f;
    if (!getenv("TC_PALSTAT")) {
        return;
    }
    if (ps_n && !ps_ev[ps_n - 1]->done[2]) {
        ps_measure(ps_n - 1, 2);
    }
    snprintf(pth, sizeof pth, "%s.%ld", getenv("TC_PALSTAT"), (long)getpid());
    f = fopen(pth, "w");
    if (!f) {
        return;
    }
    for (int e = 0; e < ps_n; e++) {
        fprintf(f, "%d %u %08X %u", e, ps_ev[e]->call, ps_ev[e]->hash, ps_ev[e]->dac_changed);
        for (int h = 0; h < 3; h++) {
            fprintf(f, " %d %u %u %u", ps_ev[e]->done[h], ps_ev[e]->carried[h], ps_ev[e]->stale[h], ps_ev[e]->nonblack[h]);
        }
        fprintf(f, "\n");
    }
    fclose(f);
}
static void ps_tick(void)
{
    static int once;
    if (!once) {
        once = 1;
        atexit(ps_dump);
    }
    ps_calls++;
    if (ps_n) {
        int e = ps_n - 1;
        if (!ps_ev[e]->done[0] && ps_calls - ps_ev[e]->call >= PS_H0) {
            ps_measure(e, 0);
        }
        if (!ps_ev[e]->done[1] && ps_calls - ps_ev[e]->call >= PS_H1) {
            ps_measure(e, 1);
        }
    }
}
static void ps_event(const u8 *b)
{
    u32 a = TC_LINEAR(TC_MKFP((u16)(b[2] | (b[3] << 8)), (u16)(b[0] | (b[1] << 8))));
    u8 nd[768];
    u32 h = 2166136261u;
    if (ps_n && !ps_ev[ps_n - 1]->done[2]) {
        ps_measure(ps_n - 1, 2);
    }
    if (ps_n >= PS_MAX) {
        return;
    }
    for (int i = 0; i < 768; i++) {
        nd[i] = (u8)(tc_mem[(a + (u32)i) & 0xFFFFFu] & 0x3F);
        h = (h ^ nd[i]) * 16777619u;
    }
    ps_ev[ps_n] = calloc(1, sizeof *ps_ev[ps_n]);
    ps_ev[ps_n]->call = ps_calls;
    ps_ev[ps_n]->hash = h;
    for (int i = 0; i < 256; i++) {
        ps_ev[ps_n]->changed[i] = (u8)(memcmp(ps_dac + 3 * i, nd + 3 * i, 3) != 0);
        ps_ev[ps_n]->dac_changed += ps_ev[ps_n]->changed[i];
    }
    for (u32 i = 0; i < 64000u; i++) {
        ps_ev[ps_n]->idx[i] = tc_mem[0xA0000u + i];
        tc_palcarry[i] = 1;
    }
    memcpy(ps_dac, nd, 768);
    ps_n++;
}
#endif

#ifdef TC_SCREEN4_VERIFY
void scr4_verify(const char *where);
#endif
int tc_code_call_args(farptr addr, const u8 *args, u16 n, tc_regs *r, u32 *ret)
{
    u8 b[TC_ARG_MAX];
    tc_argfn fn = tc_code_find_args(addr);
    if (fn == 0) {
        return 0;
    }
    if (n > TC_ARG_MAX) {
        tc_fail(70, "%u argument bytes for the routine at %04X:%04X", n, TC_SEG(addr), TC_OFF(addr));
    }
    memset(b, 0, sizeof b);
    if (n) {
        memcpy(b, args, n);
    }
    memset(r, 0, sizeof *r);
#ifdef TC_SCREEN4_VERIFY
    {
        static u16 last_off;
        char where[48];
        snprintf(where, sizeof where, "the driver call at %04X", last_off);
        scr4_verify(where);
        last_off = TC_OFF(addr);
    }
#endif
#ifdef TC_PALSTAT
    ps_tick();
    if (TC_OFF(addr) == 0x1BE3u) {
        ps_event(b);
    }
#endif
#ifdef TC_DRVSTAT
    /* the CoCo port's driver study (ports/coco3, step C7; never in the shipped builds): one line a
       driver call to $TC_DRVSTAT.<pid>: the offset, gDrawPage (ds:8115) and 20 argument bytes */
    {
        static FILE *drvstat;
        if (!drvstat && getenv("TC_DRVSTAT")) {
            char pth[1024];
            snprintf(pth, sizeof pth, "%s.%ld", getenv("TC_DRVSTAT"), (long)getpid());
            drvstat = fopen(pth, "w");
        }
        if (drvstat) {
            fprintf(drvstat, "%04X dp=%u", TC_OFF(addr), (unsigned)tc_mem[(u32)tc_ds * 16u + 0x8115u]);
            for (int i = 0; i < 20; i++) {
                fprintf(drvstat, " %02X", b[i]);
            }
            fprintf(drvstat, "\n");
        }
    }
#endif
    *ret = fn(b, r);
    return 1;
}

#ifdef TC_HYBRID
#include "hybrid.h"
#endif

u32 tc_code_far(farptr addr, const u8 *args, u16 n, const char *site)
{
    tc_regs r;
    u32 v;
    if (tc_code_call_args(addr, args, n, &r, &v)) {
        return v;
    }
#ifdef TC_HYBRID
    (void)site;
    return tc_hybrid_far(addr, args, n);
#else
    (void)args;
    (void)n;
    tc_fail(70, "no C function at %04X:%04X (load-relative %04X:%04X), called from %s",
            TC_SEG(addr), TC_OFF(addr), (u16)(TC_SEG(addr) - tc_load_seg), TC_OFF(addr), site);
#endif
}

void tc_unported(const char *name, const char *addr)
{
    tc_fail(71, "%s (%s) is not ported yet", name, addr);
}

static u16 word_at(const u8 *b) { return (u16)(b[0] | (b[1] << 8)); }

int tc_load_program(const char *path, u16 load_seg, u16 ds_para)
{
    FILE *f;
    long size;
    u8 *file;
    u32 header, image, pages, last, nrel, relofs, i;

    f = fopen(path, "rb");
    if (f == NULL) {
        fprintf(stderr, "tcport: cannot open %s\n", path);
        return -1;
    }
    fseek(f, 0, SEEK_END);
    size = ftell(f);
    fseek(f, 0, SEEK_SET);
    file = malloc((size_t)size);
    if (file == NULL || fread(file, 1, (size_t)size, f) != (size_t)size) {
        fprintf(stderr, "tcport: cannot read %s\n", path);
        fclose(f);
        free(file);
        return -1;
    }
    fclose(f);
    if (size < 0x1C || file[0] != 'M' || file[1] != 'Z') {
        fprintf(stderr, "tcport: %s is not an MZ program\n", path);
        free(file);
        return -1;
    }
    last = word_at(file + 2);
    pages = word_at(file + 4);
    nrel = word_at(file + 6);
    header = (u32)word_at(file + 8) * 16u;
    relofs = word_at(file + 0x18);
    /* The load module: pages of 512 bytes, the last one `last` bytes long (0: full), less the
       header. The FBOV overlay data after it stays in the file, as DOS leaves it. */
    image = pages * 512u - (last ? 512u - last : 0u) - header;
    if ((u32)load_seg * 16u + image > TC_MEM_SIZE || header + image > (u32)size) {
        fprintf(stderr, "tcport: %s does not fit\n", path);
        free(file);
        return -1;
    }
    memcpy(tc_mem + (u32)load_seg * 16u, file + header, image);
    for (i = 0; i < nrel; i++) {
        const u8 *r = file + relofs + i * 4u;
        farptr at = TC_MKFP((u16)(word_at(r + 2) + load_seg), word_at(r));
        tc_st_u16(at, (u16)(tc_ld_u16(at) + load_seg));
    }
    tc_load_seg = load_seg;
    tc_ds = (u16)(load_seg + ds_para);
    /* the stack the header names (EOB.EXE: 312D:0080 in the load module); its top is where Turbo
       C's start-up puts SP, _stklen bytes in [H: 1000h, the default; M3 reads the oracle's] */
    tc_ss = (u16)(word_at(file + 0x0E) + load_seg);
    tc_sp = 0x1000u;
    free(file);
    return 0;
}

void tc_hot_range(farptr p, u16 n)
{
    u16 i;
    for (i = 0; i < n; i++) {
        u32 a = TC_LINEAR(tc_fp_add(p, i));
        tc_hot[a >> 3] |= (u8)(1u << (a & 7u));
    }
}

// fmscan.cpp: the OPL2 as the CoCo's AdLib music needs it (tools/nfm.py), on ymfm's YM3812 (the AdLib's 3.579545 MHz,
// 49,716 samples a second), the same model as the DOS port's references (ports/dos/sound/render.cpp).
//
//   fmscan trace IN.txt HZ        a chip log (render.cpp's text form) played on the chip; at each tick of HZ a line per
//                                 channel: "TICK CH KEY NEW FNUM BLOCK r20 r23 r40 r43 r60 r63 r80 r83 rE0 rE3 rC0 A1 A2",
//                                 KEY the channel's key bit, NEW 1 when a key-on came since the last tick (the phases
//                                 start again), A1 and A2 the operators' attenuations as the chip applies them (the
//                                 envelope, the total level and the key scale level: 1023 is silence, 8 a step of
//                                 0.75 dB; the tremolo left out)
//   fmscan wave                   on stdin lines "ID r20 r23 rE0 rE3 rC0 TL1 TL2 P": the voice held on channel 0 at
//                                 block 1, F-number 512 (48.55 Hz: 1,024 samples a period), the envelopes at once at
//                                 their top, the total levels given and no key scaling, no vibrato, no tremolo; after
//                                 8,192 samples to settle, two windows of P samples (1,024, or 2,048 when a multiple is
//                                 a half); prints "ID NOISE RE1 IM1 ... RE64 IM64": how far the second window is from
//                                 the first (the RMS of the difference over the first's: 0 a periodic voice), and the
//                                 first window's harmonics 1 to 64 (amplitudes in the chip's output units)
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "ymfm_opl.h"

static const double CLOCK = 3579545.0;

namespace {
class Host : public ymfm::ymfm_interface {};

class Chip : public ymfm::ym3812 {
public:
    explicit Chip(ymfm::ymfm_interface &h) : ymfm::ym3812(h) {}
    fm_engine &fm() { return m_fm; }
    void w(int a, int v)
    {
        write_address((uint8_t)a);
        write_data((uint8_t)v);
    }
};

struct Ev {
    double t;
    int a, b;
};

// the operator slots of each channel (the register offset of its two operators)
const int SLOT[9][2] = {{0, 3}, {1, 4}, {2, 5}, {8, 11}, {9, 12}, {10, 13}, {16, 19}, {17, 20}, {18, 21}};
}

template <class Op> static int att(Op *op)
{
    auto &c = op->debug_cache();
    uint32_t r = (op->debug_eg_attenuation() >> c.eg_shift) + c.total_level;
    return r > 0x3ff ? 0x3ff : (int)r;
}

static int trace(const char *path, double hz)
{
    FILE *f = fopen(path, "r");
    if (!f) { perror(path); return 1; }
    std::vector<std::pair<int, int>> init;
    std::vector<Ev> ev;
    double len = 0;
    char line[256];
    while (fgets(line, sizeof line, f)) {
        double t;
        int a, b;
        if (sscanf(line, "len %lf", &t) == 1) len = t;
        else if (sscanf(line, "init %d %d", &a, &b) == 2) init.push_back({a, b});
        else if (sscanf(line, "w %lf %d %d", &t, &a, &b) == 3) ev.push_back({t, a, b});
    }
    fclose(f);
    Host host;
    Chip chip(host);
    chip.reset();
    int regs[256] = {0};
    for (auto &p : init) { chip.w(p.first, p.second); regs[p.first] = p.second; }
    const double rate = CLOCK / 72.0;
    size_t n = (size_t)(len * rate) + 1;
    size_t k = 0;
    long tick = 0;
    double next = 0;
    int keyed[9] = {0};
    ymfm::ym3812::output_data out;
    for (size_t i = 0; i < n; i++) {
        double t = i / rate;
        while (k < ev.size() && ev[k].t <= t) {
            int a = ev[k].a, b = ev[k].b;
            if (a >= 0xB0 && a <= 0xB8 && (b & 0x20) && !(regs[a] & 0x20)) keyed[a - 0xB0] = 1;
            chip.w(a, b);
            regs[a] = b;
            k++;
        }
        if (t >= next) {
            for (int c = 0; c < 9; c++) {
                auto *ch = chip.fm().debug_channel(c);
                int s0 = SLOT[c][0], s1 = SLOT[c][1];
                printf("%ld %d %d %d %d %d", tick, c, (regs[0xB0 + c] >> 5) & 1, keyed[c],
                       regs[0xA0 + c] | (regs[0xB0 + c] & 3) << 8, (regs[0xB0 + c] >> 2) & 7);
                const int base[5] = {0x20, 0x40, 0x60, 0x80, 0xE0};
                for (int r : base) printf(" %d %d", regs[r + s0], regs[r + s1]);
                printf(" %d %d %d\n", regs[0xC0 + c], att(ch->debug_operator(0)), att(ch->debug_operator(1)));
                keyed[c] = 0;
            }
            tick++;
            next = tick / hz;
        }
        chip.generate(&out);
    }
    return 0;
}

static int wave()
{
    char line[256];
    while (fgets(line, sizeof line, stdin)) {
        char id[64];
        int r20, r23, re0, re3, rc0, tl1, tl2, period;
        if (sscanf(line, "%63s %d %d %d %d %d %d %d %d", id, &r20, &r23, &re0, &re3, &rc0, &tl1, &tl2, &period) != 9)
            continue;
        Host host;
        Chip chip(host);
        chip.reset();
        chip.w(0x01, 0x20);
        chip.w(0x20, (r20 & 0x0F) | 0x20);          // the multiple; sustained; no tremolo, vibrato or KSR
        chip.w(0x23, (r23 & 0x0F) | 0x20);
        chip.w(0x40, tl1 & 63);
        chip.w(0x43, tl2 & 63);
        chip.w(0x60, 0xF0);
        chip.w(0x63, 0xF0);
        chip.w(0x80, 0x00);
        chip.w(0x83, 0x00);
        chip.w(0xE0, re0 & 3);
        chip.w(0xE3, re3 & 3);
        chip.w(0xC0, rc0 & 0x0F);
        chip.w(0xA0, 0x00);
        chip.w(0xB0, 0x20 | (1 << 2) | 2);          // key on, block 1, F-number 512
        ymfm::ym3812::output_data out;
        for (int i = 0; i < 8192; i++) chip.generate(&out);
        std::vector<double> x(2 * period);
        for (auto &v : x) {
            chip.generate(&out);
            v = out.data[0];
        }
        double e = 0, d = 0;
        for (int i = 0; i < period; i++) {
            e += x[i] * x[i];
            d += (x[i] - x[i + period]) * (x[i] - x[i + period]);
        }
        printf("%s %.4f", id, e > 0 ? sqrt(d / e) : 0.0);
        for (int k = 1; k <= 64; k++) {
            double re = 0, im = 0;
            for (int i = 0; i < period; i++) {
                double a = 2 * M_PI * k * i / period;
                re += x[i] * cos(a);
                im -= x[i] * sin(a);
            }
            printf(" %.2f %.2f", 2 * re / period, 2 * im / period);
        }
        printf("\n");
    }
    return 0;
}

int main(int argc, char **argv)
{
    if (argc == 4 && !strcmp(argv[1], "trace")) return trace(argv[2], atof(argv[3]));
    if (argc == 2 && !strcmp(argv[1], "wave")) return wave();
    fprintf(stderr, "fmscan trace IN.txt HZ | fmscan wave < LINES\n");
    return 2;
}

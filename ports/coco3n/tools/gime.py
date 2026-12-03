"""gime.py (from ports/coco3, unchanged): the CoCo 3 GIME's colours, and colour distance (shared by the palette tools).

A GIME palette register holds 6 bits. On an RGB monitor (the CM-8) they are two bits of each gun:
bit 5 R1, 4 G1, 3 B1, 2 R0, 1 G0, 0 B0 (the high bits first, then the low ones), so a channel is
2 * hi + lo, four levels. LEVELS is the intensity of each level as 8-bit sRGB. The default is the
linear reading (0, 85, 170, 255); `ports/coco3/docs/PALETTE-STUDY.md` says where XRoar's own
table differs and whether it changes any choice.
"""
from __future__ import annotations

LEVELS = (0, 85, 170, 255)


def gime_rgb(v: int, levels=LEVELS) -> tuple[int, int, int]:
    r = ((v >> 5) & 1) * 2 + ((v >> 2) & 1)
    g = ((v >> 4) & 1) * 2 + ((v >> 1) & 1)
    b = ((v >> 3) & 1) * 2 + (v & 1)
    return levels[r], levels[g], levels[b]


def gime_value(r: int, g: int, b: int) -> int:
    """Register value of channel levels r, g, b (each 0..3)."""
    return ((r >> 1) << 5) | ((g >> 1) << 4) | ((b >> 1) << 3) | ((r & 1) << 2) | ((g & 1) << 1) | (b & 1)


GAMUT = [gime_rgb(v) for v in range(64)]


def _lin(c: float) -> float:
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lab(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    r, g, b = (_lin(c) for c in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def de(a, b) -> float:
    """CIE76 distance of two Lab colours."""
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5


GAMUT_LAB = [lab(c) for c in GAMUT]


def vga_rgb(v6: int) -> int:
    """A 6-bit VGA DAC level as 8-bit, the way the goldens render it (tools/oracle/ega.py:287)."""
    return (v6 << 2) | (v6 >> 4)

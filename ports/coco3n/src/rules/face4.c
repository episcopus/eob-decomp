/* face4.c: the fifth place's portrait storage (step N7c3, bank 4, docs/PLAN.md 4.7): the interface's pages have room
   for four (tools/nui.py U_FACE0), so the fifth's and the sixth's (face5.c, bank 3) are here, in the shapes' format
   (width, height, a byte a pixel), drawn by the kernel from this page (U_PORTS' entries 4 and 5, which r_enter writes)
   and read into by src/rules/faces.c */
#include "rules.h"

const u8 r_face4[1026] = {0};

u16 r_face4_at(void)
{
    return (u16)r_face4;
}

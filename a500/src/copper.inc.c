/* Palettes and the copper lists */

static u16 mix12(u16 a, u16 b, int k)       /* k 0..16 */
{
    int r = ((a >> 8 & 15) * (16 - k) + (b >> 8 & 15) * k + 8) >> 4;
    int g = ((a >> 4 & 15) * (16 - k) + (b >> 4 & 15) * k + 8) >> 4;
    int l = ((a & 15) * (16 - k) + (b & 15) * k + 8) >> 4;
    return r << 8 | g << 4 | l;
}

/* ---- the copper lists ---- */
#define PLAY_COP_WORDS 3700
static u16 *cw;                             /* where the next instruction goes */
static void cmove(u16 reg, u16 v) { *cw++ = reg; *cw++ = v; }
static int cop_line;                        /* past line 255 */
static void cwait(int y, int h)             /* screen line y */
{
    int l = SPR_Y0 + y;
    if (l >= 0x100 && !cop_line) { *cw++ = 0xffdf; *cw++ = 0xfffe; cop_line = 1; }
    if (l == 0xff && h >= 0xd7) cop_line = 1;
    *cw++ = (l & 0xff) << 8 | h | 1; *cw++ = 0xfffe;
}

static void cop_sprites(void)
{
    int i;
    for (i = 0; i < 8; i++) { cmove(SPR0PTH + i * 4, (u32)null_sprite >> 16); cmove(SPR0PTH + 2 + i * 4, (u16)(u32)null_sprite); }
}

static int kaela_set = -1;
static u16 *shown_list;                     /* the copper list on show, for the next fade */

#define SKY_ON 0x43
static void band_pointers(void)             /* a stretch of backdrop's (vblank fills them in), the sky off among them */
{
    cmove(BPL2PTH, 0); cmove(BPL2PTL, 0);
    cmove(COLOR00, 0);
    cmove(BPL2PTH + 8, 0); cmove(BPL2PTL + 8, 0);
    cmove(BPL2PTH + 16, 0); cmove(BPL2PTL + 16, 0);
}

COLD static void build_play_copper(int theme)
{
    const CopperMove *m = copper_moves + copper_first[theme], *end = copper_moves + copper_first[theme + 1];
    const short *bands = band_rows + theme * 16;
    int i, y, b;
    u16 sky = 0;
    cw = play_cop; cop_line = 0;
    cmove(BPLCON0, 0x4200); cmove(BPLCON1, 0); cmove(BPLCON2, 0x0024);
    cmove(DIWSTRT, 0x2c81); cmove(DIWSTOP, 0x2cc1); cmove(DDFSTRT, 0x0038); cmove(DDFSTOP, 0x00d0);
    cmove(BPL1MOD, HUD_LINE - HUD_ROW); cmove(BPL2MOD, HUD_LINE - HUD_ROW);
    for (i = 0; i < 4; i++) {
        u32 a = (u32)hud + i * HUD_ROW;
        cmove(BPL1PTH + i * 4, a >> 16); cmove(BPL1PTL + i * 4, (u16)a);
    }
    cl_boss_row = cw + 1 - play_cop;        /* (set below) */
    cmove(COP2LC, 0); cmove(COP2LC + 2, 0);
    cl_spr = cw + 1 - play_cop;
    cop_sprites();
    cmove(COLOR00, 0);
    for (i = 1; i < 16; i++) cmove(COLOR00 + i * 2, hud_colours[i]);
    for (i = 1; i < 16; i++) cmove(COLOR00 + 32 + i * 2, kaela_colours[(kaela_set < 0 ? 0 : kaela_set) * 16 + i]);
    /* line 15, empty at the foot of the HUD: over to the two playfields */
    cwait(HUD_H - 1, 7);
    cmove(BPLCON0, 0x0200);
    cl_front = cw + 1 - play_cop;
    for (i = 0; i < 3; i++) { cmove(BPL1PTH + i * 8, 0); cmove(BPL1PTL + i * 8, 0); }
    cl_back[0] = cw + 1 - play_cop;
    band_pointers();
    cl_con1[0] = cw + 1 - play_cop;
    cmove(BPLCON1, 0);
    cmove(BPL1MOD, PF_LINE - 40); cmove(BPL2MOD, BG_LINE - 40);
    cmove(DIWSTRT, 0x2c90);
    for (i = 1; i < 8; i++) cmove(COLOR00 + i * 2, front_colours[theme * 8 + i]);
    for (; m < end && m->line == HUD_H; m++) if (m->reg) cmove(COLOR00 + m->reg * 2, m->colour); else sky = m->colour;
    cwait(HUD_H - 1, 0xdf);
    cmove(BPLCON0, 0x6600);
    /* the sky is colour 0, which this chipset shows in the border too: on at each line's left edge and off at its right */
    for (y = HUD_H, b = 1; y < 256; y++) {
        if (y > HUD_H) {
            int band = b < 8 && bands[b * 2] == y;
            if (band) {                     /* (a little sooner: there's a lot to set before the next line starts) */
                cwait(y - 1, 0xd7);
                cl_back[b] = cw + 1 - play_cop;
                band_pointers();
                cl_con1[b++] = cw + 1 - play_cop;
                cmove(BPLCON1, 0);
            } else {
                if (sky || y == BOSS_LINE || (m < end && m->line == y)) cwait(y - 1, 0xdf);
                if (sky) cmove(COLOR00, 0);
                if (y == BOSS_LINE) {       /* a boss fight: over to his row for the rest of the picture */
                    cl_boss = cw - play_cop;
                    cmove(COPNOP, 0);
                }
            }
            for (; m < end && m->line == y; m++) if (m->reg) cmove(COLOR00 + m->reg * 2, m->colour); else sky = m->colour;
        }
        if (sky) { cwait(y, SKY_ON); cmove(COLOR00, sky); }
    }
    cl_bands = b;
    *cw++ = 0xffff; *cw++ = 0xfffe;
    /* the boss's row (hud.h): two black lines to change over in, then the HUD's 4 planes and colours */
    set_ptr(play_cop + cl_boss_row, (u32)cw);
    cl_boss_row = cw - play_cop;
    cop_line = 1;
    cmove(BPLCON0, 0x0200); cmove(BPLCON1, 0); cmove(DIWSTRT, 0x2c81);
    cmove(BPL1MOD, HUD_LINE - HUD_ROW); cmove(BPL2MOD, HUD_LINE - HUD_ROW);
    for (i = 0; i < 4; i++) {
        u32 a = (u32)hud + HUD_H * HUD_LINE + i * HUD_ROW;
        cmove(BPL1PTH + i * 4, a >> 16); cmove(BPL1PTL + i * 4, (u16)a);
    }
    for (i = 1; i < 16; i++) cmove(COLOR00 + i * 2, hud_colours[i]);
    cwait(BOSS_LINE + 1, 0xdf);
    cmove(BPLCON0, 0x4200);
    *cw++ = 0xffff; *cw++ = 0xfffe;
    if (cw > play_cop + PLAY_COP_WORDS) halt(0xff0);
}

/* the text screens: one playfield of 16 colours */
#define TEXT_COP_WORDS 160
COLD static void build_text_copper(void)
{
    int i;
    cw = text_cop; cop_line = 0;
    cmove(BPLCON0, 0x4200); cmove(BPLCON1, 0); cmove(BPLCON2, 0x0024);
    cmove(DIWSTRT, 0x2c81); cmove(DIWSTOP, 0x2cc1); cmove(DDFSTRT, 0x0038); cmove(DDFSTOP, 0x00d0);
    cmove(BPL1MOD, BM_LINE - BM_ROW); cmove(BPL2MOD, BM_LINE - BM_ROW);
    for (i = 0; i < 4; i++) {
        u32 a = (u32)bitmap + i * BM_ROW;
        cmove(BPL1PTH + i * 4, a >> 16); cmove(BPL1PTL + i * 4, (u16)a);
    }
    cop_sprites();
    for (i = 0; i < 16; i++) cmove(COLOR00 + i * 2, i ? card_colours[i] : 0);
    *cw++ = 0xffff; *cw++ = 0xfffe;
}

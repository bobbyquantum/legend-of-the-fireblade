/* Loading: Kaela runs on the spot in the dark while the disk is read */

#define LOAD_FEET 150
static u16 *load_cop;
#define LOAD_COP_WORDS (TEXT_COP_WORDS + 60)
static u8 *load_text;                       /* a line of text under her (a bitplane, 40 x 14 bytes) */
static volatile int loading;
static int load_pose, load_clock, load_spr_at;
static u16 *load_lists[6][8];

static void loader_tick(void)               /* each vertical blank */
{
    int i;
    if (!loading) return;
    if (++load_clock < 5) return;
    load_clock = 0;
    if (++load_pose == 6) load_pose = 0;
    for (i = 0; i < 8; i++) set_ptr(load_cop + load_spr_at + i * 4, (u32)load_lists[load_pose][i]);
}

COLD static void loader_show(void)
{
    int f, i;
    if (loading || quiet) return;
    if (kaela_set < 0) return;              /* the first load of all: nobody to show yet */
    for (f = 0; f < 6; f++) {
        const KaelaFrame *kf = &kaela_frames[kaela_set * KF_COUNT + KF_RUN0 + f];
        const KaelaPiece *pc = kaela_pieces + kf->first;
        u16 *spr = kaela_slot[f];
        slot_key[f] = -1;
        copy_fast(kaela_side[0] + kf->off, spr, kf->bytes);
        for (i = 0; i < 8; i++) load_lists[f][i] = (u16 *)((u8 *)spr + kf->list[i]);
        for (i = 0; i < kf->n; i++, pc++) {
            int hs = SPR_X0 + 128 + pc->x, vs = SPR_Y0 + LOAD_FEET - KAELA_CELL_H + pc->y, ve = vs + pc->h, o;
            for (o = 0; o < 2; o++) {
                u16 *s = (u16 *)((u8 *)spr + (o ? pc->odd : pc->even));
                s[0] = (vs & 255) << 8 | (hs >> 1 & 255);
                s[1] = (ve & 255) << 8 | (vs >> 6 & 4) | (ve >> 7 & 2) | (hs & 1) | (o ? 0x80 : 0);
            }
        }
    }
    /* sprites only show inside a display window with bitplanes on: one empty plane */
    clear_chip(blank_cop + 64, 48);
    cw = load_cop; cop_line = 0;
    cmove(BPLCON0, 0x1200); cmove(BPLCON1, 0); cmove(BPLCON2, 0x0024);
    cmove(DIWSTRT, 0x2c81); cmove(DIWSTOP, 0x2cc1); cmove(DDFSTRT, 0x0038); cmove(DDFSTOP, 0x00d0);
    cmove(BPL1MOD, -40); cmove(BPL2MOD, -40);
    cmove(BPL1PTH, (u32)(blank_cop + 64) >> 16); cmove(BPL1PTL, (u16)(u32)(blank_cop + 64));
    load_spr_at = cw + 1 - load_cop;
    cop_sprites();
    cmove(COLOR00, 0); cmove(COLOR00 + 2, 0);
    for (i = 1; i < 16; i++) cmove(COLOR00 + 32 + i * 2, kaela_colours[kaela_set * 16 + i]);
    for (i = 0; i < 10; i++) {              /* the embers' glow under her feet */
        cwait(LOAD_FEET + i, 0x79 - i);
        cmove(COLOR00, i < 2 ? 0xc60 : i < 4 ? 0x830 : i < 7 ? 0x510 : 0x200);
        cwait(LOAD_FEET + i, 0x99 + i);
        cmove(COLOR00, 0);
    }
    clear_chip(load_text, 40 * 14);
    cwait(LOAD_FEET + 30, 7);
    cmove(COLOR00 + 2, 0xfc4);
    cmove(BPL1MOD, 0); cmove(BPL1PTH, (u32)load_text >> 16); cmove(BPL1PTL, (u16)(u32)load_text);
    cwait(LOAD_FEET + 44, 7);
    cmove(BPLCON0, 0x0200);
    *cw++ = 0xffff; *cw++ = 0xfffe;
    load_pose = 0; load_clock = 0;
    loading = 1;
    for (i = 0; i < 8; i++) set_ptr(load_cop + load_spr_at + i * 4, (u32)load_lists[0][i]);
    show_copper(load_cop);
}

static void loader_message(const char *s)
{
    int n = 0, r;
    u8 *d;
    clear_chip(load_text, 40 * 14);
    while (s[n]) n++;
    for (d = load_text + ((40 - n) >> 1); *s; s++, d++)
        for (r = 0; r < 13; r++) d[r * 40] = font_data[(*s - 32) * 13 + r];
}

static void loader_hide(void)
{
    motors_off();
    if (!loading) return;
    show_copper(blank_cop);
    loading = 0;
}

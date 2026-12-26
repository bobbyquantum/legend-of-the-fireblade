/* A frame of play */

static int cur_theme;

static int flame_shown[8];
static void animate_flames(void)            /* the backdrop's own fires: one a frame */
{
    static int turn;
    int n = flame_count[cur_theme], f, k;
    const short *r;
    const u8 *src = flame_mem;
    if (!n) return;
    if (++turn >= n) turn = 0;
    for (k = 0; k < turn; k++) { r = flame_rects + cur_theme * 40 + k * 5; src += (u16)(r[2] * 2 * 3) * (u16)(r[3] * 6); }
    r = flame_rects + cur_theme * 40 + turn * 5;
    f = (u16)((u16)game.tick / 4 + r[4]) % 6;
    if (flame_shown[turn] == f) return;
    flame_shown[turn] = f;
    src += (u16)(r[2] * 2 * 3) * (u16)(r[3] * f);
    for (k = 0; k < 2; k++) {
        if (k * BG_PERIOD + r[0] + r[2] * 16 > BG_ROW * 8) break;
        blit_copy(src, backdrop + (u16)(r[1] - HUD_H) * BG_LINE + r[0] / 8 + k * (BG_PERIOD / 8), 0, BG_ROW - r[2] * 2,
                  (u16)(r[3] * 3) << 6 | r[2]);
    }
}

static void fill_columns(int first)         /* the clean buffer's window to start at word column `first` */
{
    int k, h = have[PF_CLEAN];
    if (first < h - PF_W || first > h + PF_W) for (k = 0; k < PF_W; k++) draw_column(first + k);
    else if (first > h) for (k = h + PF_W; k < first + PF_W; k++) draw_column(k);
    else for (k = h - 1; k >= first; k--) draw_column(k);
    have[PF_CLEAN] = first;
}

static void copy_columns(int first)         /* and the back buffer's */
{
    int h = have[back], from, n;
    if (h == first) return;
    if (first <= h - PF_W || first >= h + PF_W) {
        blit_copy(pf[PF_CLEAN] + PF_PAD + first * 2, pf[back] + PF_PAD + first * 2, 0, 0, (u16)(PF_H * 3) << 6 | PF_W);
    } else {
        if (first > h) { from = h + PF_W; n = first - h; } else { from = first; n = h - first; }
        blit_copy(pf_at(PF_CLEAN, from, 0), pf_at(back, from, 0), PF_ROW - n * 2, PF_ROW - n * 2, (u16)(PF_H * 3) << 6 | n);
    }
    have[back] = first;
}

static void render(void)
{
    const short *b = band_rows + cur_theme * 16;
    int d, i, first;
    draw_cam = shake_cam();
    /* the left 16 pixels are out of sight: at a room's left end the view goes that much further, so that the wall there
     * is seen (pixel 15 is the first shown), and comes back to where the game has it over the next 30 */
    if (draw_cam < 30) draw_cam += draw_cam / 2 - 15;
    view = (draw_cam + 15) >> 4;
    d = -draw_cam & 15;
    first = view - 1;
    if (have[PF_CLEAN] != first) {
        /* the clean buffer can't be changed while a queued blit still reads it */
        wait_blit();
        fill_columns(first);
    }
    clear_gates();
    animate_tiles(first);
    for (i = 0; i < num_dirty[back]; i++) {
        const Dirty *r = &dirty[back][i];
        blit_copy(pf[PF_CLEAN] + r->off, pf[back] + r->off, r->mod, r->mod, r->size);
    }
    num_dirty[back] = 0;
    copy_columns(first);
    animate_flames();
    draw_bobs();
    next->front = (u32)pf_at(back, view, 0);
    for (i = 0; i < cl_bands; i++, b += 2) {
        int o = draw_cam > 0 ? (u32)((u16)draw_cam * (u16)b[1]) >> 4 : 0, w;
        while (o >= BG_PERIOD) o -= BG_PERIOD;
        w = (o + 15) >> 4;
        next->back[i] = (u32)backdrop + (u16)(b[0] - HUD_H) * BG_LINE + w * 2;
        next->con1[i] = d | (-o & 15) << 4;
    }
    place_kaela(1);
}

static void flip(void)                      /* the frame that's been drawn goes on show at the next blank */
{
    while (flip_ready) {}                   /* the last one has got there, so the one before it is free */
    next = next == shown_mem ? shown_mem + 1 : shown_mem;
    flip_ready = 1;
    if (++back == PF_SHOWN) back = 0;
}

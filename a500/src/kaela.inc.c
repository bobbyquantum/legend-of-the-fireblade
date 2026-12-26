/* Kaela's frames and sprites */

static int slot_key[KAELA_SLOTS], slot_age[KAELA_SLOTS], slot_clock, slot_shown, slot_next;

/* the slot with this frame, copied into Chip RAM if it isn't there. `own`: a copy that no other picture shares, as it's
 * going to be cut (place_kaela) */
static int kaela_ready(int f, int left, int own)
{
    const KaelaFrame *kf = &kaela_frames[kaela_set * KF_COUNT + f];
    int key = own ? -2 : f * 2 + left, k, slot = -1;
    for (k = 0; k < KAELA_SLOTS; k++) {
        if (slot_key[k] == key && !own) { slot_age[k] = ++slot_clock; return k; }
        if (k != slot_shown && k != slot_next && (slot < 0 || slot_age[k] < slot_age[slot])) slot = k;
    }
    slot_key[slot] = key;
    slot_age[slot] = ++slot_clock;
    copy_fast(kaela_side[left] + kf->off, kaela_slot[slot], kf->bytes);
    return slot;
}

#define SPR_TOP 0x1a                         /* the first line a sprite can be on: her head goes above the screen's */

/* her sprites for the next frame: where each piece goes is written when the frame is shown */
static void place_kaela(int show)
{
    const Player *p = &game.p;
    int f = p->frame, left = p->facing < 0, climb = KF_CLIMB_FRAME(f), i, ax, ay, w, top = 255;
    const KaelaFrame *kf = &kaela_frames[kaela_set * KF_COUNT + f];
    const KaelaPiece *pc = kaela_pieces + kf->first;
    u16 *spr;
    next->nctl = 0;
    if (!show || !p->visible) {
        for (i = 0; i < 8; i++) next->spr[i] = (u32)null_sprite;
        return;
    }
    /* the cell's column 0 from the anchor, as the A1200's sprites_build has it */
    if (climb) { ax = p->ledge_x - draw_cam; ay = p->ledge_y - 60; w = 1; }
    else { ax = (p->b.x >> 4) - draw_cam; ay = (p->b.y >> 4) + p->b.h - KAELA_CELL_H; w = PLAYER_W; }
    for (i = 0; i < kf->n; i++) if (pc[i].y < top) top = pc[i].y;
    i = kaela_ready(f, left, SPR_Y0 + ay + top < SPR_TOP);
    slot_shown = slot_next; slot_next = i;
    spr = kaela_slot[i];
    for (i = 0; i < 8; i++) next->spr[i] = (u32)spr + kf->list[i];
    for (i = 0; i < kf->n; i++, pc++) {
        int dx = pc->x - (climb ? 36 : 23), hs, vs, ve;
        int even = pc->even, odd = pc->odd;
        u16 pos, ctl;
        hs = SPR_X0 + (left ? ax + w - (dx + 16) : ax + dx);
        vs = SPR_Y0 + ay + pc->y; ve = vs + pc->h;
        if (hs < 0 || hs > 0x1c0) hs = 0;   /* off the sides */
        if (vs < SPR_TOP) {                 /* off the top: the sprites start further down in the piece, their control
                                             * words over the line before; or with the piece under it */
            int cut = (ve > SPR_TOP ? SPR_TOP - vs : pc->h + 1) * 4, pair = 0;
            while (pair < 3 && even >= kf->list[pair * 2 + 2]) pair++;
            even += cut; odd += cut;
            next->spr[pair * 2] = (u32)spr + even; next->spr[pair * 2 + 1] = (u32)spr + odd;
            if (ve <= SPR_TOP) continue;
            vs = SPR_TOP;
        }
        if (vs > 320) { vs = 320; ve = 321; }   /* under the bottom, where no line comes */
        pos = (vs & 255) << 8 | (hs >> 1 & 255);
        ctl = (ve & 255) << 8 | (vs >> 6 & 4) | (ve >> 7 & 2) | (hs & 1);
        next->ctl[next->nctl].at = (u16 *)((u8 *)spr + even);
        next->ctl[next->nctl].pos = pos; next->ctl[next->nctl++].ctl = ctl;
        next->ctl[next->nctl].at = (u16 *)((u8 *)spr + odd);
        next->ctl[next->nctl].pos = pos; next->ctl[next->nctl++].ctl = ctl | 0x80;
    }
}

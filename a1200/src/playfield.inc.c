/* The level's bitmap: tiles, gates, flames, scrolling */

static void clear_bitmap(void)
{
    int half;
    for (half = 0; half < 2; half++) {      /* 2 x 968 rows of 64 words */
        wait_blit();
        CUSTOM_W(BLTCON0) = 0x0100; CUSTOM_W(BLTCON1) = 0;
        CUSTOM_W(BLTDMOD) = 0;
        CUSTOM_L(BLTDPT) = (u32)(bitmap + half * (BM_SIZE / 2));
        CUSTOM_W(BLTSIZE) = ((BM_SIZE / 256) << 6) | 0;
    }
    wait_blit();
}

static void golem_forget(void);

static void single_buffer(void)
{
    dbl = pf_draw = pf_show = 0;
    num_slots[0] = num_slots[1] = 0; save_used = 0;
    golem_forget();                         /* (those kept in save_buf) */
}

/* a room just drawn, copied twice more if it is small enough */
static void double_buffer(const Level *lv)
{
    int k;
    if (lv->w * 16 + 64 > PF_COPY * 8 || lv->num_gates) return;
    for (k = PF_COPY; k <= PF_CLEAN; k += PF_COPY) {
        wait_blit();
        CUSTOM_W(BLTCON0) = 0x09f0; CUSTOM_W(BLTCON1) = 0;
        CUSTOM_W(BLTAFWM) = 0xffff; CUSTOM_W(BLTALWM) = 0xffff;
        CUSTOM_W(BLTAMOD) = CUSTOM_W(BLTDMOD) = BM_ROW - lv->w * 2;
        CUSTOM_L(BLTAPT) = (u32)bitmap; CUSTOM_L(BLTDPT) = (u32)(bitmap + k);
        CUSTOM_W(BLTSIZE) = lv->w;          /* (1024 rows: 256 lines of 4 planes) */
    }
    wait_blit();
    dbl = 1;
}

/* draw the level's tiles: each cell's look comes from its packed gfx map
 * (tools/assets/build_assets.py picks ends, variants, shading and set dressing from
 * the cell's neighbours), kept unpacked for make_fill_bits() */
static u8 cell_gfx[ROOM_MAX];
/* Flames flicker (tiles.h): each shows its next frame every 4 ticks (as main.gd), and so does a wall of fire. Each flame
 * cell remembers the frame it shows, and only the cells near the screen are redrawn (by the blitter), so a flame is
 * always right by the time it scrolls into view. */
#define MAX_ANIM   80
static short anim_tx[MAX_ANIM], anim_ty[MAX_ANIM];
static u8 anim_shown[MAX_ANIM], anim_base[MAX_ANIM];
static int num_anim;

static void draw_gate(const Level *lv);
static const Level *fill_lv;
static int fill_dirty = 1;
static void draw_level(const Level *lv, int level)
{
    int tx, ty, y, p;
    inflate(level_gfx[level], cell_gfx, lv->w * lv->h);
    for (num_anim = 0, ty = 0; ty < lv->h; ty++)
        for (tx = 0; tx < lv->w && num_anim < MAX_ANIM; tx++)
            if (cell_gfx[ty * lv->w + tx] == FLAME_TILE || IS_FIRE_GFX(cell_gfx[ty * lv->w + tx])) {
                anim_base[num_anim] = cell_gfx[ty * lv->w + tx];
                anim_tx[num_anim] = tx; anim_ty[num_anim] = ty; anim_shown[num_anim++] = 0;
            }
    for (ty = 0; ty < lv->h; ty++)
        for (tx = 0; tx < lv->w; tx++) {
            int t = cell_gfx[ty * lv->w + tx];
            const u16 *src = tile_bank + t * 64;
            u8 *dst = bitmap + ty * 16 * BM_LINE + tx * 2;
            if (!t) continue;
            if (t >= GATE_GFX && t < GATE_GFX + GATE_GFX_N && !game.room[ty * lv->w + tx]) continue;   /* broken open */
            for (y = 0; y < 16; y++)
                for (p = 0; p < 4; p++)
                    *(u16 *)(dst + y * BM_LINE + p * BM_ROW) = *src++;
        }
    if (lv->gate) draw_gate(lv);
    fill_lv = lv; fill_dirty = 1;
}

/* The door at the level's way out (tools/art/gates.py), stamped into the bitmap over the tiles once the room is drawn:
 * colour 0 lets what is under it show. Its cells count as not empty, so a bob passing over saves what is there. */
extern const u8 *const gate_gfx[];
extern const short gate_size[];
static void draw_gate(const Level *lv)
{
    int k = lv->gate - 1, w = gate_size[k * 2] >> 4, h = gate_size[k * 2 + 1], x0 = lv->gate_x >> 4, y, i, p, t;
    const u16 *src = (const u16 *)save_buf;     /* free while a screen is built */
    inflate(gate_gfx[k], save_buf, w * 2 * 4 * h);
    for (y = 0; y < h; y++, src += 4 * w) {
        int by = lv->gate_y + y;
        if (by < 0 || by >= lv->h * 16) continue;
        for (i = 0; i < w; i++) {
            u16 m = src[i] | src[w + i] | src[2 * w + i] | src[3 * w + i];
            u8 *dst = bitmap + by * BM_LINE + (x0 + i) * 2;
            if (!m) continue;
            for (p = 0; p < 4; p++) {
                u16 *d = (u16 *)(dst + p * BM_ROW);
                *d = (*d & ~m) | src[p * w + i];
            }
        }
    }
    for (y = lv->gate_y >> 4; y <= (lv->gate_y + h - 1) >> 4; y++)
        for (i = x0; i < x0 + w; i++)
            if (y >= 0 && y < lv->h && i < lv->w && !cell_gfx[y * lv->w + i]) cell_gfx[y * lv->w + i] = 255;
    for (i = t = 0; i < num_anim; i++)          /* flames under it stay still */
        if (anim_tx[i] < x0 || anim_tx[i] >= x0 + w || anim_ty[i] * 16 + 16 <= lv->gate_y || anim_ty[i] * 16 >= lv->gate_y + h) {
            anim_tx[t] = anim_tx[i]; anim_ty[t] = anim_ty[i]; anim_base[t] = anim_base[i]; anim_shown[t++] = anim_shown[i];
        }
    num_anim = t;
}

/* Gates Kaela broke open since the last frame: their tiles cleared to show the backdrop. */
static int shown_gates[4];
static void clear_gates(void)
{
    const Level *lv = &game_levels[game.level];
    int i, k, y, p;
    for (k = 0; k < 4; k++) {
        int fresh = game.gates[k] & ~shown_gates[k];
        if (!fresh) continue;
        wait_blit();                        /* the bobs' backgrounds back first (they hold the gate) */
        for (i = 0; i < lv->num_gates; i++) {
            int id = lv->gates[i * 3 + 2];
            u8 *dst;
            if ((id >> 5) != k || !(fresh & (1 << (id & 31)))) continue;
            dst = bitmap + lv->gates[i * 3 + 1] * 16 * BM_LINE + lv->gates[i * 3] * 2;
            for (y = 0; y < 16; y++)
                for (p = 0; p < 4; p++) *(u16 *)(dst + y * BM_LINE + p * BM_ROW) = 0;
        }
        shown_gates[k] = game.gates[k];
    }
}

static void animate_tiles(int tick, int cam)
{
    int i, f = (tick >> 2) & 3, tx0 = (cam >> 4) - 1, tx1 = (cam >> 4) + 21, w = game_levels[game.level].w;
    for (i = 0; i < num_anim; i++) {
        int tx = anim_tx[i], ty = anim_ty[i];
        const u16 *src;
        if (anim_shown[i] == f || tx < tx0 || tx > tx1) continue;
        if (anim_base[i] != FLAME_TILE && !game.room[ty * w + tx]) continue;   /* a wall of fire put out */
        src = tile_bank + (anim_base[i] == FLAME_TILE ? flame_frames[f] : anim_base[i] + f) * 64;
        /* one blit: 16 px by 16 lines of 4 interleaved planes */
        bq_new();
        BQ(BLTCON0, 0x09f0); BQ(BLTCON1, 0);
        BQ(BLTAFWM, 0xffff); BQ(BLTALWM, 0xffff);
        BQ(BLTAMOD, 0); BQ(BLTDMOD, BM_ROW - 2);
        BQL(BLTAPT, src);
        BQL(BLTDPT, bitmap + (dbl ? PF_CLEAN : 0) + ty * 16 * BM_LINE + tx * 2);
        BQ(BLTSIZE, (64 << 6) | 1);
        bq_go();
        if (dbl) {                          /* and from the clean copy to the two on show, with what the bobs covered */
            int k;
            for (k = 0; k < 2; k++) {
                int n = num_slots[k];
                if (n == MAX_SLOTS) continue;
                slots[k][n].dest = bitmap + k * PF_COPY + ty * 16 * BM_LINE + tx * 2;
                slots[k][n].save = bitmap + PF_CLEAN + ty * 16 * BM_LINE + tx * 2;
                slots[k][n].size = (64 << 6) | 1; slots[k][n].mod = BM_ROW - 2;
                num_slots[k]++;
            }
        }
        anim_shown[i] = f;
    }
}

/* Scroll the playfield part. In play mode the top 16 lines show the HUD
 * bitmap; on cards the whole screen is the playfield bitmap.
 * scroll_delay: the bitmap pointer and delay that put bitmap pixel x at screen column 0 */
static int scroll_delay(int x, int *ptr_px)
{
    /* 2x fetch: pointers move in 32 px (one long) steps, BPLCON1 delays
     * 0-31. With delay d, screen column 0 shows bitmap pixel
     * ptr_px + SCROLL_H - d. */
    int d = (SCROLL_H - x) & 31;
    *ptr_px = x - SCROLL_H + d;
    return d;
}

static int row_o[16], row_theme = -2;       /* each backdrop band's offset as last pointed */

static void set_scroll(int cam_x, int with_hud)
{
    u8 *base, *bg;
    int p, d, d1, px, i, theme = -1;
    const u16 *bands;
    d = scroll_delay(cam_x, &px);
    d1 = pf1_delay(d);
    base = bitmap + pf_show + (px >> 3);
    for (p = 0; p < 4; p++) set_ptr(cl_split_pt + p * 4, base + HUD_H * BM_LINE + p * BM_ROW);
    copper[cl_split_mod] = BM_LINE - FETCH_BYTES;
    copper[cl_boss] = with_hud && boss_row ? COPJMP2 : COPNOP;
    if (with_hud) {
        for (p = 0; p < 4; p++) set_ptr(cl_top_pt + p * 8, hud + p * HUD_ROW);
        copper[cl_top_con1] = 0;
        copper[cl_top_mod] = HUD_LINE - FETCH_BYTES;
        theme = game_levels[game.level].theme;
    } else {
        for (p = 0; p < 4; p++) set_ptr(cl_top_pt + p * 8, base + p * BM_ROW);
        copper[cl_top_con1] = d1;
        copper[cl_top_mod] = BM_LINE - FETCH_BYTES;
    }
    /* backdrop: band 0 (from line 16; lines 0-15 under the HUD are blank)
     * comes from the top pointers with its scroll set at the HUD split; the
     * copper re-points playfield 2 at the first line of each later band (the
     * copper body holds the bands of cl_bands, rebuilt by set_theme). On cards
     * the backdrop is cleared. A band's pointers change only when its own
     * offset does (most move slowly), so they are rewritten only then; the
     * delays every frame */
    if (theme != row_theme) { row_theme = theme; for (i = 0; i < 16; i++) row_o[i] = -1; }
    bands = backdrop_bands + (cl_bands < 0 ? 0 : cl_bands) * 16;
    for (i = 0; i < 16 && (i == 0 || (bands[i] && cl_row_pt[i])); i++) {
        int rate = theme >= 0 ? bands[i] & 0xff : 0, o, dd;
        o = cam_x * rate >> 4;
        while (o >= BG_PERIOD) o -= BG_PERIOD;
        dd = scroll_delay(o, &px);
        if (o == row_o[i]) {
            copper[i == 0 ? cl_split_con1 : cl_row_con1[i]] = d1 | pf2_delay(dd);
            if (i == 0 && !with_hud) copper[cl_top_con1] = d1 | pf2_delay(dd);
            continue;
        }
        row_o[i] = o;
        bg = backdrop + (bands[i] >> 8) * BG_LINE + (px >> 3);
        if (i == 0) {
            for (p = 0; p < 4; p++) set_ptr(cl_top_pt + 4 + p * 8, bg - 16 * BG_LINE + p * BG_ROW);
            copper[cl_split_con1] = d1 | pf2_delay(dd);
            if (!with_hud) copper[cl_top_con1] = d1 | pf2_delay(dd);
        } else {
            for (p = 0; p < 4; p++) set_ptr(cl_row_pt[i] + p * 4, bg + p * BG_ROW);
            copper[cl_row_con1[i]] = d1 | pf2_delay(dd);
        }
    }
}

/* a 24-bit colour into a copper MOVE pair: high nibbles at idx, low at lo */
static void set_rgb(int idx, int lo, u32 rgb)
{
    copper[idx] = ((rgb >> 12) & 0xf00) | ((rgb >> 8) & 0xf0) | ((rgb >> 4) & 0xf);
    copper[lo] = ((rgb >> 8) & 0xf00) | ((rgb >> 4) & 0xf0) | (rgb & 0xf);
}

static u32 rgb12to24(u16 c)
{
    u32 r = (c >> 8) & 15, g = (c >> 4) & 15, b = c & 15;
    return (r * 17) << 16 | (g * 17) << 8 | b * 17;
}

static int cur_theme;

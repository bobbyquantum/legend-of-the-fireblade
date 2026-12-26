/* Kaela's frames, unpacked for the sprites */

static void sprite_ctl(u16 *spr, int x, int y, int h, int attach)
{
    int hs = x + SPR_X0, vs = y + SPR_Y0, ve = vs + h;
    /* 64 px wide sprites: control words are POS,0,0,0,CTL,0,0,0 */
    spr[0] = ((vs & 0xff) << 8) | ((hs >> 1) & 0xff);
    spr[4] = ((ve & 0xff) << 8) | (attach ? 0x80 : 0) | ((vs >> 6) & 4) | ((ve >> 7) & 2) | (hs & 1);
}

/* Kaela's frames, each unpacked into one of KAELA_SLOTS buffers when it is first shown: only the last few are in Chip RAM
 * at a time. Facing left, each line is mirrored there: the four words of each plane in reverse order, and each
 * word's bits reversed. */
#define KAELA_HALF(f, half) ((kaela_set * KF_COUNT + (f)) * 2 + (half))

/* One half of a frame (a pair of sprites) unpacked into o from build_assets.py's packing: per line a mask of which of
 * its four longs are kept, then the kept longs; facing left, mirrored as it's written. The loops are in kaela.S, small
 * enough for the 68020's instruction cache (with no Fast RAM, everything else is a Chip RAM fetch). */
const u32 *kaela_lines(const u8 *masks, const u32 *longs, u32 *out, int lines);              /* kaela.S */
const u32 *kaela_lines_mirrored(const u8 *masks, const u32 *longs, u32 *out, int lines, const u8 *bit_rev);

static void kaela_half(const u8 *src, u32 *o, int h, int left)
{
    int s;
    const u32 *d = (const u32 *)(src + ((2 * h + 3) & ~3));
    for (s = 0; s < 2; s++) {
        o[0] = o[1] = o[2] = o[3] = 0;      /* control words, set when shown */
        d = left ? kaela_lines_mirrored(src + s * h, d, o + 4, h, bit_rev) : kaela_lines(src + s * h, d, o + 4, h);
        o += 4 + h * 4;
        o[0] = o[1] = o[2] = o[3] = 0;      /* end of the sprite */
        o += 4;
    }
}

/* The slot holding this frame, facing this way: found among those kept, else unpacked into the one used longest ago
 * (never the one on screen). Done after each tick, while the display is drawn, so the unpacking (about 40 raster lines,
 * twice that mirrored) stays out of the vertical blank. kaela_find only picks the slot: 1 if it has yet to be filled. */
static int kaela_find(int f, int left, int *found)
{
    int key = (kaela_set * KF_COUNT + f) * 2 + left, k, slot = -1;
    for (k = 0; k < KAELA_SLOTS; k++) {
        if (kaela_key[k] == key) { kaela_age[k] = ++kaela_clock; *found = k; return 0; }
        if (k != kaela_shown && (slot < 0 || kaela_age[k] < kaela_age[slot])) slot = k;
    }
    kaela_key[slot] = key;
    kaela_age[slot] = ++kaela_clock;
    *found = slot;
    return 1;
}

static void kaela_fill(int slot, int f, int left)
{
    int half;
#ifdef FIREBLADE_TEST
    int t0 = beam_line();
#endif
    for (half = 0; half < 2; half++) {
        int i = KAELA_HALF(f, half), h = kaela_part_rows[i * 2 + 1];
        if (!h) continue;
        kaela_half(kaela_blob + kaela_part_off[i], (u32 *)(kaela_buf[slot] + half * 2 * kaela_slot_words), h, left);
    }
#ifdef FIREBLADE_TEST
    t0 = beam_line() - t0;
    if (t0 < 0) t0 += 313;
    if (t0 > unpack_max[left]) unpack_max[left] = t0;
#endif
}

/* The set for a sword (0 wooden, 1 Fireblade, 2 both blades) unpacked into kaela_blob. On the disk its halves are chunky, a
 * third smaller than what kaela_half reads: a line at a time they're turned into planes and packed as that wants it. The
 * level bitmap holds them meanwhile, and is left clear. */
COLD static void kaela_load_set(int set)
{
    const u8 *in = bitmap;
    int i, y, k;
    wait_blit();
    inflate(kaela_sets[set], bitmap, BM_SIZE);
    kaela_set = set;
    for (i = KAELA_HALF(0, 0); i < KAELA_HALF(KF_COUNT, 0); i++) {
        int h = kaela_part_rows[i * 2 + 1], n = 0;
        u8 *masks = kaela_blob + kaela_part_off[i];
        u32 *d = (u32 *)(masks + ((2 * h + 3) & ~3)), line[8], second[96 * 4];
        for (y = 0; y < h; y++, in += 32) {
            int m = 0;
            chunky4_planes(in, (u8 *)line, 4, 8, 2);
            for (k = 0; k < 4; k++) if (line[k]) { m |= 8 >> k; *d++ = line[k]; }
            masks[y] = m;
            for (m = 0, k = 0; k < 4; k++) if (line[4 + k]) { m |= 8 >> k; second[n++] = line[4 + k]; }
            masks[h + y] = m;
        }
        for (k = 0; k < n; k++) *d++ = second[k];
    }
    for (i = 0; i < KAELA_SLOTS; i++) kaela_key[i] = -1;
    sp_over[0] = sp_over[1] = 0;
    clear_bitmap();
}

static int kaela_unpack(int f, int left)
{
    int slot;
    if (kaela_find(f, left, &slot)) kaela_fill(slot, f, left);
    return slot;
}

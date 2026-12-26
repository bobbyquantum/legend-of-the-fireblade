/* Palettes */

static void load_pal(int slot, const u16 *c, int n)
{
    volatile u16 *d = PALETTE + slot * 16;
    for (n *= 16; n; n--) *d++ = *c++;
}
static void back_colour(u16 c) { PALETTE[4095] = c; }

/* a colour k/16 of the way to white */
static u16 whiter(u16 w, int k)
{
    int r = (w >> 7 & 30) | (w >> 14 & 1), g = (w >> 3 & 30) | (w >> 13 & 1), b = (w << 1 & 30) | (w >> 12 & 1);
    r += ((31 - r) * k) >> 4; g += ((31 - g) * k) >> 4; b += ((31 - b) * k) >> 4;
    return (r & 1) << 14 | (g & 1) << 13 | (b & 1) << 12 | (r >> 1) << 8 | (g >> 1) << 4 | b >> 1;
}

/* the palettes' other bank: as this one but for the backdrop, which jumps to white; for a hard hit's frames */
COLD static void make_flash_bank(void)
{
    int i, k;
    static u16 row[16];
    for (i = 0; i < 256; i++) {
        volatile u16 *p = PALETTE + i * 16;
        for (k = 0; k < 16; k++) row[k] = i >= PAL_BACK ? whiter(p[k], 7) : p[k];
        PALBANK1 = 0;
        for (k = 0; k < 16; k++) p[k] = row[k];
        PALBANK0 = 0;
        if (!(i & 15)) DIPSW = 0;
    }
}

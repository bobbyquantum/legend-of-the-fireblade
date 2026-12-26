/* Sprites */

#define RING   22                           /* columns to a layer: 21 on screen and one to spare */
#define MAXLAY 3
#define SP_LAYER(k) (1 + (k) * RING)
#define SP_LEVEL SP_LAYER(MAXLAY)
#define SP_OBJ   SP_LAYER(MAXLAY + 1)
#define NUM_OBJ  130                        /* in each of the two banks */
#define NUM_WEATHER 32                      /* the weather's, always the same: 8 strips of up to 4 columns, before everything */
#define SP_WEATHER (SP_OBJ + 2 * NUM_OBJ)
static u32 obj_key[2][NUM_OBJ];             /* the tiles a sprite has now */
static u8 zoomed[2];                        /* a bank with shrunk sprites in it */
static short obj_n, obj_was[2];
static u8 bank;

static void hide_all(void)
{
    int i;
    for (i = 0; i < 384; i++) sp_y[i] = 0;
    obj_was[0] = obj_was[1] = 0;
}

static void begin_objs(void) { obj_n = 0; bank ^= 1; }
static void end_objs(void)                  /* what this bank doesn't use any more, and all of the other one, away */
{
    u16 *y = sp_y + SP_OBJ + (bank ? NUM_OBJ : 0);
    int i;
    for (i = obj_n; i < obj_was[bank]; i++) y[i] = 0;
    obj_was[bank] = obj_n;
    y = sp_y + SP_OBJ + (bank ? 0 : NUM_OBJ);
    for (i = 0; i < obj_was[bank ^ 1]; i++) y[i] = 0;
}

static void put_shrunk(const u16 *m, int h, int x, int y, u16 pal, u16 zoom)
{
    int s = SP_OBJ + (bank ? NUM_OBJ : 0) + obj_n, i;
    if (obj_n >= NUM_OBJ) return;
    zoomed[bank] = 1;
    VRAMADDR = SCB2 + s; VRAMRW = zoom;
    VRAMMOD = 1; VRAMADDR = s << 6;
    for (i = h; i; i--) { VRAMRW = *m++; VRAMRW = *m++ + (pal << 8); }
    for (i = h; i < 16; i++) { VRAMRW = 0; VRAMRW = 0; }    /* (a shrunk sprite shows them) */
    sp_y[s] = (u16)(496 - y) << 7 | h;
    sp_x[s] = (u16)x << 7;
    obj_n++;
}

/* a frame of a sheet, its anchor at screen x, y */
static void draw_frame(int sheet, int frame, int flip, int x_, int y)
{
    const NgSheet *sh = &ng_sheets[(short)sheet];
    const NgFrame *f = sh->f + (short)frame;
    const u16 *m;
    short w = f->w, h = f->h, step = h * 2, x = x_, n;
    u16 at, a;
    u32 *key;
    if (!w) return;
    y += f->y;
    x += flip ? (short)(sh->box_w - f->x - w * 16) : f->x;
    if (y >= 224 || y + h * 16 <= 0 || x >= 320 || x + w * 16 <= 0) return;
    m = ng_map + f->map * 2;
    if (flip) { m += (short)((short)(w - 1) * step); step = -step; }
    if (zoomed[bank]) {
        zoomed[bank] = 0;
        VRAMMOD = 1; VRAMADDR = SCB2 + SP_OBJ + (bank ? NUM_OBJ : 0);
        for (n = 0; n < NUM_OBJ; n++) { VRAMRW = 0x0fff; obj_key[bank][n] = 0; }
    }
    at = SP_OBJ + (bank ? NUM_OBJ : 0) + obj_n;
    key = obj_key[bank] + obj_n;
    y = (u16)(496 - y) << 7 | h;
    a = sh->pal << 8;
    for (; w; w--, m += step, x += 16) {
        u32 k = (u32)m | flip;              /* (entries are at even places) */
        if (x <= -16) continue;
        if (x >= 320 || obj_n >= NUM_OBJ) return;
        if (*key != k) {
            const u16 *q = m;
            volatile u16 *data = &VRAMRW;
            *key = k;
            VRAMMOD = 1; VRAMADDR = at << 6;
            n = h - 1;
            if (flip) do { *data = *q++; *data = (*q++ + a) ^ 1; } while (--n >= 0);
            else do { *data = *q++; *data = *q++ + a; } while (--n >= 0);
        }
        sp_y[at] = y; sp_x[at] = (u16)x << 7;
        key++; at++; obj_n++;
    }
}

/* the same shrunk to k/16 (1-16) about its own middle, which is at x, y */
static void draw_shrunk(int sheet, int frame, int x, int y, int k)
{
    const NgSheet *sh = &ng_sheets[sheet];
    const NgFrame *f = sh->f + frame;
    int c;
    const u16 *m = ng_map + f->map * 2;
    u16 zoom = k >= 16 ? 0x0fff : (k - 1) << 8 | (k * 16 - 1);
    x -= f->w * k >> 1; y -= f->h * k >> 1;
    for (c = 0; c < f->w; c++, x += k, m += f->h * 2) if (x > -16 && x < 320) put_shrunk(m, f->h, x, y, sh->pal, zoom);
}

/* The fix layer: text and boxes, 40 x 28 cells */

static u16 fix_mem[40][32];
static void fix_now(void)                   /* all of it, at once */
{
    fixq_n = 0; fix_all = 0;
    VRAMMOD = 1; VRAMADDR = FIXMAP;
    vram_words(fix_mem[0], 40 * 32);
}
static void put(int x, int y, u16 v)
{
    u16 *c = &fix_mem[x][y + 2];
    if (*c == v) return;
    *c = v;
    if (fixq_n >= FIXQ) { fix_all = 1; return; }
    fixq_at[fixq_n] = FIXMAP + 2 + y + (x << 5);
    fixq_v[fixq_n++] = v;
}
static void fix_wipe_clean(void) { int i; u16 *p = fix_mem[0]; for (i = 40 * 32; i; i--) *p++ = ' '; }
static void small(int x, int y, int pal, const char *s)
{
    for (; *s && x < 40; s++, x++) put(x, y, pal << 12 | (u8)*s);
}
static int len(const char *s) { int n = 0; while (s[n]) n++; return n; }
static void big(int x, int y, int pal, const char *s)       /* letters two cells tall */
{
    for (; *s && x < 40; s++, x++) {
        put(x, y, pal << 12 | (NFIX_TEXT_TOP + (u8)*s));
        put(x, y + 1, pal << 12 | (NFIX_TEXT_BOTTOM + (u8)*s));
    }
}
static void big_mid(int y, int pal, const char *s) { big((40 - len(s)) >> 1, y, pal, s); }
static void small_mid(int y, int pal, const char *s) { small((40 - len(s)) >> 1, y, pal, s); }
static void blank(int x, int y, int w, int h)
{
    int i, j;
    for (i = x; i < x + w; i++) for (j = y; j < y + h; j++) put(i, j, ' ');
}
static char *num(char *to, u32 v, int digits, char lead)     /* right-aligned; lead: what stands before it */
{
    int i;
    to[digits] = 0;
    for (i = digits - 1; i >= 0; i--) { to[i] = v || i == digits - 1 ? '0' + (int)(v % 10) : lead; v /= 10; }
    return to;
}
static void icon(int x, int y, int tile)
{
    put(x, y, NPAL_ICONS << 12 | tile); put(x + 1, y, NPAL_ICONS << 12 | (tile + 1));
    put(x, y + 1, NPAL_ICONS << 12 | (tile + 2)); put(x + 1, y + 1, NPAL_ICONS << 12 | (tile + 3));
}
#define BOX_FILL 0xc112
static void box(int x, int y, int w, int h)
{
    int i, j;
    for (i = 0; i < w; i++)
        for (j = 0; j < h; j++) {
            int c = i == 0 ? 0 : i == w - 1 ? 2 : 1, r = j == 0 ? 0 : j == h - 1 ? 2 : 1;
            put(x + i, y + j, r == 1 && c == 1 ? ' ' : NPAL_BOX << 12 | (NFIX_BOX_TL + r * 3 + c));  /* (back_colour(BOX_FILL)) */
        }
}

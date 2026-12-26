/* Fades: every colour a copper list sets, scaled */

#define FADE_STEPS 8
#define FADE_MAX   700
static u16 *fade_at[FADE_MAX];
static u16 fade_rgb[FADE_MAX];
static int fade_n;

static void fade_take(u16 *list)            /* the colours a list sets, as they are now */
{
    u16 *more = list == play_cop ? play_cop + cl_boss_row : 0;
    fade_n = 0;
    for (; list[0] != 0xffff || more; list += 2) {
        if (list[0] == 0xffff) { list = more; more = 0; }
        if (!(list[0] & 1) && list[0] >= COLOR00 && list[0] < COLOR00 + 64 && list[1] && fade_n < FADE_MAX) {
            fade_at[fade_n] = list + 1;
            fade_rgb[fade_n++] = list[1];
        }
    }
}

static void fade_level(int k)               /* 0 black .. FADE_STEPS */
{
    u8 t[16];
    int i;
    for (i = 0; i < 16; i++) t[i] = i * k / FADE_STEPS;
    for (i = 0; i < fade_n; i++) {
        u16 c = fade_rgb[i];
        *fade_at[i] = t[c >> 8] << 8 | t[c >> 4 & 15] << 4 | t[c & 15];
    }
}

static void fade(int in)
{
    int k;
    for (k = 1; k <= FADE_STEPS; k++) { wait_blank(); fade_level(in ? k : FADE_STEPS - k); }
}

/* The title, the story cards' pictures and the world map (a500/tools/pictures.py). Part of main.c.
 *
 * A picture is 320x160 in hold-and-modify mode, all 4096 colours, with its caption under it in the text screens' font.
 * Its 16 base colours can fade but the held ones can't, so it is rolled up from its foot instead, and down again.
 * The map is 320x256 in extra half-brite; the route is drawn on it a pixel at a time, as on the A1200. */
#include "map500.h"

extern const short stage_cut[], stage_num_caption[];
extern const char *const *const stage_caption[];

#define PIC_Y     20
#define PIC_H     160
#define PIC_ROW   40
#define PIC_LINE  (PIC_ROW * 6)
#define PIC_STRIP 8                         /* lines to a palette */
#define PIC_MEM   (pf[0] + BM_SIZE)         /* its bitplanes: after the text screen's bitmap, which has the caption */
#define CAP_Y     190
#define PIC_COP_WORDS 1000
static u16 *pic_cop;
static int pic_top;                         /* its first line on show */
static int cl_pic, cl_pic_diw;

static u32 chunky6_tab[128];                /* start.S */
COLD static void pictures_init(void)
{
    int i, p;
    for (i = 0; i < 64; i++) {
        u32 lo = 0, hi = 0;
        for (p = 0; p < 4; p++) lo |= (u32)(i >> p & 1) << (24 - p * 8);
        for (p = 4; p < 6; p++) hi |= (u32)(i >> p & 1) << (40 - p * 8);
        chunky6_tab[i] = lo; chunky6_tab[64 + i] = hi;
    }
}

COLD static void build_pic_copper(const u16 *pal)
{
    static const u16 caption[5] = { 0, 0x000, 0x420, 0xb72, 0xfd7 };
    int i, s;
    u32 a;
    cw = pic_cop; cop_line = 0;
    cmove(BPLCON0, 0x4200); cmove(BPLCON1, 0); cmove(BPLCON2, 0x0024);
    cl_pic_diw = cw + 1 - pic_cop;
    cmove(DIWSTRT, 0x2c81); cmove(DIWSTOP, 0x2cc1); cmove(DDFSTRT, 0x0038); cmove(DDFSTOP, 0x00d0);
    cmove(BPL1MOD, BM_LINE - BM_ROW); cmove(BPL2MOD, BM_LINE - BM_ROW);
    for (i = 0, a = (u32)bitmap; i < 4; i++, a += BM_ROW) { cmove(BPL1PTH + i * 4, a >> 16); cmove(BPL1PTL + i * 4, (u16)a); }
    cop_sprites();
    for (i = 0; i < 5; i++) cmove(COLOR00 + i * 2, caption[i]);
    cwait(PIC_Y - 2, 7);
    cmove(BPLCON0, 0x0200);
    cmove(DIWSTRT, 0);
    cmove(BPL1MOD, PIC_LINE - PIC_ROW); cmove(BPL2MOD, PIC_LINE - PIC_ROW);
    cl_pic = cw + 1 - pic_cop;
    for (i = 0; i < 6; i++) { cmove(BPL1PTH + i * 4, 0); cmove(BPL1PTL + i * 4, 0); }
    for (i = 1; i < 16; i++) cmove(COLOR00 + i * 2, pal[i]);
    cwait(PIC_Y - 1, 0xdf);
    cmove(BPLCON0, 0x6a00);
    for (s = PIC_STRIP; s < PIC_H; s += PIC_STRIP) {
        pal += 16;
        cwait(PIC_Y + s - 1, 0xdf);
        for (i = 1; i < 16; i++) if (pal[i] != pal[i - 16]) cmove(COLOR00 + i * 2, pal[i]);
    }
    cwait(PIC_Y + PIC_H - 1, 0xdf);
    cmove(BPLCON0, 0x0200);
    cmove(BPL1MOD, BM_LINE - BM_ROW); cmove(BPL2MOD, BM_LINE - BM_ROW);
    for (i = 0, a = (u32)bitmap + (PIC_Y + PIC_H + 2) * BM_LINE; i < 4; i++, a += BM_ROW) {
        cmove(BPL1PTH + i * 4, a >> 16); cmove(BPL1PTL + i * 4, (u16)a);
    }
    for (i = 1; i < 5; i++) cmove(COLOR00 + i * 2, caption[i]);
    cmove(COLOR00 + 30, 0xfed);
    cwait(PIC_Y + PIC_H + 1, 0xdf);
    cmove(BPLCON0, 0x4200);
    *cw++ = 0xffff; *cw++ = 0xfffe;
    if (cw > pic_cop + PIC_COP_WORDS) halt(0xff0);
}

static void pic_window(int top)             /* show it from its line `top` down */
{
    u32 a = (u32)PIC_MEM + (u16)top * PIC_LINE;
    int i;
    /* the copper has read the list's top already: what has to go together is all set further down, at PIC_Y - 2 */
    pic_cop[cl_pic_diw] = top ? 0xff81 : 0x2c81;
    pic_cop[cl_pic - 6] = (0x2c + PIC_Y + top) << 8 | 0x81;
    for (i = 0; i < 6; i++, a += PIC_ROW) set_ptr(pic_cop + cl_pic + i * 4, a);
    pic_top = top;
}

static void pic_roll(int to)                /* up into view (0), or down out of it (PIC_H) */
{
    while (pic_top != to) {
        wait_blank();
        pic_window(pic_top + (to > pic_top ? 8 : -8));
    }
    wait_blank();
}

COLD static void draw_caption(int stage)
{
    int i, n = stage_num_caption[stage];
    map_rect(16, PIC_Y - 4, 288, 1, 3); map_rect(16, PIC_Y - 3, 288, 1, 4);
    map_rect(16, PIC_Y + PIC_H + 2, 288, 1, 4); map_rect(16, PIC_Y + PIC_H + 3, 288, 1, 3);
    for (i = 0; i < 2; i++) {               /* the rules' ends in shadow */
        map_rect(16 + i * 264, PIC_Y - 4, 24, 2, 2);
        map_rect(16 + i * 264, PIC_Y + PIC_H + 2, 24, 2, 2);
    }
    menu_shown = 0;
    if (game.mode == MODE_MENU) { draw_menu(CAP_Y); return; }
    for (i = 0; i < n; i++) {
        const char *t = stage_caption[stage][i];
        int len = 0;
        while (t[len]) len++;
        draw_text((320 - len * 8) >> 1, CAP_Y + (4 - n) * 7 + i * 14, t);
    }
}

/* a picture or the map, from its file into bitplanes; its colours stay at `work` */
static int read_picture(int f, u8 *planes, int lines)
{
    int head = f == F_MAP ? 64 : PIC_H / PIC_STRIP * 32, y;
    const u8 *s = work + head;
    load_file(f, file_buf);
    if (inflate(file_buf, work, WORK_BYTES) != head + lines * 320) return 0;
    for (y = 0; y < lines; y++, s += 320, planes += PIC_LINE) chunky6(s, planes, PIC_ROW, chunky6_tab);
    return 1;
}

COLD static int show_picture(int stage, int with_caption)
{
    if (!read_picture(F_PICTURES + stage_cut[stage], PIC_MEM, PIC_H)) return 0;
    clear_chip(bitmap, BM_SIZE);
    if (with_caption) draw_caption(stage);
    build_pic_copper((const u16 *)work);
    pic_window(PIC_H - 8);
    loader_hide();
    show_copper(pic_cop);
    shown_list = pic_cop;
    pic_roll(0);
    return 1;
}

/* ---- the world map ---- */
static u16 *map_cop;
static int cl_map;                          /* colour 0's value */
static u16 map_rgb[32];
static int map_dest, map_drawn;             /* the stop the path runs to; path pixels drawn so far */

COLD static void build_map_copper(void)
{
    int i;
    u32 a = (u32)bitmap;
    cw = map_cop; cop_line = 0;
    cmove(BPLCON0, 0x6200); cmove(BPLCON1, 0); cmove(BPLCON2, 0x0024);
    cmove(DIWSTRT, 0x2c81); cmove(DIWSTOP, 0x2cc1); cmove(DDFSTRT, 0x0038); cmove(DDFSTOP, 0x00d0);
    cmove(BPL1MOD, PIC_LINE - PIC_ROW); cmove(BPL2MOD, PIC_LINE - PIC_ROW);
    for (i = 0; i < 6; i++, a += PIC_ROW) { cmove(BPL1PTH + i * 4, a >> 16); cmove(BPL1PTL + i * 4, (u16)a); }
    cop_sprites();
    cl_map = cw + 1 - map_cop;
    for (i = 0; i < 32; i++) cmove(COLOR00 + i * 2, map_rgb[i]);
    *cw++ = 0xffff; *cw++ = 0xfffe;
}

static void map_dot(int x, int y, int c)
{
    u8 *b = bitmap + (u16)y * PIC_LINE + (x >> 3), m = 0x80 >> (x & 7);
    int p;
    for (p = 0; p < 6; p++, b += PIC_ROW, c >>= 1) if (c & 1) *b |= m; else *b &= ~m;
}

static void map_draw_marker(int s)          /* visited, the next stop (pulsing, with a halo), or ahead */
{
    static const u8 body[3][3] = { { MC_OUTLINE, MC_VISITED, MC_VISITED_HI },
                                   { MC_OUTLINE, MC_CUR, MC_CUR_HI },
                                   { MC_OUTLINE, MC_FUTURE, MC_FUTURE_HI } };
    int state = s < map_dest ? 0 : s == map_dest ? 1 : 2, i, j;
    const u16 *c = map_path + map_stops[s] * 2;
    const u8 *k = map_marker;
    for (j = -4; j <= 4; j++)
        for (i = -4; i <= 4; i++, k++) {
            if (*k == 4) { if (state == 1) map_dot(c[0] + i, c[1] + j, MC_HALO); }
            else if (*k) map_dot(c[0] + i, c[1] + j, body[state][*k - 1]);
        }
}

static void map_path_px(int i, int first)   /* a dark cross, a bright middle, and the one before's again */
{
    const u16 *c = map_path + i * 2;
    map_dot(c[0], c[1], MC_PATH_DARK);
    map_dot(c[0] - 1, c[1], MC_PATH_DARK);
    map_dot(c[0] + 1, c[1], MC_PATH_DARK);
    map_dot(c[0], c[1] - 1, MC_PATH_DARK);
    map_dot(c[0], c[1] + 1, MC_PATH_DARK);
    map_dot(c[0], c[1], MC_PATH);
    if (i > first) map_dot(c[-2], c[-1], MC_PATH);
}

static int map_near_stop(int i, int s)
{
    const u16 *a = map_path + i * 2, *b = map_path + map_stops[s] * 2;
    int dx = a[0] - b[0], dy = a[1] - b[1];
    return dx >= -6 && dx <= 6 && dy >= -6 && dy <= 6;
}

COLD static int show_map(int dest)
{
    int i, s;
    if (!read_picture(F_MAP, bitmap, 256)) return 0;
    for (i = 0; i < 32; i++) map_rgb[i] = ((const u16 *)work)[i];
    map_dest = dest;
    map_drawn = dest > 0 ? map_stops[dest - 1] : 0;
    for (i = 0; i <= map_drawn && dest > 0; i++) map_path_px(i, 0);
    for (i = map_stops[dest] + 1; i < (int)(sizeof(map_path) / 4); i++)
        if ((i & 3) < 2) map_dot(map_path[i * 2], map_path[i * 2 + 1], MC_TRAIL);
    for (s = 0; s < (int)(sizeof(map_stops) / 2); s++) map_draw_marker(s);
    build_map_copper();
    return 1;
}

static void update_map(void)                /* each tick: the path grows a pixel, the next stop pulses */
{
    int from = map_dest > 0 ? map_stops[map_dest - 1] : 0, target = from + game.mode_timer - T_MAP_DELAY, i, k;
    if (target > map_stops[map_dest]) target = map_stops[map_dest];
    while (map_drawn < target) {
        i = ++map_drawn;
        map_path_px(i, from);
        if (map_near_stop(i, map_dest - 1)) map_draw_marker(map_dest - 1);
        if (map_near_stop(i, map_dest)) map_draw_marker(map_dest);
    }
    k = game.mode_timer % T_MAP_PULSE;
    k = (k < T_MAP_PULSE / 2 ? k : T_MAP_PULSE - k) * 16 / (T_MAP_PULSE / 2);
    for (i = 0; i < 3; i++) map_cop[cl_map + (MC_CUR + i) * 2] = mix12(map_rgb[MC_CUR + i], map_pulse_to[i], k);
}

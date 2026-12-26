/* A region's colours */

static void theme_init(void)                /* at start-up: every region's band colours, unpacked */
{
    inflate(backdrop_bandpal24_z, (u8 *)backdrop_bandpal24, backdrop_bandpal24_n * 4);
}

COLD static void set_theme(int theme, int hud_black)
{
    int i;
    cur_theme = theme;
    if (hud_black && theme != cl_bands) {
        /* a region with other bands: rebuild the copper's body (in place: it
         * only re-points and colours things, and this is a redrawn frame) */
        build_copper_body(theme);
        row_theme = -2;
    }
    for (i = 0; i < 16; i++) {
        set_rgb(cl_col + i * 2, cl_col_lo + i * 2, hud_black ? hud_palette24[i] : theme_palettes24[theme * 16 + i]);
        set_rgb(cl_boss_col + i * 2, cl_boss_col_lo + i * 2, hud_palette24[i]);
        if (i) set_rgb(cl_pf1 + (i - 1) * 2, cl_pf1_lo + (i - 1) * 2, theme_palettes24[theme * 16 + i]);
        set_rgb(cl_col + (16 + i) * 2, cl_col_lo + (16 + i) * 2,
                rgb12to24(kaela_palettes[(kaela_set < 0 ? 0 : kaela_set) * 16 + i]));
    }
    for (i = 0; i < 256; i++)
        if (cl_bp[i >> 4][i & 15]) set_rgb(cl_bp[i >> 4][i & 15], cl_bp_lo[i >> 4][i & 15], backdrop_bandpal24[theme * 256 + i]);
    for (i = 0; i < SKY_STEPS; i++)
        set_rgb(cl_sky[i], cl_sky[i] + 4, theme_sky24[theme * SKY_STEPS + i]);
    if (hud_black) set_rgb(cl_sky[0], cl_sky[0] + 4, 0);
    set_weather(theme);
    prepare_fx(theme);
}

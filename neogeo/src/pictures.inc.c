/* The story's pictures */

static void picture(const NgPicture *p, int y)
{
    int c, i;
    const u16 *m = p->map;
    load_pal(PAL_PICTURE, p->colours, p->npal);
    back_colour(0x8000);
    theme = -1;                             /* the region's colours are gone */
    forget_columns();
    VRAMMOD = 1;
    for (c = 0; c < p->cols; c++) {
        VRAMADDR = (1 + c) << 6;
        for (i = p->rows * 2; i; i--) VRAMRW = *m++;
        sp_y[1 + c] = (u16)(496 - y) << 7 | p->rows;
        sp_x[1 + c] = (u16)(c * 16) << 7;
    }
}
static void picture_at(const NgPicture *p, int y)
{
    int c;
    for (c = 0; c < p->cols; c++) sp_y[1 + c] = (u16)(496 - y) << 7 | p->rows;
}

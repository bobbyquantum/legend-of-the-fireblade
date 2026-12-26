/* A region's file.
 * Each region's backdrop, backdrop flames, tiles and grunts are in a file of its own on the game disk, FB.<theme>
 * (amiga_art.py pack_file), read when Kaela enters the region, with the OS let in for a moment as for the
 * cutscene panels. It is kept, packed, at the far end of the sheet pool (sized for it at start-up) until the next
 * region's replaces it: the tiles are unpacked from it at once, the backdrop, flames and grunt sheets when they're
 * needed. */
extern const char *const region_files[];
extern const unsigned long region_file_max;
enum { PK_TILES, PK_BACKDROP, PK_FLAMES, PK_SHEET };
#define REGION_PART 5632                    /* a track's side */
static u8 *region_buf;
static int region_theme = -1;
static int region_loaded;                   /* set when a file was read: the screen was shown black meanwhile */

static void show_blank(void);
COLD static void load_region(int theme)
{
    u32 fh, i, n = 0, cnt;
    const u32 *e;
    if (theme == region_theme) return;
    if (!ahead_on) loader_show();   /* Kaela runs while the disk is read and the level drawn (refresh_screen) */
    os_up();
    fh = DosOpen(dos_base, region_files[theme], MODE_OLDFILE);
    if (fh) {
        do {                                /* (in parts: a card may be on show, see cut_read_ahead) */
            i = DosRead(dos_base, fh, region_buf + n, region_file_max - n < REGION_PART ? region_file_max - n : REGION_PART);
            if ((s32)i > 0) n += i;
            ahead_poll();
        } while ((s32)i > 0 && n < region_file_max);
        DosClose(dos_base, fh);
    }
    os_down();
    region_loaded = 1;
    if (n < 8 || region_buf[0] != 'F' || region_buf[1] != 'B' || region_buf[2] != 'R' || region_buf[3] != '1') {
        for (;;) CUSTOM_W(COLOR00) = 0xf0f; /* the game disk is gone or broken: nothing sensible to do */
    }
    region_theme = theme;
    for (i = 0; i < (u32)num_bob_sheets; i++)
        if (bob_sheets_src[i].mask) bob_sheets_src[i].gfx = 0;     /* the last region's grunts */
    backdrop_theme = -2;                    /* unpack the new one when it's shown */
    for (i = 0; i < 16; i++) { backdrop_data[i] = 0; flame_data[i] = 0; }
    cnt = *(u32 *)(region_buf + 4);
    for (i = 0, e = (const u32 *)(region_buf + 8); i < cnt; i++, e += 4) {
        const u8 *d = region_buf + e[2];
        if (e[0] == PK_TILES) {             /* chunky rows of 8 bytes -> 4 plane words, in place */
            inflate(d, (u8 *)tile_bank, e[3]);
            chunky4_planes((u8 *)tile_bank, (u8 *)tile_bank, e[3] / 8, 2, 8);
        }
        else if (e[0] == PK_BACKDROP) backdrop_data[theme] = d;
        else if (e[0] == PK_FLAMES) flame_data[theme] = d;
        else if (e[0] == PK_SHEET) {
            bob_sheets_src[e[1]].gfx = (const u16 *)d;
            bob_sheets_src[e[1]].mask = (const u16 *)1;    /* marks a region's sheet */
        }
    }
}

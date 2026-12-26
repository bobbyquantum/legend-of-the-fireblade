/* Files off the two disks.
 * The game is on two disks, each with every file's place in its directory (empty: it's on the other). A file is looked
 * for in DF0 and DF1, and asked for if it's in neither. */
static struct { Disk disk; DiskDir *dir; int exists, ready; } drive[2];        /* ready: its directory has been read */
static int disk_wanted = 1;
static int in_buf = -1;                     /* the file in file_buf */
static int quiet;                           /* loading ahead behind a picture: no loading screen, no asking for disks, */

static int hurry(void) { return quiet && (in_seen & (IN_ATTACK | IN_JUMP)); }  /* ...and given up when she's to move on */

static void loader_show(void);
static void loader_hide(void);
static void loader_message(const char *s);

static int look_in(int d)                   /* what's in this drive now */
{
    int there;
    if (!drive[d].exists) return 0;
    there = disk_present(&drive[d].disk);
    if (there != 1) drive[d].ready = 0;
    if (there && !drive[d].ready)
        drive[d].ready = disk_read(&drive[d].disk, DISK_DIR, 1, (u8 *)drive[d].dir) && drive[d].dir->magic == DISK_MAGIC;
    if (drive[d].ready) disk_wanted = 3 - drive[d].dir->disk;                  /* (what isn't on this one is on the other) */
    return drive[d].ready;
}

static int find_file(int f)
{
    int d;
    for (d = 0; d < 2; d++) if (drive[d].ready && f < drive[d].dir->files && drive[d].dir->f[f].count) return d;
    return -1;
}

static void motors_off(void) { disk_motor(&drive[0].disk, 0); if (drive[1].exists) disk_motor(&drive[1].disk, 0); }

static u32 load_file(int f, u8 *to)         /* its size; 0 only if `quiet` */
{
    static char msg[] = "PLEASE INSERT DISK 1";
    int asked = 0;
    if (to == file_buf && in_buf == f) return file_max;
    if (to == file_buf) in_buf = -1;
    for (;;) {
        int d = find_file(f);
        if (d >= 0) {
            const DiskFile *e = &drive[d].dir->f[f];
            int at = e->sector, left = e->count;
            u8 *p = to;
            if (asked) loader_message("");
            while (left) {                  /* a track at a time */
                int n = 11 - (u16)at % 11;
                if (n > left) n = left;
                if (hurry()) return 0;
                if (!disk_read(&drive[d].disk, at, n, p)) break;
                at += n; left -= n; p += n * 512;
            }
            if (!left) { if (to == file_buf) in_buf = f; return e->size; }
            drive[d].ready = 0;             /* the disk's out, or worn */
        }
        if (quiet) return 0;
        look_in(0);
        if (find_file(f) < 0) look_in(1);
        if (find_file(f) >= 0) continue;
        motors_off();
        loader_show();
        msg[sizeof(msg) - 2] = '0' + disk_wanted;
        if (!asked) loader_message(msg);
        asked = 1;
        for (d = 0; d < 40; d++) wait_blank();
    }
}

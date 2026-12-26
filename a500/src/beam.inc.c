/* The beam and the vertical blank */

static volatile int music_on, sfx_wanted = -1;
#define IN_RING 8
static volatile u8 in_ring[IN_RING];        /* the joystick as each of the last blanks found it */
static volatile u8 in_seen;                 /* everything pressed since this was cleared */
static volatile int key_code = -1;          /* a key pressed */
#define KEY_P  0x19
#define KEY_F1 0x50

/* What the next frame shows, put into the copper list by the vertical blank (vblank) once it's all there */
typedef struct {
    u32 front;                              /* the playfield's first word */
    u32 back[8];                            /* each band's */
    u16 con1[8];
    u32 spr[8];
    int nctl;
    struct { u16 *at; u16 pos, ctl; } ctl[24];
} Shown;
static Shown shown_mem[2], *next = shown_mem;  /* the frame being drawn; the other is on show, or about to be */
static volatile int flip_ready;
static u16 *volatile cop_next;              /* a copper list to change to */

static int cl_front, cl_back[8], cl_con1[8], cl_spr, cl_bands, cl_boss, cl_boss_row;

static void set_ptr(u16 *w, u32 a) { w[0] = a >> 16; w[2] = (u16)a; }

static void poll_keyboard(void)
{
    if (CIAA_ICR & 0x08) {
        u8 raw = ~CIAA_SDR;
        int code = (raw >> 1) | ((raw & 1) << 7), l;
        CIAA_CRA |= 0x40;                   /* handshake: SP low for ~85 us */
        l = beam_line();
        while (beam_line() == l) {}
        l = beam_line();
        while (beam_line() == l) {}
        CIAA_CRA &= ~0x40;
        if (code < 0x80) key_code = code;
    }
}

static void loader_tick(void);

void vblank(void)                           /* level 3, start.S */
{
    if (flip_ready) {
        const Shown *s = next == shown_mem ? shown_mem + 1 : shown_mem;
        u16 *c = play_cop;
        u32 a = s->front;
        int i;
        for (i = 0; i < 3; i++, a += PF_ROW) set_ptr(c + cl_front + i * 4, a);
        for (i = 0; i < cl_bands; i++) {
            a = s->back[i];
            set_ptr(c + cl_back[i], a); a += BG_ROW;
            set_ptr(c + cl_back[i] + 6, a); a += BG_ROW;
            set_ptr(c + cl_back[i] + 10, a);
            c[cl_con1[i]] = s->con1[i];
        }
        for (i = 0; i < 8; i++) set_ptr(c + cl_spr + i * 4, s->spr[i]);
        for (i = 0; i < s->nctl; i++) { s->ctl[i].at[0] = s->ctl[i].pos; s->ctl[i].at[1] = s->ctl[i].ctl; }
        flip_ready = 0;
    }
    if (cop_next) { CUSTOM_L(COP1LC) = (u32)cop_next; CUSTOM_W(COPJMP1) = 0; cop_next = 0; }
    in_seen |= in_ring[blanks & (IN_RING - 1)] = read_input();
    blanks++;
    loader_tick();
    poll_keyboard();
    if (sfx_wanted >= 0) { mod_sfx(sfx_wanted); sfx_wanted = -1; }
    if (music_on) mod_frame();
}

static void wait_blank(void) { u32 b = blanks; while (blanks == b) {} }
static void show_copper(u16 *list) { cop_next = list; while (cop_next) {} }

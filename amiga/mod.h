/* The music player and sound effects (mod.c) */
#ifndef MOD_H
#define MOD_H
void mod_init(int n, const unsigned short (*info)[4], unsigned char *bank);  /* the tunes' samples */
void mod_play(const unsigned char *tune, int loop);     /* a tune as build_assets.py packs it, unpacked */
void mod_stop(void);
void mod_irq_on(void);                      /* the music plays by itself from here (CIA-B, level 6), */
void mod_irq_off(void);                     /* and needs mod_frame again from here: before the system is let in */
void mod_silence(void);                     /* mute until the next mod_frame */
void mod_frame(void);                       /* once per frame when there is no interrupt; ends mod_silence either way */
void mod_hush(int on);                      /* the music dies away (over half a second), and comes back; not the effects */
void mod_init_sfx(int n, const signed char *const *data, const int *len);
void mod_sfx(int n);
#endif

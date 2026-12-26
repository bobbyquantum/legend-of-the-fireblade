/* The program the disk starts: a small one, that gets Chip RAM for the game (FB.game, tools/disk/crunch.py), reads it packed
 * into the far end of that same memory and unpacks it to the front. What's written never catches up with what's still to be
 * read: at the end it stops short of it by the game's bss. So the packed copy takes no memory of its own. */
#include "amiga.h"

#define LVO_CacheClearU -636

void *SysBase;
int inflate(const u8 *in, u8 *out, u32 max);

int main(void)
{
    void *dos = OpenLibrary("dos.library", 0);
    u32 head[3], fh;                        /* the memory it takes, the size it unpacks to, the size packed */
    u8 *img;
    int rc = 20;
    if (!dos) return rc;
    fh = DosOpen(dos, "PROGDIR:FB.game", MODE_OLDFILE);
    if (fh && DosRead(dos, fh, head, 12) == 12 && (img = AllocMem(head[0], MEMF_CHIP))) {
        u8 *packed = img + head[0] - head[2];
        int ok = DosRead(dos, fh, packed, head[2]) == (int)head[2];
        DosClose(dos, fh);
        fh = 0;
        if (ok && inflate(packed, img, head[1]) == (int)head[1]) {
            if (*(u16 *)((u8 *)SysBase + 20) >= 37)        /* lib_Version */
                os_call(SysBase, LVO_CacheClearU, 0, 0, 0, 0);
            rc = ((int (*)(void))img)();    /* (it relocates itself: start.S) */
        }
        FreeMem(img, head[0]);
    }
    if (fh) DosClose(dos, fh);
    CloseLibrary(dos);
    return rc;
}

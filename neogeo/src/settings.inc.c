/* The settings, and what is kept in the battery-backed RAM */

enum { DIP_RULES, DIP_CONTINUES, DIP_LIVES, DIP_DEMO_SOUND, DIP_BOSS_RETRY };
const char dips[] __attribute__((aligned(2))) =
    "FIREBLADE       " "\xff\xff\xff\xff\xff\xff" "\x03\x03\x25\x02\x02\0\0\0\0\0"
    "RULES       " "OLD SCHOOL  " "STANDARD    " "STORY MODE  "
    "CONTINUES   " "NO LIMIT    " "THREE       " "NONE        "
    "LIVES       " "1           " "2           " "3           " "4           " "5           "
    "DEMO SOUND  " "ON          " "OFF         "
    "BOSS RETRY  " "ON          " "OFF         ";      /* (new settings go last: a saved list keeps its order, and has 0 here) */
static int dip(int k) { return BIOS_GAME_DIP[6 + k]; }
static int rules(void)
{
    static const u8 skill[3] = { SKILL_OLD, SKILL_STANDARD, SKILL_STORY };
    int r = dip(DIP_RULES);
    return skill[r > 2 ? 0 : r];
}

/* ---- what the system ROM keeps for us in the battery-backed RAM (start.S: SAVE_SIZE bytes) ---- */
#define SAVE_MAGIC 0xF1BE0001               /* the block is one of ours */
#define NUM_SCORES 8
typedef struct { u32 score; char name[4]; u8 stage, skill; } Score;
static struct { u32 magic; Score best[NUM_SCORES]; u32 plays; } the_save __attribute__((section(".save"), used));
extern __typeof__(the_save) save __attribute__((alias("the_save")));

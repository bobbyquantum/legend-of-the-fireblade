/* Legend of the Fireblade: platform-independent game logic.
 *
 * game.h and game.c are the master spec for the whole game: movement,
 * combat, enemies, bosses, magic and the campaign (title, story cards,
 * levels, bosses, ending). Plain C, integer maths only: positions and speeds
 * are in 1/16 pixel (12.4 fixed point), one game_tick() is one 50 Hz frame.
 * The Godot build (godot/scripts/game_logic.gd) is a line-by-line port and
 * tools/testing/ checks that both produce identical results.
 */
#ifndef GAME_H
#define GAME_H

#define TILE 16
#define SCREEN_W 320
#define SCREEN_H 256
#define HUD_H 16
#define BOSS_LINE 240      /* a boss fight: from this line on his name and bar (hud.inc.c), after 2 black lines */
#define BOSS_ROWS 14

/* Input bits */
#define IN_LEFT   1
#define IN_RIGHT  2
#define IN_UP     4
#define IN_DOWN   8
#define IN_JUMP   16
#define IN_ATTACK 32

/* Tile collision classes */
#define COLL_NONE   0
#define COLL_SOLID  1
#define COLL_ONEWAY 2

/* Tuning: 1/16 px and ticks (50 per second). Mirrored in game_logic.gd. */
#define T_ACCEL        4
#define T_AIR_ACCEL    4
#define T_SKID         10
#define T_FRICTION     6
#define T_AIR_FRICTION 1
#define T_MAX_RUN      32
#define T_SKID_SHOW    10     /* the skid frame's longest showing, after letting go of a run (only looks) */
#define T_LUNGE        32     /* the cleave (third blow) steps her forward */
#define THRUST_REACH   8      /* the thrust (second blow) reaches this much further */
#define T_GRAVITY      6
#define T_JUMP_VEL     128
#define T_JUMP_CUT     40
#define T_MAX_FALL     96
#define T_JUMP_EASE    22     /* letting go of the jump early: the rise dies away this fast (not all at once) */
#define T_APEX         16     /* slower than this at the top of a held jump, gravity is halved: a moment to aim */
#define T_NUDGE        5      /* px a jump that clips a corner overhead is moved aside to get past it */
#define T_COYOTE       6
#define T_JUMP_BUF     7
#define T_ATK_BUF      8      /* a press of fire is remembered this long till she can strike (mashing chains blows) */
#define T_DODGE_BUF    8      /* ...and a dodge (a direction held, DOWN pressed) */
#define T_SLASH_LEN    14
#define T_SLASH_ON     3
#define T_SLASH_OFF    8
#define T_SLASH_CANCEL 9
#define T_HURT_LEN     20
#define T_HURT_BACK    20     /* a hit pushes her back this fast: about a tile (not off the plank she fights on) */
#define T_INVULN       75
#define T_START_HP     5
#define T_START_LIVES  2      /* extra lives at the start and after a continue: with the one she is on, three tries */
/* The three ways to play, picked on the start menu (README, "Three ways to play"). Story: deaths cost no life, and a
 * boss who has felled her comes back easier (Game.ease). Standard and Old School: a heart found is worth half of one, up
 * to HALF_MAX_HP. Old School: OLD_START_HP hearts, OLD_CONTINUES continues that cost her gold, no way back to a village, and she comes to a boss with the hearts she
 * has left (Game.carry). */
enum { SKILL_STORY, SKILL_STANDARD, SKILL_OLD, NUM_SKILLS };
#define OLD_START_HP   3
#define OLD_CONTINUES  3
#define MAX_EASE       6      /* deaths to one boss that count (Story): each takes 1/8 off his health, */
#define T_EASE_TELE    3      /* ...and makes his wind-ups this many ticks longer, */
#define T_EASE_REST    4      /* ...and his pauses this many */
enum { MENU_MAIN, MENU_SKILL };       /* the start menu's pages (Game.menu_page); the second's choices are SKILL_* */
enum { MAIN_START, MAIN_CREDITS, NUM_MAIN };   /* the first page's choices */
#define T_RESPAWN      1500   /* ticks of play before a grunt she killed comes back when its room is entered again */
#define MAX_GONE       24     /* grunts remembered as killed (oldest forgotten first) */
#define T_GEM_LIFE     350    /* ticks a dropped jewel lies before it fades (it blinks for the last 100) */
#define GEM_CRATE      10     /* gold in a crate's jewel (a grunt's: 4 + its region's theme) */
#define MAX_GOLD       9999
/* Her death (PS_DEAD): the killing blow freezes everything, then the world crawls on, a tick of it in every DIE_SLOW,
 * while she is thrown back, sinks to her knees and falls. Then, holding a revive potion, she may drink it or keep it. */
#define T_DIE_STOP     24     /* ticks the killing blow freezes the action */
#define DIE_SLOW       3
#define T_DIE_KNEEL    45     /* ticks on her knees, from where she comes down, */
#define T_DIE_DOWN     130    /* ...and when it is over (fire hurries it from T_DIE_KNEEL + T_DIE_SKIP on) */
#define T_DIE_PIT      60     /* fallen out of the world: nothing to see, only this long a silence */
#define T_DIE_SKIP     15
#define T_DIE_MAX      300    /* ...and in any case after this many */
#define T_ASK_WAIT     25     /* the potion's question takes an answer once fire has been left alone this long */
enum { ASK_NONE, ASK_USE, ASK_KEEP };     /* Game.ask: the question isn't up, or what the cursor is on */
#define ASK_LINE_USE   "REVIVE POTION?   > USE IT    KEEP IT"
#define ASK_LINE_KEEP  "REVIVE POTION?     USE IT  > KEEP IT"
#define T_OVER_WAIT    50     /* game over: ticks before fire continues */
enum { OV_CONTINUE, OV_VILLAGE, OV_GIVE_UP, NUM_OV };   /* game over's choices (Game.over_cur), UP/DOWN + FIRE */
#define T_MAX_HP       10     /* the most hearts, in Story; */
#define HALF_MAX_HP    8      /* and where a heart found is worth half of one */
#define T_FLIP_LIFT    112    /* jumping up into the room above she rises at least this fast as it flips (a 4-row jump's speed) */
#define T_FLIP_SAFE    40     /* ticks after a screen flip that nothing hurts her */
#define T_BOSS_HP_ADD  6      /* a boss's health is boss_hp * (her hearts + this) / 12: as tuned at 6 hearts, x4/3 at 10 */
#define T_ROLL_LEN     18
#define T_ROLL_BURST   10     /* the roll starts fast and eases off: this many ticks at the first speed, */
#define T_ROLL_SPEED   56
#define T_ROLL_EASE    40     /* ...the rest at this one */
#define T_ROLL_CANCEL  5      /* down-forward + fire: the fireball still comes this many ticks into the roll */
#define T_ROLL_JUMP    12     /* she can jump out of a roll from here on */
#define T_ROLL_SAFE    8      /* ticks after a roll or dash that touching an enemy doesn't hurt (out the far side of him) */
#define T_ROLL_REST    8      /* ticks before she can dodge again */
#define DUCK_H         32     /* her box ducking (DOWN held, standing): head-high shots pass over */
#define T_LAND_DIP     5      /* landing from a jump, standing: her knees give this long (only looks) */
#define T_LEDGE_HOLD   8      /* UP still held this long after she grabs a ledge: straight on up */
#define CAM_LOOK       48     /* px the camera looks ahead of her, */
#define CAM_TURN       2      /* ...swinging over by this much a tick when she turns (half that standing still) */
#define T_DASH_LEN     14     /* flame dash: tap a direction twice (needs the monks' scroll) */
#define T_DASH_SPEED   64
#define T_DTAP         14     /* ticks between the two taps of a dash */
#define T_MOTION       12     /* ticks between the steps of a motion (generous: stiff Amiga sticks) */
#define T_WAVE_SPEED   48     /* water wave, 3 px a tick */
#define T_WAVE_COST    6      /* the water wave's magic */
#define T_CHARGE       24     /* holding DOWN + FIRE this long charges the ice */
#define T_SPIN_CHARGE  40     /* the whirlwind cut (the swordmaster's tome): fire held this long charges it, let go */
#define T_SPIN_LEN     20     /* the spin: her blade goes round twice */
#define SPIN_REACH     34     /* px it reaches out on both sides with the wooden sword, */
#define SPIN_REACH_FIRE 50    /* ...and wreathed in the Fireblade's flame */
#define T_RISE_VEL     120    /* the rising flame strike (forward, down, down-forward + fire) */
#define T_RISE_SAFE    8      /* ticks of its start nothing hurts her */
#define T_CAST_LEN     10
#define T_CLIMB_LEN    18
#define T_VAULT_VEL    72     /* running vault over a one-tile block: a quick hop that keeps her speed */
#define T_VAULT_LEN    40     /* over it by then, whatever happened */
#define T_VAULT_LOOK   12     /* px ahead of her front edge the block is spotted */
#define T_LAND_LEN     22     /* a hard landing: down on one knee, no control */
#define T_HARD_DROP    192    /* px fallen from the top of the arc that make a landing hard */
#define T_HURT_DROP    272    /* ...and that hurt, unless she rolls out of it */
#define T_ROLL_BUF     12     /* down this many ticks before touching down rolls the landing out */
#define T_ROLL_LATE    6      /* ...or this many ticks into the hard landing */
#define T_FAST_RUN     44     /* a double tap held: she sprints (after the flame dash, if she has it) */
#define T_PLUNGE_VEL   112    /* attacking while falling: she plunges, blade down */
#define T_POGO_VEL     104    /* ...and bounces off what it hits */
#define T_POGO_SAFE    10     /* ticks after a bounce that touching what she hit doesn't hurt */
#define PLUNGE_W       24     /* the plunge's hit box: this wide, centred under her, */
#define PLUNGE_H       28     /* ...reaching this far below her feet's line, from 8 above it */
#define ROLL_H         28     /* her box while rolling: she fits through a two-tile gap */
#define T_MAGIC_MAX    16
#define T_MAGIC_COST   4
#define T_MAGIC_REGEN  20
#define T_SHOT_SPEED   80
#define T_ENEMY_SPEED  12
#define T_ENEMY_HURT   12
#define T_ENEMY_DIE    24
#define T_KNOCK_X      40
#define T_KNOCK_Y      40
#define T_CARD_WAIT    25
#ifndef T_DEMO_WAIT
#define T_DEMO_WAIT    2000   /* the title or its menu left alone this long: the game plays itself for a while (Demo) */
#endif
#define T_MAP_DELAY    25     /* world map: ticks before the path starts drawing, then 1 px a tick */
#define T_MAP_PULSE    50     /* ticks per pulse of the current stop */
#define T_CLEAR_WAIT   75
#define T_BOSS_ROAR    56     /* a roar, when half his health is gone and at the end of the first one */
#define T_BOSS_INTRO   100    /* a boss's first roar as she comes in (invulnerable; the HUD names him) */
#define T_BOSS_DIE     110    /* defeated pose shown solid, flickers out in the last 24 */
#ifndef T_BOSS_GUARD
#define T_BOSS_GUARD   16     /* after a blow lands a boss shrugs off the next ones this long (Enemy.hurt counts it down) */
#endif
/* what a boss throws flies at 3/4 of the speed his attacks are written with; what falls in an arc goes the same way, at
 * T_ARC_SLOW / 64 of the speed and with the lighter T_ARC_GRAVITY that keeps its path the same */
#define T_ARC_GRAVITY  4
#define T_ARC_SLOW     52
#define SMASH_EASY     5      /* px round such a shot that her blade still catches it */
#define T_BAT_SPEED    96     /* a boulder or an orb struck back at the one who threw it */
#define MARK_AIMED     64     /* in a mark's payload: the one aimed at her (its bolt can be lured), or a low root of the sweep */
#define T_BOSS_FLINCH  5      /* ...of which the first ticks show his hurt frame */
#define T_NEVE_WALK    30     /* Neve beaten: she slumps, and after this Kaela walks over to her by herself */
#define T_NEVE_STAY    60     /* ...then stands by her this long before the story goes on */

#define PLAYER_W 18
#define PLAYER_H 54
#define ENEMY_W 28
#define ENEMY_H 44
#define FLYER_W 28
#define FLYER_H 28
#define BOSS_W 40
#define BOSS_H 56
#define SHOT_W 12
#define SHOT_H 12
/* sword hit box, relative to the front edge of Kaela's box */
#define SLASH_W 32
#define SLASH_H 36
#define SLASH_IN 4
#define SLASH_Y 8

#define MAX_ENEMIES 12
#define MAX_SHOTS 16          /* the Wind Harpy's feathers alone can be 12 */
#define ROOM_W_MAX 120
#define ROOM_MAX (120 * 16)  /* tiles in the biggest room */
#define VIEW_H (SCREEN_H - HUD_H) /* rooms stack this far apart: row 0 hides under the HUD and is the row above's last */

/* Tiles (Tiled GIDs) Kaela can break open, and what opens them (GP_* bits) */
#define TILE_CRATE   17     /* any sword, the dash */
#define TILE_THORN   18     /* fire: the Fireblade's edge, fire magic, the dash */
#define TILE_CRACK   19     /* the flame dash */
#define TILE_BARRIER 20     /* a wall of fire: the water wave */
#define GP_SWORD 1
#define GP_FIRE  2
#define GP_DASH  4
#define GP_WATER 8
/* the regions, as in theme_order (levels/campaign.json) */
enum { TH_VILLAGE, TH_FOREST, TH_CAVE, TH_MOUNTAIN, TH_CITY, TH_ICE, TH_KEEP };
#define GATE_BOSS 2           /* Level.gate: a boss waits beyond it */
#define FLOOR_ROWS 3          /* the rows of ground at the bottom of a boss's arena */
#define BOSS_KIND 10          /* a boss: spawn kind BOSS_KIND + B_* (below it the grunts: 0 a walker, 1 a flyer) */
/* Pickups: spawn kind PICKUP_KIND + type + 4 * id (id: bit in Game.taken) */
#define PICKUP_KIND 20
#define ALTAR_SLOT 27        /* px above the Fireblade pickup's top: where its blade goes into the altar's stone */
#define SHRINE_TOP 26       /* px above the scroll's or the tome's pickup top: the top of the stone it lies on */
enum { PU_HEART, PU_BLADE, PU_DASH, PU_SPIN };
/* Villagers: spawn kind NPC_KIND + who. Fire beside one talks (the shopkeeper opens his shop) */
#define NPC_KIND 200
enum { NPC_SHOP, NPC_OLD, NPC_YOUNG };
#define NPC_W 24
#define NPC_H 52
#define NPC_REACH 36          /* px between her box and a villager's within which fire talks */
#define T_TALK 175            /* ticks a villager's words stay up */
/* the shop (MODE_SHOP): what he sells, cursor UP/DOWN, FIRE buys */
enum { SHOP_LIFE, SHOP_POTION, SHOP_BLADE, SHOP_LEAVE, NUM_SHOP };
enum { SM_NONE, SM_BOUGHT, SM_POOR, SM_FULL };   /* Game.shop_msg: what the last press did */
#define PRICE_LIFE   100
#define PRICE_POTION 150
#define PRICE_BLADE  200      /* x the blade's next level */
#define MAX_LIVES    8      /* extra lives */
#define MAX_BLADE    2

/* Kaela animation frames (columns of art/kaela/kaela.png) */
enum { KF_IDLE0, KF_IDLE1, KF_RUN0, KF_JUMP = 8, KF_FALL, KF_SLASH0, KF_SLASH1, KF_SLASH2, KF_HURT,
       KF_THRUST0, KF_THRUST1, KF_THRUST2,       /* the combo's second blow, a thrust (and the flame dash) */
       KF_CLEAVE0, KF_CLEAVE1, KF_CLEAVE2,       /* its third, an overhead cleave */
       KF_ROLL0 = KF_CLEAVE2 + 7,  /* (six cells are empty) */
       KF_CAST = KF_ROLL0 + 4,
       KF_BODY,                                  /* 31 frames in 128x96 cells; the climb sheet's follow */
       KF_LEDGE0 = KF_BODY, KF_LEDGE1, KF_CLIMB0, KF_CLIMB1, KF_CLIMB2,
       KF_LAND_HARD,                             /* 128x96 cells again: a hard landing, a deep crouch with a hand down */
       KF_VAULT0, KF_VAULT1,                     /* a running vault: legs swinging over, then coming down beyond */
       KF_SKID,                                  /* stopping from a run, leaning back on the front foot */
       KF_ASLASH,                                /* a rising slash in the air, the blade swept up overhead */
       KF_PLUNGE,                                /* plunging, the blade pointed straight down below her feet */
       KF_LUNGE,                                 /* the flame dash: low and long, the whole blade out in front */
       KF_TUMBLE0,                               /* a tight tumble, four quarter turns (the roll's middle) */
       KF_COUNT = KF_TUMBLE0 + 4,
       KF_FALLEN = KF_ROLL0 + 1,                 /* dead, face down on the ground (a cell the roll no longer uses) */
       KF_DUCK = KF_ROLL0 + 3 };                 /* low, the blade in front: the roll's last frame */
#define KF_CLIMB_FRAME(f) ((f) >= KF_LEDGE0 && (f) <= KF_CLIMB2)
/* Enemy frames (art/mobs: a walk or flap cycle of 6, attack wind-up and strike, hurt, two dying) */
enum { EF_WALK0, EF_ATK0 = 6, EF_ATK1, EF_HURT, EF_DIE0, EF_DIE1 };
/* a grunt's attack (Enemy.ai): it sees her close in front, winds up, strikes (a lunge), then waits */
enum { GA_WALK, GA_WINDUP, GA_STRIKE };
/* what each grunt does when it attacks (grunt_attacks[], per region: walker a, walker b, flyer) */
enum { GK_SWING,          /* a weapon blow in front of it: a hit box while it strikes */
       GK_HEAVY,          /* a slow, big two-handed blow that reaches further */
       GK_CHARGE,         /* head down, it rushes her: the hit box goes with it */
       GK_THROW,          /* stops and throws (a knife straight, a spear in an arc) from further off */
       GK_CAST,           /* stops and sends a bolt of magic at her */
       GK_DIVE,           /* a flyer: hangs, then dives at her */
       GK_SPIT };         /* a flyer: hangs, then shoots at her */
#define T_GRUNT_STRIKE 10
#define T_GRUNT_HIT    6      /* ticks of the strike its blow can hurt her */

enum { PS_NORMAL, PS_SLASH, PS_HURT, PS_ROLL, PS_CAST, PS_LEDGE, PS_CLIMB, PS_DASH, PS_LOWER, PS_VAULT, PS_LAND,
       PS_CHARGE, PS_RISE, PS_PLUNGE, PS_SPIN, PS_DEAD };
enum { ES_OFF, ES_ALIVE, ES_DYING, ES_NPC };   /* ES_NPC: a villager (blows and shots pass him by) */
enum { ET_WALKER, ET_FLYER, ET_BOSS, ET_NPC };
enum { B_ORC, B_TREE, B_ROCK, B_WIND, B_STORM, B_SISTER, B_WARLOCK, NUM_BOSSES };
enum { BA_MOVE, BA_TELE, BA_ACT, BA_RECOVER, BA_ROAR, BA_STUN };   /* Enemy.ai of a boss */
enum { PA_A, PA_B, PA_C };                /* Enemy.atk of the painted bosses: which of their attacks (bosses.inc.c) */
/* A boss's sheet (art/mobs): the same 12 frames for every one of them. */
enum { BF_WALK0, BF_ROAR = 4, BF_HURT, BF_WIND_A, BF_HIT_A, BF_WIND_B, BF_HIT_B, BF_DOWN, BF_DEAD };
/* shot types = columns of art/common/projectiles.png */
enum { SH_FIRE, SH_ICE, SH_ROCK, SH_WIND, SH_BOLT, SH_SHARD, SH_ORB, SH_MARK, SH_VINE, SH_WATER, SH_SPARK, SH_EMBER,
       SH_HEART, SH_BLADE, SH_SCROLL, SH_TOME,   /* pickups: SH_HEART + PU_* */
       SH_GEM };                          /* a jewel dropped by a grunt or a crate: its payload in gold */
/* The bosses' shots have their own, bigger pictures (tools/art/mobs/shots.py), about 22 px across: a sheet a region,
 * "shots_<region>", with only what its boss throws. The box stays SHOT_W x SHOT_H. */
enum { SF_FIRE, SF_ROCK, SF_ROLL, SF_WIND, SF_BOLT, SF_SHARD, SF_SHARD_DOWN, SF_SHARD_UP, SF_SHARD_FALL, SF_SHARD_RISE,
       SF_ORB, SF_ORB_LOW, SF_MARK, SF_MARK_SKY, SF_VINE, NUM_SF = SF_VINE + 5 };     /* (five lengths of root) */
#define SHOT_VINE_STEP 14     /* px of rise from one to the next */
enum { MODE_TITLE, MODE_CARD, MODE_PLAY, MODE_END, MODE_MAP, MODE_OVER, MODE_SHOP, MODE_MENU };
/* stage kinds and reward bits (levels/campaign.json) */
enum { STAGE_TITLE, STAGE_CARD, STAGE_LEVEL, STAGE_END, STAGE_CREDITS };
#define RW_HEAL  1          /* (no effect: she is healed at the start of every level) */
#define RW_MAXHP 2
#define RW_FIRE  4
#define RW_ICE   8
#define RW_INLINE 16      /* a card shown in the middle of the level before it (a pickup's), then play goes on */

typedef struct {
    int x, y, vx, vy;      /* 1/16 px */
    int w, h;              /* px */
    int on_ground;
} Body;

typedef struct {
    Body b;
    int facing;            /* 1 right, -1 left */
    int state, timer;
    int coyote, jump_buf;
    int hp, invuln;
    int hit_mask;          /* enemies already hit by the current slash */
    int combo;
    int skid;              /* ticks left of the skid frame, after letting go of a run */
    int anim_acc;
    int frame;             /* KF_* */
    int visible;
    int ledge_x, ledge_y;  /* px: the wall face and top of the ledge she holds */
    int ledge_cd;          /* ticks before she can grab again after letting go */
    int m_down, m_fwd, m_dir; /* motion input: ticks left since down, since forward after it */
    int top_y;             /* px: the top of her arc since she left the ground (hard landings) */
    int roll_buf;          /* ticks left of a DOWN press that rolls the next landing out */
    int tap_dir, tap_t;    /* the dash's double tap: the first tap's direction, ticks left for the second */
    int m_dp, m_fwd2, m_fdir; /* the rising strike's motion: ticks left since forward then down; since forward alone */
    int fast;              /* sprinting: a double tap held (T_FAST_RUN) */
    int touch_safe;        /* ticks left in which touching an enemy does no harm: after a bounce, a roll, a dash */
    int hold;              /* ticks fire has been held for the whirlwind cut (T_SPIN_CHARGE) */
    int spin_face;         /* the way she faced as the spin began (she turns round in it) */
    int atk_buf;           /* ticks left of a remembered press of fire (T_ATK_BUF) */
    int dodge, dodge_dir;  /* ticks left of a remembered dodge (T_DODGE_BUF), and its way */
    int rest;              /* ticks before she can dodge again (T_ROLL_REST) */
    int down_t;            /* ticks left for a second tap of DOWN: she drops through the plank she stands on */
    int dip;               /* ticks left of a landing's bent knees (T_LAND_DIP) */
} Player;

/* Effects (only looks; the front ends draw them in Kaela's sprite colours, art/fx/fx.png) */
enum { FX_EMBER, FX_CINDER, FX_SPARK, FX_FLAME, FX_DROP, FX_FROST, FX_BURST };
#define MAX_FX 16
typedef struct {
    int type, life, t;     /* FX_*, ticks left, ticks lived */
    int x, y, vx, vy;      /* 1/16 px, the middle */
} Effect;

typedef struct {
    Body b;
    int type, boss;        /* ET_*, B_* (a villager: NPC_*) */
    int state, facing, hp, max_hp, hurt, timer;
    int ai, ai_t, atk, phase2;
    int parts;             /* the golem: boulders of his armour left (GOLEM_PARTS at first) */
    int struck;            /* blows that told: since the orc last charged, the storm lord last let go; the warlock blinks away after one */
    int home_x, home_y;
    int frame;             /* EF_* or a boss's BF_* */
    int visible;
    int spawn;             /* its index in the room's spawn list (Game.gone) */
} Enemy;

typedef struct {
    int active, type, hostile;
    int x, y, vx, vy;      /* 1/16 px, top-left of the 12x12 hit box */
    int life, payload, gravity;
} Shot;

/* Level data, generated from levels/ (Tiled .tmj) by tools/assets/build_assets.py */
typedef struct {
    int w, h;                       /* tiles */
    const unsigned char *tiles;     /* w*h tile numbers, 0 = empty, as (count, tile) runs */
    const unsigned char *coll;      /* per tile number: COLL_* */
    int player_x, player_y;         /* px, top-left of collision box */
    int num_spawns;
    const short *spawns;            /* triples: kind (0 walker, 1 flyer, BOSS_KIND + B_*...), x, y px */
    int exit_x;                     /* px; 0 = no way out here (boss arenas: beat the boss) */
    int theme;                      /* the region it is in: TH_* */
    int area, ox, oy;               /* rooms of one area connect: world px of local (0, HUD_H) */
    int open;                       /* 1: the left edge leads on to the next room, 2: the right edge */
    int num_gates;
    const short *gates;             /* triples: tile x, y, gate id (bit in Game.gates) */
    int gate, gate_x, gate_y;       /* the door drawn at the way out: 0 none, 1 exit, GATE_BOSS; px, its top-left */
} Level;

typedef struct {
    int kind, level, reward;
    int map;               /* cards: world map shown after the text, path to this stop; -1 none */
} Stage;

/* The credits (levels/credits.json, tools/levels/credits.py): rooms whose platforms are the names. The camera goes by itself, a
 * pixel a tick, and Kaela's part is a recording (tools/testing/credits_bot.c) played back: each room starts from the same
 * state every time, so it always comes out the same. */
typedef struct {
    int level;
    int stop;                       /* px the camera goes to; it waits there */
    int cue;                        /* the tick at which even the enemies beyond the screen come on */
    int end;                        /* ticks the room lasts */
    const unsigned short *moves;    /* runs: ticks << 6 | IN_*, 0 ends them */
} Credits;
extern const Credits game_credits[];
extern const int game_num_credits;
extern const short credits_note_at[];   /* pairs: the room and the tick from which each note is up; ends with room 99 */
extern const char *const credits_notes[];

/* The demos (levels/demos.json), shown in turn while the title is left alone: from a level's start, as it is the first
 * time she gets there, with a recording of her part (tools/testing/demo_bot.c). It holds only as long as the game plays
 * exactly as it did then: tools/testing/check_demos.sh says when it's time for a new one. */
typedef struct {
    int stage;
    const unsigned short *moves;    /* as Credits.moves; the demo ends with them */
} Demo;
extern const Demo game_demos[];
extern const int game_num_demos;

extern const Level game_levels[];
extern const Stage game_stages[];
extern const int game_num_stages;
extern const int game_num_levels;
extern const short game_pickup_card[4];   /* per PU_*: the stage of the card shown the moment she takes it, -1 none */

typedef struct {
    int mode, stage, mode_timer, serial;
    int level;             /* index into game_levels while playing */
    int max_hp, has_fire, has_ice, magic, magic_t;
    Player p;
    Enemy e[MAX_ENEMIES];
    int num_enemies;
    Shot s[MAX_SHOTS];
    int boss;              /* enemy slot of the boss, -1 if none */
    int clear_t;
    int cam_x;             /* px */
    int cam_look;          /* px the camera looks ahead (CAM_LOOK, eased over as she turns) */
    int prev_input;
    int tick;
    int deaths;
    int play_ticks;        /* time spent in levels, for the ending */
    int hitstop;           /* ticks the action freezes on a hit */
    int shake;             /* ticks of screen shake (the front ends draw it) */
    int check_x, check_y;  /* checkpoint in px, in room check_level, reset per stage */
    int check_level;
    int has_dash;
    int has_spin;          /* the swordmaster's tome: hold fire, let go, the whirlwind cut */
    int gates[4];          /* gates broken open in this area (bits by gate id) */
    int taken;             /* pickups collected (bits by pickup id) */
    int card_ret;          /* a pickup's card on show mid-level: the level's stage to go back to */
    unsigned char room[ROOM_MAX];   /* the room's tiles, as broken open so far */
    unsigned char above[ROOM_W_MAX + 2], below[ROOM_W_MAX + 2];     /* the solid tiles past its top and bottom edge, in
                            * the rooms there: a byte a column (from the one left of the room), bit n is n tiles further out */
    int warned;            /* the rumble near a boss gate was felt (once a stage) */
    int lift;              /* 1 from jumping up into the room above till the top of her arc: the jump is not cut short */
    int safe;              /* ticks after a screen flip that nothing can hurt her (she sees the room first) */
    int sfx;               /* SFX_* bits raised during the last tick, for the front ends */
    Effect fx[MAX_FX];
    int fx_next, fx_seed;  /* the oldest effect (the next one replaced); the effects' own random numbers */
    int potion;            /* a revive potion (bought in a shop, one at a time): when she dies she may drink it (ask) */
    int dead_t;            /* PS_DEAD: ticks since she came down, or fell out of the world */
    int ask, ask_t;        /* "revive potion?" is up after her death: ASK_*, ticks since fire was last pressed */
    int blade;             /* sword upgrades bought (MAX_BLADE): each adds 1 to her sword's blows */
    int talk, talk_t;      /* the villager (NPC_*) whose words are up, and ticks left of them */
    int shop_cur, shop_msg;  /* MODE_SHOP: the item the cursor is on, SM_* */
    int gold;              /* jewels picked up, to spend in the villages' shops (MAX_GOLD) */
    int lives;             /* extra lives left: a death with none is a game over, then a continue from the level's start (or its second half) */
    int inf_lives;         /* the title screen's cheat: deaths cost no life */
    int cheat_pos;         /* how much of the cheat's sequence has been pressed on the title */
    unsigned int seen[4];  /* rooms (levels) she has been in this game, a bit each: the pause map */
    int gone_id[MAX_GONE], gone_t[MAX_GONE], gone_next;   /* grunts killed: room * 64 + spawn + 1, play_ticks then */
    int stop_press;        /* buttons pressed during an impact freeze, handed on after it */
    int ret_stage;         /* back in a village to shop (game_go_village): the stage she goes back to, 0 none */
    int ret_level, ret_x, ret_y, ret_gates[4];   /* ...and where in it: the room, px, the gates broken there */
    int credits;           /* the credits' room + 1, 0 not in them; */
    int credits_t;         /* ticks in it, */
    int credits_menu;      /* opened from the start menu: back to it after them */
    int demo;              /* the demo playing + 1, 0 none; */
    int demo_t;            /* ticks in it; */
    int demo_next;         /* the one whose turn it is */
    int idle;              /* ticks the title and its menu have been left alone */
    const unsigned short *tape;       /* a recording that plays her (the credits', a demo's), from the run it is at, */
    int tape_left, tape_in, tape_prev;    /* ticks left of the run before that, its input; last tick's input */
    int over_cur;          /* game over: the choice the cursor is on (OV_*) */
    int skill;             /* the way she plays (SKILL_*); Standard till the menu says otherwise */
    int menu_page, menu_cur;   /* MODE_MENU: MENU_*, the choice the cursor is on */
    int half;              /* Standard, Old School: the last of her max_hp hearts is only a half (it still takes a whole blow) */
    int continues;         /* Old School: continues left */
    int carry;             /* Old School: the hearts she takes on into the next level, 0 = all of them */
    int ease, ease_level;  /* Story: how often the boss of that room has felled her (MAX_EASE) */
} Game;

void game_init(Game *g);
/* Sound events (bit numbers; names match audio/sfx/<name>.raw, same order) */
enum { SFX_SLASH, SFX_SLASH_HIT, SFX_ENEMY_DIE, SFX_PLAYER_HURT, SFX_PLAYER_DIE, SFX_JUMP, SFX_LAND,
       SFX_ROLL, SFX_FIRE_CAST, SFX_ICE_CAST, SFX_BOSS_TELEGRAPH, SFX_BOSS_HIT, SFX_BOSS_DIE,
       SFX_ROCK_SLAM, SFX_WIND_GUST, SFX_THUNDER, SFX_SHOT_HIT, SFX_PICKUP, SFX_CARD_ADVANCE, NUM_SFX };

void game_tick(Game *g, int input);
void game_warp(Game *g, int stage);
/* back to a village to shop: the stage of the last village she passed, or -1 (none behind her, or in one now).
 * From the pause screen (during play) and game over; game_go_village takes her there, and its way out leads
 * back to where she was (the checkpoint; from game over, the continue). */
int game_village(const Game *g);
/* is this choice (OV_*) on game over's list now? */
int game_over_has(const Game *g, int choice);
void game_go_village(Game *g);
/* on from a game over; at_boss: a boss she fell to is fought again at once, without the level before him (the arcade's) */
void game_continue(Game *g, int at_boss);
/* the credits, from the start menu or after THE END; fire leaves them */
void game_open_credits(Game *g);
/* the note across the top now (credits_notes), -1 none */
int game_credits_note(const Game *g);
/* a demo now, whatever is on (the title starts them by itself after T_DEMO_WAIT); any press ends it, fire at the menu */
void game_start_demo(Game *g, int n);
/* time for a demo's own words across the top ("DEMO  PRESS FIRE"), in place of the HUD? They come and go */
int game_demo_note(const Game *g);
/* which picture (SF_*) a shot has in a boss's arena; -1 the small ones (projectiles.png, by type) */
int game_shot_frame(const Game *g, const Shot *s);
/* the golem's armour: where boulder k (0 crown, 1 back shoulder, 2 front shoulder, 3 hip) sits, px, its middle */
#define GOLEM_PARTS 4
void game_chunk_pos(const Enemy *e, int k, int *x, int *y);
/* points along the Fireblade in each frame (KF_*): 4 [x, y] from her box's top left, facing right; x -1 = none */
extern const signed char kaela_blade[];

#endif

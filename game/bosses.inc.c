/* The other bosses, and what every enemy does in a tick.
 *
 * The other bosses go by one plan (they stalk or hover; a wind-up, then the blow; a pause); with half their
 * health gone they roar (no blow hurts them meanwhile), then come on quicker and fiercer. Each has a trick to him: a
 * way through that leaves him stunned (BA_STUN), when touching him is safe and her blows bite deeper (boss_open).
 *   tree:    A a root slam (a blow in front; roots burst up under her), B a seed spit (arcing seeds), C a sweep: roots
 *            run along the floor to the wall (in phase 2, and back). Over them, and his arms are stuck in the ground
 *   rock:    A a boulder throw, B a stomp (rocks run along the ground; stones fall from the roof in phase 2). His
 *            armour takes the edge off her blade, but a stone struck back at him breaks a boulder clean off
 *   wind:    A a swoop through where she stands; if it misses he ploughs into the ground, B a gale that pushes her
 *            back, feathers on the wind. He hovers out of the sword's reach from the floor
 *   storm:   A bolts from the sky (each marked first): the one aimed at her, lured onto him, fells him, B storm orbs.
 *            He hangs over her; three blows fill him with lightning, and after a warning he lets it go all round him
 *            (not in Story), so she strikes and gets clear. His own bolt draws it off
 *   sister:  A a dash (a wall stuns her, and so does a blade that meets it), B ice shards. While she circles she
 *            turns every blow aside, and answers it. In phase 2 she may dash straight back
 *   warlock: A an orb volley (struck back, an orb staggers him), B a spell of another element each time (bolts, which
 *            can be lured, gusts, ice); he blinks away after, and whenever he's struck */
static const unsigned char pb_tele[NUM_BOSSES][4] = {   /* wind-up ticks: A, B, then A, B in phase 2 */
    { 0, 0, 0, 0 }, { 40, 34, 32, 28 }, { 32, 28, 24, 26 }, { 26, 20, 18, 14 },
    { 30, 26, 20, 18 }, { 28, 22, 22, 18 }, { 22, 24, 18, 18 } };
static const unsigned char pb_rest[NUM_BOSSES][2] = {   /* the pause after a blow, per phase */
    { 0, 0 }, { 30, 26 }, { 28, 20 }, { 24, 16 }, { 26, 18 }, { 18, 12 }, { 20, 16 } };
static const unsigned char pb_wait[NUM_BOSSES][2] = {   /* longest stalk before an attack, per phase */
    { 0, 0 }, { 56, 36 }, { 60, 40 }, { 48, 32 }, { 48, 30 }, { 40, 26 }, { 48, 36 } };
static const unsigned char pb_speed[NUM_BOSSES][2] = {
    { 0, 0 }, { 6, 8 }, { 6, 9 }, { 20, 26 }, { 14, 18 }, { 20, 26 }, { 0, 0 } };
static const unsigned char pb_stun[NUM_BOSSES][2] = {   /* how long he stands stunned */
    { 0, 0 }, { 70, 54 }, { 64, 48 }, { 64, 48 }, { 84, 66 }, { 44, 36 }, { 60, 46 } };
static const signed char ring_vx[8] = { 56, 40, 0, -40, -56, -40, 0, 40 };
static const signed char ring_vy[8] = { 0, 40, 56, 40, 0, -40, -56, -40 };

#define STORM_BLOWS 3   /* the blows the storm lord takes before he lets the lightning go (more: easier to stand and strike at) */
#define STORM_REACH 28  /* how far to his sides it strikes */
#define T_SWOOP 20      /* ticks of the Wind Harpy's swoop down */

/* shots out of (x, y) in 8 directions (every other one if n is 4) */
static void pb_ring(Game *g, int type, int x, int y, int n)
{
    int i;
    for (i = 0; i < 8; i += 8 / n) spawn_shot(g, type, x - SHOT_W / 2, y, ring_vx[i], ring_vy[i], 1, 60, 0);
}

/* a blow's hit box in front of the body, reach px long; low, it only sweeps the ground (she can jump it) */
static void pb_blow(Game *g, Enemy *e, int reach, int low)
{
    Player *p = &g->p;
    int bx = e->facing > 0 ? (e->b.x >> 4) + e->b.w : (e->b.x >> 4) - reach;
    if (p->invuln == 0 && overlap(bx, (e->b.y >> 4) + (low ? e->b.h - 20 : 8), reach, low ? 20 : e->b.h - 8, p->b.x >> 4, p->b.y >> 4, PLAYER_W, p->b.h))
        hurt_player(g, (e->b.x >> 4) + e->b.w / 2);
}

/* a root is coming up at x, marked on the floor; or, when she is up at a platform's height and there is one over x, on its
 * planks, which sprout it (she can't sit the treant out up there) */
static void pb_root(Game *g, int x, int life, int what)
{
    int ty = L->h - FLOOR_ROWS, up = ((g->p.b.y >> 4) + g->p.b.h - 4 + TILE - 1) >> 4, i;       /* the first row not over her feet */
    for (i = ty - 1; i > 1 && i >= up; i--) if (coll_at(x >> 4, i) == COLL_ONEWAY) { ty = i; break; }
    spawn_shot(g, SH_MARK, x - SHOT_W / 2, ty * TILE - SHOT_H, 0, 0, 1, life, what);
}

/* things marked on the floor at x, x - d and x + d (and x - 2d, x + 2d when five) that burst after life ticks */
static void pb_marks(Game *g, int x, int d, int n, int life, int what)
{
    static const signed char at[5] = { 0, -1, 1, -2, 2 };
    int i;
    for (i = 0; i < n; i++) {
        int mx = x + at[i] * d, l = life + ((i + 1) >> 1) * 10;
        if (what != SH_BOLT) pb_root(g, mx, l, what);
        else                                /* lightning is marked up in the sky it comes from */
            spawn_shot(g, SH_MARK, mx - SHOT_W / 2, HUD_H + 4, 0, 0, 1, l, i ? what : what | MARK_AIMED);
    }
}

/* two stones roll away from the golem's feet, one each way */
static void rolling_stones(Game *g, const Enemy *e)
{
    int ex = mid_x(&e->b), y = (e->b.y >> 4) + e->b.h - SHOT_H;
    spawn_shot(g, SH_ROCK, ex - SHOT_W, y, -44, 0, 1, 70, 0);
    spawn_shot(g, SH_ROCK, ex, y, 44, 0, 1, 70, 0);
}

/* his next attack (PA_*), gap px from her */
static int pb_choose(Enemy *e, int gap)
{
    int alt = e->timer & 1 ? PA_B : PA_A, third = e->timer % 3;
    e->timer++;                                 /* (while he lives: the attacks he has made) */
    if (e->boss == B_TREE) return third == PA_C ? PA_C : gap < 48 ? PA_A : third;
    if (e->boss == B_ROCK) return gap < 16 ? PA_B : alt;
    if (e->boss == B_SISTER) return gap < 40 ? PA_A : alt;
    return alt;
}

/* the treant's roots come up under her and either side; between her and the far one (away from him) a gap is always
 * left. In phase 2 they run out from his feet too, never into the gap. */
static void tree_slam(Game *g, const Enemy *e)
{
    int px = mid_x(&g->p.b), ex = mid_x(&e->b), d = e->phase2 ? 64 : 56, i, x;
    int gap = px + (px >= ex ? 1 : -1) * d / 2;         /* the gap's middle */
    g->shake = 10; g->sfx |= 1 << SFX_ROCK_SLAM;
    pb_marks(g, px, d, 3, 30, SH_VINE);
    if (!e->phase2) return;
    for (i = 1; i <= 3; i++) {
        x = ex + e->facing * 40 * i;
        if (x <= gap - 34 || x >= gap + 34) pb_root(g, x, 12 + 6 * i, SH_VINE);
    }
}

/* the Wind Harpy's swoop: down through where she stands */
static void harpy_swoop(Game *g, Enemy *e)
{
    Body *b = &e->b;
    int dy = ((g->p.b.y >> 4) + g->p.b.h) - ((b->y >> 4) + b->h);
    g->sfx |= 1 << SFX_WIND_GUST;
    if (dy < 0) dy = 0;
    b->vy = dy * 16 / T_SWOOP;
    b->vx = (mid_x(&g->p.b) - mid_x(b)) * 16 / T_SWOOP;
    if (b->vx > 96) b->vx = 96;
    if (b->vx < -96) b->vx = -96;
}

/* Neve's dash along the ground; Kaela up on a ledge: a leaping slash */
static void neve_dash(Game *g, Enemy *e)
{
    const Body *pb = &g->p.b;
    e->b.vx = e->facing * (e->phase2 ? 104 : 92);
    if (pb->on_ground && (pb->y >> 4) + pb->h < (e->b.y >> 4) + e->b.h - 32) {
        e->b.vy = -112;
        e->b.vx = e->facing * 40;
    }
    g->sfx |= 1 << SFX_SLASH;
}

/* the warlock's spell, of another element each time: lightning, a gust (in warlock_act), ice */
static void warlock_spell(Game *g, const Enemy *e)
{
    int ph = e->phase2, element = (e->timer >> 1) % 3;
    g->sfx |= 1 << SFX_FIRE_CAST;
    if (element == 0) pb_marks(g, mid_x(&g->p.b) + ((g->p.b.vx * 5) >> 2), 64, ph ? 5 : 3, 20, SH_BOLT);   /* where she is running to */
    else if (element == 2) pb_ring(g, SH_SHARD, mid_x(&e->b), (e->b.y >> 4) + 20, ph ? 8 : 4);
}

/* the blow lands (the first tick of BA_ACT) */
static void pb_start(Game *g, Enemy *e)
{
    int k = e->boss, a = e->atk;
    if (k == B_TREE && a == PA_A) tree_slam(g, e);
    else if (k == B_ROCK && a == PA_B) {
        g->shake = 14; g->sfx |= 1 << SFX_ROCK_SLAM;
        rolling_stones(g, e);
        if (e->phase2) things_fall(g);
    } else if (k == B_WIND && a == PA_A) harpy_swoop(g, e);
    else if (k == B_STORM && a == PA_A) {
        g->sfx |= 1 << SFX_THUNDER;
        pb_marks(g, mid_x(&g->p.b), 72, e->phase2 ? 5 : 3, 28, SH_BOLT);
    } else if (k == B_SISTER && a == PA_A) neve_dash(g, e);
    else if (k == B_WARLOCK && a == PA_B) warlock_spell(g, e);
}

/* While the blow runs, a function a boss. Each returns 1 when it is over, 2 when it leaves him stuck (stunned). */

static int tree_act(Game *g, Enemy *e)
{
    int ph = e->phase2, t = e->ai_t, ex = mid_x(&e->b), vx;
    if (e->atk == PA_A) {
        if (t <= 6) pb_blow(g, e, 36, 0);
        return t >= 24;
    }
    if (e->atk == PA_C) {                       /* the sweep: a root every 5 ticks, 32 px on, to the wall (and back) */
        int n = (e->facing > 0 ? L->w * TILE - TILE - ex : ex - TILE) / 32, i = (t - 1) / 5;
        if (t == 1) { g->shake = 10; g->sfx |= 1 << SFX_ROCK_SLAM; }
        if (t <= 6) pb_blow(g, e, 28, 1);
        if (i >= (ph ? 2 * n : n)) return 2;
        if ((t - 1) % 5 == 0) {
            if (i >= n) i = 2 * n - 1 - i;
            pb_root(g, ex + e->facing * (36 + 32 * i), 18, SH_VINE | MARK_AIMED);
        }
        return 0;
    }
    if (t == 1 || t == 11 || (ph && t == 21)) {         /* seeds, falling short of her, on her and beyond */
        vx = (mid_x(&g->p.b) - ex) >> 1;
        vx = t == 1 ? vx : t == 11 ? vx * 3 / 4 : vx * 5 / 4;
        spawn_shot(g, SH_ROCK, ex + e->facing * 16 - SHOT_W / 2, (e->b.y >> 4) + 8, vx, -90, 1, 90, 0);
    }
    return t >= (ph ? 30 : 24);
}

static int golem_act(Game *g, Enemy *e)
{
    int t = e->ai_t, x = mid_x(&e->b), y = (e->b.y >> 4) - 8, vx = (mid_x(&g->p.b) - x) >> 1;
    if (e->atk == PA_B) {
        if (t <= 6) pb_blow(g, e, 28, 1);
        return t >= 26;
    }
    if (t == 1) {
        g->sfx |= 1 << SFX_ROCK_SLAM;
        spawn_shot(g, SH_ROCK, x - SHOT_W / 2, y, vx, -96, 1, 100, 0);
        if (e->phase2) {
            spawn_shot(g, SH_ROCK, x - SHOT_W / 2, y, vx * 3 / 5, -104, 1, 100, 0);
            spawn_shot(g, SH_ROCK, x - SHOT_W / 2, y, vx * 7 / 5, -88, 1, 100, 0);
        }
    }
    return t >= 24;
}

/* two feathers or shards of ice from (x, y), a little above vy and a little below */
static void two_shards(Game *g, int x, int y, int vx, int vy, int spread, int life)
{
    spawn_shot(g, SH_SHARD, x, y, vx, vy - spread, 1, life, 0);
    spawn_shot(g, SH_SHARD, x, y, vx, vy + spread, 1, life, 0);
}

static int harpy_act(Game *g, Enemy *e)
{
    Body *b = &e->b;
    Player *p = &g->p;
    int ph = e->phase2, t = e->ai_t, x = mid_x(b), y = (b->y >> 4) + 20, vx, vy;
    if (e->atk == PA_A) {
        if (t == T_SWOOP) {
            if (p->invuln > 0) b->vy = -b->vy;      /* he got her: up again */
            else {                                  /* he didn't: along the ground on his breast */
                b->vy = 0; g->shake = 12; g->sfx |= 1 << SFX_ROCK_SLAM;
                if (ph) {
                    spawn_shot(g, SH_SHARD, x, y, -56, -16, 1, 70, 0);
                    spawn_shot(g, SH_SHARD, x, y, 56, -16, 1, 70, 0);
                }
            }
        }
        if (t > T_SWOOP && b->vy == 0) { b->vx = toward_zero(b->vx, 6); return t >= T_SWOOP + 12 ? 2 : 0; }
        if (t >= 2 * T_SWOOP) { b->vy = 0; b->vx = 0; return 1; }
        return 0;
    }
    /* the gale: it pushes her back as long as he beats his wings, and feathers come down it at her */
    vy = ((p->b.y >> 4) + 20 - y) / 3;
    if (t % 16 == 1) g->sfx |= 1 << SFX_WIND_GUST;
    if (t >= 6 && p->state != PS_LEDGE && p->state != PS_CLIMB) {
        int px = mid_x(&p->b);
        vx = p->b.vx;
        p->b.vx = e->facing * 16;
        move_x(&p->b);
        p->b.vx = vx;
        if (t % 5 == 0) spawn_fx_r(g, FX_FROST, px - e->facing * 60, (p->b.y >> 4) + 4, e->facing * 80, 15, -4, 7, 16);
    }
    if (t == 14 || t == 38) two_shards(g, x, y, e->facing * 56, vy, 14, 90);
    if (ph && t == 58) spawn_shot(g, SH_SHARD, x, y, e->facing * 48, vy, 1, 90, 0);
    return t >= (ph ? 76 : 56);
}

/* orbs at her, one after another (the storm lord's, the warlock's); over after the last */
static int throw_orbs(Game *g, const Enemy *e, int y, int speed)
{
    const Body *pb = &g->p.b;
    int ph = e->phase2, t = e->ai_t, x = mid_x(&e->b);
    if (t == 1 || t == 13 || (ph && t == 25))
        spawn_shot(g, SH_ORB, x - SHOT_W / 2, y, sign_of(mid_x(pb) - x) * speed, ((pb->y >> 4) - (e->b.y >> 4)) >> 2, 1, 120, 0);
    return t >= (ph ? 36 : 26);
}

static int storm_act(Game *g, Enemy *e)
{
    const Body *b = &e->b, *pb = &g->p.b;
    int t = e->ai_t, x = mid_x(b), y = b->y >> 4;
    if (e->atk == PA_A) return t >= 30;
    if (e->atk == PA_B) return throw_orbs(g, e, y + 20, 48);
    /* the lightning she struck into him: all round him, then flung out */
    if (t == 1) {
        g->shake = 10; g->sfx |= 1 << SFX_THUNDER;
        spawn_fx(g, FX_BURST, x, y + 36, 0, 0, 10);
        pb_ring(g, SH_ORB, x, y + 36, 4);       /* (eight make the A1200 late) */
    }
    if (t <= 8 && g->p.invuln == 0 && overlap((b->x >> 4) - STORM_REACH, y - 16, b->w + 2 * STORM_REACH, b->h + 48,
                                              pb->x >> 4, pb->y >> 4, PLAYER_W, pb->h)) hurt_player(g, x);
    return t >= 20;
}

static int neve_act(Game *g, Enemy *e)
{
    Body *b = &e->b;
    int x = mid_x(b), y = (b->y >> 4) + 20, dir = sign_of(mid_x(&g->p.b) - x);
    if (e->atk == PA_B) {
        if (e->ai_t == 1) {
            spawn_shot(g, SH_SHARD, x, y, e->facing * 64, 0, 1, 90, 0);
            two_shards(g, x, y, e->facing * 60, 0, 16, 90);
        }
        return e->ai_t >= 20;
    }
    if (e->ai_t < 30 && b->vx != 0) return 0;
    b->vx = 0;
    if (e->phase2 && !(e->timer & 1)) {         /* she turns on her heel and dashes back */
        e->timer++;
        e->facing = dir;
        boss_warns(g, e);
        e->ai_t = 2;
        spawn_shot(g, SH_SPARK, x + dir * (b->w / 2) - SHOT_W / 2, (b->y >> 4) + 8, 0, 0, 0, 10, 0);
        return 0;
    }
    if (e->phase2) two_shards(g, x, y, dir * 60, 0, 24, 90);    /* or flings ice back at her */
    return 1;
}

static int warlock_act(Game *g, Enemy *e)
{
    int ph = e->phase2, t = e->ai_t, dir = sign_of(mid_x(&g->p.b) - mid_x(&e->b));
    if (e->atk == PA_A) return throw_orbs(g, e, (e->b.y >> 4) + 12, 64);
    if ((e->timer >> 1) % 3 == 1 && (t == 1 || t == 17 || (ph && t == 33))) {   /* gusts, from the edge of the screen */
        g->sfx |= 1 << SFX_WIND_GUST;
        spawn_shot(g, SH_WIND, dir > 0 ? g->cam_x - 8 : g->cam_x + SCREEN_W - 8, (g->p.b.y >> 4) + 12 + (t >> 2), dir * 64, 0, 1, 120, 0);
    }
    return t >= (ph ? 44 : 34);
}

static int pb_act(Game *g, Enemy *e)
{
    switch (e->boss) {
    case B_TREE: return tree_act(g, e);
    case B_ROCK: return golem_act(g, e);
    case B_WIND: return harpy_act(g, e);
    case B_STORM: return storm_act(g, e);
    case B_SISTER: return neve_act(g, e);
    }
    return warlock_act(g, e);
}

/* the roar's burst (half his health gone) */
static void pb_roar(Game *g, Enemy *e)
{
    int k = e->boss, ex = mid_x(&e->b), ey = (e->b.y >> 4) + e->b.h / 2, px = mid_x(&g->p.b);
    g->shake = 16;
    if (k == B_TREE) pb_marks(g, ex, 64, 5, 26, SH_VINE);   /* five roots, with room between them */
    else if (k == B_ROCK) {
        rolling_stones(g, e);
        spawn_shot(g, SH_ROCK, px - SHOT_W / 2, HUD_H - 24, 0, 0, 1, 90, 0);
    } else if (k == B_STORM) pb_marks(g, px, 96, 3, 16, SH_BOLT);
    else pb_ring(g, k == B_WARLOCK ? SH_ORB : SH_SHARD, ex, ey, k == B_SISTER ? 4 : 8);
    g->sfx |= 1 << (k == B_STORM ? SFX_THUNDER : k == B_ROCK || k == B_TREE ? SFX_ROCK_SLAM : SFX_WIND_GUST);
}

/* the golem's armour: offsets from his feet (the middle of the bottom of his box), facing right */
static const signed char chunk_dx[GOLEM_PARTS] = { 4, -22, 24, -22 };
static const signed char chunk_dy[GOLEM_PARTS] = { -84, -64, -60, -34 };

void game_chunk_pos(const Enemy *e, int k, int *x, int *y)
{
    *x = (e->b.x >> 4) + e->b.w / 2 + e->facing * chunk_dx[k];
    *y = (e->b.y >> 4) + e->b.h + chunk_dy[k];
}

/* a boulder breaks off the golem: it tumbles away from her, he shrinks by it and staggers */
static void golem_crumble(Game *g, Enemy *e)
{
    int x, y, px = (g->p.b.x >> 4) + PLAYER_W / 2;
    game_chunk_pos(e, --e->parts, &x, &y);
    spawn_shot(g, SH_ROCK, x - SHOT_W / 2, y - SHOT_H / 2, x < px ? -36 : 36, -64, 1, 80, 0);
    spawn_fx(g, FX_BURST, x, y, 0, 0, 10);
    spawn_fx(g, FX_SPARK, x, y, 0, 0, 8);
    g->shake = 12; g->sfx |= 1 << SFX_ROCK_SLAM;
    e->b.x += 2 << 4; e->b.w -= 4;          /* the same middle, his feet where they were */
    e->b.y += 4 << 4; e->b.h -= 4;
    if (e->ai == BA_MOVE || e->ai == BA_RECOVER || e->ai == BA_TELE) { e->ai = BA_STUN; e->ai_t = 12; e->b.vx = 0; }
}

/* the warlock blinks: to the nearest spot a way off her */
static void blink_away(Game *g, Enemy *e)
{
    Body *b = &e->b;
    int px = (g->p.b.x >> 4) + PLAYER_W / 2, max_x = L->w * TILE - b->w - 32, best = b->x >> 4, near = 9999, i, s, d;
    e->struck = 0;
    for (i = 0; i < 3; i++) {
        s = 32 + i * ((max_x - 32) >> 1);
        d = s + b->w / 2 - px;
        if (d < 0) d = -d;
        if (d >= 88 && d < near) { near = d; best = s; }
    }
    if (best == (b->x >> 4)) return;
    spawn_shot(g, SH_SPARK, (b->x >> 4) + b->w / 2 - SHOT_W / 2, (b->y >> 4) + b->h / 2, 0, 0, 0, 12, 0);
    b->x = best << 4;
    spawn_shot(g, SH_SPARK, best + b->w / 2 - SHOT_W / 2, (b->y >> 4) + b->h / 2, 0, 0, 0, 12, 0);
    g->sfx |= 1 << SFX_FIRE_CAST;
}

/* the golem's armour: a boulder off at 7/8, 6/8, 5/8 and 3/8 of his health */
static void shed_armour(Game *g, Enemy *e)
{
    int eighths = (e->hp * 8 - 1) / e->max_hp, left;
    left = eighths < 3 ? 0 : eighths < 5 ? 1 : eighths - 3;
    while (e->parts > left) golem_crumble(g, e);
}

/* he stalks her, hovers near her, or circles her (gap: px between them) till it's time for a blow */
static void pb_stalk(Game *g, Enemy *e, int gap, int dir)
{
    Body *b = &e->b;
    int k = e->boss, sp = pb_speed[k][e->phase2], flies = boss_flies[k], px = mid_x(&g->p.b), ex = mid_x(b), x;
    e->facing = dir;
    if (flies) {
        if (k == B_STORM) x = px + (ex < px ? -40 : 40);        /* he hangs over her */
        else x = px + (px < (L->w * TILE) / 2 ? 96 : -96);
        b->vx = x > ex + 4 ? sp : x < ex - 4 ? -sp : 0;
    } else if (k == B_SISTER) b->vx = gap < 28 ? -dir * sp : gap > 64 ? dir * sp : 0;
    else b->vx = gap > 8 ? dir * sp : 0;
    e->frame = b->vx || flies ? BF_WALK0 + ((e->ai_t >> 3) & 3) : BF_WALK0;
    if ((gap < 40 && e->ai_t >= 16 && !flies && k != B_WARLOCK) || e->ai_t >= pb_wait[k][e->phase2]) {
        e->atk = pb_choose(e, gap);
        boss_warns(g, e);
        spawn_shot(g, SH_SPARK, ex + dir * (b->w / 2) - SHOT_W / 2, (b->y >> 4) + 8, 0, 0, 0, 10, 0);
    }
}

static void pb_wind_up(Game *g, Enemy *e, int dir)
{
    const unsigned char *tele = &pb_tele[e->boss][e->phase2 * 2];
    e->b.vx = 0;
    if (e->boss == B_STORM && e->atk == PA_C && (e->ai_t & 1) == 0) {   /* he crackles: sparks run round as far as it will reach */
        int k = (e->ai_t >> 1) & 7;
        spawn_fx(g, FX_SPARK, mid_x(&e->b) + ring_vx[k] * 3 / 4, (e->b.y >> 4) + e->b.h / 2 + 8 + ring_vy[k], 0, 0, 10);
    }
    if (e->boss != B_SISTER || e->atk != PA_A) e->facing = dir;         /* her dash's line is set as she crouches */
    e->frame = e->atk == PA_B ? BF_WIND_B : BF_WIND_A;
    if (e->ai_t >= (e->atk == PA_C ? tele[PA_A] + 6 : tele[e->atk]) + g->ease * T_EASE_TELE) {
        boss_turns(e, BA_ACT);
        pb_start(g, e);
    }
}

/* what being struck brings on, if he isn't in the middle of a blow of his own */
static void pb_answer(Game *g, Enemy *e)
{
    int idle = e->ai == BA_MOVE || e->ai == BA_RECOVER;
    if (e->boss == B_STORM) {
        /* too often, and he lets the lightning go (Story: never); his bolt lured onto him draws it off */
        if (e->ai == BA_STUN) e->struck = 0;
        if (idle && e->struck >= STORM_BLOWS && g->skill != SKILL_STORY) {
            e->struck = 0; e->atk = PA_C;
            boss_warns(g, e);
        }
    } else if (e->boss == B_WARLOCK && idle && e->struck && e->hurt <= T_BOSS_GUARD - T_BOSS_FLINCH - 3) blink_away(g, e);
}

/* a flyer's height: bobbing about its own, or the swoop; knocked out of the air it falls */
static int pb_fly(Game *g, Enemy *e)
{
    Body *b = &e->b;
    int y = b->y >> 4, dx = mid_x(&g->p.b) - mid_x(b), blocked;
    if (e->ai == BA_STUN) {
        fall(b);
        blocked = move_x(b);
        move_y(b);
        return blocked;
    }
    if (e->boss != B_WIND || e->ai != BA_ACT || e->atk != PA_A) {
        b->vy = ((g->tick >> 4) & 1) ? 6 : -6;
        if (y > e->home_y + 24) b->vy = -32;
        if (y < e->home_y - 24) b->vy = 6;
        /* crossing over her to its side: up, over her head */
        if (e->ai == BA_MOVE && b->vx && dx > -72 && dx < 72 && y > HUD_H + 4) b->vy = -16;
    }
    blocked = move_x(b);
    b->y += b->vy;
    return blocked;
}

static void painted_tick(Game *g, Enemy *e)
{
    Body *b = &e->b;
    int k = e->boss, flies = boss_flies[k], blocked, over;
    int dx = mid_x(&g->p.b) - mid_x(b), dir = sign_of(dx), gap = dx * dir - b->w / 2 - PLAYER_W / 2;
    if (e->state == ES_DYING) { boss_dies(e); return; }
    if (e->hurt > 0) e->hurt--;
    if (e->parts > 0) shed_armour(g, e);
    /* half his health gone (the golem: down to 3/8, his armour all gone) he roars */
    if (!e->phase2 && (k == B_ROCK ? e->hp * 8 <= e->max_hp * 3 : e->hp * 2 <= e->max_hp)) boss_rages(g, e);
    e->ai_t++;
    switch (e->ai) {
    case BA_ROAR:
        e->frame = BF_ROAR;
        b->vx = 0;
        if (!e->phase2 && e->ai_t == 0) { g->shake = 16; g->sfx |= 1 << SFX_BOSS_TELEGRAPH; }
        if (e->phase2 && e->ai_t == 24) pb_roar(g, e);
        if (e->ai_t >= T_BOSS_ROAR) boss_turns(e, BA_MOVE);
        break;
    case BA_MOVE: pb_stalk(g, e, gap, dir); break;
    case BA_TELE: pb_wind_up(g, e, dir); break;
    case BA_ACT:
        e->frame = e->atk == PA_B ? BF_HIT_B : BF_HIT_A;
        over = pb_act(g, e);
        if (over) boss_turns(e, over == 2 ? BA_STUN : BA_RECOVER);
        break;
    case BA_STUN:
        e->frame = k == B_TREE && e->atk == PA_C ? BF_HIT_A : BF_HURT;      /* (the treant: his arms stuck in the ground) */
        b->vx = 0;
        stun_stars(g, e);
        if (e->ai_t >= pb_stun[k][e->phase2]) boss_turns(e, BA_RECOVER);
        break;
    case BA_RECOVER:
        b->vx = toward_zero(b->vx, 8);
        e->frame = flies ? BF_WALK0 + ((e->ai_t >> 3) & 3) : BF_WALK0;
        if (e->ai_t >= pb_rest[k][e->phase2] + g->ease * T_EASE_REST) {
            boss_turns(e, BA_MOVE);
            if (k == B_WARLOCK && (e->atk == PA_B || e->phase2)) blink_away(g, e);  /* after a spell (any blow later) */
        }
        break;
    }
    boss_flinches(e);
    pb_answer(g, e);
    if (flies) blocked = pb_fly(g, e);
    else {
        fall(b);
        blocked = move_x(b);
        move_y(b);
    }
    if (blocked && k == B_SISTER && e->ai == BA_ACT && e->atk == PA_A) boss_hits_wall(g, e, 10);
}

static void boss_tick(Game *g, Enemy *e)
{
    if (e->boss == B_ORC) orc_tick(g, e);
    else painted_tick(g, e);
}

static void enemy_tick(Game *g, Enemy *e)
{
    if (e->state == ES_OFF) return;
    if (e->state == ES_NPC) {               /* a villager stands, breathes, and turns to her */
        e->facing = (g->p.b.x >> 4) + PLAYER_W / 2 < (e->b.x >> 4) + e->b.w / 2 ? -1 : 1;
        e->frame = ((g->tick + (int)(e - g->e) * 23) >> 5) & 1;
        return;
    }
    if (e->state == ES_DYING && e->type == ET_BOSS && e->boss == B_SISTER) {
        if (e->timer > 0) e->timer--;           /* Neve stays where she slumped, for the story to go on from */
        e->ai_t++;
        e->visible = 1;
    } else if (e->state == ES_DYING) {
        e->timer--;
        /* a boss holds its defeated pose, a grunt falls (two poses), then they blink out */
        e->visible = (e->type == ET_BOSS && e->timer > 24) || (e->type != ET_BOSS && e->timer > 8) || (e->timer & 2) != 0;
        if (e->timer <= 0) { e->state = ES_OFF; e->visible = 0; return; }
    }
    if (e->type == ET_WALKER) walker_tick(g, e);
    else if (e->type == ET_FLYER) flyer_tick(g, e);
    else {
        boss_tick(g, e);
        /* struck a moment ago, blows glance off: after the flinch he flickers */
        if (e->state == ES_ALIVE) e->visible = !(e->hurt <= T_BOSS_GUARD - T_BOSS_FLINCH && (e->hurt & 4));
    }
}

/* Neve beaten: a moment after she slumps, Kaela walks over to her by herself (the player's input is set aside);
 * beside her she turns to her and stands, and clear_t counts. */
static int neve_walk(Game *g, Enemy *e)
{
    Player *p = &g->p;
    int px = (p->b.x >> 4) + PLAYER_W / 2, ex = (e->b.x >> 4) + e->b.w / 2;
    int side = px < ex ? -1 : 1, reach = e->b.w / 2 + PLAYER_W / 2 + 4, dx;
    /* the near side, unless she slumped against a wall: then the other */
    if (ex + side * reach < TILE + PLAYER_W / 2 + 2 || ex + side * reach > L->w * TILE - TILE - PLAYER_W / 2 - 2) side = -side;
    dx = ex + side * reach - px;
    if (e->ai_t < 240 && dx > 8) return IN_RIGHT;
    if (e->ai_t < 240 && dx < -8) return IN_LEFT;
    if (p->state == PS_NORMAL && p->b.on_ground) {
        p->facing = -side;
        g->clear_t++;
    }
    return 0;
}

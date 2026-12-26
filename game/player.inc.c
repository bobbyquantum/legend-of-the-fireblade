/* Kaela: running, jumping, climbing, rolling, blows and spells */

/* room for her to stand up where she is, out of a roll or a duck? */
static int can_stand(const Body *b)
{
    return box_free(b->x >> 4, (b->y >> 4) + b->h - PLAYER_H, PLAYER_W, PLAYER_H);
}

static void set_height(Body *b, int h)
{
    b->y += (b->h - h) << 4; b->h = h;
}

/* the dodge roll: she tucks into a ball (a smaller box, low gaps let her through) */
static void start_roll(Game *g)
{
    Player *p = &g->p;
    p->state = PS_ROLL; p->timer = 0;
    set_height(&p->b, ROLL_H);
    g->sfx |= 1 << SFX_ROLL;
}

/* Standing at an edge she faces, DOWN lowers her over it to hang from it (the climb, backwards).
 * Returns 1 if she did. */
static int try_lower(Game *g)
{
    Player *p = &g->p;
    Body *b = &p->b;
    int px = b->x >> 4, feet = ((b->y >> 4) + b->h) >> 4, ex, c;
    c = p->facing > 0 ? (px + PLAYER_W - 1 + 8) >> 4 : (px - 8) >> 4;   /* the column just past her front foot */
    if (c < 0 || c >= L->w) return 0;                                   /* (in the next room: that one can't be seen from here) */
    if (coll_at(c, feet) != COLL_NONE || coll_at(c, feet + 1) != COLL_NONE || coll_at(c, feet + 2) != COLL_NONE) return 0;
    if (coll_at(c - p->facing, feet) != COLL_SOLID) return 0;
    ex = p->facing > 0 ? c * TILE : (c + 1) * TILE;                     /* the face of the ledge */
    if (!box_free(p->facing > 0 ? ex : ex - PLAYER_W, feet * TILE - 10, PLAYER_W, PLAYER_H)) return 0;
    p->facing = -p->facing;                                             /* she turns to face the wall */
    p->ledge_x = ex; p->ledge_y = feet * TILE;
    b->x = (p->facing > 0 ? ex - PLAYER_W : ex) << 4;
    b->y = (p->ledge_y - 10) << 4; b->h = PLAYER_H;
    b->vx = 0; b->vy = 0; b->on_ground = 0;
    p->state = PS_LOWER; p->timer = 0;
    return 1;
}

/* the magic for a fireball, and none of hers in the air? One at a time, as in the fighting games: only one can fly
 * on her sprites; a second would be drawn small, as a bob */
static int fire_ready(const Game *g)
{
    int n;
    if (!g->has_fire || g->magic < T_MAGIC_COST) return 0;
    for (n = 0; n < MAX_SHOTS; n++)
        if (g->s[n].active && g->s[n].type == SH_FIRE && !g->s[n].hostile) return 0;
    return 1;
}

/* only planks under her feet: she lets herself down through them. Returns 1 if she did. */
static int drop_plank(Body *b)
{
    int l = b->x >> 8, r = ((b->x >> 4) + b->w - 1) >> 4, ty = ((b->y >> 4) + b->h) >> 4, n = 0;
    for (; l <= r; l++) {
        if (coll_at(l, ty) == COLL_SOLID) return 0;
        n += coll_at(l, ty) == COLL_ONEWAY;
    }
    if (!n) return 0;
    b->y += 16; b->vy = 0; b->on_ground = 0;
    return 1;
}

/* a spell from her hand: a fireball, a charged ice shard, a water wave (that rolls along the ground) */
static void cast_shot(Game *g, int type)
{
    Player *p = &g->p;
    Body *b = &p->b;
    int hx = (b->x >> 4) + (p->facing > 0 ? PLAYER_W : -SHOT_W), cost = type == SH_WATER ? T_WAVE_COST : T_MAGIC_COST, n;
    int top = (b->y >> 4) + b->h - PLAYER_H;    /* (ducking to charge: as if she stood) */
    if (g->magic < cost || (type == SH_FIRE && !fire_ready(g))) return;
    g->magic -= cost;
    if (type == SH_WATER) {
        spawn_shot(g, type, hx, top + PLAYER_H - SHOT_H, p->facing * T_WAVE_SPEED, 0, 0, 90, 0);
        for (n = 0; n < 5; n++)
            spawn_fx_r(g, FX_DROP, hx + SHOT_W / 2, top + PLAYER_H - 8, p->facing > 0 ? 8 : -40, 31, -48, 31, 16);
        g->shake = 6;
    } else {
        spawn_shot(g, type, hx, top + 16, p->facing * T_SHOT_SPEED, 0, 0, 60, 0);
        spawn_fx(g, type == SH_FIRE ? FX_SPARK : FX_FROST, hx + SHOT_W / 2, top + 22, 0, 0, 6);
        if (type == SH_FIRE) cinders(g, hx + SHOT_W / 2, top + 22, p->facing, 2);
        else g->shake = 3;
    }
    p->state = PS_CAST; p->timer = 0;
    g->sfx |= 1 << (type == SH_FIRE ? SFX_FIRE_CAST : SFX_ICE_CAST);
}

/* the whirlwind cut's ring: 8 points round a circle, radius 16 */
static const signed char ring_x[8] = { 16, 11, 0, -11, -16, -11, 0, 11 };
static const signed char ring_y[8] = { 0, 11, 16, 11, 0, -11, -16, -11 };

/* fire held (not down) with the swordmaster's tome: the cut gathers on her blade; let go once it's ready: she spins */
static void spin_charge(Game *g, int input, int pressed)
{
    Player *p = &g->p;
    Body *b = &p->b;
    int cx = (b->x >> 4) + PLAYER_W / 2 + p->facing * 10, cy = (b->y >> 4) + 20, a, c;
    if (g->has_spin && (input & IN_ATTACK) && !(input & IN_DOWN) && (p->state == PS_NORMAL || p->state == PS_SLASH)
        && (p->hold > 0 || (pressed & IN_ATTACK))) {
        p->hold++;
        if (p->hold > 8 && p->hold < T_SPIN_CHARGE && (p->hold & 1)) {
            /* motes drawn in to the blade: sparks of steel, or embers off the Fireblade */
            a = fx_rand(g) & 7;
            c = 20 + (fx_rand(g) & 15);
            spawn_fx(g, g->has_fire ? FX_EMBER : FX_SPARK, cx + ((ring_x[a] * c) >> 4), cy + ((ring_y[a] * c) >> 4),
                     -ring_x[a] * 2, -ring_y[a] * 2, 8);
        } else if (p->hold == T_SPIN_CHARGE) {
            /* ready: a flash on the blade */
            g->sfx |= 1 << (g->has_fire ? SFX_FIRE_CAST : SFX_LAND);
            spawn_fx(g, FX_BURST, cx, cy, 0, 0, 10);
            if (g->has_fire) cinders(g, cx, cy, 0, 3);
        } else if (p->hold > T_SPIN_CHARGE && (p->hold & 7) == 0) {
            /* held ready: the blade glints (burns) */
            if (g->has_fire) spawn_fx_r(g, FX_FLAME, cx - 4, cy - 4, -4, 7, 4, 7, 10);
            else spawn_fx(g, FX_SPARK, cx + p->facing * 4, cy - 6, 0, 0, 6);
        }
        return;
    }
    if (p->hold >= T_SPIN_CHARGE && !(input & IN_ATTACK) && (p->state == PS_NORMAL || p->state == PS_SLASH)) {
        p->state = PS_SPIN; p->timer = 0; p->hit_mask = 0; p->spin_face = p->facing; p->fast = 0;
        g->sfx |= (1 << SFX_SLASH) | (g->has_fire ? 1 << SFX_FIRE_CAST : 0);
        g->shake = 4;
        spawn_fx(g, FX_BURST, (b->x >> 4) + PLAYER_W / 2, (b->y >> 4) + 24, 0, 0, 10);
    }
    p->hold = 0;
}

/* presses that come a moment too early are remembered: a jump, a roll out of a fall, a blow, a dodge (DOWN with a
 * direction held) */
static void remember_presses(Game *g, int pressed, int dir)
{
    Player *p = &g->p;
    if (pressed & IN_JUMP) p->jump_buf = T_JUMP_BUF;
    else if (p->jump_buf > 0) p->jump_buf--;

    if (pressed & IN_DOWN) p->roll_buf = T_ROLL_BUF;
    else if (p->roll_buf > 0) p->roll_buf--;

    if (p->rest > 0) p->rest--;
    if (p->dodge > 0) p->dodge--;
    if ((pressed & IN_DOWN) && dir != 0) { p->dodge = T_DODGE_BUF; p->dodge_dir = dir; }
    if (pressed & IN_ATTACK) { p->atk_buf = T_ATK_BUF; p->dodge = 0; }
    else if (p->atk_buf > 0) p->atk_buf--;

    if (p->ledge_cd > 0) p->ledge_cd--;
}

/* hanging from a ledge: up or jump climbs, down or away lets go */
static void ledge_tick(Game *g, int input, int pressed, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    b->vx = 0; b->vy = 0; p->fast = 0;
    p->timer++;
    p->top_y = b->y >> 4;
    if (p->state == PS_LOWER) {
        /* the climb, backwards: from standing at the edge down to hanging from it */
        p->frame = KF_CLIMB2 - (p->timer >= 12 ? 2 : p->timer >= 6 ? 1 : 0);
        if (p->timer >= T_CLIMB_LEN) { p->state = PS_LEDGE; p->timer = 0; p->frame = KF_LEDGE0; }
    } else if (p->state == PS_LEDGE) {
        if ((pressed & (IN_UP | IN_JUMP)) || ((input & IN_UP) && p->timer >= T_LEDGE_HOLD)) { p->state = PS_CLIMB; p->timer = 0; p->jump_buf = 0; }
        else if ((pressed & IN_DOWN) || dir == -p->facing) { p->state = PS_NORMAL; p->ledge_cd = 20; }
        p->frame = KF_LEDGE0 + ((p->timer >> 4) & 1);
    } else {
        p->frame = KF_CLIMB0 + (p->timer >= 12 ? 2 : p->timer >= 6 ? 1 : 0);
        if (p->timer >= T_CLIMB_LEN) {
            p->state = PS_NORMAL;
            b->y = (p->ledge_y - PLAYER_H) << 4;
            b->x = (p->facing > 0 ? p->ledge_x + 2 : p->ledge_x - PLAYER_W - 2) << 4;
            if (!box_free(b->x >> 4, b->y >> 4, PLAYER_W, PLAYER_H))        /* a wall close behind the edge */
                b->x = (p->facing > 0 ? p->ledge_x + TILE - PLAYER_W : p->ledge_x - TILE) << 4;
            b->on_ground = 1;
            p->frame = KF_IDLE0;
        }
    }
    if (p->invuln > 0) p->invuln--;
    p->visible = !(p->invuln & 2);
}

/* DOWN held, standing: she ducks (and while she gathers ice) */
static void duck_tick(Game *g, int input, int pressed, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    int ducks = b->on_ground && (p->state == PS_CHARGE
          || (p->state == PS_NORMAL && (input & IN_DOWN) && dir == 0 && !(pressed & IN_ATTACK)));

    if (ducks && b->h == PLAYER_H) set_height(b, DUCK_H);
    /* up again; out of a roll somewhere too low to stand: keep rolling */
    if (!ducks && p->state != PS_ROLL && b->h != PLAYER_H) {
        if (can_stand(b)) set_height(b, PLAYER_H);
        else start_roll(g);
    }
}

/* Specials (Street Fighter style; the windows are generous for stiff Amiga sticks). In stick terms, with
 * "forward" the way she will strike:
 *   forward, forward (a double tap)                 the flame dash (the monks' scroll)
 *   down-forward + fire, or down then forward + fire a fireball (the Fireblade)
 *   forward, down, down-forward + fire              the rising flame strike (the Fireblade)
 *   hold down + fire, let go                        charges ice (the Frostbite), let go: an ice shard;
 *     charged, push forward and let go              a water wave instead */
static void read_motions(Game *g, int input, int dir)
{
    Player *p = &g->p;
    if (p->m_down > 0) p->m_down--;
    if (p->m_fwd > 0) p->m_fwd--;
    if (p->m_dp > 0) p->m_dp--;
    if (p->m_fwd2 > 0) p->m_fwd2--;
    if (p->tap_t > 0) p->tap_t--;
    if ((input & IN_DOWN) && dir == 0) {
        p->m_down = T_MOTION;
        if (p->m_fwd2 > 0) { p->m_dp = T_MOTION; p->m_dir = p->m_fdir; }
    } else if (dir != 0 && !(input & IN_DOWN)) {
        p->m_fwd2 = T_MOTION; p->m_fdir = dir;
        if (p->m_down > 0) { p->m_fwd = T_MOTION; p->m_dir = dir; }
    }
}

/* a double tap: the flame dash (the monks' scroll), or without it a sprint for as long as it is held */
static void double_tap(Game *g, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    if (p->tap_t > 0 && p->tap_dir == dir && g->has_dash && b->on_ground
        && (p->state == PS_NORMAL || p->state == PS_SLASH)) {
        p->state = PS_DASH; p->timer = 0; p->hit_mask = 0;
        p->facing = dir; p->tap_t = 0;
        g->sfx |= (1 << SFX_FIRE_CAST) | (1 << SFX_ROLL); g->shake = 5;
        spawn_fx(g, FX_BURST, (b->x >> 4) + PLAYER_W / 2 - dir * 6, (b->y >> 4) + PLAYER_H - 20, 0, 0, 10);
        cinders(g, (b->x >> 4) + PLAYER_W / 2, (b->y >> 4) + PLAYER_H - 6, -dir, 3);
    } else if (p->tap_t > 0 && p->tap_dir == dir && b->on_ground && p->state == PS_NORMAL) {
        p->fast = 1; p->facing = dir; p->tap_t = 0;           /* no scroll yet: a double tap held just sprints */
    } else { p->tap_dir = dir; p->tap_t = T_DTAP; }
}

/* down-forward + fire a little late, the dodge already begun: the special, not the roll */
static void cancel_roll(Game *g, int input, int pressed, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    if ((pressed & IN_ATTACK) && p->state == PS_ROLL && p->timer <= T_ROLL_CANCEL && (input & IN_DOWN) && dir != 0
        && (fire_ready(g) || (g->has_fire && p->m_dp > 0 && dir == p->m_dir)) && can_stand(b)) {
        p->state = PS_NORMAL;
        set_height(b, PLAYER_H);
    }
}

/* the rising flame strike: up through them, sword first, wreathed in fire. Returns 1 if she did. */
static int rising_strike(Game *g, int input, int pressed, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    if (!(pressed & IN_ATTACK) || !g->has_fire || !(input & IN_DOWN) || p->m_dp == 0 || dir != p->m_dir || !b->on_ground
        || (p->state != PS_NORMAL && (p->state != PS_SLASH || p->timer < T_SLASH_ON))) return 0;
    p->state = PS_RISE; p->timer = 0; p->hit_mask = 0;
    p->facing = p->m_dir; p->m_dp = 0; p->m_down = 0; p->m_fwd = 0;
    b->vy = -T_RISE_VEL; b->vx = p->facing * 20; b->on_ground = 0; p->coyote = 0; p->jump_buf = 0;
    g->sfx |= (1 << SFX_FIRE_CAST) | (1 << SFX_SLASH); g->shake = 6;
    spawn_fx(g, FX_BURST, (b->x >> 4) + PLAYER_W / 2 + p->facing * 10, (b->y >> 4) + PLAYER_H - 8, 0, 0, 10);
    return 1;
}

/* the dodge roll: DOWN pressed with a direction held, running or standing, or out of the end of a blow (DOWN alone is
 * the start of a special, or a duck); standing at an edge, DOWN lowers her over it; tapped twice on a plank, she
 * drops through it. Returns 1 if she hangs from the edge now. */
static int dodge_tick(Game *g, int input, int pressed, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    if (p->down_t > 0) p->down_t--;
    if ((pressed & IN_DOWN) && !(input & IN_ATTACK) && p->state == PS_NORMAL && b->on_ground
        && b->vx <= 8 && b->vx >= -8 && (dir == 0 || dir == p->facing) && try_lower(g)) {
        p->dodge = 0;
        return 1;
    }
    if (p->dodge > 0 && p->rest == 0 && b->on_ground
        && (p->state == PS_NORMAL || (p->state == PS_SLASH && p->timer >= T_SLASH_CANCEL))) {
        p->facing = p->dodge_dir; p->dodge = 0; p->fast = 0;
        start_roll(g);
    } else if ((pressed & IN_DOWN) && dir == 0 && p->state == PS_NORMAL && b->on_ground) {
        if (p->down_t > 0 && drop_plank(b)) p->down_t = 0;
        else p->down_t = T_DTAP;
    }
    return 0;
}

/* running vault: a block one tile high just ahead, room over it, and she hops it without slowing */
static void vault(Game *g, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    if (p->state == PS_NORMAL && b->on_ground && dir == p->facing && dir * b->vx >= T_MAX_RUN - 4) {
        int fx = p->facing > 0 ? (b->x >> 4) + PLAYER_W - 1 + T_VAULT_LOOK : (b->x >> 4) - T_VAULT_LOOK;
        int fr = ((b->y >> 4) + PLAYER_H) >> 4;
        if (coll_at(fx >> 4, fr - 1) == COLL_SOLID && coll_at(fx >> 4, fr - 2) == COLL_NONE
            && box_free(p->facing > 0 ? (b->x >> 4) : (b->x >> 4) - T_VAULT_LOOK, (fr - 1) * TILE - PLAYER_H - 4,
                        PLAYER_W + T_VAULT_LOOK, PLAYER_H)) {
            p->state = PS_VAULT; p->timer = 0;
            b->vy = -T_VAULT_VEL; b->on_ground = 0; p->coyote = 0;
            g->sfx |= 1 << SFX_JUMP;
        }
    }
}

/* in the air, down + fire: she plunges, blade down, and bounces off whatever it hits. Returns 1 if she did. */
static int start_plunge(Game *g, int input, int pressed, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    if (!(pressed & IN_ATTACK) || !(input & IN_DOWN) || dir != 0 || p->state != PS_NORMAL || b->on_ground
        || p->coyote > 0) return 0;
    p->state = PS_PLUNGE; p->timer = 0; p->hit_mask = 0;
    g->sfx |= 1 << SFX_SLASH;
    return 1;
}

/* fire: the spell the stick asked for, or else the next blow of the combo */
static void strike_or_cast(Game *g, int input, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    if (p->state == PS_NORMAL && g->has_fire
        && (((input & IN_DOWN) && dir != 0) || (p->m_fwd > 0 && !(input & IN_DOWN)))) {
        if (dir != 0) p->facing = dir;          /* a fireball: down-forward + fire, or down, forward, fire */
        p->m_fwd = 0; p->m_down = 0;
        cast_shot(g, SH_FIRE);
    } else if ((input & IN_DOWN) && p->state == PS_NORMAL && g->has_fire) {
        /* down + fire: with the Frostbite she gathers ice while fire is held; without it, a fireball */
        if (g->has_ice && b->on_ground && g->magic >= T_MAGIC_COST) { p->state = PS_CHARGE; p->timer = 0; }
        else if (!g->has_ice || !b->on_ground) cast_shot(g, SH_FIRE);
    } else if (p->state == PS_NORMAL) {
        /* on the way up it's a rising slash (combo 4: the blow sweeps up over her head) */
        if (dir != 0) p->facing = dir;
        p->state = PS_SLASH; p->timer = 0; p->hit_mask = 0; p->combo = !b->on_ground && b->vy < 0 ? 4 : 1;
        g->sfx |= 1 << SFX_SLASH;
    } else if (p->state == PS_SLASH && p->timer >= T_SLASH_CANCEL && p->combo != 3) {
        if (dir != 0 && !p->hit_mask) p->facing = dir;      /* (the last blow met nothing: she can turn round) */
        p->timer = 0; p->hit_mask = 0; p->combo = p->combo == 4 ? 2 : p->combo + 1;
        if (p->combo == 3 && b->on_ground) b->vx = p->facing * T_LUNGE;
        g->sfx |= 1 << SFX_SLASH;
    }
}

/* how fast she goes, by what she is doing */
static void run_tick(Game *g, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    /* the double tap's sprint lasts while she holds the way she runs */
    if (p->fast && (dir != p->facing || p->state == PS_HURT)) p->fast = 0;
    /* letting go of a run on the ground: the skid frame for a moment (it's only looks) */
    if (p->state == PS_NORMAL && b->on_ground && dir == 0 && p->facing * b->vx >= T_MAX_RUN * 3 / 4) p->skid = T_SKID_SHOW;
    else if (p->skid > 0 && (dir != 0 || !b->on_ground || p->state != PS_NORMAL)) p->skid = 0;
    else if (p->skid > 0) p->skid--;

    if (p->state == PS_HURT) {
        /* no control while knocked back */
    } else if (p->state == PS_LAND) {
        b->vx = toward_zero(b->vx, T_FRICTION * 2);
    } else if (p->state == PS_VAULT) {
        /* over the top at full tilt */
    } else if (p->state == PS_ROLL) {
        b->vx = p->facing * (p->timer < T_ROLL_BURST ? T_ROLL_SPEED : T_ROLL_EASE);
    } else if (p->state == PS_DASH) {
        b->vx = p->facing * T_DASH_SPEED;
    } else if (p->state == PS_RISE) {
        /* up and a little forward, as she leapt */
    } else if (p->state == PS_PLUNGE) {
        b->vx = toward_zero(b->vx, 3);      /* straight down, near enough */
    } else if ((p->state == PS_SLASH || p->state == PS_CAST || p->state == PS_CHARGE) && b->on_ground) {
        b->vx = toward_zero(b->vx, T_FRICTION);
    } else if (dir != 0) {
        int lim = p->fast ? T_FAST_RUN : T_MAX_RUN;
        if (b->vx * dir < 0) b->vx += dir * T_SKID;
        else b->vx += dir * (b->on_ground ? T_ACCEL : T_AIR_ACCEL);
        if (b->vx > lim) b->vx = b->vx - 2 * T_ACCEL > lim ? b->vx - 2 * T_ACCEL : lim;     /* out of a sprint: eases */
        if (b->vx < -lim) b->vx = b->vx + 2 * T_ACCEL < -lim ? b->vx + 2 * T_ACCEL : -lim;
        if (p->state == PS_NORMAL) p->facing = dir;
    } else {
        b->vx = toward_zero(b->vx, b->on_ground ? T_FRICTION : T_AIR_FRICTION);
    }
}

/* jump: coyote time + buffer; slashes cancel into a jump after the hit. Then gravity. */
static void jump_tick(Game *g, int input)
{
    Player *p = &g->p;
    Body *b = &p->b;
    int gravity = T_GRAVITY;

    if ((b->on_ground || p->coyote > 0) && p->jump_buf > 0 && p->state != PS_HURT
        && (p->state != PS_ROLL || (p->timer >= T_ROLL_JUMP && can_stand(b)))
        && p->state != PS_DASH && p->state != PS_LAND && p->state != PS_VAULT && p->state != PS_RISE && p->state != PS_PLUNGE && (p->state != PS_SLASH || p->timer >= T_SLASH_CANCEL)) {
        b->vy = -T_JUMP_VEL; p->jump_buf = 0; p->coyote = 0; b->on_ground = 0;
        g->sfx |= 1 << SFX_JUMP;
        if (p->state == PS_ROLL) { set_height(b, PLAYER_H); p->rest = T_ROLL_REST; p->touch_safe = T_ROLL_SAFE; }
        if (p->state == PS_SLASH || p->state == PS_CAST || p->state == PS_CHARGE || p->state == PS_ROLL) p->state = PS_NORMAL;
    }
    if (b->vy >= 0 || b->on_ground) g->lift = 0;
    if (!(input & IN_JUMP) && b->vy < -T_JUMP_CUT && p->state != PS_HURT && p->state != PS_RISE && !g->lift)
        b->vy = b->vy + T_JUMP_EASE < -T_JUMP_CUT ? b->vy + T_JUMP_EASE : -T_JUMP_CUT;
    /* she hangs a little at the top of a held jump */
    if (!b->on_ground && (input & IN_JUMP) && b->vy > -T_APEX && b->vy < T_APEX
        && (p->state == PS_NORMAL || p->state == PS_SLASH)) gravity = T_GRAVITY / 2;
    b->vy += gravity;
    if (b->vy > T_MAX_FALL) b->vy = T_MAX_FALL;
    if (p->state == PS_PLUNGE) b->vy = p->timer < 3 ? 0 : T_PLUNGE_VEL;    /* a hang at the top, then down hard */
}

/* a jump that clips a corner overhead by a few pixels slips past it */
static void slip_corner(Body *b)
{
    int x = b->x >> 4, y = (b->y + b->vy) >> 4, i, k;
    if (box_free(x, y, PLAYER_W, 8)) return;
    for (i = 1; i <= T_NUDGE; i++) {
        k = box_free(x + i, y, PLAYER_W, b->h) ? i : box_free(x - i, y, PLAYER_W, b->h) ? -i : 0;
        if (k) { b->x += k << 4; return; }
    }
}

/* she comes down: on her feet, or hard from a long drop (rolled out of, if DOWN was pressed in time) */
static void land(Game *g, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    int drop = (b->y >> 4) - p->top_y;
    if (drop >= 40) p->dip = T_LAND_DIP;
    g->sfx |= 1 << SFX_LAND;
    if (p->state == PS_VAULT) p->state = PS_NORMAL;
    if (p->state == PS_PLUNGE) {
        /* the blade bites the ground: no hard landing, a short crouch, sparks */
        p->state = PS_LAND; p->timer = T_LAND_LEN - 8;
        g->shake = 4;
        cinders(g, (b->x >> 4) + PLAYER_W / 2, (b->y >> 4) + PLAYER_H, 0, 4);
        hit_gates(g, b->x >> 4, (b->y >> 4) + PLAYER_H, PLAYER_W, 4, GP_SWORD | (g->has_fire ? GP_FIRE : 0));
    } else if (drop >= T_HARD_DROP && p->state != PS_ROLL) {
        if (p->roll_buf > 0) {
            /* rolled out of it: straight on, no harm done */
            if (dir != 0) p->facing = dir;
            p->state = PS_NORMAL; p->roll_buf = 0;
            start_roll(g);
        } else {
            p->state = PS_LAND; p->timer = 0; p->fast = 0;
            g->shake = 4;
            if (drop >= T_HURT_DROP && p->invuln == 0) {
                p->hp--; p->invuln = T_INVULN;
                g->sfx |= 1 << SFX_PLAYER_HURT; g->shake = 10;
            }
        }
    }
}

/* the move itself, against walls, floors and gates */
static void move_player(Game *g, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    int was_on_ground;

    if (p->state == PS_DASH)            /* the dash bursts what it runs into */
        hit_gates(g, p->facing > 0 ? (b->x >> 4) + PLAYER_W : (b->x >> 4) - 8, b->y >> 4, 8, b->h, GP_DASH | GP_FIRE);
    move_x(b);
    if (b->vy < 0) slip_corner(b);
    was_on_ground = b->on_ground;
    move_y(b);
    if (p->dip > 0) p->dip--;
    if (b->on_ground && !was_on_ground && b->vy == 0) land(g, dir);
    if (b->on_ground) p->coyote = T_COYOTE;
    else if (p->coyote > 0) p->coyote--;
    if (b->on_ground || (b->y >> 4) < p->top_y) p->top_y = b->y >> 4;
}

/* ledge grab: falling, pushing into a wall whose top is at hand height */
static void grab_ledge(Game *g, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    if (p->state == PS_NORMAL && !b->on_ground && b->vy >= 0 && p->ledge_cd == 0 && dir == p->facing && dir != 0) {
        int wx = p->facing > 0 ? (b->x >> 4) + PLAYER_W : (b->x >> 4);
        int tx = p->facing > 0 ? wx >> 4 : (wx - 1) >> 4;
        int ty = ((b->y >> 4) + 10) >> 4;
        int ly = ty * TILE, hy = (b->y >> 4) + 10 - ly;
        /* (not a ledge in the room's rows 1-3: up there she would stand behind the HUD, or flip to the
         * room above with nothing under her and drop straight back) */
        if ((wx & 15) == 0 && hy >= 0 && hy < 12 && (ty < 1 || ty > 3) && coll_at(tx, ty) == COLL_SOLID
            && coll_at(tx, ty - 1) == COLL_NONE && coll_at(tx, ty - 2) == COLL_NONE
            && coll_at(tx, ty - 3) == COLL_NONE && coll_at(tx, ty - 4) == COLL_NONE
            && box_free(b->x >> 4, ly - 10, PLAYER_W, PLAYER_H)) {
            p->state = PS_LEDGE; p->timer = 0;
            b->vx = 0; b->vy = 0;
            b->y = (ly - 10) << 4;
            p->ledge_x = wx; p->ledge_y = ly;
        }
    }
}

/* is this enemy alive, in this box, and not hit yet by the move she is making? Then it is marked as hit. */
static int newly_hit(Game *g, int i, int x, int y, int w, int h)
{
    Enemy *e = &g->e[i];
    if (e->state != ES_ALIVE || (g->p.hit_mask & (1 << i))
        || !overlap(x, y, w, h, e->b.x >> 4, e->b.y >> 4, e->b.w, e->b.h)) return 0;
    g->p.hit_mask |= 1 << i;
    return 1;
}

/* a blow of the combo */
static void slash_tick(Game *g, int px, int py)
{
    Player *p = &g->p;
    if (p->timer >= T_SLASH_ON && p->timer <= T_SLASH_OFF) {
        int hx, hy, dmg, i, sw = SLASH_W + (p->combo == 2 ? THRUST_REACH : 0), sh = SLASH_H;
        hx = p->facing > 0 ? px + PLAYER_W - SLASH_IN : px - sw + SLASH_IN;
        hy = py + SLASH_Y;
        if (p->combo == 4) { hy = py - 20; sh = SLASH_H + 28; }   /* the rising slash: up over her head too */
        dmg = (g->has_fire ? 2 : 1) + (p->combo == 3 ? 1 : 0) + (g->has_ice ? 1 : 0) + g->blade;
        hit_gates(g, hx, hy, sw, sh, GP_SWORD | (g->has_fire ? GP_FIRE : 0));
        smash_shots(g, hx, hy, sw, sh);
        for (i = 0; i < g->num_enemies; i++)
            if (newly_hit(g, i, hx, hy, sw, sh)) damage_enemy(g, i, dmg - sharp_lost(g, &g->e[i]), p->facing);
    }
    p->timer++;
    if (p->timer >= T_SLASH_LEN) p->state = PS_NORMAL;
}

/* the dodge roll */
static void roll_tick(Game *g, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    p->timer++;
    if (p->timer >= T_ROLL_LEN) {
        if (can_stand(b)) {
            p->state = PS_NORMAL; b->vx = p->facing * T_MAX_RUN;
            set_height(b, PLAYER_H);
            p->rest = T_ROLL_REST; p->touch_safe = T_ROLL_SAFE;
        } else {                                /* too low to stand: roll on, the way she holds (a dead end is */
            p->timer = T_ROLL_LEN - 6;          /* no trap) */
            if (dir != 0) p->facing = dir;
        }
    }
}

/* down hard: she gets her breath back */
static void hard_landing_tick(Game *g, int pressed, int dir)
{
    Player *p = &g->p;
    p->timer++;
    if (p->timer >= T_LAND_LEN) p->state = PS_NORMAL;
    else if ((pressed & IN_DOWN) && p->timer <= T_ROLL_LATE) {    /* down as she lands: rolled out, after all */
        if (dir != 0) p->facing = dir;
        p->state = PS_NORMAL; p->roll_buf = 0;
        start_roll(g);
    }
}

/* frost gathers on her while fire is held; letting go looses it */
static void charge_tick(Game *g, int input, int dir, int px, int py)
{
    Player *p = &g->p;
    int cx = px + PLAYER_W / 2, cy = py + p->b.h - PLAYER_H / 2, i;
    p->timer++;
    if (p->timer < T_CHARGE && (p->timer & 1)) {
        int ax = (fx_rand(g) & 63) - 32, ay = (fx_rand(g) & 63) - 32;
        spawn_fx(g, FX_FROST, cx + ax, cy + ay, -ax * 2, -ay * 2, 8);
    } else if (p->timer == T_CHARGE) {
        g->sfx |= 1 << SFX_ICE_CAST;
        spawn_fx(g, FX_FROST, cx, cy - 8, 0, 0, 12);
        for (i = 0; i < 4; i++) spawn_fx(g, FX_FROST, cx, cy, (i & 1 ? 40 : -40), (i & 2 ? 40 : -40), 10);
    } else if (p->timer > T_CHARGE && (p->timer & 7) == 0)
        spawn_fx_r(g, FX_FROST, cx, cy, -8, 15, 0, 15, 8);
    if (!(input & IN_ATTACK)) {
        p->state = PS_NORMAL;
        if (p->timer < T_CHARGE) cast_shot(g, SH_FIRE);         /* a tap: a fireball */
        else if (dir != 0) { p->facing = dir; cast_shot(g, g->magic >= T_WAVE_COST ? SH_WATER : SH_ICE); }
        else cast_shot(g, SH_ICE);
    }
}

/* the whirlwind cut: she spins round twice, the blade out, and everything round her is hit once */
static void spin_tick(Game *g, int px, int py)
{
    Player *p = &g->p;
    int r = g->has_fire ? SPIN_REACH_FIRE : SPIN_REACH, cx = px + PLAYER_W / 2, cy = py + 24, k, i;
    int hx = px - r, hy = py + 2, w = PLAYER_W + 2 * r;
    int dmg = (g->has_fire ? 5 : 3) + (g->has_ice ? 1 : 0) + g->blade;

    if (p->timer >= 2 && p->timer < T_SPIN_LEN - 4) {
        hit_gates(g, hx, hy, w, SLASH_H + 8, GP_SWORD | (g->has_fire ? GP_FIRE : 0));
        smash_shots(g, hx, hy, w, SLASH_H + 8);
        for (i = 0; i < g->num_enemies; i++) {
            Enemy *e = &g->e[i];
            if (!newly_hit(g, i, hx, hy, w, SLASH_H + 8)) continue;
            damage_enemy(g, i, dmg - sharp_lost(g, e), (e->b.x >> 4) + e->b.w / 2 < cx ? -1 : 1);
            break;      /* one a tick, as the blade comes round (two felled in one frame cost the Amiga a frame) */
        }
        /* the blade's path: a ring of steel sparks, or of flame (every other tick: the sprites hold 16) */
        k = (p->spin_face > 0 ? p->timer : -p->timer) & 7;
        if ((p->timer & 1) == 0)
            spawn_fx(g, g->has_fire ? FX_FLAME : FX_SPARK, cx + (((r - 8) * ring_x[k]) >> 4), cy + ((12 * ring_y[k]) >> 4),
                     ring_y[k] * p->spin_face, 0, 8);
    }
    if (p->timer == 10) g->sfx |= 1 << SFX_SLASH;
    p->timer++;
    p->facing = ((p->timer >> 2) & 1) ? -p->spin_face : p->spin_face;
    if (p->timer >= T_SPIN_LEN) { p->state = PS_NORMAL; p->facing = p->spin_face; }
}

/* the rising flame strike: everything she passes is hit once, hard */
static void rise_tick(Game *g, int px, int py)
{
    Player *p = &g->p;
    int hx = p->facing > 0 ? px + PLAYER_W - 8 : px - 16, hy = py - 12, i;
    int dmg = 4 + (g->has_ice ? 1 : 0);

    hit_gates(g, hx, hy, 24, PLAYER_H, GP_SWORD | GP_FIRE);
    for (i = 0; i < g->num_enemies; i++)
        if (newly_hit(g, i, hx, hy, 24, PLAYER_H)) { damage_enemy(g, i, dmg, p->facing); g->shake = 8; }
    i = fx_rand(g) & 15;
    spawn_fx(g, FX_FLAME, hx + 4 + i, py + 8 + (fx_rand(g) % 40), p->facing * 4, 8, 8);
    if (p->timer & 1) cinders(g, hx + 12, py + 4, p->facing, 1);
    p->timer++;
    if (p->b.vy >= 0) p->state = PS_NORMAL;
}

/* blade down: what it meets under her is hit, and she bounces off it */
static void plunge_tick(Game *g, int px, int py)
{
    Player *p = &g->p;
    int hx = px + PLAYER_W / 2 - PLUNGE_W / 2, hy = py + PLAYER_H - 8, hit = 0, i;
    int dmg = (g->has_fire ? 3 : 2) + (g->has_ice ? 1 : 0);

    if (p->timer >= 3) {
        for (i = 0; i < g->num_enemies; i++)
            if (newly_hit(g, i, hx, hy, PLUNGE_W, PLUNGE_H)) { damage_enemy(g, i, dmg, p->facing); hit = 1; }
        if (hit_gates(g, hx, hy, PLUNGE_W, PLUNGE_H, GP_SWORD | (g->has_fire ? GP_FIRE : 0))) hit = 1;
        if (g->has_fire && (p->timer & 1)) spawn_fx_r(g, FX_FLAME, px + PLAYER_W / 2 - 4, py + PLAYER_H + 8, 0, 7, -16, 7, 6);
    }
    p->timer++;
    if (hit) {
        p->state = PS_NORMAL; p->touch_safe = T_POGO_SAFE;
        p->b.vy = -T_POGO_VEL; p->top_y = py; g->lift = 1;     /* (a bounce isn't cut short like a jump) */
        g->shake = 4;
        cinders(g, px + PLAYER_W / 2, py + PLAYER_H + 8, 0, 3);
    }
}

/* a burning lunge: the blade leads, a trail of fire behind, everything in the way is hit once */
static void dash_tick(Game *g, int dir, int px, int py)
{
    Player *p = &g->p;
    int hx = p->facing > 0 ? px + PLAYER_W - SLASH_IN : px - SLASH_W + SLASH_IN, hy = py + SLASH_Y;
    int dmg = 3 + (g->has_ice ? 1 : 0), i;

    spawn_fx_r(g, FX_FLAME, px + PLAYER_W / 2 - p->facing * (10 + p->timer), py + PLAYER_H - 30, -p->facing * 8, 7, 8, 15, 12);
    if ((p->timer & 1) == 0)
        spawn_fx(g, FX_FLAME, px + PLAYER_W / 2 - p->facing * 6, py + PLAYER_H - 14 - (fx_rand(g) & 15), 0, -12, 10);
    else blade_ember(g, FX_EMBER, -16);
    if (p->timer == 6) g->shake = 3;
    for (i = 0; i < g->num_enemies; i++)
        if (newly_hit(g, i, hx, hy, SLASH_W, SLASH_H) || newly_hit(g, i, px, py, PLAYER_W, PLAYER_H))
            damage_enemy(g, i, dmg, p->facing);
    p->timer++;
    if (p->timer >= T_DASH_LEN) {
        p->state = PS_NORMAL;
        p->touch_safe = T_ROLL_SAFE;
        p->fast = dir == p->facing;     /* still holding on: she runs on at a sprint */
        p->b.vx = p->facing * (p->fast ? T_FAST_RUN : T_MAX_RUN);
    }
}

/* the move she is in the middle of; (px, py) is where she stands */
static void move_tick(Game *g, int input, int pressed, int dir, int px, int py)
{
    Player *p = &g->p;
    Body *b = &p->b;
    switch (p->state) {
    case PS_SLASH: slash_tick(g, px, py); break;
    case PS_ROLL: roll_tick(g, dir); break;
    case PS_LAND: hard_landing_tick(g, pressed, dir); break;
    case PS_CHARGE: charge_tick(g, input, dir, px, py); break;
    case PS_SPIN: spin_tick(g, px, py); break;
    case PS_RISE: rise_tick(g, px, py); break;
    case PS_PLUNGE: plunge_tick(g, px, py); break;
    case PS_DASH: dash_tick(g, dir, px, py); break;
    case PS_HURT:
        p->timer++;
        if (p->timer >= T_HURT_LEN || (p->timer > 6 && b->on_ground)) p->state = PS_NORMAL;
        break;
    case PS_VAULT:
        p->timer++;
        if (p->timer >= T_VAULT_LEN) p->state = PS_NORMAL;
        break;
    case PS_CAST:
        p->timer++;
        if (p->timer >= T_CAST_LEN) p->state = PS_NORMAL;
        break;
    }
}

/* an enemy she runs into hurts her, unless she has just been hurt or a move carries her through */
static void touch_enemies(Game *g, int px, int py)
{
    Player *p = &g->p;
    int i;

    if (p->touch_safe > 0) p->touch_safe--;
    if (p->invuln > 0) p->invuln--;
    else if (p->state != PS_ROLL && p->state != PS_DASH && (p->state != PS_RISE || p->timer >= T_RISE_SAFE)
             && p->touch_safe == 0) {
        for (i = 0; i < g->num_enemies; i++) {
            Enemy *e = &g->e[i];
            if (e->state != ES_ALIVE || (e->hurt > 0 && e->type != ET_BOSS)) continue;
            /* a hovering boss, or one no bigger than she is, hurts only as it strikes */
            if (e->type == ET_BOSS && (boss_flies[e->boss] || e->boss >= B_SISTER) && e->ai != BA_ACT) continue;
            if (e->type == ET_BOSS && e->ai == BA_STUN) continue;     /* a stunned one not at all: in she goes */
            if (overlap(px, py, PLAYER_W, p->b.h, e->b.x >> 4, e->b.y >> 4, e->b.w, e->b.h)) {
                hurt_player(g, (e->b.x >> 4) + e->b.w / 2);
                break;
            }
        }
    }
}

/* the frame she is drawn in */
static void choose_frame(Game *g, int dir)
{
    Player *p = &g->p;
    Body *b = &p->b;
    if (p->state == PS_HURT) p->frame = KF_HURT;
    else if (p->state == PS_LEDGE) p->frame = KF_LEDGE0;
    else if (p->state == PS_ROLL) {
        /* into the dive, then tumbling, low, as long as it lasts (a tunnel keeps her rolling); up at the end only
         * where she can stand */
        if (p->timer < 3) p->frame = KF_ROLL0;
        else if (p->timer >= T_ROLL_LEN - 3 && can_stand(b)) p->frame = KF_ROLL0 + 3;
        else p->frame = KF_TUMBLE0 + ((p->anim_acc >> 2) & 3);
        p->anim_acc++;
    }
    else if (p->state == PS_LAND) p->frame = KF_LAND_HARD;
    else if (p->state == PS_VAULT) p->frame = b->vy < 0 ? KF_VAULT0 : KF_VAULT1;
    else if (p->state == PS_CAST) p->frame = KF_CAST;
    else if (p->state == PS_CHARGE) p->frame = KF_LAND_HARD;
    else if (p->state == PS_RISE) p->frame = p->timer < 3 ? KF_SLASH0 : KF_ASLASH;
    else if (p->state == PS_SPIN) p->frame = p->timer < 2 ? KF_SLASH0 : p->timer >= T_SPIN_LEN - 3 ? KF_SLASH2
                                           : ((p->timer >> 2) & 1) ? KF_CLEAVE1 : KF_SLASH1;
    else if (p->state == PS_DASH) p->frame = p->timer < 2 ? KF_THRUST0 : KF_LUNGE;
    else if (p->state == PS_PLUNGE) p->frame = p->timer < 3 ? KF_JUMP : KF_PLUNGE;
    else if (p->state == PS_SLASH && p->combo == 4) p->frame = p->timer < T_SLASH_ON ? KF_JUMP : KF_ASLASH;
    else if (p->state == PS_SLASH)
        /* each blow of the combo its own move: slash, thrust, cleave */
        p->frame = (p->combo == 2 ? KF_THRUST0 : p->combo == 3 ? KF_CLEAVE0 : KF_SLASH0)
                 + (p->timer < T_SLASH_ON ? 0 : p->timer <= T_SLASH_OFF ? 1 : 2);
    else if (!b->on_ground) p->frame = b->vy < 0 ? KF_JUMP : KF_FALL;
    /* ducking, or her knees bent from a landing */
    else if (b->h != PLAYER_H || (p->dip > 0 && dir == 0)) { p->frame = KF_DUCK; p->anim_acc = 0; }
    /* letting go of a run: she skids, leaning back, till she's nearly stopped */
    else if (p->skid > 0) p->frame = KF_SKID;
    /* pushing into a wall: she stands (running on the spot flickered between two frames) */
    else if (dir != 0 && !box_free((b->x >> 4) + dir, b->y >> 4, PLAYER_W, b->h)) {
        p->anim_acc = 0;
        p->frame = KF_IDLE0;
    }
    else if (b->vx > 4 || b->vx < -4) {
        p->anim_acc += b->vx < 0 ? -b->vx : b->vx;
        /* the run's stride, quicker the faster she goes (flat out, or sprinting on a held double tap) */
        p->frame = KF_RUN0 + ((p->anim_acc >> 7) % 6);
    } else {
        p->anim_acc = 0;
        p->frame = KF_IDLE0 + ((g->tick >> 5) & 1);
    }
    p->visible = !(p->invuln & 2) || p->state == PS_ROLL || p->state == PS_DASH;
}

/* the Fireblade burns: embers drift off it, and stream from it as it swings */
static void burn_blade(Game *g)
{
    Player *p = &g->p;
    if (g->has_fire && p->state != PS_ROLL && p->state != PS_CHARGE) {
        if (p->state == PS_SLASH && p->timer > T_SLASH_ON && p->timer <= T_SLASH_OFF + 1) {
            blade_ember(g, FX_EMBER, -24);
            if (p->timer == T_SLASH_ON + 2 || p->timer == T_SLASH_OFF) blade_ember(g, FX_FLAME, -8);
        } else if ((g->tick & 1) == 0) blade_ember(g, FX_EMBER, -12 - (fx_rand(g) & 7));
    }
}

/* one tick of hers: what the stick asks for, how she moves, what the move she is in does, what she looks like */
static void player_tick(Game *g, int input, int pressed)
{
    Player *p = &g->p;
    Body *b = &p->b;
    int dir = ((input & IN_RIGHT) ? 1 : 0) - ((input & IN_LEFT) ? 1 : 0), px, py, was;

    remember_presses(g, pressed, dir);
    edge_open = L->open;
    if (p->state == PS_LEDGE || p->state == PS_CLIMB || p->state == PS_LOWER) {
        ledge_tick(g, input, pressed, dir);
        if (p->state != PS_NORMAL) { edge_open = 0; return; }
    }

    /* what she asks for: a duck, a special, a blow, a dodge, a vault, a spell */
    duck_tick(g, input, pressed, dir);
    read_motions(g, input, dir);
    if ((pressed & (IN_LEFT | IN_RIGHT)) && dir != 0 && !(input & IN_DOWN)) double_tap(g, dir);
    cancel_roll(g, input, pressed, dir);
    /* a blow pressed a little early comes as soon as she can strike */
    if (p->atk_buf > 0 && (p->state == PS_NORMAL || (p->state == PS_SLASH && p->timer >= T_SLASH_CANCEL && p->combo != 3)))
        pressed |= IN_ATTACK;
    was = p->state;
    if (rising_strike(g, input, pressed, dir)) pressed &= ~IN_ATTACK;
    if (dodge_tick(g, input, pressed, dir)) { edge_open = 0; return; }
    vault(g, dir);
    if (start_plunge(g, input, pressed, dir)) pressed &= ~IN_ATTACK;
    if (pressed & IN_ATTACK) strike_or_cast(g, input, dir);
    if (p->state != was || p->timer == 0 || was == PS_NORMAL) p->atk_buf = 0;      /* struck, or nothing came of it */
    spin_charge(g, input, pressed);

    run_tick(g, dir);
    jump_tick(g, input);
    move_player(g, dir);
    grab_ledge(g, dir);

    px = b->x >> 4; py = b->y >> 4;
    move_tick(g, input, pressed, dir, px, py);
    touch_enemies(g, px, py);
    if (g->magic < T_MAGIC_MAX) {           /* magic refills slowly */
        g->magic_t++;
        if (g->magic_t >= T_MAGIC_REGEN) { g->magic_t = 0; g->magic++; }
    }
    choose_frame(g, dir);
    burn_blade(g);
    edge_open = 0;
}

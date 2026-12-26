## Line-by-line port of game/game.c, the master spec for the whole game
## (movement, combat, enemies, bosses, magic, campaign), under the names of its parts. Integer maths only:
## positions and speeds are 1/16 pixel, one tick() is one 50 Hz frame. Every
## function here has a same-named one there, in the same order; tools/testing checks that they agree.
class_name GameLogic
extends RefCounted

const TILE := 16
const SCREEN_W := 320
const SCREEN_H := 256
const HUD_H := 16

const IN_LEFT := 1
const IN_RIGHT := 2
const IN_UP := 4
const IN_DOWN := 8
const IN_JUMP := 16
const IN_ATTACK := 32

const COLL_NONE := 0
const COLL_SOLID := 1
const COLL_ONEWAY := 2

# Tuning: mirrors game.h
const T_ACCEL := 4
const T_AIR_ACCEL := 4
const T_SKID := 10
const T_FRICTION := 6
const T_AIR_FRICTION := 1
const T_MAX_RUN := 32
const T_SKID_SHOW := 10
const T_LUNGE := 32
const THRUST_REACH := 8
const T_GRAVITY := 6
const T_JUMP_VEL := 128
const T_JUMP_CUT := 40
const T_MAX_FALL := 96
const T_JUMP_EASE := 22	# letting go of the jump early: the rise dies away this fast (not all at once)
const T_APEX := 16	# slower than this at the top of a held jump, gravity is halved
const T_NUDGE := 5	# px a jump that clips a corner overhead is moved aside to get past it
const T_COYOTE := 6
const T_JUMP_BUF := 7
const T_ATK_BUF := 8	# a press of fire is remembered this long till she can strike
const T_DODGE_BUF := 8	# ...and a dodge (a direction held, DOWN pressed)
const T_SLASH_LEN := 14
const T_SLASH_ON := 3
const T_SLASH_OFF := 8
const T_SLASH_CANCEL := 9
const T_HURT_LEN := 20
const T_HURT_BACK := 20	# a hit pushes her back this fast: about a tile
const T_INVULN := 75
const T_START_HP := 5
const T_START_LIVES := 2	# extra lives at the start and after a continue: with the one she is on, three tries
# the three ways to play, picked on the start menu (game.h says how they differ)
const SKILL_STORY := 0
const SKILL_STANDARD := 1
const SKILL_OLD := 2
const NUM_SKILLS := 3
const OLD_START_HP := 3
const OLD_CONTINUES := 3
const MAX_EASE := 6	# deaths to one boss that count (Story): each takes 1/8 off his health,
const T_EASE_TELE := 3	# ...and makes his wind-ups this many ticks longer,
const T_EASE_REST := 4	# ...and his pauses this many
const MENU_MAIN := 0	# the start menu's pages (menu_page); the second's choices are SKILL_*
const MENU_SKILL := 1
const MAIN_START := 0	# the first page's choices
const MAIN_CREDITS := 1
const NUM_MAIN := 2
const T_RESPAWN := 1500	# ticks of play before a grunt she killed comes back when its room is entered again
const MAX_GONE := 24	# grunts remembered as killed (oldest forgotten first)
const T_GEM_LIFE := 350	# ticks a dropped jewel lies before it fades (it blinks for the last 100)
const GEM_CRATE := 10	# gold in a crate's jewel (a grunt's: 4 + its region's theme)
const MAX_GOLD := 9999
const T_DIE_STOP := 24	# her death (game.h): the killing blow's freeze, then a tick of play in every DIE_SLOW
const DIE_SLOW := 3
const T_DIE_KNEEL := 45
const T_DIE_DOWN := 130
const T_DIE_PIT := 60
const T_DIE_SKIP := 15
const T_DIE_MAX := 300
const T_ASK_WAIT := 25
const ASK_NONE := 0	# the revive potion's question (ask): not up, or what the cursor is on
const ASK_USE := 1
const ASK_KEEP := 2
const ASK_LINES := ["", "REVIVE POTION?   > USE IT    KEEP IT", "REVIVE POTION?     USE IT  > KEEP IT"]
const T_OVER_WAIT := 50	# game over: ticks before fire continues
const OV_CONTINUE := 0	# game over's choices (over_cur), UP/DOWN + FIRE
const OV_VILLAGE := 1
const OV_GIVE_UP := 2
const NUM_OV := 3
const T_MAX_HP := 10	# the most hearts, in Story;
const HALF_MAX_HP := 8	# and where a heart found is worth half of one
const T_FLIP_LIFT := 112	# jumping up into the room above she rises at least this fast as it flips
const T_FLIP_SAFE := 40	# ticks after a screen flip that nothing hurts her
const T_BOSS_HP_ADD := 6	# a boss's health is BOSS_HP * (her hearts + this) / 12: as tuned at 6 hearts, x4/3 at 10
const T_ROLL_LEN := 18
const T_ROLL_BURST := 10	# the roll starts fast and eases off: this many ticks at the first speed,
const T_ROLL_SPEED := 56
const T_ROLL_EASE := 40	# ...the rest at this one
const T_ROLL_CANCEL := 5	# down-forward + fire: the fireball still comes this many ticks into the roll
const T_ROLL_JUMP := 12	# she can jump out of a roll from here on
const T_ROLL_SAFE := 8	# ticks after a roll or dash that touching an enemy doesn't hurt
const T_ROLL_REST := 8	# ticks before she can dodge again
const DUCK_H := 32	# her box ducking (DOWN held, standing): head-high shots pass over
const T_LAND_DIP := 5	# landing from a jump, standing: her knees give this long (only looks)
const T_LEDGE_HOLD := 8	# UP still held this long after she grabs a ledge: straight on up
const CAM_LOOK := 48	# px the camera looks ahead of her,
const CAM_TURN := 2	# ...swinging over by this much a tick when she turns (half that standing still)
const T_DASH_LEN := 14
const T_DASH_SPEED := 64
const T_MOTION := 12
const T_DTAP := 14
const T_WAVE_COST := 6
const T_CHARGE := 24
const T_SPIN_CHARGE := 40	# the whirlwind cut (the swordmaster's tome): fire held this long, let go
const T_SPIN_LEN := 20
const SPIN_REACH := 34
const SPIN_REACH_FIRE := 50
const T_RISE_VEL := 120
const T_RISE_SAFE := 8
const T_CAST_LEN := 10
const T_CLIMB_LEN := 18
const T_VAULT_VEL := 72
const T_VAULT_LEN := 40
const T_VAULT_LOOK := 12
const T_LAND_LEN := 22
const T_HARD_DROP := 192
const T_HURT_DROP := 272
const T_ROLL_BUF := 12
const T_ROLL_LATE := 6
const T_FAST_RUN := 44
const T_PLUNGE_VEL := 112
const T_POGO_VEL := 104
const T_POGO_SAFE := 10
const PLUNGE_W := 24
const PLUNGE_H := 28
const ROLL_H := 28
const VIEW_H := 240
const TILE_CRATE := 17
const TILE_THORN := 18
const TILE_CRACK := 19
const TILE_BARRIER := 20
const GP_SWORD := 1
const GP_FIRE := 2
const GP_DASH := 4
const GP_WATER := 8
const PICKUP_KIND := 20
# the regions, as in theme_order (levels/campaign.json)
enum { TH_VILLAGE, TH_FOREST, TH_CAVE, TH_MOUNTAIN, TH_CITY, TH_ICE, TH_KEEP }
const GATE_BOSS := 2	# Level.gate: a boss waits beyond it
const FLOOR_ROWS := 3	# the rows of ground at the bottom of a boss's arena
const BOSS_KIND := 10	# a boss: spawn kind BOSS_KIND + B_* (below it the grunts: 0 a walker, 1 a flyer)
# villagers: spawn kind NPC_KIND + who; fire beside one talks (the shopkeeper opens his shop)
const NPC_KIND := 200
const NPC_SHOP := 0
const NPC_OLD := 1
const NPC_YOUNG := 2
const NPC_W := 24
const NPC_H := 52
const NPC_REACH := 36
const T_TALK := 175
const SHOP_LIFE := 0
const SHOP_POTION := 1
const SHOP_BLADE := 2
const SHOP_LEAVE := 3
const NUM_SHOP := 4
const SM_NONE := 0
const SM_BOUGHT := 1
const SM_POOR := 2
const SM_FULL := 3
const PRICE_LIFE := 100
const PRICE_POTION := 150
const PRICE_BLADE := 200
const MAX_LIVES := 8	# extra lives
const MAX_BLADE := 2
const PU_HEART := 0
const PU_BLADE := 1
const PU_DASH := 2
const PU_SPIN := 3
const T_MAGIC_MAX := 16
const T_MAGIC_COST := 4
const T_MAGIC_REGEN := 20
const T_SHOT_SPEED := 80
const T_WAVE_SPEED := 48
const T_ENEMY_SPEED := 12
const T_ENEMY_HURT := 12
const T_ENEMY_DIE := 24
const T_KNOCK_X := 40
const T_KNOCK_Y := 40
const T_CARD_WAIT := 25
const T_DEMO_WAIT := 2000	# the title or its menu left alone this long: the game plays itself for a while
const T_CLEAR_WAIT := 75
const T_BOSS_ROAR := 56
const T_BOSS_INTRO := 100
const T_BOSS_DIE := 110
const T_BOSS_GUARD := 16	# after a blow lands a boss shrugs off the next ones this long (Enemy.hurt counts it down)
# what a boss throws flies at 3/4 of the speed his attacks are written with; what falls in an arc goes the same way, at
# T_ARC_SLOW / 64 of the speed and with the lighter T_ARC_GRAVITY that keeps its path the same
const T_ARC_GRAVITY := 4
const T_ARC_SLOW := 52
const SMASH_EASY := 5	# px round such a shot that her blade still catches it
const T_BAT_SPEED := 96	# a boulder or an orb struck back at the one who threw it
const MARK_AIMED := 64	# in a mark's payload: the one aimed at her (its bolt can be lured), or a low root of the sweep
const T_BOSS_FLINCH := 5	# ...of which the first ticks show his hurt frame
const T_NEVE_WALK := 30	# Neve beaten: she slumps, and after this Kaela walks over to her by herself
const T_NEVE_STAY := 60	# ...then stands by her this long before the story goes on

const PLAYER_W := 18
const PLAYER_H := 54
const ENEMY_W := 28
const ENEMY_H := 44
const FLYER_W := 28
const FLYER_H := 28
const BOSS_W := 40
const BOSS_H := 56
const SHOT_W := 12
const SHOT_H := 12
const SLASH_W := 32
const SLASH_H := 36
const SLASH_IN := 4
const SLASH_Y := 8

const MAX_ENEMIES := 12
const MAX_SHOTS := 16	# the Wind Harpy's feathers alone can be 12

const KF_IDLE0 := 0
const KF_RUN0 := 2
const KF_JUMP := 8
const KF_FALL := 9
const KF_SLASH0 := 10
const KF_SLASH1 := 11
const KF_SLASH2 := 12
const KF_HURT := 13
const KF_THRUST0 := 14
const KF_CLEAVE0 := 17
const KF_ROLL0 := 26
const KF_CAST := 30
const KF_BODY := 31
const KF_LEDGE0 := 31
const KF_CLIMB0 := 33
const KF_CLIMB2 := 35
const KF_LAND_HARD := 36
const KF_VAULT0 := 37
const KF_VAULT1 := 38
const KF_SKID := 39
const KF_ASLASH := 40
const KF_PLUNGE := 41
const KF_LUNGE := 42
const KF_TUMBLE0 := 43
const KF_FALLEN := KF_ROLL0 + 1	# dead, face down on the ground
const KF_DUCK := KF_ROLL0 + 3	# low, the blade in front: the roll's last frame
const EF_WALK0 := 0
const EF_ATK0 := 6
const EF_ATK1 := 7
const EF_HURT := 8
const EF_DIE0 := 9
const EF_DIE1 := 10
const GA_WALK := 0
const GA_WINDUP := 1
const GA_STRIKE := 2
const GK_SWING := 0
const GK_HEAVY := 1
const GK_CHARGE := 2
const GK_THROW := 3
const GK_CAST := 4
const GK_DIVE := 5
const GK_SPIT := 6
const T_GRUNT_STRIKE := 10
const T_GRUNT_HIT := 6
# per region (theme_order): walker a, walker b, flyer (grunts.inc.c grunt_attacks)
const GRUNT_ATTACKS := [
	GK_HEAVY, GK_SWING, GK_DIVE, GK_THROW, GK_SWING, GK_DIVE, GK_CHARGE, GK_CHARGE, GK_DIVE,
	GK_THROW, GK_HEAVY, GK_DIVE, GK_HEAVY, GK_SWING, GK_SPIT, GK_HEAVY, GK_SWING, GK_SPIT,
	GK_CAST, GK_SWING, GK_SPIT, GK_SWING, GK_SWING, GK_DIVE]
const GK_WINDUP := [18, 22, 20, 20, 24, 18, 22]
const GK_REST := [40, 50, 60, 70, 80, 50, 70]
const GK_REACH := [22, 34, 12, 150, 170, 56, 150]

const PS_NORMAL := 0
const PS_SLASH := 1
const PS_HURT := 2
const PS_ROLL := 3
const PS_CAST := 4
const PS_LEDGE := 5
const PS_CLIMB := 6
const PS_DASH := 7
const PS_LOWER := 8
const PS_VAULT := 9
const PS_LAND := 10
const PS_CHARGE := 11
const PS_RISE := 12
const PS_PLUNGE := 13
const PS_SPIN := 14
const PS_DEAD := 15
const FX_EMBER := 0
const FX_CINDER := 1
const FX_SPARK := 2
const FX_FLAME := 3
const FX_DROP := 4
const FX_FROST := 5
const FX_BURST := 6
const MAX_FX := 16
# points along the Fireblade in each frame (tools/art/fire/blade_points.py; effects.inc.c kaela_blade)
const KAELA_BLADE := [
	3, 28, 5, 29, 7, 30, 10, 32,
	4, 30, 8, 35, 12, 36, 16, 42,
	-5, 25, -7, 26, -13, 29, -17, 31,
	-3, 24, -4, 25, -5, 26, -8, 26,
	-7, 29, -6, 28, -4, 26, -3, 25,
	-4, 25, -7, 26, -10, 28, -16, 31,
	-3, 25, -4, 24, -5, 26, -8, 26,
	-2, 25, -4, 26, -4, 27, -5, 28,
	-18, 37, -13, 34, -10, 33, -9, 32,
	-8, 21, -9, 20, -9, 20, -8, 20,
	-10, -12, -6, -10, -1, -10, 5, -7,
	25, 26, 31, 24, 36, 22, 42, 23,
	41, 5, 45, 14, 39, 18, 31, 24,
	-9, 44, -5, 38, -3, 35, -2, 33,
	-20, 35, -16, 33, -13, 30, -8, 28,
	20, 4, 19, 3, 19, 3, 18, 3,
	46, 16, 41, 17, 36, 15, 32, 15,
	-8, -22, -4, -23, 0, -22, 7, -19,
	29, 1, 33, 16, 39, 28, 40, 36,
	29, 46, 37, 51, 41, 49, 43, 51,
	-1, -1, -1, -1, -1, -1, -1, -1,
	-1, -1, -1, -1, -1, -1, -1, -1,
	-1, -1, -1, -1, -1, -1, -1, -1,
	-1, -1, -1, -1, -1, -1, -1, -1,
	-1, -1, -1, -1, -1, -1, -1, -1,
	-1, -1, -1, -1, -1, -1, -1, -1,
	27, 47, 30, 47, 36, 49, 39, 50,
	29, 51, 32, 51, 36, 51, 40, 52,
	-1, -1, -1, -1, -1, -1, -1, -1,
	-16, 52, -12, 47, -8, 44, -6, 43,
	32, 6, 37, 4, 35, 2, 36, 0,
	-1, -1, -1, -1, -1, -1, -1, -1,
	-1, -1, -1, -1, -1, -1, -1, -1,
	-1, -1, -1, -1, -1, -1, -1, -1,
	-1, -1, -1, -1, -1, -1, -1, -1,
	-1, -1, -1, -1, -1, -1, -1, -1,
	-10, 37, -13, 40, -18, 43, -21, 45,
	-23, 45, -20, 44, -17, 41, -13, 36,
	-10, 25, -14, 27, -17, 30, -20, 33,
	-6, 38, -9, 40, -12, 44, -15, 48,
	9, -12, 19, -11, 27, -6, 31, 5,
	12, 50, 12, 46, 10, 42, 13, 37,
	-18, 26, -14, 32, -11, 28, -6, 29,
	-2, 37, 0, 36, 0, 34, 1, 34,
	13, 31, 12, 31, 12, 30, 10, 30,
	15, 41, 15, 40, 16, 40, 16, 38,
	5, 45, 6, 45, 6, 46, 8, 46
]
const ES_OFF := 0
const ES_ALIVE := 1
const ES_DYING := 2
const ES_NPC := 3	# a villager (blows and shots pass him by)
const ET_WALKER := 0
const ET_FLYER := 1
const ET_BOSS := 2
const ET_NPC := 3
const B_ORC := 0
const B_TREE := 1
const B_ROCK := 2
const B_WIND := 3
const B_STORM := 4
const B_SISTER := 5
const B_WARLOCK := 6
const BA_MOVE := 0
const BA_TELE := 1
enum { SFX_SLASH, SFX_SLASH_HIT, SFX_ENEMY_DIE, SFX_PLAYER_HURT, SFX_PLAYER_DIE, SFX_JUMP, SFX_LAND,
	SFX_ROLL, SFX_FIRE_CAST, SFX_ICE_CAST, SFX_BOSS_TELEGRAPH, SFX_BOSS_HIT, SFX_BOSS_DIE,
	SFX_ROCK_SLAM, SFX_WIND_GUST, SFX_THUNDER, SFX_SHOT_HIT, SFX_PICKUP, SFX_CARD_ADVANCE, NUM_SFX }
const BA_ACT := 2
const BA_RECOVER := 3
const BA_ROAR := 4
const BA_STUN := 5
const PA_A := 0	# Enemy.atk of the painted bosses: which of their attacks
const PA_B := 1
const PA_C := 2
# painted boss frames (game.h BF_*)
const BF_WALK0 := 0
const BF_ROAR := 4
const BF_HURT := 5
const BF_WIND_A := 6
const BF_HIT_A := 7
const BF_WIND_B := 8
const BF_HIT_B := 9
const BF_DOWN := 10
const BF_DEAD := 11
## the bosses' shots' own pictures (game.h SF_*)
enum { SF_FIRE, SF_ROCK, SF_ROLL, SF_WIND, SF_BOLT, SF_SHARD, SF_SHARD_DOWN, SF_SHARD_UP, SF_SHARD_FALL, SF_SHARD_RISE,
	SF_ORB, SF_ORB_LOW, SF_MARK, SF_MARK_SKY, SF_VINE }
const NUM_SF := SF_VINE + 5	# (five lengths of root)
const SHOT_VINE_STEP := 14
const SH_FIRE := 0
const SH_ICE := 1
const SH_ROCK := 2
const SH_WIND := 3
const SH_BOLT := 4
const SH_SHARD := 5
const SH_ORB := 6
const SH_MARK := 7
const SH_VINE := 8
const SH_WATER := 9
const SH_SPARK := 10
const SH_EMBER := 11
const SH_HEART := 12
const SH_BLADE := 13
const SH_SCROLL := 14
const SH_TOME := 15
const SH_GEM := 16	# a jewel dropped by a grunt or a crate: its payload in gold
const MODE_TITLE := 0
const MODE_CARD := 1
const MODE_PLAY := 2
const MODE_END := 3
const MODE_MAP := 4
const MODE_OVER := 5
const MODE_SHOP := 6
const MODE_MENU := 7
const STAGE_TITLE := 0
const STAGE_CARD := 1
const STAGE_LEVEL := 2
const STAGE_END := 3
const STAGE_CREDITS := 4
const RW_HEAL := 1	# (no effect: she is healed at the start of every level)
const RW_MAXHP := 2
const RW_FIRE := 4
const RW_ICE := 8
const RW_INLINE := 16

const BOSS_HP := [24, 34, 64, 36, 48, 56, 62]	# the golem's armour crumbles first
const BOSS_FLIES := [0, 0, 0, 1, 1, 0, 0]
const GOLEM_PARTS := 4
const SHRINE_TOP := 26	# px above the scroll's or the tome's pickup top: the top of the stone it lies on
const ALTAR_SLOT := 27	# px above the Fireblade pickup's top: where its blade goes into the altar's stone
# the golem's armour: offsets from his feet (the middle of the bottom of his box), facing right
const CHUNK_DX := [4, -22, 24, -22]
const CHUNK_DY := [-84, -64, -60, -34]
const BOSS_BOX_W := [40, 40, 48, 40, 36, 24, 32]
const BOSS_BOX_H := [80, 88, 80, 72, 72, 56, 76]

class Body:
	var x := 0
	var y := 0
	var vx := 0
	var vy := 0
	var w := 0
	var h := 0
	var on_ground := false

class Player:
	var b := Body.new()
	var facing := 0
	var state := 0
	var timer := 0
	var coyote := 0
	var jump_buf := 0
	var hp := 0
	var invuln := 0
	var hit_mask := 0
	var combo := 0
	var skid := 0
	var anim_acc := 0
	var frame := 0
	var visible := false
	var ledge_x := 0
	var ledge_y := 0
	var ledge_cd := 0
	var m_down := 0
	var m_fwd := 0
	var m_dir := 0
	var top_y := 0
	var roll_buf := 0
	var tap_dir := 0
	var tap_t := 0
	var m_dp := 0
	var m_fwd2 := 0
	var m_fdir := 0
	var fast := 0
	var touch_safe := 0
	var hold := 0	# ticks fire has been held for the whirlwind cut
	var spin_face := 0	# the way she faced as the spin began
	var atk_buf := 0	# ticks left of a remembered press of fire
	var dodge := 0	# ticks left of a remembered dodge, and its way
	var dodge_dir := 0
	var rest := 0	# ticks before she can dodge again
	var down_t := 0	# ticks left for a second tap of DOWN: she drops through the plank she stands on
	var dip := 0	# ticks left of a landing's bent knees

class Effect:
	var type := 0
	var life := 0
	var t := 0
	var x := 0
	var y := 0
	var vx := 0
	var vy := 0

class Enemy:
	var b := Body.new()
	var type := 0
	var boss := 0
	var state := 0
	var facing := 0
	var hp := 0
	var max_hp := 0
	var hurt := 0
	var timer := 0
	var ai := 0
	var ai_t := 0
	var atk := 0
	var phase2 := false
	var parts := 0		# the golem: boulders of his armour left (GOLEM_PARTS at first)
	var struck := 0		# blows that told: since the orc last charged, the storm lord last let go; the warlock blinks away after one
	var home_x := 0
	var home_y := 0
	var frame := 0
	var visible := false
	var spawn := 0	# its index in the room's spawn list (gone_id)

class Shot:
	var active := false
	var type := 0
	var hostile := false
	var x := 0
	var y := 0
	var vx := 0
	var vy := 0
	var life := 0
	var payload := 0
	var gravity := 0

var C: Level.Campaign
var L: Level
var mode := 0
var stage := 0
var mode_timer := 0
var serial := 0
var level := 0
var max_hp := 0
var has_fire := false
var has_ice := false
var magic := 0
var magic_t := 0
var p := Player.new()
var e: Array[Enemy] = []
var num_enemies := 0
var s: Array[Shot] = []
var boss := -1
var clear_t := 0
var cam_x := 0
var cam_look := 0	# px the camera looks ahead (CAM_LOOK, eased over as she turns)
var prev_input := 0
var tick_count := 0
var deaths := 0
var play_ticks := 0
var hitstop := 0
var shake := 0
var check_x := 0                # checkpoint in px, in room check_level, reset per stage
var check_y := 0
var check_level := 0
var has_dash := false
var has_spin := false	# the swordmaster's tome: hold fire, let go
var gates := [0, 0, 0, 0]         # gates broken open in this area (bits by id)
var taken := 0                    # pickups collected (bits by id)
var card_ret := 0                 # a pickup's card on show mid-level: the level's stage to go back to
var room := PackedByteArray()     # the room's tiles, as broken open so far
var above := PackedByteArray()    # a byte a column (from the one left of the room): the solid tiles past the room's top edge
var below := PackedByteArray()    # ... and past its bottom edge: bit n is n tiles further out
var edge_open := 0                # while Kaela moves: the room's open edges lead on
var sfx := 0                    # SFX_* bits raised during the last tick
var warned := false             # the rumble near a boss gate was felt (once a stage)
var lift := false               # from jumping up into the room above till the top of her arc: the jump is not cut short
var safe := 0                   # ticks after a screen flip that nothing can hurt her
var fx: Array[Effect] = []
var fx_next := 0
var fx_seed := 0
var potion := false             # a revive potion: when she dies she may drink it (ask)
var dead_t := 0                 # PS_DEAD: ticks since she came down, or fell out of the world
var ask := 0                    # "revive potion?" is up after her death: ASK_* ...
var ask_t := 0                  # ... and ticks since fire was last pressed
var blade := 0                  # sword upgrades bought (MAX_BLADE)
var talk := 0                   # the villager whose words are up ...
var talk_t := 0                 # ... and ticks left of them
var shop_cur := 0               # MODE_SHOP: the item the cursor is on
var shop_msg := 0               # SM_*
var seen := {}                  # rooms (levels) she has been in this game: the pause map
var gold := 0                   # jewels picked up, to spend in the villages' shops (MAX_GOLD)
var lives := 0                  # extra lives left: a death with none is a game over, then a continue from the level's start (or its second half)
var inf_lives := false          # the title screen's cheat: deaths cost no life
var cheat_pos := 0              # how much of the cheat's sequence has been pressed on the title
var gone_id: Array[int] = []    # grunts killed: room * 64 + spawn + 1 ...
var gone_t: Array[int] = []     # ... and play_ticks then
var gone_next := 0
var stop_press := 0             # buttons pressed during an impact freeze, handed on after it
var ret_stage := 0              # back in a village to shop (go_village): the stage she goes back to, 0 none
var ret_level := 0              # ...and where in it: the room, px, the gates broken there
var ret_x := 0
var ret_y := 0
var ret_gates := [0, 0, 0, 0]
var credits := 0                # the credits' room + 1, 0 not in them
var credits_t := 0              # ticks in it
var credits_menu := false       # opened from the start menu: back to it after them
var demo := 0                   # the demo playing + 1, 0 none
var demo_t := 0                 # ticks in it
var demo_next := 0              # the one whose turn it is
var idle := 0                   # ticks the title and its menu have been left alone
var tape: Array = []            # a recording that plays her (the credits', a demo's): [input, ticks] runs
var tape_at := 0                # the next run
var tape_left := 0              # ticks left of the run before that
var tape_in := 0                # its input
var tape_prev := 0              # last tick's input
var over_cur := 0               # game over: the choice the cursor is on (OV_*)
var skill := SKILL_STANDARD     # the way she plays (SKILL_*); Standard till the menu says otherwise
var menu_page := 0              # MODE_MENU: MENU_*, the choice the cursor is on
var menu_cur := 0
var half := false               # Standard, Old School: the last of her max_hp hearts is only a half (it still takes a whole blow)
var continues := 0              # Old School: continues left
var carry := 0                  # Old School: the hearts she takes on into the next level, 0 = all of them
var ease_n := 0                 # Story: how often the boss of that room has felled her (MAX_EASE; Game.ease)
var ease_level := 0

func _init(campaign: Level.Campaign) -> void:
	C = campaign
	game_init()

# ---------------- collision.inc.c: tiles, gates, and moving a box among them

func coll_at(tx: int, ty: int) -> int:
	if tx < 0 and not (edge_open & 1):
		return COLL_SOLID
	if tx >= L.w and not (edge_open & 2):
		return COLL_SOLID
	if tx < -1 or tx > L.w:
		return COLL_NONE
	if ty < 0:
		return COLL_SOLID if ty >= -8 and (above[tx + 1] >> (-1 - ty)) & 1 else COLL_NONE
	if ty >= L.h:
		return COLL_SOLID if ty < L.h + 8 and (below[tx + 1] >> (ty - L.h)) & 1 else COLL_NONE
	if tx < 0 or tx >= L.w:
		return COLL_NONE
	return L.coll[room[ty * L.w + tx]]

func box_free(x: int, y: int, w: int, h: int) -> bool:
	for ty in range(y >> 4, ((y + h - 1) >> 4) + 1):
		for tx in range(x >> 4, ((x + w - 1) >> 4) + 1):
			if coll_at(tx, ty) == COLL_SOLID:
				return false
	return true

func hit_gates(x: int, y: int, w: int, h: int, power: int) -> bool:
	var hit := false
	for i in L.gates.size() / 3:
		var tx := L.gates[i * 3]
		var ty := L.gates[i * 3 + 1]
		var id := L.gates[i * 3 + 2]
		var t := room[ty * L.w + tx]
		if not t or not overlap(x, y, w, h, tx * TILE, ty * TILE, TILE, TILE):
			continue
		var need := (GP_SWORD | GP_DASH) if t == TILE_CRATE else (GP_FIRE | GP_DASH) if t == TILE_THORN \
			else GP_DASH if t == TILE_CRACK else GP_WATER
		if not (power & need):
			continue
		gates[id >> 5] |= 1 << (id & 31)
		for j in L.gates.size() / 3:
			if L.gates[j * 3 + 2] == id:	# and it bursts: splinters, burning brambles, rubble, steam
				room[L.gates[j * 3 + 1] * L.w + L.gates[j * 3]] = 0
				spawn_fx_r(FX_FLAME if t == TILE_THORN else FX_FROST if t == TILE_BARRIER else FX_CINDER,
					L.gates[j * 3] * TILE + TILE / 2, L.gates[j * 3 + 1] * TILE + TILE / 2,
					-16, 31, -8, 31, 14)
		sfx |= 1 << SFX_ROCK_SLAM
		shake = 6
		hit = true
		if t == TILE_CRATE:	# a jewel in the crate
			spawn_shot(SH_GEM, tx * TILE + 2, ty * TILE, 0, -64, false, T_GEM_LIFE, GEM_CRATE)
	return hit

func move_x(b: Body) -> bool:
	b.x += b.vx
	var l := b.x >> 4
	var r := l + b.w - 1
	var t := b.y >> 4
	var bt := t + b.h - 1
	if b.vx > 0:
		var tx := r >> 4
		for ty in range(t >> 4, (bt >> 4) + 1):
			if coll_at(tx, ty) == COLL_SOLID:
				b.x = (tx * TILE - b.w) << 4
				b.vx = 0
				return true
	elif b.vx < 0:
		var tx := l >> 4
		for ty in range(t >> 4, (bt >> 4) + 1):
			if coll_at(tx, ty) == COLL_SOLID:
				b.x = ((tx + 1) * TILE) << 4
				b.vx = 0
				return true
	return false

func move_y(b: Body) -> void:
	var old_bottom := ((b.y + 15) >> 4) + b.h - 1
	b.y += b.vy
	b.on_ground = false
	var l := b.x >> 4
	var r := l + b.w - 1
	var t := b.y >> 4
	var bt := ((b.y + 15) >> 4) + b.h - 1
	if b.vy > 0:
		var ty := bt >> 4
		for tx in range(l >> 4, (r >> 4) + 1):
			var c := coll_at(tx, ty)
			if c == COLL_SOLID or (c == COLL_ONEWAY and old_bottom < ty * TILE):
				b.y = (ty * TILE - b.h) << 4
				b.vy = 0
				b.on_ground = true
				return
	elif b.vy < 0:
		var ty := t >> 4
		for tx in range(l >> 4, (r >> 4) + 1):
			if coll_at(tx, ty) == COLL_SOLID:
				b.y = ((ty + 1) * TILE) << 4
				b.vy = 0
				return

# the pull of the ground, up to the fastest fall
static func fall(b: Body) -> void:
	b.vy = mini(b.vy + T_GRAVITY, T_MAX_FALL)

# px, the middle of it
static func mid_x(b: Body) -> int:
	return (b.x >> 4) + b.w / 2

static func overlap(ax: int, ay: int, aw: int, ah: int, bx: int, by: int, bw: int, bh: int) -> bool:
	return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah

static func toward_zero(v: int, amount: int) -> int:
	if v > amount:
		return v - amount
	if v < -amount:
		return v + amount
	return 0

static func sign_of(v: int) -> int:
	return -1 if v < 0 else 1

# ---------------- effects.inc.c: the small effects: sparks, embers, dust

func fx_rand() -> int:
	fx_seed = (fx_seed * 25173 + 13849) & 0xffff
	return fx_seed >> 8

func spawn_fx(type: int, x: int, y: int, vx: int, vy: int, life: int) -> void:
	var f := fx[fx_next]
	fx_next = (fx_next + 1) & (MAX_FX - 1)
	f.type = type
	f.life = life
	f.t = 0
	f.x = x << 4
	f.y = y << 4
	f.vx = vx
	f.vy = vy

func spawn_fx_r(type: int, x: int, y: int, vx: int, rx: int, vy: int, ry: int, life: int) -> void:
	var a := fx_rand() & rx
	var b := fx_rand() & ry
	spawn_fx(type, x, y, vx + a, vy - b, life)

func cinders(x: int, y: int, dir: int, n: int) -> void:
	while n > 0:
		n -= 1
		var vx := (fx_rand() & 31) + 8
		var vy := -(fx_rand() & 31) - 16
		if (fx_rand() & 1) if dir == 0 else dir < 0:
			vx = -vx
		spawn_fx(FX_CINDER, x, y, vx, vy, 12 + (fx_rand() & 7))

func blade_ember(type: int, vy: int) -> void:
	var k := (p.frame * 4 + (fx_rand() & 3)) * 2
	var bx: int = KAELA_BLADE[k]
	var by: int = KAELA_BLADE[k + 1]
	if bx == -1 and by == -1:
		return
	var x := ((p.b.x >> 4) + bx) if p.facing > 0 else ((p.b.x >> 4) + PLAYER_W - 1 - bx)
	spawn_fx_r(type, x, (p.b.y >> 4) + p.b.h - PLAYER_H + by, -8, 15, vy, 0, 10 + (fx_rand() & 7))

func fx_tick() -> void:
	for f in fx:
		if f.life <= 0:
			continue
		f.life -= 1
		f.t += 1
		f.x += f.vx
		f.y += f.vy
		if f.type == FX_EMBER or f.type == FX_FLAME:
			f.vy -= 1
			f.vx -= f.vx >> 3
		elif f.type == FX_CINDER or f.type == FX_DROP:
			f.vy += 4
		elif f.type == FX_FROST:
			f.vx -= f.vx >> 2
			f.vy -= f.vy >> 2

# ---------------- damage.inc.c: hearts, and blows given and taken

# a heart found: one more, or half of one but in Story (two halves make a heart; she is as strong with the half)
func more_hearts() -> void:
	carry = 0	# (and it heals her)
	if half:
		half = false
	elif max_hp < (T_MAX_HP if skill == SKILL_STORY else HALF_MAX_HP):
		max_hp += 1
		half = skill != SKILL_STORY

# the hearts she would have in Story (the bosses are as sturdy in the other modes)
func hearts_found() -> int:
	if skill == SKILL_STORY:
		return max_hp
	return mini(T_START_HP + 2 * (max_hp - (OLD_START_HP if skill == SKILL_OLD else T_START_HP)) - (1 if half else 0), T_MAX_HP)

# a new game's way to play
func set_skill(k: int) -> void:
	skill = k
	ease_n = 0
	half = false
	carry = 0
	continues = OLD_CONTINUES
	if k == SKILL_STORY:
		inf_lives = true
	if k == SKILL_OLD:
		max_hp = OLD_START_HP

func hurt_player(from_x: int) -> void:
	var px := p.b.x >> 4
	if p.state == PS_DEAD or p.invuln > 0 or safe > 0 or p.state == PS_ROLL or p.state == PS_DASH \
			or (p.state == PS_RISE and p.timer < T_RISE_SAFE):
		return
	if boss >= 0 and e[boss].state != ES_ALIVE:
		return	# the boss is beaten: nothing hurts now
	p.hp -= 1
	# the warlock (the last fight, when she has every heart) takes two (Story: till he has felled her once)
	if p.hp > 0 and ease_n == 0 and boss >= 0 and e[boss].boss == B_WARLOCK:
		p.hp -= 1
	sfx |= 1 << SFX_PLAYER_HURT
	hitstop = 4
	shake = 8
	p.invuln = T_INVULN
	# her last heart gone as her blow comes down on a boss: the blow still lands (if it fells him, she lives)
	if p.hp <= 0 and boss >= 0 and p.state == PS_SLASH and p.timer <= T_SLASH_OFF:
		return
	if p.state == PS_SPIN:
		p.facing = p.spin_face
	p.state = PS_HURT
	p.timer = 0
	p.hold = 0
	p.b.vx = -T_HURT_BACK if px + PLAYER_W / 2 < from_x else T_HURT_BACK
	p.b.vy = -48

# what her blow does to a boss as he stands: 0 it does nothing, else what it takes off him (damage.inc.c boss_open)
func boss_open(en: Enemy, dmg: int) -> int:
	var by_blade := p.state == PS_SLASH or p.state == PS_SPIN
	var ex := (en.b.x >> 4) + en.b.w / 2
	var px := (p.b.x >> 4) + PLAYER_W / 2
	var away := -1 if px < ex else 1
	var near := absi(px - ex) < 72
	if en.ai == BA_STUN:
		return dmg + (dmg + 1) / 2
	en.struck += 1	# (the orc, the storm lord, the warlock: they won't stand there and take it)
	if (en.parts > 0 and dmg < 6) or (BOSS_FLIES[en.boss] and (en.ai == BA_MOVE or en.ai == BA_RECOVER \
			or (en.boss == B_WIND and en.ai == BA_ACT and en.atk == PA_B))):
		return (dmg + 1) / 2
	if en.boss == B_SISTER and en.ai == BA_MOVE:
		spawn_fx(FX_FROST, ex + away * 18, (en.b.y >> 4) + 20, away * 24, -24, 10)
		spawn_fx(FX_SPARK, ex + away * 18, (en.b.y >> 4) + 20, 0, 0, 8)
		sfx |= 1 << SFX_SHOT_HIT
		if by_blade and near:	# steel on steel: she's pushed off, and the answer comes at once
			p.b.vx = away * 32
			if hitstop < 3:
				hitstop = 3
			en.ai_t = 100
		return 0
	if en.boss == B_SISTER and en.ai == BA_ACT and en.atk == PA_A and by_blade and near:
		p.b.vx = away * 32
		boss_stagger(en)	# the clash
	return dmg

# beaten: a grunt drops a jewel, a boss lies where he fell
func fell_enemy(en: Enemy, dir: int) -> void:
	var cx := mid_x(en.b)
	var cy := (en.b.y >> 4) + en.b.h / 2
	en.state = ES_DYING
	if en.type == ET_BOSS:
		en.timer = T_BOSS_DIE
		sfx |= 1 << SFX_BOSS_DIE
		hitstop = 12
		shake = 24
		for sh in s:	# his shots die with him
			if sh.hostile:
				sh.active = false
		if en.boss == B_SISTER:	# Neve is beaten, not killed
			p.invuln = 0
			en.ai_t = 0
	else:
		en.timer = T_ENEMY_DIE
		sfx |= 1 << SFX_ENEMY_DIE
		hitstop = 5
		if shake < 4:
			shake = 4
		# the jewel hops away from her blow
		spawn_shot(SH_GEM, cx - SHOT_W / 2, cy - SHOT_H / 2, dir * 16, -72, false, T_GEM_LIFE, 4 + L.theme)
		# remembered: it stays dead a while if she comes back
		gone_id[gone_next] = level * 64 + en.spawn + 1
		gone_t[gone_next] = play_ticks
		gone_next = (gone_next + 1) % MAX_GONE
	spawn_fx(FX_BURST, cx, cy, 0, 0, 10)
	cinders(cx, cy, 0, 5 if has_fire else 2)

func damage_enemy(i: int, dmg: int, dir: int) -> void:
	var en := e[i]
	var is_boss := en.type == ET_BOSS
	# a burst of sparks on the side she struck from; with the Fireblade, burning cinders fly on (only looks)
	var hx := mid_x(en.b) - dir * (en.b.w / 4)
	var hy := (en.b.y >> 4) + en.b.h / 3
	spawn_fx(FX_SPARK, hx, hy, 0, 0, 8)
	if has_fire:
		cinders(hx, hy, dir, 4 if dmg >= 4 else 2)
	if is_boss:	# roaring, or struck a moment ago: blows glance off a boss
		if en.ai == BA_ROAR or en.hurt > 0:
			return
		dmg = boss_open(en, dmg)
		if dmg == 0:
			return
	en.hp -= dmg
	en.hurt = T_BOSS_GUARD if is_boss else T_ENEMY_HURT
	# the heavier the blow, the longer the action stops on it (a boss's fight keeps its own rhythm)
	hitstop = 3 if is_boss else 2 + (1 if dmg >= 3 else 0) + (1 if dmg >= 4 else 0)
	if dmg >= 4 and shake < 4:
		shake = 4
	sfx |= 1 << (SFX_BOSS_HIT if is_boss else SFX_SLASH_HIT)
	if not is_boss:
		en.b.vx = dir * T_KNOCK_X
		en.b.vy = 0 if en.type == ET_FLYER else -T_KNOCK_Y
	if en.hp <= 0:
		fell_enemy(en, dir)

# the part of a blow that is the trader's sharpening, when it doesn't count: on a boss it bites only while he is stunned,
# or she could stand and strike till he falls (Story: always)
func sharp_lost(en: Enemy) -> int:
	return blade if en.type == ET_BOSS and en.ai != BA_STUN and skill != SKILL_STORY else 0

# a boss knocked off his stride: he stands (or falls) stunned, and her blows bite deeper
func boss_stagger(en: Enemy) -> void:
	if en.state != ES_ALIVE or en.ai == BA_ROAR:
		return
	en.ai = BA_STUN
	en.ai_t = 0
	en.b.vx = 0
	if shake < 14:
		shake = 14
	sfx |= 1 << SFX_ROCK_SLAM
	spawn_fx(FX_BURST, (en.b.x >> 4) + en.b.w / 2, (en.b.y >> 4) + en.b.h / 3, 0, 0, 12)

# ---------------- shots.inc.c: shots, launched and in flight: hers, the grunts' and the bosses'

# something a boss threw, on its way: it goes on until it meets something or leaves the arena, however long that takes
# (never out in mid-air: she has to be able to trust what she sees)
func boss_shot(sh: Shot) -> bool:
	return sh.hostile and boss >= 0 and sh.type <= SH_ORB and sh.type != SH_BOLT

func spawn_shot(type: int, x: int, y: int, vx: int, vy: int, hostile: bool, life: int, payload: int) -> void:
	if type == SH_GEM:	# jewels leave room for the fight's shots
		var n := 0
		for i in MAX_SHOTS:
			if not s[i].active:
				n += 1
		if n <= 7:
			return
	for i in MAX_SHOTS:
		var sh := s[i]
		if sh.active:
			continue
		sh.active = true
		sh.type = type
		sh.hostile = hostile
		sh.x = x << 4
		sh.y = y << 4
		sh.vx = vx
		sh.vy = vy
		sh.life = life
		sh.payload = payload
		sh.gravity = T_GRAVITY if (type == SH_ROCK and (vy != 0 or vx == 0)) or type == SH_GEM else 0	# (a stone sent off level rolls along)
		if boss_shot(sh):	# slower than written (above)
			if sh.gravity:
				sh.gravity = T_ARC_GRAVITY
				sh.vx = vx * T_ARC_SLOW / 64
				sh.vy = vy * T_ARC_SLOW / 64
			else:
				sh.vx = vx * 3 / 4
				sh.vy = vy * 3 / 4
		return

## which picture (SF_*) a shot has in a boss's arena; -1 the small ones (projectiles.png, by type)
func shot_frame(sh: Shot) -> int:
	if boss < 0:
		return -1
	var dx := absi(sh.vx)
	var dy := absi(sh.vy)
	var up := (L.h - FLOOR_ROWS) * TILE - SHOT_H - (sh.y >> 4)
	match sh.type:
		SH_FIRE: return SF_FIRE if sh.hostile else -1
		SH_ROCK: return SF_ROCK if sh.gravity or not sh.hostile else SF_ROLL
		SH_WIND: return SF_WIND
		SH_BOLT: return SF_BOLT
		SH_SHARD:	# the way it flies, to the nearest eighth of a turn
			if dy * 5 < dx * 2:
				return SF_SHARD
			if dx * 5 < dy * 2:
				return SF_SHARD_FALL if sh.vy > 0 else SF_SHARD_RISE
			return SF_SHARD_DOWN if sh.vy > 0 else SF_SHARD_UP
		SH_ORB: return SF_ORB_LOW if sh.hostile and dy == 0 and up <= 1 else SF_ORB
		SH_MARK: return SF_MARK_SKY if (sh.payload & ~MARK_AIMED) == SH_BOLT else SF_MARK
		SH_VINE:	# as long as it has risen
			return SF_VINE + mini((sh.payload - (sh.y >> 4) + SHOT_VINE_STEP / 2) / SHOT_VINE_STEP, 4)
	return -1

# the bolt aimed at her comes down through the one who called it (the storm lord, the warlock): lured onto himself
func own_bolt(sh: Shot, sx: int, sy: int) -> void:
	var en := e[boss]
	if (en.boss != B_STORM and en.boss != B_WARLOCK) or en.state != ES_ALIVE or en.ai == BA_STUN or en.ai == BA_ROAR:
		return
	if not overlap(sx, sy, SHOT_W, SHOT_H, en.b.x >> 4, en.b.y >> 4, en.b.w, en.b.h):
		return
	sh.payload = 0
	en.hurt = 0
	damage_enemy(boss, 3, 1)
	boss_stagger(en)

# is the shot on her?
func on_player(sh: Shot) -> bool:
	return overlap(sh.x >> 4, sh.y >> 4, SHOT_W, SHOT_H, p.b.x >> 4, p.b.y >> 4, PLAYER_W, p.b.h)

# a jewel: falls, bounces, lies a while for her to pick up
func gem_tick(sh: Shot) -> void:
	sh.vy = mini(sh.vy + sh.gravity, T_MAX_FALL)
	sh.x += sh.vx
	var col := ((sh.x >> 4) + SHOT_W / 2) >> 4
	if coll_at(((sh.x >> 4) + (SHOT_W if sh.vx > 0 else 0)) >> 4, ((sh.y >> 4) + SHOT_H / 2) >> 4) == COLL_SOLID:
		sh.x -= sh.vx
		sh.vx = -sh.vx / 2
	sh.y += sh.vy
	var row := ((sh.y >> 4) + SHOT_H) >> 4
	if sh.vy > 0 and coll_at(col, row) != COLL_NONE and coll_at(col, row - 1) != COLL_SOLID:
		sh.y = ((row << 4) - SHOT_H) << 4
		sh.vy = -sh.vy / 3 if sh.vy > 40 else 0
		sh.vx = sh.vx / 2
	sh.life -= 1
	if sh.life <= 0 or (sh.y >> 4) > L.h * TILE:
		sh.active = false
		return
	if on_player(sh):
		sh.active = false
		gold = mini(gold + sh.payload, MAX_GOLD)
		sfx |= 1 << SFX_PICKUP

# a power is hers: a flash and a jolt, then its card straight away
func take_power(sh: Shot) -> void:
	var x := (sh.x >> 4) + SHOT_W / 2
	var y := (sh.y >> 4) - (ALTAR_SLOT if sh.type == SH_BLADE else SHRINE_TOP)
	var card: int = C.pickup_card[sh.type - SH_HEART]
	if sh.type == SH_BLADE:
		has_fire = true
		serial += 1	# (the front ends swap in her Fireblade frames)
	elif sh.type == SH_SCROLL:
		has_dash = true
	else:
		has_spin = true
	hitstop = 25
	shake = 12
	spawn_fx(FX_BURST, x, y - 20, 0, 0, 16)
	cinders(x, y, 0, 8)
	if card >= 0:	# play goes on after it, as it was
		card_ret = stage
		stage = card
		mode = MODE_CARD
		mode_timer = 0
		hitstop = 0
		shake = 0
		serial += 1

# a pickup: waits where it is for her
func pickup_tick(sh: Shot) -> void:
	var x := (sh.x >> 4) + SHOT_W / 2
	sh.life = 2
	if sh.type == SH_BLADE:	# the Fireblade in its altar: embers rise, flames lick it, its light pulses
		var y := (sh.y >> 4) - ALTAR_SLOT	# where the blade goes into the stone
		if (tick_count & 3) == 0:
			var r := fx_rand()
			spawn_fx_r(FX_EMBER, x - 8 + (r & 15), y - ((r >> 4) & 15) * 2, -8, 15, -12, 15, 24)
		if (tick_count & 15) == 6:
			spawn_fx(FX_FLAME, x + (6 if (tick_count & 16) else -6), y - 2, 0, -8, 12)
		if (tick_count & 63) == 0:
			spawn_fx(FX_BURST, x, y - 20, 0, 0, 14)
	elif sh.type != SH_HEART:	# the scroll, the tome on its stone: their runes give off light
		var y := (sh.y >> 4) - SHRINE_TOP
		if (tick_count & 7) == 0:
			var r := fx_rand()
			spawn_fx_r(FX_EMBER if sh.type == SH_SCROLL else FX_SPARK, x - 10 + (r & 15), y - ((r >> 4) & 7), -6, 13, -14, 7, 22)
		if (tick_count & 63) == 32:
			spawn_fx(FX_FLAME if sh.type == SH_SCROLL else FX_FROST, x, y - 6, 0, -10, 12)
	if p.state == PS_DEAD or not on_player(sh):
		return
	sh.active = false
	taken |= 1 << sh.payload
	sfx |= 1 << SFX_PICKUP
	hitstop = 8
	if sh.type == SH_HEART:
		more_hearts()
		p.hp = max_hp
	else:
		take_power(sh)

# the wave falls to the ground, then rolls along it, throwing up spray
func roll_wave(sh: Shot) -> void:
	var row := ((sh.y >> 4) + SHOT_H) >> 4
	var col := ((sh.x >> 4) + SHOT_W / 2) >> 4
	if sh.vy >= 0 and coll_at(col, row) != COLL_NONE:
		sh.y = ((row << 4) - SHOT_H) << 4
		sh.vy = 0
	else:
		sh.vy += T_GRAVITY
	if not sh.hostile and (sh.life & 3) == 0:
		spawn_fx_r(FX_DROP, (sh.x >> 4) + SHOT_W / 2 + sign_of(sh.vx) * 4, (sh.y >> 4) - 4,
			sh.vx / 2 - 8, 15, -40, 31, 14)

# a mark's time is up: what it warned of comes (payload: SH_VINE or SH_BOLT, with MARK_AIMED or not)
func mark_bursts(sh: Shot) -> void:
	var x := sh.x >> 4
	var y := sh.y >> 4
	sh.active = false
	if (sh.payload & ~MARK_AIMED) == SH_VINE:	# (an aimed one is a low root of the sweep; payload: where it comes out)
		spawn_shot(SH_VINE, x, y, 0, -48, true, 11 if sh.payload & MARK_AIMED else 18, y)
	else:
		spawn_shot(SH_BOLT, x, HUD_H, 0, 112, true, 40, sh.payload & MARK_AIMED)
		sfx |= 1 << SFX_THUNDER
		shake = 6

# has it come to a wall (a bolt: the ground)? What it does there. Returns true if it is gone.
func shot_lands(sh: Shot, sx: int, sy: int) -> bool:
	var x := sx + SHOT_W / 2
	var y := sy + SHOT_H / 2
	if sh.type == SH_VINE or (sh.type == SH_BOLT and sy <= HUD_H + 32) or coll_at(x >> 4, y >> 4) != COLL_SOLID:
		return false
	if sh.type == SH_BOLT:
		if sh.payload and boss >= 0 and e[boss].boss == B_STORM and e[boss].phase2:
			# an angry storm lord's bolt, not lured: it runs on along the ground both ways
			spawn_shot(SH_ORB, sx - 4, (L.h - FLOOR_ROWS) * TILE - SHOT_H, -40, 0, true, 70, 0)
			spawn_shot(SH_ORB, sx + 4, (L.h - FLOOR_ROWS) * TILE - SHOT_H, 40, 0, true, 70, 0)
	elif not sh.hostile:
		hit_gates(sx, sy, SHOT_W, SHOT_H, GP_FIRE if sh.type == SH_FIRE else GP_WATER if sh.type == SH_WATER else 0)
		if sh.type == SH_FIRE:
			spawn_fx(FX_SPARK, x, y, 0, 0, 8)
			cinders(x, y, -sign_of(sh.vx), 3)
		else:
			spawn_fx(FX_DROP if sh.type == SH_WATER else FX_FROST, x, sy, -sign_of(sh.vx) * 16, -48, 12)
	elif boss >= 0:
		spawn_fx(FX_SPARK, x, y, 0, 0, 8)	# it is seen to break
	sh.active = false
	return true

# the wave rolls through, the charged ice shard flies through: each enemy is hit once. The wave stands tall (it hits
# 24 px above its bob), sweeps grunts back and washes away shots.
func pierce_enemies(sh: Shot, sx: int, sy: int) -> void:
	var wave := sh.type == SH_WATER
	var up := 24 if wave else 0
	for j in num_enemies:
		var en := e[j]
		if en.state != ES_ALIVE or (sh.payload & (1 << j)):
			continue
		if not overlap(sx, sy - up, SHOT_W, SHOT_H + up, en.b.x >> 4, en.b.y >> 4, en.b.w, en.b.h):
			continue
		sh.payload |= 1 << j
		damage_enemy(j, 4 if wave else 3, sign_of(sh.vx))
		if not wave:
			continue
		for n in 4:
			spawn_fx_r(FX_DROP, sx + SHOT_W / 2, sy, -32, 63, -48, 31, 16)
		if en.type != ET_BOSS:
			en.b.vx = sign_of(sh.vx) * T_KNOCK_X * 2
	if not wave:
		return
	for h in s:
		if h.active and h.hostile and h.type != SH_MARK \
				and overlap(sx, sy - 8, SHOT_W, SHOT_H + 8, h.x >> 4, h.y >> 4, SHOT_W, SHOT_H):
			h.active = false

# a fireball, or a boss's own shot struck back at him: it ends on the first enemy it meets
func strike_enemy(sh: Shot, sx: int, sy: int) -> void:
	var dir := sign_of(sh.vx)
	for j in num_enemies:
		var en := e[j]
		if en.state != ES_ALIVE or not overlap(sx, sy, SHOT_W, SHOT_H, en.b.x >> 4, en.b.y >> 4, en.b.w, en.b.h):
			continue
		if en.type == ET_BOSS and en.boss == B_WIND and en.ai != BA_TELE and en.ai != BA_ACT and en.ai != BA_STUN:
			# the Wind Harpy's wings beat her fire away: it only gets through while it winds up or strikes
			spawn_fx(FX_FROST, sx + SHOT_W / 2, sy + SHOT_H / 2, -dir * 32, -24, 10)
			spawn_fx(FX_FROST, sx + SHOT_W / 2, sy + SHOT_H / 2, -dir * 32, 24, 10)
			sfx |= 1 << SFX_WIND_GUST
		elif sh.type == SH_FIRE:
			damage_enemy(j, 2, dir)
		else:	# his own stone or orb: it staggers him
			damage_enemy(j, en.max_hp / 8 if en.boss == B_ROCK else 4, dir)
			boss_stagger(en)
		sh.active = false
		return

func shots_tick() -> void:
	for sh in s:
		if not sh.active:
			continue
		if sh.type == SH_GEM:
			gem_tick(sh)
			continue
		if sh.type >= SH_HEART:
			pickup_tick(sh)
			continue
		sh.vy += sh.gravity
		sh.x += sh.vx
		sh.y += sh.vy
		sh.life -= 1
		if sh.type == SH_WATER:
			roll_wave(sh)
		if sh.type == SH_SPARK:
			if sh.life <= 0:
				sh.active = false
			continue
		if sh.type == SH_MARK:
			if sh.life <= 0:
				mark_bursts(sh)
			continue
		var sx := sh.x >> 4
		var sy := sh.y >> 4
		if (sh.life <= 0 and not boss_shot(sh)) or sx < -16 or sx > L.w * TILE or sy > L.h * TILE or sy < -32:
			sh.active = false
			continue
		if shot_lands(sh, sx, sy):
			continue
		if sh.hostile:
			if sh.type == SH_BOLT and sh.payload and boss >= 0:
				own_bolt(sh, sx, sy)
			if on_player(sh) and p.invuln == 0 and p.state != PS_ROLL and p.state != PS_DASH:
				hurt_player(sx + SHOT_W / 2)
				sfx |= 1 << SFX_SHOT_HIT
				sh.active = false
		elif sh.type == SH_WATER or sh.type == SH_ICE:
			pierce_enemies(sh, sx, sy)
		else:
			strike_enemy(sh, sx, sy)

# a blow's edge meets shots coming at her: stones, knives, ice, orbs and fire burst on it (not lightning, roots or gusts)
func smash_shots(x: int, y: int, w: int, h: int) -> void:
	if boss >= 0:
		x -= SMASH_EASY
		y -= SMASH_EASY
		w += 2 * SMASH_EASY
		h += 2 * SMASH_EASY
	for sh in s:
		var sx := sh.x >> 4
		var sy := sh.y >> 4
		if not sh.active or not sh.hostile or sh.type == SH_MARK or sh.type == SH_VINE or sh.type == SH_BOLT \
				or sh.type == SH_WIND or sh.type == SH_WATER:
			continue
		if not overlap(x, y, w, h, sx, sy, SHOT_W, SHOT_H):
			continue
		if boss >= 0 and ((e[boss].boss == B_ROCK and sh.type == SH_ROCK and sh.gravity) or (e[boss].boss == B_WARLOCK and sh.type == SH_ORB)):
			# the golem's flying stones and the warlock's orbs: struck cleanly they fly back at him
			var en := e[boss]
			var dx := (en.b.x >> 4) + en.b.w / 2 - sx - SHOT_W / 2
			var dy := (en.b.y >> 4) + en.b.h / 2 - sy - SHOT_H / 2
			var d := maxi(maxi(absi(dx), absi(dy)), 1)
			sh.hostile = false
			sh.gravity = 0
			sh.life = 60
			sh.vx = dx * T_BAT_SPEED / d
			sh.vy = dy * T_BAT_SPEED / d
			spawn_fx(FX_BURST, sx + SHOT_W / 2, sy + SHOT_H / 2, 0, 0, 8)
			sfx |= 1 << SFX_SLASH_HIT
			if hitstop < 4:
				hitstop = 4
			continue
		sh.active = false
		spawn_fx(FX_SPARK, sx + SHOT_W / 2, sy + SHOT_H / 2, 0, 0, 8)
		cinders(sx + SHOT_W / 2, sy + SHOT_H / 2, p.facing, 2)
		sfx |= 1 << SFX_SHOT_HIT
		if hitstop < 2:
			hitstop = 2

# ---------------- rooms.inc.c: entering a level, and walking from room to room

# was the grunt of room `index`'s spawn n killed less than T_RESPAWN ticks of play ago?
func recently_gone(index: int, n: int) -> bool:
	var id := index * 64 + n + 1
	for k in MAX_GONE:
		if gone_id[k] == id and play_ticks - gone_t[k] < T_RESPAWN:
			return true
	return false

## The rooms that meet this one above and below, a few rows into them (rooms.inc.c load_near).
const NEAR_ROWS := 6
func load_near() -> void:
	above.resize(L.w + 2)
	above.fill(0)
	below.resize(L.w + 2)
	below.fill(0)
	if L.area == 0:
		return
	for lv: Level in C.levels:
		var dx := (lv.ox - L.ox) / TILE + 1
		var dy := (lv.oy - L.oy) / TILE
		if lv.area != L.area or dy == 0 or dy <= -2 * (L.h - 1) or dy >= 2 * (L.h - 1) or dx >= L.w + 2 or dx + lv.w <= 0:
			continue
		var out := above if dy < 0 else below
		if not (lv.open & 1) and dx > 0:
			out[dx - 1] = 255
		if not (lv.open & 2) and dx + lv.w < L.w + 2:
			out[dx + lv.w] = 255
		var broken := {}
		for n in lv.gates.size() / 3:
			var id := lv.gates[n * 3 + 2]
			if gates[id >> 5] & (1 << (id & 31)):
				broken[lv.gates[n * 3 + 1] * lv.w + lv.gates[n * 3]] = true
		for k in NEAR_ROWS:
			var y := (-1 - k if dy < 0 else L.h + k) - dy
			for x in L.w + 2:
				if x - dx < 0 or x - dx >= lv.w:
					continue
				var at := y * lv.w + x - dx
				if lv.coll[lv.tiles[at]] == COLL_SOLID and not broken.has(at):
					out[x] |= 1 << k
		if dy < 0:
			above = out
		else:
			below = out

func load_room(index: int) -> void:
	var lv: Level = C.levels[index]
	L = lv
	level = index
	seen[index] = true
	room = lv.tiles.duplicate()
	for i in lv.gates.size() / 3:
		var id := lv.gates[i * 3 + 2]
		if gates[id >> 5] & (1 << (id & 31)):
			room[lv.gates[i * 3 + 1] * lv.w + lv.gates[i * 3]] = 0
	load_near()
	e.clear()
	for i in MAX_ENEMIES:
		e.append(Enemy.new())
	s.clear()
	for i in MAX_SHOTS:
		s.append(Shot.new())
	fx.clear()
	for i in MAX_FX:
		fx.append(Effect.new())
	boss = -1
	clear_t = 0
	num_enemies = 0
	for n in lv.spawns.size() / 3:
		var kind := lv.spawns[n * 3]
		if kind >= PICKUP_KIND and kind < NPC_KIND:
			var id := (kind - PICKUP_KIND) >> 2
			if not (taken & (1 << id)):
				spawn_shot(SH_HEART + ((kind - PICKUP_KIND) & 3), lv.spawns[n * 3 + 1], lv.spawns[n * 3 + 2], 0, 0, false, 2, id)
			continue
		if num_enemies >= MAX_ENEMIES:
			continue
		var i := num_enemies
		num_enemies += 1
		var en := e[i]
		en.b.x = lv.spawns[n * 3 + 1] << 4
		en.b.y = lv.spawns[n * 3 + 2] << 4
		en.state = ES_ALIVE
		en.facing = -1
		en.visible = true
		en.ai = GA_WALK
		en.ai_t = 0
		en.atk = i & 1
		en.spawn = n
		if kind < BOSS_KIND and recently_gone(index, n):	# killed a moment ago
			en.state = ES_OFF
			en.visible = false
		if kind >= NPC_KIND:	# a villager
			en.type = ET_NPC
			en.state = ES_NPC
			en.boss = kind - NPC_KIND
			en.b.w = NPC_W
			en.b.h = NPC_H
			en.hp = 1
		elif kind == 0:
			en.type = ET_WALKER
			en.b.w = ENEMY_W
			en.b.h = ENEMY_H
			en.hp = 3 + (lv.theme * 2 + 1) / 3
		elif kind == 1:
			en.type = ET_FLYER
			en.b.w = FLYER_W
			en.b.h = FLYER_H
			en.hp = 2 + (lv.theme * 2 + 1) / 3
		else:
			en.type = ET_BOSS
			en.boss = kind - BOSS_KIND
			en.b.w = BOSS_BOX_W[en.boss]
			en.b.h = BOSS_BOX_H[en.boss]
			if en.boss == B_ROCK:	# the golem comes in armoured: bigger by his boulders
				en.parts = GOLEM_PARTS
				en.b.w += 4 * GOLEM_PARTS
				en.b.h += 4 * GOLEM_PARTS
			en.b.y += (BOSS_H - en.b.h) << 4
			# bosses are tuned for 6 hearts: with more he is sturdier (+1/12 a heart), with fewer frailer
			en.hp = BOSS_HP[en.boss] * (hearts_found() + T_BOSS_HP_ADD) / 12
			if ease_level != index:
				ease_level = index
				ease_n = 0
			en.hp = en.hp * (8 - ease_n) / 8
			en.ai = BA_ROAR
			en.ai_t = T_BOSS_ROAR - T_BOSS_INTRO
			en.atk = 0
			boss = i
		en.max_hp = en.hp
		en.home_x = en.b.x >> 4
		en.home_y = en.b.y >> 4
		if en.type == ET_BOSS and BOSS_FLIES[en.boss]:
			en.home_y = HUD_H + (24 if en.boss == B_WIND else 36)
			en.b.y = en.home_y << 4
		if en.type == ET_BOSS and en.boss == B_WARLOCK:
			en.home_y = (lv.h - FLOOR_ROWS) * TILE - en.b.h - 8
			en.b.y = en.home_y << 4
	serial += 1

# the view stays inside the room
func clamp_camera() -> void:
	cam_x = clampi(cam_x, 0, L.w * TILE - SCREEN_W)

func load_level(index: int) -> void:
	var lv: Level = C.levels[index]
	p = Player.new()
	p.b.x = lv.player_x << 4
	p.b.y = lv.player_y << 4
	p.b.w = PLAYER_W
	p.b.h = PLAYER_H
	p.facing = 1
	p.hp = max_hp
	p.visible = true
	p.top_y = lv.player_y
	magic = T_MAGIC_MAX
	magic_t = 0
	load_room(index)
	cam_x = 0
	cam_look = 0

func find_room(wx: int, wy: int) -> int:
	for i in C.levels.size():
		var lv: Level = C.levels[i]
		if lv.area != L.area or i == level:
			continue
		if wx >= lv.ox and wx < lv.ox + lv.w * TILE and wy >= lv.oy and wy < lv.oy + VIEW_H:
			return i
	return -1

func change_room() -> bool:
	var old := L
	var cx := (p.b.x >> 4) + PLAYER_W / 2
	var cy := (p.b.y >> 4) + p.b.h / 2
	if L.area == 0:
		return false
	if cx >= 0 and cx < L.w * TILE and cy >= HUD_H and cy < SCREEN_H:
		return false
	var to := find_room(L.ox + cx, L.oy + cy - HUD_H)
	if to < 0:
		return false
	load_room(to)
	var dx := old.ox - L.ox
	var dy := old.oy - L.oy
	p.b.x += dx << 4
	p.b.y += dy << 4
	p.top_y += dy
	p.ledge_x += dx
	p.ledge_y += dy
	cam_x += dx
	clamp_camera()
	# a fair flip: a jump up into the room above carries her well up into it, and she gets a moment to look
	if dy > 0 and p.b.vy < 0 and p.state != PS_HURT:
		if p.b.vy > -T_FLIP_LIFT:
			p.b.vy = -T_FLIP_LIFT
		lift = true
	safe = T_FLIP_SAFE
	return true

# ---------------- campaign.inc.c: recordings, the credits, and going from stage to stage

func tape_start(moves: Array) -> void:
	tape = moves
	tape_at = 0
	tape_left = 0
	tape_prev = 0

## The next tick's input of the recording; -1 at its end
func tape_input() -> int:
	if tape_left == 0:
		if tape_at >= tape.size():
			return -1
		tape_in = int(tape[tape_at][0])
		tape_left = int(tape[tape_at][1])
		tape_at += 1
	tape_left -= 1
	return tape_in

## nothing left over from the play before: a recording must always start from the same state
func settle() -> void:
	hitstop = 0
	shake = 0
	safe = 0
	lift = false
	stop_press = 0
	fx_next = 0
	fx_seed = 0

## Room n of the credits, always from the same state, so that the recording comes out the same each time.
func credits_room(n: int) -> void:
	mode = MODE_PLAY
	credits = n + 1
	credits_t = 0
	tape_start(C.credits[n]["moves"])
	max_hp = T_START_HP
	has_fire = true
	has_ice = false
	has_dash = true
	has_spin = true
	blade = 0
	potion = false
	talk_t = 0
	ret_stage = 0
	warned = false
	settle()
	gates = [0, 0, 0, 0]
	clear_gone()
	load_level(int(C.credits[n]["level"]))
	check_level = level
	check_x = p.b.x >> 4
	check_y = p.b.y >> 4

## the note across the top now
func credits_note() -> String:
	var t := ""
	for n in C.credits[credits - 1]["notes"]:
		if int(n[0]) <= credits_t:
			t = n[1]
	return t

# is st_index a village's stage (a level with a trader in it)?
func village_stage(st_index: int) -> bool:
	if st_index <= 0 or st_index >= C.stages.size() or C.stages[st_index]["kind"] != STAGE_LEVEL:
		return false
	var lv: Level = C.levels[C.stages[st_index]["level"]]
	for n in lv.spawns.size() / 3:
		if lv.spawns[n * 3] == NPC_KIND + NPC_SHOP:
			return true
	return false

func enter_stage(st_index: int) -> void:
	while st_index < C.stages.size() and (int(C.stages[st_index]["reward"]) & RW_INLINE):
		st_index += 1
	if st_index >= C.stages.size():
		st_index = 0
	stage = st_index
	var st: Dictionary = C.stages[st_index]
	mode_timer = 0
	if st["kind"] == STAGE_CREDITS:
		credits_room(0)
		return
	if st["kind"] == STAGE_TITLE:
		mode = MODE_TITLE
		credits = 0
		demo = 0
		idle = 0
		settle()
		max_hp = T_START_HP
		has_fire = false
		has_ice = false
		has_dash = false
		has_spin = false
		taken = 0
		deaths = 0
		play_ticks = 0
		lives = T_START_LIVES
		inf_lives = false
		cheat_pos = 0
		gold = 0
		potion = false
		blade = 0
		talk_t = 0
		ret_stage = 0
		set_skill(SKILL_STANDARD)
		seen.clear()
		serial += 1
	elif st["kind"] == STAGE_LEVEL:
		mode = MODE_PLAY
		warned = false
		gates = [0, 0, 0, 0]
		clear_gone()
		load_level(st["level"])
		if carry and not village_stage(st_index):	# (a village heals her)
			p.hp = carry
		carry = 0
		check_level = st["level"]
		check_x = p.b.x >> 4
		check_y = p.b.y >> 4
	else:
		mode = MODE_END if st["kind"] == STAGE_END else MODE_CARD
		if st["reward"] & RW_MAXHP:
			more_hearts()
		if st["reward"] & RW_FIRE:
			has_fire = true
		if st["reward"] & RW_ICE:
			has_ice = true
		if st["reward"] & (RW_MAXHP | RW_FIRE | RW_ICE):
			sfx |= 1 << SFX_PICKUP
		serial += 1

func clear_gone() -> void:
	gone_id.clear()
	gone_t.clear()
	for k in MAX_GONE:
		gone_id.append(0)
		gone_t.append(0)
	gone_next = 0

func game_init() -> void:
	L = C.levels[0]
	room = L.tiles.duplicate()
	for i in MAX_ENEMIES:
		e.append(Enemy.new())
	for i in MAX_SHOTS:
		s.append(Shot.new())
	for i in MAX_FX:
		fx.append(Effect.new())
	clear_gone()
	enter_stage(0)

func open_menu(page: int, cur: int) -> void:	# (in the title's caption: no new screen)
	mode = MODE_MENU
	mode_timer = 0
	menu_page = page
	menu_cur = cur

## the credits, from the title's menu or after THE END; fire leaves them
func open_credits() -> void:
	credits_menu = mode == MODE_MENU
	enter_stage(0)
	for i in C.stages.size():
		if C.stages[i]["kind"] == STAGE_CREDITS:
			enter_stage(i)
			break

## and back: to the menu they were picked from, or after THE END to the title
func leave_credits() -> void:
	enter_stage(0)
	if credits_menu:
		open_menu(MENU_MAIN, MAIN_CREDITS)

## Jump straight to a stage with the rewards of every card before it.
func warp(st_index: int) -> void:
	var inf := inf_lives
	var sk := skill
	enter_stage(0)
	set_skill(sk)	# (always Standard from the title: the tests set it)
	inf_lives = inf_lives or inf	# (the cheat holds for a level picked on the title)
	for i in range(1, mini(st_index, C.stages.size())):
		var r: int = C.stages[i]["reward"]
		if C.stages[i]["kind"] != STAGE_CARD:
			continue
		if r & RW_MAXHP:
			more_hearts()
		if r & RW_FIRE:
			has_fire = true
		if r & RW_ICE:
			has_ice = true
	for i in range(1, mini(st_index, C.stages.size())):
		if C.stages[i]["kind"] != STAGE_LEVEL:
			continue
		var a: int = C.levels[C.stages[i]["level"]].area
		for r in C.levels.size():
			var lv: Level = C.levels[r]
			if lv.area != a or not a:
				continue
			for n in lv.spawns.size() / 3:
				var k := lv.spawns[n * 3] - PICKUP_KIND
				if k < 0 or k >= NPC_KIND - PICKUP_KIND:	# (villagers are not pickups)
					continue
				if (k & 3) == PU_HEART:
					more_hearts()
				if (k & 3) == PU_BLADE:
					has_fire = true
				if (k & 3) == PU_DASH:
					has_dash = true
				if (k & 3) == PU_SPIN:
					has_spin = true
	enter_stage(st_index)

# ---------------- player.inc.c: Kaela: running, jumping, climbing, rolling, blows and spells

# room for her to stand up where she is, out of a roll or a duck?
func can_stand(b: Body) -> bool:
	return box_free(b.x >> 4, (b.y >> 4) + b.h - PLAYER_H, PLAYER_W, PLAYER_H)

func set_height(b: Body, h: int) -> void:
	b.y += (b.h - h) << 4
	b.h = h

func start_roll() -> void:
	p.state = PS_ROLL
	p.timer = 0
	set_height(p.b, ROLL_H)
	sfx |= 1 << SFX_ROLL

func try_lower() -> bool:
	var b := p.b
	var px := b.x >> 4
	var feet := ((b.y >> 4) + b.h) >> 4
	var c := ((px + PLAYER_W - 1 + 8) >> 4) if p.facing > 0 else ((px - 8) >> 4)
	if c < 0 or c >= L.w:
		return false
	if coll_at(c, feet) != COLL_NONE or coll_at(c, feet + 1) != COLL_NONE or coll_at(c, feet + 2) != COLL_NONE:
		return false
	if coll_at(c - p.facing, feet) != COLL_SOLID:
		return false
	var ex := c * TILE if p.facing > 0 else (c + 1) * TILE
	if not box_free(ex if p.facing > 0 else ex - PLAYER_W, feet * TILE - 10, PLAYER_W, PLAYER_H):
		return false
	p.facing = -p.facing
	p.ledge_x = ex
	p.ledge_y = feet * TILE
	b.x = (ex - PLAYER_W if p.facing > 0 else ex) << 4
	b.y = (p.ledge_y - 10) << 4
	b.h = PLAYER_H
	b.vx = 0
	b.vy = 0
	b.on_ground = false
	p.state = PS_LOWER
	p.timer = 0
	return true

# the magic for a fireball, and none of hers in the air? (one at a time)
func fire_ready() -> bool:
	if not has_fire or magic < T_MAGIC_COST:
		return false
	for n in MAX_SHOTS:
		if s[n].active and s[n].type == SH_FIRE and not s[n].hostile:
			return false
	return true

# only planks under her feet: she lets herself down through them
func drop_plank(b: Body) -> bool:
	var ty := ((b.y >> 4) + b.h) >> 4
	var n := 0
	for tx in range(b.x >> 8, (((b.x >> 4) + b.w - 1) >> 4) + 1):
		if coll_at(tx, ty) == COLL_SOLID:
			return false
		if coll_at(tx, ty) == COLL_ONEWAY:
			n += 1
	if n == 0:
		return false
	b.y += 16
	b.vy = 0
	b.on_ground = false
	return true

func cast_shot(type: int) -> void:
	var b := p.b
	var hx := (b.x >> 4) + (PLAYER_W if p.facing > 0 else -SHOT_W)
	var cost := T_WAVE_COST if type == SH_WATER else T_MAGIC_COST
	var top := (b.y >> 4) + b.h - PLAYER_H	# (ducking to charge: as if she stood)
	if magic < cost or (type == SH_FIRE and not fire_ready()):
		return
	magic -= cost
	if type == SH_WATER:
		spawn_shot(type, hx, top + PLAYER_H - SHOT_H, p.facing * T_WAVE_SPEED, 0, false, 90, 0)
		for n in 5:
			spawn_fx_r(FX_DROP, hx + SHOT_W / 2, top + PLAYER_H - 8, 8 if p.facing > 0 else -40, 31, -48, 31, 16)
		shake = 6
	else:
		spawn_shot(type, hx, top + 16, p.facing * T_SHOT_SPEED, 0, false, 60, 0)
		spawn_fx(FX_SPARK if type == SH_FIRE else FX_FROST, hx + SHOT_W / 2, top + 22, 0, 0, 6)
		if type == SH_FIRE:
			cinders(hx + SHOT_W / 2, top + 22, p.facing, 2)
		else:
			shake = 3
	p.state = PS_CAST
	p.timer = 0
	sfx |= 1 << (SFX_FIRE_CAST if type == SH_FIRE else SFX_ICE_CAST)

# the whirlwind cut's ring: 8 points round a circle, radius 16
const RING_X := [16, 11, 0, -11, -16, -11, 0, 11]
const RING_Y := [0, 11, 16, 11, 0, -11, -16, -11]

# fire held (not down) with the swordmaster's tome: the cut gathers on her blade; let go once it's ready: she spins
func spin_charge(input: int, pressed: int) -> void:
	var b := p.b
	var cx := (b.x >> 4) + PLAYER_W / 2 + p.facing * 10
	var cy := (b.y >> 4) + 20
	if has_spin and (input & IN_ATTACK) and not (input & IN_DOWN) and (p.state == PS_NORMAL or p.state == PS_SLASH) \
			and (p.hold > 0 or (pressed & IN_ATTACK)):
		p.hold += 1
		if p.hold > 8 and p.hold < T_SPIN_CHARGE and (p.hold & 1):
			var a := fx_rand() & 7
			var c := 20 + (fx_rand() & 15)
			spawn_fx(FX_EMBER if has_fire else FX_SPARK, cx + ((RING_X[a] * c) >> 4), cy + ((RING_Y[a] * c) >> 4),
				-RING_X[a] * 2, -RING_Y[a] * 2, 8)
		elif p.hold == T_SPIN_CHARGE:
			sfx |= 1 << (SFX_FIRE_CAST if has_fire else SFX_LAND)
			spawn_fx(FX_BURST, cx, cy, 0, 0, 10)
			if has_fire:
				cinders(cx, cy, 0, 3)
		elif p.hold > T_SPIN_CHARGE and (p.hold & 7) == 0:
			if has_fire:
				spawn_fx_r(FX_FLAME, cx - 4, cy - 4, -4, 7, 4, 7, 10)
			else:
				spawn_fx(FX_SPARK, cx + p.facing * 4, cy - 6, 0, 0, 6)
		return
	if p.hold >= T_SPIN_CHARGE and not (input & IN_ATTACK) and (p.state == PS_NORMAL or p.state == PS_SLASH):
		p.state = PS_SPIN
		p.timer = 0
		p.hit_mask = 0
		p.spin_face = p.facing
		p.fast = 0
		sfx |= (1 << SFX_SLASH) | ((1 << SFX_FIRE_CAST) if has_fire else 0)
		shake = 4
		spawn_fx(FX_BURST, (b.x >> 4) + PLAYER_W / 2, (b.y >> 4) + 24, 0, 0, 10)
	p.hold = 0

# presses that come a moment too early are remembered: a jump, a roll out of a fall, a blow, a dodge (DOWN with a
# direction held)
func remember_presses(pressed: int, dir: int) -> void:
	if pressed & IN_JUMP:
		p.jump_buf = T_JUMP_BUF
	elif p.jump_buf > 0:
		p.jump_buf -= 1
	if pressed & IN_DOWN:
		p.roll_buf = T_ROLL_BUF
	elif p.roll_buf > 0:
		p.roll_buf -= 1

	if p.rest > 0:
		p.rest -= 1
	if p.dodge > 0:
		p.dodge -= 1
	if (pressed & IN_DOWN) and dir != 0:
		p.dodge = T_DODGE_BUF
		p.dodge_dir = dir
	if pressed & IN_ATTACK:
		p.atk_buf = T_ATK_BUF
		p.dodge = 0
	elif p.atk_buf > 0:
		p.atk_buf -= 1

	if p.ledge_cd > 0:
		p.ledge_cd -= 1

# hanging from a ledge: up or jump climbs, down or away lets go
func ledge_tick(input: int, pressed: int, dir: int) -> void:
	var b := p.b
	b.vx = 0
	b.vy = 0
	p.fast = 0
	p.timer += 1
	p.top_y = b.y >> 4
	if p.state == PS_LOWER:
		p.frame = KF_CLIMB2 - (2 if p.timer >= 12 else (1 if p.timer >= 6 else 0))
		if p.timer >= T_CLIMB_LEN:
			p.state = PS_LEDGE
			p.timer = 0
			p.frame = KF_LEDGE0
	elif p.state == PS_LEDGE:
		if (pressed & (IN_UP | IN_JUMP)) or ((input & IN_UP) and p.timer >= T_LEDGE_HOLD):
			p.state = PS_CLIMB
			p.timer = 0
			p.jump_buf = 0
		elif (pressed & IN_DOWN) or dir == -p.facing:
			p.state = PS_NORMAL
			p.ledge_cd = 20
		p.frame = KF_LEDGE0 + ((p.timer >> 4) & 1)
	else:
		p.frame = KF_CLIMB0 + (2 if p.timer >= 12 else (1 if p.timer >= 6 else 0))
		if p.timer >= T_CLIMB_LEN:
			p.state = PS_NORMAL
			b.y = (p.ledge_y - PLAYER_H) << 4
			b.x = ((p.ledge_x + 2) if p.facing > 0 else (p.ledge_x - PLAYER_W - 2)) << 4
			if not box_free(b.x >> 4, b.y >> 4, PLAYER_W, PLAYER_H):
				b.x = ((p.ledge_x + TILE - PLAYER_W) if p.facing > 0 else (p.ledge_x - TILE)) << 4
			b.on_ground = true
			p.frame = KF_IDLE0
	if p.invuln > 0:
		p.invuln -= 1
	p.visible = not (p.invuln & 2)

# DOWN held, standing: she ducks (and while she gathers ice)
func duck_tick(input: int, pressed: int, dir: int) -> void:
	var b := p.b
	var ducks := b.on_ground and (p.state == PS_CHARGE \
			or (p.state == PS_NORMAL and (input & IN_DOWN) and dir == 0 and not (pressed & IN_ATTACK)))
	if ducks and b.h == PLAYER_H:
		set_height(b, DUCK_H)
	# up again; out of a roll somewhere too low to stand: keep rolling
	if not ducks and p.state != PS_ROLL and b.h != PLAYER_H:
		if can_stand(b):
			set_height(b, PLAYER_H)
		else:
			start_roll()

# Specials (Street Fighter style; the windows are generous for stiff Amiga sticks). In stick terms, with
# "forward" the way she will strike:
#   forward, forward (a double tap)                 the flame dash (the monks' scroll)
#   down-forward + fire, or down then forward + fire a fireball (the Fireblade)
#   forward, down, down-forward + fire              the rising flame strike (the Fireblade)
#   hold down + fire, let go                        charges ice (the Frostbite), let go: an ice shard;
#     charged, push forward and let go              a water wave instead
func read_motions(input: int, dir: int) -> void:
	if p.m_down > 0:
		p.m_down -= 1
	if p.m_fwd > 0:
		p.m_fwd -= 1
	if p.m_dp > 0:
		p.m_dp -= 1
	if p.m_fwd2 > 0:
		p.m_fwd2 -= 1
	if p.tap_t > 0:
		p.tap_t -= 1
	if (input & IN_DOWN) and dir == 0:
		p.m_down = T_MOTION
		if p.m_fwd2 > 0:
			p.m_dp = T_MOTION
			p.m_dir = p.m_fdir
	elif dir != 0 and not (input & IN_DOWN):
		p.m_fwd2 = T_MOTION
		p.m_fdir = dir
		if p.m_down > 0:
			p.m_fwd = T_MOTION
			p.m_dir = dir

# a double tap: the flame dash (the monks' scroll), or without it a sprint for as long as it is held
func double_tap(dir: int) -> void:
	var b := p.b
	if p.tap_t > 0 and p.tap_dir == dir and has_dash and b.on_ground \
			and (p.state == PS_NORMAL or p.state == PS_SLASH):
		p.state = PS_DASH
		p.timer = 0
		p.hit_mask = 0
		p.facing = dir
		p.tap_t = 0
		sfx |= (1 << SFX_FIRE_CAST) | (1 << SFX_ROLL)
		shake = 5
		spawn_fx(FX_BURST, (b.x >> 4) + PLAYER_W / 2 - dir * 6, (b.y >> 4) + PLAYER_H - 20, 0, 0, 10)
		cinders((b.x >> 4) + PLAYER_W / 2, (b.y >> 4) + PLAYER_H - 6, -dir, 3)
	elif p.tap_t > 0 and p.tap_dir == dir and b.on_ground and p.state == PS_NORMAL:
		p.fast = 1
		p.facing = dir
		p.tap_t = 0
	else:
		p.tap_dir = dir
		p.tap_t = T_DTAP

# down-forward + fire a little late, the dodge already begun: the special, not the roll
func cancel_roll(input: int, pressed: int, dir: int) -> void:
	var b := p.b
	if (pressed & IN_ATTACK) and p.state == PS_ROLL and p.timer <= T_ROLL_CANCEL and (input & IN_DOWN) and dir != 0 \
			and (fire_ready() or (has_fire and p.m_dp > 0 and dir == p.m_dir)) and can_stand(b):
		p.state = PS_NORMAL
		set_height(b, PLAYER_H)

# the rising flame strike: up through them, sword first, wreathed in fire. Returns 1 if she did.
func rising_strike(input: int, pressed: int, dir: int) -> bool:
	var b := p.b
	if not (pressed & IN_ATTACK) or not has_fire or not (input & IN_DOWN) or p.m_dp == 0 or dir != p.m_dir or not b.on_ground \
			or (p.state != PS_NORMAL and (p.state != PS_SLASH or p.timer < T_SLASH_ON)):
		return false
	p.state = PS_RISE
	p.timer = 0
	p.hit_mask = 0
	p.facing = p.m_dir
	p.m_dp = 0
	p.m_down = 0
	p.m_fwd = 0
	b.vy = -T_RISE_VEL
	b.vx = p.facing * 20
	b.on_ground = false
	p.coyote = 0
	p.jump_buf = 0
	sfx |= (1 << SFX_FIRE_CAST) | (1 << SFX_SLASH)
	shake = 6
	spawn_fx(FX_BURST, (b.x >> 4) + PLAYER_W / 2 + p.facing * 10, (b.y >> 4) + PLAYER_H - 8, 0, 0, 10)
	return true

# the dodge roll: DOWN pressed with a direction held, running or standing, or out of the end of a blow (DOWN alone is
# the start of a special, or a duck); standing at an edge, DOWN lowers her over it; tapped twice on a plank, she
# drops through it. Returns 1 if she hangs from the edge now.
func dodge_tick(input: int, pressed: int, dir: int) -> bool:
	var b := p.b
	if p.down_t > 0:
		p.down_t -= 1
	if (pressed & IN_DOWN) and not (input & IN_ATTACK) and p.state == PS_NORMAL and b.on_ground \
			and b.vx <= 8 and b.vx >= -8 and (dir == 0 or dir == p.facing) and try_lower():
		p.dodge = 0
		return true
	if p.dodge > 0 and p.rest == 0 and b.on_ground \
			and (p.state == PS_NORMAL or (p.state == PS_SLASH and p.timer >= T_SLASH_CANCEL)):
		p.facing = p.dodge_dir
		p.dodge = 0
		p.fast = 0
		start_roll()
	elif (pressed & IN_DOWN) and dir == 0 and p.state == PS_NORMAL and b.on_ground:
		if p.down_t > 0 and drop_plank(b):
			p.down_t = 0
		else:
			p.down_t = T_DTAP
	return false

# running vault: a block one tile high just ahead, room over it, and she hops it without slowing
func vault(dir: int) -> void:
	var b := p.b
	if p.state == PS_NORMAL and b.on_ground and dir == p.facing and dir * b.vx >= T_MAX_RUN - 4:
		var fx := ((b.x >> 4) + PLAYER_W - 1 + T_VAULT_LOOK) if p.facing > 0 else ((b.x >> 4) - T_VAULT_LOOK)
		var fr := ((b.y >> 4) + PLAYER_H) >> 4
		if coll_at(fx >> 4, fr - 1) == COLL_SOLID and coll_at(fx >> 4, fr - 2) == COLL_NONE \
				and box_free((b.x >> 4) if p.facing > 0 else ((b.x >> 4) - T_VAULT_LOOK), (fr - 1) * TILE - PLAYER_H - 4,
					PLAYER_W + T_VAULT_LOOK, PLAYER_H):
			p.state = PS_VAULT
			p.timer = 0
			b.vy = -T_VAULT_VEL
			b.on_ground = false
			p.coyote = 0
			sfx |= 1 << SFX_JUMP

# in the air, down + fire: she plunges, blade down, and bounces off whatever it hits. Returns 1 if she did.
func start_plunge(input: int, pressed: int, dir: int) -> bool:
	var b := p.b
	if not (pressed & IN_ATTACK) or not (input & IN_DOWN) or dir != 0 or p.state != PS_NORMAL or b.on_ground \
			or p.coyote > 0:
		return false
	p.state = PS_PLUNGE
	p.timer = 0
	p.hit_mask = 0
	sfx |= 1 << SFX_SLASH
	return true

# fire: the spell the stick asked for, or else the next blow of the combo
func strike_or_cast(input: int, dir: int) -> void:
	var b := p.b
	if p.state == PS_NORMAL and has_fire \
			and (((input & IN_DOWN) and dir != 0) or (p.m_fwd > 0 and not (input & IN_DOWN))):
		if dir != 0:
			p.facing = dir
		p.m_fwd = 0
		p.m_down = 0
		cast_shot(SH_FIRE)
	elif (input & IN_DOWN) and p.state == PS_NORMAL and has_fire:
		if has_ice and b.on_ground and magic >= T_MAGIC_COST:
			p.state = PS_CHARGE
			p.timer = 0
		elif not has_ice or not b.on_ground:
			cast_shot(SH_FIRE)
	elif p.state == PS_NORMAL:
		if dir != 0:
			p.facing = dir
		p.state = PS_SLASH
		p.timer = 0
		p.hit_mask = 0
		p.combo = 4 if not b.on_ground and b.vy < 0 else 1
		sfx |= 1 << SFX_SLASH
	elif p.state == PS_SLASH and p.timer >= T_SLASH_CANCEL and p.combo != 3:
		if dir != 0 and p.hit_mask == 0:	# the last blow met nothing: she can turn round
			p.facing = dir
		p.timer = 0
		p.hit_mask = 0
		p.combo = 2 if p.combo == 4 else p.combo + 1
		if p.combo == 3 and b.on_ground:
			b.vx = p.facing * T_LUNGE
		sfx |= 1 << SFX_SLASH

# how fast she goes, by what she is doing
func run_tick(dir: int) -> void:
	var b := p.b
	# the double tap's sprint lasts while she holds the way she runs
	if p.fast and (dir != p.facing or p.state == PS_HURT):
		p.fast = 0
	# letting go of a run on the ground: the skid frame for a moment (it's only looks)
	if p.state == PS_NORMAL and b.on_ground and dir == 0 and p.facing * b.vx >= T_MAX_RUN * 3 / 4:
		p.skid = T_SKID_SHOW
	elif p.skid > 0 and (dir != 0 or not b.on_ground or p.state != PS_NORMAL):
		p.skid = 0
	elif p.skid > 0:
		p.skid -= 1

	if p.state == PS_HURT:
		pass
	elif p.state == PS_LAND:
		b.vx = toward_zero(b.vx, T_FRICTION * 2)
	elif p.state == PS_VAULT:
		pass
	elif p.state == PS_ROLL:
		b.vx = p.facing * (T_ROLL_SPEED if p.timer < T_ROLL_BURST else T_ROLL_EASE)
	elif p.state == PS_DASH:
		b.vx = p.facing * T_DASH_SPEED
	elif p.state == PS_RISE:
		pass
	elif p.state == PS_PLUNGE:
		b.vx = toward_zero(b.vx, 3)
	elif (p.state == PS_SLASH or p.state == PS_CAST or p.state == PS_CHARGE) and b.on_ground:
		b.vx = toward_zero(b.vx, T_FRICTION)
	elif dir != 0:
		if b.vx * dir < 0:
			b.vx += dir * T_SKID
		else:
			b.vx += dir * (T_ACCEL if b.on_ground else T_AIR_ACCEL)
		var lim := T_FAST_RUN if p.fast else T_MAX_RUN
		if b.vx > lim:
			b.vx = b.vx - 2 * T_ACCEL if b.vx - 2 * T_ACCEL > lim else lim
		if b.vx < -lim:
			b.vx = b.vx + 2 * T_ACCEL if b.vx + 2 * T_ACCEL < -lim else -lim
		if p.state == PS_NORMAL:
			p.facing = dir
	else:
		b.vx = toward_zero(b.vx, T_FRICTION if b.on_ground else T_AIR_FRICTION)

# jump: coyote time + buffer; slashes cancel into a jump after the hit. Then gravity.
func jump_tick(input: int) -> void:
	var b := p.b
	var gravity := T_GRAVITY
	if (b.on_ground or p.coyote > 0) and p.jump_buf > 0 and p.state != PS_HURT \
			and (p.state != PS_ROLL or (p.timer >= T_ROLL_JUMP and can_stand(b))) \
			and p.state != PS_DASH and p.state != PS_LAND and p.state != PS_VAULT \
			and p.state != PS_RISE and p.state != PS_PLUNGE and (p.state != PS_SLASH or p.timer >= T_SLASH_CANCEL):
		b.vy = -T_JUMP_VEL
		sfx |= 1 << SFX_JUMP
		p.jump_buf = 0
		p.coyote = 0
		b.on_ground = false
		if p.state == PS_ROLL:
			set_height(b, PLAYER_H)
			p.rest = T_ROLL_REST
			p.touch_safe = T_ROLL_SAFE
		if p.state == PS_SLASH or p.state == PS_CAST or p.state == PS_CHARGE or p.state == PS_ROLL:
			p.state = PS_NORMAL
	if b.vy >= 0 or b.on_ground:
		lift = false
	if not (input & IN_JUMP) and b.vy < -T_JUMP_CUT and p.state != PS_HURT and p.state != PS_RISE and not lift:
		b.vy = mini(b.vy + T_JUMP_EASE, -T_JUMP_CUT)
	# she hangs a little at the top of a held jump
	if not b.on_ground and (input & IN_JUMP) and b.vy > -T_APEX and b.vy < T_APEX \
			and (p.state == PS_NORMAL or p.state == PS_SLASH):
		gravity = T_GRAVITY / 2
	b.vy = mini(b.vy + gravity, T_MAX_FALL)
	if p.state == PS_PLUNGE:
		b.vy = 0 if p.timer < 3 else T_PLUNGE_VEL

# a jump that clips a corner overhead by a few pixels slips past it
func slip_corner(b: Body) -> void:
	var x := b.x >> 4
	var y := (b.y + b.vy) >> 4
	if box_free(x, y, PLAYER_W, 8):
		return
	for i in range(1, T_NUDGE + 1):
		var k := i if box_free(x + i, y, PLAYER_W, b.h) else (-i if box_free(x - i, y, PLAYER_W, b.h) else 0)
		if k:
			b.x += k * 16
			return

# she comes down: on her feet, or hard from a long drop (rolled out of, if DOWN was pressed in time)
func land(dir: int) -> void:
	var b := p.b
	var drop := (b.y >> 4) - p.top_y
	if drop >= 40:
		p.dip = T_LAND_DIP
	sfx |= 1 << SFX_LAND
	if p.state == PS_VAULT:
		p.state = PS_NORMAL
	if p.state == PS_PLUNGE:
		p.state = PS_LAND
		p.timer = T_LAND_LEN - 8
		shake = 4
		cinders((b.x >> 4) + PLAYER_W / 2, (b.y >> 4) + PLAYER_H, 0, 4)
		hit_gates(b.x >> 4, (b.y >> 4) + PLAYER_H, PLAYER_W, 4, GP_SWORD | (GP_FIRE if has_fire else 0))
	elif drop >= T_HARD_DROP and p.state != PS_ROLL:
		if p.roll_buf > 0:
			if dir != 0:
				p.facing = dir
			p.state = PS_NORMAL
			p.roll_buf = 0
			start_roll()
		else:
			p.state = PS_LAND
			p.timer = 0
			p.fast = 0
			shake = 4
			if drop >= T_HURT_DROP and p.invuln == 0:
				p.hp -= 1
				p.invuln = T_INVULN
				sfx |= 1 << SFX_PLAYER_HURT
				shake = 10

# the move itself, against walls, floors and gates
func move_player(dir: int) -> void:
	var b := p.b
	if p.state == PS_DASH:
		hit_gates(((b.x >> 4) + PLAYER_W) if p.facing > 0 else ((b.x >> 4) - 8), b.y >> 4, 8, b.h, GP_DASH | GP_FIRE)
	move_x(b)
	if b.vy < 0:
		slip_corner(b)
	var was_on_ground := b.on_ground
	move_y(b)
	if p.dip > 0:
		p.dip -= 1
	if b.on_ground and not was_on_ground and b.vy == 0:
		land(dir)
	if b.on_ground:
		p.coyote = T_COYOTE
	elif p.coyote > 0:
		p.coyote -= 1
	if b.on_ground or (b.y >> 4) < p.top_y:
		p.top_y = b.y >> 4

# ledge grab: falling, pushing into a wall whose top is at hand height
func grab_ledge(dir: int) -> void:
	var b := p.b
	if p.state == PS_NORMAL and not b.on_ground and b.vy >= 0 and p.ledge_cd == 0 and dir == p.facing and dir != 0:
		var wx := ((b.x >> 4) + PLAYER_W) if p.facing > 0 else (b.x >> 4)
		var tx := (wx >> 4) if p.facing > 0 else ((wx - 1) >> 4)
		var ty := ((b.y >> 4) + 10) >> 4
		var ly := ty * TILE
		var hy := (b.y >> 4) + 10 - ly
		if (wx & 15) == 0 and hy >= 0 and hy < 12 and (ty < 1 or ty > 3) and coll_at(tx, ty) == COLL_SOLID \
				and coll_at(tx, ty - 1) == COLL_NONE and coll_at(tx, ty - 2) == COLL_NONE \
				and coll_at(tx, ty - 3) == COLL_NONE and coll_at(tx, ty - 4) == COLL_NONE \
				and box_free(b.x >> 4, ly - 10, PLAYER_W, PLAYER_H):
			p.state = PS_LEDGE
			p.timer = 0
			b.vx = 0
			b.vy = 0
			b.y = (ly - 10) << 4
			p.ledge_x = wx
			p.ledge_y = ly

# is this enemy alive, in this box, and not hit yet by the move she is making? Then it is marked as hit.
func newly_hit(i: int, x: int, y: int, w: int, h: int) -> bool:
	var en := e[i]
	if en.state != ES_ALIVE or (p.hit_mask & (1 << i)) \
			or not overlap(x, y, w, h, en.b.x >> 4, en.b.y >> 4, en.b.w, en.b.h):
		return false
	p.hit_mask |= 1 << i
	return true

# a blow of the combo
func slash_tick(px: int, py: int) -> void:
	if p.timer >= T_SLASH_ON and p.timer <= T_SLASH_OFF:
		var sw := SLASH_W + (THRUST_REACH if p.combo == 2 else 0)
		var sh := SLASH_H
		var hx := px + PLAYER_W - SLASH_IN if p.facing > 0 else px - sw + SLASH_IN
		var hy := py + SLASH_Y
		if p.combo == 4:
			hy = py - 20
			sh = SLASH_H + 28
		var dmg := (2 if has_fire else 1) + (1 if p.combo == 3 else 0) + (1 if has_ice else 0) + blade
		hit_gates(hx, hy, sw, sh, GP_SWORD | (GP_FIRE if has_fire else 0))
		smash_shots(hx, hy, sw, sh)
		for i in num_enemies:
			if newly_hit(i, hx, hy, sw, sh):
				damage_enemy(i, dmg - sharp_lost(e[i]), p.facing)
	p.timer += 1
	if p.timer >= T_SLASH_LEN:
		p.state = PS_NORMAL

# the dodge roll
func roll_tick(dir: int) -> void:
	var b := p.b
	p.timer += 1
	if p.timer >= T_ROLL_LEN:
		if can_stand(b):
			p.state = PS_NORMAL
			b.vx = p.facing * T_MAX_RUN
			set_height(b, PLAYER_H)
			p.rest = T_ROLL_REST
			p.touch_safe = T_ROLL_SAFE
		else:
			p.timer = T_ROLL_LEN - 6
			if dir != 0:
				p.facing = dir

# down hard: she gets her breath back
func hard_landing_tick(pressed: int, dir: int) -> void:
	p.timer += 1
	if p.timer >= T_LAND_LEN:
		p.state = PS_NORMAL
	elif (pressed & IN_DOWN) and p.timer <= T_ROLL_LATE:
		if dir != 0:
			p.facing = dir
		p.state = PS_NORMAL
		p.roll_buf = 0
		start_roll()

# frost gathers on her while fire is held; letting go looses it
func charge_tick(input: int, dir: int, px: int, py: int) -> void:
	var cx := px + PLAYER_W / 2
	var cy := py + p.b.h - PLAYER_H / 2
	p.timer += 1
	if p.timer < T_CHARGE and (p.timer & 1):
		var ax := (fx_rand() & 63) - 32
		var ay := (fx_rand() & 63) - 32
		spawn_fx(FX_FROST, cx + ax, cy + ay, -ax * 2, -ay * 2, 8)
	elif p.timer == T_CHARGE:
		sfx |= 1 << SFX_ICE_CAST
		spawn_fx(FX_FROST, cx, cy - 8, 0, 0, 12)
		for i in 4:
			spawn_fx(FX_FROST, cx, cy, 40 if i & 1 else -40, 40 if i & 2 else -40, 10)
	elif p.timer > T_CHARGE and (p.timer & 7) == 0:
		spawn_fx_r(FX_FROST, cx, cy, -8, 15, 0, 15, 8)
	if not (input & IN_ATTACK):
		p.state = PS_NORMAL
		if p.timer < T_CHARGE:
			cast_shot(SH_FIRE)
		elif dir != 0:
			p.facing = dir
			cast_shot(SH_WATER if magic >= T_WAVE_COST else SH_ICE)
		else:
			cast_shot(SH_ICE)

# the whirlwind cut: she spins round twice, the blade out, and everything round her is hit once
func spin_tick(px: int, py: int) -> void:
	var r := SPIN_REACH_FIRE if has_fire else SPIN_REACH
	var cx := px + PLAYER_W / 2
	var cy := py + 24
	var hx := px - r
	var hy := py + 2
	var w := PLAYER_W + 2 * r
	var dmg := (5 if has_fire else 3) + (1 if has_ice else 0) + blade
	if p.timer >= 2 and p.timer < T_SPIN_LEN - 4:
		hit_gates(hx, hy, w, SLASH_H + 8, GP_SWORD | (GP_FIRE if has_fire else 0))
		smash_shots(hx, hy, w, SLASH_H + 8)
		for i in num_enemies:
			var en := e[i]
			if not newly_hit(i, hx, hy, w, SLASH_H + 8):
				continue
			damage_enemy(i, dmg - sharp_lost(en), -1 if (en.b.x >> 4) + en.b.w / 2 < cx else 1)
			break	# one a tick, as the blade comes round
		var k := (p.timer if p.spin_face > 0 else -p.timer) & 7
		if (p.timer & 1) == 0:
			spawn_fx(FX_FLAME if has_fire else FX_SPARK, cx + (((r - 8) * RING_X[k]) >> 4), cy + ((12 * RING_Y[k]) >> 4),
				RING_Y[k] * p.spin_face, 0, 8)
	if p.timer == 10:
		sfx |= 1 << SFX_SLASH
	p.timer += 1
	p.facing = -p.spin_face if ((p.timer >> 2) & 1) else p.spin_face
	if p.timer >= T_SPIN_LEN:
		p.state = PS_NORMAL
		p.facing = p.spin_face

# the rising flame strike: everything she passes is hit once, hard
func rise_tick(px: int, py: int) -> void:
	var hx := px + PLAYER_W - 8 if p.facing > 0 else px - 16
	var hy := py - 12
	var dmg := 4 + (1 if has_ice else 0)
	hit_gates(hx, hy, 24, PLAYER_H, GP_SWORD | GP_FIRE)
	for i in num_enemies:
		if newly_hit(i, hx, hy, 24, PLAYER_H):
			damage_enemy(i, dmg, p.facing)
			shake = 8
	var r := fx_rand() & 15
	spawn_fx(FX_FLAME, hx + 4 + r, py + 8 + (fx_rand() % 40), p.facing * 4, 8, 8)
	if p.timer & 1:
		cinders(hx + 12, py + 4, p.facing, 1)
	p.timer += 1
	if p.b.vy >= 0:
		p.state = PS_NORMAL

# blade down: what it meets under her is hit, and she bounces off it
func plunge_tick(px: int, py: int) -> void:
	var hit := false
	var hx := px + PLAYER_W / 2 - PLUNGE_W / 2
	var hy := py + PLAYER_H - 8
	var dmg := (3 if has_fire else 2) + (1 if has_ice else 0)
	if p.timer >= 3:
		for i in num_enemies:
			if newly_hit(i, hx, hy, PLUNGE_W, PLUNGE_H):
				damage_enemy(i, dmg, p.facing)
				hit = true
		if hit_gates(hx, hy, PLUNGE_W, PLUNGE_H, GP_SWORD | (GP_FIRE if has_fire else 0)):
			hit = true
		if has_fire and (p.timer & 1):
			spawn_fx_r(FX_FLAME, px + PLAYER_W / 2 - 4, py + PLAYER_H + 8, 0, 7, -16, 7, 6)
	p.timer += 1
	if hit:
		p.state = PS_NORMAL
		p.touch_safe = T_POGO_SAFE
		p.b.vy = -T_POGO_VEL
		p.top_y = py
		lift = true
		shake = 4
		cinders(px + PLAYER_W / 2, py + PLAYER_H + 8, 0, 3)

# a burning lunge: the blade leads, a trail of fire behind, everything in the way is hit once
func dash_tick(dir: int, px: int, py: int) -> void:
	spawn_fx_r(FX_FLAME, px + PLAYER_W / 2 - p.facing * (10 + p.timer), py + PLAYER_H - 30, -p.facing * 8, 7, 8, 15, 12)
	if (p.timer & 1) == 0:
		spawn_fx(FX_FLAME, px + PLAYER_W / 2 - p.facing * 6, py + PLAYER_H - 14 - (fx_rand() & 15), 0, -12, 10)
	else:
		blade_ember(FX_EMBER, -16)
	if p.timer == 6:
		shake = 3
	var hx := px + PLAYER_W - SLASH_IN if p.facing > 0 else px - SLASH_W + SLASH_IN
	var hy := py + SLASH_Y
	var dmg := 3 + (1 if has_ice else 0)
	for i in num_enemies:
		if newly_hit(i, hx, hy, SLASH_W, SLASH_H) or newly_hit(i, px, py, PLAYER_W, PLAYER_H):
			damage_enemy(i, dmg, p.facing)
	p.timer += 1
	if p.timer >= T_DASH_LEN:
		p.state = PS_NORMAL
		p.touch_safe = T_ROLL_SAFE
		p.fast = 1 if dir == p.facing else 0
		p.b.vx = p.facing * (T_FAST_RUN if p.fast else T_MAX_RUN)

# the move she is in the middle of; (px, py) is where she stands
func move_tick(input: int, pressed: int, dir: int, px: int, py: int) -> void:
	var b := p.b
	match p.state:
		PS_SLASH:
			slash_tick(px, py)
		PS_ROLL:
			roll_tick(dir)
		PS_LAND:
			hard_landing_tick(pressed, dir)
		PS_CHARGE:
			charge_tick(input, dir, px, py)
		PS_SPIN:
			spin_tick(px, py)
		PS_RISE:
			rise_tick(px, py)
		PS_PLUNGE:
			plunge_tick(px, py)
		PS_DASH:
			dash_tick(dir, px, py)
		PS_HURT:
			p.timer += 1
			if p.timer >= T_HURT_LEN or (p.timer > 6 and b.on_ground):
				p.state = PS_NORMAL
		PS_VAULT:
			p.timer += 1
			if p.timer >= T_VAULT_LEN:
				p.state = PS_NORMAL
		PS_CAST:
			p.timer += 1
			if p.timer >= T_CAST_LEN:
				p.state = PS_NORMAL

# an enemy she runs into hurts her, unless she has just been hurt or a move carries her through
func touch_enemies(px: int, py: int) -> void:
	if p.touch_safe > 0:
		p.touch_safe -= 1
	if p.invuln > 0:
		p.invuln -= 1
	elif p.state != PS_ROLL and p.state != PS_DASH and (p.state != PS_RISE or p.timer >= T_RISE_SAFE) \
			and p.touch_safe == 0:
		for i in num_enemies:
			var en := e[i]
			if en.state != ES_ALIVE or (en.hurt > 0 and en.type != ET_BOSS):
				continue
			# a hovering boss, or one no bigger than she is, hurts only as it strikes; a stunned one not at all
			if en.type == ET_BOSS and (BOSS_FLIES[en.boss] or en.boss >= B_SISTER) and en.ai != BA_ACT:
				continue
			if en.type == ET_BOSS and en.ai == BA_STUN:
				continue
			if overlap(px, py, PLAYER_W, p.b.h, en.b.x >> 4, en.b.y >> 4, en.b.w, en.b.h):
				hurt_player((en.b.x >> 4) + en.b.w / 2)
				break

# the frame she is drawn in
func choose_frame(dir: int) -> void:
	var b := p.b
	if p.state == PS_HURT:
		p.frame = KF_HURT
	elif p.state == PS_LEDGE:
		p.frame = KF_LEDGE0
	elif p.state == PS_ROLL:
		if p.timer < 3:
			p.frame = KF_ROLL0
		elif p.timer >= T_ROLL_LEN - 3 and can_stand(b):
			p.frame = KF_ROLL0 + 3
		else:
			p.frame = KF_TUMBLE0 + ((p.anim_acc >> 2) & 3)
		p.anim_acc += 1
	elif p.state == PS_LAND:
		p.frame = KF_LAND_HARD
	elif p.state == PS_VAULT:
		p.frame = KF_VAULT0 if b.vy < 0 else KF_VAULT1
	elif p.state == PS_CAST:
		p.frame = KF_CAST
	elif p.state == PS_CHARGE:
		p.frame = KF_LAND_HARD
	elif p.state == PS_RISE:
		p.frame = KF_SLASH0 if p.timer < 3 else KF_ASLASH
	elif p.state == PS_SPIN:
		if p.timer < 2:
			p.frame = KF_SLASH0
		elif p.timer >= T_SPIN_LEN - 3:
			p.frame = KF_SLASH2
		else:
			p.frame = KF_CLEAVE0 + 1 if ((p.timer >> 2) & 1) else KF_SLASH1
	elif p.state == PS_DASH:
		p.frame = KF_THRUST0 if p.timer < 2 else KF_LUNGE
	elif p.state == PS_PLUNGE:
		p.frame = KF_JUMP if p.timer < 3 else KF_PLUNGE
	elif p.state == PS_SLASH and p.combo == 4:
		p.frame = KF_JUMP if p.timer < T_SLASH_ON else KF_ASLASH
	elif p.state == PS_SLASH:
		# each blow of the combo its own move: slash, thrust, cleave
		var base := KF_THRUST0 if p.combo == 2 else (KF_CLEAVE0 if p.combo == 3 else KF_SLASH0)
		p.frame = base + (0 if p.timer < T_SLASH_ON else (1 if p.timer <= T_SLASH_OFF else 2))
	elif not b.on_ground:
		p.frame = KF_JUMP if b.vy < 0 else KF_FALL
	# ducking, or her knees bent from a landing
	elif b.h != PLAYER_H or (p.dip > 0 and dir == 0):
		p.frame = KF_DUCK
		p.anim_acc = 0
	# letting go of a run: she skids, leaning back, till she's nearly stopped
	elif p.skid > 0:
		p.frame = KF_SKID
	elif dir != 0 and not box_free((b.x >> 4) + dir, b.y >> 4, PLAYER_W, b.h):
		p.anim_acc = 0
		p.frame = KF_IDLE0
	elif b.vx > 4 or b.vx < -4:
		p.anim_acc += absi(b.vx)
		# the run's stride, quicker the faster she goes
		p.frame = KF_RUN0 + ((p.anim_acc >> 7) % 6)
	else:
		p.anim_acc = 0
		p.frame = KF_IDLE0 + ((tick_count >> 5) & 1)
	p.visible = not (p.invuln & 2) or p.state == PS_ROLL or p.state == PS_DASH

# the Fireblade burns: embers drift off it, and stream from it as it swings
func burn_blade() -> void:
	if has_fire and p.state != PS_ROLL and p.state != PS_CHARGE:
		if p.state == PS_SLASH and p.timer > T_SLASH_ON and p.timer <= T_SLASH_OFF + 1:
			blade_ember(FX_EMBER, -24)
			if p.timer == T_SLASH_ON + 2 or p.timer == T_SLASH_OFF:
				blade_ember(FX_FLAME, -8)
		elif (tick_count & 1) == 0:
			blade_ember(FX_EMBER, -12 - (fx_rand() & 7))

# one tick of hers: what the stick asks for, how she moves, what the move she is in does, what she looks like
func player_tick(input: int, pressed: int) -> void:
	var b := p.b
	var dir := (1 if input & IN_RIGHT else 0) - (1 if input & IN_LEFT else 0)
	remember_presses(pressed, dir)
	edge_open = L.open
	if p.state == PS_LEDGE or p.state == PS_CLIMB or p.state == PS_LOWER:
		ledge_tick(input, pressed, dir)
		if p.state != PS_NORMAL:
			edge_open = 0
			return

	# what she asks for: a duck, a special, a blow, a dodge, a vault, a spell
	duck_tick(input, pressed, dir)
	read_motions(input, dir)
	if (pressed & (IN_LEFT | IN_RIGHT)) and dir != 0 and not (input & IN_DOWN):
		double_tap(dir)
	cancel_roll(input, pressed, dir)
	# a blow pressed a little early comes as soon as she can strike
	if p.atk_buf > 0 and (p.state == PS_NORMAL or (p.state == PS_SLASH and p.timer >= T_SLASH_CANCEL and p.combo != 3)):
		pressed |= IN_ATTACK
	var was := p.state
	if rising_strike(input, pressed, dir):
		pressed &= ~IN_ATTACK
	if dodge_tick(input, pressed, dir):
		edge_open = 0
		return
	vault(dir)
	if start_plunge(input, pressed, dir):
		pressed &= ~IN_ATTACK
	if pressed & IN_ATTACK:
		strike_or_cast(input, dir)
	if p.state != was or p.timer == 0 or was == PS_NORMAL:
		p.atk_buf = 0	# struck, or nothing came of it
	spin_charge(input, pressed)

	run_tick(dir)
	jump_tick(input)
	move_player(dir)
	grab_ledge(dir)

	var px := b.x >> 4
	var py := b.y >> 4
	move_tick(input, pressed, dir, px, py)
	touch_enemies(px, py)
	if magic < T_MAGIC_MAX:	# magic refills slowly
		magic_t += 1
		if magic_t >= T_MAGIC_REGEN:
			magic_t = 0
			magic += 1
	choose_frame(dir)
	burn_blade()
	edge_open = 0

# ---------------- grunts.inc.c: the walkers and flyers

func grunt_kind(en: Enemy) -> int:
	return GRUNT_ATTACKS[L.theme * 3 + (2 if en.type == ET_FLYER else en.atk)]

func grunt_frame(en: Enemy, rate: int) -> int:
	if en.state == ES_DYING:
		return EF_DIE0 if en.timer > T_ENEMY_DIE / 2 else EF_DIE1
	if en.hurt > 0:
		return EF_HURT
	if en.ai == GA_WINDUP:
		return EF_ATK0
	if en.ai == GA_STRIKE:
		return EF_ATK1
	return EF_WALK0 + ((tick_count + en.home_x) / rate) % 6

func grunt_strike(en: Enemy, k: int) -> void:
	var ex := (en.b.x >> 4) + en.b.w / 2
	var ey := (en.b.y >> 4) + en.b.h / 3
	var px := (p.b.x >> 4) + PLAYER_W / 2
	var py := (p.b.y >> 4) + p.b.h - PLAYER_H / 2
	var dx := px - ex
	var dy := py - ey
	var adx := -dx if dx < 0 else dx
	if k == GK_THROW:
		if L.theme == TH_MOUNTAIN:
			spawn_shot(SH_ROCK, ex - SHOT_W / 2, ey - 8, en.facing * 40, -48 - (adx >> 3), true, 90, 0)
		else:
			spawn_shot(SH_SHARD, ex - SHOT_W / 2, ey - 16, en.facing * 56, 0, true, 90, 0)
		sfx |= 1 << SFX_SLASH
	elif k == GK_CAST or k == GK_SPIT:
		var t := adx if adx > 16 else 16
		if k == GK_CAST:	# at her head as she stands: she can duck it
			ey -= 14
		else:
			dy -= 14
		t = dy * 48 / t
		t = clampi(t, -40, 40)
		var ty := SH_ICE if L.theme == TH_ICE else (SH_FIRE if L.theme == TH_KEEP else SH_ORB)
		spawn_shot(ty, ex - SHOT_W / 2, ey, en.facing * 48, t, true, 100, 0)
		sfx |= 1 << (SFX_ICE_CAST if L.theme == TH_ICE else SFX_FIRE_CAST)
	else:
		sfx |= 1 << SFX_SLASH

func grunt_attack(en: Enemy, k: int, in_reach: bool) -> void:
	if en.hurt > 0 or en.state != ES_ALIVE:
		if en.ai != GA_WALK:
			en.ai = GA_WALK
			en.ai_t = GK_REST[k] / 2
		return
	if en.ai_t > 0:
		en.ai_t -= 1
	if en.ai == GA_WALK:
		if in_reach and en.ai_t == 0:
			en.ai = GA_WINDUP
			en.ai_t = GK_WINDUP[k]
			spawn_shot(SH_SPARK, (en.b.x >> 4) + en.b.w / 2 + en.facing * (en.b.w / 2) - SHOT_W / 2,
				(en.b.y >> 4) + 2, 0, 0, false, 8, 0)
	elif en.ai_t == 0:
		if en.ai == GA_WINDUP:
			en.ai = GA_STRIKE
			en.ai_t = T_GRUNT_STRIKE
			grunt_strike(en, k)
		else:
			en.ai = GA_WALK
			en.ai_t = GK_REST[k]

func grunt_blow(en: Enemy, k: int) -> void:
	if en.ai != GA_STRIKE or en.ai_t <= T_GRUNT_STRIKE - T_GRUNT_HIT:
		return
	if k != GK_SWING and k != GK_HEAVY and k != GK_CHARGE:
		return
	var bw: int = GK_REACH[k]
	var by := (en.b.y >> 4) + 4
	var bh := en.b.h - 4
	var bx := (en.b.x >> 4) + en.b.w if en.facing > 0 else (en.b.x >> 4) - bw
	if k == GK_HEAVY:
		by -= 12
		bh += 12
	if p.invuln == 0 and overlap(bx, by, bw, bh, p.b.x >> 4, p.b.y >> 4, PLAYER_W, p.b.h):
		hurt_player((en.b.x >> 4) + en.b.w / 2)

func walker_tick(en: Enemy) -> void:
	var b := en.b
	var k := grunt_kind(en)
	var reach: int = GK_REACH[k]
	var dx := ((p.b.x >> 4) + PLAYER_W / 2) - ((b.x >> 4) + b.w / 2)
	var dy := ((p.b.y >> 4) + PLAYER_H) - ((b.y >> 4) + b.h)
	var front := dx * en.facing - b.w / 2
	grunt_attack(en, k, b.on_ground and front > -8 and front < (96 if k == GK_CHARGE else reach + 12) and dy > -40 and dy < 24)
	if en.hurt > 0:
		en.hurt -= 1
		b.vx = toward_zero(b.vx, 3)
	elif en.state == ES_ALIVE:
		if en.ai == GA_WINDUP:
			b.vx = 0
		elif en.ai == GA_STRIKE:
			if k == GK_CHARGE:
				b.vx = en.facing * T_ENEMY_SPEED * 5
			elif k == GK_THROW or k == GK_CAST:
				b.vx = 0
			else:
				b.vx = en.facing * T_ENEMY_SPEED
		else:
			b.vx = en.facing * T_ENEMY_SPEED
	else:
		b.vx = 0
	fall(b)
	if move_x(b) and en.hurt == 0 and en.ai == GA_WALK:
		en.facing = -en.facing
	move_y(b)
	if b.on_ground and en.hurt == 0 and en.state == ES_ALIVE:
		var l := b.x >> 4
		var r := l + b.w - 1
		var bt := (b.y >> 4) + b.h
		var tx := (r + 1) >> 4 if en.facing > 0 else (l - 1) >> 4
		if coll_at(tx, bt >> 4) == COLL_NONE:
			if en.ai == GA_STRIKE:
				b.x -= b.vx
			else:
				en.facing = -en.facing
	if (b.y >> 4) > L.h * TILE:
		en.state = ES_OFF
		en.visible = false
	grunt_blow(en, k)
	en.frame = grunt_frame(en, 6)

func flyer_tick(en: Enemy) -> void:
	var b := en.b
	var k := grunt_kind(en)
	var reach: int = GK_REACH[k]
	var dx := (p.b.x >> 4) - (b.x >> 4)
	var dy := ((p.b.y >> 4) + PLAYER_H / 2) - ((b.y >> 4) + b.h / 2)
	grunt_attack(en, k, dx > -reach and dx < reach and dy > -48 and dy < (120 if k == GK_SPIT else 48) \
		and (k != GK_SPIT or dx * en.facing > 0))
	if en.hurt > 0:
		en.hurt -= 1
		b.vx = toward_zero(b.vx, 3)
	elif en.state == ES_ALIVE and en.ai == GA_WINDUP:
		b.vx = 0
	elif en.state == ES_ALIVE and en.ai == GA_STRIKE:
		b.vx = en.facing * 32 if k == GK_DIVE else 0
	elif en.state == ES_ALIVE and dx > -220 and dx < 220:
		en.facing = sign_of(dx)
		b.vx = -en.facing * 6 if (k == GK_SPIT and dx > -64 and dx < 64) else en.facing * 10
	else:
		b.vx = 0
	if en.state == ES_DYING:
		b.vy = 12
	elif en.ai == GA_STRIKE and en.hurt == 0 and k == GK_DIVE:
		b.vy = 24 if dy > 4 else (-16 if dy < -4 else 0)
	elif en.ai == GA_WALK and en.ai_t > 0 and k == GK_DIVE and (b.y >> 4) > en.home_y:
		b.vy = -12
	else:
		b.vy = 8 if ((tick_count + en.home_x) & 32) else -8
	b.x += b.vx
	b.y += b.vy
	grunt_blow(en, k)
	en.frame = grunt_frame(en, 4)

# ---------------- orc_warlord.inc.c: the orc warlord, and what every boss does alike

const OA_CLEAVE := 0
const OA_CHARGE := 1
const OA_LEAP := 2
const ORC_TELE := [[44, 38, 28], [36, 28, 22]]

# on to the next thing he does (BA_*), from its start
func boss_turns(en: Enemy, ai: int) -> void:
	en.ai = ai
	en.ai_t = 0

# he winds up for a blow, and she is warned
func boss_warns(en: Enemy) -> void:
	boss_turns(en, BA_TELE)
	en.b.vx = 0
	sfx |= 1 << SFX_BOSS_TELEGRAPH

# his health is down far enough: he roars, and is fiercer from then on (BA_ROAR sends out phase 2's first blow)
func boss_rages(en: Enemy) -> void:
	en.phase2 = true
	boss_turns(en, BA_ROAR)
	en.b.vx = 0
	sfx |= 1 << SFX_BOSS_TELEGRAPH

# beaten: down, then lying still; one who flew falls
func boss_dies(en: Enemy) -> void:
	en.b.vx = 0
	en.frame = BF_DOWN if en.timer > T_BOSS_DIE / 2 else BF_DEAD
	if en.boss == B_SISTER:	# Neve slumps to the ground
		en.frame = BF_HURT if en.timer > T_BOSS_DIE - 10 else BF_DOWN
	fall(en.b)
	move_y(en.b)

# he flinches from a blow, unless he is in the middle of his own
func boss_flinches(en: Enemy) -> void:
	if en.hurt > T_BOSS_GUARD - T_BOSS_FLINCH and (en.ai == BA_MOVE or en.ai == BA_RECOVER):
		en.frame = BF_HURT

# into the wall at full tilt: stunned
func boss_hits_wall(en: Enemy, jolt: int) -> void:
	boss_turns(en, BA_STUN)
	shake = jolt
	sfx |= 1 << SFX_ROCK_SLAM

# stunned: stars go round his head
func stun_stars(en: Enemy) -> void:
	var k := (en.ai_t >> 3) & 7
	if (en.ai_t & 7) == 0:
		spawn_fx(FX_SPARK, mid_x(en.b) + RING_X[k], (en.b.y >> 4) - 2 + (RING_Y[k] >> 2), 0, 0, 12)

# burning beams, or stones, come down from the roof round her
func things_fall() -> void:
	var px := mid_x(p.b)
	spawn_shot(SH_ROCK, px - 56, HUD_H + 8, 0, 0, true, 90, 0)
	spawn_shot(SH_ROCK, px - SHOT_W / 2, HUD_H - 24, 0, 0, true, 90, 0)
	spawn_shot(SH_ROCK, px + 44, HUD_H + 8, 0, 0, true, 90, 0)

# fire running along the ground at his feet from x, its middle, one way or both
func ground_fire(en: Enemy, x: int, dir: int, both: bool) -> void:
	var y := (en.b.y >> 4) + en.b.h - SHOT_H
	spawn_shot(SH_FIRE, x - SHOT_W / 2, y, dir * 40, 0, true, 80, 0)
	if both:
		spawn_shot(SH_FIRE, x - SHOT_W / 2, y, -dir * 40, 0, true, 80, 0)

# he stalks her (gap: px between them) till it's time for a blow
func orc_stalk(en: Enemy, gap: int, dir: int) -> void:
	var b := en.b
	en.facing = dir
	b.vx = dir * (14 if en.phase2 else 10) if gap > 8 else 0
	en.frame = BF_WALK0 + ((en.ai_t >> 3) & 3) if b.vx != 0 else BF_WALK0
	if (gap >= 40 or en.ai_t < 16) and en.ai_t < (40 if en.phase2 else 64):
		return
	if en.struck >= 3:
		en.atk = OA_CHARGE
	elif gap < 56:
		en.atk = OA_CLEAVE
	else:
		en.atk = OA_LEAP if (en.timer & 1) else OA_CHARGE
		en.timer += 1
	if en.atk == OA_CHARGE:
		en.struck = 0
	boss_warns(en)
	# a flash where the blow will come from: the axe above his head, or his shoulder
	spawn_shot(SH_SPARK, mid_x(b) + en.facing * (b.w / 2) - SHOT_W / 2,
		(b.y >> 4) + (24 if en.atk == OA_CHARGE else -8), 0, 0, false, 10, 0)

func orc_wind_up(en: Enemy, gap: int, dir: int) -> void:
	var b := en.b
	var ph := int(en.phase2)
	# the charge's line is set as he crouches; close up, he springs back from her first
	b.vx = -en.facing * 48 if en.atk == OA_CHARGE and en.ai_t <= 14 and gap < 72 else 0
	if en.atk != OA_CHARGE:
		en.facing = dir
	en.frame = BF_WIND_B if en.atk == OA_CHARGE else BF_WIND_A
	if en.ai_t < ORC_TELE[ph][en.atk] + ease_n * T_EASE_TELE:
		return
	boss_turns(en, BA_ACT)
	if en.atk == OA_CHARGE:
		b.vx = en.facing * (72 if ph else 56)
	elif en.atk == OA_LEAP:
		b.vy = -104
		b.vx = clampi((mid_x(p.b) - mid_x(b)) * 16 / 70, -40, 40)
	else:
		sfx |= 1 << SFX_SLASH

# the blow itself: a cleave, the charge or the leap
func orc_act(en: Enemy) -> void:
	var b := en.b
	if en.atk == OA_CLEAVE:
		en.frame = BF_HIT_A
		if en.ai_t == 1:
			shake = 8
			sfx |= 1 << SFX_ROCK_SLAM
			ground_fire(en, mid_x(b) + en.facing * (b.w / 2 + 16), en.facing, en.phase2)
		if en.ai_t <= 6:	# the axe's hit box while the blow lands
			var x := (b.x >> 4) + b.w if en.facing > 0 else (b.x >> 4) - 40
			if p.invuln == 0 and overlap(x, (b.y >> 4) - 16, 40, b.h + 16, p.b.x >> 4, p.b.y >> 4, PLAYER_W, p.b.h):
				hurt_player(mid_x(b))
		if en.ai_t >= (18 if en.phase2 else 26):
			boss_turns(en, BA_RECOVER)
	elif en.atk == OA_CHARGE:
		en.frame = BF_HIT_B
		if en.ai_t >= 70:
			boss_turns(en, BA_RECOVER)
	else:
		en.frame = BF_HIT_A if b.on_ground and en.ai_t > 4 else BF_WIND_A
		if en.ai_t > 4 and b.on_ground:
			b.vx = 0
			shake = 12
			sfx |= 1 << SFX_ROCK_SLAM
			ground_fire(en, mid_x(b), 1, true)
			boss_turns(en, BA_RECOVER)
			if not en.phase2:
				en.ai_t = -8
		elif en.ai_t >= 100:
			boss_turns(en, BA_RECOVER)

func orc_tick(en: Enemy) -> void:
	var b := en.b
	var dx := mid_x(p.b) - mid_x(b)
	var dir := sign_of(dx)
	var gap := absi(dx) - b.w / 2 - PLAYER_W / 2
	if en.state == ES_DYING:
		boss_dies(en)
		return
	if en.hurt > 0:
		en.hurt -= 1
	if not en.phase2 and en.hp * 2 <= en.max_hp:
		boss_rages(en)
	en.ai_t += 1
	match en.ai:
		BA_ROAR:
			en.frame = BF_ROAR
			if not en.phase2 and en.ai_t == 0:
				shake = 16
				sfx |= 1 << SFX_BOSS_TELEGRAPH
			if en.phase2 and en.ai_t == 24:
				ground_fire(en, mid_x(b), 1, true)
				shake = 16
				sfx |= 1 << SFX_FIRE_CAST
			if en.ai_t >= T_BOSS_ROAR:
				boss_turns(en, BA_MOVE)
		BA_MOVE:
			orc_stalk(en, gap, dir)
		BA_TELE:
			orc_wind_up(en, gap, dir)
		BA_ACT:
			orc_act(en)
		BA_STUN:
			en.frame = BF_HURT
			b.vx = 0
			stun_stars(en)
			if en.ai_t >= (50 if en.phase2 else 70):
				boss_turns(en, BA_RECOVER)
		BA_RECOVER:
			b.vx = toward_zero(b.vx, 8)
			en.frame = BF_HIT_A if en.atk == OA_CLEAVE else BF_WALK0
			if en.ai_t >= (16 if en.phase2 else 28) + ease_n * T_EASE_REST:
				boss_turns(en, BA_MOVE)
	boss_flinches(en)
	fall(b)
	var blocked := move_x(b)
	move_y(b)
	if blocked and en.ai == BA_ACT and en.atk == OA_CHARGE:
		boss_hits_wall(en, 16)
		if en.phase2:
			things_fall()

# ---------------- bosses.inc.c: the other bosses, and what every enemy does in a tick

# the other painted bosses (see bosses.inc.c): stalk or hover, a wind-up, the blow, a pause; a roar at half health
const PB_TELE := [[0, 0, 0, 0], [40, 34, 32, 28], [32, 28, 24, 26], [26, 20, 18, 14],
	[30, 26, 20, 18], [28, 22, 22, 18], [22, 24, 18, 18]]
const PB_STUN := [[0, 0], [70, 54], [64, 48], [64, 48], [84, 66], [44, 36], [60, 46]]
const STORM_BLOWS := 3	# the blows the storm lord takes before he lets the lightning go
const STORM_REACH := 28	# how far to his sides it strikes
const T_SWOOP := 20	# ticks of the Wind Harpy's swoop down
const PB_REST := [[0, 0], [30, 26], [28, 20], [24, 16], [26, 18], [18, 12], [20, 16]]
const PB_WAIT := [[0, 0], [56, 36], [60, 40], [48, 32], [48, 30], [40, 26], [48, 36]]
const PB_SPEED := [[0, 0], [6, 8], [6, 9], [20, 26], [14, 18], [20, 26], [0, 0]]
const RING_VX := [56, 40, 0, -40, -56, -40, 0, 40]
const RING_VY := [0, 40, 56, 40, 0, -40, -56, -40]

func pb_ring(type: int, x: int, y: int, n: int) -> void:
	var i := 0
	while i < 8:
		spawn_shot(type, x - SHOT_W / 2, y, RING_VX[i], RING_VY[i], true, 60, 0)
		i += 8 / n

# (low: it only sweeps the ground, she can jump it)
func pb_blow(en: Enemy, reach: int, low: bool) -> void:
	var bx := (en.b.x >> 4) + en.b.w if en.facing > 0 else (en.b.x >> 4) - reach
	if p.invuln == 0 and overlap(bx, (en.b.y >> 4) + (en.b.h - 20 if low else 8), reach, 20 if low else en.b.h - 8, p.b.x >> 4, p.b.y >> 4, PLAYER_W, p.b.h):
		hurt_player((en.b.x >> 4) + en.b.w / 2)

# a root is coming up at x, marked on the floor; or, when she is up at a platform's height and there is one over x, on its
# planks, which sprout it (she can't sit the treant out up there)
func pb_root(x: int, life: int, what: int) -> void:
	var ty: int = L.h - FLOOR_ROWS
	var up := ((p.b.y >> 4) + p.b.h - 4 + TILE - 1) >> 4	# the first row not over her feet
	for i in range(ty - 1, maxi(1, up - 1), -1):
		if coll_at(x >> 4, i) == COLL_ONEWAY:
			ty = i
			break
	spawn_shot(SH_MARK, x - SHOT_W / 2, ty * TILE - SHOT_H, 0, 0, true, life, what)

func pb_marks(x: int, d: int, n: int, life: int, what: int) -> void:
	for i in n:
		var mx: int = x + [0, -1, 1, -2, 2][i] * d
		var l := life + ((i + 1) >> 1) * 10
		if what != SH_BOLT:
			pb_root(mx, l, what)
		else:	# lightning is marked up in the sky it comes from
			spawn_shot(SH_MARK, mx - SHOT_W / 2, HUD_H + 4, 0, 0, true, l, what if i else what | MARK_AIMED)

# two stones roll away from the golem's feet, one each way
func rolling_stones(en: Enemy) -> void:
	var ex := mid_x(en.b)
	var y := (en.b.y >> 4) + en.b.h - SHOT_H
	spawn_shot(SH_ROCK, ex - SHOT_W, y, -44, 0, true, 70, 0)
	spawn_shot(SH_ROCK, ex, y, 44, 0, true, 70, 0)

# his next attack (PA_*), gap px from her
func pb_choose(en: Enemy, gap: int) -> int:
	var alt := PA_B if en.timer & 1 else PA_A
	var third := en.timer % 3
	en.timer += 1	# (while he lives: the attacks he has made)
	if en.boss == B_TREE:
		return PA_C if third == PA_C else PA_A if gap < 48 else third
	if en.boss == B_ROCK:
		return PA_B if gap < 16 else alt
	if en.boss == B_SISTER:
		return PA_A if gap < 40 else alt
	return alt

# the treant's roots come up under her and either side; between her and the far one (away from him) a gap is always
# left. In phase 2 they run out from his feet too, never into the gap.
func tree_slam(en: Enemy) -> void:
	var px := mid_x(p.b)
	var ex := mid_x(en.b)
	var d := 64 if en.phase2 else 56
	var gap := px + (1 if px >= ex else -1) * d / 2	# the gap's middle
	shake = 10
	sfx |= 1 << SFX_ROCK_SLAM
	pb_marks(px, d, 3, 30, SH_VINE)
	if not en.phase2:
		return
	for i in range(1, 4):
		var x: int = ex + en.facing * 40 * i
		if x <= gap - 34 or x >= gap + 34:
			pb_root(x, 12 + 6 * i, SH_VINE)

# the Wind Harpy's swoop: down through where she stands
func harpy_swoop(en: Enemy) -> void:
	var b := en.b
	var dy := maxi(((p.b.y >> 4) + p.b.h) - ((b.y >> 4) + b.h), 0)
	sfx |= 1 << SFX_WIND_GUST
	b.vy = dy * 16 / T_SWOOP
	b.vx = clampi((mid_x(p.b) - mid_x(b)) * 16 / T_SWOOP, -96, 96)

# Neve's dash along the ground; Kaela up on a ledge: a leaping slash
func neve_dash(en: Enemy) -> void:
	en.b.vx = en.facing * (104 if en.phase2 else 92)
	if p.b.on_ground and (p.b.y >> 4) + p.b.h < (en.b.y >> 4) + en.b.h - 32:
		en.b.vy = -112
		en.b.vx = en.facing * 40
	sfx |= 1 << SFX_SLASH

# the warlock's spell, of another element each time: lightning, a gust (in warlock_act), ice
func warlock_spell(en: Enemy) -> void:
	var element := (en.timer >> 1) % 3
	sfx |= 1 << SFX_FIRE_CAST
	if element == 0:	# where she is running to
		pb_marks(mid_x(p.b) + ((p.b.vx * 5) >> 2), 64, 5 if en.phase2 else 3, 20, SH_BOLT)
	elif element == 2:
		pb_ring(SH_SHARD, mid_x(en.b), (en.b.y >> 4) + 20, 8 if en.phase2 else 4)

# the blow lands (the first tick of BA_ACT)
func pb_start(en: Enemy) -> void:
	var k := en.boss
	var a := en.atk
	if k == B_TREE and a == PA_A:
		tree_slam(en)
	elif k == B_ROCK and a == PA_B:
		shake = 14
		sfx |= 1 << SFX_ROCK_SLAM
		rolling_stones(en)
		if en.phase2:
			things_fall()
	elif k == B_WIND and a == PA_A:
		harpy_swoop(en)
	elif k == B_STORM and a == PA_A:
		sfx |= 1 << SFX_THUNDER
		pb_marks(mid_x(p.b), 72, 5 if en.phase2 else 3, 28, SH_BOLT)
	elif k == B_SISTER and a == PA_A:
		neve_dash(en)
	elif k == B_WARLOCK and a == PA_B:
		warlock_spell(en)

# While the blow runs, a function a boss. Each returns 1 when it is over, 2 when it leaves him stuck (stunned).

func tree_act(en: Enemy) -> int:
	var t := en.ai_t
	var ex := mid_x(en.b)
	if en.atk == PA_A:
		if t <= 6:
			pb_blow(en, 36, false)
		return int(t >= 24)
	if en.atk == PA_C:	# the sweep: a root every 5 ticks, 32 px on, to the wall (and back)
		var n := (L.w * TILE - TILE - ex if en.facing > 0 else ex - TILE) / 32
		var i := (t - 1) / 5
		if t == 1:
			shake = 10
			sfx |= 1 << SFX_ROCK_SLAM
		if t <= 6:
			pb_blow(en, 28, true)
		if i >= (2 * n if en.phase2 else n):
			return 2
		if (t - 1) % 5 == 0:
			if i >= n:
				i = 2 * n - 1 - i
			pb_root(ex + en.facing * (36 + 32 * i), 18, SH_VINE | MARK_AIMED)
		return 0
	if t == 1 or t == 11 or (en.phase2 and t == 21):	# seeds, falling short of her, on her and beyond
		var vx := (mid_x(p.b) - ex) >> 1
		vx = vx if t == 1 else (vx * 3 / 4 if t == 11 else vx * 5 / 4)
		spawn_shot(SH_ROCK, ex + en.facing * 16 - SHOT_W / 2, (en.b.y >> 4) + 8, vx, -90, true, 90, 0)
	return int(t >= (30 if en.phase2 else 24))

func golem_act(en: Enemy) -> int:
	var t := en.ai_t
	var x := mid_x(en.b)
	var y := (en.b.y >> 4) - 8
	var vx := (mid_x(p.b) - x) >> 1
	if en.atk == PA_B:
		if t <= 6:
			pb_blow(en, 28, true)
		return int(t >= 26)
	if t == 1:
		sfx |= 1 << SFX_ROCK_SLAM
		spawn_shot(SH_ROCK, x - SHOT_W / 2, y, vx, -96, true, 100, 0)
		if en.phase2:
			spawn_shot(SH_ROCK, x - SHOT_W / 2, y, vx * 3 / 5, -104, true, 100, 0)
			spawn_shot(SH_ROCK, x - SHOT_W / 2, y, vx * 7 / 5, -88, true, 100, 0)
	return int(t >= 24)

# two feathers or shards of ice from (x, y), a little above vy and a little below
func two_shards(x: int, y: int, vx: int, vy: int, spread: int, life: int) -> void:
	spawn_shot(SH_SHARD, x, y, vx, vy - spread, true, life, 0)
	spawn_shot(SH_SHARD, x, y, vx, vy + spread, true, life, 0)

func harpy_act(en: Enemy) -> int:
	var b := en.b
	var t := en.ai_t
	var x := mid_x(b)
	var y := (b.y >> 4) + 20
	if en.atk == PA_A:
		if t == T_SWOOP:
			if p.invuln > 0:	# he got her: up again
				b.vy = -b.vy
			else:	# he didn't: along the ground on his breast
				b.vy = 0
				shake = 12
				sfx |= 1 << SFX_ROCK_SLAM
				if en.phase2:
					spawn_shot(SH_SHARD, x, y, -56, -16, true, 70, 0)
					spawn_shot(SH_SHARD, x, y, 56, -16, true, 70, 0)
		if t > T_SWOOP and b.vy == 0:
			b.vx = toward_zero(b.vx, 6)
			return 2 if t >= T_SWOOP + 12 else 0
		if t >= 2 * T_SWOOP:
			b.vy = 0
			b.vx = 0
			return 1
		return 0
	# the gale: it pushes her back as long as he beats his wings, and feathers come down it at her
	var vy := ((p.b.y >> 4) + 20 - y) / 3
	if t % 16 == 1:
		sfx |= 1 << SFX_WIND_GUST
	if t >= 6 and p.state != PS_LEDGE and p.state != PS_CLIMB:
		var px := mid_x(p.b)
		var vx := p.b.vx
		p.b.vx = en.facing * 16
		move_x(p.b)
		p.b.vx = vx
		if t % 5 == 0:
			spawn_fx_r(FX_FROST, px - en.facing * 60, (p.b.y >> 4) + 4, en.facing * 80, 15, -4, 7, 16)
	if t == 14 or t == 38:
		two_shards(x, y, en.facing * 56, vy, 14, 90)
	if en.phase2 and t == 58:
		spawn_shot(SH_SHARD, x, y, en.facing * 48, vy, true, 90, 0)
	return int(t >= (76 if en.phase2 else 56))

# orbs at her, one after another (the storm lord's, the warlock's); over after the last
func throw_orbs(en: Enemy, y: int, speed: int) -> int:
	var t := en.ai_t
	var x := mid_x(en.b)
	if t == 1 or t == 13 or (en.phase2 and t == 25):
		spawn_shot(SH_ORB, x - SHOT_W / 2, y, sign_of(mid_x(p.b) - x) * speed, ((p.b.y >> 4) - (en.b.y >> 4)) >> 2, true, 120, 0)
	return int(t >= (36 if en.phase2 else 26))

func storm_act(en: Enemy) -> int:
	var b := en.b
	var t := en.ai_t
	var x := mid_x(b)
	var y := b.y >> 4
	if en.atk == PA_A:
		return int(t >= 30)
	if en.atk == PA_B:
		return throw_orbs(en, y + 20, 48)
	# the lightning she struck into him: all round him, then flung out
	if t == 1:
		shake = 10
		sfx |= 1 << SFX_THUNDER
		spawn_fx(FX_BURST, x, y + 36, 0, 0, 10)
		pb_ring(SH_ORB, x, y + 36, 4)	# (eight make the A1200 late)
	if t <= 8 and p.invuln == 0 and overlap((b.x >> 4) - STORM_REACH, y - 16, b.w + 2 * STORM_REACH, b.h + 48,
			p.b.x >> 4, p.b.y >> 4, PLAYER_W, p.b.h):
		hurt_player(x)
	return int(t >= 20)

func neve_act(en: Enemy) -> int:
	var b := en.b
	var x := mid_x(b)
	var y := (b.y >> 4) + 20
	var dir := sign_of(mid_x(p.b) - x)
	if en.atk == PA_B:
		if en.ai_t == 1:
			spawn_shot(SH_SHARD, x, y, en.facing * 64, 0, true, 90, 0)
			two_shards(x, y, en.facing * 60, 0, 16, 90)
		return int(en.ai_t >= 20)
	if en.ai_t < 30 and b.vx != 0:
		return 0
	b.vx = 0
	if en.phase2 and not (en.timer & 1):	# she turns on her heel and dashes back
		en.timer += 1
		en.facing = dir
		boss_warns(en)
		en.ai_t = 2
		spawn_shot(SH_SPARK, x + dir * (b.w / 2) - SHOT_W / 2, (b.y >> 4) + 8, 0, 0, false, 10, 0)
		return 0
	if en.phase2:	# or flings ice back at her
		two_shards(x, y, dir * 60, 0, 24, 90)
	return 1

func warlock_act(en: Enemy) -> int:
	var t := en.ai_t
	var dir := sign_of(mid_x(p.b) - mid_x(en.b))
	if en.atk == PA_A:
		return throw_orbs(en, (en.b.y >> 4) + 12, 64)
	if (en.timer >> 1) % 3 == 1 and (t == 1 or t == 17 or (en.phase2 and t == 33)):	# gusts, from the edge of the screen
		sfx |= 1 << SFX_WIND_GUST
		spawn_shot(SH_WIND, cam_x - 8 if dir > 0 else cam_x + SCREEN_W - 8, (p.b.y >> 4) + 12 + (t >> 2), dir * 64, 0, true, 120, 0)
	return int(t >= (44 if en.phase2 else 34))

func pb_act(en: Enemy) -> int:
	match en.boss:
		B_TREE:
			return tree_act(en)
		B_ROCK:
			return golem_act(en)
		B_WIND:
			return harpy_act(en)
		B_STORM:
			return storm_act(en)
		B_SISTER:
			return neve_act(en)
	return warlock_act(en)

# the roar's burst (half his health gone)
func pb_roar(en: Enemy) -> void:
	var k := en.boss
	var ex := mid_x(en.b)
	var ey := (en.b.y >> 4) + en.b.h / 2
	var px := mid_x(p.b)
	shake = 16
	if k == B_TREE:
		pb_marks(ex, 64, 5, 26, SH_VINE)	# five roots, with room between them
	elif k == B_ROCK:
		rolling_stones(en)
		spawn_shot(SH_ROCK, px - SHOT_W / 2, HUD_H - 24, 0, 0, true, 90, 0)
	elif k == B_STORM:
		pb_marks(px, 96, 3, 16, SH_BOLT)
	else:
		pb_ring(SH_ORB if k == B_WARLOCK else SH_SHARD, ex, ey, 4 if k == B_SISTER else 8)
	sfx |= 1 << (SFX_THUNDER if k == B_STORM else (SFX_ROCK_SLAM if k == B_ROCK or k == B_TREE else SFX_WIND_GUST))

## the golem's armour: where boulder k (0 crown, 1 back shoulder, 2 front shoulder, 3 hip) sits, px, its middle
func chunk_pos(en: Enemy, k: int) -> Vector2i:
	return Vector2i((en.b.x >> 4) + en.b.w / 2 + en.facing * CHUNK_DX[k], (en.b.y >> 4) + en.b.h + CHUNK_DY[k])

# a boulder breaks off the golem: it tumbles away from her, he shrinks by it and staggers
func golem_crumble(en: Enemy) -> void:
	var px := (p.b.x >> 4) + PLAYER_W / 2
	en.parts -= 1
	var c := chunk_pos(en, en.parts)
	spawn_shot(SH_ROCK, c.x - SHOT_W / 2, c.y - SHOT_H / 2, -36 if c.x < px else 36, -64, true, 80, 0)
	spawn_fx(FX_BURST, c.x, c.y, 0, 0, 10)
	spawn_fx(FX_SPARK, c.x, c.y, 0, 0, 8)
	shake = 12
	sfx |= 1 << SFX_ROCK_SLAM
	en.b.x += 2 << 4	# the same middle, his feet where they were
	en.b.w -= 4
	en.b.y += 4 << 4
	en.b.h -= 4
	if en.ai == BA_MOVE or en.ai == BA_RECOVER or en.ai == BA_TELE:
		en.ai = BA_STUN
		en.ai_t = 12
		en.b.vx = 0

# the warlock blinks: to the nearest spot a way off her
func blink_away(en: Enemy) -> void:
	var b := en.b
	var px := (p.b.x >> 4) + PLAYER_W / 2
	var max_x := L.w * TILE - b.w - 32
	var best := b.x >> 4
	var near := 9999
	en.struck = 0
	for i in 3:
		var at := 32 + i * ((max_x - 32) >> 1)
		var d := absi(at + b.w / 2 - px)
		if d >= 88 and d < near:
			near = d
			best = at
	if best == (b.x >> 4):
		return
	spawn_shot(SH_SPARK, (b.x >> 4) + b.w / 2 - SHOT_W / 2, (b.y >> 4) + b.h / 2, 0, 0, false, 12, 0)
	b.x = best << 4
	spawn_shot(SH_SPARK, best + b.w / 2 - SHOT_W / 2, (b.y >> 4) + b.h / 2, 0, 0, false, 12, 0)
	sfx |= 1 << SFX_FIRE_CAST

# the golem's armour: a boulder off at 7/8, 6/8, 5/8 and 3/8 of his health
func shed_armour(en: Enemy) -> void:
	var eighths := (en.hp * 8 - 1) / en.max_hp
	var left := 0 if eighths < 3 else 1 if eighths < 5 else eighths - 3
	while en.parts > left:
		golem_crumble(en)

# he stalks her, hovers near her, or circles her (gap: px between them) till it's time for a blow
func pb_stalk(en: Enemy, gap: int, dir: int) -> void:
	var b := en.b
	var k := en.boss
	var ph := int(en.phase2)
	var sp: int = PB_SPEED[k][ph]
	var flies: bool = BOSS_FLIES[k] != 0
	var px := mid_x(p.b)
	var ex := mid_x(b)
	en.facing = dir
	if flies:
		var x := px + (96 if px < (L.w * TILE) / 2 else -96)
		if k == B_STORM:	# he hangs over her
			x = px + (-40 if ex < px else 40)
		b.vx = sp if x > ex + 4 else (-sp if x < ex - 4 else 0)
	elif k == B_SISTER:
		b.vx = -dir * sp if gap < 28 else (dir * sp if gap > 64 else 0)
	else:
		b.vx = dir * sp if gap > 8 else 0
	en.frame = BF_WALK0 + ((en.ai_t >> 3) & 3) if (b.vx != 0 or flies) else BF_WALK0
	if (gap < 40 and en.ai_t >= 16 and not flies and k != B_WARLOCK) or en.ai_t >= PB_WAIT[k][ph]:
		en.atk = pb_choose(en, gap)
		boss_warns(en)
		spawn_shot(SH_SPARK, ex + dir * (b.w / 2) - SHOT_W / 2, (b.y >> 4) + 8, 0, 0, false, 10, 0)

func pb_wind_up(en: Enemy, dir: int) -> void:
	var tele: Array = PB_TELE[en.boss]
	var ph := int(en.phase2)
	en.b.vx = 0
	if en.boss == B_STORM and en.atk == PA_C and (en.ai_t & 1) == 0:	# he crackles: sparks run round as far as it will reach
		var k := (en.ai_t >> 1) & 7
		spawn_fx(FX_SPARK, mid_x(en.b) + RING_VX[k] * 3 / 4, (en.b.y >> 4) + en.b.h / 2 + 8 + RING_VY[k], 0, 0, 10)
	if en.boss != B_SISTER or en.atk != PA_A:	# her dash's line is set as she crouches
		en.facing = dir
	en.frame = BF_WIND_B if en.atk == PA_B else BF_WIND_A
	if en.ai_t >= (tele[ph * 2 + PA_A] + 6 if en.atk == PA_C else tele[ph * 2 + en.atk]) + ease_n * T_EASE_TELE:
		boss_turns(en, BA_ACT)
		pb_start(en)

# what being struck brings on, if he isn't in the middle of a blow of his own
func pb_answer(en: Enemy) -> void:
	var idling := en.ai == BA_MOVE or en.ai == BA_RECOVER
	if en.boss == B_STORM:
		# too often, and he lets the lightning go (Story: never); his bolt lured onto him draws it off
		if en.ai == BA_STUN:
			en.struck = 0
		if idling and en.struck >= STORM_BLOWS and skill != SKILL_STORY:
			en.struck = 0
			en.atk = PA_C
			boss_warns(en)
	elif en.boss == B_WARLOCK and idling and en.struck and en.hurt <= T_BOSS_GUARD - T_BOSS_FLINCH - 3:
		blink_away(en)

# a flyer's height: bobbing about its own, or the swoop; knocked out of the air it falls
func pb_fly(en: Enemy) -> bool:
	var b := en.b
	var y := b.y >> 4
	var blocked := false
	if en.ai == BA_STUN:
		fall(b)
		blocked = move_x(b)
		move_y(b)
		return blocked
	if en.boss != B_WIND or en.ai != BA_ACT or en.atk != PA_A:
		b.vy = 6 if ((tick_count >> 4) & 1) else -6
		if y > en.home_y + 24:
			b.vy = -32
		if y < en.home_y - 24:
			b.vy = 6
		# crossing over her to its side: up, over her head
		if en.ai == BA_MOVE and b.vx != 0 and absi(mid_x(p.b) - mid_x(b)) < 72 and y > HUD_H + 4:
			b.vy = -16
	blocked = move_x(b)
	b.y += b.vy
	return blocked

func painted_tick(en: Enemy) -> void:
	var b := en.b
	var k := en.boss
	var flies: bool = BOSS_FLIES[k] != 0
	var dx := mid_x(p.b) - mid_x(b)
	var dir := sign_of(dx)
	var gap := absi(dx) - b.w / 2 - PLAYER_W / 2
	var blocked := false
	if en.state == ES_DYING:
		boss_dies(en)
		return
	if en.hurt > 0:
		en.hurt -= 1
	if en.parts > 0:
		shed_armour(en)
	# half his health gone (the golem: down to 3/8, his armour all gone) he roars
	if not en.phase2 and (en.hp * 8 <= en.max_hp * 3 if k == B_ROCK else en.hp * 2 <= en.max_hp):
		boss_rages(en)
	en.ai_t += 1
	match en.ai:
		BA_ROAR:
			en.frame = BF_ROAR
			b.vx = 0
			if not en.phase2 and en.ai_t == 0:
				shake = 16
				sfx |= 1 << SFX_BOSS_TELEGRAPH
			if en.phase2 and en.ai_t == 24:
				pb_roar(en)
			if en.ai_t >= T_BOSS_ROAR:
				boss_turns(en, BA_MOVE)
		BA_MOVE:
			pb_stalk(en, gap, dir)
		BA_TELE:
			pb_wind_up(en, dir)
		BA_ACT:
			en.frame = BF_HIT_B if en.atk == PA_B else BF_HIT_A
			var over := pb_act(en)
			if over:
				boss_turns(en, BA_STUN if over == 2 else BA_RECOVER)
		BA_STUN:
			en.frame = BF_HIT_A if k == B_TREE and en.atk == PA_C else BF_HURT	# (the treant: his arms stuck in the ground)
			b.vx = 0
			stun_stars(en)
			if en.ai_t >= PB_STUN[k][int(en.phase2)]:
				boss_turns(en, BA_RECOVER)
		BA_RECOVER:
			b.vx = toward_zero(b.vx, 8)
			en.frame = BF_WALK0 + ((en.ai_t >> 3) & 3) if flies else BF_WALK0
			if en.ai_t >= PB_REST[k][int(en.phase2)] + ease_n * T_EASE_REST:
				boss_turns(en, BA_MOVE)
				if k == B_WARLOCK and (en.atk == PA_B or en.phase2):
					blink_away(en)	# after a spell (any blow later)
	boss_flinches(en)
	pb_answer(en)
	if flies:
		blocked = pb_fly(en)
	else:
		fall(b)
		blocked = move_x(b)
		move_y(b)
	if blocked and k == B_SISTER and en.ai == BA_ACT and en.atk == PA_A:
		boss_hits_wall(en, 10)

func boss_tick(en: Enemy) -> void:
	if en.boss == B_ORC:
		orc_tick(en)
	else:
		painted_tick(en)

func enemy_tick(en: Enemy) -> void:
	if en.state == ES_OFF:
		return
	if en.state == ES_NPC:	# a villager stands, breathes, and turns to her
		en.facing = -1 if (p.b.x >> 4) + PLAYER_W / 2 < (en.b.x >> 4) + en.b.w / 2 else 1
		en.frame = ((tick_count + e.find(en) * 23) >> 5) & 1
		return
	if en.state == ES_DYING and en.type == ET_BOSS and en.boss == B_SISTER:
		if en.timer > 0:
			en.timer -= 1	# Neve stays where she slumped, for the story to go on from
		en.ai_t += 1
		en.visible = true
	elif en.state == ES_DYING:
		en.timer -= 1
		en.visible = (en.type == ET_BOSS and en.timer > 24) or (en.type != ET_BOSS and en.timer > 8) or (en.timer & 2) != 0
		if en.timer <= 0:
			en.state = ES_OFF
			en.visible = false
			return
	if en.type == ET_WALKER:
		walker_tick(en)
	elif en.type == ET_FLYER:
		flyer_tick(en)
	else:
		boss_tick(en)
		# struck a moment ago, blows glance off: after the flinch he flickers
		if en.state == ES_ALIVE:
			en.visible = not (en.hurt <= T_BOSS_GUARD - T_BOSS_FLINCH and (en.hurt & 4) != 0)

## Neve beaten: a moment after she slumps, Kaela walks over to her by herself (the player's input is set aside);
## beside her she turns to her and stands, and clear_t counts (bosses.inc.c neve_walk)
func neve_walk(en: Enemy) -> int:
	var px := (p.b.x >> 4) + PLAYER_W / 2
	var ex := (en.b.x >> 4) + en.b.w / 2
	var side := -1 if px < ex else 1
	var reach := en.b.w / 2 + PLAYER_W / 2 + 4
	# the near side, unless she slumped against a wall: then the other
	if ex + side * reach < TILE + PLAYER_W / 2 + 2 or ex + side * reach > L.w * TILE - TILE - PLAYER_W / 2 - 2:
		side = -side
	var dx := ex + side * reach - px
	if en.ai_t < 240 and dx > 8:
		return IN_RIGHT
	if en.ai_t < 240 and dx < -8:
		return IN_LEFT
	if p.state == PS_NORMAL and p.b.on_ground:
		p.facing = -side
		clear_t += 1
	return 0

# ---------------- villages.inc.c: talking to villagers, and the shop

# the villager she stands beside (an enemy slot), or -1
func near_npc() -> int:
	var px := p.b.x >> 4
	var py := p.b.y >> 4
	if not p.b.on_ground or p.state != PS_NORMAL:
		return -1
	for i in num_enemies:
		var en := e[i]
		if en.state == ES_NPC and overlap(px - NPC_REACH, py, PLAYER_W + 2 * NPC_REACH, PLAYER_H,
				en.b.x >> 4, en.b.y >> 4, en.b.w, en.b.h):
			return i
	return -1

func talk_to(en: Enemy) -> void:
	sfx |= 1 << SFX_CARD_ADVANCE
	if en.boss == NPC_SHOP:	# the shopkeeper: his wares
		mode = MODE_SHOP
		mode_timer = 0
		shop_cur = 0
		shop_msg = SM_NONE
		talk_t = 0
		serial += 1
	else:
		talk = en.boss
		talk_t = T_TALK

# the price of a shop item (0: not for sale)
func shop_price(item: int) -> int:
	if item == SHOP_LIFE:
		return PRICE_LIFE
	if item == SHOP_POTION:
		return PRICE_POTION
	if item == SHOP_BLADE:
		return PRICE_BLADE * (blade + 1)
	return 0

func shop_tick(pressed: int) -> void:
	var item := shop_cur
	var price := shop_price(item)
	if mode_timer < 10:
		return
	if pressed & IN_DOWN:
		shop_cur = (item + 1) % NUM_SHOP
		shop_msg = SM_NONE
		sfx |= 1 << SFX_CARD_ADVANCE
	if pressed & IN_UP:
		shop_cur = (item + NUM_SHOP - 1) % NUM_SHOP
		shop_msg = SM_NONE
		sfx |= 1 << SFX_CARD_ADVANCE
	if not (pressed & IN_ATTACK):
		return
	if item == SHOP_LEAVE:
		mode = MODE_PLAY
		serial += 1
		sfx |= 1 << SFX_CARD_ADVANCE
		return
	var full := (lives >= MAX_LIVES or inf_lives) if item == SHOP_LIFE else (potion if item == SHOP_POTION else blade >= MAX_BLADE)
	if full:
		shop_msg = SM_FULL
	elif gold < price:
		shop_msg = SM_POOR
	else:
		gold -= price
		if item == SHOP_LIFE:
			lives += 1
		elif item == SHOP_POTION:
			potion = true
		else:
			blade += 1
		shop_msg = SM_BOUGHT
		sfx |= 1 << SFX_PICKUP
		return
	sfx |= 1 << SFX_SHOT_HIT

# ---------------- death.inc.c: her death: the slow fall, the revive potion, lives

# back to the last checkpoint, briefly safe
func to_checkpoint() -> void:
	load_level(check_level)
	p.b.x = check_x << 4
	p.b.y = check_y << 4
	p.top_y = check_y
	p.invuln = 50
	cam_x = check_x - SCREEN_W / 2
	clamp_camera()

func dying() -> bool:
	return mode == MODE_PLAY and p.state == PS_DEAD

func out_of_world() -> bool:
	return (p.b.y >> 4) > L.h * TILE

func start_dying() -> void:
	if p.state != PS_HURT and p.state != PS_LAND:	# (her last blow was still coming: nothing threw her back yet)
		p.b.vx = -p.facing * T_HURT_BACK
		p.b.vy = -48
	if p.b.vy < 0:
		p.b.on_ground = false
	p.state = PS_DEAD
	p.timer = 0
	p.frame = KF_HURT
	p.hp = 0
	p.invuln = 0
	p.visible = true
	dead_t = 0
	ask = ASK_NONE
	talk_t = 0
	hitstop = T_DIE_STOP
	shake = 14
	sfx |= 1 << SFX_PLAYER_DIE

func lose_life() -> void:
	ask = ASK_NONE
	deaths += 1
	if skill == SKILL_STORY and boss >= 0 and ease_n < MAX_EASE:
		ease_n += 1
	if not inf_lives:
		lives -= 1
		if lives < 0:	# no extra life left: game over
			lives = 0
			mode = MODE_OVER
			mode_timer = 0
			serial += 1
			over_cur = OV_CONTINUE if over_has(OV_CONTINUE) else OV_GIVE_UP
			return
	to_checkpoint()

# the potion: up from her knees where she fell; out of a pit, at the checkpoint. No life lost, no fall counted.
func revive() -> void:
	ask = ASK_NONE
	potion = false
	if out_of_world():
		to_checkpoint()
	else:
		p.state = PS_LAND
		p.timer = 0
		p.frame = KF_LAND_HARD
		p.hp = max_hp
		p.invuln = 100
		p.top_y = p.b.y >> 4
	sfx |= 1 << SFX_PICKUP
	shake = 10
	var x := (p.b.x >> 4) + PLAYER_W / 2
	var y := (p.b.y >> 4) + p.b.h
	spawn_fx(FX_BURST, x, y - 24, 0, 0, 14)
	cinders(x, y, 0, 8)

func dead_tick(pressed: int) -> void:
	var b := p.b
	var pit := out_of_world()
	if ask:	# everything waits for her answer
		ask_t += 1
		if pressed & (IN_LEFT | IN_RIGHT | IN_UP | IN_DOWN):
			ask = ASK_KEEP if ask == ASK_USE else ASK_USE
			sfx |= 1 << SFX_CARD_ADVANCE
		elif pressed & IN_ATTACK:
			if ask_t < T_ASK_WAIT:	# still hammering away from the fight: not an answer
				ask_t = 0
			elif ask == ASK_USE:
				revive()
			else:
				lose_life()
		return
	p.timer += 1
	if p.timer % DIE_SLOW == 0:
		fx_tick()
		for i in num_enemies:
			enemy_tick(e[i])
		shots_tick()
		if not pit:
			edge_open = L.open
			if b.on_ground or b.x < 0 or (b.x >> 4) + PLAYER_W > L.w * TILE:
				b.vx = 0
			fall(b)
			move_x(b)
			move_y(b)
			edge_open = 0
			# what she threw before she fell has felled him: the win is hers, she gets up
			if boss >= 0 and e[boss].state != ES_ALIVE:
				p.hp = 1
				p.state = PS_LAND
				p.timer = 0
				p.frame = KF_LAND_HARD
				p.top_y = b.y >> 4
				return
	if pit or b.on_ground:
		dead_t += 1
	if not pit and dead_t:
		p.frame = KF_LAND_HARD if dead_t < T_DIE_KNEEL else KF_FALLEN
		if dead_t == T_DIE_KNEEL:
			sfx |= 1 << SFX_LAND
			shake = 4
	var end := T_DIE_PIT if pit else T_DIE_DOWN
	if (pressed & IN_ATTACK) and dead_t >= (0 if pit else T_DIE_KNEEL) + T_DIE_SKIP:
		dead_t = end
	if dead_t < end and p.timer < T_DIE_MAX:
		return
	if potion:
		ask = ASK_USE
		ask_t = 0
	else:
		lose_life()

# ---------------- play.inc.c: a tick of play

# out of hearts, or out of the world? Returns true if the tick ends there: a heart lost to a fall, or she is dying
func check_death() -> bool:
	var fell := out_of_world()
	if p.hp > 0 and not fell:
		return false
	if p.hp <= 0 and boss >= 0 and not fell:
		if e[boss].state != ES_ALIVE:	# felled together: the win is hers
			p.hp = 1
			return false
		if p.state == PS_SLASH and p.timer <= T_SLASH_OFF:	# her last blow is still coming
			return false
	if p.hp > 1 and boss < 0:	# a fall costs a heart, not a life, while she has one to spare
		var hearts := p.hp - 1
		var had_magic := magic
		sfx |= 1 << SFX_PLAYER_HURT
		shake = 10
		to_checkpoint()
		p.hp = hearts
		magic = had_magic
	else:
		start_dying()
	return true

# a checkpoint every 16 tiles she travels, or a new room, on solid ground under both feet
func save_checkpoint() -> void:
	var px := p.b.x >> 4
	var py := p.b.y >> 4
	var row := (py + PLAYER_H) >> 4
	if boss >= 0 or not p.b.on_ground or p.state != PS_NORMAL or p.b.h != PLAYER_H:
		return
	if level == check_level and px < check_x + 256 and px > check_x - 256:
		return
	if coll_at(px >> 4, row) == COLL_SOLID and coll_at((px + PLAYER_W - 1) >> 4, row) == COLL_SOLID \
			and coll_at((px - 16) >> 4, row) == COLL_SOLID and coll_at((px + PLAYER_W + 15) >> 4, row) == COLL_SOLID:
		check_x = px
		check_y = py
		check_level = level

# is the level over? At its way out, or in an arena a while after the boss is gone (with Neve, once they have met)
func level_done() -> bool:
	if L.exit_x > 0:
		return (p.b.x >> 4) >= L.exit_x
	if boss < 0:
		return false
	var en := e[boss]
	if en.state == ES_DYING and en.boss == B_SISTER:
		return clear_t >= T_NEVE_STAY or en.ai_t >= 400
	if en.state != ES_OFF:
		return false
	clear_t += 1
	return clear_t >= T_CLEAR_WAIT

# the camera follows with look-ahead, eased by 1/8 per frame; the look-ahead swings over gently when she turns
func follow_camera() -> void:
	var look := (p.spin_face if p.state == PS_SPIN else p.facing) * CAM_LOOK
	var turn := CAM_TURN if p.b.vx > 8 or p.b.vx < -8 else CAM_TURN / 2
	if cam_look < look:
		cam_look = mini(cam_look + turn, look)
	elif cam_look > look:
		cam_look = maxi(cam_look - turn, look)
	cam_x += (mid_x(p.b) - SCREEN_W / 2 + cam_look - cam_x) >> 3
	clamp_camera()

func play_tick(input: int, pressed: int) -> void:
	play_ticks += 1
	if shake > 0:
		shake -= 1
	if safe > 0:
		safe -= 1
	# impact freeze: presses made during it are kept for after (a combo's next blow, a motion's fire)
	if hitstop > 0:
		hitstop -= 1
		stop_press |= pressed
		return
	pressed |= stop_press
	stop_press = 0
	if p.state == PS_DEAD:
		dead_tick(pressed)
		return
	fx_tick()
	if boss >= 0 and e[boss].state == ES_DYING and e[boss].boss == B_SISTER \
			and e[boss].timer <= T_BOSS_DIE - T_NEVE_WALK:
		input = neve_walk(e[boss])
		pressed = 0
	if talk_t > 0:
		talk_t -= 1
	if (pressed & IN_ATTACK) and credits == 0 and near_npc() >= 0:	# fire beside a villager: words, not a blow
		talk_to(e[near_npc()])
		pressed &= ~IN_ATTACK
		input &= ~IN_ATTACK
		if mode != MODE_PLAY:
			return
	player_tick(input, pressed)
	for i in num_enemies:
		# in the credits they wait in the wings till the screen gets to them, or for their cue
		if credits and (e[i].b.x >> 4) > cam_x + SCREEN_W + 16 and credits_t < int(C.credits[credits - 1]["cue"]):
			continue
		enemy_tick(e[i])
	shots_tick()
	# near a boss gate: the ground shakes, something roars beyond it
	if L.gate == GATE_BOSS and not warned and (p.b.x >> 4) + PLAYER_W >= L.gate_x - 128:
		warned = true
		shake = 20
		sfx |= 1 << SFX_ROCK_SLAM
	if credits:	# no way out, no falling: only the show (credits_tick moves the camera)
		p.hp = maxi(p.hp, 2)
		return
	if change_room() or check_death():
		return
	save_checkpoint()
	if level_done():
		# Old School: on with the hearts she has left; only a boss beaten, a village, a heart or a new life heals her
		if skill == SKILL_OLD and boss < 0:
			carry = p.hp
		if ret_stage:	# a village she came back to shop in
			go_back()
		else:
			enter_stage(stage + 1)
		return
	follow_camera()

# ---------------- continue.inc.c: continuing after a game over, and going back to a village

# a continue starts the level again: from its second half if she got that far (the village stop is behind her),
# and a boss is fought again from the level before his arena
func continue_stage(st_index: int) -> int:
	while st_index > 0:
		var st: Dictionary = C.stages[st_index]
		if st["kind"] == STAGE_LEVEL:
			var lv: Level = C.levels[st["level"]]
			var arena := false
			for n in lv.spawns.size() / 3:
				if lv.spawns[n * 3] >= BOSS_KIND and lv.spawns[n * 3] < PICKUP_KIND:
					arena = true
			if not arena:
				return st_index
		st_index -= 1
	return 0

# the stage she would come back to from a village: where she is, or after a game over the continue
func back_stage() -> int:
	return continue_stage(stage) if mode == MODE_OVER else stage

# back to a village to shop: the stage of the last village she passed, or -1 (none behind her, or in one now).
# From the pause screen (during play) and game over; go_village takes her there, and its way out leads back
# to where she was (the checkpoint; from game over, the continue). (game_village in continue.inc.c)
func village() -> int:
	if (mode != MODE_PLAY and mode != MODE_OVER) or credits or demo or skill == SKILL_OLD:
		return -1
	if mode == MODE_PLAY and p.state == PS_DEAD:	# (no way out of dying)
		return -1
	var from := back_stage()
	if village_stage(from) or ret_stage:
		return -1
	for st_index in range(from - 1, 0, -1):
		if village_stage(st_index):
			return st_index
	return -1

# is this choice (OV_*) on game over's list now? (game_over_has in continue.inc.c)
func over_has(choice: int) -> bool:
	if choice == OV_CONTINUE:
		return skill != SKILL_OLD or continues > 0
	return choice != OV_VILLAGE or village() >= 0

func go_village() -> void:
	var v := village()
	if v < 0:
		return
	if mode == MODE_OVER:	# a continue: lives back, and the level from its start afterwards
		lives = T_START_LIVES
		ret_stage = continue_stage(stage)
		ret_level = C.stages[ret_stage]["level"]
		ret_x = C.levels[ret_level].player_x
		ret_y = C.levels[ret_level].player_y
		ret_gates = [0, 0, 0, 0]
	else:	# from the pause: back to her last checkpoint
		ret_stage = stage
		ret_level = check_level
		ret_x = check_x
		ret_y = check_y
		ret_gates = gates.duplicate()
	sfx |= 1 << SFX_CARD_ADVANCE
	enter_stage(v)

# out of the village's gate: back on the road where she left it
func go_back() -> void:
	enter_stage(ret_stage)
	ret_stage = 0
	gates = ret_gates.duplicate()
	check_level = ret_level
	check_x = ret_x
	check_y = ret_y
	to_checkpoint()

# game over: continue (lives back, the level again), back to the village to shop, or give up
func over_tick(pressed: int) -> void:
	if mode_timer < T_OVER_WAIT:
		return
	if pressed & (IN_UP | IN_DOWN):
		var d := 1 if (pressed & IN_DOWN) else NUM_OV - 1
		over_cur = (over_cur + d) % NUM_OV
		while not over_has(over_cur):
			over_cur = (over_cur + d) % NUM_OV
		sfx |= 1 << SFX_CARD_ADVANCE
	elif pressed & IN_ATTACK:
		sfx |= 1 << SFX_CARD_ADVANCE
		if over_cur == OV_GIVE_UP:
			enter_stage(0)
		elif over_cur == OV_VILLAGE:
			go_village()
		else:
			if skill == SKILL_OLD:
				continues -= 1
				gold = 0
			lives = T_START_LIVES
			enter_stage(continue_stage(stage))

# ---------------- menus.inc.c: the start menu, the demos and the credits

func menu_tick(pressed: int) -> void:
	var n := NUM_MAIN if menu_page == MENU_MAIN else NUM_SKILLS
	if mode_timer < 10:
		return
	if pressed & (IN_UP | IN_DOWN):
		menu_cur = (menu_cur + (1 if pressed & IN_DOWN else n - 1)) % n
		sfx |= 1 << SFX_CARD_ADVANCE
	elif pressed & IN_ATTACK:
		sfx |= 1 << SFX_CARD_ADVANCE
		if menu_page == MENU_SKILL:
			set_skill(menu_cur)
			enter_stage(stage + 1)
		elif menu_cur == MAIN_START:
			open_menu(MENU_SKILL, SKILL_STANDARD)
		else:
			open_credits()

# the title's cheat, pressed on the stick: left, left, right, right, left, right, down, down: deaths cost no life
const CHEAT_SEQ := [IN_LEFT, IN_LEFT, IN_RIGHT, IN_RIGHT, IN_LEFT, IN_RIGHT, IN_DOWN, IN_DOWN]

func cheat_tick(pressed: int) -> void:
	var k := pressed & (IN_LEFT | IN_RIGHT | IN_DOWN)
	if k == 0:
		return
	if k == CHEAT_SEQ[cheat_pos]:
		cheat_pos += 1
	elif k != IN_LEFT:
		cheat_pos = 0
	else:
		cheat_pos = 2 if cheat_pos > 0 and CHEAT_SEQ[cheat_pos - 1] == IN_LEFT else 1
	if cheat_pos == 8:
		inf_lives = true
		cheat_pos = 0
		sfx |= 1 << SFX_PICKUP

# fire on the title, a story card, the map or THE END: on to what follows
func screen_done(input: int) -> void:
	var st: Dictionary = C.stages[stage]
	sfx |= 1 << SFX_CARD_ADVANCE
	if mode == MODE_END:
		open_credits()
	elif mode == MODE_TITLE:
		open_menu(MENU_MAIN, MAIN_START)
	elif mode == MODE_CARD and (int(st["reward"]) & RW_INLINE):
		stage = card_ret	# a mid-level card: back to the level as it was
		mode = MODE_PLAY
		serial += 1
	elif mode == MODE_CARD and (input & IN_DOWN):
		# down + fire skips the rest of the story (its rewards still count)
		enter_stage(stage + 1)
		while mode == MODE_CARD:
			enter_stage(stage + 1)
	elif mode == MODE_CARD and int(st["map"]) >= 0:
		# the world map: the path draws on to the next stop
		mode = MODE_MAP
		mode_timer = 0
		serial += 1
	else:
		enter_stage(stage + 1)

## a demo now, whatever is on (the title starts them by itself after T_DEMO_WAIT; game_start_demo in menus.inc.c)
func start_demo(n: int) -> void:
	set_skill(SKILL_STANDARD)	# (warp keeps the way to play, and the cheat)
	inf_lives = false
	warp(int(C.demos[n]["stage"]))
	demo = n + 1
	demo_t = 0
	demo_next = (n + 1) % C.demos.size()
	tape_start(C.demos[n]["moves"])

## time for a demo's own words across the top, in place of the HUD? They come and go
func demo_note() -> bool:
	return demo and demo_t % 300 >= 180	# (not at first: a boss's name goes there)

## A tick of a demo: it is over at the recording's end, at any press, or when the play leaves the level (or she dies,
## if the recording has gone out of step).
func demo_tick(pressed: int) -> void:
	var inp := tape_input()
	var press := inp & ~tape_prev
	var st := stage
	if not pressed and inp >= 0:
		if demo_t == 0:
			tick_count = 0	# (things that bob go by it)
		tape_prev = inp
		demo_t += 1
		play_tick(inp, press)
		if mode == MODE_PLAY and stage == st and deaths == 0:
			return
	enter_stage(0)
	if not (pressed & (IN_ATTACK | IN_JUMP)):
		return
	sfx |= 1 << SFX_CARD_ADVANCE
	open_menu(MENU_MAIN, MAIN_START)

## A tick of the credits: Kaela plays her recording; fire (the player's own) leaves them.
func credits_tick(pressed: int) -> void:
	var c: Dictionary = C.credits[credits - 1]
	if (pressed & IN_ATTACK) and (credits > 1 or credits_t >= T_CARD_WAIT):
		sfx |= 1 << SFX_CARD_ADVANCE
		leave_credits()
		return
	var inp := maxi(tape_input(), 0)	# (it may stop before the room's end)
	var press := inp & ~tape_prev
	if credits_t == 0:
		tick_count = 0	# (things that bob go by it)
	tape_prev = inp
	credits_t += 1
	play_tick(inp, press)
	sfx &= ~(1 << SFX_PICKUP)	# she picks up dozens of coins, and their chime isn't in the tune's key
	cam_x = mini(credits_t, int(c["stop"]))	# a pixel a tick, through a hit's freeze too
	if credits_t < int(c["end"]):
		return
	if credits < C.credits.size():
		credits_room(credits)
	else:
		leave_credits()

# ---------------- game.c: a tick

func tick(input: int) -> void:
	var pressed := input & ~prev_input
	prev_input = input
	sfx = 0
	if mode == MODE_PLAY:
		if credits:
			credits_tick(pressed)
		elif demo:
			demo_tick(pressed)
		else:
			play_tick(input, pressed)
	else:
		mode_timer += 1
		idle = 0 if input else idle + 1
		if idle >= T_DEMO_WAIT and (mode == MODE_TITLE or mode == MODE_MENU) and not C.demos.is_empty():
			start_demo(demo_next)
			return
		if mode == MODE_TITLE:
			cheat_tick(pressed)
		if mode == MODE_SHOP:
			shop_tick(pressed)
		elif mode == MODE_MENU:
			menu_tick(pressed)
		elif mode == MODE_OVER:
			over_tick(pressed)
		elif mode_timer >= T_CARD_WAIT and (pressed & (IN_ATTACK | IN_JUMP)):
			screen_done(input)
	tick_count += 1

func state_line() -> String:
	var out := "%d %d %d %d %d %d %d %d %d %d %d %d %d %d %d" % [tick_count, mode, stage, level,
		p.b.x, p.b.y, p.b.vx, p.b.vy, p.state, p.frame, p.hp, magic, cam_x, deaths, serial]
	out += " x%d h%d,%d l%d g%d r%d" % [sfx, hitstop, shake, lives, gold, ret_stage]
	out += " k%d,%d,%d,%d m%d,%d" % [skill, int(half), continues, ease_n, menu_page, menu_cur]
	out += " q%d,%d,%d" % [int(potion), ask, dead_t]
	out += " v%d,%d c%d o%d t%d,%d b%d,%d" % [p.facing, int(p.visible), cam_look, over_cur, talk, talk_t, shop_cur, shop_msg]
	for i in num_enemies:
		out += " %d,%d,%d,%d,%d,%d,%d" % [e[i].b.x, e[i].b.y, e[i].state, e[i].hp, e[i].frame,
			e[i].facing, int(e[i].visible)]
	for i in MAX_SHOTS:
		if s[i].active:
			out += " s%d,%d,%d,%d" % [i, s[i].type, s[i].x, s[i].y]
	for i in MAX_FX:
		if fx[i].life > 0:
			out += " f%d,%d,%d,%d,%d" % [i, fx[i].type, fx[i].x, fx[i].y, fx[i].life]
	return out

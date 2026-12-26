## Legend of the Fireblade (Godot build). Draws the game exactly the way the
## Amiga does (copper sky bands, 16x16 tile playfield, bobs, Kaela on top,
## HUD in the top 16 lines, text screens) and runs GameLogic at 50 Hz.
##
## Command line (after --):
##   --parity <inputs.txt>               run scripted input headless, print state per tick
##   --autotest <dir> <inputs> <t1,t2..> play scripted input, save screenshots at those ticks (p<t>: paused)
extends Node2D

const SHARED := "res://shared/"
const PROJECTILES := 0       # sheets.json: the small shots and the pickups
const KAELA_FRAMES := GameLogic.KF_BODY     # frames in 128x96 cells; the climb sheet's five follow
const KAELA_SHEET := 42      # the 128x96 sheet's frames: KF_BODY of them, then those after the climb (KF_LAND_HARD on)
const KAELA_CELL_H := 96     # its rows (tools/art/kaela/cut.py): she stands in the lowest 64, flying hair and raised blades go above
const HUD_H := 16

var C: Level.Campaign
var logic: GameLogic
var kaela_sets: Array = []        # per sword: her sheet, it mirrored, the climb sheet, it mirrored
var climb_info: Dictionary
var kaela_front: Array            # per set and frame: [first row, height] of the front half of her cell
var fb_tex: Array                 # Kaela's fireball frames, flying right and mirrored
var fb_shown: Array = []          # this frame's fireballs on sprites: [x, y, mirrored, frame]
var fx_tex: Texture2D             # the combat effects (tools/art/fire/fx.py): 32 px cells
var fx_info: Array                # per FX_* type: [first cell, cells, height]
var fb_skip := 0                  # shots drawn that way (not as bobs)
var font_tex: Texture2D
var theme_tex := {}               # theme index -> {name: [normal, flipped]}
var backdrops := {}               # backdrops.json: per theme name, palette and bands (first line, scroll rate)
var skies := {}                   # skies.json: per theme name, colour 0 for each copper step
const FLAME_TILE := 15                 # slot 14 + 1; its flicker frames are tiles 49-51
const FLAME_FRAMES := [15, 49, 50, 51]
const GATE_GFX := 129                  # the painted gates (tools/assets/tiles.py GATE_KIT)
const FIRE_GFX0 := GATE_GFX + 12       # the wall of fire's frame-0 tiles (amiga/tiles.h, gate_kit.py)
const FIRE_GFX1 := GATE_GFX + 32
var bg_node: Node2D               # sky and backdrop, drawn behind this node (backdrop.gd)
var weather := Weather.new()      # ambient particles (Amiga: sprite 4)
var sheets: Dictionary            # bob sheets: frame sizes, offsets, boss/walker sheet
var paused := false               # P or Start during play
var pause_fire := 0               # fire was down on the last paused frame (a fresh press leaves for the village)
var view_cam := 0                 # camera plus screen shake, for bobs
var audio_info: Dictionary        # sfx names, tunes, the tune for each stage
var sfx_streams: Array = []
var sfx_players: Array = []
var music: AudioStreamPlayer
var loud := 1.0                    # of the music's volume
var tune := -1

var script_input: Array = []
var touch: TouchPad               # on-screen controls (mobile.tscn), or null
var autotest_dir := ""
var shots_at := {}

func _ready() -> void:
	C = Level.Campaign.load_dir(SHARED)
	backdrops = JSON.parse_string(FileAccess.get_file_as_string(SHARED + "backdrops/backdrops.json"))
	bg_node = Node2D.new()
	bg_node.set_script(load("res://scripts/backdrop.gd"))
	bg_node.main = self
	add_child(bg_node)
	logic = GameLogic.new(C)
	var args := OS.get_cmdline_user_args()
	var i := args.find("--skill")	# (a test in Story or Old School: SKILL_*)
	if i >= 0:
		logic.set_skill(int(args[i + 1]))
	i = args.find("--stage")
	if i >= 0:
		logic.warp(int(args[i + 1]))
	i = args.find("--demo")	# (a test of the title's demo n, 1 on)
	if i >= 0:
		logic.start_demo(int(args[i + 1]) - 1)
	i = args.find("--parity")
	if i >= 0:
		run_parity(args[i + 1])
		get_tree().quit()
		return
	for n in ["kaela_wood", "kaela", "kaela_dual"]:     # wooden sword, Fireblade, both blades
		kaela_sets.append([load_png(SHARED + n + ".png", false), load_png(SHARED + n + ".png", true),
			load_png(SHARED + n + "_climb.png", false), load_png(SHARED + n + "_climb.png", true)])
	climb_info = JSON.parse_string(FileAccess.get_file_as_string(SHARED + "climb.json"))
	kaela_front = JSON.parse_string(FileAccess.get_file_as_string(SHARED + "kaela_front.json"))
	fb_tex = [load_png(SHARED + "fireball.png", false), load_png(SHARED + "fireball.png", true)]
	fx_tex = load_png(SHARED + "combat_fx.png", false)
	fx_info = JSON.parse_string(FileAccess.get_file_as_string(SHARED + "combat_fx.json"))
	font_tex = load_png(SHARED + "font.png", false)
	sheets = JSON.parse_string(FileAccess.get_file_as_string(SHARED + "sheets.json"))
	setup_audio()
	i = args.find("--autotest")
	if i >= 0:
		autotest_dir = args[i + 1]
		script_input = parse_inputs(args[i + 2])
		for t in String(args[i + 3]).split(","):	# "p<tick>": pause there and shoot the pause map
			shots_at[int(t.trim_prefix("p"))] = t.begins_with("p")

func load_png(path: String, flip: bool) -> Texture2D:
	var img := Image.new()
	img.load_png_from_buffer(FileAccess.get_file_as_bytes(path))
	if flip:
		img.flip_x()
	return ImageTexture.create_from_image(img)

## The copper sky: 24-bit colour 0 for lines 0-15, then a new one every 2 lines.
func draw_sky(theme: int, hud: bool) -> void:
	draw_sky_on(self, theme, hud, "")

## `fx_name`: the theme whose lightning may light the sky (the backdrop node knows the flash).
func draw_sky_on(ci: CanvasItem, theme: int, hud: bool, fx_name: String) -> void:
	if skies.is_empty():
		skies = JSON.parse_string(FileAccess.get_file_as_string(SHARED + "skies.json"))
	var st: Array = skies[C.theme_order[theme]]
	ci.draw_rect(Rect2(0, 0, 320, 16), Color.BLACK if hud else rgb24(int(st[0])))
	for k in range(1, st.size()):
		var c := int(st[k])
		if fx_name != "":
			c = bg_node.sky_colour(fx_name, k, c)
		ci.draw_rect(Rect2(0, 14 + 2 * k, 320, 2), rgb24(c))

static func rgb24(c: int) -> Color:
	return Color8((c >> 16) & 255, (c >> 8) & 255, c & 255)

func tex(theme: int, name: String, flip: bool) -> Texture2D:
	if not theme_tex.has(theme):
		theme_tex[theme] = {}
	var d: Dictionary = theme_tex[theme]
	if not d.has(name):
		var path: String = SHARED + "themes/" + C.theme_order[theme] + "/" + name + ".png"
		d[name] = [load_png(path, false), load_png(path, true)]
	return d[name][1 if flip else 0]

static func parse_inputs(path: String) -> Array:
	var out := []
	var f := FileAccess.open(path, FileAccess.READ)
	while not f.eof_reached():
		var line := f.get_line().strip_edges()
		if line == "" or line.begins_with("#"):
			continue
		var parts := line.split(" ", false)
		var m := 0
		for ch in parts[1]:
			m |= {"L": GameLogic.IN_LEFT, "R": GameLogic.IN_RIGHT, "U": GameLogic.IN_UP,
				"D": GameLogic.IN_DOWN, "J": GameLogic.IN_JUMP, "A": GameLogic.IN_ATTACK, "V": GO_VILLAGE, "P": GIVE_POTION,
				"S": SHARPEN}.get(ch, 0)
		out.append([int(parts[0]), m])
	return out

const GO_VILLAGE := 1 << 10        # "V" in a parity script: off to the village first (as fire on the pause map)
const GIVE_POTION := 1 << 11       # "P": a revive potion in her bag
const SHARPEN := 1 << 12           # "S": her blade sharpened once by the trader

func run_parity(path: String) -> void:
	for step in parse_inputs(path):
		if step[1] & GO_VILLAGE:
			logic.go_village()
		if step[1] & GIVE_POTION:
			logic.potion = true
		if step[1] & SHARPEN:
			logic.blade += 1
		for n in step[0]:
			logic.tick(step[1] & ~(GO_VILLAGE | GIVE_POTION | SHARPEN))
			print(logic.state_line())

func scripted_mask() -> int:
	while script_input.size() > 0 and script_input[0][0] <= 0:
		script_input.pop_front()
	if script_input.is_empty():
		return -1
	script_input[0][0] -= 1
	return script_input[0][1] & ~(GO_VILLAGE | GIVE_POTION | SHARPEN)

func _unhandled_input(ev: InputEvent) -> void:
	var hit: bool = (ev is InputEventKey and ev.pressed and not ev.echo and ev.physical_keycode == KEY_P) \
		or (ev is InputEventJoypadButton and ev.pressed and ev.button_index == JOY_BUTTON_START)
	if hit:
		toggle_pause()

func toggle_pause() -> void:
	if logic.mode == GameLogic.MODE_PLAY and not logic.credits and not logic.demo:
		paused = not paused
		pause_fire = read_input() & GameLogic.IN_ATTACK
		if music:
			music.stream_paused = paused

func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_GO_BACK_REQUEST:      # Android back: pause rather than quit
		if logic and logic.mode == GameLogic.MODE_PLAY and not paused:
			toggle_pause()
	elif what == NOTIFICATION_APPLICATION_FOCUS_OUT or what == NOTIFICATION_APPLICATION_PAUSED:
		if logic and logic.mode == GameLogic.MODE_PLAY and not paused and touch:
			toggle_pause()

func read_input() -> int:
	var m := 0
	# keyboard, like the one-button joystick: arrows (up jumps) and Space for the sword
	if Input.is_physical_key_pressed(KEY_LEFT): m |= GameLogic.IN_LEFT
	if Input.is_physical_key_pressed(KEY_RIGHT): m |= GameLogic.IN_RIGHT
	if Input.is_physical_key_pressed(KEY_DOWN): m |= GameLogic.IN_DOWN
	if Input.is_physical_key_pressed(KEY_UP): m |= GameLogic.IN_UP | GameLogic.IN_JUMP
	if Input.is_physical_key_pressed(KEY_SPACE): m |= GameLogic.IN_ATTACK
	for dev in Input.get_connected_joypads():
		var ax := Input.get_joy_axis(dev, JOY_AXIS_LEFT_X)
		var ay := Input.get_joy_axis(dev, JOY_AXIS_LEFT_Y)
		if ax < -0.4 or Input.is_joy_button_pressed(dev, JOY_BUTTON_DPAD_LEFT): m |= GameLogic.IN_LEFT
		if ax > 0.4 or Input.is_joy_button_pressed(dev, JOY_BUTTON_DPAD_RIGHT): m |= GameLogic.IN_RIGHT
		if ay > 0.5 or Input.is_joy_button_pressed(dev, JOY_BUTTON_DPAD_DOWN): m |= GameLogic.IN_DOWN
		if Input.is_joy_button_pressed(dev, JOY_BUTTON_A): m |= GameLogic.IN_JUMP
		if Input.is_joy_button_pressed(dev, JOY_BUTTON_X) or Input.is_joy_button_pressed(dev, JOY_BUTTON_B): m |= GameLogic.IN_ATTACK
	if touch:
		m |= touch.poll()
	return m

func _physics_process(_delta: float) -> void:
	if Input.is_physical_key_pressed(KEY_ESCAPE) and not OS.has_feature("web"):
		get_tree().quit()
	var m := read_input()
	if paused:
		# fire on the pause map: back to the last village, to shop (main.c does the same)
		if (m & GameLogic.IN_ATTACK) and not pause_fire and logic.village() >= 0 and autotest_dir == "":
			logic.go_village()
			logic.prev_input = m
			toggle_pause()
			fade_check()
			update_audio()
		pause_fire = m & GameLogic.IN_ATTACK
		queue_redraw()
		return
	if fade_step():
		queue_redraw()
		return
	if autotest_dir != "":
		m = scripted_mask()
		if m < 0:
			get_tree().quit()
			return
	logic.tick(cut_frame(m))
	fade_check()
	update_audio()
	queue_redraw()
	if shots_at.has(logic.tick_count):
		if shots_at[logic.tick_count]:
			paused = true
			queue_redraw()
		save_shot.call_deferred(logic.tick_count)

func save_shot(t: int) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/godot_%05d.png" % [autotest_dir, t])

# ---------------------------------------------------------------- audio

func setup_audio() -> void:
	audio_info = JSON.parse_string(FileAccess.get_file_as_string(SHARED + "audio.json"))
	for n in audio_info["sfx"]:
		# 8-bit signed mono at 11025 Hz, the same bytes Paula plays
		var w := AudioStreamWAV.new()
		w.format = AudioStreamWAV.FORMAT_8_BITS
		w.mix_rate = 11025
		w.data = FileAccess.get_file_as_bytes(SHARED + "sfx/" + n + ".raw")
		sfx_streams.append(w)
	for i in 4:
		var pl := AudioStreamPlayer.new()
		pl.volume_db = -4.0
		add_child(pl)
		sfx_players.append(pl)
	music = AudioStreamPlayer.new()
	music.volume_db = -8.0
	add_child(music)

func update_audio() -> void:
	if not audio_info.has("stage_music"):
		return                          # parity runs skip audio setup
	var bits := logic.sfx
	var k := 0
	while bits != 0 and k < sfx_streams.size():
		if bits & 1:
			play_sfx(k)
		bits >>= 1
		k += 1
	# the music dies away with her, and is back when she is (mod_hush in mod.c)
	loud = clampf(loud + (-1.0 / 32 if logic.dying() else 1.0 / 16), 0.0, 1.0)
	music.volume_db = -8.0 + linear_to_db(maxf(loud, 0.0001))
	var want := int(audio_info["stage_music"][logic.stage])
	if want >= 0 and want != tune:	# (-1: a mid-level card, the level's tune plays on)
		tune = want
		var path: String = SHARED + "music/" + audio_info["tunes"][want] + ".ogg"
		var st := AudioStreamOggVorbis.load_from_file(path)
		if st:
			st.loop = bool(audio_info["loop"][want])
			st.loop_offset = float(audio_info.get("loop_offset", [])[want]) if want < audio_info.get("loop_offset", []).size() else 0.0
			music.stream = st
			music.play()

func play_sfx(k: int) -> void:
	# a free player, or else the one that started longest ago
	var best: AudioStreamPlayer = sfx_players[0]
	for pl in sfx_players:
		if not pl.playing:
			best = pl
			break
		if pl.get_playback_position() > best.get_playback_position():
			best = pl
	best.stream = sfx_streams[k]
	best.play()

# ---------------------------------------------------------------- drawing

func draw_text_line(x: int, y: int, text: String, col: Color) -> void:
	for k in text.length():
		var c := text.unicode_at(k) - 32
		if c < 0 or c >= 95:
			c = 0
		draw_texture_rect_region(font_tex, Rect2(x + k * 8, y, 8, 13), Rect2(c * 8, 0, 8, 13), col)

# the trader's shop (draw_shop in screens.inc.c)
func draw_shop() -> void:
	var theme: int = C.theme_order.find("card")
	draw_sky(theme, false)
	var names := ["EXTRA LIFE", "REVIVE POTION", "SHARPER BLADE", "LEAVE"]
	var about := ["One more try before the end.", "When you fall, rise again.",
		"Cuts deeper. Stun bosses first.", "Back to the road."]
	var msg := ["", "Thank you, traveller!", "Not enough gold.", "You can't carry more."]
	draw_text_line(120, 36, "THE TRADER", Color.WHITE)
	for k in GameLogic.NUM_SHOP:
		var line: String = (">" if k == logic.shop_cur else " ") + " " + names[k]
		line = line.rpad(22)
		var sold: bool = (k == GameLogic.SHOP_POTION and logic.potion) or (k == GameLogic.SHOP_BLADE and logic.blade >= GameLogic.MAX_BLADE)
		if k != GameLogic.SHOP_LEAVE:
			line += "OWNED" if sold else "%dG" % logic.shop_price(k)
		draw_text_line(48, 70 + k * 16, line, Color.WHITE)
	draw_text_line(48, 146, about[logic.shop_cur], Color.WHITE)
	var m: String = msg[logic.shop_msg]
	draw_text_line((320 - m.length() * 8) >> 1, 170, m, Color.WHITE)
	var g := "GOLD %d   EXTRA LIVES %s" % [logic.gold, "--" if logic.inf_lives else str(logic.lives % 10)]
	draw_text_line((320 - g.length() * 8) >> 1, 200, g, Color.WHITE)
	draw_text_line(52, 228, "UP/DOWN: CHOOSE   FIRE: BUY", Color.WHITE)

# the pause map (draw_pause_map in screens.inc.c): the rooms of this area she has been in, the one she's in, her, the way out
func draw_pause_map() -> void:
	var theme: int = C.theme_order.find("card")
	var pal: Array = C.palettes[theme]
	draw_sky(theme, false)
	var cur: Level = logic.L
	var x0 := 1 << 30
	var y0 := 1 << 30
	var x1 := -(1 << 30)
	var y1 := -(1 << 30)
	for lv in C.levels:
		if lv.area != cur.area:
			continue
		x0 = mini(x0, lv.ox)
		y0 = mini(y0, lv.oy)
		x1 = maxi(x1, lv.ox + lv.w * 16)
		y1 = maxi(y1, lv.oy + lv.h * 16 - HUD_H)
	var sc := maxi(maxi((x1 - x0 + 287) / 288, (y1 - y0 + 167) / 168), 4)
	var ax := 16 + (288 - (x1 - x0) / sc) / 2
	var ay := 40 + (168 - (y1 - y0) / sc) / 2
	draw_text_line(144, 16, "MAP", Color.WHITE)
	for i in C.levels.size():
		var lv: Level = C.levels[i]
		if lv.area != cur.area or not logic.seen.has(i):
			continue
		var here := i == logic.level
		var rx := ax + (lv.ox - x0) / sc
		var ry := ay + (lv.oy - y0) / sc
		var rw := lv.w * 16 / sc
		var rh := (lv.h * 16 - HUD_H) / sc
		draw_rect(Rect2(rx, ry, rw, rh), pal[6 if here else 4])
		draw_rect(Rect2(rx + 1, ry + 1, rw - 2, rh - 2), pal[3 if here else 2])
		if lv.gate:
			var gx := rx + (lv.gate_x + 32) / sc
			var gy := ry + (lv.gate_y - HUD_H + 40) / sc
			draw_rect(Rect2(gx - 2, gy - 3, 5, 6), pal[12 if lv.gate == 2 else 7])
	var kx := ax + (cur.ox + (logic.p.b.x >> 4) + GameLogic.PLAYER_W / 2 - x0) / sc
	var ky := ay + (cur.oy + (logic.p.b.y >> 4) - HUD_H + logic.p.b.h / 2 - y0) / sc
	draw_rect(Rect2(kx - 2, ky - 2, 5, 5), pal[1])
	draw_rect(Rect2(kx - 1, ky - 1, 3, 3), pal[15])
	if logic.village() >= 0:
		draw_text_line(112, 220, "P: CARRY ON", Color.WHITE)
		draw_text_line(36, 236, "FIRE: BACK TO THE VILLAGE", Color.WHITE)
	else:
		draw_text_line(112, 228, "P: CARRY ON", Color.WHITE)

# game over (draw_over in screens.inc.c): what she can do now, the cursor on one
func draw_over() -> void:
	var theme: int = C.theme_order.find("card")
	draw_sky(theme, false)
	var t := ["CONTINUE", "BACK TO THE VILLAGE", "GIVE UP"]
	if logic.skill == GameLogic.SKILL_OLD:
		t[0] += " (%d LEFT)" % logic.continues
	var y := 128
	draw_text_line(124, 100, "GAME OVER", Color.WHITE)
	for k in t.size():
		if not logic.over_has(k):
			continue
		draw_text_line(80, y, ("> " if k == logic.over_cur else "  ") + t[k], Color.WHITE)
		y += 16
	draw_text_line(52, 228, "UP/DOWN: CHOOSE   FIRE: GO", Color.WHITE)

# the start menu (MODE_MENU), in the title's caption: rows of 14 lines from y (draw_menu in screens.inc.c)
func draw_menu(y: int, col: Color) -> void:
	var t: Array = ["START GAME", "CREDITS"] if logic.menu_page == GameLogic.MENU_MAIN else ["STORY MODE", "STANDARD", "OLD SCHOOL"]
	for k in t.size():
		var line: String = ("> " if k == logic.menu_cur else "  ") + t[k]
		draw_text_line(105, y + (4 - t.size()) * 7 + k * 14 + 1, line, Color.BLACK)
		draw_text_line(104, y + (4 - t.size()) * 7 + k * 14, line, col)

func draw_card() -> void:
	var cuts := stage_cuts()
	if not cuts.is_empty():
		draw_cut(cuts)
		return
	var theme: int = C.theme_order.find("card")
	var pal: Array = C.palettes[theme]
	draw_sky(theme, false)
	var lines: Array = C.stages[logic.stage]["lines"]
	var y0 := (256 - lines.size() * 14) >> 1
	for k in lines.size():
		var t: String = lines[k]
		if k == 2 and C.stages[logic.stage]["kind"] == GameLogic.STAGE_END:
			var secs := logic.play_ticks / 50
			t = "TIME %d:%02d   FALLS %d" % [mini(secs / 60, 999), secs % 60, mini(logic.deaths, 999)]
		if k == 3 and logic.mode == GameLogic.MODE_MENU:	# (in place of PRESS FIRE)
			draw_menu(121, pal[15])
			return
		var x := (320 - t.length() * 8) >> 1
		draw_text_line(x + 1, y0 + k * 14 + 1, t, pal[1])
		draw_text_line(x, y0 + k * 14, t, pal[15])

# ---------------------------------------------------------------- cutscene panels
# Mirrors cutscenes.inc.c: a card (or the title) with a "cut" shows its pictures (shared/cuts, from
# tools/assets/cutscenes.py) at rows 20-179 between gold rules, the caption below; it fades in over 8 frames, and FIRE moves
# on to the card's next picture (FIRE then held back until released). Game logic never sees the panels.
const CUT_Y := 20
const CUT_H := 160
const CAP_Y := 190
var cut_tex := {}
var cut_serial := -1
var cut_k := 0
var cut_level := 0
var cut_timer := 0
var cut_swallow := false

func cut_texture(id: String) -> Texture2D:
	if not cut_tex.has(id):
		var path := SHARED + "cuts/" + id + ".png"
		cut_tex[id] = load_png(path, false) if FileAccess.file_exists(path) else null
	return cut_tex[id]

func stage_cuts() -> Array:
	if logic.mode != GameLogic.MODE_CARD and logic.mode != GameLogic.MODE_TITLE and logic.mode != GameLogic.MODE_MENU:
		return []
	var cuts: Array = C.stages[logic.stage].get("cut", [])
	return cuts if cuts.size() > 0 and cut_texture(cuts[0]) != null else []

func cut_frame(input: int) -> int:
	var cuts := stage_cuts()
	if cuts.is_empty():
		return input
	if cut_serial != logic.serial:
		cut_serial = logic.serial
		cut_k = 0; cut_level = 0; cut_timer = 0
	if cut_level < 16:
		cut_level += 2
	cut_timer += 1
	var fire := GameLogic.IN_ATTACK | GameLogic.IN_JUMP
	if cut_swallow:
		if input & fire:
			return input & ~fire
		cut_swallow = false
	if (input & fire) and not (input & GameLogic.IN_DOWN) and cut_k + 1 < cuts.size() and cut_timer > 25:
		cut_k += 1
		cut_level = 0; cut_timer = 0
		cut_swallow = true
		return input & ~fire
	return input

func draw_cut(cuts: Array) -> void:
	draw_rect(Rect2(0, 0, 320, 256), Color.BLACK)
	var f := cut_level / 16.0
	draw_texture(cut_texture(cuts[mini(cut_k, cuts.size() - 1)]), Vector2(0, CUT_Y), Color(f, f, f))
	var dark := Color8(0x40, 0x20, 0x08) * f
	for r in [[CUT_Y - 4, Color8(0xb0, 0x78, 0x20)], [CUT_Y - 3, Color8(0xf8, 0xd0, 0x70)],
			[CUT_Y + CUT_H + 2, Color8(0xf8, 0xd0, 0x70)], [CUT_Y + CUT_H + 3, Color8(0xb0, 0x78, 0x20)]]:
		draw_rect(Rect2(16, r[0], 24, 1), dark)
		draw_rect(Rect2(40, r[0], 240, 1), r[1] * f)
		draw_rect(Rect2(280, r[0], 24, 1), dark)
	if cut_k != 0 and cut_k != cuts.size() - 1:
		return
	if logic.mode == GameLogic.MODE_MENU:
		draw_menu(CAP_Y, Color8(0xf8, 0xec, 0xd0) * f)
		return
	var cap: Array = C.stages[logic.stage].get("caption", [])
	for i in cap.size():
		var t: String = cap[i]
		var x := (320 - t.length() * 8) >> 1
		var y := CAP_Y + (4 - cap.size()) * 7 + i * 14
		draw_text_line(x + 1, y + 1, t, Color.BLACK)
		draw_text_line(x, y, t, Color8(0xf8, 0xec, 0xd0) * f)

# ---------------------------------------------------------------- world map
# Mirrors world_map.inc.c: the picture, the route solid to the stop Kaela left, drawn
# on 1 px a tick after T_MAP_DELAY to the next stop, dotted beyond; the next
# stop's marker pulses (colours 248-250).
const T_MAP_DELAY := 25
const T_MAP_PULSE := 50
enum { MC_TRAIL = 240, MC_PATH_DARK, MC_PATH, MC_OUTLINE, MC_VISITED, MC_VISITED_HI, MC_FUTURE,
	MC_FUTURE_HI, MC_CUR, MC_CUR_HI, MC_HALO }
var map_info: Dictionary
var map_base: PackedByteArray
var map_idx: PackedByteArray
var map_img: Image
var map_tex: ImageTexture
var map_serial := -1
var map_dest := 0
var map_drawn := 0
var map_pal: Array = []

func map_dot(x: int, y: int, c: int) -> void:
	map_idx[y * 320 + x] = c
	map_img.set_pixel(x, y, map_pal[c])

func map_xy(i: int) -> Vector2i:
	var p: Array = map_info["path"][i]
	return Vector2i(int(p[0]), int(p[1]))

func map_draw_marker(s: int) -> void:
	var body := [[MC_OUTLINE, MC_VISITED, MC_VISITED_HI], [MC_OUTLINE, MC_CUR, MC_CUR_HI],
		[MC_OUTLINE, MC_FUTURE, MC_FUTURE_HI]]
	var state := 0 if s < map_dest else (1 if s == map_dest else 2)
	var c := map_xy(int(map_info["stops"][s]))
	var mk: Array = map_info["marker"]
	for j in 9:
		for i in 9:
			var k := int(mk[j][i])
			if k == 4:
				if state == 1:
					map_dot(c.x + i - 4, c.y + j - 4, MC_HALO)
			elif k != 0:
				map_dot(c.x + i - 4, c.y + j - 4, body[state][k - 1])

func map_path_px(i: int, first: int) -> void:
	var c := map_xy(i)
	map_dot(c.x, c.y, MC_PATH_DARK)
	map_dot(c.x - 1, c.y, MC_PATH_DARK)
	map_dot(c.x + 1, c.y, MC_PATH_DARK)
	map_dot(c.x, c.y - 1, MC_PATH_DARK)
	map_dot(c.x, c.y + 1, MC_PATH_DARK)
	map_dot(c.x, c.y, MC_PATH)
	if i > first:
		var b := map_xy(i - 1)
		map_dot(b.x, b.y, MC_PATH)

func map_near_stop(i: int, s: int) -> bool:
	var d := map_xy(i) - map_xy(int(map_info["stops"][s]))
	return d.x >= -6 and d.x <= 6 and d.y >= -6 and d.y <= 6

func show_map(dest: int) -> void:
	if map_info.is_empty():
		map_info = JSON.parse_string(FileAccess.get_file_as_string(SHARED + "map/map.json"))
		var im := Image.new()
		im.load_png_from_buffer(FileAccess.get_file_as_bytes(SHARED + "map/map_idx.png"))
		im.convert(Image.FORMAT_L8)
		map_base = im.get_data()
		for c in map_info["palette"]:
			map_pal.append(rgb24(int(c)))
	map_dest = dest
	map_idx = map_base.duplicate()
	map_img = Image.create(320, 256, false, Image.FORMAT_RGB8)
	for y in 256:
		for x in 320:
			map_img.set_pixel(x, y, map_pal[map_idx[y * 320 + x]])
	var stops: Array = map_info["stops"]
	var n: int = map_info["path"].size()
	map_drawn = int(stops[dest - 1]) if dest > 0 else 0
	if dest > 0:
		for i in map_drawn + 1:
			map_path_px(i, 0)
	for i in range(int(stops[dest]) + 1, n):
		if (i & 3) < 2:
			var c := map_xy(i)
			map_dot(c.x, c.y, MC_TRAIL)
	for s in stops.size():
		map_draw_marker(s)

func draw_map() -> void:
	if map_serial != logic.serial:
		map_serial = logic.serial
		show_map(int(C.stages[logic.stage]["map"]))
	var stops: Array = map_info["stops"]
	var from := int(stops[map_dest - 1]) if map_dest > 0 else 0
	var target := mini(from + logic.mode_timer - T_MAP_DELAY, int(stops[map_dest]))
	while map_drawn < target:
		map_drawn += 1
		map_path_px(map_drawn, from)
		if map_near_stop(map_drawn, map_dest - 1):
			map_draw_marker(map_dest - 1)
		if map_near_stop(map_drawn, map_dest):
			map_draw_marker(map_dest)
	# the pulse: colours 248-250 around the next stop
	var k := logic.mode_timer % T_MAP_PULSE
	var tri := k if k < T_MAP_PULSE / 2 else T_MAP_PULSE - k
	k = tri * 256 / (T_MAP_PULSE / 2)
	var pal: Array = map_info["palette"]
	var to: Array = map_info["pulse_to"]
	var c := map_xy(int(stops[map_dest]))
	for y in range(c.y - 4, c.y + 5):
		for x in range(c.x - 4, c.x + 5):
			var v := map_idx[y * 320 + x]
			if v >= MC_CUR and v <= MC_HALO:
				map_img.set_pixel(x, y, rgb24(Level.mix24(int(pal[v]), int(to[v - MC_CUR]), k)))
	if map_tex == null:
		map_tex = ImageTexture.create_from_image(map_img)
	else:
		map_tex.set_image(map_img)
	draw_texture(map_tex, Vector2.ZERO)

## Transitions (fade_set in transitions.inc.c): the old picture fades to black over FADE_FRAMES frames, the new one fades in
## over as many; the game waits meanwhile. Not to or from the map.
const FADE_FRAMES := 6
## Between rooms (play to play) an iris instead (iris_set in transitions.inc.c): the picture closes on Kaela and opens on her in the
## new room, the border glowing like embers half way.
const IRIS_FRAMES := 10
var trans_iris := false
var iris_cx := 160
var iris_cy := 128
var fade_out := 0
var fade_in := 0
var fade_tex: Texture2D           # the old picture, while it fades out
var shown_serial := -1
var shown_mode := -1
var shown_panel := false          # a story picture was on show (those fade themselves)

func fade_step() -> bool:
	if fade_out > 0:
		fade_out -= 1
		if fade_out == 0:
			fade_tex = null
			shown_serial = logic.serial
			shown_mode = logic.mode
			shown_panel = not stage_cuts().is_empty()
			fade_in = 0 if shown_panel else trans_frames()
		return true
	if fade_in > 0:
		fade_in -= 1
		return fade_in > 0
	return false

## after a tick: a new screen? Then the picture on show (the old one, not yet redrawn) fades out first.
func fade_check() -> void:
	if logic.serial == shown_serial:
		return
	if shown_serial >= 0 and shown_mode != GameLogic.MODE_MAP and logic.mode != GameLogic.MODE_MAP and not shown_panel:
		fade_tex = ImageTexture.create_from_image(get_viewport().get_texture().get_image())
		trans_iris = shown_mode == GameLogic.MODE_PLAY and logic.mode == GameLogic.MODE_PLAY
		fade_out = trans_frames() + 1   # as the Amiga: one frame unchanged, then FADE_FRAMES darker
		return
	shown_serial = logic.serial
	shown_mode = logic.mode
	shown_panel = not stage_cuts().is_empty()

func _draw() -> void:
	if kaela_sets.is_empty():
		return
	if fade_tex:
		draw_texture_rect(fade_tex, Rect2(0, 0, 320, 256), false)
		bg_node.visible = false
	else:
		bg_node.visible = true
		draw_scene()
	var n := trans_frames()
	var k := 256
	if fade_tex:
		k = mini(fade_out, n) * 256 / n
	elif fade_in > 0:
		k = (n - fade_in) * 256 / n
	if k < 256 and trans_iris:
		draw_iris(k)
	elif k < 256:
		draw_rect(Rect2(0, 0, 320, 256), Color(0, 0, 0, 1.0 - k / 256.0))

func trans_frames() -> int:
	return IRIS_FRAMES if trans_iris else FADE_FRAMES

## the glow's colour on screen line y (ember_at in transitions.inc.c)
static func ember_at(y: int) -> int:
	var stop_y := [0, 110, 200, 255]
	var stop_c := [0x000000, 0x380400, 0xa02800, 0xf87818]
	var i := 0
	while i < 2 and y > stop_y[i + 1]:
		i += 1
	return Level.mix24(stop_c[i], stop_c[i + 1], (y - stop_y[i]) * 256 / (stop_y[i + 1] - stop_y[i]))

## k 0 (shut) .. 256 (open): the display window around Kaela, the border in ember colours
func draw_iris(k: int) -> void:
	var e := k * k >> 8
	var g := k * (256 - k) >> 6
	var x0 := iris_cx - iris_cx * e / 256
	var x1 := iris_cx + (320 - iris_cx) * e / 256
	var y0 := iris_cy - iris_cy * e / 256
	var y1 := iris_cy + (256 - iris_cy) * e / 256
	for y in range(0, 256, 2):
		var c := Color.BLACK if y < 16 else Color.hex((Level.mix24(0, ember_at(y), g) << 8) | 0xff)
		for line in [y, y + 1]:
			if line < y0 or line >= y1:
				draw_rect(Rect2(0, line, 320, 1), c)
			else:
				if x0 > 0:
					draw_rect(Rect2(0, line, x0, 1), c)
				if x1 < 320:
					draw_rect(Rect2(x1, line, 320 - x1, 1), c)

func draw_scene() -> void:
	match logic.mode:
		GameLogic.MODE_MAP:
			draw_map()
		GameLogic.MODE_OVER:
			draw_over()
		GameLogic.MODE_SHOP:
			draw_shop()
		GameLogic.MODE_PLAY:
			if paused:
				draw_pause_map()
			else:
				draw_play()
		_:
			draw_card()

## A frame of play, back to front. The sky and the backdrop are behind all of it (bg_node).
func draw_play() -> void:
	var lv: Level = logic.L
	var theme := lv.theme
	var cam := logic.cam_x
	if logic.shake > 0:
		cam = clampi(cam + (2 if (logic.shake & 2) else -2), 0, lv.w * 16 - 320)
	view_cam = cam
	iris_cx = clampi((logic.p.b.x >> 4) - cam + GameLogic.PLAYER_W / 2, 0, 320)
	iris_cy = clampi((logic.p.b.y >> 4) + logic.p.b.h / 2, 16, 256)
	bg_node.queue_redraw()
	draw_tiles(lv, cam)
	draw_gate(lv, cam)
	draw_shrines(lv)
	for i in logic.num_enemies:
		if logic.e[i].visible:
			draw_enemy(theme, i)
	fb_select(cam)
	for i in logic.s.size():
		if logic.s[i].active and not (fb_skip & (1 << i)):
			draw_shot(theme, logic.s[i])
	# particles (Amiga: sprite 4, in front of the level, behind Kaela)
	var tname: String = C.theme_order[theme]
	weather.draw(self, tname, backdrops.get(tname, {}).get("weather"), bg_node.fx, logic.tick_count, cam)
	draw_hud()
	# Kaela (Amiga: hardware sprites, in front of everything, the HUD too)
	draw_fireballs()
	draw_fx(cam)
	draw_kaela(cam)

## the level's tiles on the screen (row 0 is under the HUD)
func draw_tiles(lv: Level, cam: int) -> void:
	var tiles := tex(lv.theme, "playfield", false)
	var tx0 := cam >> 4
	for ty in range(1, lv.h):
		for tx in range(tx0, mini(tx0 + 21, lv.w)):
			var t: int = int(lv.gfx[ty * lv.w + tx]) if lv.gfx.size() > 0 else lv.tiles[ty * lv.w + tx]
			if logic.room[ty * lv.w + tx] == 0 and lv.tiles[ty * lv.w + tx] >= GameLogic.TILE_CRATE:
				continue                                                 # a gate she broke open
			if t == FLAME_TILE:
				t = FLAME_FRAMES[(logic.tick_count >> 2) & 3]       # flames flicker (animate_tiles in playfield.inc.c)
			elif t >= FIRE_GFX0 and t <= FIRE_GFX1 and ((t - FIRE_GFX0) & 3) == 0:
				t += (logic.tick_count >> 2) & 3                    # and so does a wall of fire
			if t == 0:
				continue
			var s := t - 1
			draw_texture_rect_region(tiles, Rect2(tx * 16 - cam, ty * 16, 16, 16),
				Rect2((s % 8) * 16, (s / 8) * 16, 16, 16))

## the door at the way out (draw_gate in playfield.inc.c), under the HUD's rows like the tiles
func draw_gate(lv: Level, cam: int) -> void:
	if lv.gate == 0:
		return
	var gt := tex(lv.theme, "gate_exit" if lv.gate == 1 else "gate_boss", false)
	var gy := maxi(lv.gate_y, 16)
	draw_texture_rect_region(gt, Rect2(lv.gate_x - cam, gy, gt.get_width(), lv.gate_y + gt.get_height() - gy),
		Rect2(0, gy - lv.gate_y, gt.get_width(), lv.gate_y + gt.get_height() - gy))

## the powers' shrines: the Fireblade in its altar, the scroll, the tome, till she takes it (bobs.inc.c bobs_draw)
func draw_shrines(lv: Level) -> void:
	for n in lv.spawns.size() / 3:
		var k: int = lv.spawns[n * 3] - GameLogic.PICKUP_KIND
		if k < 0 or k >= GameLogic.NPC_KIND - GameLogic.PICKUP_KIND:
			continue
		var si := int(sheets["shrine_sheet"][k & 3])
		if si < 0:
			continue
		var shd: Dictionary = sheets["sheets"][si]
		draw_sheet(lv.theme, si, (logic.taken >> (k >> 2)) & 1, false,
			lv.spawns[n * 3 + 1] + GameLogic.SHOT_W / 2 - int(shd["fw"]) / 2,
			lv.spawns[n * 3 + 2] + GameLogic.SHOT_H + 2 - int(shd["oy"]) - int(shd["fh"]))

## an enemy, a villager or the boss (Amiga: blitter objects)
func draw_enemy(theme: int, i: int) -> void:
	var en: GameLogic.Enemy = logic.e[i]
	var bx := en.b.x >> 4
	var by := en.b.y >> 4
	if en.type == GameLogic.ET_BOSS:
		# the golem's armour (bobs.inc.c bobs_draw): his box grows with it, the art stays on his feet; the boulders
		# over him
		draw_sheet(theme, int(sheets["boss_sheet"][en.boss]), en.frame, en.facing < 0, bx + en.parts * 2, by + en.parts * 4)
		for k in en.parts:
			var c: Vector2i = logic.chunk_pos(en, k)
			draw_sheet(theme, int(sheets["rock_chunk_sheet"]), k, en.facing < 0, c.x - 24, c.y - 24)
	elif en.type == GameLogic.ET_NPC:	# a villager: frames who * 2 + breath
		if int(sheets["npc_sheet"][theme]) >= 0:
			draw_sheet(theme, int(sheets["npc_sheet"][theme]), en.boss * 2 + en.frame, en.facing < 0, bx, by)
	elif en.type == GameLogic.ET_WALKER:
		var tab: Array = sheets["walker_b_sheet" if (i & 1) else "walker_a_sheet"]
		draw_sheet(theme, int(tab[theme]), en.frame, en.facing < 0, bx, by)
	else:
		draw_sheet(theme, int(sheets["flyer_sheet"][theme]), en.frame, en.facing < 0, bx, by)

func draw_shot(theme: int, sh: GameLogic.Shot) -> void:
	var x := sh.x >> 4
	var y := sh.y >> 4
	if sh.type == GameLogic.SH_GEM and sh.life < 100 and (sh.life & 4):	# a jewel about to fade blinks
		return
	if sh.type == GameLogic.SH_BLADE or sh.type == GameLogic.SH_SCROLL or sh.type == GameLogic.SH_TOME:
		return	# (drawn in its altar)
	if sh.type == GameLogic.SH_WATER and not sh.hostile:	# her water wave: three curls high and deep (bobs.inc.c)
		var d := -1 if sh.vx < 0 else 1
		draw_sheet(theme, PROJECTILES, sh.type, d < 0, x - d * 12, y)
		draw_sheet(theme, PROJECTILES, sh.type, d < 0, x - d * 5, y - 13)
	var sf := logic.shot_frame(sh)	# a boss's: the big ones
	if sf >= 0:
		sf = int(sheets["shots_frame"][theme * GameLogic.NUM_SF + sf])
	if sf >= 0:
		draw_sheet(theme, int(sheets["shots_sheet"][theme]), sf, sh.vx < 0, x, y)
	else:
		draw_sheet(theme, PROJECTILES, sh.type, sh.vx < 0, x, y)

## Kaela's fireballs (sprites_build in sprites.inc.c): on her second sprite pair, which also shows the front half of her
## frame; up to FB_MAX fireballs that share no line with it or each other (nor touch), the rest as bobs.
const FB_FRAMES := 6
const FB_W := 40
const FB_H := 20
const FB_CORE := 31
const FB_MAX := 2

func fb_select(cam: int) -> void:
	fb_shown = []
	fb_skip = 0
	var taken: Array = []           # [y, h]
	var p := logic.p
	if p.visible:
		var kset := 2 if logic.has_ice else (1 if logic.has_fire else 0)
		var fr: Array = kaela_front[kset][p.frame]
		var climb := p.frame >= KAELA_FRAMES and p.frame <= GameLogic.KF_CLIMB2
		var ay := p.ledge_y - 60 if climb else (p.b.y >> 4) + p.b.h - 64
		var y := ay + int(fr[0])
		var cut := maxi(0, 0x1a - 0x2c - y)      # (the Amiga's sprites start on line $1a: she is cut there)
		if int(fr[1]) > cut and y <= 255:
			taken.append([y + cut, int(fr[1]) - cut])
	for si in logic.s.size():
		if fb_shown.size() >= FB_MAX:
			break
		var sh = logic.s[si]
		if not sh.active or sh.type != GameLogic.SH_FIRE or sh.hostile:
			continue
		var cx: int = (sh.x >> 4) - cam + GameLogic.SHOT_W / 2
		var cy: int = (sh.y >> 4) + GameLogic.SHOT_H / 2
		var d: bool = sh.vx < 0
		var x := cx - (FB_W - 1 - FB_CORE) if d else cx - FB_CORE
		var y := cy - FB_H / 2
		if x <= -64 or x >= 320 or y < 0x19 - 0x2c or y > 255:
			continue
		var fits := true
		for t in taken:
			if y <= int(t[0]) + int(t[1]) and int(t[0]) <= y + FB_H:
				fits = false
		if not fits:
			continue
		taken.append([y, FB_H])
		fb_shown.append([x, y, d, ((logic.tick_count >> 1) + si) % FB_FRAMES])
		fb_skip |= 1 << si

func draw_fireballs() -> void:
	for f in fb_shown:
		var fr: int = f[3]
		var col := (FB_FRAMES - 1 - fr) if f[2] else fr
		draw_texture_rect_region(fb_tex[1 if f[2] else 0], Rect2(f[0], f[1], FB_W, FB_H), Rect2(col * FB_W, 0, FB_W, FB_H))

## The combat effects (game.h Effect): on the Amiga they share her second sprite pair with the fireballs (sprites.inc.c
## sprites_build), where one that finds no room is left out for the frame; here all are drawn.
func draw_fx(cam: int) -> void:
	for i in logic.fx.size():
		var f = logic.fx[i]
		if f.life <= 0:
			continue
		var inf: Array = fx_info[f.type]
		var h := int(inf[2])
		var n := int(inf[1])
		var cell: int = int(inf[0]) + (((logic.tick_count >> 1) + i) % n if f.type == GameLogic.FX_FLAME else int(f.t) * n / (int(f.t) + int(f.life) + 1))
		var x: int = (f.x >> 4) - cam - 16
		var y: int = (f.y >> 4) - h / 2
		if x <= -32 or x >= 320 or y < 0x19 - 0x2c or y + h > 255:
			continue
		draw_texture_rect_region(fx_tex, Rect2(x, y, 32, h), Rect2(cell * 32, 0, 32, h))

func draw_kaela(cam: int) -> void:
	var p := logic.p
	if not p.visible:
		return
	var sheet: Array = kaela_sets[2 if logic.has_ice else (1 if logic.has_fire else 0)]
	if p.frame >= KAELA_FRAMES and p.frame <= GameLogic.KF_CLIMB2:
		# ledge climb: a 64x80 window of the 128x128 cell, ledge corner on the ledge
		var f := p.frame - KAELA_FRAMES
		var top := int(climb_info["tops"][f])
		var h := int(climb_info["h"])
		var y := p.ledge_y - 60 + top
		if p.facing > 0:
			draw_texture_rect_region(sheet[2], Rect2(p.ledge_x - 36 - cam, y, 64, h), Rect2(f * 128, top, 64, h))
		else:
			draw_texture_rect_region(sheet[3], Rect2(p.ledge_x - 91 + 64 - cam, y, 64, h),
				Rect2((4 - f) * 128 + 64, top, 64, h))
		return
	var kx := (p.b.x >> 4) - cam
	var ky := (p.b.y >> 4) + p.b.h - KAELA_CELL_H
	var col := p.frame if p.frame < KAELA_FRAMES else p.frame - 5    # the sheet skips the climb's five
	if p.facing > 0:
		draw_texture_rect_region(sheet[0], Rect2(kx - 23, ky, 128, KAELA_CELL_H), Rect2(col * 128, 0, 128, KAELA_CELL_H))
	else:
		draw_texture_rect_region(sheet[1], Rect2(kx - 87, ky, 128, KAELA_CELL_H),
			Rect2((KAELA_SHEET - 1 - col) * 128, 0, 128, KAELA_CELL_H))

func draw_sheet(theme: int, idx: int, f: int, flip: bool, x: int, y: int) -> void:
	var sh: Dictionary = sheets["sheets"][idx]
	var n := int(sh["n"])
	var fw := int(sh["fw"])
	var fh := int(sh["fh"])
	draw_bob(tex(theme, sh["name"], flip), x + int(sh["ox"]) - view_cam, y + int(sh["oy"]), fw, fh,
		n - 1 - f if flip else f)

func draw_bob(t: Texture2D, x: int, y: int, w: int, h: int, f: int) -> void:
	# bobs never draw into the HUD lines
	if y < HUD_H:
		var cut := HUD_H - y
		if cut >= h:
			return
		draw_texture_rect_region(t, Rect2(x, y + cut, w, h - cut), Rect2(f * w, cut, w, h - cut))
	else:
		draw_texture_rect_region(t, Rect2(x, y, w, h), Rect2(f * w, 0, w, h))

# Mirrors hud.inc.c update_hud: the art (tools/art/hud.py) with the parts not in use blanked, a heart cell per heart,
# the bars filled row by row in the HUD's own colours.
var hud_tex: Texture2D
var hud_info: Dictionary
var hud_cols: Array = []

const BOSS_LINE := 240             # a boss fight: from this line on his name and bar (hud.inc.c), after 2 black lines
var boss_bar := 9999               # px of the boss bar shown: fills up after his name (hud.inc.c boss_bar_px)

## The boss's row, at the foot of the screen (update_boss_row in hud.inc.c): his name, flashing at first as he comes on
## roaring, and his bar, whose frame is the HUD art's with its middle repeated.
func draw_boss_row() -> void:
	if logic.boss < 0 or logic.e[logic.boss].state != GameLogic.ES_ALIVE:
		return
	var bb = logic.e[logic.boss]
	var row: Dictionary = hud_info["boss_row"]
	var bx := int(row["bar"][0])
	var bw := int(row["bar"][1])
	var icon := int(row["icon"])
	var title := true
	var px := 0
	if bb.ai == GameLogic.BA_ROAR and not bb.phase2:
		title = bb.ai_t > GameLogic.T_BOSS_ROAR - GameLogic.T_BOSS_INTRO + 24 or (bb.ai_t & 4)
		boss_bar = 0
	else:
		px = bb.hp * bw / bb.max_hp
		if boss_bar < px:
			px = boss_bar
			boss_bar += 5
	draw_rect(Rect2(0, BOSS_LINE, 320, 16), Color.BLACK)
	var y := BOSS_LINE + 2
	draw_texture_rect_region(hud_tex, Rect2(0, y, 320, 1), Rect2(0, 14, 320, 1))	# the gold rule
	draw_texture_rect_region(hud_tex, Rect2(icon, y + 1, 24, 12), Rect2(200, 2, 24, 12))
	draw_texture_rect_region(hud_tex, Rect2(icon + 24, y + 1, 312 - icon - 24, 12), Rect2(224, 2, 1, 12))
	draw_texture_rect_region(hud_tex, Rect2(312, y + 1, 8, 12), Rect2(312, 2, 8, 12))
	for r in 6:
		draw_rect(Rect2(bx, y + int(hud_info["bar_y"]) - 1 + r, px, 1), hud_cols[int(hud_info["bar_fill"]["boss"][r])])
	if title and bb.boss < C.boss_titles.size():
		draw_text_line(8, y + 1, C.boss_titles[bb.boss], Color.WHITE)

func draw_hud() -> void:
	draw_rect(Rect2(0, 0, 320, HUD_H), Color.BLACK)
	if logic.credits:	# a note on who goes by (update_hud in hud.inc.c)
		var note := logic.credits_note()
		draw_text_line(((320 - note.length() * 8) >> 1) & ~7, 2, note, Color.WHITE)
		return
	if hud_tex == null:
		hud_tex = load_png(SHARED + "hud/hud.png", false)
		hud_info = JSON.parse_string(FileAccess.get_file_as_string(SHARED + "hud/hud.json"))
		for c in hud_info["palette"]:
			hud_cols.append(Color.html(c))
	draw_boss_row()
	if logic.demo_note():	# the game is playing itself (update_hud in hud.inc.c)
		draw_text_line(88, 2, "DEMO - PRESS FIRE", Color.WHITE)
		return
	if logic.dying() and logic.ask:	# the revive potion: use it or keep it (update_hud in hud.inc.c)
		draw_text_line(24, 2, GameLogic.ASK_LINES[logic.ask], Color.WHITE)
		return
	if logic.talk_t > 0:	# a villager's words across the HUD (update_hud in hud.inc.c)
		var words: Array = C.village_talk.get(str(logic.L.area), ["", ""])
		var t: String = words[logic.talk - 1]
		draw_text_line(((320 - t.length() * 8) >> 1) & ~7, 2, t, Color.WHITE)
		return
	draw_texture_rect_region(hud_tex, Rect2(0, 0, 320, HUD_H), Rect2(0, 0, 320, HUD_H))
	for part in ["boss"] if logic.has_fire else ["magic", "boss"]:	# (the boss has a row of his own)
		var r: Array = hud_info[part]["region"]
		draw_rect(Rect2(r[0], 0, r[1] - r[0], 14), Color.BLACK)
	if logic.has_fire and logic.has_ice:	# the magic icon: fire and ice orbs (hud.inc.c hud_ice_icon)
		draw_rect(Rect2(112, 0, 16, 14), Color.BLACK)
		draw_texture_rect_region(hud_tex, Rect2(112, 0, 16, 14), Rect2(112, 16, 16, 14))
	var h: Dictionary = hud_info["hearts"]
	for i in logic.max_hp:
		var w := 5 if logic.half and i == logic.max_hp - 1 else 16	# (the left of a half)
		draw_texture_rect_region(hud_tex, Rect2(int(h["x"]) + i * int(h["pitch"]), 2, w, 12),
			Rect2(0 if i < logic.p.hp else 16, 18, w, 12))      # rows 2-13, as hud.inc.c: the rule stays
	var by := int(hud_info["bar_y"])
	for r in 6:
		if logic.has_fire:
			var b: Array = hud_info["magic"]["bar"]
			draw_rect(Rect2(b[0], by + r, logic.magic * int(b[1]) / GameLogic.T_MAGIC_MAX, 1),
				hud_cols[int(hud_info["bar_fill"]["magic"][r])])
	var lv: Dictionary = hud_info["lives"]	# her gold, and her head for each extra life (hud_lives in hud.inc.c)
	draw_text_line(int(lv["gold"]), 1, "G %d" % logic.gold, Color.WHITE)
	var head := Rect2(32, 18, 8, 12)
	if logic.inf_lives:
		draw_texture_rect_region(hud_tex, Rect2(284, 2, 8, 12), head)
		draw_text_line(296, 1, "--", Color.WHITE)
	else:
		var tight := logic.lives > 6
		var right := int(lv["tight_right" if tight else "right"])
		var pitch := int(lv["tight" if tight else "pitch"])
		for i in range(1, logic.lives + 1):
			draw_texture_rect_region(hud_tex, Rect2(right - i * pitch, 2, 8, 12), head)

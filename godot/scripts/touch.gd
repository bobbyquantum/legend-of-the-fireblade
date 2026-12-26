## On-screen controls for phones and tablets (mobile.tscn). A floating stick on
## the left half of the screen, Sword / Jump / Magic on the right, pause at the
## top. Produces the same input mask as the joystick (GameLogic.IN_*), so the
## game logic is untouched; Magic plays the joystick motion for a special.
class_name TouchPad
extends Control

const IN_LEFT := GameLogic.IN_LEFT
const IN_RIGHT := GameLogic.IN_RIGHT
const IN_UP := GameLogic.IN_UP
const IN_DOWN := GameLogic.IN_DOWN
const IN_JUMP := GameLogic.IN_JUMP
const IN_ATTACK := GameLogic.IN_ATTACK

enum { B_SWORD, B_JUMP, B_MAGIC, B_PAUSE }
const LABELS := ["SWORD", "JUMP", "MAGIC", "II"]

var main: Node                    # main.gd: for logic (facing, mode, has_fire) and pause
var u := 100.0                    # layout unit: about a thumb's width
var stick_home := Vector2.ZERO    # where the stick rests
var stick_r := 100.0
var btn_pos: Array = [Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO]
var btn_r: Array = [1.0, 1.0, 1.0, 1.0]

var stick_touch := -1             # touch index driving the stick
var stick_origin := Vector2.ZERO
var stick_at := Vector2.ZERO
var stick_dirs := 0               # IN_LEFT/RIGHT/UP/DOWN from the stick
var btn_touch := {}               # touch index -> button
var macro: Array = []             # queued masks for a special move, one per tick
var font: Font

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)
	font = ThemeDB.fallback_font
	resized.connect(layout)
	layout()

## `game` is where the 320x256 screen sits; controls go in the margins where they fit.
func layout(game := Rect2()) -> void:
	var w := size.x
	var h := size.y
	if h <= 0:
		return
	u = clampf(minf(h, w * 0.5) * 0.13, 48.0, 260.0)
	stick_r = u * 1.15
	stick_home = Vector2(maxf(u * 2.0, game.position.x * 0.5), h - u * 2.1)
	btn_r = [u * 0.95, u * 0.8, u * 0.68, u * 0.42]
	# Jump low and left, Sword high and right, the way thumbs rest; centred in the margin
	var mx := w - u * 2.0
	if game.size.x > 0:
		mx = clampf(game.end.x + (w - game.end.x) * 0.5, w * 0.5 + u * 2.0, w - u * 2.05)
	btn_pos[B_JUMP] = Vector2(mx - u * 0.75, h - u * 1.1)
	btn_pos[B_SWORD] = Vector2(mx + u * 0.8, h - u * 2.3)
	btn_pos[B_MAGIC] = Vector2(mx - u * 0.55, h - u * 3.7)
	btn_pos[B_PAUSE] = Vector2(w - u * 0.7, u * 0.7)
	queue_redraw()

func magic_ready() -> bool:
	return main != null and main.logic != null and main.logic.has_fire

func _input(ev: InputEvent) -> void:
	if ev is InputEventScreenTouch:
		if ev.pressed:
			touch_down(ev.index, ev.position)
		else:
			touch_up(ev.index)
		get_viewport().set_input_as_handled()
	elif ev is InputEventScreenDrag:
		touch_move(ev.index, ev.position)
		get_viewport().set_input_as_handled()

func nearest_button(at: Vector2, slack: float) -> int:
	var best := -1
	var best_d := INF
	for b in 4:
		if b == B_MAGIC and not magic_ready():
			continue
		var d: float = at.distance_to(btn_pos[b]) / btn_r[b]
		if d < slack and d < best_d:
			best = b
			best_d = d
	return best

func touch_down(i: int, at: Vector2) -> void:
	var b := nearest_button(at, 1.5)
	if main and main.logic and main.logic.demo:	# the game is playing itself: a tap anywhere ends that
		macro = [IN_ATTACK, 0]
		buzz()
		return
	if b == B_PAUSE:
		if main:
			main.toggle_pause()
		buzz()
		return
	if b < 0 and at.x < size.x * 0.5 and stick_touch < 0:
		stick_touch = i
		# near the drawn stick it is a fixed stick; elsewhere it floats from the thumb
		stick_origin = stick_home if at.distance_to(stick_home) < stick_r * 1.3 else at
		stick_at = at
		update_stick()
		return
	if b < 0:
		b = nearest_button(at, 3.0)
	if b < 0 or b == B_PAUSE:
		return
	btn_touch[i] = b
	if b == B_MAGIC:
		start_magic()
	buzz()
	queue_redraw()

func touch_move(i: int, at: Vector2) -> void:
	if i == stick_touch:
		stick_at = at
		update_stick()
	elif btn_touch.has(i):
		# rolling the thumb from Sword to Jump (and back) works
		var b := nearest_button(at, 1.25)
		if b == B_SWORD or b == B_JUMP:
			if b != btn_touch[i]:
				buzz()
			btn_touch[i] = b
			queue_redraw()

func touch_up(i: int) -> void:
	if i == stick_touch:
		stick_touch = -1
		stick_dirs = 0
	btn_touch.erase(i)
	queue_redraw()

func update_stick() -> void:
	var v := stick_at - stick_origin
	if v.length() > stick_r:          # drag the floating origin along behind the thumb
		stick_origin = stick_at - v.normalized() * stick_r
		v = stick_at - stick_origin
	var d := 0
	var l := v.length()
	if l > stick_r * 0.28:
		if v.x < -0.5 * l: d |= IN_LEFT
		if v.x > 0.5 * l: d |= IN_RIGHT
		if v.y < -0.5 * l: d |= IN_UP
		if v.y > 0.5 * l: d |= IN_DOWN
	stick_dirs = d
	queue_redraw()

func held_buttons() -> int:
	var m := 0
	for b in btn_touch.values():
		if b == B_SWORD: m |= IN_ATTACK
		elif b == B_JUMP: m |= IN_JUMP
	return m

## Magic: the fireball motion (down, down-forward, forward + fire), or with the
## stick pushed up, the rising flame strike (forward, down, down-forward + fire).
func start_magic() -> void:
	if not magic_ready():
		return
	var f := IN_RIGHT
	if main.logic.mode == GameLogic.MODE_PLAY and main.logic.p.facing < 0:
		f = IN_LEFT
	if stick_dirs & (IN_LEFT | IN_RIGHT):
		f = stick_dirs & (IN_LEFT | IN_RIGHT)
	if stick_dirs & IN_UP:
		macro = [f, f, IN_DOWN, IN_DOWN, IN_DOWN | f, IN_DOWN | f, IN_DOWN | f | IN_ATTACK, IN_DOWN | f | IN_ATTACK, 0]
	else:
		macro = [IN_DOWN, IN_DOWN, IN_DOWN | f, IN_DOWN | f, IN_DOWN | f | IN_ATTACK, IN_DOWN | f | IN_ATTACK, 0]

## Called once per game tick: this tick's mask.
func poll() -> int:
	var m: int
	if not macro.is_empty():
		m = macro.pop_front()
	else:
		m = stick_dirs | held_buttons()
		if m & IN_UP:
			m |= IN_JUMP              # like the one-button joystick: up is jump
	return m

func buzz() -> void:
	if OS.has_feature("mobile"):
		Input.vibrate_handheld(12)

func _process(_d: float) -> void:
	queue_redraw()

func _draw() -> void:
	var ink := Color(1, 1, 1, 0.22)
	var lit := Color(1.0, 0.62, 0.25, 0.55)
	# stick
	var o := stick_origin if stick_touch >= 0 else stick_home
	draw_circle(o, stick_r, Color(0, 0, 0, 0.18))
	draw_arc(o, stick_r, 0, TAU, 48, ink, maxf(2.0, u * 0.04), true)
	for k in 4:                      # arrow notches
		var a := k * PI * 0.5
		var dirb: int = [IN_RIGHT, IN_DOWN, IN_LEFT, IN_UP][k]
		var c := lit if stick_dirs & dirb else ink
		var tip := o + Vector2.from_angle(a) * stick_r * 0.85
		var side := Vector2.from_angle(a + PI * 0.5) * stick_r * 0.16
		var back := o + Vector2.from_angle(a) * stick_r * 0.62
		draw_colored_polygon(PackedVector2Array([tip, back + side, back - side]), c)
	var knob := o
	if stick_touch >= 0:
		knob = o + (stick_at - o).limit_length(stick_r)
	draw_circle(knob, stick_r * 0.42, Color(1, 1, 1, 0.28 if stick_touch >= 0 else 0.14))
	# buttons
	var held := {}
	for b in btn_touch.values():
		held[b] = true
	for b in 4:
		if b == B_PAUSE and main and main.logic and (main.logic.mode != GameLogic.MODE_PLAY or main.logic.demo):
			continue
		var on := magic_ready() if b == B_MAGIC else true
		var p: Vector2 = btn_pos[b]
		var r: float = btn_r[b]
		var fill := Color(0.9, 0.35, 0.1, 0.5) if held.has(b) else Color(0, 0, 0, 0.22)
		if b == B_MAGIC and on:
			fill = Color(0.9, 0.35, 0.1, 0.5) if not macro.is_empty() else Color(0.5, 0.12, 0.02, 0.3)
		draw_circle(p, r, fill)
		draw_arc(p, r, 0, TAU, 40, ink if on else Color(1, 1, 1, 0.08), maxf(2.0, u * 0.04), true)
		var fs := int(r * (0.62 if b == B_PAUSE else 0.36))
		var t: String = LABELS[b]
		var tw := font.get_string_size(t, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		draw_string(font, p + Vector2(-tw * 0.5, fs * 0.35), t, HORIZONTAL_ALIGNMENT_LEFT, -1, fs,
			Color(1, 1, 1, 0.6 if on else 0.15))

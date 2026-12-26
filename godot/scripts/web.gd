## Web (HTML5) front end: the main scene in the browser (run/main_scene.web).
## Runs the game in a 320x256 SubViewport and shows it on a CRT television
## through shaders/crt.gdshader, filling the browser window at 4:3.
## Keys: C cycles the screen (TV / scanlines / sharp pixels), F fullscreen.
## On a touch screen the phone controls (touch.gd) are added as well.
extends Control

const ASPECT := 4.0 / 3.0         # a PAL television shows 320x256 at 4:3
const MODE_NAMES := ["SHARP PIXELS", "SCANLINES", "CRT TV"]

var view: SubViewport
var screen: ColorRect
var mat: ShaderMaterial
var main: Node
var pad: TouchPad
var mode := 2
var note: Label
var note_t := 0.0

func _ready() -> void:
	get_tree().root.content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	set_anchors_preset(Control.PRESET_FULL_RECT)
	view = SubViewport.new()
	view.size = Vector2i(320, 256)
	view.handle_input_locally = false
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	view.canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_NEAREST
	add_child(view)
	main = load("res://main.tscn").instantiate()
	view.add_child(main)
	screen = ColorRect.new()
	screen.color = Color.BLACK
	screen.mouse_filter = Control.MOUSE_FILTER_IGNORE
	mat = ShaderMaterial.new()
	mat.shader = load("res://shaders/crt.gdshader")
	mat.set_shader_parameter("game", view.get_texture())
	screen.material = mat
	add_child(screen)
	if DisplayServer.is_touchscreen_available():
		pad = TouchPad.new()
		pad.main = main
		add_child(pad)
		main.touch = pad
	note = Label.new()
	note.add_theme_color_override("font_color", Color(1.0, 0.75, 0.35))
	note.add_theme_font_size_override("font_size", 18)
	note.modulate.a = 0.0
	add_child(note)
	get_viewport().size_changed.connect(layout)
	layout()
	set_mode(mode)

func layout() -> void:
	var s := get_viewport_rect().size
	screen.position = Vector2.ZERO
	screen.size = s
	# the tube: as big as fits at 4:3, a thin black bezel all round
	var h := minf(s.y, s.x / ASPECT) * 0.985
	var w := h * ASPECT
	var r := Rect2((s - Vector2(w, h)) * 0.5, Vector2(w, h))
	mat.set_shader_parameter("out_size", s)
	mat.set_shader_parameter("tube", Vector4(r.position.x / s.x, r.position.y / s.y, w / s.x, h / s.y))
	if pad:
		pad.size = s
		pad.layout(r)
	note.position = Vector2(12, 8)

func set_mode(m: int) -> void:
	mode = m
	mat.set_shader_parameter("mode", float(m))

func _process(d: float) -> void:
	if note_t > 0.0:
		note_t -= d
		note.modulate.a = clampf(note_t, 0.0, 1.0)

func _input(ev: InputEvent) -> void:
	if ev is InputEventKey and ev.pressed and not ev.echo:
		if ev.physical_keycode == KEY_C:
			set_mode((mode + 2) % 3)
			note.text = MODE_NAMES[mode]
			note_t = 2.0
			get_viewport().set_input_as_handled()
			return
		if ev.physical_keycode == KEY_F or ev.physical_keycode == KEY_F11:
			var fs := DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED if fs else DisplayServer.WINDOW_MODE_FULLSCREEN)
			get_viewport().set_input_as_handled()
			return
	if not (ev is InputEventScreenTouch or ev is InputEventScreenDrag or ev is InputEventMouse):
		view.push_input(ev)   # keys and pad buttons reach main.gd (P / Start pauses)

## Phone / tablet front end (the main scene on Android and iOS). Shows the
## 320x256 game screen as large as fits (whole-pixel scale when that is nearly
## as big), and puts the touch controls around it.
extends Control

var view: SubViewport
var box: SubViewportContainer
var pad: TouchPad
var main: Node

func _ready() -> void:
	# the desktop build stretches the whole window to 320x256; here the window is the phone
	get_tree().root.content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = Color.BLACK
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(bg)
	box = SubViewportContainer.new()
	box.stretch = false
	box.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(box)
	view = SubViewport.new()
	view.size = Vector2i(320, 256)
	view.handle_input_locally = false
	view.canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_NEAREST
	box.add_child(view)
	main = load("res://main.tscn").instantiate()
	view.add_child(main)
	pad = TouchPad.new()
	pad.main = main
	add_child(pad)
	main.touch = pad
	get_viewport().size_changed.connect(layout)
	layout()

func layout() -> void:
	var s := get_viewport_rect().size
	var fit := minf(s.x / 320.0, s.y / 256.0)
	var k := floorf(fit)
	if k < 1.0 or k * 256.0 < 0.88 * s.y:
		k = fit
	var gs := Vector2(320, 256) * k
	box.position = ((s - gs) * 0.5).floor()
	box.size = Vector2(320, 256)
	box.scale = Vector2(k, k)
	pad.size = s
	pad.layout(Rect2(box.position, gs))

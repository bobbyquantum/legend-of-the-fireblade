## The sky and the region's backdrop, drawn behind Main's playfield (Amiga:
## colour 0 from the copper, and playfield 2). The backdrop is an index
## texture recoloured by a palette shader, so the colour effects the Amiga
## runs on the copper (fx.json, update_fx in backdrop_fx.inc.c) can change it per frame.
extends Node2D

const SHADER := """
shader_type canvas_item;
uniform vec4 pal[256];            // 16 colours per band
uniform int band_y[16];           // each band's first line; 256 past the last
void fragment() {
	int i = int(texture(TEXTURE, UV).r * 255.0 + 0.5);
	if (i <= 15) {                // an index texture; anything else (the sky's plain rects) keeps its colour
		if (i == 0) discard;
		int line = int(UV.y * 256.0);
		int b = 0;
		for (int k = 1; k < 16; k++) {
			if (line >= band_y[k]) b = k;
		}
		COLOR = pal[b * 16 + i];
	} else if (i < 144) {         // the flames' pictures: 16 + band * 16 + index
		COLOR = pal[i - 16];
	}
}
"""

var main
var idx_tex := {}                 # theme name -> index texture
var fx: Dictionary                # fx.json
var mat: ShaderMaterial
var flash := 0                    # 0..256 while lightning lights the sky
var imp := 0                      # 1 impact flash (a kill or boss hit), 2 hurt flash: see impact_flash

func _ready() -> void:
	show_behind_parent = true
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	var sh := Shader.new()
	sh.code = SHADER
	mat = ShaderMaterial.new()
	mat.shader = sh
	material = mat
	fx = JSON.parse_string(FileAccess.get_file_as_string(main.SHARED + "fx.json"))

## while the action freezes: 1 on a kill or a boss hit, 2 when Kaela is hurt (impact_flash in backdrop_fx.inc.c)
static func impact_flash(lg: GameLogic) -> int:
	if lg.hitstop <= 0:
		return 0
	if lg.p.state == GameLogic.PS_DEAD:	# the blow that killed her: the whole freeze
		return 2
	if lg.p.state == GameLogic.PS_HURT and lg.p.invuln == GameLogic.T_INVULN:
		return 2
	return 1 if lg.hitstop >= 3 else 0

## The backdrop's colours at this tick, 16 per band, and the lightning's strength (update_fx in backdrop_fx.inc.c).
## An effect on band b's colour i changes it where the Amiga's copper loads it: from the band that last loaded
## it (the first that differs from the band above) down to the next band that loads it again.
func palette_at(name: String, tick: int) -> Array:
	var t: Dictionary = fx["themes"][name]
	imp = impact_flash(main.logic)
	flash = 0
	var pal: Array = []
	if imp:
		for p in (t["impact"] if imp == 1 else t["hurt"]):
			for c in p:
				pal.append(int(c))
		return pal
	for p in t["bands"]:
		for c in p:
			pal.append(int(c))
	var base: Array = pal.duplicate()
	var nb: int = t["bands"].size()
	var wob: Array = fx["wobble"]
	for f in t["fx"]:
		var i := int(f["index"])
		var b := int(f.get("band", 0))
		var phase := int(f.get("phase", 0))
		var k := 0
		if f["kind"] == "flicker":
			k = int(wob[((tick >> 1) + phase) & 31])
		elif f["kind"] == "pulse":
			var period := int(f["period"])
			var half := period >> 1
			var tt := (tick + phase * 4) % period
			k = (tt if tt < half else period - tt) * 256 / half
		else:
			var tt := tick % int(f["period"])
			var ln := int(f.get("len", 0))
			k = 256 - tt * 256 / (ln + 1) if tt < ln else 0
			if k:
				flash = k
		var c := Level.mix24(int(base[b * 16 + i]), Level.hex24(f["to"]), ((k + 4) >> 3) * 8)   # 33 steps, as update_fx in backdrop_fx.inc.c
		var o := b
		while o > 0 and int(base[o * 16 + i]) == int(base[(o - 1) * 16 + i]):
			o -= 1
		pal[o * 16 + i] = c
		o += 1
		while o < nb and int(base[o * 16 + i]) == int(base[(o - 1) * 16 + i]):
			pal[o * 16 + i] = c
			o += 1
	return pal

## the sky step k's colour: the flashed gradient for the first half of a lightning flash (update_fx in backdrop_fx.inc.c)
func sky_colour(name: String, k: int, c: int) -> int:
	if imp:
		return int(main.skies[name + ("_impact" if imp == 1 else "_hurt")][k])
	if flash > 128:
		return int(main.skies[name + "_flash"][k])
	return c

func index_texture(name: String) -> Texture2D:
	if not idx_tex.has(name):
		var img := Image.new()
		img.load_png_from_buffer(FileAccess.get_file_as_bytes(main.SHARED + "backdrops/" + name + "_idx.png"))
		idx_tex[name] = ImageTexture.create_from_image(img)
	return idx_tex[name]

func _draw() -> void:
	var lg: GameLogic = main.logic
	if lg.mode != GameLogic.MODE_PLAY:
		return                    # cards draw their own sky
	var theme: int = lg.L.theme
	var name: String = main.C.theme_order[theme]
	var has_bd: bool = fx["themes"].has(name) and not fx["themes"][name]["palette"].is_empty()
	var pal := palette_at(name, lg.tick_count) if has_bd else []
	main.draw_sky_on(self, theme, true, name)
	if not has_bd:
		return
	var cols := PackedVector4Array()
	for c in pal:
		cols.append(Vector4(((c >> 16) & 255) / 255.0, ((c >> 8) & 255) / 255.0, (c & 255) / 255.0, 1.0))
	var bands: Array = main.backdrops[name]["bands"]
	while cols.size() < 256:
		cols.append(Vector4(0, 0, 0, 1))
	var ys := PackedInt32Array()
	for b in 16:
		ys.append(int(bands[b][0]) if b < bands.size() else 256)
	mat.set_shader_parameter("pal", cols)
	mat.set_shader_parameter("band_y", ys)
	var tex := index_texture(name)
	# each band from its first line to the next band's, at its own rate (set_scroll in playfield.inc.c)
	var cam: int = main.view_cam
	for b in bands.size():
		var y0 := int(bands[b][0])
		var y1: int = int(bands[b + 1][0]) if b + 1 < bands.size() else 256
		var o: int = ((cam * int(bands[b][1])) >> 4) % 384
		var x := -o
		while x < 320:
			draw_texture_rect_region(tex, Rect2(x, y0, 384, y1 - y0), Rect2(0, y0, 384, y1 - y0))
			x += 384
	# animated flames: each rectangle's current picture over the backdrop (animate_flames in flames.inc.c)
	var fl = main.backdrops[name].get("flames")
	if fl:
		if not idx_tex.has(name + "_flames"):
			var img := Image.new()
			img.load_png_from_buffer(FileAccess.get_file_as_bytes(main.SHARED + "backdrops/" + name + "_flames_idx.png"))
			idx_tex[name + "_flames"] = ImageTexture.create_from_image(img)
		var ftex: Texture2D = idx_tex[name + "_flames"]
		var sy := 0
		var frames := int(fl["frames"])
		for ri in fl["rects"].size():
			var r: Array = fl["rects"][ri]
			var rx := int(r[0]); var ry := int(r[1]); var rw := int(r[2]) * 16; var rh := int(r[3])
			var f: int = ((lg.tick_count + ri) / int(fl["ticks"]) + int(r[4])) % frames
			var rate := 0
			for b in bands:
				if int(b[0]) <= ry:
					rate = int(b[1])
			var o: int = ((cam * rate) >> 4) % 384
			var x := rx - o
			while x < 320:
				if x + rw > 0:
					draw_texture_rect_region(ftex, Rect2(x, ry, rw, rh), Rect2(0, sy + f * rh, rw, rh))
				x += 384
			sy += rh * frames

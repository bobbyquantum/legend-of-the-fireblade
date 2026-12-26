## Ambient particles: the Amiga's hardware sprite 4, in front of the level and
## behind Kaela (update_weather in weather.inc.c does the same arithmetic). They are
## `strips` strips spread evenly over lines 16-255, each a 64 px wide pattern
## of h lines; even strips use pattern 0, odd strips pattern 1.
class_name Weather
extends RefCounted

var tex_cache := {}               # "theme/pattern" -> texture

func pattern_tex(name: String, k: int, w: Dictionary) -> Texture2D:
	var key := "%s/%d" % [name, k]
	if not tex_cache.has(key):
		var rows: Array = w["rows"][k]
		var img := Image.create(64, rows.size(), false, Image.FORMAT_RGBA8)
		var cols: Array = w["cols"]
		for y in rows.size():
			var r: String = rows[y]
			for x in 64:
				var v := int(r[x])
				if v:
					var c := Level.hex24(cols[v - 1])
					img.set_pixel(x, y, Color8((c >> 16) & 255, (c >> 8) & 255, c & 255))
		tex_cache[key] = ImageTexture.create_from_image(img)
	return tex_cache[key]

static func posmod_i(a: int, m: int) -> int:
	return ((a % m) + m) % m

## draw this tick's particles for the region `name` (backdrops.json "weather"); fx: fx.json
func draw(ci: CanvasItem, name: String, w, fx: Dictionary, tick: int, cam: int) -> void:
	if w == null:
		return
	var hash: Array = fx["weather_hash"]
	var sway: Array = fx["weather_sway"]
	var n := int(w["strips"])
	var gap := 240 / n
	var yoff := tick * int(w["vy"]) / 16
	var drift := tick * int(w["vx"]) / 16 - cam * int(w["rate"]) / 16
	for s in n:
		var pos := s * gap + yoff
		var wr := posmod_i(pos, 240)
		var lap := (pos - wr) / 240
		var sw := int(sway[((tick >> 1) + s * 7) & 31]) * int(w["sway"]) / 16
		var x := posmod_i(int(hash[(s * 5 + lap * 3) & 63]) + drift + sw, 384) - 64
		ci.draw_texture(pattern_tex(name, s & 1, w), Vector2(x, 16 + wr))

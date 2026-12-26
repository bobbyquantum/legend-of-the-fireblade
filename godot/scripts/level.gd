## Loads levels/rooms/*.tmj and levels/campaign.json into the same shapes as the
## Amiga Level / Stage tables (tools/assets/build_assets.py makes those for C).
class_name Level
extends RefCounted

const COLL_NONE := 0
const COLL_SOLID := 1
const COLL_ONEWAY := 2

var w := 0
var h := 0
var tiles := PackedByteArray()   # w*h tile numbers (Tiled GIDs), 0 = empty
var coll := PackedByteArray()    # per tile number: COLL_*
var player_x := 0
var player_y := 0
var spawns: Array[int] = []      # triples: kind (0 walker, 1 flyer, 10+boss), x, y
var exit_x := 0
var theme := 0
var gfx: Array = []              # w*h: each cell's look, its tile sheet position + 1 (tools/assets/build_assets.py)
var area := 0                    # rooms of one area connect (tools/levels/rooms.py): world px of local (0, HUD)
var ox := 0
var oy := 0
var open := 0                    # 1: the left edge leads on, 2: the right edge
var gates: Array[int] = []       # triples: tile x, y, gate id
var gate := 0                    # the door drawn at the way out: 0 none, 1 exit, 2 boss gate (tools/art/gates.py)
var gate_x := 0                  # px, its top-left
var gate_y := 0

static func load_tmj(path: String, theme_order: Array, bosses: Array) -> Level:
	var lv := Level.new()
	var m: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
	lv.coll.resize(256)
	var ts: Dictionary = m["tilesets"][0]
	for t in ts.get("tiles", []):
		for p in t.get("properties", []):
			if p["name"] == "collision":
				lv.coll[int(t["id"]) + int(ts["firstgid"])] = {"solid": COLL_SOLID, "oneway": COLL_ONEWAY}.get(p["value"], COLL_NONE)
	for layer in m["layers"]:
		if layer["type"] == "tilelayer":
			lv.w = int(layer["width"])
			lv.h = int(layer["height"])
			for v in layer["data"]:
				lv.tiles.append(int(v))
		elif layer["type"] == "objectgroup":
			for o in layer["objects"]:
				var t: String = o["type"]
				if t == "player":
					lv.player_x = int(o["x"])
					lv.player_y = int(o["y"])
				elif t == "walker":
					lv.spawns.append_array([0, int(o["x"]), int(o["y"])])
				elif t == "flyer":
					lv.spawns.append_array([1, int(o["x"]), int(o["y"])])
				elif t.begins_with("boss_"):
					lv.spawns.append_array([10 + bosses.find(t.substr(5)), int(o["x"]), int(o["y"])])
				elif t == "pickup":
					var op := {}
					for q in o.get("properties", []):
						op[q["name"]] = int(q["value"])
					lv.spawns.append_array([GameLogic.PICKUP_KIND + op["kind"] + 4 * op["id"], int(o["x"]), int(o["y"])])
				elif t == "npc":
					var nq := {}
					for q in o.get("properties", []):
						nq[q["name"]] = int(q["value"])
					lv.spawns.append_array([GameLogic.NPC_KIND + nq["who"], int(o["x"]), int(o["y"])])
	for p in m.get("properties", []):
		if p["name"] == "exit_x":
			lv.exit_x = int(p["value"])
		elif p["name"] == "gate":
			lv.gate = int(p["value"])
		elif p["name"] == "gate_x":
			lv.gate_x = int(p["value"])
		elif p["name"] == "gate_y":
			lv.gate_y = int(p["value"])
		elif p["name"] == "theme":
			lv.theme = theme_order.find(p["value"])
		elif p["name"] in ["area", "ox", "oy", "open"]:
			lv.set(p["name"], int(p["value"]))
		elif p["name"] == "gates":
			for g in String(p["value"]).split(";", false):
				for v in g.split(","):
					lv.gates.append(int(v))
	return lv

## '#rgb' or '#rrggbb' as 0xRRGGBB
static func hex24(s: String) -> int:
	var h := s.trim_prefix("#")
	if h.length() == 3:
		return ("%s%s%s%s%s%s" % [h[0], h[0], h[1], h[1], h[2], h[2]]).hex_to_int()
	return h.hex_to_int()

## the colour k / 256 of the way from a to b (0xRRGGBB)
static func mix24(a: int, b: int, k: int) -> int:
	var out := 0
	for sh: int in [16, 8, 0]:
		var ca := (a >> sh) & 255
		var cb := (b >> sh) & 255
		out |= ((ca * (256 - k) + cb * k + 128) >> 8) << sh
	return out

## "#a74" (Amiga 12-bit) -> Color, each nibble doubled like the hardware does
static func amiga_color(s: String) -> Color:
	s = s.trim_prefix("#")
	if s.length() == 6:
		return Color8(s.substr(0, 2).hex_to_int(), s.substr(2, 2).hex_to_int(), s.substr(4, 2).hex_to_int())
	return Color8(s.substr(0, 1).hex_to_int() * 17, s.substr(1, 1).hex_to_int() * 17, s.substr(2, 1).hex_to_int() * 17)


## The whole campaign: levels, stages, themes.
class Campaign:
	var levels: Array[Level] = []
	var stages: Array = []          # [{kind, level, reward, lines, picture, map, cut, caption}]
	var theme_order: Array = []
	var palettes: Array = []        # per theme: Array[Color] x16
	var skies: Array = []           # per theme: Array[Color] x16
	var pickup_card: Array = [-1, -1, -1, -1]	# per PU_*: the stage of the card shown the moment she takes it
	var boss_titles: Array = []     # per boss (B_*): the name the HUD shows as he comes on
	var credits: Array = []         # the credits' rooms (tools/levels/credits.py): level, stop, cue, end, notes, moves
	var demos: Array = []           # what the title plays when left alone: stage, moves (levels/demos.json)
	var village_talk: Dictionary = {}  # area (as a string): [the old villager's words, the young one's]

	static func load_dir(dir: String) -> Campaign:
		var c := Campaign.new()
		var j: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(dir + "campaign.json"))
		c.theme_order = j["theme_order"]
		for name in c.theme_order:
			var pal: Array[Color] = []
			var sky: Array[Color] = []
			for s in j["themes"][name]["palette"]:
				pal.append(Level.amiga_color(s))
			for s in j["themes"][name]["sky"]:
				sky.append(Level.amiga_color(s))
			c.palettes.append(pal)
			c.skies.append(sky)
		var gfx: Dictionary = {}
		if FileAccess.file_exists(dir + "gfxmaps.json"):
			gfx = JSON.parse_string(FileAccess.get_file_as_string(dir + "gfxmaps.json"))
		for n in j["levels"]:
			var lv := Level.load_tmj(dir + n, c.theme_order, j["bosses"])
			lv.gfx = gfx.get(n, [])
			c.levels.append(lv)
		c.boss_titles = j.get("boss_titles", [])
		c.credits = j.get("credits", [])
		c.demos = j.get("demos", [])
		c.village_talk = j.get("village_talk", {})
		var kinds := {"title": 0, "card": 1, "level": 2, "end": 3, "credits": 4}
		var rewards := {"heal": 1, "maxhp": 2, "fire": 4, "ice": 8, "inline": 16}
		for s in j["stages"]:
			var r := 0
			for x in s.get("reward", []):
				r |= rewards[x]
			c.stages.append({"kind": kinds[s["kind"]], "level": int(s.get("level", 0)), "reward": r,
				"lines": s.get("lines", []), "map": int(s.get("map", -1)),
				"cut": s.get("cut", []), "caption": s.get("caption", [])})
			if s.has("pickup"):
				c.pickup_card[["heart", "blade", "dash", "spin"].find(s["pickup"])] = c.stages.size() - 1
		return c

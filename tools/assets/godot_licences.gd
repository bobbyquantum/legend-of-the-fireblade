# Writes the engine's licence and every third-party notice the engine carries, for the web and Android builds, which have
# the engine inside them:
#   godot --headless --path godot -s "$PWD/tools/assets/godot_licences.gd" -- shared/licences.txt
# Run it again when the engine version changes. Everything in godot/shared/ goes into the exports.
extends SceneTree


func _init() -> void:
	var out := PackedStringArray()
	out.append("LEGEND OF THE FIREBLADE: THIRD-PARTY LICENCES\n")
	out.append("This build uses Godot Engine %s (https://godotengine.org), available under the following license:\n"
			% Engine.get_version_info()["string"])
	out.append(Engine.get_license_text().strip_edges())
	out.append("\n\nGodot Engine contains these components:\n")
	for c in Engine.get_copyright_info():
		out.append("- " + c["name"])
		for part in c["parts"]:
			for who in part["copyright"]:
				out.append("    Copyright (c) " + who)
			out.append("    License: " + part["license"])
	out.append("\n\nThe licences named above:\n")
	var texts := Engine.get_license_info()
	for n in texts:
		out.append("-------- %s --------\n" % n)
		out.append(texts[n].strip_edges() + "\n")
	var path: String = OS.get_cmdline_user_args()[0]
	var f := FileAccess.open(path if path.is_absolute_path() else "res://" + path, FileAccess.WRITE)
	f.store_string("\n".join(out) + "\n")
	f.close()
	quit()

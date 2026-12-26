// CRT television look for the web build (web.tscn): the 320x256 game screen on
// a curved PAL tube, after the CRT filters Amiberry / WinUAE users play with.
// Per output pixel: barrel warp, a gaussian beam per scanline (bright lines
// bloom wider, like a real beam), aperture grille, glow, colour fringing,
// vignette and rounded tube corners. Colours are filtered in linear light.
shader_type canvas_item;

uniform sampler2D game : filter_nearest, repeat_disable;  // the game's SubViewport
uniform vec2 out_size = vec2(1280.0, 1024.0);  // this rect in screen pixels
uniform vec4 tube = vec4(0.0, 0.0, 1.0, 1.0);  // the picture inside this rect (uv x, y, w, h)
uniform float mode = 2.0;                     // 0 plain sharp pixels, 1 scanlines, 2 full TV
uniform float warp_x = 0.018;
uniform float warp_y = 0.026;
uniform float hard_scan = -10.0;               // beam sharpness, across lines
uniform float hard_pix = -4.0;                // beam sharpness, along a line
uniform float mask_dark = 0.62;
uniform float mask_light = 1.32;
uniform float glow = 0.12;
uniform float fringe = 0.32;                  // R and B beams offset, in source pixels
uniform float brightness = 1.22;

const vec2 SRC = vec2(320.0, 256.0);

vec3 fetch(vec2 p) {
	ivec2 i = ivec2(floor(p));
	if (i.x < 0 || i.y < 0 || i.x >= 320 || i.y >= 256) return vec3(0.0);
	vec3 c = texelFetch(game, i, 0).rgb;
	return c * c;   // ~gamma 2: cheap linearise
}

// one scanline row, four taps along it; R and B weighted around shifted centres
vec3 row(vec2 pos, float dy) {
	vec2 base = floor(pos) + vec2(-1.0, dy);
	float fx = pos.x - (floor(pos.x) + 0.5);
	vec3 sum = vec3(0.0);
	vec3 wsum = vec3(0.0);
	for (int k = 0; k < 4; k++) {
		vec3 c = fetch(base + vec2(float(k), 0.0));
		vec3 d = vec3(float(k) - 1.0) - vec3(fx + fringe, fx, fx - fringe);
		vec3 w = exp2(hard_pix * d * d);
		sum += c * w;
		wsum += w;
	}
	return sum / wsum;
}

vec3 tv(vec2 pos) {
	float fy = pos.y - (floor(pos.y) + 0.5);
	vec3 col = vec3(0.0);
	for (int k = -1; k <= 1; k++) {
		vec3 c = row(pos, float(k));
		float d = float(k) - fy;
		// brighter lines spread wider (the beam blooms), dark ones stay thin
		vec3 h = hard_scan * (1.0 - 0.35 * sqrt(c));
		col += c * exp2(h * d * d);
	}
	return col;
}

vec3 bloom(vec2 pos) {
	vec3 s = vec3(0.0);
	for (int j = -2; j <= 2; j++)
		for (int i = -2; i <= 2; i++) {
			float w = exp2(-0.35 * float(i * i + j * j));
			s += fetch(pos + vec2(float(i) * 1.5, float(j) * 1.5)) * w;
		}
	return s / 9.6;
}

vec3 grille(vec2 frag) {
	float t = mod(frag.x, 3.0);
	vec3 m = vec3(mask_dark);
	if (t < 1.0) m.r = mask_light;
	else if (t < 2.0) m.g = mask_light;
	else m.b = mask_light;
	return m;
}

void fragment() {
	vec2 uv = (UV - tube.xy) / tube.zw;              // 0..1 over the picture
	if (mode < 0.5) {
		COLOR = vec4(texture(game, uv).rgb, 1.0);
		if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) COLOR = vec4(0.0, 0.0, 0.0, 1.0);
	} else {
		vec2 px = out_size * tube.zw / SRC;          // screen pixels per source pixel
		float curve = mode > 1.5 ? 1.0 : 0.0;
		vec2 c = uv * 2.0 - 1.0;
		c *= 1.0 + curve * vec2(warp_x, warp_y) * (c.yx * c.yx) * 2.0;
		vec2 w = c * 0.5 + 0.5;
		vec2 pos = w * SRC;
		vec3 col = tv(pos);
		// scanlines need about three screen pixels per line to read; soften below that
		float lines = clamp((px.y - 1.6) / 1.6, 0.0, 1.0);
		if (lines < 1.0) {
			vec3 sharp = fetch(pos);
			col = mix(sharp, col * 1.25, lines);
		}
		if (mode > 1.5) {
			col += bloom(pos) * glow;
			float m = clamp((px.x - 2.0) / 1.5, 0.0, 1.0);
			col *= mix(vec3(1.0), grille(FRAGCOORD.xy), m);
			col *= brightness;
			// tube edge: vignette and rounded corners
			vec2 e = abs(c);
			float vig = (1.0 - 0.28 * dot(c * c, vec2(0.55, 0.75)));
			col *= vig;
			vec2 cr = max(e - vec2(1.0 - 0.06), vec2(0.0)) / 0.06;
			float corner = 1.0 - smoothstep(0.80, 1.0, length(cr));
			col *= corner;
			// faint glass glare top left
			col += vec3(0.010, 0.010, 0.012) * smoothstep(0.9, 0.0, length(c - vec2(-0.55, -0.6)));
		} else {
			col *= 1.08;
		}
		if (any(greaterThan(abs(c), vec2(1.0)))) col = vec3(0.0);
		COLOR = vec4(sqrt(max(col, vec3(0.0))), 1.0);
	}
}

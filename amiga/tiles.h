/* The tiles that move, as numbers in a level's gfx map (sheet position + 1): both Amigas' (tools/assets/tiles.py) */
#ifndef TILES_H
#define TILES_H

#define FLAME_TILE 15                       /* a flame: tiles 15, 49, 50 and 51 in turn */
static const unsigned char flame_frames[4] = { FLAME_TILE, 49, 50, 51 };
#define GATE_GFX   129                      /* the painted gates (tools/assets/tiles.py GATE_KIT) */
#define GATE_GFX_N 40
/* the wall of fire's tiles (tools/art/scenery/gate_kit.py): frame 0 of a top, middle or foot tile, and the frames after
 * it in the sheet */
#define FIRE_GFX0  (GATE_GFX + 12)
#define FIRE_GFX1  (GATE_GFX + 32)
#define IS_FIRE_GFX(t) ((t) >= FIRE_GFX0 && (t) <= FIRE_GFX1 && !(((t) - FIRE_GFX0) & 3))

#endif

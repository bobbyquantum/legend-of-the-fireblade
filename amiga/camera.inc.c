/* The camera plus screen shake */

static int shake_cam(void)
{
    int c = game.cam_x;
    if (game.shake > 0) {
        int max_cam = game_levels[game.level].w * TILE - SCREEN_W;
        c += (game.shake & 2) ? 2 : -2;
        if (c < 0) c = 0;
        if (c > max_cam) c = max_cam;
    }
    return c;
}

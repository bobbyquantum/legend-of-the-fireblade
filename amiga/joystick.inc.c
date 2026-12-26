/* The joystick in port 2, as the game's IN_* */

static int read_input(void)
{
    u16 j = CUSTOM_W(JOY1DAT);
    u16 pot = CUSTOM_W(POTGOR);
    int in = 0;
    if (j & 2) in |= IN_RIGHT;
    if (j & 0x200) in |= IN_LEFT;
    if (((j >> 1) ^ j) & 1) in |= IN_DOWN;
    if (((j >> 9) ^ (j >> 8)) & 1) in |= IN_UP | IN_JUMP;
    if (!(CIAA_PRA & 0x80)) in |= IN_ATTACK;
    if (!(pot & 0x4000)) in |= IN_JUMP;     /* 2nd button, port 2 pin 9 */
    CUSTOM_W(POTGO) = 0xff00;
    return in;
}

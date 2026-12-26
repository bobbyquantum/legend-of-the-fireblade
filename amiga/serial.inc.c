/* The serial port, at 115200 baud: what a test build has to say */

static void ser_open(void) { CUSTOM_W(SERPER) = 30; }

static void ser_putc(int c)
{
    while (!(CUSTOM_W(SERDATR) & 0x2000)) {}    /* the last one has gone */
    CUSTOM_W(SERDAT) = 0x100 | c;           /* one stop bit */
}

static void ser_num(u32 n)
{
    char b[12];
    int i = 0;
    do { b[i++] = '0' + n % 10; n /= 10; } while (n);
    while (i) ser_putc(b[--i]);
    ser_putc(' ');
}

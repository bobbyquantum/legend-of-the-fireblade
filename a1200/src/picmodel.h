/* The picture packer's model, shared by the decoder (pic.c) and the encoder (tools/assets/picenc.c): both must
 * walk through the same contexts in the same order. */
#ifndef PICMODEL_H
#define PICMODEL_H

#define PM_POS 28                           /* classes of a coefficient's place in the zigzag */
#define PM_CTX 8                            /* how busy it is around it (pic_ctx_of) */
#define PM_FINE(step) ((step) >> 1)          /* the coefficients' steps in the blocks where that shows, not the mean's */
#define PM_LEFT 4                           /* how many of the block's coefficients are still to come, for the places left (3 used) */

typedef struct {
    unsigned short nz[3][PM_POS][PM_CTX][PM_LEFT];  /* is this one zero? */
    unsigned short one[3][16][PM_CTX];              /* is it more than 1? */
    unsigned short more[3][PM_CTX][16];             /* and more than 2, 3 .. */
    unsigned short dc[2][8][16];                    /* the block's mean: changed? more than 1? .. */
    unsigned short count[2][8][64];                 /* how many aren't zero (a binary tree of 6 bits) */
    unsigned short fine[4];                         /* is the block one with finer steps? Given those left and above (0-2) */
    unsigned short pal_y[16], pal_cb[64], pal_cr[8][64];    /* the palette: steps up in Y, Cb, and Cr given Cb */
} PicModel;


static const unsigned char pic_zigzag[64] = {
    0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63 };
/* a place in the zigzag -> its class, and its band for the sizes */
static const unsigned char pic_pos_class[64] = {
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 20, 20, 20, 20, 20, 21, 21, 21, 21, 21, 21,
    22, 22, 22, 22, 22, 22, 23, 23, 23, 23, 23, 23, 24, 24, 24, 24, 24, 24, 25, 25, 25, 25, 25, 25, 26, 26, 26, 26, 26, 26, 27, 27 };
static const unsigned char pic_band[64] = {
    0, 0, 0, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 5, 5, 6, 6, 6, 6,
    6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7 };
/* activity (weighted sizes around a coefficient) -> context */
static const unsigned char pic_ctx_of[128] = {
    0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 5, 5, 6, 6, 6, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7 };
/* mean number of coefficients in the blocks above and left -> context */
static const unsigned char pic_act_of[64] = {
    0, 1, 1, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6, 6, 6, 6,
    6, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7 };
#endif

"""The ordered dither the pictures share."""
import numpy as np

ORDER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])       # Bayer's 4x4
BAYER = ORDER / 16 - 0.47                                                           # what to add to a pixel, x the strength

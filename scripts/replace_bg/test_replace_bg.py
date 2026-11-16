import unittest
import numpy as np
from PIL import Image
from replace_bg import composite, cover_fit


class T(unittest.TestCase):
    def test_composite(self):
        fgr = np.ones((2, 2, 3), np.float32)          # white person
        bg = np.zeros((2, 2, 3), np.float32)          # black background
        pha = np.array([[[1.0], [0.0]], [[0.5], [0.0]]], np.float32)
        out = composite(fgr, pha, bg)
        self.assertEqual(out.dtype, np.uint8)
        self.assertEqual(out[0, 0, 0], 255)
        self.assertEqual(out[0, 1, 0], 0)
        self.assertEqual(out[1, 0, 0], 128)

    def test_cover_fit_exact_size(self):
        img = Image.new("RGB", (1584, 2816), (10, 20, 30))
        for w, h in ((720, 1280), (1920, 1080), (1080, 1920)):
            self.assertEqual(cover_fit(img, w, h).shape, (h, w, 3))


if __name__ == "__main__":
    unittest.main()

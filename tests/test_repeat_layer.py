"""Repeated layers remain periodic across animation frames."""

import unittest

from pixelai.canvas import Canvas
from pixelai.runner import _execute_ops


class RepeatLayerTest(unittest.TestCase):
    def test_scroll_wraps_negative_offsets_and_preserves_transparency(self):
        source = Canvas(2, 1)
        source.set_pixel(0, 0, (255, 0, 0, 255))
        canvas = Canvas(5, 2)
        _execute_ops(canvas, [{"op": "repeat_layer", "def": "tile", "x": -1}], {}, {"tile": source})
        self.assertEqual(canvas.get_pixel(1, 1), (255, 0, 0, 255))
        self.assertEqual(canvas.get_pixel(0, 1)[3], 0)

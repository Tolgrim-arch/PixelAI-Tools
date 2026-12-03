from __future__ import annotations

import unittest

from pixelai.part_balance import balance_parts, clean_part_masks, part_areas


def _disk_mask(w: int, h: int, cx: float, cy: float, r: float) -> list[list[int]]:
    r2 = r * r
    return [
        [1 if (x - cx) ** 2 + (y - cy) ** 2 <= r2 else 0 for x in range(w)]
        for y in range(h)
    ]


class TestPartBalance(unittest.TestCase):
    def test_part_areas_respects_back_to_front_occlusion(self) -> None:
        m0 = _disk_mask(20, 20, 10, 10, 5.0)
        m1 = _disk_mask(20, 20, 12, 10, 5.0)  # overlaps right side of m0
        areas = part_areas([m0, m1])
        self.assertEqual(len(areas), 2)
        # m1 is drawn on top so it keeps its full disk area, while m0 loses occluded pixels
        self.assertGreater(areas[1], areas[0])
        self.assertGreater(areas[0], 0)

    def test_balance_parts_equalizes_overlapping_visible_areas(self) -> None:
        def make(scales: list[float]) -> list[list[list[int]]]:
            return [
                _disk_mask(48, 48, 20, 24, 9.0 * scales[0]),
                _disk_mask(48, 48, 26, 24, 9.0 * scales[1]),
            ]

        before = part_areas(make([1.0, 1.0]))
        before_diff = abs(before[0] - before[1])

        res = balance_parts(make, 2, iters=12)
        after = res["areas"]
        after_diff = abs(after[0] - after[1])

        # Back disk should grow relative to front disk so visible areas converge
        self.assertGreater(res["scales"][0], res["scales"][1])
        self.assertLess(after_diff, before_diff * 0.25)

    def test_clean_part_masks_removes_isolated_bump(self) -> None:
        m = [[0] * 8 for _ in range(8)]
        for y in range(2, 6):
            for x in range(2, 6):
                m[y][x] = 1
        m[1][3] = 1  # 1px bump on top edge
        cleaned = clean_part_masks([m])
        self.assertEqual(cleaned[0][1][3], 0)


if __name__ == "__main__":
    unittest.main()

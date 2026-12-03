"""Tests for `--ruler`, `--cleanup`, and `--smooth-edge` in `pixelai rig`."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from pixelai.canvas import Canvas
from pixelai.cli import main as cli_main
from pixelai.exporter import export_png


class TestRigCliEnhancements(unittest.TestCase):
    def test_rig_owner_map_ruler_and_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sprite_path = root / "char.png"
            rig_path = root / "rig.json"
            omap_path = root / "owner_ruler.png"
            out_path = root / "posed.png"

            c = Canvas(24, 24)
            for y in range(6, 18):
                for x in range(8, 16):
                    c.set_pixel(x, y, (180, 110, 70, 255))
            export_png(c, sprite_path)

            rig_spec = {
                "bones": [
                    {"name": "body", "x": 12, "y": 16, "ex": 12, "ey": 8, "w": 6}
                ],
                "pose": {"body": 0.2},
            }
            rig_path.write_text(json.dumps(rig_spec), encoding="utf-8")

            rc = cli_main([
                "rig", str(sprite_path),
                "--rig", str(rig_path),
                "--owner-map", str(omap_path),
                "--ruler", "--ruler-step", "4",
                "--cleanup", "--smooth-edge",
                "-o", str(out_path),
                "--scale", "2",
            ])
            self.assertEqual(rc, 0)
            self.assertTrue(omap_path.exists())
            self.assertTrue(out_path.exists())


if __name__ == "__main__":
    unittest.main()

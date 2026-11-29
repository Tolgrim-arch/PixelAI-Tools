from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pixelai.bone_rig import BoneRig
from pixelai.canvas import Canvas
from pixelai import exporter


class TestRigCli(unittest.TestCase):
    def test_bone_rig_legend_and_draw_bones(self) -> None:
        c = Canvas(24, 24)
        c.draw_rect(8, 8, 8, 12, (180, 120, 80, 255), filled=True)
        rig = BoneRig(c)
        rig.add_bone("body", None, 12, 18, 12, 12)
        rig.add_bone("head", "body", 12, 12, 12, 8)
        rig.bind(joint=2.0)

        leg = rig.legend(scale=2)
        self.assertGreater(leg.width, 20)
        self.assertGreater(leg.height, 20)

        scaled = Canvas(48, 48)
        rig.draw_bones(scaled, 0, 0, {"head": 0.25}, scale=2)
        opaque = sum(1 for px in scaled.pixels if px[3] > 0)
        self.assertGreater(opaque, 10)

    def test_rig_cli_owner_map_and_posed_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            sprite_png = tmp_dir / "sprite.png"
            rig_json = tmp_dir / "rig.json"
            omap_png = tmp_dir / "owner_map.png"
            posed_png = tmp_dir / "posed.png"

            c = Canvas(24, 24)
            c.draw_rect(8, 6, 8, 14, (120, 180, 220, 255), filled=True)
            exporter.export_png(c, sprite_png)

            rig_json.write_text(
                json.dumps(
                    {
                        "joint": 2.0,
                        "bones": [
                            {"name": "body", "parent": None, "x": 12, "y": 18, "ex": 12, "ey": 12},
                            {"name": "head", "parent": "body", "x": 12, "y": 12, "ex": 12, "ey": 6},
                        ],
                    }
                ),
                encoding="utf-8",
            )

            res = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pixelai",
                    "rig",
                    str(sprite_png),
                    "--rig",
                    str(rig_json),
                    "--owner-map",
                    str(omap_png),
                    "-o",
                    str(posed_png),
                    "--pose",
                    '{"head": 0.3}',
                    "--scale",
                    "2",
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            data = json.loads(res.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["bones"], ["body", "head"])
            self.assertTrue(omap_png.exists())
            self.assertTrue(posed_png.exists())


if __name__ == "__main__":
    unittest.main()

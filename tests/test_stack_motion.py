import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from pixelai.cli import main
from pixelai.stack_motion import chains, pose, transform


class StackMotionTests(unittest.TestCase):
    def test_child_then_parent(self):
        joint = dict(default_deg=0, min_deg=-90, max_deg=90)
        data = dict(
            parts=[
                dict(joint, name="hand", parent="arm", hinge_axis="pitch"),
                dict(joint, name="arm", hinge_axis="yaw"),
            ],
            joints={"arm": [0, 0, 0], "hand": [0, 0, -2]},
        )
        path = chains(data, {"arm": 90, "hand": 90})["hand"]
        for actual, expected in zip(transform(path, 0, 0, -3), (1, 0, -2)):
            self.assertAlmostEqual(actual, expected)
        with self.assertRaisesRegex(ValueError, "outside"):
            chains(data, {"arm": 91})
        data["parts"][1]["parent"] = "hand"
        with self.assertRaisesRegex(ValueError, "Cycle"):
            chains(data, {})

    def test_wrap(self):
        data = {"clips": {"wave": {"arm": [0, 60]}}}
        self.assertEqual(pose(data, "wave", 0.75), {"arm": 30})
        self.assertEqual(pose(data, "wave", 1), pose(data, "wave", 0))

    def test_export_replay_and_edit(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            rig = out / "rig.json"
            args = ["stack", "animate", "-o", tmp, "--directions", "2", "--json"]
            main(args + ["--preset", "humanoid"])
            meta = json.loads((out / "animation.json").read_text())
            self.assertEqual(meta["anchor"], [24, 47])
            with Image.open(out / "sheet.png") as sheet:
                self.assertEqual(sheet.size, (384, 120))
                self.assertEqual(set(sheet.getchannel("A").tobytes()), {0, 255})
                self.assertNotEqual(
                    sheet.crop((0, 0, 48, 60)).tobytes(),
                    sheet.crop((192, 0, 240, 60)).tobytes(),
                )
            with Image.open(out / "preview.gif") as gif:
                self.assertEqual(gif.n_frames, 8)
            original = (out / "sheet.png").read_bytes()
            replay = args + ["--from-manifest", str(rig)]
            main(replay)
            self.assertEqual(original, (out / "sheet.png").read_bytes())
            data = json.loads(rig.read_text())
            data["clips"]["wave"] = {"left_arm": [0, 65]}
            rig.write_text(json.dumps(data))
            main(replay + ["--clip", "wave"])
            self.assertNotEqual(original, (out / "sheet.png").read_bytes())
            with self.assertRaisesRegex(SystemExit, "Existing"):
                main(args + ["--preset", "humanoid"])

    def test_mannequin_breath_and_support(self):
        with tempfile.TemporaryDirectory() as tmp:
            main(
                [
                    "stack",
                    "animate",
                    "--preset",
                    "mannequin",
                    "--clip",
                    "idle",
                    "-o",
                    tmp,
                ]
            )
            root = Path(tmp)
            data = json.loads((root / "rig.json").read_text())
            meta = json.loads((root / "animation.json").read_text())
            self.assertEqual((meta["frames"], meta["duration_ms"]), (32, 100))
            low = chains(data, pose(data, "idle", 0))
            high = chains(data, pose(data, "idle", 0.375))

            def height(paths):
                return transform(paths["head"], 0, 0, 41)[2]

            self.assertGreater(height(high) - height(low), 1)
            self.assertNotEqual(low["left_shin"], high["left_shin"])
            with Image.open(root / "sheet.png") as sheet:
                w, h = meta["frame_size"]
                soles = {
                    sheet.crop((i * w, h - 17, (i + 1) * w, h)).tobytes()
                    for i in range(32)
                }
                self.assertEqual(len(soles), 1)
            main(
                [
                    "stack",
                    "animate",
                    "--from-manifest",
                    str(root / "rig.json"),
                    "-o",
                    tmp,
                ]
            )
            self.assertEqual(
                json.loads((root / "animation.json").read_text())["frames"], 12
            )

    def test_compact_face_follows_view(self):
        with tempfile.TemporaryDirectory() as tmp:
            main(
                [
                    "stack",
                    "animate",
                    "--preset",
                    "compact",
                    "--clip",
                    "idle",
                    "--angle",
                    "0",
                    "--directions",
                    "4",
                    "--frames",
                    "4",
                    "-o",
                    tmp,
                ]
            )
            root = Path(tmp)
            rig = json.loads((root / "rig.json").read_text())
            ink = tuple(rig["face_mark"]["color"])
            with Image.open(root / "sheet.png") as sheet:
                self.assertEqual(sheet.size, (192, 256))
                for col in range(4):

                    def pixels(row):
                        tile = sheet.crop(
                            (48 * col, 64 * row, 48 * (col + 1), 64 * (row + 1))
                        )
                        return sum(
                            tile.getpixel((x, y)) == ink
                            for x in range(48)
                            for y in range(64)
                        )

                    self.assertEqual(pixels(0), 13)
                    self.assertEqual(pixels(2), 0)
                    self.assertGreater(pixels(1), 0)

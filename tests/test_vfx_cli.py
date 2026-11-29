import tempfile
import unittest
from pathlib import Path

from pixelai.cli import main


class TestVfxCli(unittest.TestCase):
    def test_vfx_gem_png_and_gif(self):
        with tempfile.TemporaryDirectory() as tmp:
            png_out = Path(tmp) / "ruby.png"
            gif_out = Path(tmp) / "ruby.gif"

            rc1 = main(["vfx", "gem", "-o", str(png_out), "--width", "32", "--height", "32", "--size", "20"])
            self.assertEqual(rc1, 0)
            self.assertTrue(png_out.exists())
            self.assertGreater(png_out.stat().st_size, 100)

            rc2 = main(["vfx", "gem", "-o", str(gif_out), "--width", "32", "--height", "32", "--size", "20", "--frames", "4", "--fps", "10"])
            self.assertEqual(rc2, 0)
            self.assertTrue(gif_out.exists())
            self.assertGreater(gif_out.stat().st_size, 100)

    def test_vfx_effects_smoke_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            effects = [
                ["vfx", "hellfire", "--width", "32", "--height", "32", "--frames", "3"],
                ["vfx", "fire-breath", "--width", "48", "--height", "32", "--frames", "3"],
                ["vfx", "nova-smoke", "--width", "32", "--height", "32", "--frames", "3"],
                ["vfx", "beams", "--width", "48", "--height", "32", "--frames", "3"],
                ["vfx", "flame", "--width", "32", "--height", "32", "--frames", "3"],
                ["vfx", "smoke", "--width", "32", "--height", "32", "--frames", "3"],
            ]
            for idx, cmd in enumerate(effects):
                out = Path(tmp) / f"fx_{idx}.gif"
                rc = main([*cmd, "-o", str(out)])
                self.assertEqual(rc, 0, f"Failed for {cmd}")
                self.assertTrue(out.exists(), f"Missing output for {cmd}")
                self.assertGreater(out.stat().st_size, 100)

    def test_vfx_flow_and_sheet_pack_exports(self):
        import io
        import json
        from contextlib import redirect_stdout
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            sheet_out = Path(tmp) / "flow_sheet.png"
            pack_out = Path(tmp) / "flow_pack.png"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main([
                    "vfx", "flow",
                    "--preset", "waterfall",
                    "--width", "32",
                    "--height", "40",
                    "--frames", "4",
                    "--cols", "2",
                    "--sheet", str(sheet_out),
                    "--pack", str(pack_out),
                    "--json",
                ])
            self.assertEqual(rc, 0)
            self.assertTrue(sheet_out.exists())
            self.assertTrue(pack_out.exists())
            data = json.loads(buf.getvalue())
            self.assertTrue(data["ok"])
            self.assertEqual(data["effect"], "flow")
            self.assertEqual(data["frames"], 4)
            with Image.open(pack_out) as im:
                self.assertEqual(im.size, (64, 80))

    def test_vfx_bg_compositing_and_scale(self) -> None:
        from PIL import Image
        from pixelai.canvas import Canvas
        from pixelai.cli import main as cli_main
        from pixelai.exporter import export_png

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bg_path = root / "hero.png"
            out_gif = root / "hero_aura.gif"

            bg = Canvas(16, 16)
            for y in range(4, 12):
                for x in range(4, 12):
                    bg.set_pixel(x, y, (40, 120, 220, 255))
            export_png(bg, bg_path)

            rc = cli_main([
                "vfx", "flame",
                "--width", "32", "--height", "32",
                "--frames", "3",
                "--bg", str(bg_path), "--bg-x", "8", "--bg-y", "8", "--behind",
                "--scale", "2",
                "-o", str(out_gif),
            ])
            self.assertEqual(rc, 0)
            self.assertTrue(out_gif.exists())
            with Image.open(out_gif) as im:
                self.assertEqual(im.size, (64, 64))
                self.assertEqual(getattr(im, "n_frames", 1), 3)


if __name__ == "__main__":
    unittest.main()

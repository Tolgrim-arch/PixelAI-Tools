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


if __name__ == "__main__":
    unittest.main()

import unittest

from pixelai.runner import run_frames


def sprite(size=32):
    return {
        "width": size, "height": size, "fresh": True,
        "style": "lineless", "auto_pad": False,
        "creation": {"subject": "floating ghost", "appearance": "ethereal", "lighting": "none", "grounded": False},
        "ops": [{"op": "rect", "x": 4, "y": 4, "w": 6, "h": 6, "color": "#eeeeee"}],
    }


class CreationTests(unittest.TestCase):
    def test_native_sizes_keep_explicit_pixels(self):
        for size in (16, 32, 64):
            with self.subTest(size=size):
                frames, _ = run_frames(sprite(size))
                self.assertEqual((frames[0].width, frames[0].height), (size, size))
                self.assertEqual(sum(p[3] > 0 for p in frames[0].pixels), 36)

    def test_nested_preset_and_import_are_blocked_before_render(self):
        for op in ("char_rig", "load_png", "spine_rig", "item_rig"):
            with self.subTest(op=op):
                spec = sprite()
                spec["defs"] = {"hidden": {"width": 32, "height": 32, "ops": [{"op": op}]}}
                with self.assertRaises(ValueError):
                    run_frames(spec)

    def test_ghost_rejects_automatic_effects(self):
        for field in ("shadow", "bevel", "recessed", "outline"):
            with self.subTest(field=field):
                spec = sprite()
                spec["ops"][0][field] = True
                with self.assertRaisesRegex(ValueError, "automatic surface effects"):
                    run_frames(spec)
        spec = sprite()
        spec["creation"]["lighting"] = "directional"
        with self.assertRaisesRegex(ValueError, "lighting:none"):
            run_frames(spec)

    def test_resizing_and_inheritance_cannot_bypass_contract(self):
        for key, value in (("post", [{"op": "scale", "factor": 2}]), ("extends", "missing.json"), ("fresh", False), ("width", 128), ("auto_pad", True)):
            with self.subTest(key=key):
                spec = sprite()
                spec[key] = value
                with self.assertRaises(ValueError):
                    run_frames(spec)

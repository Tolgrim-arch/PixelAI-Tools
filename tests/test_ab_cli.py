"""Unit tests for pixelai ab compare / reveal CLI."""

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from pixelai.ab_cli import build_ab_sheet, reveal_ab_pick
from pixelai.cli import main


class TestABCLI(unittest.TestCase):
    def test_blind_compare_and_reveal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old_p = Path(tmp) / "old.png"
            new_p = Path(tmp) / "new.png"
            sheet_p = Path(tmp) / "ab.png"
            key_p = Path(tmp) / "ab.key.json"

            Image.new("RGBA", (16, 16), (200, 50, 50, 255)).save(old_p)
            Image.new("RGBA", (16, 16), (50, 200, 50, 255)).save(new_p)

            res = build_ab_sheet(str(old_p), str(new_p), str(sheet_p), str(key_p), scale=4, blind=True, seed=42)
            self.assertTrue(res["ok"])
            self.assertNotIn("mapping", res)
            self.assertTrue(sheet_p.exists())
            self.assertTrue(key_p.exists())

            rev_a = reveal_ab_pick(str(key_p), "A")
            rev_b = reveal_ab_pick(str(key_p), "B")
            self.assertNotEqual(rev_a["winner_role"], rev_b["winner_role"])
            self.assertEqual({rev_a["winner_role"], rev_b["winner_role"]}, {"baseline", "candidate"})

            self.assertEqual(main(["ab", "compare", str(old_p), str(new_p), "-o", str(sheet_p), "--key", str(key_p), "--json"]), 0)
            self.assertEqual(main(["ab", "reveal", str(key_p), "--pick", "A", "--json"]), 0)


if __name__ == "__main__":
    unittest.main()

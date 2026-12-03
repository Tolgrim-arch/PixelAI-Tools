"""Blind A/B visual comparison sheet generator and reveal tool for AI agents.

Prevents silent regressions during iterative sprite refinement by presenting
two candidates side-by-side under randomized neutral labels (A / B) at both
1x native scale and integer zoom, then revealing whether the candidate beat
the baseline.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path
from typing import Optional

from PIL import Image

from pixelai.text_cli import render_bitmap_text


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def build_ab_sheet(
    baseline_path: str,
    candidate_path: str,
    output_path: str,
    key_path: Optional[str] = None,
    scale: int = 4,
    blind: bool = True,
    seed: Optional[int] = None,
) -> dict:
    """Create a side-by-side A/B comparison PNG with neutral labels and optional secret key."""
    if scale < 1:
        raise ValueError("scale must be >= 1")

    base_p = Path(baseline_path)
    cand_p = Path(candidate_path)
    img_base = Image.open(base_p).convert("RGBA")
    img_cand = Image.open(cand_p).convert("RGBA")

    rng = random.Random(seed)
    swapped = bool(rng.randint(0, 1)) if blind else False

    if swapped:
        slot_a, slot_b = ("candidate", img_cand, str(cand_p)), ("baseline", img_base, str(base_p))
    else:
        slot_a, slot_b = ("baseline", img_base, str(base_p)), ("candidate", img_cand, str(cand_p))

    cell_w = max(img_base.width, img_cand.width) * scale
    cell_h = max(img_base.height, img_cand.height) * scale
    pad = 12
    header_h = 22
    native_h = max(img_base.height, img_cand.height) + 8

    sheet_w = pad * 3 + cell_w * 2
    sheet_h = pad * 3 + header_h + cell_h + native_h

    sheet = Image.new("RGBA", (sheet_w, sheet_h), (26, 28, 44, 255))

    label_a = render_bitmap_text("A", font="5x7", color="#fff5e4", outline="#140c1c", scale=2, padding=1)
    label_b = render_bitmap_text("B", font="5x7", color="#fff5e4", outline="#140c1c", scale=2, padding=1)

    for idx, ((_role, im, _src), lbl) in enumerate([(slot_a, label_a), (slot_b, label_b)]):
        col_x = pad + idx * (cell_w + pad)
        # Paste label centered above cell
        lx = col_x + max(0, (cell_w - lbl.width) // 2)
        ly = pad
        sheet.alpha_composite(lbl, (lx, ly))

        # Paste zoomed image
        zoomed = im.resize((im.width * scale, im.height * scale), Image.Resampling.NEAREST)
        zx = col_x + (cell_w - zoomed.width) // 2
        zy = pad + header_h + (cell_h - zoomed.height) // 2
        sheet.alpha_composite(zoomed, (zx, zy))

        # Paste 1x native preview below
        nx = col_x + (cell_w - im.width) // 2
        ny = pad * 2 + header_h + cell_h
        sheet.alpha_composite(im, (nx, ny))

    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_p, format="PNG")

    key_data = {
        "sheet": str(out_p),
        "blind": blind,
        "scale": scale,
        "mapping": {
            "A": {"role": slot_a[0], "path": slot_a[2], "sha256": _sha256_file(Path(slot_a[2]))},
            "B": {"role": slot_b[0], "path": slot_b[2], "sha256": _sha256_file(Path(slot_b[2]))},
        },
    }

    if key_path:
        kp = Path(key_path)
        kp.parent.mkdir(parents=True, exist_ok=True)
        kp.write_text(json.dumps(key_data, indent=2) + "\n", encoding="utf-8")

    # Public response hides mapping when blind=True so the caller/critic isn't spoiled
    public_result = {
        "ok": True,
        "sheet": str(out_p),
        "blind": blind,
        "scale": scale,
        "key_file": str(key_path) if key_path else None,
        "instructions": "Inspect the sheet at 1x and zoomed scale, pick 'A' or 'B', then run `pixelai ab reveal <key.json> --pick <A|B>`.",
    }
    if not blind:
        public_result["mapping"] = key_data["mapping"]
    return public_result


def reveal_ab_pick(key_path: str, pick: str) -> dict:
    """Reveal whether a blind A/B pick selected the baseline or the new candidate."""
    choice = pick.strip().upper()
    if choice not in ("A", "B"):
        raise ValueError(f"Invalid pick {pick!r}; expected 'A' or 'B'.")
    key_data = json.loads(Path(key_path).read_text(encoding="utf-8"))
    chosen = key_data["mapping"][choice]
    other_label = "B" if choice == "A" else "A"
    other = key_data["mapping"][other_label]
    return {
        "ok": True,
        "pick": choice,
        "winner_role": chosen["role"],
        "winner_path": chosen["path"],
        "keep_candidate": chosen["role"] == "candidate",
        "rejected_role": other["role"],
        "rejected_path": other["path"],
    }


def _cmd_ab_compare(args: argparse.Namespace) -> int:
    key_path = args.key or (str(Path(args.output).with_suffix(".ab_key.json")) if args.blind else None)
    res = build_ab_sheet(
        baseline_path=args.baseline,
        candidate_path=args.candidate,
        output_path=args.output,
        key_path=key_path,
        scale=args.scale,
        blind=args.blind,
        seed=args.seed,
    )
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Saved A/B comparison sheet -> {res['sheet']}")
        if res["key_file"]:
            print(f"Saved blind key -> {res['key_file']}")
    return 0


def _cmd_ab_reveal(args: argparse.Namespace) -> int:
    res = reveal_ab_pick(args.key_file, args.pick)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        verdict = "KEEP candidate" if res["keep_candidate"] else "REVERT to baseline"
        print(f"Pick {res['pick']} = {res['winner_role']} ({res['winner_path']}) -> {verdict}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register `pixelai ab` subcommands."""
    ab_p = subparsers.add_parser(
        "ab",
        help="Generate blind A/B comparison sheets and reveal picks to prevent silent visual regressions.",
    )
    ab_sub = ab_p.add_subparsers(dest="ab_command", required=True)

    cmp_p = ab_sub.add_parser(
        "compare",
        help="Export a side-by-side A/B comparison sheet (zoomed + 1x native) with neutral labels.",
    )
    cmp_p.add_argument("baseline", help="Path to the previous/baseline PNG.")
    cmp_p.add_argument("candidate", help="Path to the new/edited candidate PNG.")
    cmp_p.add_argument("-o", "--output", required=True, help="Output comparison sheet PNG path.")
    cmp_p.add_argument("--key", default=None, help="Output path for the blind mapping JSON key.")
    cmp_p.add_argument("--scale", type=int, default=4, help="Integer zoom factor (default: 4).")
    cmp_p.add_argument("--blind", action="store_true", default=True, help="Randomize A/B assignment and hide mapping (default: True).")
    cmp_p.add_argument("--no-blind", dest="blind", action="store_false", help="Keep A=baseline, B=candidate without randomization.")
    cmp_p.add_argument("--seed", type=int, default=None, help="Optional RNG seed for reproducible blind ordering.")
    cmp_p.add_argument("--json", action="store_true", help="Output result as JSON.")
    cmp_p.set_defaults(func=_cmd_ab_compare)

    rev_p = ab_sub.add_parser(
        "reveal",
        help="Reveal whether a blind pick ('A' or 'B') won for the candidate or baseline.",
    )
    rev_p.add_argument("key_file", help="Path to the `.ab_key.json` file generated by `pixelai ab compare`.")
    rev_p.add_argument("--pick", required=True, choices=["A", "B", "a", "b"], help="Critic's blind choice ('A' or 'B').")
    rev_p.add_argument("--json", action="store_true", help="Output result as JSON.")
    rev_p.set_defaults(func=_cmd_ab_reveal)

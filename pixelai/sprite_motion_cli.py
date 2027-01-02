"""Prepare motion instructions and review animation on the native grid."""

from __future__ import annotations

import json
from pathlib import Path

from pixelai.sprite_document import Sprite, fresh_path, write_json


def register(commands, report, output):
    def run(args):
        from pixelai.sprite_motion import animate, template

        sprite = Sprite.load(args.source)
        if args.template:
            target = fresh_path(args.output)
            if target.suffix.lower() != ".json" or args.wind is not None or args.fixed:
                raise ValueError("Use --template -o FILE.json. Set --wind or --fixed when compiling the tracks.")
            plan = template(sprite, args.frame)
            write_json(target, plan)
            return report(args, {"template": str(target), "layers": list(plan["tracks"]),
                                 "sockets": sprite.summary()["sockets"],
                                 "next": "Edit [dx,dy] for each phase and associate moving sockets with layers. Run sprite motion --tracks."})
        plan = json.loads(Path(args.tracks).read_text(encoding="utf-8-sig"))
        result, details = animate(sprite, plan, frame=args.frame, levels=args.wind, fixed=args.fixed)
        return report(args, {**result.summary(), **details, "document": str(result.save(args.output)),
                             "next": "Inspect sprite proof at both extremes and the seam. Check sprite gaps and sprite paths."})

    motion = commands.add_parser("motion", help="Build exact layer tracks and signed wind clips from one pose.")
    motion.add_argument("source", help="Editable sprite directory.")
    motion.add_argument("--frame", type=int, help="Choose one storage index if the source is animated.")
    mode = motion.add_mutually_exclusive_group(required=True)
    mode.add_argument("--template", action="store_true", help="Write a zero-offset plan for the visible layers.")
    mode.add_argument("--tracks", help="JSON of layer offsets, holds, socket links and optional region links.")
    motion.add_argument("--wind", type=int, nargs="?", const=3, metavar="N",
                        help="Generate calm and N strength levels on each side (default 3). Use 0 for a single clip.")
    motion.add_argument("--fixed", action="store_true", help="Reject any travel needing extra space.")
    output(motion, "New sprite directory or, for --template, a JSON file.")
    motion.set_defaults(func=run)

    def inspect(args):
        from pixelai.sprite_gaps import audit, review

        sprite = Sprite.load(args.source)
        result = audit(sprite, rest=args.rest, clip=args.clip, size=args.size, budget=args.budget, alpha=args.alpha)
        if args.report and Path(args.report).suffix.lower() != ".json":
            raise ValueError("Choose a .json file for --report")
        path = fresh_path(args.report) if args.report else None
        if args.output:
            result["reviews"] = review(sprite, result, args.output)
        if path:
            write_json(path, result)
            result["report"] = str(path)
        return report(args, {**result, "ok": result["passed"]})

    gaps = commands.add_parser("gaps", help="Locate newly enclosed transparent holes and rank possible source edits.")
    gaps.add_argument("source", help="Editable sprite directory.")
    gaps.add_argument("--clip", help="Limit the audit to one clip.")
    gaps.add_argument("--rest", type=int, help="Reference storage index. Defaults to the first calm or selected pose.")
    gaps.add_argument("--size", type=int, default=2, help="Largest enclosed region in pixels, default 2.")
    gaps.add_argument("--alpha", type=int, default=1, help="Minimum alpha for coverage, from 1 to 255.")
    gaps.add_argument("--budget", type=int, help="Fail above this number of new regions across distinct layouts.")
    gaps.add_argument("--report", help="New JSON file with candidate pixels and suggested source coordinates.")
    gaps.add_argument("-o", "--output", help="New annotated PNG. The report lists additional pages.")
    gaps.add_argument("--json", action="store_true", help="Emit compact JSON.")
    gaps.set_defaults(func=inspect)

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
                             "next": "Inspect sprite proof, including both extremes and the seam. Use sprite paths on moving anchors."})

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

"""CLI for building and editing a sprite's paint stack."""

from __future__ import annotations

from pixelai import sprite_layers
from pixelai.sprite_document import Sprite


def register(commands, report, output):
    def create(args):
        sprite = sprite_layers.draw(args.plan)
        return report(args, {**sprite.summary(), "document": str(sprite.save(args.output)),
                             "next": "Inspect sprite proof at 1× and use sprite layer list to locate the moving pieces."})

    def run(args):
        source = Sprite.load(args.source)
        if args.operation == "list":
            return report(args, sprite_layers.inventory(source, args.frame))
        if args.operation == "split":
            sprite, counts = sprite_layers.split(source, args.parent, args.name, frame=args.frame, boxes=args.rect,
                                                 colors=args.color, islands=args.island, mask=args.mask, relative=args.relative_to)
            detail = {"pixels_by_frame": counts, "identical_composite": True}
        else:
            sprite, padding = sprite_layers.arrange(source, args.name, frame=args.frame, offset=args.offset,
                                                   visible=args.visible, above=args.above, below=args.below,
                                                   rename=args.rename, sockets=args.socket, fixed=args.fixed, solo=args.solo)
            detail = {"padding": padding}
        warnings = ["Edits are in the new paint. Keep the source for undo."] if source.data.get("retouches") else []
        return report(args, {**sprite.summary(), **detail, "document": str(sprite.save(args.output)),
                             "warnings": warnings})

    draw = commands.add_parser("draw", help="Build one editable pose from named character grids and PNG parts.",
                               description="Use a JSON plan with size [W,H], legend, pivot and layers in back-to-front "
                                           "order. Each layer needs a name, optional at [X,Y], and rows or png. "
                                           "See pixelai knowledge get sprite-files.")
    draw.add_argument("plan", help="Drawing JSON. PNG references are relative to this file.")
    output(draw, "New sprite directory.")
    draw.set_defaults(func=create)
    group = commands.add_parser("layer", help="Locate, isolate and arrange editable paint layers.")
    actions = group.add_subparsers(dest="operation", required=True)
    show = actions.add_parser("list", help="Inspect paint order, shared uses, cropped offsets and sockets.")
    separate = actions.add_parser("split", help="Lift selected pixels to their own layer. Verify identical appearance.")
    adjust = actions.add_parser("set", help="Change paint order, visibility, position or name.")
    for parser in (show, separate, adjust):
        parser.add_argument("source", help="Editable sprite directory.")
        parser.add_argument("--frame", type=int, help="Restrict to one storage index (default all).")
        parser.set_defaults(func=run)
        if parser is show:
            parser.add_argument("--json", action="store_true", help="Print a compact layer inventory.")
        else:
            parser.add_argument("name", help="Layer to create or change.")
            output(parser, "New editable sprite directory. Retouch history remains in the input.")
    separate.add_argument("--from", dest="parent", default="paint", help="Source layer, default paint.")
    separate.add_argument("--rect", nargs=4, action="append", type=int, metavar=("X", "Y", "W", "H"), default=[],
                          help="Rectangles in cell coordinates, combined before color and mask filtering.")
    separate.add_argument("--color", action="append", default=[], help="Exact RGBA color, repeat for more shades.")
    separate.add_argument("--mask", help="Selection PNG matching the cell. Nonzero alpha selects.")
    separate.add_argument("--relative-to", metavar="SOCKET", help="Anchor rectangles and island seeds to this point on each pose.")
    separate.add_argument("--island", nargs=2, action="append", type=int, default=[], metavar=("X", "Y"),
                          help="Keep selected pixels connected to a seed by four neighbors. Repeat for more seeds.")
    adjust.add_argument("--offset", type=int, nargs=2, metavar=("DX", "DY"), help="Relative motion in native pixels.")
    adjust.add_argument("--socket", action="append", default=[], help="Move this point with the layer. Repeat if needed.")
    adjust.add_argument("--fixed", action="store_true", help="Reject motion outside the existing cell instead of padding.")
    adjust.add_argument("--rename", help="New layer name.")
    visibility = adjust.add_mutually_exclusive_group()
    visibility.add_argument("--show", action="store_true", dest="visible", default=None, help="Show the layer.")
    visibility.add_argument("--hide", action="store_false", dest="visible", help="Hide the layer.")
    visibility.add_argument("--solo", action="store_true", help="Show only this layer on the selected frames.")
    order = adjust.add_mutually_exclusive_group()
    order.add_argument("--above", help="Place directly above another layer.")
    order.add_argument("--below", help="Place directly below another layer.")

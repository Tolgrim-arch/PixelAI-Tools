"""Visual animation diagnostics for GIFs, grid PNGs and PixelBot runtime atlases."""
from dataclasses import dataclass
from itertools import pairwise
import json
from pathlib import Path
from statistics import median

from PIL import Image

from pixelai.atlas_reader import Atlas, is_sheet, read_atlas, read_playback, sheet_path
from pixelai.manifest import load_manifest


@dataclass
class Frame:
    id: str
    duration: int
    image: Image.Image
    pivot: tuple = (0, 0)


@dataclass
class Clip:
    name: str
    frames: list[Frame]
    loop: bool


# Warnings are signals for review, not guesses about the animator's intent.
MESSAGES = {
    "empty_frame": "No visible pixels. Verify that the blank frame is intentional.",
    "duration_missing": "No positive frame duration. Export with explicit frame timings.",
    "partial_alpha": "The sprite has semitransparent pixels. Check for unintended smoothing.",
    "duplicate_frame": "Frame repeats its predecessor. Consider using one longer hold.",
    "timing_spike": "A single interior frame holds far longer than its neighbors. Check its timing.",
    "border_pop": "A frame suddenly touches an edge. Check clipping or the canvas margin.",
    "stray_pixel": "An isolated small cluster appears for one frame. Check for stray pixels.",
    "silhouette_pop": "The silhouette changes sharply and immediately returns. Check this pose.",
    "palette_flicker": "The silhouette is stable, but many pixels change color and immediately revert.",
    "rough_loop_seam": "The last-to-first cut is larger than the ordinary changes inside the loop.",
}
MOTION_MESSAGES = {
    "foot_slip": "A declared contact moved after the configured root displacement.",
    "foot_off_ground": "The declared contact is not on the configured floor row.",
    "socket_gap": "The marked connection exceeds its allowed distance.",
    "disconnected_sockets": "There is no visible path between the marked sockets.",
    "missing_socket": "This frame lacks a required socket.",
    "socket_off_sprite": "The socket does not fall on visible art.",
    "pose_jump": "The linked poses differ beyond the allowed limit.",
    "ground_jump": "The ground anchor shifts relative to the pivot at the transition.",
}


def read_source(source, *, cell=None, count=None, fps=None, loop=None):
    """Return named clips and the files they read. Never guess a sprite grid."""
    source = Path(source).resolve()
    suffix = source.suffix.lower()
    if suffix == ".json":
        if any(v is not None for v in (cell, count, fps, loop)):
            raise ValueError("Grid, fps and loop overrides are not accepted for a manifest")
        metadata = json.loads(source.read_text(encoding="utf-8-sig"))
        if is_sheet(metadata) and "texture" not in metadata:
            texture = sheet_path(source, metadata)
            with Image.open(texture) as png:
                sheet = read_atlas(png, metadata)
            return clips_from_atlas(sheet), {source, texture}
        data, atlas = load_manifest(source)
        return clips_from_manifest(data, atlas), {source, (source.parent / data["texture"]).resolve()}
    if suffix in (".gif", ".apng", ".webp") or (suffix == ".png" and cell is None and count is None and fps is None):
        if any(v is not None for v in (cell, count, fps)):
            raise ValueError("Cell, frame count and fps overrides are for PNG grids only")
        with Image.open(source) as image:
            if suffix == ".png" and not getattr(image, "is_animated", False):
                raise ValueError("For a sheet, pass its JSON or use --cell W H --frames N --fps FPS")
            sheet = read_playback(image, suffix[1:])
        if loop is not None:
            sheet.clips[suffix[1:]]["loop"] = loop
        return clips_from_atlas(sheet), {source}
    if suffix != ".png" or cell is None or count is None or fps is None:
        raise ValueError("Use a manifest JSON, GIF, or PNG with --cell W H --frames N --fps FPS")
    w, h = cell
    import math
    if min(w, h, count) < 1 or not math.isfinite(fps) or not 0 < fps <= 1000:
        raise ValueError("PNG cell and frame count must be positive, and fps in (0, 1000]")
    with Image.open(source) as image:
        atlas = image.convert("RGBA")
    cols, rem_w = divmod(atlas.width, w)
    rows, rem_h = divmod(atlas.height, h)
    if rem_w or rem_h or count > cols * rows:
        raise ValueError("PNG dimensions or frame count do not match the declared grid")
    frames = []
    for i in range(count):
        x, y = i % cols * w, i // cols * h
        frames.append(Frame(str(i), round(1000/fps), atlas.crop((x, y, x+w, y+h))))
    return [Clip("png", frames, bool(loop))], {source}


def clips_from_atlas(sheet: Atlas):
    frames = [Frame(record["id"], record["duration_ms"], image, tuple(record.get("pivot", (0, 0))))
              for record, image in zip(sheet.records, sheet.images, strict=True)]
    return [Clip(name, [frames[i] for i in clip["frames"]], clip["loop"])
            for name, clip in sheet.clips.items()]


def clips_from_manifest(data, atlas):
    records = {}
    for record in data["frames"]:
        x, y, w, h = record["rect"]
        i = record["id"]
        records[i] = Frame(i, record["duration_ms"], atlas.crop((x, y, x+w, y+h)),
                           tuple(record["pivot"]))
    return [Clip(k, [records[i] for i in v["frames"]], v["loop"])
            for k, v in data["clips"].items()]


def clips_from_render(frames, timings, clips):
    records = []
    for i, (frame, duration) in enumerate(zip(frames, timings, strict=True)):
        image = Image.new("RGBA", (frame.width, frame.height))
        image.putdata(frame.pixels)
        pivot = next((tuple(a["pivot"]) for a in frame.attachments if a.get("type") == "runtime"), (0, 0))
        records.append(Frame(str(i), duration, image, pivot))
    return [Clip(name, [records[i] for i in data["frames"]], data["loop"])
            for name, data in clips.items()]


def _visible(frame):
    """Normalize to the declared pivot without rounding half-pixel anchors."""
    w, _ = frame.image.size
    x0, y0 = frame.pivot
    rgba = iter(frame.image.tobytes())
    return {(i % w - x0, i // w - y0): px
            for i, px in enumerate(zip(rgba, rgba, rgba, rgba, strict=True)) if px[3]}


def _split_delta(before, after):
    """Classify the exact pivot-relative positions used by _delta."""
    return {
        "removed": before.keys() - after.keys(),
        "added": after.keys() - before.keys(),
        "modified": {p for p in before.keys() & after.keys() if before[p] != after[p]},
    }


def _shape(a, b):
    union = a.keys() | b.keys()
    return len(a.keys() ^ b.keys()) / max(1, len(union))


def _delta(a, b):
    union = a.keys() | b.keys()
    return sum(a.get(k) != b.get(k) for k in union) / max(1, len(union))


def _fraction(n):
    return round(n, 4)


def _edge(frame):
    w, h = frame.image.size
    box = frame.image.getchannel("A").getbbox()
    if not box:
        return set()
    return {label for label, hit in zip(
        ("left", "top", "right", "bottom"), (box[0] == 0, box[1] == 0, box[2] == w, box[3] == h),
        strict=True) if hit}


def _components(pixels):
    unseen = set(pixels)
    result = []
    while unseen:
        origin = unseen.pop()
        component = {origin}
        stack = [origin]
        while stack:
            x, y = stack.pop()
            for yy in (y-1, y, y+1):
                for xx in (x-1, x, x+1):
                    pt = (xx, yy)
                    if pt in unseen:
                        unseen.remove(pt)
                        component.add(pt)
                        stack.append(pt)
        result.append(component)
    return result


def _clip_findings(clip, profile):
    frames = clip.frames
    n = len(frames)
    pixels = [_visible(f) for f in frames]
    out = []

    def add(code, i, neighbors=(), severity="warning", **metrics):
        out.append({"code": code, "severity": severity, "clip": clip.name,
                    "frame_index": i, "frame_id": frames[i].id,
                    "neighbor_indices": list(neighbors), "metrics": metrics,
                    "message": MESSAGES[code]})

    edges = [_edge(f) for f in frames]
    for i, f in enumerate(frames):
        if not pixels[i] and profile == "sprite":
            add("empty_frame", i, severity="error")
        if profile == "sprite" and (fractional := sum(px[3] < 255 for px in pixels[i].values())):
            add("partial_alpha", i, pixels=fractional)
        if f.duration <= 0:
            add("duration_missing", i, severity="error")
        if i and pixels[i] and pixels[i-1] == pixels[i] and frames[i-1].pivot == f.pivot:
            add("duplicate_frame", i, (i-1,), duration_ms=f.duration)
        if n < 3 or (not clip.loop and i in (0, n-1)):
            continue
        j, k = (i-1) % n, (i+1) % n
        before, current, after = pixels[j], pixels[i], pixels[k]
        if not (before and current and after):
            continue
        if profile == "sprite":
            if new_edge := edges[i] - edges[j] - edges[k]:
                add("border_pop", i, (j, k), edges=sorted(new_edge))
            if len(current) >= 12:
                points = sorted(p for group in _components(current) if 0 < len(group) <= 2
                                and all(p not in before and p not in after for p in group) for p in group)
                if points:
                    px, py = f.pivot
                    add("stray_pixel", i, (j, k), pixels=[[x+px, y+py] for x, y in points])
            d1, d2, quiet = _shape(before, current), _shape(current, after), _shape(before, after)
            if quiet <= 0.18 and min(d1, d2) >= max(0.35, quiet*2.5):
                add("silhouette_pop", i, (j, k), before_change=_fraction(d1),
                    after_change=_fraction(d2), neighbors_change=_fraction(quiet))
            elif max(d1, d2, quiet) <= 0.10:
                d1, d2, quiet = _delta(before, current), _delta(current, after), _delta(before, after)
                if quiet <= 0.12 and min(d1, d2) >= max(0.42, quiet*2.5):
                    add("palette_flicker", i, (j, k), before_change=_fraction(d1),
                        after_change=_fraction(d2), neighbors_change=_fraction(quiet))
        nearby = max(frames[j].duration, frames[k].duration)
        if nearby > 0 and f.duration >= max(320, nearby * 4):
            add("timing_spike", i, (j, k), duration_ms=f.duration, neighbor_max_ms=nearby)

    if clip.loop and n >= 3 and all(pixels):
        changes = [_delta(a, b) for a, b in pairwise(pixels)]
        baseline = median(changes)
        seam = _delta(pixels[-1], pixels[0])
        if seam >= 0.40 and seam > max(0.06, baseline * 1.8):
            counts = {change: len(points) for change, points in _split_delta(pixels[-1], pixels[0]).items()}
            add("rough_loop_seam", 0, (n-1,), seam_change=_fraction(seam),
                median_step=_fraction(baseline), changed_pixels_by_kind=counts)
    return out


def _rule_files(path):
    """Keep report outputs from overwriting a checked input, even in rule-only assets."""
    from pixelai.motion_qa import review
    source = Path(path).resolve()
    data = review(source)
    files = {source}
    cfg = json.loads(source.read_text(encoding="utf-8-sig"))
    for name in cfg["assets"].values():
        manifest = (source.parent / name).resolve()
        texture = json.loads(manifest.read_text(encoding="utf-8-sig"))["texture"]
        files.update((manifest, (manifest.parent / texture).resolve()))
    return data, files


def _check_options(profile, ignore):
    if profile not in ("sprite", "vfx"):
        raise ValueError("profile must be sprite or vfx")
    if not isinstance(ignore, (tuple, list)) or any(not isinstance(code, str) for code in ignore):
        raise ValueError("animation QA ignore must be a list of finding codes")
    unknown = set(ignore) - MESSAGES.keys()
    if unknown:
        raise ValueError(f"Unknown visual finding code(s): {', '.join(sorted(unknown))}")


def render_settings(spec, *, override=None, strict=False, sheet=False):
    configured = spec.get("animation_qa", {})
    if not isinstance(configured, dict) or configured.keys() - {"profile", "strict", "ignore"}:
        raise ValueError("animation_qa accepts profile, strict and ignore")
    profile = configured.get("profile", "sprite")
    ignore = configured.get("ignore", [])
    _check_options(profile, ignore)
    default_strict = configured.get("strict", False)
    if type(default_strict) is not bool:
        raise ValueError("animation_qa.strict must be a boolean")
    if override == "off":
        if strict or sheet:
            raise ValueError("--animation-qa off cannot be combined with --qa-strict or --qa-sheet")
        return None
    return override or profile, ignore, strict or default_strict


def report_for_clips(name, clips, *, profile="sprite", ignore=(), motion=None, strict=False):
    _check_options(profile, ignore)
    findings = [f for clip in clips for f in _clip_findings(clip, profile) if f["code"] not in ignore]
    if motion is not None:
        for finding in motion["issues"]:
            # Multiple assets may share a clip name; keep external issues textual.
            code = finding["reason"]
            findings.append({"code": code, "severity": "error", "origin": "motion_rule",
                             "clip": finding.get("clip", finding.get("from_clip")),
                             "frame_id": finding.get("frame", finding.get("from_frame")),
                             "metrics": finding, "message": MOTION_MESSAGES.get(code, code)})
    summary = {severity: sum(f["severity"] == severity for f in findings)
               for severity in ("error", "warning")}
    return {"schema_version": 1, "input": name, "profile": profile,
            "passed": summary["error"] == 0, "summary": summary,
            "clips": [{"name": c.name, "frames": len(c.frames), "loop": c.loop,
                       "duration_ms": sum(f.duration for f in c.frames)} for c in clips],
            "issues": findings, "motion": motion, "strict": strict,
            "gate_passed": not summary["error"] and not (strict and summary["warning"])}


def analyze(source, *, profile="sprite", ignore=(), rules=None, strict=False, **options):
    """Analyze named clips and optional explicit motion rules."""
    clips, inputs = read_source(source, **options)
    motion = None
    if rules:
        motion, rule_inputs = _rule_files(rules)
        inputs |= rule_inputs
    return report_for_clips(Path(source).name, clips, profile=profile, ignore=ignore,
                            motion=motion, strict=strict), clips, inputs


def register(sub):
    parser = sub.add_parser("animation-check", help="Detect animation defects and render a visual report.")
    parser.add_argument("source", help="Sheet JSON (PixelAI or Aseprite), manifest, GIF, APNG, WebP, or explicit PNG grid.")
    parser.add_argument("--cell", nargs=2, type=int, metavar=("W", "H"), help="PNG cell dimensions in pixels.")
    parser.add_argument("--frames", type=int, help="Used PNG cells, counted left to right, top to bottom.")
    parser.add_argument("--fps", type=float, help="PNG playback speed.")
    playback = parser.add_mutually_exclusive_group()
    playback.add_argument("--loop", dest="loop", action="store_const", const=True, default=None,
                          help="Force a loop for a GIF or PNG grid.")
    playback.add_argument("--once", dest="loop", action="store_const", const=False,
                          help="Check a looping preview as a one-shot GIF or PNG grid.")
    parser.add_argument("--profile", choices=("sprite", "vfx"), default="sprite",
                        help="VFX tolerates empty frames, fragments, and intentional flashes.")
    parser.add_argument("--ignore", action="append", default=[], metavar="CODE",
                        help="Suppress an intentional visual finding (repeatable). Motion rules are not suppressed.")
    parser.add_argument("--rules", help="Also run motion-check with this rules JSON.")
    parser.add_argument("--strict", action="store_true", help="Fail on warnings as well as errors.")
    parser.add_argument("--sheet", help="Write a PNG with neighboring frames and marked findings.")
    parser.add_argument("--json", action="store_true", help="Print deterministic JSON instead of text.")

    def run(args):
        result, clips, inputs = analyze(args.source, cell=args.cell, count=args.frames, fps=args.fps,
                                        loop=args.loop, profile=args.profile, ignore=args.ignore, rules=args.rules, strict=args.strict)
        if args.sheet:
            from pixelai.animation_review_sheet import write_sheet
            dest = Path(args.sheet).resolve()
            if dest.suffix.lower() != ".png" or dest in inputs:
                raise ValueError("The diagnostic sheet must be a PNG distinct from any input")
            write_sheet(result, clips, dest)
        if args.json:
            print(json.dumps(result, ensure_ascii=True))
        else:
            counts = result["summary"]
            print(f"{result['input']}: {counts['error']} error(s), {counts['warning']} warning(s)")
            for f in result["issues"]:
                i = f.get("frame_index")
                frame = f"frame {i}" if i is not None else f"atlas cell {f.get('frame_id')}"
                print(f"{f['severity'].upper()} {f['clip']} {frame}: {f['code']} | {f['message']}")
        return int(not result["gate_passed"])

    parser.set_defaults(func=run)

"""Check authored animation anchors against the manifest and exported pixels.

Inputs are local PixelBot manifests, rather than animation-engine state. All
checks are opt-in and keep art and runtime metadata unchanged.
"""
import json
from pathlib import Path


def _name(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a nonempty string")
    return value


def _count(value, label):
    if type(value) is not int or value < 0:
        raise ValueError(f"{label} must be a nonnegative integer")
    return value


def _xy(value, label):
    if not isinstance(value, list) or len(value) != 2 or any(type(n) is not int for n in value):
        raise ValueError(f"{label} must be [x, y] in whole pixels")
    return tuple(value)


def _distance(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


class _Asset:
    def __init__(self, path):
        from pixelai.manifest import load_manifest
        self.data, self.image = load_manifest(path)
        self.frames = {fr["id"]: fr for fr in self.data["frames"]}

    def clip(self, name):
        try:
            return self.data["clips"][name]["frames"]
        except KeyError:
            raise ValueError(f"Unknown clip: {name!r}") from None

    def rgba(self, record):
        x, y, w, h = record["rect"]
        return self.image.crop((x, y, x + w, y + h))

    def connected(self, record, a, b):
        if a == b:
            return True
        alpha = self.rgba(record).getchannel("A")
        w, h = alpha.size
        seen = {a}
        stack = [a]
        while stack:
            x, y = stack.pop()
            for ny in range(max(0, y-1), min(h, y+2)):
                for nx in range(max(0, x-1), min(w, x+2)):
                    pt = (nx, ny)
                    if pt == b:
                        return True
                    if pt not in seen and alpha.getpixel(pt):
                        seen.add(pt)
                        stack.append(pt)
        return False

    def socket(self, record, name):
        point = record.get("sockets", {}).get(name)
        if point is None:
            return None, "missing_socket"
        px, py = _xy(point, f"socket.{name}")
        x, y, w, h = record["rect"]
        if not (0 <= px < w and 0 <= py < h) or self.image.getpixel((x + px, y + py))[3] == 0:
            return (px, py), "socket_off_sprite"
        return (px, py), None


def _select(assets, ref):
    if not isinstance(ref, dict):
        raise ValueError("clip reference must be an object")
    name = _name(ref.get("asset"), "asset")
    clip = _name(ref.get("clip"), "clip")
    if name not in assets:
        raise ValueError(f"Unknown asset alias: {name!r}")
    asset = assets[name]
    return asset, clip, asset.clip(clip)


def _record(asset, sequence, index):
    i = _count(index, "clip frame index")
    if i >= len(sequence):
        raise ValueError(f"Clip frame index {i} is outside 0–{len(sequence) - 1}")
    return asset.frames[sequence[i]]


def _issue(check, reason, **details):
    return {"check": check, "reason": reason, **details}


def _visible(image, anchor):
    x0, y0 = anchor
    w, _ = image.size
    # Use bytes to keep this compatible with both Pillow 10 and newer.
    rgba = iter(image.tobytes())
    return {(i % w - x0, i // w - y0): px
            for i, px in enumerate(zip(rgba, rgba, rgba, rgba, strict=True)) if px[3]}


def review(path):
    """Return one deterministic report for all declared motion checks."""
    config_path = Path(path).resolve()
    cfg = json.loads(config_path.read_text(encoding="utf-8-sig"))
    if not isinstance(cfg, dict) or cfg.get("schema_version") != 1:
        raise ValueError("Motion checks require schema_version 1")
    files = cfg.get("assets")
    if not isinstance(files, dict) or not files:
        raise ValueError("assets must be a nonempty object of manifest paths")
    assets = {}
    for alias, file in files.items():
        _name(alias, "asset alias")
        rel = Path(_name(file, f"assets.{alias}"))
        if rel.is_absolute():
            raise ValueError(f"assets.{alias} must be relative to the rules file")
        assets[alias] = _Asset(config_path.parent / rel)
    checks = cfg.get("checks")
    if not isinstance(checks, list) or not checks:
        raise ValueError("checks must be a nonempty array")
    names = set()
    results = []
    issues = []
    for rule in checks:
        if not isinstance(rule, dict):
            raise ValueError("Each motion check must be an object")
        name = _name(rule.get("id"), "check.id")
        if name in names:
            raise ValueError(f"Duplicate check id: {name!r}")
        names.add(name)
        kind = rule.get("kind")
        found = []
        if kind == "transition":
            source = rule.get("from")
            target = rule.get("to")
            left, lname, lseq = _select(assets, source)
            right, rname, rseq = _select(assets, target)
            l = _record(left, lseq, source.get("frame", len(lseq) - 1))
            r = _record(right, rseq, target.get("frame", 0))
            la = _xy(l.get("pivot"), "from.pivot")
            ra = _xy(r.get("pivot"), "to.pivot")
            lp, rp = _visible(left.rgba(l), la), _visible(right.rgba(r), ra)
            changed = sum(lp.get(key) != rp.get(key) for key in lp.keys() | rp.keys())
            limit = _count(rule.get("max_changed_pixels", 0), "max_changed_pixels")
            g1 = _xy(l.get("ground_anchor"), "from.ground_anchor")
            g2 = _xy(r.get("ground_anchor"), "to.ground_anchor")
            drift = _distance((g1[0] - la[0], g1[1] - la[1]), (g2[0] - ra[0], g2[1] - ra[1]))
            ground_limit = _count(rule.get("max_ground_px", 0), "max_ground_px")
            context = {"from_clip": lname, "from_frame": l["id"], "to_clip": rname, "to_frame": r["id"]}
            if changed > limit:
                found.append(_issue(name, "pose_jump", changed_pixels=changed, limit=limit, **context))
            if drift > ground_limit:
                found.append(_issue(name, "ground_jump", distance_px=drift, limit=ground_limit, **context))
        elif kind in ("plant", "connection"):
            asset, clip, sequence = _select(assets, rule)
            selected = rule.get("frames", list(range(len(sequence))))
            if not isinstance(selected, list) or not selected:
                raise ValueError("frames must be a nonempty array of clip-local indices")
            records = [(i, _record(asset, sequence, i)) for i in selected]
            tolerance = _count(rule.get("max_px", 0), "max_px")
            if kind == "plant":
                if len(records) < 2:
                    raise ValueError("plant needs at least two sampled frames")
                socket = _name(rule.get("socket"), "socket")
                steps = rule.get("root_steps", [[0, 0] for _ in records[1:]])
                if not isinstance(steps, list) or len(steps) != len(records) - 1:
                    raise ValueError("root_steps needs one [dx,dy] between each selected frame")
                deltas = [(0, 0)] + [_xy(step, "root step") for step in steps]
                floor = rule.get("floor_offset_y")
                if floor is not None and type(floor) is not int:
                    raise ValueError("floor_offset_y must be an integer")
                world_x = world_y = 0
                first = None
                for (i, record), (dx, dy) in zip(records, deltas, strict=True):
                    world_x += dx
                    world_y += dy
                    pt, invalid = asset.socket(record, socket)
                    ctx = {"clip": clip, "frame": record["id"], "clip_index": i, "socket": socket}
                    if invalid:
                        found.append(_issue(name, invalid, **ctx))
                        continue
                    gx, gy = _xy(record.get("ground_anchor"), "frame.ground_anchor")
                    if floor is not None and pt[1] - gy != floor:
                        found.append(_issue(name, "foot_off_ground", offset_y=pt[1] - gy,
                                            expected_y=floor, **ctx))
                    world = (pt[0] - gx + world_x, pt[1] - gy + world_y)
                    if first is None:
                        first = world
                    drift = _distance(first, world)
                    if drift > tolerance:
                        found.append(_issue(name, "foot_slip", distance_px=drift, limit=tolerance, **ctx))
            else:
                pair = rule.get("sockets")
                if not isinstance(pair, list) or len(pair) != 2:
                    raise ValueError("connection sockets must contain two names")
                a, b = (_name(x, "socket") for x in pair)
                if a == b:
                    raise ValueError("connection needs two distinct sockets")
                for i, record in records:
                    pa, ea = asset.socket(record, a)
                    pb, eb = asset.socket(record, b)
                    ctx = {"clip": clip, "frame": record["id"], "clip_index": i}
                    for key, error in ((a, ea), (b, eb)):
                        if error:
                            found.append(_issue(name, error, socket=key, **ctx))
                    if not (ea or eb):
                        distance = _distance(pa, pb)
                        if distance > tolerance:
                            found.append(_issue(name, "socket_gap", sockets=[a, b], distance_px=distance,
                                                limit=tolerance, **ctx))
                        elif not asset.connected(record, pa, pb):
                            found.append(_issue(name, "disconnected_sockets", sockets=[a, b], **ctx))
        else:
            raise ValueError(f"Unknown motion check kind: {kind!r}")
        issues.extend(found)
        results.append({"id": name, "kind": kind, "passed": not found, "issue_count": len(found)})
    return {"schema_version": 1, "passed": not issues, "checks": results, "issues": issues}


def register(sub):
    parser = sub.add_parser("motion-check", help="Check planted feet, socket connections and clip transitions.")
    parser.add_argument("rules", help="Motion rules JSON referencing exported PixelBot manifests.")

    def run(args):
        report = review(args.rules)
        print(json.dumps(report, ensure_ascii=True))
        return 0 if report["passed"] else 1

    parser.set_defaults(func=run)

"""Portable, registered sprite layers. One integer grid, separate pose and ink data."""

from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from PIL import Image

from pixelai.animation_contract import clips_by_index, validate_transitions
from pixelai.animation_score import validate_scores
from pixelai.asset_pack import open_image
from pixelai.atlas_reader import Atlas, MAX_PIXELS, check_size
from pixelai.geometry import validate_polygon
from pixelai.manifest import _integer, _point

DOCUMENT = "sprite.json"
# Only these fields accompany painted frames into a game.
REGISTRATION = ("pivot", "ground_anchor", "sort_origin", "sockets", "regions", "events", "contacts",
                "view", "action", "state")
_IMAGE = re.compile(r"ink/[a-zA-Z0-9_-]+\.png")


def fresh_path(destination):
    path = Path(destination)
    if path.exists() or path.is_symlink():
        raise ValueError(f"{path} already exists. Choose a new output to preserve the previous version.")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def new_directory(destination):
    """Publish only complete sprite folders. Intermediate files stay on the same volume."""
    path = fresh_path(destination)
    with TemporaryDirectory(dir=path.parent) as temporary:
        build = Path(temporary) / "draft"
        build.mkdir()
        yield build
        build.rename(fresh_path(path))


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def _name(value, label):
    if not isinstance(value, str) or not value.strip() or any(ord(ch) < 32 for ch in value):
        raise ValueError(f"Expected a nonempty {label} without control characters")
    return value


def _registration(record, size):
    _integer(record.get("duration_ms"), "duration_ms", 1)
    for key in ("pivot", "ground_anchor", "sort_origin"):
        if key == "pivot" or key in record:
            if any(not 0 <= v <= limit for v, limit in zip(_point(record.get(key), key), size)):
                raise ValueError(f"{key} must lie inside the cell or on its edge")
    sockets = record.get("sockets", {})
    if not isinstance(sockets, dict):
        raise ValueError("sockets must map names to [x, y]")
    for name, point in sockets.items():
        _point(point, _name(name, "socket name"))
    for field in ("contacts", "events"):
        names = record.get(field, [])
        if not isinstance(names, list) or any(not isinstance(k, str) or not k.strip() for k in names):
            raise ValueError(f"{field} must list names")
    if set(record.get("contacts", [])) - sockets.keys():
        raise ValueError("Every contact must name a socket in the same frame")
    seen = set()
    for region in record.get("regions", []):
        name = _name(region["id"], "region ID")
        if name in seen or region.get("role") not in ("collision", "hit", "hurt", "interaction", "occluder"):
            raise ValueError("Regions need unique IDs and a supported role")
        seen.add(name)
        validate_polygon(region.get("polygon"))


def registration(record):
    """Public data for the untrimmed cell. Never include local source or layer paths."""
    public = {k: deepcopy(record[k]) for k in REGISTRATION if k in record}
    for key in ("ground_anchor", "sort_origin"):
        public.setdefault(key, record["pivot"])
    return public


class Sprite:
    def __init__(self, data, images=None):
        self.data = data
        self.size = tuple(data["size"])
        self.frames = data["frames"]
        self.clips = data["clips"]
        self.images = images if images is not None else {}
        self._shared = {}

    @classmethod
    def from_atlas(cls, atlas: Atlas, name="sprite", layer="paint"):
        sprite = cls({"format": "pixelai.sprite", "schema_version": 1, "name": name,
                      "size": list(atlas.images[0].size), "clips": deepcopy(atlas.clips),
                      "transitions": deepcopy(atlas.transitions), "frames": []})
        for image, record in zip(atlas.images, atlas.records, strict=True):
            if image.size != sprite.size:
                raise ValueError("Every frame needs the same native size")
            sprite.frames.append({**registration(record), "duration_ms": record["duration_ms"],
                                  "layers": [sprite.layer(layer, image)]})
        sprite.validate()
        return sprite

    def layer(self, name, image, at=(0, 0)):
        """Reuse identical ink of the same named part, even when its position changes."""
        image = image.convert("RGBA")
        box = image.getchannel("A").getbbox()
        if box:
            crop = image.crop(box)
            at = [at[0] + box[0], at[1] + box[1]]
        else:
            crop = Image.new("RGBA", (1, 1))
        key = (name, crop.size, crop.tobytes())
        if key not in self._shared:
            index = len(self.images)
            while (ref := f"ink/{index:04}.png") in self.images:
                index += 1
            self.images[ref] = crop
            self._shared[key] = ref
        return {"name": name, "image": self._shared[key], "at": list(at)}

    def validate(self):
        if self.data.get("format") != "pixelai.sprite" or self.data.get("schema_version") != 1:
            raise ValueError("Expected a PixelAI sprite document, version 1")
        _name(self.data.get("name"), "sprite name")
        check_size(self.size, len(self.frames))
        clips_by_index(len(self.frames), self.clips)
        if not self.clips or sum(len(c["frames"]) for c in self.clips.values()) > 65536:
            raise ValueError("Expected named clips with at most 65536 slots")
        for name, clip in self.clips.items():
            _name(name, "clip name")
            if "hit_frame" in clip and _integer(clip["hit_frame"], "hit_frame") >= len(clip["frames"]):
                raise ValueError("hit_frame must be a slot in the clip")
        validate_transitions(self.data.get("transitions", []), self.clips)
        validate_scores(self.clips, dict(enumerate(self.frames)))
        indices = set(map(str, range(len(self.frames))))
        for number, edit in enumerate(self.data.get("retouches", []), start=1):
            if (edit.get("id") != number or type(edit.get("active")) is not bool
                    or edit.get("scope") not in ("frame", "ink", "layout", "overlap")
                    or not isinstance(edit.get("targets"), dict) or not edit["targets"]):
                raise ValueError(f"Invalid retouch entry {number}")
            if edit["active"] and set(edit["targets"]) - indices:
                raise ValueError(f"Missing target frame for edit {number}")
        for i, frame in enumerate(self.frames):
            _registration(frame, self.size)
            layers = frame.get("layers")
            if not isinstance(layers, list) or not 1 <= len(layers) <= 128:
                raise ValueError(f"Frame {i} needs 1 to 128 layers")
            seen = set()
            for layer in layers:
                if type(layer.get("visible", True)) is not bool:
                    raise ValueError(f"Layer visibility must be a boolean in frame {i}")
                name = _name(layer.get("name"), "layer name")
                if name in seen:
                    raise ValueError(f"Duplicate layer {name!r} in frame {i}")
                seen.add(name)
                ref = layer.get("image", "")
                if not _IMAGE.fullmatch(ref) or ref not in self.images:
                    raise ValueError(f"Invalid layer image {ref!r} in frame {i}")
                at = _point(layer.get("at"), f"{name}.at")
                if any(type(v) is not int for v in at):
                    raise ValueError("Place layers at whole pixel coordinates")
                if any(v < 0 or v + length > bound for v, length, bound in zip(at, self.images[ref].size, self.size)):
                    raise ValueError(f"Layer {name!r} would be clipped in frame {i}. Add padding or change its offset.")

    def flatten(self, index):
        _integer(index, "frame")
        if index >= len(self.frames):
            raise ValueError(f"Choose a frame from 0 to {len(self.frames) - 1}")
        if self.data.get("retouches"):
            from pixelai.sprite_retouch import render
            return render(self, index)[0]
        cell = Image.new("RGBA", self.size)
        for layer in self.frames[index]["layers"]:
            if layer.get("visible", True):
                cell.alpha_composite(self.images[layer["image"]], dest=tuple(layer["at"]))
        return cell

    def sample(self, clip, ms):
        """Return (frame index, slot, local hold start) for an exact integer instant."""
        _integer(ms, "time in ms")
        if clip not in self.clips:
            raise ValueError(f"Choose a clip from {', '.join(self.clips)}")
        action = self.clips[clip]
        sequence = action["frames"]
        length = sum(self.frames[i]["duration_ms"] for i in sequence)
        if action["loop"] and ("repeat" not in action or ms < action["repeat"] * length):
            ms %= length
        elapsed = 0
        for slot, index in enumerate(sequence):
            end = elapsed + self.frames[index]["duration_ms"]
            if ms < end or slot == len(sequence) - 1:
                return index, slot, elapsed
            elapsed = end

    def summary(self):
        names = sorted({k for f in self.frames for k in f.get("sockets", {})})
        coverage = {}
        for name, clip in self.clips.items():
            counts = dict.fromkeys(names, 0)
            for i in clip["frames"]:
                for key in self.frames[i].get("sockets", {}):
                    counts[key] += 1
            coverage[name] = {"slots": len(clip["frames"]), "present": counts}
        return {"name": self.data["name"], "size": list(self.size), "frames": len(self.frames),
                "durations_ms": [frame["duration_ms"] for frame in self.frames],
                "pivots": [frame["pivot"] for frame in self.frames], "clips": self.clips,
                "layers": sorted({layer["name"] for f in self.frames for layer in f["layers"]}),
                "unique_images": len(self.images),
                "layer_uses": sum(len(f["layers"]) for f in self.frames),
                "sockets": names, "socket_coverage": coverage,
                "events": sorted({k for f in self.frames for k in f.get("events", [])})}

    def save(self, destination):
        self.validate()
        with new_directory(destination) as folder:
            (folder / "ink").mkdir()
            for ref, image in sorted(self.images.items()):
                if not _IMAGE.fullmatch(ref):
                    raise ValueError(f"Invalid layer filename: {ref}")
                clean = Image.new("RGBA", image.size)
                clean.paste(image)
                clean.save(folder / ref)
            write_json(folder / DOCUMENT, self.data)
        return Path(destination) / DOCUMENT

    @classmethod
    def load(cls, source):
        path = Path(source)
        path = path / DOCUMENT if path.is_dir() else path
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict) or data.get("format") != "pixelai.sprite":
            raise ValueError("Use the folder created by pixelai sprite import")
        sprite = cls(data)
        check_size(sprite.size, len(sprite.frames))
        root = path.parent.resolve()
        pixels = 0
        for frame in sprite.frames:
            for layer in frame["layers"]:
                ref = layer["image"]
                if ref in sprite.images:
                    continue
                if not _IMAGE.fullmatch(ref) or not (root / ref).resolve().is_relative_to(root):
                    raise ValueError("Layer images must stay in the sprite's ink folder")
                with open_image((root / ref).read_bytes()) as image:
                    pixels += image.width * image.height
                    if image.format != "PNG" or getattr(image, "is_animated", False) or pixels > MAX_PIXELS * 4:
                        raise ValueError("Use still PNG layers within the decoded pixel budget")
                    sprite.images[ref] = image.convert("RGBA")
        sprite.validate()
        return sprite

"""What a pack is made of, and the user's approval of each piece.

Approving freezes a copy of the drawing. A pack ships that copy, so what the user
saw is what the buyer gets, even after the engine learns to draw in another way.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import unicodedata

from PIL import Image, ImageSequence

APPROVED = "approved"  # folder with the frozen copy
RECORD = "approval.json"
_IMAGES = {".png", ".gif"}
# Files a finished kit delivers, and the picture that shows it in use.
KITS = {
    "landscape": (("landscape.png", "layers.json", "landscape.tscn", "layers/*.png"), "landscape.png"),
    "tileset": (("tileset.png", "atlas.png", "tileset.tsx", "tileset.tres"), "preview.png"),
    "dungeon": (("tileset.png", "tileset.tsx", "tileset.tres", "autotile.json", "README.txt", "plan.txt", "props/*.png", "props.tsx", "level.tmx", "level.tscn", "*.gd"), "preview.png"),
    "interface": (("atlas.png", "manifest.json", "parts/*.png"), "screen.png"),
}
_ACCEPTED = ("the folder of a sprite (spec.json), a spec file, a finished PNG or GIF, the folder of pixelai tileset, landscape, ui or "
             "effects, or a folder that contains those")


@dataclass(frozen=True)
class Unit:
    """One thing to approve and to sell."""
    name: str
    kind: str  # sprite, image or one of KITS
    path: Path

    @property
    def frozen(self) -> Path:
        own_folder = self.path.is_dir() or self.path.name == "spec.json"
        folder = self.path if self.path.is_dir() else self.path.parent
        return folder / (APPROVED if own_folder else f"{self.path.stem}.{APPROVED}")


def slug(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


# --- finding ----------------------------------------------------------------

def _kit_kind(folder: Path) -> str | None:
    if (folder / "landscape.png").is_file() and (folder / "layers.json").is_file():
        return "landscape"
    if (folder / "tileset.png").is_file() and (folder / "tileset.tsx").is_file():
        return "dungeon" if (folder / "autotile.json").is_file() else "tileset"
    if (folder / "manifest.json").is_file() and (folder / "parts").is_dir():
        return "interface"
    return None


def _in_folder(folder: Path) -> list[Unit]:
    name = slug(folder.resolve().name)
    kind = _kit_kind(folder)
    if kind:
        return [Unit(name, kind, folder)]
    if (folder / "spec.json").is_file():
        return [Unit(name, "sprite", folder / "spec.json")]
    if (folder / "specs").is_dir():  # pixelai effects -o folder/
        return [Unit(slug(path.stem), "sprite", path) for path in sorted((folder / "specs").glob("*.json"))]
    return []


def find(source: str) -> list[Unit]:
    """The units behind one argument. ``NAME=PATH`` gives a single unit another name."""
    label, _, rest = source.partition("=")
    named = bool(rest) and not Path(source).exists()
    path = Path(rest if named else source)
    if path.is_dir():
        units = _in_folder(path) or [unit for child in sorted(path.iterdir()) if child.is_dir() for unit in _in_folder(child)]
    elif path.is_file() and path.suffix.lower() == ".json":
        units = _in_folder(path.parent) if path.name == "spec.json" else [Unit(slug(path.stem), "sprite", path)]
    elif path.is_file() and path.suffix.lower() in _IMAGES:
        units = [Unit(slug(path.stem), "image", path)]
    elif path.exists():
        units = []
    else:
        raise ValueError(f"{path} does not exist. Give {_ACCEPTED}.")
    if not units:
        raise ValueError(f"Nothing to pack in {path}. Give {_ACCEPTED}.")
    if named:
        if len(units) > 1:
            raise ValueError(f"{source}: a name fits one sprite, and {path} holds {len(units)}")
        units = [Unit(slug(label), units[0].kind, units[0].path)]
    if any(not unit.name for unit in units):
        raise ValueError(f"{path} has no letters or digits in its name; call it NAME={path}")
    return units


def find_all(sources: list[str]) -> list[Unit]:
    units, places = [], {}
    for unit in (unit for source in sources for unit in find(source)):
        place = unit.path.resolve()
        if place in places.values():
            continue
        if unit.name in places:
            raise ValueError(f"Two pieces are called {unit.name!r}: {places[unit.name]} and {place}. Rename one with NAME=PATH.")
        places[unit.name] = place
        units.append(unit)
    return units


# --- a clean copy of one unit -----------------------------------------------

def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def _clean_png(image: Image.Image, path: Path) -> None:
    """Pixels only: a render also carries its recipe, and the recipe is not for sale."""
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = Image.new("RGBA", image.size)
    clean.paste(image.convert("RGBA"))
    clean.save(path)


def _save_frames(frames, durations, clips, folder: Path, feet=None) -> None:
    if all(frame.getbbox() is None for frame in frames):
        raise ValueError("the drawing is empty")
    if len({frame.size for frame in frames}) > 1:
        raise ValueError("its frames have different sizes")
    for number, frame in enumerate(frames):
        _clean_png(frame, folder / f"frame-{number:03d}.png")
    _write_json(folder / "timing.json", {"durations_ms": durations, "clips": clips, **({"feet": feet} if feet else {})})


def _from_sheet(sheet: Path, meta: dict, folder: Path) -> None:
    with Image.open(sheet) as image:
        whole = image.convert("RGBA")
    frames = [whole.crop((one["x"], one["y"], one["x"] + one["w"], one["y"] + one["h"])) for one in meta["frames"]]
    clips = {name: {key: clip[key] for key in ("frames", "loop", "hit_frame") if key in clip} for name, clip in
             (meta.get("clips") or {"default": {"frames": list(range(len(frames))), "loop": True}}).items()}
    _save_frames(frames, [one.get("duration_ms", 125) for one in meta["frames"]], clips, folder, meta.get("feet"))


def _sheet_meta(path: Path) -> dict | None:
    """The .json that render --meta writes next to a sheet."""
    beside = path.with_suffix(".json")
    if path.suffix.lower() != ".png" or not beside.is_file():
        return None
    try:
        meta = json.loads(beside.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return meta if isinstance(meta, dict) and isinstance(meta.get("frames"), list) and "tile_width" in meta else None


def _take(unit: Unit, folder: Path) -> None:
    """Write the clean copy: ``files`` to deliver and, for a kit, ``shot.png`` with the kit in use."""
    from pixelai.sprite_cli import _run

    files = folder / "files"
    files.mkdir(parents=True)
    if unit.kind == "sprite":
        sheet, meta = folder / "sheet.png", folder / "sheet.json"
        _run(["render", str(unit.path), "-o", str(sheet), "--sheet", "--meta", str(meta), "--json"])
        _from_sheet(sheet, json.loads(meta.read_text(encoding="utf-8")), files)
        sheet.unlink()
        meta.unlink()
    elif unit.kind == "image":
        meta = _sheet_meta(unit.path)
        if meta:
            _from_sheet(unit.path, meta, files)
            return
        with Image.open(unit.path) as image:
            frames = [(frame.convert("RGBA"), int(frame.info.get("duration") or 125)) for frame in ImageSequence.Iterator(image)]
        _save_frames([frame for frame, _ in frames], [time for _, time in frames],
                     {"default": {"frames": list(range(len(frames))), "loop": True}}, files)
    else:
        patterns, shot = KITS[unit.kind]
        for pattern in patterns:
            found = sorted(unit.path.glob(pattern))
            if not found:
                raise ValueError(f"{pattern} is missing; make the {unit.kind} again")
            for path in found:
                target = files / path.relative_to(unit.path)
                if path.suffix == ".png":
                    with Image.open(path) as image:
                        _clean_png(image, target)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(path.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
        if (unit.path / shot).is_file():
            with Image.open(unit.path / shot) as image:
                _clean_png(image, folder / "shot.png")


def snapshot(unit: Unit, folder: Path) -> None:
    try:
        _take(unit, folder)
    except (ValueError, OSError, KeyError, TypeError) as error:
        raise ValueError(f"{unit.name} ({unit.path}): {error}") from error


def fingerprint(files: Path) -> str:
    """Depends on pixels, times and text, not on how a file was compressed."""
    seen = hashlib.sha256()
    for path in sorted(files.rglob("*"), key=lambda path: path.relative_to(files).as_posix()):
        if not path.is_file():
            continue
        seen.update(path.relative_to(files).as_posix().encode() + b"\0")
        if path.suffix == ".png":
            with Image.open(path) as image:
                image = image.convert("RGBA")
                hidden = image.getchannel("A").point(lambda alpha: 255 if alpha == 0 else 0)
                image.paste((0, 0, 0, 0), (0, 0), hidden)
                seen.update(f"{image.size}".encode() + image.tobytes())
        else:
            seen.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return seen.hexdigest()


# --- approval ---------------------------------------------------------------

def _source_digest(unit: Unit) -> str:
    """The bytes of a spec or image. A kit is its own source, so its fingerprint already covers it."""
    return "" if unit.path.is_dir() else hashlib.sha256(unit.path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def approve(unit: Unit, said: str) -> dict:
    """Freeze the drawing as it is now, with the words of the user."""
    with TemporaryDirectory(prefix="pixelai-approve-") as temporary:
        fresh = Path(temporary) / "copy"
        fresh.mkdir()
        snapshot(unit, fresh)
        record = {"schema_version": 1, "kind": unit.kind, "said": said, "date": date.today().isoformat(),
                  "source_sha256": _source_digest(unit), "fingerprint": fingerprint(fresh / "files")}
        _write_json(fresh / RECORD, record)
        if unit.frozen.exists():
            if not (unit.frozen / RECORD).is_file():
                raise ValueError(f"{unit.frozen} exists and is not an approval; move it away")
            shutil.rmtree(unit.frozen)
        shutil.copytree(fresh, unit.frozen)
    return record


def state(unit: Unit) -> tuple[str, str]:
    """``(state, explanation)``. Only "approved" and "older_engine" may be sold."""
    record_path = unit.frozen / RECORD
    if not record_path.is_file():
        return "not_approved", "The user has not approved it."
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
        intact = record["fingerprint"] == fingerprint(unit.frozen / "files")
        source = record["source_sha256"]
    except (ValueError, KeyError, TypeError, OSError):
        intact = False
    if not intact:
        return "damaged", "The frozen copy no longer matches its record. Show the sprite again and approve it again."
    with TemporaryDirectory(prefix="pixelai-state-") as temporary:
        try:
            snapshot(unit, Path(temporary))
            same = fingerprint(Path(temporary) / "files") == record["fingerprint"]
        except ValueError:
            same = False
    if same:
        return "approved", ""
    if source and source == _source_digest(unit):
        return "older_engine", "The spec is the same but the engine draws it differently now. The pack ships the drawing the user approved."
    return "changed", "It was edited after the user approved it. Show the new version, or restore the approved one."

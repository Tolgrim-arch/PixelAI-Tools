"""The files a buyer opens: sheets, times, engine resources, palette, license and readme."""

from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
import shutil
import zipfile

from PIL import Image

from pixelai.animation_contract import grid_places
from pixelai.canvas import Canvas
from pixelai.palette_files import write_palette
from pixelai.exporter import export_gif, export_godot_tres
from pixelai.film import directions
from pixelai.motion_critique import kind_of
from pixelai.release_assets import Unit, slug
from pixelai.resources import library_root

FOLDERS = {"tileset": "tilesets", "dungeon": "dungeons", "landscape": "landscapes", "interface": "interfaces"}
_WIDEST = 2048  # side of a sheet every engine and phone can load
_SIDES = (16, 24, 32, 48, 64)  # sizes of a character, in the words of a buyer
_ZIP_TIME = (1980, 1, 1, 0, 0, 0)  # the same pack gives the same ZIP
_FPS = 10


class Drawing:
    """The frozen copy of a sprite: its frames, their times and its clips. One that walks, attacks or gets hurt is a character."""

    def __init__(self, unit: Unit):
        self.name, files = unit.name, unit.frozen / "files"
        self.frames = []
        for path in sorted(files.glob("frame-*.png")):
            with Image.open(path) as image:
                self.frames.append(image.convert("RGBA"))
        timing = json.loads((files / "timing.json").read_text(encoding="utf-8"))
        self.durations, self.clips, self.feet = timing["durations_ms"], timing["clips"], timing.get("feet")
        self.size = self.frames[0].size
        self.animated = len(self.frames) > 1
        self.loops = all(clip["loop"] for clip in self.clips.values())
        self.character = len(self.clips) > 1 and any(kind_of(name) for name in self.clips)
        self.blow = next((clip["frames"][clip["hit_frame"]] for clip in self.clips.values() if "hit_frame" in clip), None)

    @property
    def figure(self) -> tuple[int, int]:
        """The size a buyer looks for. A knight of 16x16 stays one in the wide cell that its sword needs."""
        if not self.character:
            return self.size
        left, top, right, bottom = self.frames[0].getbbox()
        side = next((side for side in _SIDES if bottom - top <= side and right - left <= 1.5 * side), None)
        return (side, side) if side else self.size

    @property
    def columns(self) -> int | str:
        """A row for each clip, as engines and buyers expect. One run of frames when clips share some, or are too long for a sheet."""
        own = sorted(k for clip in self.clips.values() for k in clip["frames"]) == list(range(len(self.frames)))
        if len(self.clips) > 1 and own and max(len(clip["frames"]) for clip in self.clips.values()) * self.size[0] <= _WIDEST:
            return "clips"
        return min(len(self.frames), max(1, _WIDEST // self.size[0]))

    def names(self) -> list[str]:
        """knight-attack-2 says more to somebody who writes a game than knight-17."""
        told = {k: f"{self.name}-{slug(name) or name}-{at}" for name, clip in self.clips.items() for at, k in enumerate(clip["frames"])} if self.columns == "clips" else {}
        return [told.get(k, f"{self.name}-{k}") for k in range(len(self.frames))]


def load_licenses() -> dict:
    return json.loads((library_root() / "release" / "licenses.json").read_text(encoding="utf-8"))


def house() -> dict:
    """Decisions of the user that hold for every pack."""
    return json.loads((library_root() / "release" / "house.json").read_text(encoding="utf-8"))


def canvas_of(image: Image.Image) -> Canvas:
    canvas = Canvas(*image.size)
    canvas.pixels = [image.getpixel((x, y)) for y in range(image.height) for x in range(image.width)]
    return canvas


def _text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip("\n") + "\n", encoding="utf-8", newline="\n")


def write_sheet(path: Path, images, names, columns, durations=None, clips=None, feet=None, *,
                anchors=None, transitions=None) -> None:
    """The pictures on one sheet, and where each one is in the JSON layout of Aseprite and TexturePacker, which Phaser, Unity importers and most engines read.

    ``feet`` becomes the pivot of every frame, from 0 to 1 as TexturePacker writes it: Phaser takes it as the origin of the sprite.
    """
    w, h = images[0].size
    places, across, down = grid_places(len(images), columns, clips)
    sheet = Image.new("RGBA", (w * across, h * down))
    for image, (x, y) in zip(images, places):
        sheet.paste(image, (x * w, y * h))
    sheet.save(path)
    frames = [{"filename": name, "frame": {"x": x * w, "y": y * h, "w": w, "h": h}, "rotated": False, "trimmed": False,
               "spriteSourceSize": {"x": 0, "y": 0, "w": w, "h": h}, "sourceSize": {"w": w, "h": h},
               **({"pivot": {"x": round(feet[0] / w, 4), "y": round(feet[1] / h, 4)}} if feet else {}),
               **({"duration": durations[k]} if durations else {})} for k, (name, (x, y)) in enumerate(zip(names, places))]
    meta = {"app": "pixelai-tools", "image": path.name, "format": "RGBA8888", "size": {"w": sheet.width, "h": sheet.height}, "scale": "1"}
    if anchors:
        for row, values in zip(frames, anchors, strict=True):
            px, py = values["pivot"]
            row["pivot"] = {"x": px / w, "y": py / h}
            row["pixelai"] = values
    if transitions:
        meta["transitions"] = transitions
    if feet:
        meta["feet"] = {"x": feet[0], "y": feet[1]}
    if clips:
        # A tag is a run of frames; "clips" also holds the order when a clip repeats or skips frames.
        meta["frameTags"] = [{"name": name, "from": clip["frames"][0], "to": clip["frames"][-1], "direction": "forward"}
                             for name, clip in clips.items() if clip["frames"] == list(range(clip["frames"][0], clip["frames"][-1] + 1))]
        meta["clips"] = clips
    _text(path.with_suffix(".json"), json.dumps({"frames": frames, "meta": meta}, indent=1, ensure_ascii=False))


def _save_animation(drawing: Drawing, folder: Path) -> None:
    folder.mkdir(parents=True)
    path = folder / f"{drawing.name}.png"
    write_sheet(path, drawing.frames, drawing.names(), drawing.columns, drawing.durations, drawing.clips, drawing.feet)
    canvases = [canvas_of(frame) for frame in drawing.frames]
    export_godot_tres(path, folder / f"{drawing.name}.tres", canvases, columns=drawing.columns, fps=_FPS,
                      durations_ms=drawing.durations, clips=drawing.clips, portable=True)
    for name, clip in drawing.clips.items():
        suffix = f"-{slug(name) or name}" if len(drawing.clips) > 1 else ""
        export_gif([canvases[k] for k in clip["frames"]], folder / f"{drawing.name}{suffix}.gif",
                   durations_ms=[drawing.durations[k] for k in clip["frames"]])


def write_art(units, drawings, folder: Path) -> Counter:
    """Write every piece and one sheet per size. Returns the opaque colors in use."""
    still = defaultdict(list)
    for drawing in drawings:
        if drawing.animated:
            _save_animation(drawing, folder / "animations" / drawing.name)
        else:
            (folder / "sprites").mkdir(exist_ok=True)
            drawing.frames[0].save(folder / "sprites" / f"{drawing.name}.png")
            still[drawing.size].append(drawing)
    for size, group in still.items():
        if len(group) < 2:
            continue
        write_sheet(folder / f"all-sprites-{size[0]}x{size[1]}.png", [drawing.frames[0] for drawing in group], [drawing.name for drawing in group],
               max(1, min(8, len(group), _WIDEST // size[0])))
    for unit in units:
        if unit.kind in FOLDERS:
            shutil.copytree(unit.frozen / "files", folder / FOLDERS[unit.kind] / unit.name)
    used = Counter()
    for path in sorted(folder.rglob("*.png")):
        with Image.open(path) as image:
            image = image.convert("RGBA")
            used.update({color: count for count, color in image.getcolors(image.width * image.height) if color[3] == 255})
    if used:
        write_palette(used, folder, title=folder.name)
    return used


def license_of(choice: str | None, author: str) -> dict:
    """The chosen terms. Without a choice they are a draft that says so in its first line."""
    known = load_licenses()
    if choice and choice not in known:
        path = Path(choice)
        if not path.is_file():
            raise ValueError(f"--license {choice}: use {', '.join(known)}, or the path of a text file with your own terms")
        return {"name": "Custom license", "short": "See LICENSE.txt.", "text": path.read_text(encoding="utf-8"), "draft": False}
    terms = known[choice or "commercial"]
    body = "\n".join(terms["text"]).replace("{author}", author)
    head = "" if choice else "DRAFT: the author has not chosen these terms yet. Do not publish.\n\n"
    return {"name": terms["name"], "short": terms["short"], "draft": not choice,
            "text": f"{head}LICENSE: {terms['name']}\nAuthor: {author}\n\n{body}\n"}


def _about_characters(drawings) -> list[str]:
    """What a programmer needs to use a character without measuring its sheet."""
    cast = [drawing for drawing in drawings if drawing.character]
    lines = ["- A character has one row per animation on its sheet, and one name per frame: NAME-walk-0."] if any(drawing.columns == "clips" for drawing in cast) else []
    if any(drawing.feet for drawing in cast):
        lines.append("- meta.feet, in the .json, is the pixel of the cell where a character stands: put it on the position of the character. The body is in the middle, so you can flip it in place.")
    turning = [drawing for drawing in cast if len(directions(drawing.clips)) > 1]
    if turning:
        seen = list(dict.fromkeys(view for drawing in turning for view in directions(drawing.clips)))
        lines.append(f"- An animation that ends in {', '.join(f'_{view}' for view in seen)} looks that way{'' if 'left' in seen else ': flip _right for the other side'}.")
    if any(drawing.blow is not None for drawing in cast):
        lines.append("- hit_frame, in the clips of the .json, is the frame of its clip where the blow lands, counted from 0. Do the damage there, not when the button is pressed.")
    return ["", "CHARACTERS", *lines] if lines else []


def write_papers(folder: Path, title, version, author, terms, contents, drawings=()) -> None:
    _text(folder / "LICENSE.txt", terms["text"])
    files = ["- all-sprites-*.png: the still sprites of one size on a sheet, with a .json of names and positions."] if list(folder.glob("all-sprites-*")) else []
    if (folder / "sprites").is_dir():
        files.append("- sprites/: one PNG per still sprite.")
    if (folder / "animations").is_dir():
        files += ["- animations/: a folder per animation.", "    NAME.png   sheet", "    NAME.json  positions, milliseconds and clips (Aseprite layout)",
                  "    NAME.tres  Godot 4 SpriteFrames; keep it next to the sheet", "    NAME.gif   preview"]
    files += [f"- {name}/: {what}" for name, what in (
        ("tilesets", "tileset sheets with a Tiled .tsx and a Godot 4 .tres."),
        ("dungeons", "walls, floors and liquids in tiles, props, and a level for Tiled and Godot 4. Each one has its README.txt."),
        ("landscapes", "one PNG per parallax plane, their speeds in layers.json and a Godot 4 scene."),
        ("interfaces", "interface parts, an atlas, and stretch margins in manifest.json.")) if (folder / name).is_dir()]
    if (folder / "palette.hex").is_file():
        files.append("- palette.hex, palette.gpl: the colors, for Aseprite, GIMP, Krita and Lospec.")
    _text(folder / "README.txt", "\n".join([
        f"{title} {version}", f"by {author}", "", "CONTENTS", *(f"- {line}" for line in contents), "", "FILES", *files, *_about_characters(drawings), "",
        "KEEP THE PIXELS SHARP", "- Scale by whole numbers only: 2x, 3x, 4x.", "- Godot: Project Settings > Rendering > Textures > Default Texture Filter: Nearest.",
        "- Unity: Filter Mode: Point (no filter), Compression: None.", "- GameMaker: turn off Interpolate colors between pixels.", "",
        "LICENSE", terms["short"], "Full terms in LICENSE.txt."]))


def zip_folder(folder: Path, path: Path) -> list[str]:
    """Pack ``folder`` under its own name, then read the ZIP back."""
    files = sorted((file for file in folder.rglob("*") if file.is_file()), key=lambda file: file.relative_to(folder).as_posix())
    names = [f"{folder.name}/{file.relative_to(folder).as_posix()}" for file in files]
    with zipfile.ZipFile(path, "w") as archive:
        for file, name in zip(files, names):
            info = zipfile.ZipInfo(name, _ZIP_TIME)
            info.compress_type, info.external_attr, info.create_system = zipfile.ZIP_DEFLATED, 0o644 << 16, 3
            archive.writestr(info, file.read_bytes())
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() or archive.namelist() != names:
            raise ValueError("The ZIP could not be read back")
        for name in names:
            if name.endswith(".png"):
                with archive.open(name) as stream, Image.open(stream) as image:
                    image.load()
                    if image.info.get("pixelai_spec"):
                        raise ValueError(f"{name} still carries its recipe")
    return names

"""``pixelai release``: from approved sprites to a ZIP and a page ready for itch.io."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from PIL import Image

from pixelai import release_page as page
from pixelai.color_economy import PACK_COLORS
from pixelai.release_assets import KITS, Unit, approve, find_all, fingerprint, slug, snapshot, state
from pixelai.release_files import Drawing, house, license_of, load_licenses, write_art, write_papers, zip_folder

RESULT = "release.json"
_SOLD = ("approved", "older_engine")
_SOURCES = "Folders of sprites, spec files, finished PNG or GIF files, folders of tileset, landscape, ui or effects, or a folder with many of them. NAME=PATH renames one."


def _open(units, places=None):
    """Drawings and scenes of the frozen copies, or of ``places`` when nothing is frozen yet."""
    drawings, scenes = [], []
    for unit in units:
        if unit.kind not in KITS:
            drawings.append(Drawing(unit))
        elif (unit.frozen / "shot.png").is_file():
            with Image.open(unit.frozen / "shot.png") as image:
                scenes.append((unit.name, image.convert("RGBA")))
    return drawings, scenes


class _Loose(Unit):
    """A unit whose copy lives in a temporary folder, to look at before approving."""

    @property
    def frozen(self) -> Path:
        return self.path


def preview_units(sources, output) -> dict:
    """One numbered picture of everything, for the user to say yes or no by number."""
    if Path(output).suffix.lower() != ".png":
        raise ValueError("-o must be a .png")
    units = find_all(sources)
    with TemporaryDirectory(prefix="pixelai-look-") as temporary:
        loose = []
        for unit in units:
            folder = Path(temporary) / unit.name
            folder.mkdir()
            snapshot(unit, folder)
            loose.append(_Loose(unit.name, unit.kind, folder))
        drawings, scenes = _open(loose)
        names, moving = page.look(Path(output), drawings, scenes), Path(output).with_suffix(".gif")
        alive = any(drawing.animated for drawing in drawings)
        if alive:
            page.moving_board(moving, drawings)
    paths = {unit.name: str(unit.path) for unit in units}
    return {"ok": True, "schema_version": 1, "command": "release preview", "sheet": str(Path(output).resolve()), **({"moving": str(moving.resolve())} if alive else {}),
            "pieces": [{"number": k, "name": name, "source": paths[name]} for k, name in enumerate(names, 1)],
            "next": f"Show the sheet{' and the GIF where they move' if alive else ''} to the user and ask which numbers they approve. "
                    "Then, only with those: pixelai release approve SOURCE... --said \"their words\""}


def approve_units(sources, said) -> dict:
    said = said.strip()
    if not said:
        raise ValueError("--said needs the words the user used to approve")
    units = find_all(sources)
    done = []
    for unit in units:
        approve(unit, said)
        one = {"name": unit.name, "kind": unit.kind, "copy": str(unit.frozen.resolve())}
        judged = unit.path.parent / "judge" / "state.json"
        if unit.path.name == "spec.json" and judged.is_file():
            one["judge"] = json.loads(judged.read_text(encoding="utf-8")).get("verdict", "open")
        done.append(one)
    return {"ok": True, "schema_version": 1, "command": "release approve", "said": said, "approved": done,
            "next": "Build the pack: pixelai release build SOURCE... --title \"TITLE\" -o release/"}


def status_of(sources) -> dict:
    pieces = []
    for unit in find_all(sources):
        word, why = state(unit)
        pieces.append({"name": unit.name, "kind": unit.kind, "state": word, "source": str(unit.path), **({"why": why} if why else {})})
    waiting = [one["name"] for one in pieces if one["state"] not in _SOLD]
    return {"ok": True, "schema_version": 1, "command": "release status", "ready": not waiting, "pieces": pieces,
            "next": (f"Show the user what is not approved ({', '.join(waiting)}): pixelai release preview SOURCE... -o look.png" if waiting
                     else "Everything is approved: pixelai release build SOURCE... --title \"TITLE\" -o release/")}


def _warnings(units, states, drawings, colors) -> list[str]:
    found = [f"{unit.name}: {why}" for unit, (word, why) in zip(units, states) if word == "older_engine"]
    seen = {}
    for unit in units:
        same = seen.setdefault(fingerprint(unit.frozen / "files"), unit.name)
        if same != unit.name:
            found.append(f"{same} and {unit.name} are the same drawing: a buyer will count one.")
    sizes, cells = sorted({drawing.figure for drawing in drawings}), sorted({drawing.size for drawing in drawings if drawing.character})
    if len(sizes) > 2:
        found.append(f"Sprites of {len(sizes)} sizes ({', '.join(f'{w}x{h}' for w, h in sizes)}): a set reads better with one or two.")
    if len(cells) > 1:
        whole = "x".join(str(max(side)) for side in zip(*cells))
        found.append(f"The characters come in cells of {', '.join(f'{w}x{h}' for w, h in cells)}. One cell is easier to use: pixelai act SPEC --cell {whole} for each of them, "
                     "and the user must approve the new versions.")
    if drawings and len(units) == len(drawings) and len(colors) > PACK_COLORS:
        found.append(f"{len(colors)} colors in all; packs that look like one set use up to {PACK_COLORS}. pixelai palette share gives them one palette, "
                     "and the user must approve the new versions.")
    return found


def _replaceable(output: Path) -> None:
    if output.is_file() or (output.is_dir() and any(output.iterdir()) and not (output / RESULT).is_file()):
        raise ValueError(f"{output} already has other files; choose a new folder with -o")


def build(sources, output, title, *, version="1.0", author=None, license_choice=None, summary=None, heroes=()) -> dict:
    """Write the ZIP, the cover, the screenshots and the page text. Stops if anything is not approved."""
    output, settings = Path(output), house()
    title = " ".join(title.split())
    if not slug(title):
        raise ValueError("--title needs letters or digits")
    if not re.fullmatch(r"\d+(\.\d+){0,3}", version):
        raise ValueError(f"--version {version}: use numbers and dots, e.g. 1.0")
    author = author or settings["author"]
    terms = license_of(license_choice or settings["license"], author)
    _replaceable(output)
    units = find_all(sources)
    if any(unit.path.resolve().is_relative_to(output.resolve()) for unit in units):
        raise ValueError(f"{output} holds the sprites of this pack; choose a new folder with -o")
    states = [state(unit) for unit in units]
    blocked = [f"{unit.name} ({unit.path}): {why}" for unit, (word, why) in zip(units, states) if word not in _SOLD]
    if blocked:
        raise ValueError(f"Nothing was packed: {len(blocked)} of {len(units)} pieces cannot be sold yet.\n" + "\n".join(f"- {line}" for line in blocked)
                         + "\nShow them: pixelai release preview SOURCE... -o look.png. Leave them out, or after the user says yes: pixelai release approve SOURCE... --said \"their words\"")
    drawings, scenes = _open(units)
    contents = page.contents_of(units, drawings)
    base = f"{slug(title)}-v{version}{'-DRAFT' if terms['draft'] else ''}"
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".pixelai-release-", dir=output.parent) as temporary:
        folder, ready = Path(temporary) / slug(title), Path(temporary) / "ready"
        folder.mkdir()
        ready.mkdir()
        colors = write_art(units, drawings, folder)
        write_papers(folder, title, version, author, terms, contents, drawings)
        names = zip_folder(folder, ready / f"{base}.zip")
        page.cover(ready / "cover.png", title, page.tagline(units, drawings), drawings, [scene for _, scene in scenes], heroes)
        shots = page.screenshots(ready / "screenshots", drawings, scenes)
        (ready / "page.md").write_text(page.page_text(title, contents, terms, units, drawings, shots, f"{base}.zip", summary), encoding="utf-8", newline="\n")
        result = {"ok": True, "schema_version": 1, "command": "release build", "title": title, "version": version, "ready_to_publish": not terms["draft"],
                  "zip": f"{base}.zip", "bytes": (ready / f"{base}.zip").stat().st_size, "contents": contents, "files": len(names),
                  "license": terms["name"], "cover": "cover.png", "screenshots": [f"screenshots/{name}" for name in shots], "page": "page.md",
                  "pieces": [unit.name for unit in units], "warnings": _warnings(units, states, drawings, colors)}
        if terms["draft"]:
            result["warnings"].insert(0, "The license is a draft: ask the user which one they want and build again with --license "
                                         f"{'|'.join(load_licenses())} or a text file. library/release/house.json keeps their choice for every pack.")
        (ready / RESULT).write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        if output.exists():
            shutil.rmtree(output)
        shutil.move(str(ready), str(output))
    return {**result, "folder": str(output.resolve()),
            "next": "Open cover.png and every screenshot, then give the user the folder. page.md has the text to paste and the choices of the form. "
                    "Publishing is the user's step: never upload it for them unless they ask."}


def register(sub) -> None:
    parser = sub.add_parser("release", help="Pack approved sprites for itch.io: ZIP, license, cover, screenshots and page text.",
                            description="Only what the user approved can be packed. Order: preview, approve, build. Guide: pixelai knowledge get release")
    commands = parser.add_subparsers(dest="release_command", required=True)

    def add(name, text, run, description=None):
        command = commands.add_parser(name, help=text, description=description or text)
        command.add_argument("sources", nargs="+", metavar="SOURCE", help=_SOURCES)
        command.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

        def call(args: argparse.Namespace) -> int:
            print(json.dumps(run(args), ensure_ascii=True))
            return 0

        command.set_defaults(func=call)
        return command

    look = add("preview", "Draw everything on one numbered sheet, to show the user before asking for approval.",
               lambda args: preview_units(args.sources, args.output))
    look.add_argument("-o", "--output", required=True, help="PNG to write.")

    yes = add("approve", "Record that the user approved these sprites and freeze a copy of them.", lambda args: approve_units(args.sources, args.said),
              "Run it only after the user saw these sprites and said yes. An agent never approves its own work: a clean check, critique or judge is not approval.")
    yes.add_argument("--said", required=True, metavar="WORDS", help="The words the user used to approve, quoted.")

    add("status", "Say which sprites are approved, which are not and which changed since.", lambda args: status_of(args.sources))

    make = add("build", "Write the ZIP, cover, screenshots and page text in one folder.",
               lambda args: build(args.sources, args.output, args.title, version=args.version, author=args.author, license_choice=args.license,
                                  summary=args.summary, heroes=[name for name in (args.cover or "").split(",") if name]),
               "Stops if any sprite is not approved, or was edited after it was. The files inside carry no recipe.")
    make.add_argument("-o", "--output", required=True, help="Folder to write; an earlier release there is replaced.")
    make.add_argument("--title", required=True, help="Name of the pack, on the cover, the ZIP and the page.")
    make.add_argument("--version", default="1.0", help="Version of the pack (default: 1.0).")
    make.add_argument("--license", default=None, metavar="TERMS",
                      help="commercial, credit, cc0, or a text file with your own terms. Default: the user's choice in library/release/house.json; with none, the ZIP is marked DRAFT.")
    make.add_argument("--author", default=None, help="Name on the license (default: the one in library/release/house.json).")
    make.add_argument("--summary", default=None, help="First sentence of the page.")
    make.add_argument("--cover", default=None, metavar="NAMES", help="Sprites for the cover, separated by commas (default: a few spread over the pack).")

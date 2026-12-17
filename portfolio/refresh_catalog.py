"""Refresh the inventory of tracked art without moving or duplicating assets."""

import argparse
from collections import defaultdict
from pathlib import Path, PurePosixPath
import subprocess
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CATALOG = HERE / "CATALOG.md"
ANIMATED = {".gif", ".apng", ".mp4", ".webm"}
IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".svg", ".aseprite"}


def tracked_art():
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    for name in paths.decode("utf-8").split("\0"):
        if name and PurePosixPath(name).suffix.lower() in ANIMATED | IMAGES:
            yield PurePosixPath(name)


def link(path, label):
    return f"[{label}](../{quote(path.as_posix())})"


def build_catalog():
    sections = {
        "Animations and turntables": defaultdict(list),
        "Sprites, sheets, and previews": defaultdict(list),
        "Visual test fixtures": defaultdict(list),
    }
    for path in sorted(set(tracked_art()), key=lambda p: p.as_posix().casefold()):
        if path.parts[0] == "tests":
            section = "Visual test fixtures"
        elif path.suffix.lower() in ANIMATED:
            section = "Animations and turntables"
        else:
            section = "Sprites, sheets, and previews"
        sections[section][path.parent].append(path)

    count = sum(len(files) for groups in sections.values() for files in groups.values())
    lines = [
        "# PixelAI-Tools Asset Catalog",
        "",
        "[Featured work](README.md) · [Project README](../README.md)",
        "",
        f"Browse **{count} tracked visual files** by format and collection. Each link opens",
        "the file in its existing location. No assets are duplicated here. Untracked",
        "local renders are not included.",
        "",
        "After staging new art, run `python portfolio/refresh_catalog.py` from the",
        "repository root. Use `--check` to verify that the catalog is up to date.",
    ]
    for title, groups in sections.items():
        lines.extend(("", f"## {title}"))
        for folder, paths in sorted(groups.items(), key=lambda group: group[0].as_posix().casefold()):
            label = "Repository root" if folder == PurePosixPath(".") else folder.as_posix()
            lines.extend(("", f"### {label}", ""))
            lines.extend(f"- {link(path, path.name)}" for path in paths)
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the catalog needs refreshing.")
    args = parser.parse_args()
    catalog = build_catalog()
    if args.check:
        if not CATALOG.exists() or CATALOG.read_text(encoding="utf-8") != catalog:
            parser.exit(1, "Catalog is out of date. Run python portfolio/refresh_catalog.py.\n")
    else:
        CATALOG.write_text(catalog, encoding="utf-8")


if __name__ == "__main__":
    main()

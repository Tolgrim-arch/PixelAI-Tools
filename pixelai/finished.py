"""Finished sprites on disk: which files a command was given, and what each sprite is called.

``pixelai new`` writes NAME/sprite.png, so a file name alone says nothing: the folder is the name.
"""

from __future__ import annotations

from collections import Counter
from glob import glob
from pathlib import Path
import re

PLAIN = {"sprite", "spec", "best", "now"}  # file names that say nothing about the subject
_PATTERN = re.compile(r"[*?].*\.(png|gif|json)$", re.IGNORECASE)


def with_files(argv: list[str]) -> list[str]:
    """Patterns such as */sprite.png become files here: PowerShell, cmd and calls without a shell pass them on untouched."""
    out = []
    for word in argv:
        out += (sorted(glob(word, recursive=True)) if _PATTERN.search(word) else []) or [word]
    return out


def is_helper(path: Path) -> bool:
    """Pictures that our commands draw to look at the sprites: a film, a review sheet, a showcase."""
    stem = path.stem.lower()
    return stem in {"film", "review", "lineup", "board"} or stem.endswith("-film") or "showcase" in stem


def sprites_in(folder: Path, kinds: tuple[str, ...] = (".png",)) -> list[Path]:
    """The sprites of a folder, or of its folders as ``pixelai new`` leaves them. Each one once: a GIF hides its own strip."""
    def pick(files):
        best: dict[str, Path] = {}
        for file in sorted(files):
            kind = file.suffix.lower()
            if kind in kinds and not is_helper(file) and (
                    file.stem not in best or kinds.index(kind) < kinds.index(best[file.stem].suffix.lower())):
                best[file.stem] = file
        return list(best.values())

    return pick(folder.iterdir()) or [file for inside in sorted(folder.iterdir()) if inside.is_dir() for file in pick(inside.glob("sprite.*"))]


def gather(given, kinds: tuple[str, ...] = (".png",)) -> list[Path]:
    """Files, patterns and folders as one list of files, in the order given and without repeats."""
    found: list[Path] = []
    for one in with_files([str(one) for one in given]):
        path = Path(one)
        if path.is_dir():
            inside = sprites_in(path, kinds)
            if not inside:
                raise ValueError(f"{one} has no finished sprites: it needs {' or '.join(f'NAME{kind}' for kind in kinds)}, or a folder for each one with sprite{kinds[0]}")
            found += inside
        elif _PATTERN.search(one) and not path.exists():
            raise ValueError(f"nothing matches {one}")
        else:
            found.append(path)
    return list(dict.fromkeys(found))


def name_of(path) -> str:
    """What a sprite is called: its file name, or its folder when the file name says nothing."""
    path = Path(path).resolve()
    if path.stem.lower() not in PLAIN:
        return path.stem
    folder = path.parent.parent if path.parent.name == "judge" else path.parent  # NAME/judge/best.png
    return folder.name or path.stem


def names_of(paths) -> list[str]:
    """One name for each sprite and never the same one twice: old/axe.png and new/axe.png are old-axe and new-axe."""
    paths = [Path(path).resolve() for path in paths]
    names = [name_of(path) for path in paths]
    times = Counter(names)
    names = [name if times[name] == 1 else f"{path.parent.name}-{path.stem}" for name, path in zip(names, paths)]
    taken: set[str] = set()
    for k, name in enumerate(names):
        number = 2
        while names[k] in taken:
            names[k], number = f"{name}-{number}", number + 1
        taken.add(names[k])
    return names

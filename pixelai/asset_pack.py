"""A read-only inventory of local images and their sibling metadata."""

from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager, ExitStack
import hashlib
import io
from pathlib import Path, PurePosixPath
import stat
from zipfile import BadZipFile, ZipFile
import zlib

from PIL import Image, UnidentifiedImageError

from pixelai.atlas_reader import check_size

PICTURES = {".png", ".gif", ".apng", ".webp"}
TIMING = {".json", ".ase", ".aseprite"}
_BYTE_LIMIT = 32 * 1024 * 1024
_FILE_LIMIT = 20000
_SCAN_LIMIT = 256 * 1024 * 1024


def _kind(name):
    path = PurePosixPath(name.rpartition("!")[2])
    suffix = path.suffix.lower()
    if suffix in PICTURES:
        return "image"
    if suffix in TIMING:
        return "metadata"
    if path.stem.casefold().startswith(("license", "licence", "licencia", "credit", "readme", "copying", "terms", "notice")):
        return "terms"
    return None


def valid_member(name):
    path = PurePosixPath(name)
    return (name and path.as_posix() == name and not path.is_absolute() and ".." not in path.parts
            and not any(mark in name for mark in ("\\", ":", "\x00")))


def _limited(stream, name):
    data = stream.read(_BYTE_LIMIT + 1)
    if len(data) > _BYTE_LIMIT:
        raise ValueError(f"{name} exceeds 32 MiB")
    return data


class Pack:
    """Resolve references only against members we actually saw. Never extract."""

    def __init__(self):
        self.entries = {}
        self.problems = []
        self.default = None
        self.folder = None
        self._blocked = set()
        self._count = 0
        self.siblings = defaultdict(list)

    def add(self, name, path, archive=None):
        self._count += 1
        if self._count > _FILE_LIMIT:
            raise ValueError("Narrow the input to at most 20000 files")
        if not _kind(name):
            return
        if name in self._blocked:
            return
        if name in self.entries:
            del self.entries[name]
            self._blocked.add(name)
            self.problems.append({"id": name, "reason": "duplicate member name"})
            return
        if archive is not None:
            if path.flag_bits & 1 or stat.S_ISLNK(path.external_attr >> 16) or not valid_member(path.filename):
                self.problems.append({"id": name, "reason": "unsafe or encrypted archive member"})
                return
            size = path.file_size
        else:
            size = path.stat().st_size
        if size > _BYTE_LIMIT:
            self.problems.append({"id": name, "reason": "larger than 32 MiB"})
            return
        self.entries[name] = (path, archive, size)
        self.siblings[PurePosixPath(name).with_suffix("").as_posix()].append(name)

    def read(self, name):
        if self.folder and name not in self.entries and valid_member(name) and name not in self._blocked:
            # A direct manifest can keep its texture in a subdirectory.
            path = self.folder / name
            if path.is_file() and path.resolve().is_relative_to(self.folder) and not path.is_symlink():
                self.add(name, path)
        if name not in self.entries:
            raise ValueError(f"No readable member {name!r}. Use sprite catalog to list exact IDs.")
        path, archive, _ = self.entries[name]
        try:
            with (archive.open(path) if archive else path.open("rb")) as stream:
                return _limited(stream, name)
        except (BadZipFile, RuntimeError, zlib.error, EOFError) as exc:
            raise ValueError(f"Cannot read {name}: {exc}") from exc

    def timing_for(self, name):
        base = PurePosixPath(name).with_suffix("").as_posix()
        return sorted(k for k in self.siblings[base] if k in self.entries and _kind(k) == "metadata")

    def select(self, member):
        if member is not None:
            if member not in self.entries:
                raise ValueError(f"Unknown member {member!r}. Copy the exact ID from sprite catalog.")
            return member
        if self.default is not None:
            return self.default
        images = sorted(k for k in self.entries if _kind(k) == "image")
        if len(images) == 1:
            return images[0]
        raise ValueError(f"Found {len(images)} images. Use sprite catalog and choose --member ID.")


@contextmanager
def open_pack(source):
    root = Path(source).expanduser().resolve(strict=True)
    pack = Pack()
    with ExitStack() as stack:
        archive_count = 0

        def add_zip(path, prefix):
            nonlocal archive_count
            archive_count += 1
            if archive_count > 128:
                raise ValueError("Choose a directory with at most 128 ZIP files")
            try:
                archive = stack.enter_context(ZipFile(path))
                for entry in archive.infolist():
                    if not entry.is_dir() and not entry.filename.startswith("__MACOSX/"):
                        pack.add(prefix + entry.filename, entry, archive)
            except BadZipFile as exc:
                raise ValueError(f"Invalid ZIP file: {path.name}") from exc

        if root.is_dir():
            for path in root.rglob("*"):
                if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
                    continue
                name = path.relative_to(root).as_posix()
                if path.suffix.lower() == ".zip":
                    add_zip(path, name + "!")
                else:
                    pack.add(name, path)
        elif root.suffix.lower() == ".zip":
            add_zip(root, "")
        else:
            if not root.is_file() or not _kind(root.name):
                raise ValueError("Use a folder, ZIP, PNG, GIF, WebP, APNG or sheet JSON")
            pack.default = root.name
            pack.folder = root.parent
            for path in root.parent.iterdir():
                if (path.is_file() and not path.is_symlink() and
                        (path.stem == root.stem or _kind(path.name) == "terms")):
                    pack.add(path.name, path)
        yield pack


@contextmanager
def open_image(data):
    try:
        with Image.open(io.BytesIO(data), formats=["PNG", "GIF", "WEBP"]) as image:
            check_size(image.size)
            yield image
    except UnidentifiedImageError as exc:
        raise ValueError("Not a supported or readable image") from exc
    except (Image.DecompressionBombError, SyntaxError, EOFError, zlib.error) as exc:
        raise ValueError(f"Invalid or oversized image: {exc}") from exc


def catalog(source, match=None):
    """Report portable member IDs, metadata candidates, terms and byte duplicates."""
    items, terms, digests = [], [], defaultdict(list)
    scanned = 0
    with open_pack(source) as pack:
        problems = pack.problems.copy()
        for name, (_, _, size) in sorted(pack.entries.items()):
            kind = _kind(name)
            if kind == "terms":
                terms.append(name)
                continue
            if kind != "image" or (match and match.casefold() not in name.casefold()):
                continue
            if pack.default and pack.default != name and not pack.default.lower().endswith(".json"):
                continue
            scanned += size
            if scanned > _SCAN_LIMIT:
                raise ValueError("Catalog exceeds 256 MiB. Select a subfolder or use --match.")
            try:
                data = pack.read(name)
                with open_image(data) as image:
                    row = {"id": name, "size": list(image.size), "format": image.format,
                           "bytes": size, "timing_candidates": pack.timing_for(name)}
            except (OSError, ValueError) as exc:
                problems.append({"id": name, "reason": str(exc)})
                continue
            digests[hashlib.sha256(data).digest()].append(name)
            items.append(row)
    return {"images": items, "terms_candidates": terms, "duplicates": [v for v in digests.values() if len(v) > 1],
            "skipped": sorted(problems, key=lambda p: p["id"]),
            "next": "Review the terms. Use sprite info SOURCE --member ID to inspect timing before import."}

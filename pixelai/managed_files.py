"""Plan a small project installation and preserve edits made outside PixelAI."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _target(root: Path, name: str) -> Path:
    path = root / name
    if not path.is_relative_to(root) or ".." in path.parts or path == root:
        raise ValueError(f"Invalid installation path: {name}")
    for node in (path, *path.parents):
        if node == root:
            break
        if node.is_symlink() or (hasattr(node, "is_junction") and node.is_junction()):
            raise ValueError(f"Refusing to follow an installation link: {node}")
        if node.exists() and not (node.is_file() if node == path else node.is_dir()):
            raise ValueError(f"Unexpected file or directory at {node}")
    return path


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(data)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def sync_files(root: Path, files: dict[str, bytes], receipt: str, *,
               dry_run: bool = False, force: bool = False) -> dict:
    """Check every destination before writing. Interrupted installs can be retried.

    Receipts never supply paths to write or delete. Only the caller's files do.
    """
    root = root.expanduser().resolve()
    if root.exists() and not root.is_dir():
        raise ValueError(f"Expected an installation directory: {root}")
    record = _target(root, receipt)
    old = {}
    if record.exists():
        try:
            old = json.loads(record.read_text(encoding="utf-8"))
            if not isinstance(old, dict) or not all(isinstance(v, str) for v in old.values()):
                raise ValueError
        except ValueError as exc:
            raise ValueError(f"Invalid PixelAI installation receipt: {record}") from exc

    changes = {"missing": [], "outdated": [], "conflicts": []}
    targets = {}
    hashes = {}
    for name, data in sorted(files.items()):
        path = _target(root, name)
        if path == record or path in targets:
            raise ValueError(f"Repeated installation path: {name}")
        targets[path] = data
        digest = hashes[name] = _digest(data)
        if not path.exists():
            changes["missing"].append(str(path))
        else:
            current = _digest(path.read_bytes())
            if current != digest:
                kind = "outdated" if current == old.get(name) else "conflicts"
                changes[kind].append(str(path))

    pending = [path for group in changes.values() for path in group]
    if not dry_run:
        if changes["conflicts"] and not force:
            raise ValueError(f"Local changes at {changes['conflicts'][0]}. Inspect --dry-run before using --force.")
        for path in pending:
            _write(Path(path), targets[Path(path)])
        if old != hashes:
            _write(record, (json.dumps(hashes, indent=2, sort_keys=True) + "\n").encode())
    return {"files": [str(path) for path in targets], "receipt": str(record),
            "current": not pending or not dry_run, **changes}

"""Portable review evidence: a versioned report and its PNG, never an approval."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
from shutil import copyfileobj
from tempfile import TemporaryDirectory

from pixelai import __version__

PREVIEW = "review.png"
REPORT = "report.json"
SCHEMA = 1


def _fingerprint(path):
    digest = sha256()
    size = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
            size += len(block)
    return {"sha256": digest.hexdigest(), "size_bytes": size}


@contextmanager
def stage_preview(directory):
    """Render in a disposable directory; validation errors leave no bundle."""
    destination = Path(directory).absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError("Preview bundle output directory already exists")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".pixelai-preview-", dir=destination.parent) as temporary:
        yield Path(temporary) / PREVIEW, destination


def publish_preview(staged_image, destination, report):
    image = {"path": PREVIEW, **_fingerprint(staged_image)}
    bundle = {"schema_version": SCHEMA, "kind": "workflow_preview", "pixelai_version": __version__,
              "image": image, "report": REPORT}
    portable = {**report, "artifact": PREVIEW, "bundle": bundle}
    encoded = json.dumps(portable, indent=2, ensure_ascii=True, allow_nan=False) + "\n"

    # mkdir is exclusive, even if another preview used the same destination
    # while this one was rendering. Publish the report only after the image.
    destination.mkdir()
    created = []
    try:
        png = destination / PREVIEW
        with staged_image.open("rb") as source, png.open("xb") as target:
            created.append(png)
            copyfileobj(source, target)
        manifest = destination / REPORT
        with manifest.open("x", encoding="utf-8", newline="\n") as target:
            created.append(manifest)
            target.write(encoded)
    except BaseException:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        try:
            destination.rmdir()
        except OSError:
            pass
        raise
    return {**portable, "artifact": str(png.resolve()), "bundle_directory": str(destination.resolve()),
            "report_path": str(manifest.resolve())}


def verify_preview(directory):
    """Check the packaged PNG matches its report. Do not load source recipes."""
    root = Path(directory).resolve()
    report, image = root / REPORT, root / PREVIEW
    if any(path.is_symlink() or not path.is_file() for path in (report, image)):
        raise ValueError("Preview bundle requires regular report.json and review.png files")
    record = json.loads(report.read_text(encoding="utf-8"))
    if not isinstance(record, dict) or record.get("artifact") != PREVIEW:
        raise ValueError("Invalid preview report: artifact must be review.png")
    candidate = record.get("bundle")
    if (not isinstance(candidate, dict) or type(candidate.get("schema_version")) is not int
            or candidate["schema_version"] != SCHEMA or candidate.get("kind") != "workflow_preview"
            or candidate.get("report") != REPORT):
        raise ValueError("Unsupported preview bundle format")
    meta = candidate.get("image")
    if (not isinstance(meta, dict) or meta.get("path") != PREVIEW
            or not isinstance(meta.get("sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", meta["sha256"])
            or type(meta.get("size_bytes")) is not int or meta["size_bytes"] <= 0):
        raise ValueError("Invalid preview image fingerprint in report.json")
    if record.get("approved") is not False or record.get("visual_review") != "pending":
        raise ValueError("A preview report must not claim artistic approval")
    for flag in ("outline_check_passed", "edge_only_passed"):
        if flag in record and type(record[flag]) is not bool:
            raise ValueError(f"Invalid preview check result: {flag}")
    if _fingerprint(image) != {key: meta[key] for key in ("sha256", "size_bytes")}:
        raise ValueError("review.png does not match the fingerprint in report.json")
    checks = {key: record[key] for key in ("outline_check_passed", "edge_only_passed") if key in record}
    return {"ok": True, "schema_version": SCHEMA, "integrity": "verified",
            "artifact": str(image), "report_path": str(report), "checks": checks,
            "visual_review": "pending", "approved": False}


def register(sub):
    check = sub.add_parser("verify-preview", help="Check that a portable review package still matches its report.")
    check.add_argument("directory", help="Existing directory produced by workflow preview --bundle.")
    check.add_argument("--json", action="store_true", help="Emit a machine-readable result and errors.")

    def run(args):
        result = verify_preview(args.directory)
        if args.json:
            print(json.dumps(result))
        else:
            print(f"Preview integrity verified: {result['artifact']}. Visual review is still pending.")
        return 0

    check.set_defaults(func=run)

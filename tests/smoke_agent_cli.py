"""CI smoke: use the installed executable, not PYTHONPATH or a mocked renderer."""
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image


def main():
    exe = shutil.which("pixelai")
    if not exe:
        raise RuntimeError("Install PixelBot before running its installed-command smoke test")
    source = Path(__file__).resolve().parents[1] / "samples/manzana/manzana-v5.json"
    with TemporaryDirectory(prefix="pixelbot agent ") as directory:
        root = Path(directory)

        def call(*args, **options):
            return subprocess.run([exe, *map(str, args)], cwd=root, capture_output=True,
                                  text=True, encoding="utf-8", timeout=30, **options)

        command = json.loads(call("commands", "workflow", "preview", "--json", check=True).stdout)["command"]
        output = next(p for p in command["arguments"] if p["name"] == "output")
        flag = next(f for f in output["flags"] if f.startswith("--"))
        args = (*command["path"], source)
        missing = call(*args, "--json")
        assert missing.returncode == 2 and not missing.stdout
        assert json.loads(missing.stderr)["error_code"] == "invalid_arguments"
        report = json.loads(call(*args, flag, "proof sheet.png", "--fresh", "--profile", "item", "--json",
                                 check=True).stdout)
        proof = root / "proof sheet.png"
        assert Path(report["artifact"]) == proof.resolve() and report["approved"] is False
        with Image.open(proof) as sprite:
            assert sprite.format == "PNG" and sprite.width > 100
        pack = json.loads(call(*args, "--bundle", "review bundle", "--fresh", "--json", check=True).stdout)
        saved = Path(pack["bundle_directory"])
        moved = saved.with_name("moved bundle")
        saved.rename(moved)
        proof = json.loads(call("workflow", "verify-preview", moved.name, "--json", check=True).stdout)
        assert proof["integrity"] == "verified" and proof["approved"] is False
        print("Installed PixelBot: discovered command, parsed a JSON error, rendered, and verified a moved bundle.")


if __name__ == "__main__":
    main()

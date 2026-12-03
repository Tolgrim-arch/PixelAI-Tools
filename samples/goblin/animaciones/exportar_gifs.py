"""Export the Goblin README gallery from the published atlases and manifests."""
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image, ImageSequence

from pixelai.canvas import Canvas
from pixelai.exporter import export_gif


ROOT = Path(__file__).resolve().parent
SCALE = 4
ATLAS_NAMES = ("goblin-idle", "goblin-idle-agresivo", "goblin-walk", "goblin-acciones", "goblin-muerte-estallido")


def export_gallery():
    destination = ROOT / "gifs"
    destination.mkdir(exist_ok=True)
    for name in ATLAS_NAMES:
        manifest = json.loads((ROOT / f"{name}-manifest.json").read_text(encoding="utf-8"))
        path = ROOT / manifest["texture"]
        if sha256(path.read_bytes()).hexdigest() != manifest["texture_sha256"]:
            raise ValueError(f"PNG does not match its manifest: {path.name}")
        frame_index = {record["id"]: record for record in manifest["frames"]}
        with Image.open(path) as image:
            atlas = image.convert("RGBA")
        for clip, spec in manifest["clips"].items():
            frames = []
            durations = []
            for frame_id in spec["frames"]:
                record = frame_index[frame_id]
                x, y, w, h = record["rect"]
                if (w, h) != (32, 32):
                    raise ValueError(f"Expected 32x32 frames: {clip}")
                tile = atlas.crop((x, y, x + w, y + h))
                tile = tile.resize((w * SCALE, h * SCALE), Image.Resampling.NEAREST)
                frame = Canvas(*tile.size)
                rgba = iter(tile.tobytes())
                frame.pixels = list(zip(rgba, rgba, rgba, rgba, strict=True))
                frames.append(frame)
                durations.append(record["duration_ms"])
            # Loop independently for review; the game still uses manifest loop flags.
            out = export_gif(frames, destination / f"{clip}.gif", durations_ms=durations)
            with Image.open(out) as gif:
                decoded = [(fr.convert("RGBA").tobytes(), fr.info["duration"])
                           for fr in ImageSequence.Iterator(gif)]
            expected = [(bytes(channel for pixel in frm.pixels for channel in pixel), ms)
                        for frm, ms in zip(frames, durations, strict=True)]
            if decoded != expected:
                raise ValueError(f"GIF did not preserve every frame/timing: {clip}")
            print(f"{out.name}: {len(frames)} frames / {sum(durations)} ms")


if __name__ == "__main__":
    export_gallery()

"""Stateless document adapters shared by Studio previews and exports."""
import base64
import io
from pathlib import Path

from PIL import Image

from pixelai.runner import run_frames
from pixelai.studio.api import canvas_to_data_url
from pixelai.stack_render import render_stack_angle
from pixelai.stack_rig import render_rig_angle_from_manifest


def image_url(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def decode_image(value):
    image = Image.open(io.BytesIO(base64.b64decode(value.split(",", 1)[1])))
    return image.convert("RGBA")


def preview(payload):
    if payload.get("mode") == "stack" and payload.get("manifest"):
        count = max(1, min(64, int(payload.get("frames", 1))))
        images = [render_rig_angle_from_manifest(payload["manifest"],
                  angle_deg=float(payload.get("yaw", 35)) + index * 360 / count,
                  part_angles=payload.get("part_angles") or {},
                  squash=float(payload.get("squash", .5)), spacing=float(payload.get("spacing", 1)))
                  for index in range(count)]
        return {"images": [image_url(image) for image in images], "width": images[0].width, "height": images[0].height}
    if payload.get("mode") == "stack":
        strip = decode_image(payload["image"])
        count = max(1, min(64, int(payload.get("frames", 1))))
        images = [render_stack_angle(strip, int(payload["slices"]),
                  angle_deg=float(payload.get("yaw", 35)) + index * 360 / count,
                  squash=float(payload.get("squash", .5)), spacing=float(payload.get("spacing", 1)))
                  for index in range(count)]
        return {"images": [image_url(image) for image in images], "width": images[0].width, "height": images[0].height}
    frames, names = run_frames(payload["spec"])
    return {"images": [canvas_to_data_url(frame) for frame in frames], "names": names,
            "width": frames[0].width, "height": frames[0].height}


def export_document(payload):
    images = [decode_image(value) for value in payload["images"]]
    if not images:
        raise ValueError("Document needs at least one frame")
    kind = payload.get("kind", "png")
    path = Path(payload["path"])
    path.parent.mkdir(parents=True, exist_ok=True)
    if kind == "gif":
        durations = payload.get("durations") or max(20, int(payload.get("duration", 100)))
        if isinstance(durations, list) and len(durations) != len(images):
            raise ValueError("Frame durations must match the image count")
        images[0].save(path, format="GIF", save_all=True, append_images=images[1:],
                       duration=durations, loop=0, disposal=2)
    elif kind == "sheet":
        sheet = Image.new("RGBA", (images[0].width * len(images), images[0].height))
        for index, image in enumerate(images):
            sheet.paste(image, (index * images[0].width, 0))
        sheet.save(path, format="PNG")
    elif kind == "png":
        images[int(payload.get("frame", 0))].save(path, format="PNG")
    else:
        raise ValueError("Expected png, gif or sheet")
    return {"exported": str(path)}

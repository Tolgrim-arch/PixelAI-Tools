import base64
import io

from PIL import Image

from pixelai.studio.documents import preview, export_document, image_url
from pixelai.studio.suite_api import SuiteState


def test_source_preview_and_lossless_export(tmp_path):
    result = preview({"spec": {"width": 16, "height": 16, "style": "lineless", "ops": [
        {"op": "rect", "x": 2, "y": 2, "w": 4, "h": 4, "color": "#ff8800"}]}})
    path = tmp_path / "frame.png"
    export_document({"images": result["images"], "path": str(path)})
    assert Image.open(path).convert("RGBA").getpixel((3, 3)) == (255, 136, 0, 255)


def test_stack_preview_keeps_size_across_angles():
    strip = Image.new("RGBA", (32, 8), (100, 150, 80, 255))
    sizes = []
    for yaw in (0, 35, 90, 180):
        result = preview({"mode": "stack", "image": image_url(strip), "slices": 4, "yaw": yaw})
        sizes.append((result["width"], result["height"]))
    assert len(set(sizes)) == 1


def test_voxel_undo_restores_geometry():
    state = SuiteState()
    before = state.snapshot()
    state.checkpoint()
    state.edit_voxel({"bone": "arm_r", "x": 30, "y": 30, "z": 30, "color": 1})
    changed = state.snapshot()
    state.undo()
    assert state.snapshot() == before
    state.undo(redo=True)
    assert state.snapshot() == changed

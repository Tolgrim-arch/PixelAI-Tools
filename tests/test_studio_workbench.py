import pytest

from pixelai.studio.suite_api import SuiteState
from pixelai.studio.workbench import edit_workbench


def test_voxel_stroke_is_one_undo_and_rejects_partial_failure():
    state = SuiteState()
    before = state.snapshot()
    edit_workbench(state, {"bone": "head", "operations": [
        {"type": "paint", "coord": [20, 0, 10], "value": 1},
        {"type": "paint", "coord": [21, 0, 10], "value": 1}]})
    assert len(state.history) == 1
    assert (21, 0, 10) in state.skeleton.get_bone("head").voxels
    state.undo()
    assert state.snapshot() == before
    with pytest.raises(ValueError):
        edit_workbench(state, {"bone": "head", "operations": [
            {"type": "paint", "coord": [20, 0, 10], "value": 1},
            {"type": "unknown"}]})
    assert state.snapshot() == before


def test_rig_creation_binding_joint_edit_and_cycle_validation():
    state = SuiteState()
    coordinate = next(iter(state.skeleton.get_bone("head").voxels))
    value = state.skeleton.get_bone("head").voxels[coordinate]
    edit_workbench(state, {"action": "create_bone", "bone": "hat", "parent": "head",
                           "joint": [0, 0, 20], "tail": [0, 0, 24]})
    edit_workbench(state, {"action": "assign", "bone": "hat", "selection": [{"bone": "head", "coord": coordinate}]})
    assert state.skeleton.get_bone("hat").voxels[coordinate] == value
    assert coordinate not in state.skeleton.get_bone("head").voxels
    edit_workbench(state, {"action": "update_bone", "bone": "hat", "parent": "head",
                           "joint": [1, 0, 20], "tail": [1, 0, 24]})
    before = state.snapshot()
    with pytest.raises(ValueError):
        edit_workbench(state, {"action": "update_bone", "bone": "head", "parent": "hat",
                               "joint": [0, 0, 14], "tail": [0, 0, 20]})
    assert state.snapshot() == before
    edit_workbench(state, {"action": "delete_bone", "bone": "hat", "target": "head"})
    assert state.skeleton.get_bone("head").voxels[coordinate] == value


def test_empty_model_box_fill_mirror_and_preview():
    state = SuiteState()
    edit_workbench(state, {"action": "new"})
    assert state.render_frame({"rest_pose": True})["image"].startswith("data:image/png")
    edit_workbench(state, {"bone": "modelo", "operations": [
        {"type": "box", "coord": [1, 0, 0], "end": [2, 1, 1], "value": 1},
        {"type": "mirror", "axis": "x"}]})
    assert len(state.skeleton.get_bone("modelo").voxels) == 16
    edit_workbench(state, {"bone": "modelo", "operations": [{"type": "fill", "coord": [1, 0, 0], "value": 2}]})
    assert state.skeleton.get_bone("modelo").voxels[(2, 1, 1)] == 2


def test_workbench_project_round_trip_preserves_new_rig():
    state = SuiteState()
    edit_workbench(state, {"action": "color", "color": "#ce5678"})
    snapshot = state.snapshot()
    restored = SuiteState()
    restored.restore(snapshot)
    assert restored.snapshot() == snapshot
    edit_workbench(restored, {"action": "import", "document": state.skeleton.pose_to_model().to_dict()})
    assert restored.skeleton.bones[0].voxels


def test_equipped_objects_become_editable_voxel_parts():
    state = SuiteState()
    state.equip_item("sword")
    edit_workbench(state, {"action": "convert_items"})
    part = state.skeleton.get_bone("objeto_sword")
    assert part and part.voxels and part.parent
    assert not state.skeleton.attached_items
    coordinate = next(iter(part.voxels))
    edit_workbench(state, {"bone": part.name, "operations": [{"type": "erase", "coord": coordinate}]})
    assert coordinate not in state.skeleton.get_bone(part.name).voxels
    assert state.render_frame({"rest_pose": True})["image"].startswith("data:image/png")


def test_rest_pose_ignores_animation_overrides_and_rename_preserves_keys():
    state = SuiteState()
    first = state.render_frame({"rest_pose": True})
    second = state.render_frame({"rest_pose": True, "pose_overrides": {"head": {"rz": 90}}})
    assert first["image"] == second["image"]
    bone = state.skeleton.get_bone("arm_r")
    edit_workbench(state, {"action": "update_bone", "bone": bone.name, "new_name": "brazo",
                           "parent": bone.parent, "joint": bone.joint, "tail": bone.tail})
    assert state.skeleton.get_bone("forearm_r").parent == "brazo"
    assert any("brazo" in frame.bones for frame in state.clip.keyframes)

"""Transactional geometry and skeleton operations for the visual workbench."""
from copy import deepcopy
import math

from pixelai.voxel.editor import VoxelEditor
from pixelai.voxel.model import VoxelLayer, VoxelModel
from pixelai.voxel.skeleton import Bone, VoxelSkeleton, VoxelAnimationClip
from pixelai.voxel.ramps import ramp_from_color, decode_voxel_value, encode_voxel_value


def edit_workbench(state, payload):
    skeleton = deepcopy(state.skeleton)
    clip = deepcopy(state.clip)
    action = payload.get("action", "voxels")
    name = str(payload.get("bone", ""))
    bone = skeleton.get_bone(name)
    if action == "import":
        data = payload["document"]
        if data.get("format") == "pixelai.voxel_skeleton.v1":
            skeleton = VoxelSkeleton.from_dict(data)
        else:
            model = VoxelModel.from_dict(data)
            skeleton = VoxelSkeleton(name="Modelo importado", palette=model.palette,
                bones=[Bone(name=layer.id, voxels=dict(layer.voxels)) for layer in model.layers if layer.visible])
            if not skeleton.bones:
                skeleton.bones = [Bone(name="modelo")]
    elif action == "color":
        if len(skeleton.palette.ramps) >= 64:
            raise ValueError("La paleta admite un máximo de 64 materiales")
        skeleton.palette.ramps.append(ramp_from_color(str(payload["color"]), name="Color " + str(len(skeleton.palette.ramps) + 1)))
    elif action == "new":
        skeleton.name = "modelo_nuevo"
        skeleton.bones = [Bone(name="modelo")]
        skeleton.attached_items = {}
    elif action == "convert_items":
        for socket, item in list(skeleton.attached_items.items()):
            parent = next((part for part in skeleton.bones if part.name == socket or part.socket_name == socket), None)
            if parent is None:
                raise ValueError("El objeto necesita una articulación de destino")
            item_name = "objeto_" + item.name
            if skeleton.get_bone(item_name):
                raise ValueError("Este objeto ya tiene una parte editable")
            offset = len(skeleton.palette.ramps)
            if item.palette:
                if offset + len(item.palette.ramps) > 64:
                    raise ValueError("El objeto supera el límite de materiales")
                skeleton.palette.ramps.extend(item.palette.ramps)
            voxels = {}
            for coordinate, value in item.voxels.items():
                destination = tuple(round(v - item.grip[i] + parent.tail[i]) for i, v in enumerate(coordinate))
                ramp, shade = decode_voxel_value(value)
                voxels[destination] = encode_voxel_value(ramp + offset, shade) if item.palette else value
            skeleton.bones.append(Bone(name=item_name, parent=parent.name, joint=parent.tail,
                                       tail=(parent.tail[0], parent.tail[1], parent.tail[2] + 2),
                                       voxels=voxels, part_group="item:" + item.name))
            del skeleton.attached_items[socket]
    elif action == "remove_item":
        removed = {part.name: part.parent for part in skeleton.bones if part.part_group == "item:" + payload["item"]}
        for part in skeleton.bones:
            if part.parent in removed:
                part.parent = removed[part.parent]
        skeleton.bones = [part for part in skeleton.bones if part.part_group != "item:" + payload["item"]]
    elif action == "create_bone":
        if not name or bone:
            raise ValueError("Escribe un nombre de hueso nuevo y único")
        skeleton.bones.append(Bone(name=name, parent=payload.get("parent") or None,
                                   joint=tuple(payload["joint"]), tail=tuple(payload["tail"])))
    elif action in {"update_bone", "delete_bone"}:
        if bone is None:
            raise ValueError("Selecciona un hueso existente")
        if action == "delete_bone":
            target = skeleton.get_bone(str(payload.get("target", "")))
            if target is None or target is bone:
                raise ValueError("Selecciona otro hueso para conservar los vóxeles")
            target.voxels.update(bone.voxels)
            for child in skeleton.bones:
                if child.parent == name:
                    child.parent = bone.parent
            skeleton.bones.remove(bone)
        else:
            bone.parent = payload.get("parent") or None
            bone.joint = tuple(float(v) for v in payload["joint"])
            bone.tail = tuple(float(v) for v in payload["tail"])
            new_name = str(payload.get("new_name", name)).strip()
            if not new_name or (new_name != name and skeleton.get_bone(new_name)):
                raise ValueError("El nombre del hueso debe ser único y no estar vacío")
            if new_name != name:
                bone.name = new_name
                for child in skeleton.bones:
                    if child.parent == name:
                        child.parent = new_name
                for keyframe in clip.keyframes:
                    if name in keyframe.bones:
                        keyframe.bones[new_name] = keyframe.bones.pop(name)
                if name in skeleton.attached_items:
                    skeleton.attached_items[new_name] = skeleton.attached_items.pop(name)
    elif action == "assign":
        if bone is None:
            raise ValueError("Selecciona el hueso de destino")
        for entry in payload.get("selection", []):
            source = skeleton.get_bone(entry["bone"])
            coordinate = tuple(int(v) for v in entry["coord"])
            if source is not None and coordinate in source.voxels:
                bone.voxels[coordinate] = source.voxels.pop(coordinate)
    elif action == "voxels":
        if bone is None:
            raise ValueError("Selecciona una parte para editar")
        model = VoxelModel(palette=skeleton.palette,
                           layers=[VoxelLayer(id=name, voxels=dict(bone.voxels))])
        editor = VoxelEditor(model, name)
        for operation in payload.get("operations", []):
            kind = operation["type"]
            coordinate = tuple(int(v) for v in operation.get("coord", [0, 0, 0]))
            if any(abs(v) > 128 for v in coordinate):
                raise ValueError("El área de edición admite coordenadas entre -128 y 128")
            value = int(operation.get("value", 1))
            if kind in {"paint", "repaint", "fill", "box"}:
                skeleton.palette.resolve_color(value)
            if kind == "paint":
                editor.paint(*coordinate, value)
            elif kind == "erase":
                editor.erase(*coordinate)
            elif kind == "repaint":
                editor.repaint(*coordinate, value)
            elif kind == "fill":
                if editor.eyedropper(*coordinate):
                    editor.flood_fill(*coordinate, value)
            elif kind == "box":
                end = tuple(int(v) for v in operation["end"])
                if any(abs(v) > 128 for v in end) or math.prod(abs(a - b) + 1 for a, b in zip(coordinate, end)) > 32768:
                    raise ValueError("La caja es demasiado grande")
                editor.box(*coordinate, *end, value)
            elif kind == "mirror":
                editor.mirror(operation.get("axis", "x"))
            else:
                raise ValueError("Herramienta desconocida")
        bone.voxels = dict(editor.model.layers[0].voxels)
    else:
        raise ValueError("Acción desconocida")

    names = {item.name for item in skeleton.bones}
    for item in skeleton.bones:
        if item.parent and item.parent not in names:
            raise ValueError("El hueso padre no existe")
        visited = {item.name}
        parent = item.parent
        while parent:
            if parent in visited:
                raise ValueError("Un hueso no puede depender de sí mismo o de sus descendientes")
            visited.add(parent)
            parent = skeleton.get_bone(parent).parent
        if len(item.joint) != 3 or len(item.tail) != 3 or not all(math.isfinite(float(v)) for v in (*item.joint, *item.tail)):
            raise ValueError("La articulación requiere tres coordenadas válidas")
    state.checkpoint()
    state.skeleton = skeleton
    state.clip = clip
    if action in {"new", "import"}:
        state.clip = VoxelAnimationClip(name="mi_animacion")
        state.current_frame = 0
    return state.get_state_payload()

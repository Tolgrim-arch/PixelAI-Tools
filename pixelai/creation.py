"""Explicit constraints for original small sprites, checked before rendering."""

PRIMITIVES = {"pixel", "line", "stroke", "rect", "circle", "ellipse", "bezier", "polygon", "fill", "grid", "assembly", "stamp"}

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["subject", "appearance", "lighting", "grounded"],
    "properties": {
        "subject": {"type": "string", "minLength": 1},
        "appearance": {"enum": ["solid", "flat", "ethereal", "emissive"]},
        "lighting": {"enum": ["none", "directional"]},
        "grounded": {"type": "boolean"},
    },
}


def check_creation(spec):
    if "creation" not in spec:
        return
    config = spec["creation"]
    fields = set(SCHEMA["required"])
    if not isinstance(config, dict) or set(config) != fields:
        raise ValueError("creation requires exactly subject, appearance, lighting, grounded")
    if not isinstance(config["subject"], str) or not config["subject"].strip():
        raise ValueError("creation.subject must describe the requested asset")
    if config["appearance"] not in SCHEMA["properties"]["appearance"]["enum"]:
        raise ValueError("creation.appearance must be solid, flat, ethereal or emissive")
    if config["lighting"] not in ("none", "directional") or type(config["grounded"]) is not bool:
        raise ValueError("creation requires explicit lighting and a boolean grounded")
    if spec.get("fresh") is not True:
        raise ValueError("Original creation requires fresh:true")
    if type(spec.get("width")) is not int or spec["width"] not in (16, 32, 64) or spec.get("height") != spec["width"]:
        raise ValueError("Original creation requires a native 16x16, 32x32 or 64x64 canvas")
    if spec.get("style") != "lineless" or spec.get("auto_pad", False):
        raise ValueError("Original creation requires style:lineless and auto_pad:false; draw deliberate edges inside the canvas")
    if config["appearance"] in ("flat", "ethereal", "emissive") and config["lighting"] != "none":
        raise ValueError("Flat, ethereal and emissive creation uses lighting:none; author intentional color clusters directly")

    def visit(value, path):
        if isinstance(value, dict):
            if "extends" in value or "style_ref" in value or "style_profile" in value:
                raise ValueError(f"{path}: original creation cannot inherit existing artwork or style recipes")
            if value.get("post") or value.get("fx"):
                raise ValueError(f"{path}: original creation forbids automatic post/FX; finish native pixels explicitly")
            if "op" in value and value["op"] not in PRIMITIVES:
                raise ValueError(f"{path}: {value['op']} is not an original drawing primitive; do not substitute a preset for the brief")
            for field in ("shadow", "bevel", "recessed", "outline"):
                if value.get(field):
                    raise ValueError(f"{path}.{field}: automatic surface effects are forbidden in original creation")
            for key, child in value.items():
                visit(child, f"{path}.{key}")
        elif isinstance(value, list):
            for i, child in enumerate(value):
                visit(child, f"{path}[{i}]")
    visit(spec, "spec")

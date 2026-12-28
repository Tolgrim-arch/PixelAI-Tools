"""What the skills tell an agent to run exists, renders, and keeps the size and the steps the user asked for."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import re
import shlex

import pytest

from pixelai.cli import build_parser
from pixelai.runner import run_frames

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["agent-quickstart", "characters-and-motion", "characters-in-four-directions", "color-and-light", "composition", "dungeons", "faces-and-figures", "landscapes", "terrain", "tile-seams"]
GUIDES = [ROOT / "SKILL.md", *sorted((ROOT / "skills").glob("*/SKILL.md")), *(ROOT / f"docs/{page}.md" for page in PAGES)]
PLACES = ["tilesets", "foliage-nature", "buildings-topdown"]
BODIES = ["characters-enemies", "characters-topdown", "characters-platformer", "characters-iso", "creatures-topdown", "articulated-rig", "portraits"]
FENCE = re.compile(r"```(\w*)\n(.*?)```", re.DOTALL)


def _name(path):
    return path.parent.name if path.name == "SKILL.md" else path.stem


def _calls(text):
    """The words of every pixelai call of a guide. UPPERCASE words stand for a value of the reader."""
    lines = [line for kind, block in FENCE.findall(text) if kind in ("sh", "bash") for line in block.replace("\\\n", " ").splitlines()]
    lines += re.findall(r"`((?:python -m )?pixelai [^`\n]+)`", FENCE.sub("", text))
    for line in lines:
        words = shlex.split(line.replace("python -m pixelai", "pixelai"), comments=True)
        if words[:1] == ["pixelai"] and not any(re.search(r"[<>|\[\]]|\.\.\.", word) for word in words):
            yield ["1" if re.fullmatch("[A-Z]+", word) else word for word in words[1:]]


def _wrong(words):
    """What an agent would read after copying a call, or None. A mention such as `pixelai workflow preview` may leave arguments out."""
    parser, left = build_parser(), list(words)
    while left and not left[0].startswith("-") and (group := next((action for action in parser._actions if isinstance(action, argparse._SubParsersAction)), None)):
        if left[0] not in group.choices:
            return f"no command {left[0]!r}"
        parser = group.choices[left.pop(0)]
    unknown = [word for word in left if re.match("--[a-z]", word) and word.partition("=")[0] not in parser._option_string_actions]
    if unknown:
        return f"no flag {unknown[0]}"
    said = io.StringIO()
    try:
        with redirect_stderr(said), redirect_stdout(io.StringIO()):
            parser.parse_args(left)
    except SystemExit as stop:
        if stop.code and "arguments are required" not in said.getvalue():
            return said.getvalue().strip().splitlines()[-1]
    return None


@pytest.mark.parametrize("path", GUIDES, ids=_name)
def test_every_command_of_a_guide_exists(path):
    broken = [f"pixelai {' '.join(words)}: {why}" for words in _calls(path.read_text(encoding="utf-8")) if (why := _wrong(words))]
    assert not broken


@pytest.mark.parametrize("name", BODIES)
def test_examples_of_characters_render_at_a_size_we_sell(name):
    for kind, block in FENCE.findall((ROOT / f"skills/pixelai-{name}/SKILL.md").read_text(encoding="utf-8")):
        if kind == "json" and '"width"' in block:
            spec = json.loads(block)
            frames, _ = run_frames(spec)
            assert not [warning for frame in frames for warning in frame.warnings]
            assert max(spec["width"], spec["height"]) <= 32


@pytest.mark.parametrize("name", BODIES)
def test_skills_of_characters_keep_the_limit_and_the_steps(name):
    text = (ROOT / f"skills/pixelai-{name}/SKILL.md").read_text(encoding="utf-8")
    assert not re.findall(r"\b(?:48|64|96|128)x(?:48|64|96|128|80|144|160)\b", text), "a sprite is 16x16, or 32x32 at most"
    for step in ("pixelai plan", "pixelai check", "pixelai judge"):
        assert step in text, f"the {name} skill skips {step}"
    if name != "portraits":
        assert "film.png" in text and "characters-and-motion" in text


@pytest.mark.parametrize("name", PLACES)
def test_skills_of_places_build_from_cells_and_judge(name):
    text = (ROOT / f"skills/pixelai-{name}/SKILL.md").read_text(encoding="utf-8")
    for step in ("pixelai check", "pixelai judge", "What the user has rejected" if name != "buildings-topdown" else "rejects"):
        assert step in text, f"the {name} skill skips {step}"
    for kind, block in FENCE.findall(text):
        if kind == "json" and '"width"' in block:
            spec = json.loads(block)
            frames, _ = run_frames(spec)
            assert not [warning for frame in frames for warning in frame.warnings]
            assert max(spec["width"], spec["height"]) <= 32 or {op["op"] for op in spec["ops"]} <= {"terrain", "scenery"}, "bigger things are built from cells"


@pytest.mark.parametrize("path", GUIDES, ids=_name)
def test_links_of_a_guide_open(path):
    for target in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", path.read_text(encoding="utf-8")):
        if "://" not in target:
            assert (path.parent / target).exists(), f"{path.name} links to {target}"

"""Street buildings: generators that make a whole building's timber from one spec, not a room.

The room generators (bower/timber.py) build a Bower from its plan graph and roof. These build
the buildings round a park, each from a short spec with a "type":

    basket    a tower of flats inside one woven shell, a ring at every floor (bower/basket.py)
    clt_block a calm CLT block of flats wearing a Bower facade of bent timber, with plants (bower/clt_block.py)
    banyan    flats over shops carried by one timber tree, trunks below and hanging roots from a crown (bower/banyan.py)

Each generator returns (members, joints, report): the same Member and Joint objects the rooms
use, so the same checks (laps, bends, clearances) and the same Blender builder apply.

A generator's module may also define preview_faces(spec, members, report), returning the parts of
the building that are not timber members (panels, slabs, glass, leaves) as (corners, rgb) faces, so
scripts/street_preview.py can draw the whole building. Faces are culled when they face away, so a
face to be seen from both sides is given twice, once in each winding.

Pure Python (no bpy).
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

from .topology import DesignError

GENERATORS = {
    "basket": ("bower.basket", "build_basket"),
    "clt_block": ("bower.clt_block", "build_clt_block"),
    "banyan": ("bower.banyan", "build_banyan"),
}


def build(spec: dict):
    """Build one street building from its spec: (members, joints, report)."""
    kind = spec.get("type")
    if kind not in GENERATORS:
        raise DesignError(f"unknown building type {kind!r}; known: {', '.join(sorted(GENERATORS))}")
    module, name = GENERATORS[kind]
    return getattr(importlib.import_module(module), name)(spec)


def preview_faces(spec: dict, members, report) -> list:
    """The building's other faces for drawing, or none if its generator draws only timber."""
    module, _ = GENERATORS[spec["type"]]
    draw = getattr(importlib.import_module(module), "preview_faces", None)
    return list(draw(spec, members, report)) if draw else []


def load(path) -> dict:
    """A spec from a JSON file."""
    return json.loads(Path(path).read_text(encoding="utf-8"))

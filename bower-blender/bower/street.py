"""Street buildings: generators that make a whole building's timber from one spec, not a room.

The room generators (bower/timber.py) build a Bower from its plan graph and roof. These build
the buildings round a park, each from a short spec with a "type":

    arcade    a street front of pointed arches with a woven barrel vault over the walk (bower/arcade.py)
    basket    a tower of flats inside one woven shell, a ring at every floor (bower/basket.py)

Each generator returns (members, joints, report): the same Member and Joint objects the rooms
use, so the same checks (laps, bends, clearances) and the same Blender builder apply.

Pure Python (no bpy).
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

from .topology import DesignError

GENERATORS = {
    "arcade": ("bower.arcade", "build_arcade"),
    "basket": ("bower.basket", "build_basket"),
}


def build(spec: dict):
    """Build one street building from its spec: (members, joints, report)."""
    kind = spec.get("type")
    if kind not in GENERATORS:
        raise DesignError(f"unknown building type {kind!r}; known: {', '.join(sorted(GENERATORS))}")
    module, name = GENERATORS[kind]
    return getattr(importlib.import_module(module), name)(spec)


def load(path) -> dict:
    """A spec from a JSON file."""
    return json.loads(Path(path).read_text(encoding="utf-8"))

"""Twelve Bowers for steering: the six-bay meadow room, symmetric, then made asymmetric by its design parameters only.

    cd bower-blender
    python -I -B studies/ring-tilt/variants.py            write every variant's design.json and check it builds
    python -I -B studies/ring-tilt/variants.py v05 v08    only these

The base is design/six_bay_meadow.json (the room behind the later collages: opened piers, slim arches) set on level
ground, so that the options differ only in their form: its piers' foot levels and its training lines are left out.
Every variant is a change to that design's parameters, through the same generator; nothing is warped afterwards.

The south bay (R1.B1) is the front: the elevation looks at it from the south. Bearings are compass bearings, 0 north,
90 east. The new controls are the ring tilts (crown.tilt, shape.lantern_tilt, a bay's hoop_tilt_deg, see
bower/envelope.py and bower/timber.py); the rest (an off-centre crown, arches of different heights) the design file
could always say, but the panel could not.

For each variant this writes studies/ring-tilt/<id>/design.json and, in studies/ring-tilt/variants.json, its label and
what the pure-Python build found: members, joints, joints marked for review, and collisions between members that are
not jointed. The milled meshes and the renders are made in Blender by render.py.
"""
import copy
import json
from collections import Counter
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))

from bower import topology as T  # noqa: E402
from bower.joints import find_joints, joint_summary  # noqa: E402
from bower.timber import build_design_timber, clearances  # noqa: E402

BASE = REPO / "design" / "six_bay_meadow.json"
# compass bearing each bay faces, from the base design's pier ring (piers at -120, -60, 0, 60, 120, 180 degrees round from east)
FACING = {"R1.B1": 180, "R1.B2": 120, "R1.B3": 60, "R1.B4": 0, "R1.B5": 300, "R1.B6": 240}


def base() -> dict:
    design = T.load(BASE)
    design["note"] = "Ring-tilt study: design/six_bay_meadow.json on level ground, without its training lines. See studies/ring-tilt/variants.py."
    for pier in design["rooms"][0]["piers"]:
        pier.pop("foot_z_m", None)
    design["timber"].pop("training_lines", None)
    return design


def toward(deg: float) -> tuple:
    """A plan unit vector toward a compass bearing."""
    return math.sin(math.radians(deg)), math.cos(math.radians(deg))


# --- the changes a variant is made of -------------------------------------------------------------


def crown_tilt(deg, facing):
    return lambda room: room["crown"].update(tilt={"deg": deg, "toward_deg": facing})


def lantern_tilt(deg, facing):
    return lambda room: room["shape"].update(lantern_tilt={"deg": deg, "toward_deg": facing})


def crown_off(metres, bearing):
    def change(room):
        x, y = toward(bearing)
        room["crown"]["centre_m"] = [round(metres * x, 4), round(metres * y, 4)]

    return change


def lift(metres, bearing, add=0.0):
    """Arches higher on the side facing `bearing` and lower opposite, by up to `metres`, following the cosine of the angle off it."""

    def change(room):
        for bay in room["bays"]:
            off = math.radians(FACING[bay["id"]] - bearing)
            bay["apex_height_m"] = round(bay["apex_height_m"] + add + metres * math.cos(off), 3)

    return change


def rising(lowest, step, start="R1.B1"):
    """Arches that climb bay by bay round the ring, counter-clockwise from `start`."""

    def change(room):
        ids = [bay["id"] for bay in room["bays"]]
        first = ids.index(start)
        for k in range(len(ids)):
            T.get_bay(room, ids[(first + k) % len(ids)])["apex_height_m"] = round(lowest + step * k, 3)

    return change


def hoops(deg, bays=None):
    def change(room):
        for bay in room["bays"]:
            if bays is None or bay["id"] in bays:
                bay["hoop_tilt_deg"] = deg

    return change


VARIANTS = [
    ("v01", "symmetric", "Baseline: the meadow room on level ground", "Six equal bays, arches 4.6 m, a level crown ring 6.3 m up.", []),
    ("v02", "gentle", "Crown ring tilted 8 degrees toward the front", "The ring is 0.14 m lower over the front bay than over the back.", [crown_tilt(8, 180)]),
    ("v03", "gentle", "Crown ring tilted 15 degrees toward the front", "The oculus looks out over the entrance.", [crown_tilt(15, 180)]),
    ("v04", "gentle", "Hoops turned 20 degrees, every bay the same way round", "Each hoop runs deeper into the room at its east-going end: a slow pinwheel behind the arches.", [hoops(20)]),
    ("v05", "gentle", "Crown 0.8 m off centre toward the back, ring tilted 12 degrees toward the front", "The lantern sits back and its ring turns to face the way in.", [crown_off(0.8, 0), crown_tilt(12, 180)]),
    ("v06", "bold", "The front lifts: front arch 0.8 m higher, the back 0.8 m lower", "Lantern base tilted 6 degrees and crown ring 12 degrees with it, rising to the front.", [lift(0.8, 180), lantern_tilt(6, 0), crown_tilt(12, 0)]),
    ("v07", "bold", "Leaning toward a view to the south-west", "Crown 0.8 m toward it, crown ring tilted 18 degrees to face it, the arch facing it 0.7 m higher.", [crown_off(0.8, 225), crown_tilt(18, 225), lift(0.7, 240)]),
    ("v08", "bold", "One side lifted: the east arches 0.9 m higher, the west 0.9 m lower", "Lantern base tilted 8 degrees and crown ring 14 degrees, both rising to the east.", [lift(1.0, 90), lantern_tilt(8, 270), crown_tilt(14, 270)]),
    ("v09", "bold", "Arches rising round the ring, 4.0 to 5.5 m bay by bay", "Crown ring tilted 12 degrees toward the lowest arch; hoops turned 12 degrees the same way round.", [rising(4.0, 0.3), crown_tilt(12, 180), hoops(12)]),
    ("v10", "bold", "A hood: crown 1.3 m toward the back, its ring tilted 22 degrees to face the front", "The back arches 0.6 m higher; the lantern base tilted 6 degrees down to the front.", [crown_off(1.3, 0), crown_tilt(22, 180), lift(0.6, 0), lantern_tilt(6, 180)]),
    ("v11", "bold", "Opening to the front: front arch 6.0 m, back arch 4.0 m", "Lantern base tilted 10 and crown ring 20 degrees, rising to the front; the front bay's hoops turned 12 degrees.", [lift(1.0, 180, add=0.4), lantern_tilt(10, 0), crown_tilt(20, 0), hoops(12, {"R1.B1"})]),
    ("v12", "bold", "Crown ring alone at the limit: tilted 30 degrees toward the front", "Everything else as the baseline: how far the ring alone can go.", [crown_tilt(30, 180)]),
]


def make(variant) -> dict:
    vid, band, title, detail, changes = variant
    design = base()
    room = design["rooms"][0]
    for change in changes:
        change(room)
    design["note"] = f"Ring-tilt study {vid} ({band}): {title}. {detail} " + design["note"]
    T.validate(design)
    return design


def check(design: dict) -> dict:
    """Build the timber and its joints without Blender, and say what was found."""
    started = time.time()
    members, joints, collisions = 0, [], []
    for group in build_design_timber(design):
        members += len(group["members"])
        joints += find_joints(group["members"], design["timber"])[0]
        collisions += clearances(group["members"])["collisions"]
    summary = joint_summary(joints)
    return {
        "members": members,
        "joints": summary,
        "joints_to_review": sum(1 for j in joints if j.review),
        "review_reasons": dict(sorted(Counter(j.review for j in joints if j.review).items())),
        "collisions": [f"{c['a']} x {c['b']} ({c['gap_m']} m)" for c in collisions],
        "seconds": round(time.time() - started, 1),
    }


def main(only) -> None:
    record_path = HERE / "variants.json"
    record = json.loads(record_path.read_text(encoding="utf-8")) if record_path.exists() else {}
    for variant in VARIANTS:
        vid, band, title, detail, _ = variant
        if only and vid not in only:
            continue
        entry = {"band": band, "title": title, "detail": detail}
        try:
            design = make(variant)
            folder = HERE / vid
            folder.mkdir(exist_ok=True)
            (folder / "design.json").write_text(json.dumps(design, indent=2) + "\n", encoding="utf-8", newline="\n")
            entry["build"] = check(design)
        except Exception as error:  # a variant that cannot be built is reported, not hidden
            entry["error"] = f"{type(error).__name__}: {error}"
        record[vid] = entry
        found = entry.get("build", {})
        print(vid, entry.get("error") or f"{found['members']} members, {found['joints']['joints']} joints, {found['joints_to_review']} to review, {len(found['collisions'])} collisions, {found['seconds']} s")
    record_path.write_text(json.dumps(dict(sorted(record.items())), indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(set(sys.argv[1:]))

"""Ring tilt and arch lean are additive: every design that names neither, or names them at 0, builds exactly as before.

    python tests/test_ring_tilt.py            check
    python tests/test_ring_tilt.py --write    record the fingerprints (only ever at the commit before tilt)

The fingerprints in tests/fixtures/tilt0_fingerprints.json were written from the code as it stood before ring
tilt was added (main at 641ca40). Each is a sha256 over every member's centreline at full float precision (each
anchor, both handles, the depth axis, the end cuts) and every joint row. A design with no tilt must reproduce
them bit for bit, and so must the same design with every tilt written in as 0. A tilt of a thousandth of a degree
must change them, so the check is known to be able to fail.

No Blender needed.
"""
import copy
import hashlib
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import topology as T  # noqa: E402
from bower.envelope import Roof  # noqa: E402
from bower.joints import find_joints, joint_rows  # noqa: E402
from bower.timber import build_design_timber  # noqa: E402

FIXTURE = REPO / "tests" / "fixtures" / "tilt0_fingerprints.json"
DESIGNS = ["design.json", "design/six_bay_radial.json", "design/six_bay_meadow.json", "design/two_rooms.json"] + [
    f"../releases/{name}/design.json" for name in ("six-bay-v1", "six-bay-radial-v1", "six-bay-radial-v2", "six-bay-meadow-v2")
]


def fingerprint(design: dict) -> str:
    digest = hashlib.sha256()
    for group in build_design_timber(design):
        for m in group["members"]:
            digest.update(repr((m.id, m.family, m.width, m.depth, m.nodes, m.end_cut, m.start_cut)).encode())
            for a in m.path.anchors:
                digest.update(repr((a.co, a.handle_left, a.handle_right, a.depth_axis)).encode())
        for row in joint_rows(find_joints(group["members"], design["timber"])[0]):
            digest.update(repr(sorted(row.items())).encode())
    return digest.hexdigest()


def with_zero_tilt(design: dict) -> dict:
    """The same design with every tilt control written in, at 0."""
    new = copy.deepcopy(design)
    for room in new["rooms"]:
        room["crown"]["tilt"] = {"deg": 0.0, "toward_deg": 37.0}
        room["shape"]["lantern_tilt"] = {"deg": 0.0, "toward_deg": 211.0}
        for bay in room["bays"]:
            bay["hoop_tilt_deg"] = 0.0
            bay["arch_lean_deg"] = 0.0
    return new


def test_no_tilt_and_zero_tilt_rebuild_bit_for_bit():
    recorded = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert sorted(recorded) == sorted(DESIGNS)
    for name in DESIGNS:
        design = T.load(REPO / name)
        assert fingerprint(design) == recorded[name], f"{name}: changed with no tilt"
        assert fingerprint(with_zero_tilt(design)) == recorded[name], f"{name}: changed with tilt 0"


def test_the_identity_check_can_fail():
    """A thousandth of a degree, on each control in turn, must move the fingerprint."""
    name = "design/six_bay_radial.json"
    recorded = json.loads(FIXTURE.read_text(encoding="utf-8"))[name]
    base = T.load(REPO / name)
    for nudge in (
        lambda room: room["crown"].update(tilt={"deg": 0.001, "toward_deg": 0.0}),
        lambda room: room["shape"].update(lantern_tilt={"deg": 0.001, "toward_deg": 0.0}),
        lambda room: room["bays"][0].update(hoop_tilt_deg=0.001),
        lambda room: room["bays"][0].update(arch_lean_deg=0.001),
        lambda room: room["bays"][3].update(arch_lean_deg=-0.001),
    ):
        design = copy.deepcopy(base)
        nudge(design["rooms"][0])
        assert fingerprint(design) != recorded


def test_a_tilted_crown_ring_lies_in_its_tilted_plane():
    """The top ring of a crown tilted 12 degrees to face south: highest to the north, lowest to the south,
    by the radius times tan 12, and every point on one plane."""
    design = T.load(REPO / "design/six_bay_radial.json")
    room = design["rooms"][0]
    room["crown"]["tilt"] = {"deg": 12.0, "toward_deg": 180.0}
    roof = Roof(room)
    r, z0 = room["crown"]["radius_m"], room["floor_z_m"] + room["crown"]["height_m"]
    rise = r * math.tan(math.radians(12.0))
    for k in range(36):
        bearing = 2.0 * math.pi * k / 36
        p = roof.on_lantern(bearing, 1.0)[0]
        assert abs(p[2] - (z0 + (p[1] - room["crown"]["centre_m"][1]) * math.tan(math.radians(12.0)))) < 1e-9
    north = roof.on_lantern(math.pi / 2.0, 1.0)[0][2]
    south = roof.on_lantern(-math.pi / 2.0, 1.0)[0][2]
    assert abs(north - (z0 + rise)) < 1e-9 and abs(south - (z0 - rise)) < 1e-9
    # the lantern's base ring and the arches are where they were
    flat = Roof(T.load(REPO / "design/six_bay_radial.json")["rooms"][0])
    for k in range(12):
        bearing = 2.0 * math.pi * k / 12
        assert roof.on_lantern(bearing, 0.0)[0] == flat.on_lantern(bearing, 0.0)[0]
        assert roof.rim(bearing)[:2] == flat.rim(bearing)[:2]


def test_a_tilted_hoop_runs_further_in_at_one_leg():
    design = T.load(REPO / "design/six_bay_radial.json")
    flat = {m.id: m for g in build_design_timber(design) for m in g["members"]}
    design["rooms"][0]["bays"][0]["hoop_tilt_deg"] = 8.0
    tilted = {m.id: m for g in build_design_timber(design) for m in g["members"]}
    assert set(flat) == set(tilted)
    bay = design["rooms"][0]["bays"][0]["id"]
    moved = [i for i in flat if flat[i].path.anchors != tilted[i].path.anchors]
    assert f"{bay}.hoop0" in moved and f"{bay}.hoop1" in moved
    assert not [i for i in moved if ".hoop" in i and not i.startswith(bay + ".")], "only that bay's hoops move"


def test_tilts_past_their_limits_are_refused_and_the_panel_sets_one():
    from bower import controls as C

    base = T.load(REPO / "design/six_bay_radial.json")
    for where, key, value in (("crown", "tilt", {"deg": T.CROWN_TILT_MAX_DEG + 0.1, "toward_deg": 0}), ("shape", "lantern_tilt", {"deg": -1.0}), ("shape", "lantern_tilt", 7.0)):
        design = copy.deepcopy(base)
        design["rooms"][0][where][key] = value
        try:
            T.validate(design)
        except T.DesignError:
            continue
        raise AssertionError(f"{where}.{key} = {value} was accepted")
    design = copy.deepcopy(base)
    design["rooms"][0]["bays"][2]["hoop_tilt_deg"] = -T.HOOP_TILT_MAX_DEG - 1
    try:
        T.validate(design)
        raise AssertionError("a hoop tilt past its limit was accepted")
    except T.DesignError:
        pass
    tilted = C.adjust(C.adjust(base, "R1", "crown_tilt", 12.0), "R1", "crown_tilt_toward", 180.0)
    assert tilted["rooms"][0]["crown"]["tilt"] == {"deg": 12.0, "toward_deg": 180.0}
    assert C.values(tilted, "R1")["crown_tilt"] == 12.0 and C.values(base, "R1")["crown_tilt"] == 0.0


def test_a_leaned_arch_moves_out_above_its_springs_only():
    """An arch leaned 12 degrees out: its apex stands out by the lean over its rise (less the ease), its legs below
    the springs and the other bays' arches are where they were, and the roof starts on it."""
    from bower.envelope import build_envelope, check_envelope

    base = T.load(REPO / "design/six_bay_radial.json")
    upright = {m.id: m for g in build_design_timber(base) for m in g["members"]}
    design = copy.deepcopy(base)
    room = design["rooms"][0]
    bay = room["bays"][0]
    bay["arch_lean_deg"] = 12.0
    leaned = {m.id: m for g in build_design_timber(design) for m in g["members"]}
    _, _, outward, _ = T.chord_frame(room, bay)
    rise = bay["apex_height_m"] - room["shape"]["pier_height_m"]
    reach = math.tan(math.radians(12.0)) * (rise - T.LEAN_EASE_M / 2.0)
    for side in "LR":
        before, after = upright[f"{bay['id']}.arch.{side}"].path, leaned[f"{bay['id']}.arch.{side}"].path
        moved = [after.anchors[-1].co[k] - before.anchors[-1].co[k] for k in range(3)]
        assert abs(moved[0] - outward[0] * reach) < 1e-9 and abs(moved[1] - outward[1] * reach) < 1e-9 and abs(moved[2]) < 1e-9
        assert after.anchors[0].co == before.anchors[0].co and after.anchors[1].co == before.anchors[1].co  # the leg to the spring
    for other in room["bays"][1:]:
        assert leaned[f"{other['id']}.arch.L"].path.anchors == upright[f"{other['id']}.arch.L"].path.anchors
    env = build_envelope(room, design["sampling"])
    assert check_envelope(env)["ok"]
    roof = Roof(room)
    rim = roof.rim(roof.spine.locate(T.leaned_apex(room, bay))[0])
    assert abs(rim[1] - (room["floor_z_m"] + bay["apex_height_m"])) < 0.02  # the roof's edge over the apex is the leaned apex


def test_a_lean_past_its_limit_or_on_a_shared_arch_is_refused():
    design = T.load(REPO / "design/six_bay_radial.json")
    design["rooms"][0]["bays"][0]["arch_lean_deg"] = T.ARCH_LEAN_MAX_DEG + 0.5
    try:
        T.validate(design)
        raise AssertionError("a lean past its limit was accepted")
    except T.DesignError:
        pass
    joined = T.load(REPO / "design/two_rooms.json")
    portal = next(bay for room in joined["rooms"] for bay in room["bays"] if bay["type"] == "portal")
    portal["arch_lean_deg"] = 5.0
    try:
        T.validate(joined)
        raise AssertionError("a lean on a shared arch was accepted")
    except T.DesignError:
        pass


if __name__ == "__main__":
    if "--write" in sys.argv:
        FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE.write_text(json.dumps({name: fingerprint(T.load(REPO / name)) for name in DESIGNS}, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {FIXTURE}")
        raise SystemExit(0)
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")

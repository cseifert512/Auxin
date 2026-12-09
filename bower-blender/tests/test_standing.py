"""The rough standing check (bower/standing.py): the solver against closed forms, then a real structure.

    python tests/test_standing.py

Needs numpy and scipy, no Blender. Every closed form is the Timoshenko beam's (bending, shear
with the rectangle's 5/6, and stretch where the member carries a force along it), since the
solver counts all three; each is met to four figures (a share of 5e-5) or better. The last tests
read releases/crossed-willows-v1 and releases/trial-grove-stop1 and are passed over where those
folders are not there; they never write to them.
"""
from __future__ import annotations

import math
import os
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import notes as N  # noqa: E402
from bower import standing, structure  # noqa: E402
from bower.book import read as read_book  # noqa: E402
from bower.standing import Frame, StandingError  # noqa: E402

RELEASES = REPO.parent / "releases"
WILLOWS = RELEASES / "crossed-willows-v1"
GROVE = RELEASES / "trial-grove-stop1"
BOOK = read_book(standing.BOOK_PATH)
MAT = standing.material(BOOK)
E, G = MAT["E"], MAT["G"]
KAPPA = standing.SHEAR_SHAPE
FOUR_FIGURES = 5e-5
FIXED, PIN = (True,) * 6, (True,) * 3 + (False,) * 3
WEIGHTLESS = dict(MAT, rho=0.0)
# the crossing of R.A and R.B, measured once by hand (the nearest points of the two curves, to a millimetre) and written here
WILLOWS_MEETING = [{"id": "MT.R.A.R.B.1", "between": [{"line": "R.A", "at_m": 2.524}, {"line": "R.B", "at_m": 2.524}], "at": [1.2, 0.0, 2.21], "gap_m": -0.11, "angle_deg": 68.0, "over_m": 0.09, "word": "crossing"}]


def near(got: float, want: float, share: float = FOUR_FIGURES) -> None:
    assert abs(got - want) <= share * abs(want), f"{got!r} is not {want!r} to a share of {share:g} (off by {abs(got - want) / abs(want):.2e})"


def chain(frame: Frame, points, width_axis, b: float, h: float, line: str) -> list:
    idx = [frame.node(p, line, k) for k, p in enumerate(points)]
    for i, j in zip(idx, idx[1:]):
        frame.beam(i, j, width_axis, b, h, line)
    return idx


def straight(frame: Frame, start, end, count: int, width_axis, b: float, h: float, line: str = "L") -> list:
    start, end = np.asarray(start, float), np.asarray(end, float)
    return chain(frame, [start + (end - start) * k / count for k in range(count + 1)], width_axis, b, h, line)


# --- closed forms ---------------------------------------------------------------------------


def test_cantilever_tip_load_both_axes_and_turned():
    L, b, h, P = 3.0, 0.1, 0.3, 1000.0
    A, Iy, Iz = b * h, b * h**3 / 12, h * b**3 / 12  # Iy about the width axis (bends through the depth), Iz about the depth axis
    deep = L**3 / (3 * E * Iy) + L / (KAPPA * G * A)  # tip shift per newton through the depth
    wide = L**3 / (3 * E * Iz) + L / (KAPPA * G * A)  # and through the width
    for turn_deg in (0.0, 90.0, 30.0):
        c, s = math.cos(math.radians(turn_deg)), math.sin(math.radians(turn_deg))
        ey = np.array([0.0, c, s])  # the width axis, turned about the cantilever's own length (x)
        ez = np.cross([1.0, 0.0, 0.0], ey)  # the depth axis
        f = Frame()
        idx = straight(f, (0, 0, 0), (L, 0, 0), 10, ey, b, h)
        f.push(idx[-1], (0.0, 0.0, -P))
        out = standing.solve(f, WEIGHTLESS, True, {idx[0]: FIXED})
        assert out.stands and not out.loose_lines
        load = np.array([0.0, 0.0, -P])
        want = ey * (load @ ey) * wide + ez * (load @ ez) * deep
        got = out.shifts[idx[-1], :3]
        for k in (1, 2):
            if abs(want[k]) > 1e-12:
                near(got[k], want[k])
        assert abs(got[0]) < 1e-9 and np.linalg.norm(got - want) <= FOUR_FIGURES * np.linalg.norm(want)
        near(math.hypot(out.ends[0, 4], out.ends[0, 5]), P * L)  # the moment at the root, whichever way the section faces
    # a load across the width, the section square
    f = Frame()
    idx = straight(f, (0, 0, 0), (L, 0, 0), 10, (0, 1, 0), b, h)
    f.push(idx[-1], (0.0, P, 0.0))
    out = standing.solve(f, WEIGHTLESS, True, {idx[0]: FIXED})
    near(out.shifts[idx[-1], 1], P * wide)
    near(abs(out.ends[0, 5]), P * L)


def test_simply_supported_under_its_own_weight():
    L, b, h = 4.0, 0.1, 0.24
    A, Iy = b * h, b * h**3 / 12
    w = MAT["rho"] * MAT["g"] * A
    f = Frame()
    idx = straight(f, (0, 0, 0), (L, 0, 0), 8, (0, 1, 0), b, h)
    held = {idx[0]: (True, True, True, True, False, False), idx[-1]: (False, True, True, False, False, False)}
    out = standing.solve(f, MAT, True, held)
    assert out.stands
    mid = idx[4]
    near(-out.shifts[mid, 2], 5 * w * L**4 / (384 * E * Iy) + w * L**2 / (8 * KAPPA * G * A))
    near(abs(out.ends[3, 10]), w * L**2 / 8)  # the moment at midspan
    assert abs(out.shifts[idx[-1], 0]) < 1e-12  # nothing pulls along it, so the roller end does not slide


def test_right_angle_frame():
    H, L, b, h, P = 2.5, 2.0, 0.1, 0.2, 2000.0
    A, I = b * h, b * h**3 / 12
    want = P * L**3 / (3 * E * I) + P * L / (KAPPA * G * A) + P * L**2 * H / (E * I) + P * H / (E * A)
    # one corner point shared by both members
    f = Frame()
    col = straight(f, (0, 0, 0), (0, 0, H), 10, (0, 1, 0), b, h, "post")
    beam = [col[-1]] + [f.node((L * k / 8, 0, H), "beam", k) for k in range(1, 9)]
    for i, j in zip(beam, beam[1:]):
        f.beam(i, j, (0, 1, 0), b, h, "beam")
    f.push(beam[-1], (0, 0, -P))
    out = standing.solve(f, WEIGHTLESS, True, {col[0]: FIXED})
    near(-out.shifts[beam[-1], 2], want)
    near(abs(out.ends[0, 4]), P * L)  # the moment at the foot
    # the same, the corner two points joined stiff: the joint gives the same answer
    f2 = Frame()
    col = straight(f2, (0, 0, 0), (0, 0, H), 10, (0, 1, 0), b, h, "post")
    beam = straight(f2, (0, 0, H), (L, 0, H), 8, (0, 1, 0), b, h, "beam")
    f2.joints.append((col[-1], beam[0]))
    f2.push(beam[-1], (0, 0, -P))
    near(-standing.solve(f2, WEIGHTLESS, True, {col[0]: FIXED}).shifts[beam[-1], 2], want)
    # and joined by a pin it is a mechanism: the beam swings about the corner
    pinned = standing.solve(f2, WEIGHTLESS, False, {col[0]: FIXED})
    assert not pinned.stands and pinned.how == "falls" and pinned.free_lines == ["beam"]


def test_quarter_circle_arch():
    R, b, h, P, count = 3.0, 0.1, 0.2, 1000.0, 400
    A, Iy, Iz, J = b * h, b * h**3 / 12, h * b**3 / 12, standing.torsion_constant(b, h)
    pts = [(R * math.cos(t), 0.0, R * math.sin(t)) for t in np.linspace(0.0, math.pi / 2, count + 1)]
    # fixed at (R, 0, 0), free at the crown (0, 0, R); its width across the plane of the arch, so it bends in its plane through its depth
    common = P * R * math.pi / (4 * E * A) + P * R * math.pi / (4 * KAPPA * G * A)
    cases = {
        0: ((P, 0, 0), P * R**3 * (3 * math.pi / 4 - 2) / (E * Iy) + common, 4),
        2: ((0, 0, P), P * R**3 * math.pi / (4 * E * Iy) + common, 4),
        1: ((0, P, 0), P * R**3 * math.pi / (4 * E * Iz) + P * R**3 * (3 * math.pi / 4 - 2) / (G * J) + P * R * math.pi / (2 * KAPPA * G * A), None),
    }
    for way, (force, want, moment_k) in cases.items():
        f = Frame()
        idx = chain(f, pts, (0, 1, 0), b, h, "arch")
        f.push(idx[-1], force)
        out = standing.solve(f, WEIGHTLESS, True, {idx[0]: FIXED})
        near(out.shifts[idx[-1], way], want)
        if moment_k is not None:
            near(abs(out.ends[0, moment_k]), P * R)  # the moment at the fixed end
    # out of its plane the fixed end carries a bend of P R and a twist of P R: together a moment of P R root 2, whichever way the first short chord is taken to face
    near(float(np.linalg.norm(out.ends[0, 3:6])), P * R * math.sqrt(2.0))


def test_a_pair_of_pinned_bars_is_a_mechanism():
    b, h = 0.1, 0.1
    f = Frame()
    one = straight(f, (0, 0, 0), (1, 0, 0), 4, (0, 1, 0), b, h, "bar.1")
    two = straight(f, (1, 0, 0), (2, 0, 0), 4, (0, 1, 0), b, h, "bar.2")
    f.joints.append((one[-1], two[0]))
    f.push(one[-1], (0, 0, -1000.0))
    held = {one[0]: PIN, two[-1]: PIN}
    out = standing.solve(f, WEIGHTLESS, False, held)
    assert not out.stands and out.how == "falls" and out.free_lines == ["bar.1", "bar.2"], out
    # joined stiff, the two are one beam on two pins: it stands, and is only loose, free to spin about its own length
    stiff = standing.solve(f, WEIGHTLESS, True, held)
    assert stiff.stands and stiff.loose_lines == ["bar.1", "bar.2"]
    near(-stiff.shifts[one[-1], 2], 1000.0 * 2.0**3 / (48 * E * b * h**3 / 12) + 1000.0 * 2.0 / (4 * KAPPA * G * b * h))


def test_loads_must_say_their_standing():
    if not WILLOWS.exists():
        print("    passed over: no crossed-willows-v1")
        return
    s = structure.read(WILLOWS)
    for load, words in (
        ({"line": "R.A", "at_m": 3.6, "force_n": [0, 0, -500]}, "how far it is to be trusted"),
        ({"line": "R.A", "at_m": 3.6, "force_n": [0, 0, -500], "standing": {"status": "hearsay", "source": "x"}}, "how far it is to be trusted"),
        ({"line": "R.Z", "per_m_n": [0, 0, -50], "standing": {"status": "guess", "source": "x"}}, "not 'R.Z'"),
        ({"line": "R.A", "at_m": 9.0, "force_n": [0, 0, -500], "standing": {"status": "guess", "source": "x"}}, "at_m is a distance along R.A"),
    ):
        try:
            standing.check(s, WILLOWS_MEETING, [load])
        except StandingError as error:
            assert words in str(error), error
        else:
            raise AssertionError(f"{load} was not refused")


def test_the_book():
    for key in standing.FIGURES:
        figure = BOOK.get(key)
        assert figure.source and not figure.read  # nothing in it was opened: no download was allowed
        assert figure.status == ("guess" if key == "timber.class" else "book"), key


def test_crossed_willows_four_cases():
    if not WILLOWS.exists():
        print("    passed over: no crossed-willows-v1")
        return
    s = structure.read(WILLOWS)
    a, b = (next(m for m in s.lines if m.id == k) for k in ("R.A", "R.B"))
    assert np.linalg.norm(np.subtract(a.path.station_at(2.524).point, b.path.station_at(2.524).point)) < 0.002  # the meeting written by hand is where the two cross
    checks, found, paint = standing.check(s, WILLOWS_MEETING)
    assert checks[0]["id"] == standing.CHECK and checks[0]["lines"]["fine"] == checks[0]["lines"]["costs"] == 0
    assert all(n["says"] in ("no", "unknown") for n in found)
    assert standing.SIEVE in found[0]["text"] and all("not an engineer's check" in n["text"] for n in found)
    assert all(len(n["text"]) < 600 and len(n["more"]) == 4 for n in found)  # short, with the four cases one sentence each in more
    assert any("not looked at" in m.lower() and "buckling" in m for m in checks[0]["more"]) and "guess" in checks[0]["more"][0]
    cases = {(c["joints"], c["feet"]): c for c in found[0]["figures"]["cases"]}
    # on pinned feet the pair tips over about the line between its feet, joined stiff or not; held at the feet it stands either way
    assert not cases["stiff", "pinned"]["stands"] and cases["stiff", "pinned"]["how"] == "topples"
    assert not cases["pinned", "pinned"]["stands"] and cases["pinned", "pinned"]["how"] == "topples"
    assert cases["stiff", "fixed"]["stands"] and cases["pinned", "fixed"]["stands"]
    assert found[0]["says"] == "unknown"  # it stands in some case, and well under the strength: which says nothing more
    assert set(paint) == {"R.A", "R.B"} and set("".join(p["says"] for p in paint.values())) <= {"u", "n"}
    print("    crossed-willows-v1, under its own weight:")
    for key, c in cases.items():
        if c["stands"]:
            print(f"      {key}: stands; moves {c['move']['m'] * 1000:.2f} mm at {c['move']['line']} {c['move']['at_m']:.2f} m; bending {c['stress']['n_per_mm2']:.3f} N/mm2 ({c['stress']['share_of_strength'] * 100:.2f}% of strength) at {c['stress']['line']} {c['stress']['at_m']:.2f} m")
        else:
            print(f"      {key}: {c['how']}; {', '.join(c['falls_lines'])}")
    # a big weight at the top of one rib: the check can say no
    heavy = [{"line": "R.A", "at_m": a.path.length, "force_n": [0.0, 0.0, -40000.0], "standing": {"status": "guess", "source": "a test of the check, not a load anyone expects"}}]
    _, found, paint = standing.check(s, WILLOWS_MEETING, heavy)
    assert found[0]["says"] == "no", found[0]["text"]
    assert "n" in paint["R.A"]["says"]


def test_every_case_falling_says_no():
    if not WILLOWS.exists():
        print("    passed over: no crossed-willows-v1")
        return
    s = structure.read(WILLOWS)
    s.feet = []  # nothing holds it up at all
    checks, found, paint = standing.check(s, WILLOWS_MEETING)
    assert found[0]["says"] == "no" and checks[0]["lines"]["no"] == 2
    assert all(set(p["says"]) == {"n"} for p in paint.values())


def upright(name, x, z0, z1, y=0.0, width=0.08, depth=0.1):
    """A straight upright timber from height z0 to z1, its depth facing along x."""
    from bower.centreline import Anchor, BezierPath
    from bower.member import Member

    a, b = (x, y, z0), (x, y, z1)
    third = (z1 - z0) / 3.0
    anchors = [Anchor(a, (x, y, z0 - third), (x, y, z0 + third), (1.0, 0.0, 0.0)), Anchor(b, (x, y, z1 - third), (x, y, z1 + third), (1.0, 0.0, 0.0))]
    return Member(name, "primary", width, depth, BezierPath(anchors))


def foot(line, x, y=0.0):
    return {"id": f"{line}.foot", "line": line, "end": "start", "at_m": [x, y, 0.0], "detail": None}


def test_stated_bound_joins_posts():
    # two posts 10 mm apart (centres 0.09 m, each 0.08 m across), each on its own foot
    s = structure.Structure("two-posts", [upright("P1", 0.0, 0.0, 3.0, depth=0.08), upright("P2", 0.09, 0.0, 3.0, depth=0.08)], feet=[foot("P1", 0.0), foot("P2", 0.09)])
    push = [{"line": "P1", "at_m": 3.0, "force_n": [500.0, 0.0, 0.0], "standing": {"status": "guess", "source": "a test of the check"}}]
    _, alone, _ = standing.check(s, [], push)
    cases = {(c["joints"], c["feet"]): c for c in alone[0]["figures"]["cases"]}
    assert not cases["stiff", "pinned"]["stands"] and not cases["pinned", "pinned"]["stands"]  # alone, a post on a pin falls
    assert alone[0]["figures"]["joined_to_nothing"] == ["P1", "P2"] and "2 of 2 lines are joined to no other timber" in alone[0]["text"]
    s.meetings = [{"id": "MT.1", "joins": [{"line": "P1", "at_m": 2.0}, {"line": "P2", "at_m": 2.0}], "what": "bound", "over_m": 1.0}]
    assert len(standing._joined_pairs(s, [])) == 6  # every 0.2 m over the metre bound
    _, bound, _ = standing.check(s, [], push)
    cases_b = {(c["joints"], c["feet"]): c for c in bound[0]["figures"]["cases"]}
    assert bound[0]["figures"]["joined_to_nothing"] == [] and bound[0]["figures"]["joints"] == {"drawn": 0, "stated": 1, "found": 0}
    assert cases_b["stiff", "fixed"]["move"]["m"] < 0.5 * cases["stiff", "fixed"]["move"]["m"]  # bound, the pair bend as one about the line between them
    # but two pinned feet are a hinge along the line between them: bound stiff, the pair still tips over that line
    assert not cases_b["stiff", "pinned"]["stands"]
    # a third post off that line, bound to both, and on pinned feet the three stand with stiff joints
    s3 = structure.Structure("three-posts", [upright("P1", 0.0, 0.0, 3.0, depth=0.08), upright("P2", 0.09, 0.0, 3.0, depth=0.08), upright("P3", 0.045, 0.0, 3.0, y=0.078, depth=0.08)],
                             feet=[foot("P1", 0.0), foot("P2", 0.09), foot("P3", 0.045, 0.078)])
    s3.meetings = [{"id": f"MT.{k}", "joins": [{"line": a, "at_m": 2.0}, {"line": b, "at_m": 2.0}], "what": "bound", "over_m": 1.0} for k, (a, b) in enumerate((("P1", "P2"), ("P2", "P3"), ("P1", "P3")), 1)]
    _, three, _ = standing.check(s3, [], push)
    cases_3 = {(c["joints"], c["feet"]): c for c in three[0]["figures"]["cases"]}
    assert cases_3["stiff", "pinned"]["stands"], three[0]["text"]  # (pinned at six points each, even pinned joints hold them)
    assert cases_3["pinned", "pinned"]["stands"]
    # a stated joint and a found one at the same place join once
    found_too = [{"id": "MT.P1.P2.1", "between": [{"line": "P1", "at_m": 2.1}, {"line": "P2", "at_m": 2.05}], "word": "touching"}]
    assert len(standing._joined_pairs(s, found_too)) == 6
    assert len(standing._joined_pairs(s, [dict(found_too[0], between=[{"line": "P1", "at_m": 0.5}, {"line": "P2", "at_m": 0.5}])])) == 7
    try:
        s.meetings = [{"id": "MT.9", "joins": [{"line": "P1", "at_m": 2.0}, {"line": "P9", "at_m": 2.0}], "what": "lap"}]
        standing.check(s, [])
    except StandingError as error:
        assert "MT.9" in str(error)
    else:
        raise AssertionError("a stated joint to no line was not refused")


def test_ends_naming_one_node_are_joined():
    """A tripod: three legs leaning in to one apex they all name. On pins at the feet and pins at the apex it is a truss, and stands only if the apex is joined."""
    from bower.centreline import Anchor, BezierPath
    from bower.member import Member

    h, r, b, P = 3.0, 1.2, 0.08, 6000.0
    apex = np.array([0.0, 0.0, h])
    legs, feet = [], []
    for k in range(3):
        a = math.radians(90 + 120 * k)
        start = np.array([r * math.cos(a), r * math.sin(a), 0.0])
        along = (apex - start) / 3.0
        side = np.cross(along, [0.0, 0.0, 1.0])
        side /= np.linalg.norm(side)
        anchors = [Anchor(tuple(start), tuple(start - along), tuple(start + along), tuple(side)), Anchor(tuple(apex), tuple(apex - along), tuple(apex + along), tuple(side))]
        name = f"leg.{k + 1}"
        legs.append(Member(name, "primary", b, b, BezierPath(anchors), nodes=(f"{name}.foot", "apex")))
        feet.append(foot(name, *start[:2]))
    s = structure.Structure("tripod", legs, feet=feet)
    assert len(standing.drawn_joints(s)) == 2  # the second and third legs' tops tied to the first's
    frame, along = standing.frame_of(s, [], [{"line": "leg.1", "at_m": legs[0].path.length, "force_n": [0.0, 0.0, -P], "standing": {"status": "guess", "source": "a test"}}])
    out = standing.solve(frame, WEIGHTLESS, False, standing.held_feet(frame, "pinned"))
    assert out.stands and out.loose_lines == ["leg.1", "leg.2", "leg.3"]  # each leg free only to spin about its own length
    L = math.hypot(r, h)
    cos = h / L
    near(-out.shifts[along["leg.1"][-1][1], 2], P * L / (3 * E * b * b * cos**2), 1e-4)  # the truss's answer: each leg carries P / (3 cos) along it
    _, found, _ = standing.check(s, [])
    assert found[0]["figures"]["joints"] == {"drawn": 2, "stated": 0, "found": 0} and "2 drawn at a shared node" in found[0]["text"]
    assert {(c["joints"], c["feet"]): c["stands"] for c in found[0]["figures"]["cases"]} == {("stiff", "fixed"): True, ("stiff", "pinned"): True, ("pinned", "fixed"): True, ("pinned", "pinned"): True}
    # with a meeting stated at the apex too, it is joined once
    s.meetings = [{"id": "MT.1", "joins": [{"line": "leg.1", "at_m": legs[0].path.length}, {"line": "leg.2", "at_m": legs[1].path.length}], "what": "bolted"}]
    assert len(standing._joined_pairs(s, [])) == 2
    # named apart, the legs share nothing and each falls on its pin
    s.meetings = []
    s.lines = [Member(m.id, m.role, m.width, m.depth, m.path, nodes=(f"{m.id}.foot", f"{m.id}.top")) for m in legs]
    _, apart, _ = standing.check(s, [])
    assert not any(c["stands"] for c in apart[0]["figures"]["cases"] if c["feet"] == "pinned") and "No joint is drawn, stated or found." in apart[0]["text"]


def grove_pairs(s) -> list:
    """The grove's paired blades, read from their ids (A.E.1 with A.E.2 and so on), bound at 4.86 m along each over 1 m."""
    ids = {m.id for m in s.lines}
    return [{"id": f"MT.{l[:-2]}", "joins": [{"line": l, "at_m": 4.86}, {"line": l[:-1] + "2", "at_m": 4.86}], "what": "bound", "over_m": 1.0}
            for l in sorted(ids) if l.endswith(".1") and l[:-1] + "2" in ids]


def test_grove_with_its_pairs_bound():
    if not GROVE.exists():
        print("    passed over: no trial-grove-stop1")
        return
    s = structure.read(GROVE)
    _, before, _ = standing.check(s, [])
    s.meetings = grove_pairs(s)
    _, after, _ = standing.check(s, [])
    b, a = ({(c["joints"], c["feet"]): c for c in n[0]["figures"]["cases"]} for n in (before, after))
    assert a["stiff", "fixed"]["move"]["m"] < b["stiff", "fixed"]["move"]["m"]
    print(f"    trial-grove-stop1 with {len(s.meetings)} pairs bound: {after[0]['says']}: {after[0]['text']}")
    for line in after[0]["more"]:
        print(f"      {line}")


def test_running_together_holds_a_line_with_no_foot():

    post, rider = upright("P", 0.0, 0.0, 3.0), upright("Q", 0.1, 1.0, 3.0)  # Q leans on nothing but P, a section's depth to one side of it
    s = structure.Structure("run-together", [post, rider], feet=[{"id": "P.foot", "line": "P", "end": "start", "at_m": [0.0, 0.0, 0.0], "detail": None}])
    run = {"id": "MT.P.Q.1", "between": [{"line": "P", "at_m": 2.0, "from_m": 1.0, "to_m": 3.0}, {"line": "Q", "at_m": 1.0, "from_m": 0.0, "to_m": 2.0}], "gap_m": 0.0, "angle_deg": 0.0, "over_m": [2.0, 2.0], "word": "running_together"}
    assert len(standing._joined_pairs(s, [run])) == 11  # every 0.2 m along the two metres they share, ends included
    _, found, _ = standing.check(s, [run])
    cases = {(c["joints"], c["feet"]): c for c in found[0]["figures"]["cases"]}
    assert cases["stiff", "fixed"]["stands"] and cases["pinned", "fixed"]["stands"]  # tied at eleven points, even pins hold it
    assert not cases["stiff", "pinned"]["stands"]  # one post on a pin falls over
    _, found, _ = standing.check(s, [dict(run, word="near")])
    assert found[0]["says"] == "no" and all(not c["stands"] and "Q" in c["falls_lines"] for c in found[0]["figures"]["cases"])


def _stand_in_meetings(s, step=0.1, within=0.15) -> list:
    """For timing only, not a finder: each pair of lines joined where their sampled points come nearest, if that is within `within`."""
    pts = {m.id: [(st.s, np.array(st.point)) for st in m.path.stations(step)] for m in s.lines}
    out = []
    ids = sorted(pts)
    for i, la in enumerate(ids):
        A = np.array([p for _, p in pts[la]])
        for lb in ids[i + 1 :]:
            B = np.array([p for _, p in pts[lb]])
            d = np.linalg.norm(A[:, None, :] - B[None, :, :], axis=2)
            k = np.unravel_index(np.argmin(d), d.shape)
            if d[k] <= within:
                out.append({"id": f"stand-in.{la}.{lb}", "between": [{"line": la, "at_m": pts[la][k[0]][0]}, {"line": lb, "at_m": pts[lb][k[1]][0]}], "word": "crossing"})
    return out


def test_time_on_twenty_four_lines():
    if not GROVE.exists():
        print("    passed over: no trial-grove-stop1")
        return
    s = structure.read(GROVE)
    assert len(s.lines) == 24
    try:
        from bower import meetings as M
        joined = [m for m in M.find(s) if m["word"] != "near"]
        where = "bower/meetings.py"
    except Exception:  # the meetings finder is another builder's, and may not be there
        joined, where = _stand_in_meetings(s), "a stand-in for timing"
    standing.check(s, joined)  # once to warm
    began = time.perf_counter()
    checks, found, _ = standing.check(s, joined)
    took = time.perf_counter() - began
    frame = found[0]["figures"]
    print(f"    trial-grove-stop1: 24 lines, {frame['beams']} beams, {frame['points']} points, {len(joined)} meetings ({where}): {took:.2f} s for all four cases; it says {found[0]['says']}")
    assert took < 3.0, took


# --- the voice ------------------------------------------------------------------------------


def test_the_table_does_not_import_scipy_or_the_sieve():
    import subprocess

    said = subprocess.run([sys.executable, "-c", "import sys, bower.table; print('scipy' in sys.modules, 'bower.standing' in sys.modules)"], cwd=REPO, capture_output=True, text=True, check=True).stdout.split()
    assert said == ["False", "False"], said


def test_the_voice_from_another_folder():
    import json
    import subprocess
    import tempfile

    if not WILLOWS.exists():
        print("    passed over: no crossed-willows-v1")
        return
    with tempfile.TemporaryDirectory() as elsewhere:
        began = time.perf_counter()
        run = subprocess.run([sys.executable, str(REPO / "bower" / "standing.py"), str(WILLOWS)], cwd=elsewhere, capture_output=True, text=True)
        took = time.perf_counter() - began
        assert run.returncode == 0, run.stderr
        out = json.loads(run.stdout)
        assert out["schema"] == "bower.voice/1" and out["voice"] == "standing" and out["of"] == N.state(WILLOWS)
        assert out["notes"][0]["check"] == standing.CHECK and out["notes"][0]["says"] == "unknown"
        assert out["notes"][0]["figures"]["joints"]["found"] == 1  # the crossing, found by bower/meetings.py
        from bower import voices
        assert voices._out_of_shape("standing", out) == ""
        # a folder that is not there: one unknown note in words, never a traceback
        run = subprocess.run([sys.executable, str(REPO / "bower" / "standing.py"), str(Path(elsewhere) / "nothing")], cwd=elsewhere, capture_output=True, text=True)
        assert run.returncode == 0 and "Traceback" not in run.stderr
        assert json.loads(run.stdout)["notes"][0]["says"] == "unknown"
    print(f"    the voice on crossed-willows-v1, process start to answer: {took:.2f} s")
    # with no book, it says so in words
    kept = standing.BOOK_PATH
    try:
        standing.BOOK_PATH = Path(elsewhere) / "standing.json"
        out = standing.answer(WILLOWS)
    finally:
        standing.BOOK_PATH = kept
    assert len(out["notes"]) == 1 and out["notes"][0]["says"] == "unknown" and "no book" in out["notes"][0]["text"]


def test_the_voice_answers_at_the_table():
    import shutil

    if not WILLOWS.exists():
        print("    passed over: no crossed-willows-v1")
        return
    from bower import table, voices

    assert "standing" in voices.VOICES and voices.VOICES["standing"]["run"][-1].endswith("standing.py")
    work = REPO / "work" / f"standing-voice-{os.getpid()}-{int(time.time())}"
    try:
        table.start(WILLOWS, work)
        found = table.look(work)
        answered = voices.answer_of(work, "standing")
        assert answered and not answered.get("failed"), answered
        assert found["voices"]["standing"]["answered"] is True
        mine = [n for n in found["notes"] if n["check"] == standing.CHECK]
        assert mine and mine[0]["says"] == "unknown" and set(found["paint"]) >= {"R.A", "R.B"}
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")

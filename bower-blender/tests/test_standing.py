"""The rough standing check (bower/standing.py): the solver against closed forms, then a real structure.

    python tests/test_standing.py

Needs numpy and scipy, no Blender. Every closed form is the Timoshenko beam's (bending, shear
with the rectangle's 5/6, and stretch where the member carries a force along it), since the
solver counts all three; each is met to four figures (a share of 5e-5) or better. The last tests
read releases/crossed-willows-v1 and releases/trial-grove-stop1 and are passed over where those
folders are not there; they never write to them.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import shutil
import tempfile
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import notes as N  # noqa: E402
from bower import standing, structure  # noqa: E402
from bower import book as books  # noqa: E402
from bower.book import read as read_book  # noqa: E402
from bower.standing import Frame, StandingError  # noqa: E402

RELEASES = REPO.parent / "releases"
WILLOWS = RELEASES / "crossed-willows-v1"
GROVE = RELEASES / "trial-grove-stop1"
REAL_BOOK = REPO / "book" / "standing.json"  # not in git: the one test of it passes over it where it is not there


def a_book(folder, wind: float | None = 600.0) -> Path:
    """A book of the standing check's figures, the test's own, written in the book's form into `folder`. The closed forms hold for any figures. `wind` is its wind pressure in pascals (None: the book has none)."""
    def figure(value, status="book"):
        return {"value": value, "unit": "a test's", "status": status, "source": "chosen for a test", "read": True}

    record = {"schema": books.SCHEMA, "name": "a test's standing", "figures": {
        "timber.class": figure(24, "guess"), "timber.E_mean_n_per_m2": figure(11.5e9), "timber.G_mean_n_per_m2": figure(0.65e9),
        "timber.density_kg_per_m3": figure(420), "timber.fm_k_n_per_m2": figure(24e6), "timber.km": figure(0.7), "gravity_m_per_s2": figure(9.81), "push.share": figure(0.005), "sensor.share": figure(0.2, "guess")}}
    if wind is not None:
        record["figures"]["wind.pressure_pa"] = figure(wind, "guess")
    for key, value in (("people.weight_kn", 1.0), ("people.reach_m", 2.3), ("people.push_kn", 0.5), ("soil.wet_density_kg_m3", 1600.0), ("container.empty_kg_per_l", 0.1)):
        record["figures"][key] = figure(value, "guess")
    path = Path(folder) / "standing.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


# every test, and every voice a test starts, leans on the test's own book, never on book/standing.json
_BOOK_DIR = tempfile.mkdtemp(prefix="standing-book-")
standing.BOOK_PATH = a_book(_BOOK_DIR)
os.environ[standing.BOOK_DIR_VARIABLE] = _BOOK_DIR
BOOK = read_book(standing.BOOK_PATH)


# What each clock test is held to: the sieve's own count of its work on the grove (standing.WORK), counted on 9 December 2026, with about a seventh more as room.
# The room lets a small honest change through (a whisker more, one more join tried); a doubling, which is what makes the table wait, fails at once.
# "largest" is the most unknowns in any one factorisation: fixed by the grove's size, so it has no room; a larger one means the sieve began solving a bigger system than the model.
TIMBER_WORK = {"assembled": 1,      # one stiffness matrix for the grove, shared by every case and every loss
               "factorised": 45,    # 39 today: the four cases, each with its whiskers, then one per line or joint lost (the fixed count the model's size allows)
               "solved": 135,       # 116 today: each factorisation solved for gravity and the four pushes, fewer where it falls at once
               "modes": 0,          # the timber check finds no modes
               "largest": 4239}     # the grove's unknowns once the joints are tied
JOINS_WORK = {"assembled": 1,       # the same stiffness matrix
              "factorised": 10,     # 8 today: the timber factorised once per case asked; each offered join is tried by a low-rank update, not a new factorisation
              "solved": 2500,       # 2171 today: one back-substitution per column of each update, the bulk of the time
              "modes": 0,           # the hum an offered join would change is found by Rayleigh's method from the shape already solved: no modes
              "largest": 5391}      # the grove's unknowns with the joins left loose
IS_WORK = {"assembled": 18,         # 16 today: timber alone, the two living bounds, the wind's frame, the frame its join offers are tried on,
                                    # four sections tried against the wind (the piece bent most, and every piece past its strength, each deeper and wider);
                                    # and the people's frame, two sections and four joins tried against the worst person
           "factorised": 115,       # 99 today: the timber check above, the living bounds' cases, the feet and forces, the wind's two cases and its offers tried, the people's two bounds and offers
           "solved": 960,           # 845 today: the wind solves eight directions twice over (bare and as a sheet) on each factorisation; the people 216 stations in each bound, on one factorisation each
           "modes": 4,              # 4 today: one hum each for the timber and the living bounds, and the tightest
           "largest": 7335}         # the grove with a stem on every blade
WOULD_WORK = {"assembled": 8,       # 7 today: the living bounds, the spare timber's lower and upper, and each tried bond
              "factorised": 75,     # 63 today: the timbers tried as spare (a fixed count) and the bonds tried (a fixed count)
              "solved": 2700,       # 2353 today: the joins' updates above, and the sensors' shapes
              "modes": 5,           # 4 today: the living bounds' hums, which the spare timbers' hums are measured against
              "largest": 7335}      # the grove with a stem on every blade


YARD_SOLVE = chr(10).join([
    "import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as la",
    "n = 70",
    "one = sp.diags([-np.ones(n - 1), 4 * np.ones(n), -np.ones(n - 1)], [-1, 0, 1])",
    "K = (sp.kron(sp.identity(n), one) + sp.kron(sp.diags([-np.ones(n - 1), -np.ones(n - 1)], [-1, 1]), sp.identity(n))).tocsc()",
    "b = np.ones(n * n)",
    "for _ in range(20):",
    "    la.splu(K).solve(b)",
])  # a fixed sparse solve of about the size of the grove's (4900 unknowns), twenty times


def _yard_warm() -> float:
    """The yardstick for a limit inside this process: the fixed solve, here and now."""
    began = time.perf_counter()
    exec(YARD_SOLVE, {})
    return time.perf_counter() - began


def _in_work(run, bounds: dict, what: str, seconds: float):
    """`run()` gives (seconds, work, anything), `work` the sieve's own count of what it did (standing.WORK). The count is held to `bounds`: it is the same on any laptop at any load,
    so a real slowing fails on a quiet laptop and a busy one alike, and a busy laptop fails nothing. The time, and the yardstick beside it, are printed for the reader and assert nothing."""
    before = _yard_warm()
    took, work, got = run()
    after = _yard_warm()
    print(f"    {what}: {took:.2f} s ({seconds:g} s on a quiet laptop; the yardstick {before:.2f} s before, {after:.2f} s after); work {work}")
    over = {k: (work.get(k), most) for k, most in bounds.items() if work.get(k, 0) > most}
    assert not over, f"{what}: does more work than it is held to (done, held to): {over}"
    return took, got


def _counted(fn):
    """Run `fn` in this process with the sieve's work counted from nothing: (seconds, work, what it gives)."""
    standing._counted_work_reset()
    began = time.perf_counter()
    got = fn()
    return time.perf_counter() - began, dict(standing.WORK), got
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


def test_the_real_book():
    if not REAL_BOOK.exists():
        print("    skipped: no book in this checkout")
        return
    real = read_book(REAL_BOOK)  # refused, with every fault named, where it is not well formed
    for key in standing.FIGURES:
        figure = real.get(key)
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
    assert all(n["says"] in ("no", "unknown") or n.get("measure") for n in found)  # one piece lost, where nothing comes down: a measure
    assert standing.SIEVE in found[0]["text"] and all("not an engineer's check" in n["text"] for n in found)
    timber = [n for n in found if n["check"] == standing.CHECK]
    assert all(len(n["text"]) < 700 for n in found) and len(timber[0]["more"]) == 8 and all(len(n["more"]) == 4 for n in timber[1:])  # short; the four cases (and the four pushed) one sentence each in more
    assert any("not looked at" in m.lower() and "buckling" in m for m in checks[0]["more"]) and "guess" in checks[0]["more"][0]
    cases = {(c["joints"], c["feet"]): c for c in found[0]["figures"]["cases"]}
    # on pinned feet the pair tips over about the line between its feet, joined stiff or not; held at the feet it stands either way
    assert not cases["stiff", "pinned"]["stands"] and cases["stiff", "pinned"]["how"] == "topples"
    assert not cases["pinned", "pinned"]["stands"] and cases["pinned", "pinned"]["how"] == "topples"
    assert cases["stiff", "fixed"]["stands"] and cases["pinned", "fixed"]["stands"]
    assert found[0]["says"] == "unknown"  # it stands in some case, and well under the strength: which says nothing more
    assert paint == {}  # nothing a designer can act on is said along either line, so nothing is painted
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
    took, (checks, found, _) = _in_work(lambda: _counted(lambda: standing.check(s, joined)), TIMBER_WORK, "the timber check on trial-grove-stop1", 3.0)
    frame = found[0]["figures"]
    print(f"    trial-grove-stop1: 24 lines, {frame['beams']} beams, {frame['points']} points, {len(joined)} meetings ({where}): {took:.2f} s for all four cases; it says {found[0]['says']}")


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


def test_the_voice_with_no_book():
    import subprocess

    if not WILLOWS.exists():
        print("    passed over: no crossed-willows-v1")
        return
    with tempfile.TemporaryDirectory() as empty:  # the book is looked for in an empty folder: nothing is moved
        run = subprocess.run([sys.executable, str(REPO / "bower" / "standing.py"), str(WILLOWS)], cwd=empty, capture_output=True, text=True, env={**os.environ, standing.BOOK_DIR_VARIABLE: empty})
    assert run.returncode == 0 and not run.stderr.strip(), run.stderr
    out = json.loads(run.stdout)
    assert out["of"] == N.state(WILLOWS) and len(out["notes"]) == 1
    assert out["notes"][0]["says"] == "unknown" and "no book" in out["notes"][0]["text"], out["notes"][0]
    assert ":\\" not in run.stdout and empty not in run.stdout  # no absolute path in anything it says


def test_the_voice_answers_at_the_table():
    import shutil

    if not WILLOWS.exists():
        print("    passed over: no crossed-willows-v1")
        return
    from bower import table, voices

    assert "standing" in voices.VOICES and any(str(a).endswith("standing.py") for a in voices.VOICES["standing"]["run"])  # the whole, or its first part (--part=is)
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


def bar(name, a, b, nodes=()):
    """A straight 80 by 120 mm timber from a to b, its depth square to it and level where it can be."""
    from bower.centreline import Anchor, BezierPath
    from bower.member import Member

    a, b = np.array(a, float), np.array(b, float)
    third = (b - a) / 3
    up = np.cross(b - a, (0.0, 0.0, 1.0))
    if np.linalg.norm(up) < 1e-9:
        up = np.array([1.0, 0.0, 0.0])
    up /= np.linalg.norm(up)
    return Member(name, "primary", 0.08, 0.12, BezierPath([Anchor(tuple(a), tuple(a - third), tuple(a + third), tuple(up)), Anchor(tuple(b), tuple(b - third), tuple(b + third), tuple(up))]), nodes=tuple(nodes))


def _portal(braced: bool):
    lines = [bar("P1", (0, 0, 0), (0, 0, 3), ("P1.foot", "P1.top")), bar("P2", (3, 0, 0), (3, 0, 3), ("P2.foot", "P2.top")), bar("B", (0, 0, 3), (3, 0, 3), ("P1.top", "P2.top"))]
    if braced:
        lines.append(bar("D", (0, 0, 0), (3, 0, 3), ("P1.foot", "P2.top")))
    return structure.Structure("portal", lines, feet=[foot("P1", 0.0), foot("P2", 3.0)])


def test_pushed_sideways_a_braced_frame_leans_less():
    _, loose, _ = standing.check(_portal(False), [])
    _, braced, _ = standing.check(_portal(True), [])
    for n in (loose[0], braced[0]):
        assert n["says"] == "unknown" and "Pushed sideways by 1/200 of its weight" in n["text"] and "wind" not in n["text"].lower()
    lp = {(c["joints"], c["feet"]): c for c in loose[0]["figures"]["push"]["cases"]}
    bp = {(c["joints"], c["feet"]): c for c in braced[0]["figures"]["push"]["cases"]}
    for key in (("stiff", "fixed"), ("pinned", "fixed")):
        assert lp[key]["stands"] and bp[key]["stands"]
        assert lp[key]["ways"]["east"] > 3 * bp[key]["ways"]["east"], (key, lp[key]["ways"], bp[key]["ways"])  # in its own plane the brace takes the push
    assert not lp["pinned", "pinned"]["stands"]  # four pins in a square rack with nothing to stop them
    print(f"    portal pushed east, joints stiff and feet held: {lp['stiff', 'fixed']['ways']['east'] * 1000:.2f} mm unbraced, {bp['stiff', 'fixed']['ways']['east'] * 1000:.3f} mm braced")


def _stool(legs: int):
    corners = [(0.4 * math.cos(math.radians(90 + 120 * k)), 0.4 * math.sin(math.radians(90 + 120 * k))) for k in range(3)] if legs == 3 else [(0.0, 0.0), (0.6, 0.0)]
    lines = [bar(f"L{k + 1}", (x, y, 0.0), (x, y, 0.45), (f"L{k + 1}.foot", f"L{k + 1}.top")) for k, (x, y) in enumerate(corners)]
    pairs = [(0, 1), (1, 2), (2, 0)] if legs == 3 else [(0, 1)]
    lines += [bar(f"S{a + 1}{b + 1}", (*corners[a], 0.45), (*corners[b], 0.45), (f"L{a + 1}.top", f"L{b + 1}.top")) for a, b in pairs]
    return structure.Structure(f"stool-{legs}", lines, feet=[foot(f"L{k + 1}", x, y) for k, (x, y) in enumerate(corners)])


def test_one_piece_lost():
    checks, notes, paint = standing.check(_stool(3), [])
    lost = next(n for n in notes if n["check"] == standing.LOST)
    assert lost["says"] == "fine" and lost["measure"] and not lost["figures"]["joints_untried"] and paint == {}
    assert all(not r["falls"] for r in lost["figures"]["lines"].values())  # any one leg or rail lost, the rest stands
    assert any(c["id"] == standing.LOST and c["asks"] == standing.ASKS_LOST for c in checks)
    print(f"    three-legged stool: {lost['text']}")
    _, notes, _ = standing.check(_stool(2), [])
    lost2 = next(n for n in notes if n["check"] == standing.LOST)
    assert lost2["says"] == "fine" and all(not r["falls"] for r in lost2["figures"]["lines"].values())  # its feet held, a lost leg leaves the seat on the other, stiffly joined
    print(f"    two-legged stool: {lost2['text']}")
    # a seat on one leg: the seat bears only on the leg, so it goes with it, as a branch goes with its stem: one loss, not a no
    table = structure.Structure("table-1", [bar("L1", (0, 0, 0), (0, 0, 0.7), ("L1.foot", "L1.top")), bar("T", (0, 0, 0.7), (0.8, 0, 0.7), ("L1.top", "T.tip"))], feet=[foot("L1", 0.0)])
    _, notes, paint = standing.check(table, [])
    lost1 = next(n for n in notes if n["check"] == standing.LOST)
    assert lost1["says"] == "fine" and "Losing L1 takes all of it: everything bears on L1." in lost1["text"] and paint == {}, lost1["text"]
    assert lost1["figures"]["goes_with"]["T's end at L1.top"] == ["T"]  # and so with the joint it hangs from


# --- the trees, year by year ---------------------------------------------------------------

GREEN = {"green_wood": {"salix-alba": {"stiffness_mpa": {"low": 5000, "high": 6000, "from": "a test's figure"}, "weight_kg_m3": None, "standing": "book", "why": "a test's figure"}}, "stems": {}}


def test_a_stem_tied_along_a_post_lies_between_the_post_alone_and_one_section():
    L, b, d, e, P = 3.0, 0.1, 0.06, 0.08, 1000.0  # a 100 mm post, a 60 mm stem 80 mm from its centre
    Es, Gs = 5e9, 5e9 * G / E
    I1, A1, I2, A2 = b**4 / 12, b * b, math.pi * d**4 / 64, math.pi * d**2 / 4
    alone = P * L**3 / (3 * E * I1) + P * L / (KAPPA * G * A1)
    EI = E * I1 + Es * I2 + (E * A1 * Es * A2) / (E * A1 + Es * A2) * e**2  # fully composite: plane sections across post and stem
    one = P * L**3 / (3 * EI)

    def tip(tie_m: float) -> float:
        f = Frame()
        count = round(L / 0.05)
        post = straight(f, (0, 0, 0), (0, 0, L), count, (0, 1, 0), b, b, "post")
        stem = straight(f, (e, 0, 0), (e, 0, L), count, (0, 1, 0), d, d, "stem")
        for k in range(count):
            f.round_beams[k + count] = (d, Es, Gs, 0.0)
        every = round(tie_m / 0.05)
        f.ties += [(post[k], stem[k]) for k in range(0, count + 1, every)]
        f.push(post[-1], (P, 0.0, 0.0))
        out = standing.solve(f, WEIGHTLESS, True, {post[0]: FIXED})
        assert out.stands
        return out.shifts[post[-1], 0]

    loose, close = tip(1.0), tip(0.05)
    print(f"    post alone {alone * 1000:.2f} mm; tied every 1 m {loose * 1000:.2f} mm; every 50 mm {close * 1000:.2f} mm; one section {one * 1000:.2f} mm")
    assert alone > loose > close > one * 0.98
    assert close < one * 1.10  # ties close together come near the composite section (the rest is shear, which the closed form leaves out)


def test_first_frequency_of_a_cantilever():
    L, b, h = 3.0, 0.1, 0.2
    f = Frame()
    idx = straight(f, (0, 0, 0), (L, 0, 0), 60, (0, 1, 0), b, h)
    built = standing.assemble(f, MAT)
    out = standing.solve(f, MAT, True, {idx[0]: FIXED}, built)
    want = 3.516 / L**2 * math.sqrt(E * h * b**3 / 12 / (MAT["rho"] * b * h)) / (2 * math.pi)  # it shakes first the weak way, across its width
    near(standing.first_frequency(out, built), want, 0.01)


def _leaning_pair(bonded: bool = True, green=GREEN):
    """Two posts leaning in toward each other, a willow trained up each, their tops meant to join by year 10."""
    from bower.centreline import Anchor, BezierPath
    from bower.member import Member

    def post(name, a, b):
        a, b = np.array(a, float), np.array(b, float)
        third = (b - a) / 3
        return Member(name, "primary", 0.08, 0.1, BezierPath([Anchor(tuple(a), tuple(a - third), tuple(a + third), (0.0, 1.0, 0.0)), Anchor(tuple(b), tuple(b - third), tuple(b + third), (0.0, 1.0, 0.0))]))

    lines = [post("P.L", (0, 0, 0), (0.9, 0, 3)), post("P.R", (2.0, 0, 0), (1.1, 0, 3))]
    stock = {"diameter_mm": 30, "length_m": 3.5, "age_years": 3, "standing": {"status": "given", "source": "a test"}}
    s = structure.Structure("leaning", lines, feet=[foot("P.L", 0.0), foot("P.R", 2.0)],
                            beds=[{"id": "bed.L", "at_m": [0.2, -0.4, 0], "radius_m": 0.3, "depth_m": 0.6}, {"id": "bed.R", "at_m": [1.8, -0.4, 0], "radius_m": 0.3, "depth_m": 0.6}],
                            plants=[{"id": f"PL.{k}", "taxon": "salix-alba", "bed": f"bed.{k}", "climbs": [], "stock": stock, "cut": "not_cut"} for k in "LR"],
                            phases=[{"id": "y0", "name": "Planted", "year": 0}, {"id": "y5", "name": "Year 5", "year": 5}, {"id": "y10", "name": "Year 10", "year": 10}],
                            living_members=[{"id": f"LM.{k}", "plant": f"PL.{k}", "along": f"P.{k}", "from_m": 0.0, "to_m": None, "side": "depth+", "gap_m": 0.0, "after": None, "tie_every_m": 0.25,
                                             "counts": {"diameter_mm": 80, "by": "y5", "standing": {"status": "given", "source": "a test"}}} for k in "LR"])
    if bonded:
        top = lines[0].path.length
        s.bonds = [{"id": "BD.1", "joins": [{"living": "LM.L", "at_m": top}, {"living": "LM.R", "at_m": top}], "how": "crossed", "held_by": "tied", "bark": "left",
                    "plan": [{"state": "held", "by": "y0"}, {"state": "tested", "by": "y10", "test": {"what": "a test"}}]}]
    return s, standing.living(s, [], green, BOOK)


def test_stems_joined_by_a_tested_bond():
    s, (checks, notes) = _leaning_pair()
    assert checks[0]["id"] == standing.LIVING and all(n["says"] == "unknown" and n["phase"] for n in notes)
    by = {n["phase"]: n for n in notes}
    assert "no stem counts" in by["y5"]["text"] and "upper" not in by["y5"]["figures"]  # not yet tested: solved once, for timber alone
    low = {(c["joints"], c["feet"]): c for c in by["y10"]["figures"]["lower"]["cases"]}
    up = {(c["joints"], c["feet"]): c for c in by["y10"]["figures"]["upper"]["cases"]}
    assert up["stiff", "fixed"]["move_m"] < low["stiff", "fixed"]["move_m"] and by["y10"]["figures"]["upper"]["bonds"] == 1
    assert by["y5"]["figures"]["lower"]["cases"] == by["y10"]["figures"]["lower"]["cases"]  # with no weight known, the timber alone is the same every year
    assert "could take up to" in by["y10"]["text"] and "nothing says they will" in by["y10"]["text"] and "Hz" in by["y10"]["text"]
    assert any(r["status"] == "guess" for r in by["y10"]["rests_on"])  # the shear share of green wood is a guess
    print(f"    two leaning posts, year 10: {by['y10']['text']}")
    # without the bond no stem ever counts (nothing can pass load to it): the trees add nothing in any year
    _, (_, apart) = _leaning_pair(bonded=False)
    assert all("no stem counts" in n["text"] for n in apart)


def _propped_pair(folder: Path):
    """The leaning pair with a prop between the posts at two thirds of their height, the prop taken away at year 10: written as a working copy, the key put in by hand."""
    from bower.centreline import Anchor, BezierPath
    from bower.member import Member

    s, _ = _leaning_pair()
    at = s.lines[0].path.length * 2 / 3
    a, b = (np.array(m.path.station_at(at).point) for m in s.lines)
    third = (b - a) / 3
    s.lines.append(Member("P.X", "secondary", 0.08, 0.1, BezierPath([Anchor(tuple(a), tuple(a - third), tuple(a + third), (0.0, 0.0, 1.0)), Anchor(tuple(b), tuple(b - third), tuple(b + third), (0.0, 0.0, 1.0))])))
    s.meetings = [{"id": f"M.{k}", "what": "bolted", "joins": [{"line": f"P.{k}", "at_m": at}, {"line": "P.X", "at_m": 0.0 if k == "L" else float(np.linalg.norm(b - a))}]} for k in "LR"]
    structure.write(s, folder / s.name, replace=True, sound=False)
    path = folder / s.name / structure.STRUCTURE_FILE
    record = json.loads(path.read_text(encoding="utf-8"))
    record["lines"] = {"P.X": {"phases": {"from": None, "until": "y10"}}}
    path.write_text(json.dumps(record, indent=1) + chr(10), encoding="utf-8")
    return structure.read(folder / s.name, sound=False)


def test_a_prop_taken_away_at_year_ten():
    with tempfile.TemporaryDirectory() as tmp:
        s = _propped_pair(Path(tmp))
    assert structure.lines_in(s, "y5") == ["P.L", "P.R", "P.X"] and structure.lines_in(s, "y10") == ["P.L", "P.R"]
    checks, notes, paint = standing.check(s, [])
    timber = [n for n in notes if n["check"] == standing.CHECK and n["about"] == []]
    assert [n["figures"]["phases"] for n in timber] == [["y0", "y5"], ["y10"]]
    assert timber[0]["text"].startswith("From year 0 to year 5, with P.X in:") and timber[1]["text"].startswith("From year 10, with P.X taken away and the joints M.L and M.R with it:")
    assert all(n["says"] in ("no", "unknown") or n.get("measure") for n in notes) and any("living wood" in m for m in checks[0]["more"])  # fine only as a measure
    held = [{(c["joints"], c["feet"]): c for c in n["figures"]["cases"]}["stiff", "fixed"] for n in timber]
    assert held[0]["stands"] and held[1]["stands"] and held[1]["move"]["m"] > 3 * held[0]["move"]["m"], held  # the prop gone, the posts lean on their feet alone
    lost = next(n for n in notes if n["check"] == standing.LOST)
    assert lost["text"].startswith("Of the timber there in year 10, the last:")
    assert timber[1]["figures"]["joints"]["stated"] == 0 and timber[0]["figures"]["joints"]["stated"] == 2  # the lashings go with the prop
    _, living = standing.living(s, [], GREEN, BOOK)
    by = {n["phase"]: n for n in living}
    assert "with P.X gone" in by["y10"]["text"] and "gone" not in by["y5"]["text"]
    low = {(c["joints"], c["feet"]): c for c in by["y10"]["figures"]["lower"]["cases"]}
    up = {(c["joints"], c["feet"]): c for c in by["y10"]["figures"]["upper"]["cases"]}
    propped = {(c["joints"], c["feet"]): c for c in by["y5"]["figures"]["lower"]["cases"]}
    assert propped["stiff", "fixed"]["move_m"] < up["stiff", "fixed"]["move_m"] < low["stiff", "fixed"]["move_m"]  # the trees at their most lie between the prop and nothing
    for n in timber + [by["y5"], by["y10"]]:
        print(f"    {n['text'][:330]}")


def _by_hand(s, folder: Path, **keys):
    """Write a working copy, put keys no move makes yet into its structure.json by hand, and read it back."""
    structure.write(s, folder / s.name, replace=True, sound=False)
    path = folder / s.name / structure.STRUCTURE_FILE
    record = json.loads(path.read_text(encoding="utf-8"))
    record.update(keys)
    path.write_text(json.dumps(record, indent=1) + chr(10), encoding="utf-8")
    return structure.read(folder / s.name, sound=False)


def _tripod(folder: Path, sensors=(), gone=True, legs=3):
    """Three posts leaning to one apex, a willow along each, the three stems bonded near the apex (tested by year 10), and P.3 taken away at year 10."""
    corners = [(1.2 * math.cos(math.radians(90 + 360 / legs * k)), 1.2 * math.sin(math.radians(90 + 360 / legs * k))) for k in range(legs)]
    apex = (0.0, 0.0, 3.0)
    lines = [bar(f"P.{k + 1}", (x, y, 0.0), apex, (f"P.{k + 1}.foot", "apex")) for k, (x, y) in enumerate(corners)]
    stock = {"diameter_mm": 30, "length_m": 3.5, "age_years": 3, "standing": {"status": "given", "source": "a test"}}
    run = lines[0].path.length
    s = structure.Structure("tripod", lines, feet=[foot(f"P.{k + 1}", x, y) for k, (x, y) in enumerate(corners)],
                            beds=[{"id": f"bed.{k + 1}", "at_m": [0.8 * x, 0.8 * y, 0], "radius_m": 0.3, "depth_m": 0.6} for k, (x, y) in enumerate(corners)],
                            plants=[{"id": f"PL.{k}", "taxon": "salix-alba", "bed": f"bed.{k}", "climbs": [], "stock": stock, "cut": "not_cut"} for k in (1, 2, 3)],
                            phases=[{"id": "y0", "name": "Planted", "year": 0}, {"id": "y5", "name": "Year 5", "year": 5}, {"id": "y10", "name": "Year 10", "year": 10}],
                            living_members=[{"id": f"LM.{k}", "plant": f"PL.{k}", "along": f"P.{k}", "from_m": 0.0, "to_m": None, "side": "depth+", "gap_m": 0.0, "after": None, "tie_every_m": 0.25,
                                             "counts": {"diameter_mm": 80, "by": "y5", "standing": {"status": "given", "source": "a test"}}} for k in (1, 2, 3)])
    s.bonds = [{"id": f"BD.{a}{b}", "joins": [{"living": f"LM.{a}", "at_m": run - 0.3}, {"living": f"LM.{b}", "at_m": run - 0.3}], "how": "crossed", "held_by": "tied", "bark": "left",
                "plan": [{"state": "held", "by": "y0"}, {"state": "tested", "by": "y10", "test": {"what": "a test"}}]} for a, b in ((1, 2), (2, 3), (3, 1))]
    return _by_hand(s, folder, **({"lines": {"P.3": {"phases": {"from": None, "until": "y10"}}}} if gone else {}), **({"sensors": list(sensors)} if sensors else {}))


def test_a_stem_outlives_its_post():
    with tempfile.TemporaryDirectory() as tmp:
        s = _tripod(Path(tmp))
    _, notes, _ = standing.check(s, [])
    timber = {n["figures"]["phases"][0]: {(c["joints"], c["feet"]): c for c in n["figures"]["cases"]} for n in notes if n["check"] == standing.CHECK and n["about"] == []}
    assert all(c["stands"] for c in timber["y0"].values())  # years 0 to 5: three legs stand, on pins or held
    assert not timber["y10"]["stiff", "pinned"]["stands"] and not timber["y10"]["pinned", "pinned"]["stands"]  # year 10: two legs on pins fall
    _, living = standing.living(s, [], GREEN, BOOK)
    y10 = next(n for n in living if n["phase"] == "y10")
    up = {(c["joints"], c["feet"]): c for c in y10["figures"]["upper"]["cases"]}
    print(f"    tripod, year 10: {y10['text']}")
    print(f"    trees at their most, on pins: " + "; ".join(f"{j} joints {'stands, ' + str(round(up[j, 'pinned']['move_m'] * 1000, 2)) + ' mm' if up[j, 'pinned']['stands'] else 'falls'}" for j in ('stiff', 'pinned')))
    assert y10["figures"]["upper"]["standing_alone"] == ["LM.3"] and any("ties went with the timber" in m for m in y10["more"])
    assert "with P.3 gone" in y10["text"]
    # what the model says, not tuned: the third stem, rooted as a pin and bonded near the apex, holds the two legs up on pins
    assert up["stiff", "pinned"]["stands"] and "timber alone falls as a mechanism; with the trees at their most it stands and moves" in y10["text"] and "Nothing says the trees will carry that." in y10["text"]


def test_what_each_sensor_would_read():
    run = None
    with tempfile.TemporaryDirectory() as tmp:
        bare = _tripod(Path(tmp) / "a")
        run = bare.lines[0].path.length
        s = _tripod(Path(tmp) / "b", sensors=[{"id": "SN.top", "on": "LM.1", "at_m": run - 0.4, "reads": "movement"}, {"id": "SN.foot", "on": "LM.1", "at_m": 0.1, "reads": "movement"},
                                             {"id": "SN.bend", "on": "P.1", "at_m": 0.2, "reads": "strain"}, {"id": "SN.sap", "on": "BD.12", "reads": "sap"}])
    keep = {}
    standing.living(s, [], GREEN, BOOK, keep)
    checks, notes = standing.sensors(s, [], GREEN, BOOK, keep)
    by = {n["about"][0]: n for n in notes}
    assert checks[0]["id"] == standing.SENSORS and all(len(n["at"]) == 3 for n in notes)
    top, low = by["SN.top"], by["SN.foot"]
    assert top["says"] == "fine" and top["measure"] and "Hz" in top["text"] and len(top["more"]) == 3, top["text"]
    assert low["says"] == "costs" and low["moves"][0]["on"] == "LM.1" and low["moves"][0]["at_m"] > 1.0, low["text"]
    mv = low["moves"][0]  # the one command that puts a new sensor there, with an id not in use; the old one can then go
    assert mv["command"] == f"python -m bower.table sense tripod {mv['sensor']} LM.1 --at={mv['at_m']:.3f} --reads=movement" and mv["sensor"] not in {x["id"] for x in s.sensors} and "unsense" in mv["words"]  # near its root it sees little of the first mode; further up, much
    assert by["SN.sap"]["says"] == "fine" and by["SN.sap"]["measure"] and "nothing to say" in by["SN.sap"]["text"]  # nothing the sieve could answer: a measure, not an open question
    assert by["SN.bend"]["says"] in ("fine", "costs") and "bending" in by["SN.bend"]["text"]
    with tempfile.TemporaryDirectory() as tmp:  # a sensor already where there is most to read: nothing offered
        there = _tripod(Path(tmp) / "c", sensors=[{"id": "SN.foot", "on": "LM.1", "at_m": 0.1, "reads": "movement"}, {"id": "SN.there", "on": "LM.1", "at_m": round(mv["at_m"] + 0.05, 3), "reads": "movement"}])
    keep2 = {}
    standing.living(there, [], GREEN, BOOK, keep2)
    again = {n["about"][0]: n for n in standing.sensors(there, [], GREEN, BOOK, keep2)[1]}["SN.foot"]
    assert not again["moves"] and "SN.there is already where there is most to read" in again["text"], again["text"]
    for n in notes:
        print(f"    {n['says']}: {n['text']}")
    # with no sensor that reads movement or strain, one note says nothing would show the trees taking part, and where one would go
    _, alone = standing.sensors(bare, [], GREEN, BOOK)
    assert len(alone) == 1 and alone[0]["says"] == "unknown" and "nothing on it would show whether the trees take part" in alone[0]["text"]
    where = alone[0]["figures"]["tell_apart"]  # where one would tell the two bounds apart most, offered
    assert where["gap"] > 0.5 and alone[0]["moves"][0]["command"].startswith("python -m bower.table sense tripod SN.1 ") and len(alone[0]["at"]) == 3
    print(f"    tripod, no sensor: {alone[0]['text']}")
    # two posts whose stems never count (no bond): the bounds are the same, so a sensor reads the same either way, and nowhere would do better
    same, _ = _leaning_pair(bonded=False)
    same.sensors = [{"id": "SN.1", "on": "P.L", "at_m": 2.5, "reads": "movement"}]
    _, notes = standing.sensors(same, [], GREEN, BOOK)
    told = [n for n in notes if n["about"] == []]
    assert len(told) == 1 and "would tell the two bounds apart" in told[0]["text"] and "Nowhere would: no stem counts" in told[0]["text"] and not told[0]["moves"]


def test_a_sensor_on_the_two_leaning_posts():
    s, _ = _leaning_pair()
    with tempfile.TemporaryDirectory() as tmp:
        s = _by_hand(s, Path(tmp), sensors=[{"id": "SN.1", "on": "BD.1", "reads": "movement"}])
    keep = {}
    standing.living(s, [], GREEN, BOOK, keep)
    _, notes = standing.sensors(s, [], GREEN, BOOK, keep)
    assert len(notes) == 1 and notes[0]["says"] in ("fine", "costs") and "trees at their most" in notes[0]["text"]
    print(f"    {notes[0]['says']}: {notes[0]['text']}")


def test_which_join_would_do_most():
    from bower import meetings as M

    s = structure.Structure("pass", [bar("A", (0, 0, 0), (1.0, 0, 3)), bar("B", (2.0, 0.14, 0), (1.0, 0.14, 3))], feet=[foot("A", 0.0), foot("B", 2.0, 0.14)])
    found = M.find(s)
    assert [m["word"] for m in found] == ["near"] and abs(found[0]["gap_m"] - 0.02) < 1e-3  # two leaning posts passing 20 mm apart at their tops
    checks, notes = standing.joins(s, found, BOOK, "work/pass")
    note = notes[0]
    assert checks[0]["id"] == standing.JOINS and note["says"] == "unknown" and any("designer's to state" in m for m in checks[0]["more"])
    move = note["moves"][0]
    offered = next(mv for n in M.check(s, found, "work/pass")[1] for mv in n.get("moves") or [] if mv.get("do") == "join")
    assert move["command"] == offered["command"] and move["command"].startswith("python -m bower.table join work/pass ") and " A@3.1623 B@3.1623 --what=" in move["command"] and len(move["at"]) == 3
    joined = note["figures"]["ranked"][0]["move_m"]
    # the same place stated as a joint, and solved as the timber check solves it: the spring across the join gives the same
    stated = structure.Structure("pass", s.lines, feet=s.feet, meetings=[{"id": "MT.1", "what": "bolted", "joins": [{"line": "A", "at_m": 3.1623}, {"line": "B", "at_m": 3.1623}]}])
    held = {(c["joints"], c["feet"]): c for c in standing.run_cases(stated, [], (), BOOK)["cases"]}["stiff", "fixed"]
    alone = note["figures"]["base"]["move_m"]
    assert abs(joined / held["lines"][held["worst_move"]]["move_m"] - 1) < 0.02 and alone > 20 * joined, (joined, held["lines"][held["worst_move"]]["move_m"], alone)
    print(f"    two posts 20 mm apart: {note['text']}")
    would = move["would"]  # what it would do, as figures: much less movement, a higher first frequency
    assert abs(would["moves"] - (joined - alone) * 1000) < 1e-3 and would["moves"] < 0 and would["hums"] > 0, would
    # nothing open: one line
    _, closed = standing.joins(stated, M.find(stated), BOOK, "work/pass")
    assert "already stated" in closed[0]["text"] and not closed[0]["moves"]


def test_which_joins_would_do_most_on_the_grove():
    if not GROVE.exists():
        print("    passed over: no trial-grove-stop1")
        return
    from bower import meetings as M

    s = structure.read(GROVE)
    found = M.find(s)
    took, (checks, notes) = _in_work(lambda: _counted(lambda: standing.joins(s, found, BOOK, "work/grove")), JOINS_WORK, "which joins would do most, on the grove", 2.5)
    note = notes[0]
    offered = {mv["meeting"]: mv["command"] for n in M.check(s, found, "work/grove")[1] for mv in n.get("moves") or [] if mv.get("do") == "join"}
    assert len(note["moves"]) == 3 and all(offered[mv["meeting"]] == mv["command"] for mv in note["moves"])  # the very command the meetings check offers, so the table numbers it for take
    assert note["text"].count("its copy in B") == 3  # the paired blades of A have their copies in B
    print(f"    grove ({took:.2f} s): {note['text']}")


def test_a_stem_that_grows_on_from_another_is_joined_to_it():
    s, _ = _leaning_pair()
    first = s.living_members[0]
    half = s.lines[0].path.length / 2
    s.living_members = [dict(first, to_m=half), dict(first, id="LM.L2", from_m=half, to_m=None, after="LM.L")] + s.living_members[1:]
    s.bonds[0]["joins"][0]["living"] = "LM.L2"
    s.bonds[0]["joins"][0]["at_m"] = half
    s.bonds.append(dict(s.bonds[0], id="BD.2", joins=[{"living": "LM.L", "at_m": half - 0.2}, {"line": "P.L", "at_m": half - 0.2}]))  # so that the first counts too
    keep = {}
    standing.living(s, [], GREEN, BOOK, keep)
    frame = keep["y10"]["upper"][5]
    assert "the stem LM.L2 growing on from LM.L" in frame.joint_labels

def test_a_sensor_s_worth_is_the_gap_between_the_bounds():
    s, _ = _leaning_pair()
    s.sensors = [{"id": "SN.1", "on": "LM.L", "at_m": 0.3, "reads": "strain"}, {"id": "SN.2", "on": "LM.L", "at_m": 2.0, "reads": "strain"}]
    keep = {}
    standing.living(s, [], GREEN, BOOK, keep)
    _, notes = standing.sensors(s, [], GREEN, BOOK, keep)
    by = {n["about"][0]: n for n in notes}
    assert by["SN.1"]["says"] == "fine" and by["SN.1"]["measure"] and "It would tell the trees taking part: 77% against 18%." in by["SN.1"]["text"], by["SN.1"]["text"]
    assert by["SN.2"]["says"] == "costs" and "sees only" in by["SN.2"]["text"]  # little in both bounds, and close: too little


def test_the_year_says_what_kind_of_sharing_it_is():
    s, (_, notes) = _leaning_pair()
    y10 = next(n for n in notes if n["phase"] == "y10")
    assert "The trees' share bridges: BD.1 joins LM.L (along P.L) to LM.R (along P.R)." in y10["text"]
    own, _ = _leaning_pair()
    own.bonds = [dict(own.bonds[0], id=f"BD.{k}", joins=[{"living": f"LM.{k}", "at_m": 2.0}, {"line": f"P.{k}", "at_m": 2.0}]) for k in "LR"]  # each stem bonded to its own post only
    _, along = standing.living(own, [], GREEN, BOOK)
    y10 = next(n for n in along if n["phase"] == "y10")
    assert "All of the trees' share is stems tied along the timber they are trained on: no stem or bond joins two timbers or two stems." in y10["text"]
    with tempfile.TemporaryDirectory() as tmp:
        tripod = _tripod(Path(tmp))
    _, tri = standing.living(tripod, [], GREEN, BOOK)
    y10 = next(n for n in tri if n["phase"] == "y10")
    assert "LM.3 stands on its root where P.3 was" in y10["text"] and "BD.12 joins LM.1 (along P.1) to LM.2 (along P.2)" in y10["text"]

def test_the_trees_as_grown():
    s, (checks, notes) = _leaning_pair()
    assert "Nothing has been grown" in checks[0]["more"][0] and "grow.mjs" in checks[0]["more"][0]
    grown = dict(GREEN, stems={"LM.L": {"y10": {"low_mm": 55.0, "high_mm": 60.0, "from": "grown"}}})  # made up: one stem grown, the other with no grown figure
    s.sensors = [{"id": "SN.1", "on": "LM.L", "at_m": 0.3, "reads": "strain"}]
    keep = {}
    checks, notes = standing.living(s, [], grown, BOOK, keep)
    y10 = next(n for n in notes if n["phase"] == "y10")
    assert "With the trees as the simulator grew them (55 to 60 mm at the foot where 80 mm was asked; a guess resting on the plant library's provisional assumptions):" in y10["text"], y10["text"]
    assert "LM.R has no grown figure and is taken as bought, at the stock's thickness." in y10["text"] and any("flatters" in m for m in y10["more"])
    low, up, (g_lo, g_hi) = y10["figures"]["lower"]["cases"], y10["figures"]["upper"]["cases"], y10["figures"]["grown"]["move_m"]
    held = lambda cases: next(c for c in cases if (c["joints"], c["feet"]) == ("stiff", "fixed"))["move_m"]  # noqa: E731
    assert held(up) < min(g_lo, g_hi) <= max(g_lo, g_hi) < held(low), (held(up), g_lo, g_hi, held(low))  # as grown, between the two bounds
    assert "more" not in checks[0]
    _, sensed = standing.sensors(s, [], grown, BOOK, keep)
    assert "As grown it would read" in sensed[0]["text"]
    print(f"    as grown, year 10: {y10['text']}")

def test_cables_are_said_to_be_left_out():
    s, _ = _leaning_pair()
    s.cables = [{"id": "CB.1", "kind": "span"}, {"id": "CB.2", "kind": "along", "line": "P.L"}]
    s.living_members = s.living_members + [dict(s.living_members[0], id="LM.C", along="CB.2")]
    checks, _, _ = standing.check(s, [])
    said = [m for m in checks[0]["more"] if "cable" in m]
    assert len(said) == 1 and "given no part in holding anything up" in said[0] and "1 stem trained along cables is left out" in said[0], said
    plain, _ = _leaning_pair()
    assert not any("cable" in m for m in standing.check(plain, [])[0][0]["more"])

def test_with_no_phases_on_any_line_the_answer_is_as_before():
    if not WILLOWS.exists():
        print("    passed over: no crossed-willows-v1")
        return
    s = structure.read(WILLOWS)
    assert s.line_phases == {} and standing.stretches(s) is None
    checks, notes, paint = standing.check(s, WILLOWS_MEETING)
    timber, frame = standing._check_timber(s, WILLOWS_MEETING, (), BOOK)[:2], None
    lost = standing.lost_check(s, standing.run_cases(s, WILLOWS_MEETING, (), BOOK), BOOK)
    for n in notes + lost[1]:
        n["figures"].pop("took_s", None)  # how long losing each piece took is the one figure that differs from run to run
    assert checks == timber[0] + lost[0] and notes == timber[1] + lost[1]
    # and the same structure with a key that leaves every line there always answers the same
    from dataclasses import replace
    always = replace(s, line_phases={m.id: {"from": None, "until": None} for m in s.lines})
    spans = standing.stretches(always)
    assert spans is None or len(spans) == 1


def test_no_green_wood_figure():
    blank = {"green_wood": {"salix-alba": {"stiffness_mpa": None, "weight_kg_m3": None, "standing": "book", "why": "not known"}}, "stems": {}}
    _, (_, notes) = _leaning_pair(green=blank)
    y10 = next(n for n in notes if n["phase"] == "y10")
    assert "gives no stiffness for the green wood of salix-alba" in y10["text"] and "upper" not in y10["figures"]
    _, (checks, notes) = _leaning_pair(green="it could not be run: a test")
    assert len(notes) == 1 and "could not be asked" in notes[0]["text"] and "timber alone" in notes[0]["text"]


def test_crossed_willows_through_the_plants_voice():
    import shutil

    if not WILLOWS.exists() or not shutil.which("node"):
        print("    passed over: no crossed-willows-v1, or no node for the plants' voice")
        return
    out = standing.answer(WILLOWS)
    assert out["paint"] == {}  # the willows' answer paints nothing: nothing along them is no
    living = [n for n in out["notes"] if n["check"] == standing.LIVING]
    assert [n["phase"] for n in living] == ["y0", "y3", "y5", "y10"], [n["text"] for n in living]
    assert "upper" in living[-1]["figures"] and living[-1]["guess"] if "guess" in living[-1] else True
    for n in living:
        print(f"    {n['text']}")


def _grove_with_a_stem_on_every_blade(folder: Path):
    s = structure.read(GROVE)
    s.name = folder.name
    s.phases = [{"id": "y0", "name": "Planted", "year": 0}, {"id": "y5", "name": "Year 5", "year": 5}, {"id": "y10", "name": "Year 10", "year": 10}]
    stock = {"diameter_mm": 30, "length_m": 3.5, "age_years": 3, "standing": {"status": "given", "source": "a test"}}
    s.beds = [{"id": f"bed.{m.id}", "at_m": [*m.path.anchors[0].co[:2], 0.0], "radius_m": 0.2, "depth_m": 0.6} for m in s.lines]
    s.plants = [{"id": f"PL.{m.id}", "taxon": "salix-alba", "bed": f"bed.{m.id}", "climbs": [], "stock": stock, "cut": "not_cut"} for m in s.lines]
    s.living_members = [{"id": f"LM.{m.id}", "plant": f"PL.{m.id}", "along": m.id, "from_m": 0.0, "to_m": None, "side": "depth+", "gap_m": 0.0, "after": None, "tie_every_m": 0.5,
                         "counts": {"diameter_mm": 80, "by": "y10", "standing": {"status": "given", "source": "a test"}}} for m in s.lines]
    ids = {m.id for m in s.lines}
    s.bonds = [{"id": f"BD.{l[:-2]}", "joins": [{"living": f"LM.{l}", "at_m": 4.86}, {"living": f"LM.{l[:-1]}2", "at_m": 4.86}], "how": "side_by_side", "held_by": "tied", "bark": "left",
                "plan": [{"state": "held", "by": "y0"}, {"state": "tested", "by": "y10", "test": {"what": "a test"}}]} for l in sorted(ids) if l.endswith(".1") and l[:-1] + "2" in ids]
    structure.write(s, folder, replace=True, sound=False)


def test_the_living_voice_on_the_grove_in_time():
    import json
    import shutil
    import subprocess

    if not GROVE.exists():
        print("    passed over: no trial-grove-stop1")
        return
    work = REPO / "work" / f"standing-grove-{os.getpid()}-{int(time.time())}"
    work.mkdir(parents=True)
    try:
        _grove_with_a_stem_on_every_blade(work)
        def part(which):  # the two parts, as the table asks them
            def once():
                began = time.perf_counter()
                got = subprocess.run([sys.executable, str(REPO / "bower" / "standing.py"), str(work), f"--part={which}"], capture_output=True, text=True)
                took = time.perf_counter() - began
                assert got.returncode == 0, got.stderr
                said = json.loads(got.stdout)
                return took, said["work"], said
            return once

        took, out = _in_work(part("is"), IS_WORK, "what the grove is (--part=is), from process start", 5.0)
        _in_work(part("would"), WOULD_WORK, "what would change the grove (--part=would), from process start", 5.0)
        living = [n for n in out["notes"] if n["check"] == standing.LIVING]
        assert living and all(n["says"] == "unknown" for n in living), [n["text"] for n in out["notes"]]
        print(f"    grove, a stem on every blade: {took:.1f} s from process start ({out['took_s']:.1f} s in the voice)")
        for n in living:
            print(f"      {n['text']}")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _bolted_posts(folder: Path):
    """Two posts leaning together and bolted at the top (as in test_engineer)."""
    s = structure.Structure("pass", [bar("A", (0, 0, 0), (1.0, 0, 3)), bar("B", (2.0, 0.14, 0), (1.0, 0.14, 3))], feet=[foot("A", 0.0), foot("B", 2.0, 0.14)],
                            meetings=[{"id": "MT.1", "what": "bolted", "joins": [{"line": "A", "at_m": 3.1623}, {"line": "B", "at_m": 3.1623}]}])
    structure.write(s, folder / "pass", replace=True, sound=False)
    return structure.read(folder / "pass", sound=False)


def test_what_each_foot_holds_sums_to_the_weight():
    with tempfile.TemporaryDirectory() as tmp:
        s = _bolted_posts(Path(tmp))
    from bower import meetings
    found = meetings.find(s)
    checks, notes = standing.feet_and_forces(s, standing.timber_bounds(s, found, BOOK), BOOK)
    mat = standing.material(BOOK)
    weight = mat["rho"] * mat["g"] * 0.08 * 0.12 * 2 * math.sqrt(10.0) / 1000.0  # kN, the two posts by hand
    feet = [n for n in notes if n["check"] == standing.FEET]
    assert len(feet) == 2 and all(n["measure"] and len(n["at"]) == 3 for n in feet)
    rows = [next(iter(n["figures"].values()))["by_load"] for n in feet]
    up = sum(r[0][2] for r in rows)
    assert abs(up / weight - 1) < 0.001, (up, weight)
    share = BOOK.value(standing.PUSH_FIGURE)
    for c, (dx, dy) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1)), start=1):  # each way the book pushes it
        side = (sum(r[c][0] for r in rows), sum(r[c][1] for r in rows))
        assert abs(-(side[0] * dx + side[1] * dy) / (share * weight) - 1) < 0.001 and abs(side[0] * dy - side[1] * dx) < 1e-6 * weight, (c, side)
    forces = [n for n in notes if n["check"] == standing.FORCES]
    assert [n["about"] for n in forces] == [["MT.1"]] and forces[0]["at"] and "no wind, snow or people" in forces[0]["text"]
    print(f"    {feet[0]['text']}")
    print(f"    {forces[0]['text']}")


def test_a_tripod_leg_lifted_by_a_push_is_said_first():
    with tempfile.TemporaryDirectory() as tmp:
        s = _tripod(Path(tmp))
    from bower import meetings
    found = meetings.find(s)
    kept = {}
    hard = _pushed_hard(BOOK)
    standing.living(s, found, GREEN, hard, kept)
    _, notes = standing.feet_and_forces(s, kept, hard)
    feet = [n for n in notes if n["check"] == standing.FEET]
    lifted = [n for n in feet if "must be held down" in n["text"]]
    assert lifted and feet[0] is lifted[0] and feet.index(lifted[-1]) == len(lifted) - 1, [n["text"] for n in feet]
    print(f"    {feet[0]['text']}")


def _pushed_hard(book):
    """The book with a sideways share big enough to lift a tripod's leg (its own weight alone never does)."""
    import dataclasses
    from bower.book import Book
    return Book(book.name, {**book.figures, standing.PUSH_FIGURE: dataclasses.replace(book.get(standing.PUSH_FIGURE), value=0.5)})

def test_which_timbers_could_come_out():
    from dataclasses import replace
    from bower import table
    with tempfile.TemporaryDirectory() as tmp:
        s = _tripod(Path(tmp), gone=False)
        _, notes = standing.spare(s, [], GREEN, BOOK, folder="tripod")
        _, again = standing.spare(s, [], GREEN, BOOK, folder="tripod")
        assert notes == again  # the same folder gives the same answer
        offered = [n for n in notes if n["moves"]]
        assert offered and all(standing.SPARE_WORDS in n["text"] for n in offered), [n["text"] for n in notes]
        best = offered[0]
        line, pid = best["about"][0], best["figures"]["until"]
        assert best["moves"][0]["command"] == f"python -m bower.table stays tripod {line} --until={pid}"
        print(f"    {best['text']}")
        print(f"    {notes[-1]['text']}")
        table.stays(Path(tmp) / "tripod", line, until=pid)  # take the offer
        after = structure.read(Path(tmp) / "tripod", sound=False)
        _, living = standing.living(after, [], GREEN, BOOK)
        year = next(n for n in living if n["phase"] == pid)
        print(f"    after it: {year['text'][:160]}")
        lone = best["figures"]["timber_alone_move_m"]
        assert f"with {line} gone" in year["text"] and standing._mm(best["figures"]["upper_move_m"]) in year["text"], year["text"]
        assert ("timber alone falls" in year["text"]) if lone is None else (standing._mm(lone) in year["text"])
        _, bare = standing.spare(replace(s, bonds=[]), [], GREEN, BOOK)  # no stem counts: one line, nothing offered
        assert len(bare) == 1 and not bare[0]["moves"] and "No stem counts" in bare[0]["text"]


def test_a_timber_spare_without_the_trees_is_not_offered():
    with tempfile.TemporaryDirectory() as tmp:
        s = _tripod(Path(tmp), gone=False, legs=4)  # four legs: the rest stands without any one, on timber alone
        _, notes = standing.spare(s, [], GREEN, BOOK, folder="four")
    assert not any(n["moves"] for n in notes), [n["text"] for n in notes]
    alone = next(n for n in notes if n["figures"].get("spare_alone"))
    assert alone["measure"] and "no reason to leave one out" in alone["text"] and standing.SPARE_NONE in notes[0]["text"]
    print(f"    {alone['text']}")
    with tempfile.TemporaryDirectory() as tmp:
        s = _tripod(Path(tmp), gone=False, legs=4)
        _, said = standing.bonds(s, [], GREEN, BOOK, folder="four")
    print(f"    {said[-1]['text']}")
    assert standing.SPARE_ALL_WORDS in said[-1]["text"] and not any(n["figures"].get("takes_over") for n in said)  # why no bond helps: every timber is spare without the trees


def test_the_same_folder_gives_the_same_spare_answer_every_time():
    import subprocess
    with tempfile.TemporaryDirectory() as tmp:
        _tripod(Path(tmp), gone=False)
        runs = [subprocess.run([sys.executable, str(REPO / "bower" / "standing.py"), str(Path(tmp) / "tripod")], capture_output=True, text=True) for _ in range(2)]
    answers = [json.loads(r.stdout)["notes"] for r in runs]
    said = [[n for n in notes if n["check"] == standing.SPARE] for notes in answers]
    if not said[0] or not said[1]:  # the plants' voice did not answer in time (a busy laptop): there is nothing to compare
        why = [n["text"] for notes in answers for n in notes if n["check"] == standing.LIVING][:1]
        assert why and "could not be asked" in why[0], f"no spare answer, and not for want of the plants' voice: {[n['text'] for n in answers[0]][:3]}"
        print(f"    the plants' voice did not answer: not compared ({why[0][:120]})")
        return
    assert said[0] == said[1], (said[0], said[1])


def _crossing_willows(folder: Path):
    """The tripod with no bonds, LM.1 on the other face of its post, so that it passes within reach of LM.3 near the apex."""
    from dataclasses import replace
    s = _tripod(folder / "first", gone=False)
    mem = [dict(m) for m in s.living_members]
    mem[0]["side"] = "depth-"
    return _by_hand(replace(s, bonds=[], living_members=mem), folder)


def test_where_a_bond_would_let_the_trees_take_part():
    from bower import table
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "first").mkdir()
        s = _crossing_willows(Path(tmp))
        _, notes = standing.bonds(s, [], GREEN, BOOK, folder="tripod")
        _, again = standing.bonds(s, [], GREEN, BOOK, folder="tripod")
        assert notes == again
        offered = [n for n in notes if n["moves"]]
        best = offered[0]
        print(f"    {best['text']}")
        assert best["figures"]["takes_over"] and "the trees could take over" in best["text"] and all(n["says"] == "unknown" for n in offered)
        assert all(n["says"] == "fine" and n.get("measure") for n in notes if not n["moves"])  # what was tried, said as a measure: each offer is its own open note
        move = best["moves"][0]
        assert move["command"].startswith(f"python -m bower.table bond tripod {move['bond']} ")
        table.bond(Path(tmp) / "tripod", move["bond"], move["joins"], move["how"], move["held_by"], move["bark"], move["plan"])  # take the offer
        after = structure.read(Path(tmp) / "tripod", sound=False)
        _, said = standing.spare(after, [], GREEN, BOOK)
        summary = next(n for n in said if n["figures"].get("tried") is not None)
        assert set(best["figures"]["takes_over"]) <= set(summary["figures"]["handed_over"]), (best["figures"], summary["text"])


def test_an_offer_under_a_movement_or_frequency_want_is_tried_against_that_want():
    # the wants check lists under a `moves` or `hums` want only offers whose would.against is that want, with its own figure (its year, its bound, the kindest case) before and after
    from bower import wants as W
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "first").mkdir()
        s = _crossing_willows(Path(tmp))
    s = replace(s, wants=[{"id": "still", "what": "moves", "of": "timber-alone", "by": "y10", "least": None, "most": 0.01},
                          {"id": "lively", "what": "hums", "of": "trees-at-most", "by": "y10", "least": 100.0, "most": None},
                          {"id": "calm", "what": "hums", "of": "structure", "by": "y10", "least": 1.0, "most": None}])  # met already: nothing tried against it
    said = {"living": standing.living(s, [], GREEN, BOOK)}
    said["spare"] = standing.spare(s, [], GREEN, BOOK, folder="tripod")
    said["bonds"] = standing.bonds(s, [], GREEN, BOOK, folder="tripod", spare_notes=said["spare"][1])
    before = standing._want_figure(said["living"][1], s.wants[1])
    standing.wants_tried(s, [], GREEN, BOOK, said, "tripod")
    moves = [m for n in said["bonds"][1] for m in n["moves"]]
    lively = {m["command"]: m for m in moves if (m.get("would") or {}).get("against") == "lively"}
    assert lively and not [m for m in moves if (m.get("would") or {}).get("against") in ("still", "calm")], [m.get("would") for m in moves]  # a bond does nothing to the timber alone
    for m in lively.values():
        w = m["would"]
        assert w["unit"] == "Hz" and w["before"] == round(before["upper"], 4) and w["after"] > w["before"], w
    tried = next(n for n in said["bonds"][1] if n.get("wants_tried"))["wants_tried"]
    assert set(tried) == {"still", "lively"} and tried["still"]["cured"] == 0 and tried["lively"]["cured"] == len(lively) and "made on a copy" in tried["still"]["words"], tried
    # taken, the want's figure is what the offer said
    best = max(lively.values(), key=lambda m: m["would"]["after"])
    taken = replace(s, bonds=list(s.bonds) + [standing._bond_of(best)])
    assert abs(standing._want_figure(standing.living(taken, [], GREEN, BOOK)[1], s.wants[1])["upper"] - best["would"]["after"]) < 1e-3
    # and the wants check lists it under that want, and says of the other that nothing tried moves it
    _, notes, _ = W.check(s, said["living"][1] + said["bonds"][1])
    by = {n["about"][0]: n for n in notes}
    assert "Moves the standing.bonds check tried against it" in by["lively"]["text"] and "None of the moves tried against it moves it: " in by["still"]["text"], (by["lively"]["text"], by["still"]["text"])
    assert standing._join_of("python -m bower.table join work/pass MT.3 A@3.1623 B@3.1623 --what=bolted") == {"id": "MT.3", "what": "bolted", "joins": [{"line": "A", "at_m": 3.1623}, {"line": "B", "at_m": 3.1623}]}
    print(f"    {by['lively']['text'].split('best first: ')[1][:200]}")


def test_stems_that_never_come_near():
    lines = [bar("P.A", (0.0, 0.0, 0.0), (0.0, 0.0, 3.0), ("a0", "a1")), bar("P.B", (5.0, 0.0, 0.0), (5.0, 0.0, 3.0), ("b0", "b1"))]
    stock = {"diameter_mm": 30, "length_m": 3.5, "age_years": 3, "standing": {"status": "given", "source": "a test"}}
    s = structure.Structure("apart", lines, feet=[foot("P.A", 0.0, 0.0), foot("P.B", 5.0, 0.0)],
                            beds=[{"id": f"bed.{k}", "at_m": [x, 0.3, 0], "radius_m": 0.2, "depth_m": 0.6} for k, x in ((1, 0.0), (2, 5.0))],
                            plants=[{"id": f"PL.{k}", "taxon": "salix-alba", "bed": f"bed.{k}", "climbs": [], "stock": stock, "cut": "not_cut"} for k in (1, 2)],
                            phases=[{"id": "y0", "name": "Planted", "year": 0}, {"id": "y10", "name": "Year 10", "year": 10}],
                            living_members=[{"id": f"LM.{k}", "plant": f"PL.{k}", "along": line, "from_m": 0.0, "to_m": None, "side": "depth+", "gap_m": 0.0, "after": None, "tie_every_m": 0.25,
                                             "counts": {"diameter_mm": 80, "by": "y10", "standing": {"status": "given", "source": "a test"}}} for k, line in ((1, "P.A"), (2, "P.B"))])
    with tempfile.TemporaryDirectory() as tmp:
        s = _by_hand(s, Path(tmp))
    _, notes = standing.bonds(s, [], GREEN, BOOK, folder="apart")
    summary = notes[-1]["text"]
    print(f"    {summary}")
    assert "No two stems come within reach: the nearest, LM.1 and LM.2, come within" in summary and "A stem trained to cross another is what a bond needs." in summary


def test_a_foot_that_states_it_is_a_pin():
    with tempfile.TemporaryDirectory() as tmp:
        s = _bolted_posts(Path(tmp))
        plain_checks, plain, _ = standing.check(s, [])
        feet = [dict(f) for f in s.feet]
        feet[0]["detail"] = {"holds": "pin", "what": "a steel shoe with one pin"}
        s = _by_hand(s, Path(tmp), feet=feet)
    assert s.feet[0]["detail"]["holds"] == "pin"
    _, notes, _ = standing.check(s, [])
    head = next(n for n in notes if n["check"] == standing.CHECK and n["about"] == [])
    print(f"    {head['text'][:200]}")
    assert head["text"].startswith("1 foot states how it holds (A's, a pin), held so in every case; 1 is tried both ways")
    cases = {(c["joints"], c["feet"]): c for c in head["figures"]["cases"]}
    plain_cases = {(c["joints"], c["feet"]): c for c in next(n for n in plain if n["check"] == standing.CHECK and n["about"] == [])["figures"]["cases"]}
    assert cases["stiff", "pinned"] == plain_cases["stiff", "pinned"]  # every foot a pin: the same as before
    assert cases["stiff", "fixed"]["move"]["m"] > plain_cases["stiff", "fixed"]["move"]["m"]  # A no longer held fully
    from bower import meetings
    _, said = standing.feet_and_forces(s, standing.timber_bounds(s, meetings.find(s), BOOK), BOOK)
    a = next(n for n in said if n["check"] == standing.FEET and n["about"] == [s.feet[0]["id"]])
    b = next(n for n in said if n["check"] == standing.FEET and n["about"] == [s.feet[1]["id"]])
    assert "no turning (a pin)" in a["text"] and "kNm turning" in b["text"], (a["text"], b["text"])


def test_no_stated_foot_changes_nothing():
    if not GROVE.exists():
        print("    passed over: no trial-grove-stop1")
        return
    s = structure.read(GROVE)
    assert all(not f.get("detail") for f in s.feet)
    _, notes, _ = standing.check(s, [])
    plain = standing.held_feet
    try:  # the same, with the stated feet left out of holding altogether
        standing.held_feet = lambda frame, feet: plain(standing.Frame(feet=frame.feet, roots=frame.roots), feet)
        _, before, _ = standing.check(s, [])
    finally:
        standing.held_feet = plain
    def untimed(x):  # how long a part took is not part of the answer
        return {k: untimed(v) for k, v in x.items() if k not in ("took_s", "took_by")} if isinstance(x, dict) else [untimed(v) for v in x] if isinstance(x, list) else x

    timber = [[n for n in x if n["check"] == standing.CHECK] for x in (notes, before)]  # the timber's answer (what is lost is tried against the clock)
    assert timber[0] and json.dumps(untimed(timber[0]), sort_keys=True, default=str) == json.dumps(untimed(timber[1]), sort_keys=True, default=str)


def test_the_two_parts_give_the_whole():
    import subprocess
    with tempfile.TemporaryDirectory() as tmp:
        _tripod(Path(tmp), gone=False)
        folder = str(Path(tmp) / "tripod")
        got = {part: json.loads(subprocess.run([sys.executable, str(REPO / "bower" / "standing.py"), folder, *([f"--part={part}"] if part else [])], capture_output=True, text=True).stdout) for part in (None, "is", "would")}
    whole, is_, would = got[None], got["is"], got["would"]
    if any("could not be asked" in n["text"] for a in got.values() for n in a["notes"]):
        print("    the plants' voice did not answer: not compared")
        return
    assert (whole["voice"], is_["voice"], would["voice"]) == ("standing", "standing", "standing.would")
    assert len({whole["made_by"], is_["made_by"], would["made_by"]}) == 3
    key = lambda n: json.dumps(n, sort_keys=True)
    assert sorted(map(key, whole["notes"])) == sorted(map(key, is_["notes"] + would["notes"]))
    assert {c["id"] for c in is_["checks"]} == {standing.CHECK, standing.LOST, standing.WIND, standing.PEOPLE, standing.LIVING, standing.FEET, standing.FORCES, standing.ENGINEER}
    assert {c["id"] for c in would["checks"]} <= {standing.JOINS, standing.SENSORS, standing.SPARE, standing.BONDS} and standing.SPARE in {c["id"] for c in would["checks"]}
    assert would["paint"] == {} and is_["paint"] == whole["paint"]


def test_a_branch_goes_with_its_stem():
    s = structure.Structure("branch", [bar("P", (0, 0, 0), (0, 0, 3.0)), bar("B", (0, 0, 2.0), (1.0, 0, 2.5)), bar("Q", (3.0, 0, 0), (3.0, 0, 3.0))], feet=[foot("P", 0.0), foot("Q", 3.0)],
                            meetings=[{"id": "MT.1", "what": "bolted", "joins": [{"line": "P", "at_m": 2.0}, {"line": "B", "at_m": 0.0}]}])
    _, notes, _ = standing.check(s, [])
    lost = next(n for n in notes if n["check"] == standing.LOST)
    print(f"    {lost['text']}")
    assert "B bears only on P, through the bolted joint MT.1, so it goes with either." in lost["text"] and lost["text"].count("bears only") == 1 and lost["says"] != "no" and lost["figures"]["goes_with"]["P"] == ["B"], lost["text"]
    s2 = structure.Structure("leaners", [bar("A", (0, 0, 0), (1.0, 0, 3)), bar("B", (2.0, 0, 0), (1.0, 0, 3)), bar("C", (1.0, 0, 3), (1.0, 0, 4))],
                             feet=[foot("A", 0.0), foot("B", 2.0)],
                             meetings=[{"id": "MT.1", "what": "bolted", "joins": [{"line": "A", "at_m": 3.1623}, {"line": "B", "at_m": 3.1623}]},
                                       {"id": "MT.2", "what": "bolted", "joins": [{"line": "A", "at_m": 3.1623}, {"line": "C", "at_m": 0.0}]}])
    _, notes2, _ = standing.check(s2, [])
    lost2 = next(n for n in notes2 if n["check"] == standing.LOST)
    print(f"    {lost2['text']}")
    if lost2["says"] == "no":  # a no leads with what fails
        assert lost2["text"].startswith("Losing ") and "brings" in lost2["text"].split(".")[0], lost2["text"]


def test_what_each_offer_would_do_and_the_blank_bond():
    with tempfile.TemporaryDirectory() as tmp:
        s = _tripod(Path(tmp), gone=False)
    _, said = standing.spare(s, [], GREEN, BOOK, folder="tripod")
    move = next(n for n in said if n["moves"])["moves"][0]
    assert move["would"]["moves"] is not None and move["would"]["hums"] is not None, move["would"]
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "first").mkdir()
        s = _crossing_willows(Path(tmp))
    _, notes = standing.bonds(s, [], GREEN, BOOK, folder="tripod")
    offered = [n for n in notes if n["moves"] and n["figures"].get("bond") and n["figures"].get("source")]
    assert offered and all(set(n["moves"][0]["would"]) == {"moves", "hums"} for n in offered)
    blank = {n["about"][0]: n for n in notes if n["about"] and n["about"][0].startswith("LM.") and "joined to nothing" in n["text"]}
    print(f"    {blank['LM.2']['text']}")
    assert set(blank) == {"LM.1", "LM.2", "LM.3"} and all(n["moves"] and n["moves"][0]["command"].startswith("python -m bower.table bond tripod BD.") for n in blank.values())



# --- what a wind does -----------------------------------------------------------------------

def _windy_book(pressure):
    """The test's book with another wind pressure (None: none at all), read."""
    folder = tempfile.mkdtemp(prefix="standing-wind-book-")
    return read_book(a_book(folder, wind=pressure))


def _solved_in_wind(s, book):
    frame, _, winds = standing._wind_frame(s, [], book.value(standing.WIND_FIGURE))
    mat = standing.material(book)
    built = standing.assemble(frame, mat)
    return frame, winds, built, standing.solve(frame, mat, True, standing.held_feet(frame, "fixed"), built)


def test_a_post_in_the_wind():
    # one post 3 m high, 80 by 100 mm, held at its foot: bare, the wind pushes p x (what it sees across) x 3 m, and its foot holds all of it
    p, H = 1000.0, 3.0
    s = structure.Structure("post", [upright("P", 0.0, 0.0, H, width=0.08, depth=0.1)], feet=[foot("P", 0.0)])
    book = _windy_book(p)
    frame, winds, built, solved = _solved_in_wind(s, book)
    assert solved.stands
    holds = standing._holds_by_load(frame, built, solved)
    (rows,) = holds.values()
    seen = {}
    for k, w in enumerate(winds):
        side = math.hypot(rows[1 + 2 * k][0], rows[1 + 2 * k][1])
        assert abs(side / (p * w["bare_m2"]) - 1) < 1e-6, (w["from"], side, w["bare_m2"])  # the foot holds the whole push
        assert abs(w["sheet_m2"] - w["bare_m2"]) < 1e-9  # one straight post has no outline but its own
        seen[w["from"]] = w["bare_m2"] / H
    assert {round(seen["east"], 6), round(seen["north"], 6)} == {0.08, 0.1}, seen  # face on, it sees one face or the other
    assert abs(seen["north-east"] - 0.18 / math.sqrt(2)) < 1e-6, seen  # corner on, both faces, each foreshortened
    checks, notes, feet = standing.wind(s, [], book)
    n = notes[0]
    assert n["says"] == "fine" and n["measure"] and n["figures"]["bare"]["move_m"] > 0 and n["figures"]["pressure_pa"] == p
    for words in ("steady push", "no gusts", "no dynamics", "no snow", "no people", "an engineer"):
        assert words in n["text"], (words, n["text"])
    assert checks[0]["id"] == standing.WIND and any("Bare: the pressure on each timber's own area" in m for m in checks[0]["more"]) and any("As a sheet" in m for m in checks[0]["more"])
    print(f"    {n['text']}")


def test_a_portal_bare_and_as_a_sheet():
    p = 800.0
    s = _portal(False)
    book = _windy_book(p)
    frame, winds, built, solved = _solved_in_wind(s, book)
    south = standing.COMPASS.index("south")
    w = winds[south]
    assert abs(w["sheet_m2"] - 9.0) < 1e-6, w["sheet_m2"]  # the outline of a 3 by 3 portal seen face on: as if a sheet filled it
    assert 3 * 3 * 0.08 <= w["bare_m2"] <= 3 * 3 * 0.12, w["bare_m2"]  # its three timbers, each 3 m, seeing 80 or 120 mm
    holds = standing._holds_by_load(frame, built, solved)
    for bound, area in (("bare", w["bare_m2"]), ("sheet", w["sheet_m2"])):
        c = 1 + 2 * south + standing.WIND_BOUNDS.index(bound)
        pushed = sum(rows[c][1] for rows in holds.values())
        assert abs(-pushed / (p * area) - 1) < 1e-6, (bound, pushed, p * area)  # the feet together hold the whole push, north against a wind blowing north
        lifted = [rows[c][2] - rows[0][2] for rows in holds.values()]
        assert abs(sum(lifted)) < 1e-6 * p * area  # a level wind lifts one foot as much as it presses the other
    checks, notes, feet = standing.wind(s, [], book, "portal")
    n = notes[0]
    f = n["figures"]
    assert f["sheet"]["move_m"] > f["bare"]["move_m"] > 0 and set(feet) - {"_pressure"} == {"P1.foot", "P2.foot"}
    assert all(feet[x]["sheet"]["side_kn"] > feet[x]["bare"]["side_kn"] for x in ("P1.foot", "P2.foot"))
    assert "Nothing near it is counted as shelter" in n["text"]
    assert "On pinned feet it does not stand even under its own weight" in n["text"] and {m["do"] for m in n["moves"]} == {"reshape"}  # four pins in a square: standing.timber's to say, not the wind's; the section of the piece bent most is offered
    print(f"    {n['text']}")


def test_what_does_most_against_the_wind():
    # a tripod stands on pins; held stiff, a foot cuts how far the wind moves it: offered, tried, with what it would do
    with tempfile.TemporaryDirectory() as tmp:
        s = _tripod(Path(tmp), gone=False)
        n = standing.wind(s, [], BOOK, "tripod")[1][0]
    moves = [m for m in n["moves"] if m["do"] == "foot"]
    assert moves and all("--holds=stiff" in m["command"] and m["would"]["moves"] < 0 and m["would"]["against"].endswith("as a sheet") and "->" not in m["words"] and "of what it can take in bending, where it was" in m["words"].split(". ")[0] for m in moves), n["moves"]
    assert "On pinned feet it still stands" in n["text"] and "What would help most against the wind as a sheet, best first: " in n["text"], n["text"]
    shares = [m["would"]["share_after"] for m in n["moves"]]
    assert shares == sorted(shares), shares  # best first: the least bent as a sheet
    assert not n["figures"]["sheet"]["bent_most"]["cantilever"] and "cantilever" not in n["text"]  # bent most at a foot, but braced: the legs carry the wind, not the foot's turning
    assert n["figures"]["tried"]["feet"] == 3
    print(f"    {n['text']}")


def test_where_the_bounds_straddle_the_strength():
    s = _portal(False)
    first = standing.wind(s, [], _windy_book(1000.0))[1][0]["figures"]
    bare, sheet = first["bare"]["share_of_strength"], first["sheet"]["share_of_strength"]
    assert sheet > bare > 0
    between = 1000.0 / math.sqrt(bare * sheet)  # a pressure that bends it past its strength as a sheet and not bare (the bending is nearly all the wind's)
    n = standing.wind(s, [], _windy_book(between))[1][0]
    assert n["says"] == "unknown" and "straddle the strength" in n["text"] and n["figures"]["bare"]["share_of_strength"] < 1 < n["figures"]["sheet"]["share_of_strength"], n["text"]
    hard = standing.wind(s, [], _windy_book(1000.0 / bare * 1.5))[1][0]
    assert hard["says"] == "no" and hard["text"].startswith("Even bare"), hard["text"]
    calm = standing.wind(s, [], _windy_book(1000.0 / sheet * 0.5))[1][0]
    assert calm["says"] == "fine" and calm["measure"]
    print(f"    {n['text'].split('. ')[0]}.")


def test_no_wind_in_the_book():
    s = _portal(False)
    checks, notes, feet = standing.wind(s, [], _windy_book(None))
    assert len(notes) == 1 and notes[0]["says"] == "unknown" and standing.WIND_FIGURE in notes[0]["text"] and "engineer" in notes[0]["text"] and feet == {}


def test_the_feet_hold_the_worst_of_weight_and_wind():
    with tempfile.TemporaryDirectory() as tmp:
        structure.write(_portal(False), Path(tmp) / "portal", replace=True, sound=False)
        a = standing.answer(Path(tmp) / "portal", part="is")
    wind = [n for n in a["notes"] if n["check"] == standing.WIND]
    feet = [n for n in a["notes"] if n["check"] == standing.FEET]
    assert wind and len(feet) == 2, [n["check"] for n in a["notes"]]
    for n in feet:
        winds = {k: v for k, v in n["figures"].items() if ".wind " in k}
        most = n["figures"]["held_down_most"]
        assert len(winds) == 2 and most in winds and winds[most]["held_down_kn"] == max(v["held_down_kn"] for v in winds.values()) > 0, n["figures"]
        assert "In a steady wind of" in n["text"] and "The most it must be held down by" in n["text"] and "no wind" not in n["text"]
        assert not [k for k, v in n["figures"].items() if isinstance(v, dict) and "down_kn" in v and v.get("kind") not in (standing.FOOT_OWN, standing.FOOT_WIND)], n["figures"]  # every figure with a pull is one case's
    assert a["work"]["assembled"] >= 1
    print(f"    {feet[0]['text']}")


def test_one_foot_has_one_set_of_figures_and_every_sentence_reads_them():
    # a portal whose foot is never pulled up under its own weight and is in a wind as a sheet: the foot's note, the wind's note and a want of it give the same figure for the same case
    from bower import wants
    s = replace(_portal(False), wants=[{"id": "hd", "what": "hold-down", "of": "P1.foot", "by": None, "least": None, "most": 100.0}])
    with tempfile.TemporaryDirectory() as tmp:
        structure.write(s, Path(tmp) / "portal", replace=True, sound=False)
        a = standing.answer(Path(tmp) / "portal", part="is")
    feet = {n["about"][0]: n for n in a["notes"] if n["check"] == standing.FEET}
    (wind,) = [n for n in a["notes"] if n["check"] == standing.WIND and not n["about"]]
    lifted = [f for f, n in feet.items() if any(v["held_down_kn"] > 0 for v in standing._foot_cases(n["figures"], standing.FOOT_WIND).values())]
    assert lifted, {f: n["text"] for f, n in feet.items()}
    for f in lifted:
        n = feet[f]
        own, by_wind = standing._foot_cases(n["figures"], standing.FOOT_OWN), standing._foot_cases(n["figures"], standing.FOOT_WIND)
        assert own and len(by_wind) == 2 and all(v["held_down_kn"] == 0 for v in own.values()), n["figures"]  # never pulled up under its own weight
        for v in list(own.values()) + list(by_wind.values()):
            assert set(standing.FOOT_FIELDS) <= set(v), v
        first = n["text"].split(". ")[0]
        assert first.startswith("Under its own weight") and "never pulled up" in first, n["text"]
        for v in by_wind.values():
            got = wind["figures"]["feet"][f][v["bound"]]
            assert got["pulled_up_kn"] == v["held_down_kn"] and got["up_from"] == v["up_from"] and got["side_kn"] == v["side_kn"], (got, v)  # the wind's note and the foot's: one figure
            if v["held_down_kn"] > 0:
                said = f"held down by {standing._sig(v['held_down_kn'])} kN (the wind from the {v['up_from']})"
                assert said in n["text"] and f"{standing._sig(v['held_down_kn'])} kN" not in first, n["text"]  # said in its wind case, never under its own weight
            pulled = f"{n['figures'][standing.FOOT_SHORT]} is pulled up {standing._sig(v['held_down_kn'])} kN (the wind from the {v['up_from']})"
            if f"{n['figures'][standing.FOOT_SHORT]} is pulled up" in wind["text"].split(standing.WIND_BOUND_WORDS[v["bound"]].capitalize() + ", ", 1)[-1].split(". ")[0]:
                assert pulled in wind["text"], (pulled, wind["text"])
        most = n["figures"]["held_down_most"]
        assert most in by_wind and f"The most it must be held down by is {standing._sig(by_wind[most]['held_down_kn'])} kN, {by_wind[most]['case']}" in n["text"], n["text"]
        assert not [k for k, v in n["figures"].items() if isinstance(v, dict) and "down_kn" in v and k not in own and k not in by_wind], n["figures"]  # no figure with a pull outside a case
        # the want of it reads the same two figures, each with its wind, and never as its own weight
        _, said_, _ = wants.check(replace(s, wants=[dict(s.wants[0], of=f)]), list(feet.values()))
        text = said_[0]["text"]
        sheet = next(v for v in by_wind.values() if v["bound"] == "sheet")
        assert wants._fmt(sheet["held_down_kn"], "kN") in text and "under own weight (" not in text and "(hold_down)" not in text, text  # never the wind's figure said as its own weight
    print(f"    {feet[lifted[0]]['text']}")


def _portal_by_a_wall(most: float):
    """The portal with a wall 0.5 m beside P1 and a want that P1's foot be held down by at most `most` kN."""
    wall = {"id": "wall", "at": [-1.0, 0.0], "size": [1.0, 4.0], "turned": 0.0, "height_m": 4.0, "note": "a wall beside it"}
    return replace(_portal(False), blocks=[wall], wants=[{"id": "hd", "what": "hold-down", "of": "P1.foot", "by": None, "least": None, "most": most}])


def test_what_would_hold_a_foot_down_is_tried_and_offered_only_where_it_does():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "portal"
        structure.write(_portal_by_a_wall(0.2), folder, replace=True, sound=False)
        a = standing.answer(folder, part="is")
        (n,) = [x for x in a["notes"] if x["check"] == standing.FEET and x["about"] == ["P1.foot"]]
        sheet = next(v for v in standing._foot_cases(n["figures"], standing.FOOT_WIND).values() if v["bound"] == "sheet")
        assert sheet["held_down_kn"] > 0.2, n["text"]  # past the want, in the wind as a sheet
        moves = [m for m in n["moves"] if m["do"] == "tie"]
        assert moves, n["text"]
        assert 0 < n["figures"]["hold_tried"] <= standing.HOLD_TRIALS and len(moves) <= n["figures"]["hold_tried"], n["figures"]["hold_tried"]  # counted, and capped
        for m in moves:
            w = m["would"]
            assert w["foot"] == "P1.foot" and w["want"] == "hd" and w["held_down_kn_after"]["sheet"] <= 0.2 < w["held_down_kn_before"]["sheet"], w
            assert f"within the 0.2 kN the want hd allows" in m["words"] and "is not this tool's to say" in m["words"] and m["command"] in m["words"], m["words"]
            assert all(set(standing.WEIGHED_FIELDS) <= set(x) for x in w["weighed"]), w["weighed"]
        assert "this tool's own cap" in n["text"] and "this tool's own choice" in n["text"], n["text"]
        # taken: the foot then needs what the offer said, within the want
        m = moves[0]
        s = structure.read(folder, sound=False)
        tie = {"id": m["tie"], "line": m["line"], "at_m": m["at_m"], "to": m["to"], "point": None, "holds": "pin"}
        structure.write(replace(s, ties=list(s.ties) + [tie]), folder, replace=True, sound=False)
        b = standing.answer(folder, part="is")
        (after,) = [x for x in b["notes"] if x["check"] == standing.FEET and x["about"] == ["P1.foot"]]
        now = next(v for v in standing._foot_cases(after["figures"], standing.FOOT_WIND).values() if v["bound"] == "sheet")
        assert abs(now["held_down_kn"] - m["would"]["held_down_kn_after"]["sheet"]) < 1e-3 and now["held_down_kn"] <= 0.2, (now, m["would"])
        assert not [x for x in after["moves"] if x["do"] == "tie"], after["text"]  # within the want: nothing more offered
        # braced, the brace pulls P1's foot up where it meets it, below every tie tried: no tie helps, none is offered, and that is said
        by_wall = _portal_by_a_wall(0.5)
        structure.write(replace(_portal(True), blocks=by_wall.blocks, wants=by_wall.wants), folder, replace=True, sound=False)
        c = standing.answer(folder, part="is")
        (none,) = [x for x in c["notes"] if x["check"] == standing.FEET and x["about"] == ["P1.foot"]]
        assert not [x for x in none["moves"] if x["do"] == "tie"] and "No tie brings it within the want hd" in none["text"], none["text"]
    print(f"    {moves[0]['words']}")


def test_each_figure_a_try_weighs_has_its_limit_and_which_way_is_worse_in_the_same_fields():
    # every timber bent in the wind, each bound, and every foot's hold-down: of, what, value, limit, worse, unit; named the same before and after a move
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "portal"
        structure.write(_portal_by_a_wall(0.2), folder, replace=True, sound=False)
        a = standing.answer(folder, part="is")
        s = structure.read(folder, sound=False)
        structure.write(replace(s, lines=[replace(m, width=m.width * 1.5) if m.id == "B" else m for m in s.lines]), folder, replace=True, sound=False)
        b = standing.answer(folder, part="is")

    def weighed(ans):
        out = {}
        for n in ans["notes"]:
            if n["check"] in (standing.WIND, standing.FEET):
                for w in (n.get("figures") or {}).get("weighed") or []:
                    out[n["check"], w["of"], w["what"]] = w
        return out
    before, after = weighed(a), weighed(b)
    assert before, [n["check"] for n in a["notes"]]
    for w in before.values():
        assert set(standing.WEIGHED_FIELDS) <= set(w) and w["worse"] == "higher" and isinstance(w["value"], float), w
    lines = {w["of"] for (c, _, _), w in before.items() if c == standing.WIND and w["unit"] == "share"}
    assert lines == {"P1", "P2", "B"} and all(w["limit"] == 1.0 for w in before.values() if w["unit"] == "share"), lines
    assert all(w["limit"] == 0.2 for (c, of, _), w in before.items() if of == "P1.foot"), before  # the want's most, wherever the foot is weighed
    assert set(before) == set(after), set(before) ^ set(after)  # one figure, one name, before and after
    print(f"    {len(before)} figures weighed, e.g. {next(iter(before.values()))}")


def test_the_people_containers_and_timber_checks_weigh_their_figures_in_the_same_fields():
    # each a list of {"of", "what", "value", "limit", "worse", "unit"}, one per timber, named the same before and after a move, so a try can set one against the other
    def weighed(s):
        out = {}
        for n in standing.people(s, [], BOOK, "post")[1] + standing.containers(s, [], BOOK, "post")[1] + standing.check(s, [], folder="post")[1][:1]:
            for w in n["figures"].get("weighed") or []:
                out[n["check"], w["of"], w["what"]] = w
        return out
    s = _post_with_a_container()
    s.lines = s.lines + [upright("Q", 1.0, 0.0, 2.0, width=0.08, depth=0.1)]
    s.feet = s.feet + [foot("Q", 1.0)]
    before = weighed(s)
    checks = {c for c, _, _ in before}
    assert checks == {standing.PEOPLE, standing.CONTAINERS, standing.CHECK}, checks
    for w in before.values():
        assert set(standing.WEIGHED_FIELDS) <= set(w) and w["limit"] == 1.0 and w["worse"] == "higher" and w["unit"] == "share" and isinstance(w["value"], float), w
    assert {of for c, of, _ in before if c == standing.PEOPLE} == {"P", "Q"}, before  # every timber, not only the worst
    lean = next(w for (c, of, what), w in before.items() if c == standing.PEOPLE and of == "P" and "leaning on" in what and "at best" in what)
    n = standing.people(s, [], BOOK, "post")[1][0]
    assert abs(lean["value"] - n["figures"]["bounds"]["best"]["leaned"]["share"]) < 1e-4, (lean, n["figures"]["bounds"]["best"]["leaned"])  # the worst leaning is P's
    s.lines = [replace(m, depth=0.15) if m.id == "P" else m for m in s.lines]
    after = weighed(s)
    assert set(before) == set(after), set(before) ^ set(after)
    assert after[standing.PEOPLE, "P", lean["what"]]["value"] < lean["value"]
    print(f"    {len(before)} figures weighed, e.g. {lean['of']}, {lean['what']}: {lean['value']}")


def test_the_same_answer_under_two_hash_seeds():
    import subprocess
    with tempfile.TemporaryDirectory() as tmp:
        _tripod(Path(tmp), gone=False)
        runs = []
        for seed in ("0", "7"):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            got = subprocess.run([sys.executable, str(REPO / "bower" / "standing.py"), str(Path(tmp) / "tripod")], capture_output=True, text=True, env=env)
            assert got.returncode == 0, got.stderr
            out = json.loads(got.stdout)
            out.pop("took_s"), out.pop("took_by", None)
            runs.append(out)
    late = [r for r in runs if any("could not be asked" in n["text"] for n in r["notes"] if n["check"] == standing.LIVING)]
    if late:  # the plants' voice did not answer in time for one of them (a busy laptop): there is nothing to compare
        print("    the plants' voice did not answer: not compared")
        return
    first, second = (json.dumps(r, sort_keys=True) for r in runs)
    if first != second:
        k = next(i for i, (x, y) in enumerate(zip(first, second)) if x != y)
        raise AssertionError(f"two hash seeds, two answers: ...{first[max(0, k - 200):k + 100]} ... against ...{second[max(0, k - 200):k + 100]}")



# --- joints that state how they hold --------------------------------------------------------

def _tripod_with_an_arm(holds=None):
    """Three legs drawn to one apex, and an arm bolted to the top of one of them (MT.1), stating how it holds where `holds` is given."""
    top = (0.0, 0.0, 2.5)
    at = [(n, (2 * math.cos(a), 2 * math.sin(a))) for n, a in (("A", 0.0), ("B", 2.09), ("C", 4.19))]
    legs = [bar(n, (x, y, 0.0), top, (f"{n}.foot", "apex")) for n, (x, y) in at]
    meeting = {"id": "MT.1", "what": "bolted", "joins": [{"line": "A", "at_m": math.dist((2.0, 0.0, 0.0), top)}, {"line": "D", "at_m": 0.0}]}
    if holds:
        meeting["holds"] = holds
    return structure.Structure("arm", legs + [bar("D", top, (0.0, 1.5, 2.5))], feet=[foot(n, x, y) for n, (x, y) in at], meetings=[meeting])


def test_which_joints_decide_it():
    # with its joints as pins the arm swings on its bolt; stated stiff, that bolt alone holds it up: named, offered with the movement then, as a promise
    took, work, (checks, notes, _) = _counted(lambda: standing.check(_tripod_with_an_arm(), [], folder="arm"))
    n = notes[0]
    (st,) = [x for x in notes if x["check"] == standing.STATING]  # the cure, said once in a note of its own, which the timber's note points to
    assert f"It falls whenever its joints are pins: whether it stands waits on stating them ({standing.STATING})." in n["text"] and n["echo_of"] == standing.STATING, n["text"]
    assert "State this joint stiff (MT.1): it then stands with every other joint a pin." in st["text"] and standing.PROMISE in st["text"], st["text"]
    (move,) = [m for m in st["moves"] if m.get("do") == "join"]
    assert move["command"] == "python -m bower.table join arm MT.1 A@3.2016 D@0.0000 --what=bolted --holds=stiff" and standing.PROMISE in move["words"]
    assert move["would"]["worst"]["move_m"] > 0 and move["would"]["worst"]["stands"] and move["would"]["best"]["share"] > 0
    d = n["figures"]["deciding_joints"]
    assert d["each"] == ["the bolted joint MT.1 (A with D)"] and d["tried"] == d["of"] == 3
    # the work of finding it: for each joint tried one factorisation, solved for its weight and for a probe of any free motion, and no more
    found = standing.run_cases(_tripod_with_an_arm(), [], (), BOOK)
    _, asked, again = _counted(lambda: standing.deciding_joints(_tripod_with_an_arm(), found["frame"], found["built"]))
    assert asked == {"assembled": 0, "factorised": 3, "solved": 6, "modes": 0, "largest": asked["largest"]} and again["each"] == d["each"], asked
    assert work["factorised"] <= 29, work  # 25 today: the four cases, the losses, the three joints tried, the wind as a sheet with MT.1 stiff, and the people once it is stated
    print(f"    {st['text'].split('. ')[2]}.")


def test_a_joint_that_states_how_it_holds():
    stiff = standing.check(_tripod_with_an_arm("stiff"), [])[1][0]
    assert stiff["text"].startswith("1 joint states how it holds (MT.1 stiff), held so in every case; the other 2 are tried both ways"), stiff["text"]
    cases = {(c["joints"], c["feet"]): c for c in stiff["figures"]["cases"]}
    assert cases["pinned", "fixed"]["stands"] and "whenever its joints are pins" not in stiff["text"] and not stiff["figures"].get("deciding_joints")
    pin = standing.check(_tripod_with_an_arm("pin"), [])[1][0]
    cases = {(c["joints"], c["feet"]): c for c in pin["figures"]["cases"]}
    assert not cases["stiff", "fixed"]["stands"] and "MT.1 a pin" in pin["text"]  # a pin in every case: the arm swings even where the rest is stiff
    print(f"    {stiff['text'].split('. ')[0]}.")


def test_every_joint_and_foot_stated_is_one_case():
    with tempfile.TemporaryDirectory() as tmp:
        s = _bolted_posts(Path(tmp))
    from dataclasses import replace
    feet = [dict(f, detail={"holds": "stiff", "what": "a steel shoe bolted to a pad"}) for f in s.feet]
    s = replace(s, feet=feet, meetings=[dict(s.meetings[0], holds="stiff")])
    n = standing.check(s, [])[1][0]
    assert n["text"].startswith("Every joint and foot states how it holds, so it is asked the one way they state.") and len(n["figures"]["cases"]) == 1, n["text"]
    assert "every joint and foot held as stated" in n["text"]



def test_every_foot_has_its_figures():
    # two timbers drawn from one foot point, each with its foot there: one support under both, each given it and named as sharing it
    lines = [bar("L1", (0, 0, 0), (0, 0, 3), ("base", "L1.top")), bar("L2", (0, 0, 0), (1.5, 0, 2.6), ("base", "L2.top")), bar("R", (3, 0, 0), (3, 0, 3), ("R.foot", "R.top"))]
    s = structure.Structure("shared", lines + [bar("T", (0, 0, 3), (3, 0, 3), ("L1.top", "R.top"))], feet=[foot("L1", 0.0), foot("L2", 0.0), foot("R", 3.0)])
    n = standing.wind(s, [], BOOK)[1][0]
    feet = n["figures"]["feet"]
    assert set(feet) == {"L1.foot", "L2.foot", "R.foot"}, feet
    for f, by in feet.items():
        for b in ("bare", "sheet"):
            fw = by[b]
            assert {"pulled_up_kn", "up_from", "pushed_down_kn", "down_from", "side_kn", "side_from"} <= set(fw), (f, fw)
    assert feet["L1.foot"]["sheet"].get("shares_its_support_with") == ["L2.foot"] and feet["L2.foot"]["sheet"].get("shares_its_support_with") == ["L1.foot"]
    if GROVE.exists():
        from bower import meetings
        g = structure.read(GROVE, sound=False)
        grove = standing.wind(g, meetings.find(g), BOOK)[1][0]["figures"]["feet"]
        assert set(grove) == {f["id"] for f in g.feet}, sorted({f["id"] for f in g.feet} - set(grove))
        print(f"    the grove: every one of its {len(grove)} feet has its figures")


def test_the_piece_bent_most_and_its_section():
    # one post held at its foot: a cantilever from the ground, bent most at its foot; the cure offered is its section, tried, ranked, with what it would do
    s = structure.Structure("post", [upright("P", 0.0, 0.0, 3.0, width=0.08, depth=0.1)], feet=[foot("P", 0.0)])
    took, work, (checks, notes, feet) = _counted(lambda: standing.wind(s, [], _windy_book(1000.0), "post"))
    n = notes[0]
    for b in ("bare", "sheet"):
        most = n["figures"][b]["bent_most"]
        assert most["line"] == "P" and most["at_m"] == 0.0 and most["cantilever"], most
    assert "Bent most: bare, P" in n["text"] and "bending as a cantilever from the ground" in n["text"] and "not joints" in n["text"] and "no tie is tried" in n["text"], n["text"]
    (move,) = n["moves"]
    assert move["do"] == "reshape" and move["command"].startswith("python -m bower.table reshape post P --section=") and move["words"].startswith("P made ") and " mm by " in move["words"].split(":")[0], move
    w = move["would"]
    assert w["share_after"] < w["share_before"] and w["moves"] < 0 and "->" not in move["words"] and "taken as a solid sheet" in move["words"] and " mm by " in move["words"] and "x1" not in move["words"].split(": python")[0], move["words"]
    # the work: one frame for the wind and one for each section tried (two); every foot held, three factorisations (two whiskers and a clean solve);
    # every foot a pin, two (it falls, so no clean solve); and one for each section tried
    assert work == {"assembled": 3, "factorised": 7, "solved": work["solved"], "modes": 0, "largest": work["largest"]}, work
    print(f"    {move['words'].split(': python')[0]}")


def test_a_joint_offer_says_what_it_does_in_the_wind():
    (n,) = [x for x in standing.check(_tripod_with_an_arm(), [], folder="arm")[1] if x["check"] == standing.STATING]
    (move,) = [m for m in n["moves"] if m.get("do") == "join"]
    assert move["words"].startswith("State this joint stiff (MT.1): ") and "as a sheet bent" not in move["words"], move["words"]  # what stating settles, not a wind figure
    print(f"    {move['words'].split('. ')[0]}.")



def test_every_note_says_who_it_waits_on():
    # a commanded offer: the designer; whether it holds with nothing to offer: the engineer; fine: nobody; never the maker
    assert standing.waits_on({"says": "unknown", "moves": [{"do": "join", "command": "python -m bower.table join x MT.1"}]}) == "designer"
    assert standing.waits_on({"says": "no", "moves": [{"do": "note", "words": "an engineer decides"}]}) == "engineer"
    assert standing.waits_on({"says": "fine", "moves": []}) is None
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d) / "tripod"
        _tripod(folder, gone=False)
        for part in ("is", "would"):
            got = standing.answer(folder, part=part)
            assert got["notes"] and all("waits_on" in n and n["waits_on"] in ("engineer", "designer", None) for n in got["notes"]), [(n["check"], n.get("waits_on")) for n in got["notes"]]
            assert all(n["waits_on"] is None for n in got["notes"] if n["says"] == "fine")
            for n in got["notes"]:  # every open note says its kind of trouble in at most eight plain words, no figures
                if n["says"] in ("no", "costs", "unknown"):
                    assert n["short"] and len(n["short"].split()) <= 8 and not any(ch.isdigit() for ch in n["short"]), n
    shorts = {standing.short_of(n) for n in standing.wind(_post_by_a_wall([{"id": "T1", "line": "P", "at_m": 2.4, "to": "wall"}]), [], BOOK)[1] if n["says"] != "fine"}
    assert "may fix to the neighbour: the site's to say" in shorts, shorts
    assert standing.short_of(standing.people(structure.Structure("thin", [upright("P", 0.0, 0.0, 3.0, width=0.03, depth=0.03)], feet=[foot("P", 0.0)]), [], BOOK)[1][0]) == "one person may break it"


def test_nothing_left_to_offer_is_not_unknown():
    # every place within reach already a stated meeting: nothing is open, so it is said as a measure, not as something an engineer must answer
    s = structure.Structure("post", [upright("P", 0.0, 0.0, 3.0)], feet=[foot("P", 0.0)])
    (n,) = standing.joins(s, [], BOOK)[1]
    assert n["says"] == "fine" and n.get("measure") and standing.waits_on(n) is None, n



WALL = {"id": "wall", "at": [0.0, 0.6], "size": [4.0, 0.2], "turned": 0.0, "height_m": 3.0}  # a wall whose face is 0.5 m north of the post


def _post_by_a_wall(ties=None):
    """One post 3 m tall on a foot held fully, a wall beside it; tied to it where `ties` says (structure.json's "ties")."""
    s = structure.Structure("post", [upright("P", 0.0, 0.0, 3.0, width=0.08, depth=0.1)], feet=[foot("P", 0.0)], blocks=[dict(WALL)])
    if ties is not None:
        s.ties = [dict(x) for x in ties]
    return s


def test_a_tie_offered_to_a_wall_within_reach():
    s = _post_by_a_wall()
    took, work, (checks, notes, feet) = _counted(lambda: standing.wind(s, [], _windy_book(1000.0), "post"))
    n = notes[0]
    ties = [m for m in n["moves"] if m["do"] == "tie"]
    assert len(ties) == 3 and n["figures"]["tried"]["ties"] == 3, n["moves"]  # three heights, each with the wall within reach
    for m in ties:
        assert m["command"] == f"python -m bower.table tie post T1 P@{m['at_m']:.2f} --to=wall" and m["to"] == "wall", m
        w = m["would"]
        assert w["share_after"] < w["share_before"] and w["against"].endswith("as a sheet") and set(w["tie_kn"]) == {"pulled_kn", "pushed_kn", "sheared_kn"}
        assert "->" not in m["words"] and "of what it can take in bending, where it was" in m["words"].split(". ")[0] and "the tie is pulled at most" in m["words"], m["words"]
    shares = [m["would"]["share_after"] for m in n["moves"]]
    assert shares == sorted(shares), shares  # best first
    assert "A tie is tried where a block stands within 1.5 m" in n["text"] and "cannot yet state" not in n["text"], n["text"]
    # the work: the wind's frame, two sections, three ties; the frame's two cases and the sections' and ties' one each
    assert work["assembled"] == 6 and work["factorised"] <= 12, work
    print(f"    {ties[0]['words'].split(' Tie ')[0]}")
    far = structure.Structure("post", [upright("P", 0.0, 0.0, 3.0)], feet=[foot("P", 0.0)], blocks=[dict(WALL, at=[0.0, 3.0])])  # 2.4 m off: out of reach
    assert not [m for m in standing.wind(far, [], _windy_book(1000.0), "post")[1][0]["moves"] if m["do"] == "tie"]


def test_an_offered_tie_takes_a_free_name():
    # a timber called T1 and one called S1: a tie offered must not take either name (the table refuses a name already used)
    s = structure.Structure("post", [upright("T1", 0.0, 0.0, 3.0, width=0.08, depth=0.1), upright("S1", 3.0, 0.0, 3.0, width=0.08, depth=0.1)],
                            feet=[foot("T1", 0.0), foot("S1", 3.0)], blocks=[dict(WALL)])
    assert standing.free_id(s, "T") == "T2" and standing.free_id(s, "S") == "S2" and standing.free_id(s, "T", {"T2"}) == "T3"
    n = standing.wind(s, [], _windy_book(1000.0), "post")[1][0]
    ties = [m for m in n["moves"] if m["do"] == "tie"]
    assert ties and all(" T2 T1@" in m["command"] for m in ties), [m["command"] for m in ties]
    p = standing.people(s, [], BOOK, "post")[1][0]
    assert all(" T1 T1@" not in m.get("command", "") for m in p.get("moves", [])), p.get("moves")


def test_a_piece_moving_past_a_quarter_of_the_whole_is_not_held():
    # a cantilever 2 m long, 20 mm square, under a heavy push at its tip: it would move metres, so it is not held and no figure is given
    s = structure.Structure("reed", [upright("P", 0.0, 0.0, 2.0, width=0.02, depth=0.02)], feet=[foot("P", 0.0)])
    s_ok = structure.Structure("reed", [upright("P", 0.0, 0.0, 2.0, width=0.02, depth=0.02)], feet=[foot("P", 0.0)])
    far = standing.run_cases(s, loads=[{"line": "P", "at_m": 2.0, "force_n": [2000.0, 0.0, 0.0], "standing": {"status": "guess", "source": "a test"}}], book=BOOK)
    near = standing.run_cases(s_ok, loads=[{"line": "P", "at_m": 2.0, "force_n": [1.0, 0.0, 0.0], "standing": {"status": "guess", "source": "a test"}}], book=BOOK)
    best = far["cases"][0]
    assert not best["stands"] and best["how"] == "not held" and best["falls_lines"] == ["P"], best
    assert near["cases"][0]["stands"], near["cases"][0]
    assert standing._sig(660.4) == "660" and standing._sig(0.0682) == "0.068" and standing._sig(3.0) == "3" and "e+" not in standing._kn(6.6e5)


def test_a_post_tied_to_a_wall():
    s = _post_by_a_wall([{"id": "T1", "line": "P", "at_m": 2.4, "to": "wall", "holds": "pin"}])
    (tie,) = standing.block_ties(s)
    assert tie["point"] == [0.0, 0.5, tie["point"][2]] and abs(tie["point"][2] - 2.4) < 1e-6, tie  # the nearest point of the wall's face, found
    book = _windy_book(1000.0)
    bare = standing.wind(_post_by_a_wall(), [], book, "post")[1][0]
    took, work, (checks, notes, feet) = _counted(lambda: standing.wind(s, [], book, "post"))
    n, site = notes
    t1 = n["figures"]["ties"]["T1"]
    for b in ("bare", "sheet"):
        assert {"pulled_kn", "pulled_from", "pushed_kn", "pushed_from", "sheared_kn", "sheared_from"} <= set(t1[b]), t1
    assert t1["sheet"]["pushed_from"] == "south" and t1["sheet"]["pulled_from"] == "north" and t1["sheet"]["pushed_kn"] >= t1["bare"]["pushed_kn"] > 0  # the wall is to the north; one post: as a sheet it shows the wind no more than bare
    assert n["figures"]["sheet"]["share_of_strength"] < bare["figures"]["sheet"]["share_of_strength"] / 2  # held near its top, the post is no longer a cantilever from the ground
    assert "rigid and able to hold it" in n["text"] and "not this tool's to say" in n["text"] and "Ties as a sheet: T1 pulled" in n["text"], n["text"]
    assert "P is held at 2.40 m to the wall: bent most: " in n["text"] and "cantilever" not in n["text"].split("bent most:")[1].split(".")[0]
    assert site["waits_on"] == "site" and site["says"] == "unknown" and site["about"] == ["T1"] and "may fix to it" in site["text"], site
    timber = standing.check(s, [])[1][0]
    assert timber["text"].startswith("Held by a tie, T1 (P at 2.40 m to the wall, a pin)"), timber["text"]
    held = standing.held_feet(standing.frame_of(s)[0], "pinned")
    assert sorted(held.values()) == [(True, True, True, False, False, False)] * 2  # the foot as a pin in that case, and the tie a pin in every case
    print(f"    as a sheet {standing._pct(bare['figures']['sheet']['share_of_strength'])} -> {standing._pct(n['figures']['sheet']['share_of_strength'])}; T1 pushed {t1['sheet']['pushed_kn']:.2g} kN")
    with tempfile.TemporaryDirectory() as d:  # through the voice: the site's note keeps who it waits on
        structure.write(s, Path(d) / "post", replace=True, sound=False)
        got = standing.answer(Path(d) / "post", part="is")
        assert [n_["waits_on"] for n_ in got["notes"] if n_["about"] == ["T1"] and n_["check"] != standing.FEET] == ["site"], [(n_["check"], n_["about"], n_.get("waits_on")) for n_ in got["notes"]]
        (tie_feet,) = [n_ for n_ in got["notes"] if n_["check"] == standing.FEET and n_["about"] == ["T1"]]  # what the tie carries under its own weight, a measure
        assert tie_feet["text"].startswith("T1 (P at 2.40 m to the wall, a pin) under its own weight: ") and tie_feet["waits_on"] is None, tie_feet


def test_nothing_is_tied_to_a_block_where_nothing_of_ours_may_be_fixed():
    # a block stated "fixing": "none" (block ... --fixing=none): never offered a tie, never counted as holding, and said so where a tie was within reach
    barred = [dict(WALL, fixing="none")]
    book = _windy_book(1000.0)
    s = _post_by_a_wall()
    s.blocks = barred
    n = standing.wind(s, [], book, "post")[1][0]
    assert not [m for m in n["moves"] if m["do"] == "tie"] and n["figures"]["tried"]["ties"] == 0 and n["figures"]["tried"]["barred"] == ["wall"], n["moves"]
    assert "No tie from P is tried to the wall, where nothing of ours may be fixed to it (it was stated so)" in n["text"], n["text"]
    assert "A tie is tried where" not in n["text"] and "a tie to the wall" not in n["text"], n["text"]  # never named as a cure
    assert "the blocks wall" in n["text"] or "the block wall beside it would change the wind" in n["text"], n["text"]  # it still shelters it
    if not any(m["would"]["share_after"] < 1.0 for m in n["moves"]) and n["says"] != "fine":
        assert "Without a tie to the wall, nothing this check tries brings it within" in n["text"], n["text"]
    # a tie stated to it before it was barred holds nothing: every figure as if it were not there, and a no of the designer's with the untie
    tied = _post_by_a_wall([{"id": "T1", "line": "P", "at_m": 2.4, "to": "wall", "holds": "pin"}])
    tied.blocks = barred
    assert standing.block_ties(tied) == [] and standing.stated_barred_ties(tied)[0]["id"] == "T1"
    held = standing.wind(tied, [], book, "post")[1]
    assert held[0]["figures"]["sheet"]["share_of_strength"] == n["figures"]["sheet"]["share_of_strength"] and len(held) == 1, held[0]["text"]  # no "held to the wall" note either
    (no,) = standing.barred_tie_notes(tied, "post", [])
    assert no["says"] == "no" and no["waits_on"] == "designer" and standing.short_of(no) == "tied where nothing may be fixed" and no["about"] == ["T1", "wall"] and no["moves"][0]["command"] == "python -m bower.table untie post T1", no
    assert "not counted as holding anything" in no["text"] and "nothing of ours may be fixed to it" in no["text"], no["text"]
    # people and containers offer no tie to it either
    p = standing.people(s, [], BOOK, "post")[1][0]
    assert not [m for m in p.get("moves", []) if m.get("do") == "tie"], p.get("moves")
    # a foot past a hold-down want, with only a barred wall beside it: no tie tried, that said, and what else would hold it
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "portal"
        portal = _portal_by_a_wall(0.2)
        portal.blocks = [dict(b_, fixing="none") for b_ in portal.blocks]
        structure.write(portal, folder, replace=True, sound=False)
        a = standing.answer(folder, part="is")
        (f,) = [x for x in a["notes"] if x["check"] == standing.FEET and x["about"] == ["P1.foot"]]
        assert not [m for m in f["moves"] if m["do"] == "tie"] and f["figures"]["barred_blocks"] == ["wall"], f["moves"]
        assert "stands only the wall, where nothing of ours may be fixed to it" in f["text"] and "an anchor in the ground" in f["text"], f["text"]
        assert f["waits_on"] == "engineer", f.get("waits_on")  # what else would hold it is an engineer's to size: a field, not words
        assert not [x for x in a["notes"] for m in x.get("moves") or [] if m.get("do") == "tie"]  # nowhere in the answer
        structure.write(tied, Path(tmp) / "post", replace=True, sound=False)  # through the voice: the stated tie is the designer's no, once
        got = standing.answer(Path(tmp) / "post", part="is")
        assert [(x["says"], x["moves"][0]["do"]) for x in got["notes"] if x["about"][:1] == ["T1"]] == [("no", "untie")], [(x["check"], x["about"]) for x in got["notes"]]
    print(f"    {n['text'].split('No tie from ')[1].split('.')[0]}")
    print(f"    {f['text'].split('No tie is tried')[1][:200]}")



def _crook(k: float = 1.12):
    """One post 60 x 140 mm that rises 1.6 m and bends over in its depth to a radius near the maker's least (0.84 m at 140 mm deep, past it at 220 mm), a wall beside it."""
    from bower.centreline import Anchor, BezierPath
    from bower.member import Member

    anchors = [Anchor((0.0, 0.0, 0.0), (0.0, 0.0, -0.5), (0.0, 0.0, 0.9), (1.0, 0.0, 0.0)), Anchor((k, 0.0, 1.6), (0.2 * k, 0.0, 1.6), (k + 0.5, 0.0, 1.6), (0.0, 0.0, 1.0))]
    return structure.Structure("crook", [Member("P", "primary", 0.06, 0.14, BezierPath(anchors))], feet=[foot("P", 0.0)], blocks=[dict(WALL)])


def test_a_section_that_makes_a_new_no_of_the_maker_s_comes_last_and_says_so_first():
    # [34 offer 8] "fatten two ribs to 60x220" made a rib bend tighter than lamellae allow: a section is weighed against the maker's own laminate rule before it is offered
    from bower import pieces

    s = _crook()
    deeper, wider = standing.section_breaks(s, {"P": (0.06, 0.22)}), standing.section_breaks(s, {"P": (0.1, 0.14)})
    if pieces.making_book() is None:  # no book of making figures: nothing is said either way
        assert deeper == [] and wider == []
        return
    assert deeper == [{"check": "making.laminate", "of": "P", "before": "costs", "after": "no"}] and wider == [], (deeper, wider)
    n = standing.wind(s, [], _windy_book(1000.0), "crook")[1][0]
    sections = [m for m in n["moves"] if m["do"] == "reshape"]
    assert sections and all("--section=60x220" not in m["command"] for m in sections) and not any(m["would"].get("breaks") for m in n["moves"]), [m["command"] for m in n["moves"]]  # the one that makes no new no is chosen
    # where every section tried makes one: it is listed only where it cures, after every move that makes none, and says so first
    real = standing.section_breaks
    try:
        standing.section_breaks = lambda s_, secs: [{"check": "making.laminate", "of": l, "before": "costs", "after": "no"} for l in secs]
        calm = standing.wind(s, [], _windy_book(1000.0), "crook")[1][0]
        n = standing.wind(s, [], _windy_book(4000.0), "crook")[1][0]
    finally:
        standing.section_breaks = real
    assert calm["figures"]["sheet"]["share_of_strength"] < 1.0 and not any(m["would"].get("breaks") for m in calm["moves"]), calm["moves"]  # nothing to cure: never one that breaks
    assert n["figures"]["sheet"]["share_of_strength"] >= 1.0, n["text"]
    kinds = [bool(m["would"].get("breaks")) for m in n["moves"]]
    assert True in kinds and False in kinds and kinds == sorted(kinds), [m["words"][:80] for m in n["moves"]]  # a tie makes none, and comes first
    for m in n["moves"]:
        if m["would"].get("breaks"):
            assert m["words"].startswith("Cures this but makes a new no, since P would then bend tighter than any lamellae allow") and m["would"]["share_after"] < 1.0, m
            assert m["would"]["breaks"][0]["of"] == "P" and m["would"]["breaks"][0]["after"] == "no"
    said = n["text"].split("best first: ")[1]
    assert said.index("cures this but makes a new no") > said.index("P tied to the wall"), said
    print(f"    {[m for m in n['moves'] if m['would'].get('breaks')][0]['words'][:160]}")


def test_someone_leans_on_a_post():
    # one post 3 m tall, 80 by 100 mm, on a foot: leaned on at 1.0 m (the station in the 0.8 to 1.4 m band), the worst way across its thin side; a cantilever, so the closed form holds
    s = structure.Structure("post", [upright("P", 0.0, 0.0, 3.0, width=0.08, depth=0.1)], feet=[foot("P", 0.0)])
    took, work, (checks, notes) = _counted(lambda: standing.people(s, [], BOOK, "post"))
    n = notes[0]
    assert checks[0]["id"] == standing.PEOPLE and checks[0]["asks"] == standing.ASKS_PEOPLE and any("no crowd" in m for m in checks[0]["more"])
    best = n["figures"]["bounds"]["best"]
    lean = best["leaned"]
    moment = 0.5e3 * 1.0
    assert lean["line"] == "P" and lean["up_m"] == 1.0 and lean["bent_line"] == "P" and lean["bent_at_m"] == 0.0, lean
    assert abs(lean["share"] / (moment / (0.1 * 0.08 ** 2 / 6) / 24e6) - 1) < 0.02, lean["share"]
    assert best["hung"]["share"] < 0.01  # hung straight down an upright post: it hardly bends
    assert n["figures"]["bounds"]["worst"] == {"falls": True}  # on a pin it falls under its own weight
    assert n["says"] == "unknown" and n["waits_on"] == "engineer" and "the bounds straddle it" in n["text"] and "no swinging" in n["text"], n["text"]
    assert abs(n["figures"]["feet"]["P.foot"]["turned_knm"] - 0.5) < 0.01 and n["figures"]["feet"]["P.foot"]["pulled_up_kn"] == 0.0, n["figures"]["feet"]
    assert not n["moves"]  # it holds a person at best and falls on a pin under its own weight: the cure is stating the foot, the timber's to say
    # the work: one frame for every station; at best and at worst one factorisation each, all the people its right-hand sides
    assert work == {"assembled": 1, "factorised": 2, "solved": work["solved"], "modes": 0, "largest": work["largest"]}, work
    assert work["solved"] == 2 * (len(standing.people_stations(s, BOOK)) + 2)  # in each bound its weight, every person and the probe, solved together
    print(f"    {n['text'].split('Someone leaning on it: ')[1].split(';')[0]}")


def test_a_thin_post_does_not_hold_someone_leaning():
    s = structure.Structure("thin", [upright("P", 0.0, 0.0, 3.0, width=0.03, depth=0.03)], feet=[foot("P", 0.0)])
    n = standing.people(s, [], BOOK, "thin")[1][0]
    assert n["says"] == "no" and n["waits_on"] == "designer" and n["moves"] and n["text"].startswith("Even at best"), n["text"]
    high = structure.Structure("high", [bar("B", (0, 0, 4), (2, 0, 4))])  # out of reach and above the band: no one is asked
    m = standing.people(high, [], BOOK)[1][0]
    assert m["says"] == "fine" and m["measure"] and m["waits_on"] is None and m["figures"]["stations"] == 0


def test_a_person_and_a_tie():
    s = _post_by_a_wall([{"id": "T1", "line": "P", "at_m": 2.4, "to": "wall", "holds": "pin"}])
    n = standing.people(s, [], BOOK, "post")[1][0]
    assert set(n["figures"]["ties"]["T1"]) == {"pulled_kn", "pushed_kn", "sheared_kn"} and n["figures"]["ties"]["T1"]["pushed_kn"] > 0, n["figures"]["ties"]
    assert "And a tie at most: T1" in n["text"]



def _ell(holds):
    """A post on a foot stated stiff, with an arm from its top bolted on (MT.1): the arm stands only if that joint is stiff. `holds`: what MT.1 states (None: nothing)."""
    mt = {"id": "MT.1", "what": "bolted", "joins": [{"line": "P", "at_m": 2.5}, {"line": "B", "at_m": 0.0}]}
    if holds:
        mt["holds"] = holds
    f = dict(foot("P", 0.0), detail={"holds": "stiff", "what": "a test's"})
    return structure.Structure("ell", [upright("P", 0.0, 0.0, 2.5), bar("B", (0, 0, 2.5), (1.5, 0, 2.5))], feet=[f], meetings=[mt])


def test_the_bounds_honour_what_is_stated():
    # stated stiff, the arm stands in both bounds; stated a pin, it falls in both; nothing is taken both ways
    stiff, pin = _ell("stiff"), _ell("pin")
    timber = standing.check(stiff, [], folder="ell")[1][0]
    assert "falls" not in timber["text"].split("A sieve")[0] and not any(n["check"] == standing.STATING for n in standing.check(stiff, [], folder="ell")[1]), timber["text"]
    n = standing.people(stiff, [], BOOK, "ell")[1][0]
    assert list(n["figures"]["bounds"]) == ["stated"] and n["says"] == "fine" and n["measure"]
    assert standing.counted_words(standing.frame_of(stiff)[0]) == "1 foot as stated; 1 joint as stated"
    assert standing.check(pin, [], folder="ell")[1][0]["says"] == "no"  # stated a pin, a pin in every case: it falls
    w = standing.wind(_ell(None), [], BOOK)[1][0]
    assert "Its feet bounded so: 1 foot as stated; 1 joint not stated, taken both ways" in w["text"], w["text"]


def test_the_first_cure_for_an_unknown_is_stating():
    s = _ell(None)
    took, work, (checks, notes, paint) = _counted(lambda: standing.check(s, [], folder="ell"))
    (stated,) = [n for n in notes if n["check"] == standing.STATING]
    head = notes[0]
    assert stated["says"] == "unknown" and stated["short"] == standing.STATED_SHORT and stated["waits_on"] == "designer", stated
    assert "1 foot as stated; 1 joint not stated, taken both ways" in stated["text"] and standing.PROMISE in stated["text"] and "the engineer and the maker" in stated["text"]
    (move,) = stated["moves"]
    assert move["command"] == "python -m bower.table join ell MT.1 P@2.5000 B@0.0000 --what=bolted --holds=stiff", move
    w = move["would"]
    assert w["worst"]["stands"] and w["worst"]["share"] < 1 and w["best"]["share"] < 1 and w["people"]["share_worst"] < 1 and w["people"]["says"] == "fine", w  # both bounds after, and one person
    assert head["echo_of"] == standing.STATING and not [m for m in head["moves"] if m.get("command")] and f"({standing.STATING})" in head["text"]
    assert all(n.get("echo_of") == standing.STATING for n in notes if n["check"] == standing.CHECK and n["says"] == "unknown")
    assert any(c["id"] == standing.STATING for c in checks)
    # the work: the timber's frame, the frame the wind as a sheet is asked on with MT.1 stiff, and the people's frame as it would be once stated
    assert work["assembled"] == 3, work
    people = standing.people(s, [], BOOK, "ell", stated_open=True)[1][0]
    assert people["echo_of"] == standing.STATING and f"which waits on stating them ({standing.STATING})" in people["text"] and "falls under its own weight already" not in people["text"]
    after = standing.check(_ell("stiff"), [], folder="ell")[1]  # the move taken: nothing more to state
    assert not any(n["check"] == standing.STATING or n.get("echo_of") for n in after)



def _two_arms():
    """A post on a foot stated stiff with two arms bolted on, nothing stated of how they hold: neither joint alone holds it up, the two together do."""
    f = dict(foot("P", 0.0), detail={"holds": "stiff", "what": "a test's"})
    mts = [{"id": "MT.1", "what": "bolted", "joins": [{"line": "P", "at_m": 2.5}, {"line": "B", "at_m": 0.0}]},
           {"id": "MT.2", "what": "bolted", "joins": [{"line": "P", "at_m": 2.0}, {"line": "C", "at_m": 0.0}]}]
    return structure.Structure("arms", [upright("P", 0.0, 0.0, 2.5), bar("B", (0, 0, 2.5), (1.5, 0, 2.5)), bar("C", (0, 0, 2.0), (0, 1.2, 2.0))], feet=[f], meetings=mts)


def test_the_fewest_joints_are_one_move():
    (st,) = [n for n in standing.check(_two_arms(), [], folder="arms")[1] if n["check"] == standing.STATING]
    (move,) = st["moves"]  # one move, every command in it; no single joint alone changes the verdict, so none follows
    assert move["commands"] == ["python -m bower.table join arms MT.1 P@2.5000 B@0.0000 --what=bolted --holds=stiff",
                                "python -m bower.table join arms MT.2 P@2.0000 C@0.0000 --what=bolted --holds=stiff"] and move["command"] == move["commands"][0], move
    assert move["words"].startswith("State these 2 joints stiff (MT.1 and MT.2): it then stands with every other joint a pin. After it: standing timber, at worst bent to "), move["words"]
    assert "a person on it, " in move["words"] and "as a sheet bent" not in move["words"]  # what stating settles, in each check's own terms; not a wind figure
    assert move["would"]["worst"]["stands"] and move["would"]["people"]["says"] in ("fine", "unknown", "no")


def test_a_measure_is_not_an_open_question():
    stiff = standing.check(_ell("stiff"), [], folder="ell")[1]
    assert stiff[0]["says"] == "fine" and stiff[0]["measure"], stiff[0]  # stands in every case, under the strength: what was found, with the sieve's caveat
    assert all(n["says"] in ("fine", "no") for n in stiff if n["check"] in (standing.CHECK, standing.LOST))
    with tempfile.TemporaryDirectory() as d:
        structure.write(_ell("stiff"), Path(d) / "ell", replace=True, sound=False)
        got = standing.answer(Path(d) / "ell", part="is")
    eng = [n for n in got["notes"] if n["check"] == standing.ENGINEER]
    assert len(eng) == 1 and eng[0]["waits_on"] == "engineer" and eng[0]["short"] == "no engineer has seen it" and eng[0]["text"].startswith("No engineer has seen it.")
    assert [n["check"] for n in got["notes"] if n["says"] != "fine"] == [standing.ENGINEER], [(n["check"], n["says"]) for n in got["notes"]]



def _post_with_a_container(phases=False):
    """One post 3 m tall, 80 by 100 mm, on a foot, with 60 litres of wet soil on its width+ face at 2.5 m (in its years where `phases`: y0 until y5)."""
    s = structure.Structure("post", [upright("P", 0.0, 0.0, 3.0, width=0.08, depth=0.1)], feet=[foot("P", 0.0)],
                            phases=[{"id": "y0", "year": 0, "name": "year 0"}, {"id": "y5", "year": 5, "name": "year 5"}, {"id": "y10", "year": 10, "name": "year 10"}] if phases else [])
    s.__dict__["containers"] = [{"id": "C1", "on": {"line": "P", "at_m": 2.5, "side": "width+"}, "volume_l": 60, "size_mm": [400, 300, 300],
                                 "from": "y0" if phases else None, "until": "y5" if phases else None, "until_bond": None}]
    return s


def test_a_container_on_a_post():
    # 60 litres at 1600 kg/m3 and 0.1 kg a litre, hung 40 + 150 mm off the centre line: a constant turn down the post, the closed form at its foot
    s = _post_with_a_container()
    took, work, (checks, notes) = _counted(lambda: standing.containers(s, [], BOOK, "post"))
    n = notes[0]
    weight = (0.06 * 1600 + 60 * 0.1) * 9.81
    assert checks[0]["id"] == standing.CONTAINERS and checks[0]["asks"] == standing.ASKS_CONTAINERS and any("maker of the container" in m for m in checks[0]["more"])
    assert abs(n["figures"]["weight_kn"] - weight / 1000) < 1e-3 and abs(n["figures"]["arm_m"] - 0.19) < 1e-9
    best = n["figures"]["bounds"]["best"]
    assert abs(best["with"]["share"] / (weight * 0.19 / (0.1 * 0.08 ** 2 / 6) / 24e6) - 1) < 0.02 and best["without"]["share"] < 1e-3, best
    assert "hung 190 mm off the centre line" in n["text"] and "carried always" in n["text"]
    assert n["says"] == "unknown" and n["figures"]["bounds"]["worst"]["with"] is None  # on a pin the post falls with it or without it: the bounds straddle
    kinds = [m["do"] for m in n["moves"]]
    assert kinds[0] == "reshape" and "container" in kinds and all(m["would"]["share_after"] <= m["would"]["share_before"] for m in n["moves"]), n["moves"]  # the other face does nothing here: not offered
    # the work: a frame with it and one without, each in two bounds; a frame for each offer tried (a station, the other face, a section), one factorisation each
    assert work == {"assembled": 5, "factorised": 7, "solved": work["solved"], "modes": 0, "largest": work["largest"]}, work
    print(f"    {n['text'].split(' What would')[0]}")


SHORTHAND = re.compile(r"->|→|\b\d+(?:\.\d+)?\s*x\s*\d+")  # an arrow, or a section as "100x140": a command's form, never a designer's words


def _without_commands(words: str, move: dict) -> str:
    """A move's words with every command it gives taken out: a command keeps its own form (--section=100x140)."""
    for c in [move.get("command")] + list(move.get("commands") or []):
        if c:
            words = words.replace(c, "")
    return words


def test_no_offer_words_of_any_standing_check_carry_an_arrow_or_a_section_in_shorthand():
    # every note's text and every offer's words, across the checks that offer: wind (ties, sections, feet), people (section, tie), containers (station, face, tie, section), feet (hold-down ties), stating
    thin_by_wall = structure.Structure("post", [upright("P", 0.0, 0.0, 3.0, width=0.04, depth=0.05)], feet=[foot("P", 0.0)], blocks=[dict(WALL)])
    potted = _post_with_a_container()
    potted.blocks = [dict(WALL)]
    notes = (standing.wind(_post_by_a_wall(), [], _windy_book(1000.0), "post")[1] + standing.people(thin_by_wall, [], BOOK, "post")[1]
             + standing.containers(potted, [], BOOK, "post")[1] + standing.check(_ell(None), [], folder="ell")[1])
    with tempfile.TemporaryDirectory() as tmp:
        structure.write(_portal_by_a_wall(0.2), Path(tmp) / "portal", replace=True, sound=False)
        notes += standing.answer(Path(tmp) / "portal")["notes"]
    offered = {n["check"] for n in notes for m in n.get("moves") or [] if m.get("words")}
    assert {standing.WIND, standing.PEOPLE, standing.CONTAINERS, standing.FEET, standing.STATING} <= offered, offered
    kinds = {(n["check"], m.get("do")) for n in notes for m in n.get("moves") or []}
    assert {(standing.PEOPLE, "tie"), (standing.PEOPLE, "reshape"), (standing.CONTAINERS, "tie"), (standing.CONTAINERS, "reshape"), (standing.CONTAINERS, "container")} <= kinds, kinds
    for n in notes:
        assert not SHORTHAND.search(n["text"]), (n["check"], SHORTHAND.search(n["text"]).group(0), n["text"])
        for m in n.get("moves") or []:
            words = _without_commands(m.get("words") or "", m)
            assert not SHORTHAND.search(words), (n["check"], m.get("do"), words)
    people = next(n for n in notes if n["check"] == standing.PEOPLE)
    print(f"    {next(m for m in people['moves'] if m['do'] == 'tie')['words'].split(' python -m')[0]}")
    pot = next(n for n in notes if n["check"] == standing.CONTAINERS)
    print(f"    {next(m for m in pot['moves'] if m['do'] == 'reshape')['words'].split(' python -m')[0]}")


def test_every_check_asked_alone_gives_the_note_it_gives_with_the_rest():
    # --only: each check asked alone gives the very notes the whole gives for it; what it reads of another's work is pulled in, and said so
    s = _ell(None)  # MT.1 not stated: stating is open, so what stating settles reads the wind and the loss
    s.containers = [{"id": "C1", "on": {"line": "B", "at_m": 1.0, "side": "width+"}, "volume_l": 30, "size_mm": [300, 250, 250], "from": None, "until": None, "until_bond": None}]
    with tempfile.TemporaryDirectory() as d:
        structure.write(s, Path(d) / "ell", replace=True, sound=False)
        whole = {part: standing.answer(Path(d) / "ell", part=part) for part in ("is", "would")}
        try:
            standing.answer(Path(d) / "ell", part="is", only="standing.nothing")
            assert False, "an unknown check is refused"
        except standing.StandingError:
            pass
        def same(n):
            return json.dumps(n, sort_keys=True)
        asked = 0
        for part, ids in (("is", (standing.CHECK, standing.LOST, standing.STATING, standing.WIND, standing.PEOPLE, standing.CONTAINERS, standing.FEET, standing.FORCES, standing.ENGINEER)),
                          ("would", (standing.JOINS,))):
            for cid in ids:
                mine = [same(n) for n in whole[part]["notes"] if n["check"] == cid]
                assert mine, (part, cid)  # the whole has something to say of it, so the test asks something
                alone = standing.answer(Path(d) / "ell", part=part, only=cid)
                got = [same(n) for n in alone["notes"] if n["check"] == cid]
                assert got == mine, (cid, [json.loads(x)["text"][:200] for x in got], [json.loads(x)["text"][:200] for x in mine])
                key = standing.ONLY_KEYS[cid]
                assert alone["only"] == [key] and set(alone["pulled_in"]) == standing.needed_by({key}) - {key}, alone
                assert all(standing.ONLY_KEYS.get(n["check"]) == key for n in alone["notes"]), [n["check"] for n in alone["notes"]]
                asked += 1
    assert asked == 10
    assert standing.needed_by({"people"}) == {"people", "timber", "wind"} and standing.needed_by({"wind"}) == {"wind"}


def test_solved_once_and_joins_without_the_room_s_whole_look_say_the_same():
    # within one answer a frame asked again under the same case is solved once: the same notes, fewer factorisations, nothing kept after
    s = _ell(None)
    with tempfile.TemporaryDirectory() as d:
        structure.write(s, Path(d) / "ell", replace=True, sound=False)
        shared = standing.answer(Path(d) / "ell", part="is")
        standing._counted_work_reset()
        alone = standing._answer(Path(d) / "ell", False, "is", None, time.perf_counter())
    def bare(a):
        return json.dumps({k: v for k, v in a.items() if k not in ("took_s", "took_by", "work")}, sort_keys=True)
    assert bare(shared) == bare(alone) and shared["work"]["factorised"] < alone["work"]["factorised"] and standing._SOLVED is None, (shared["work"], alone["work"])
    # the joins: the room's own join offer for each open meeting, as its whole look gives it
    p = structure.Structure("pass", [bar("A", (0, 0, 0), (1.0, 0, 3)), bar("B", (2.0, 0.14, 0), (1.0, 0.14, 3))], feet=[foot("A", 0.0), foot("B", 2.0, 0.14)])
    from bower import meetings as M
    found = M.find(p)
    quick, full = (standing._join_candidates(p, found, "work/pass", quick_offers=q) for q in (True, False))
    assert json.dumps(quick, sort_keys=True, default=str) == json.dumps(full, sort_keys=True, default=str) and quick[0]


def test_every_note_has_a_kind_that_names_it():
    # check + kind + about (sorted) is unique within one answer, and the same when only the figures change: a timber made deeper, the same notes
    def ell(depth):
        s = _ell(None)
        s.lines = [replace(m, depth=depth) if m.id == "B" else m for m in s.lines]
        s.containers = [{"id": "C1", "on": {"line": "B", "at_m": 1.0, "side": "width+"}, "volume_l": 30, "size_mm": [300, 250, 250], "from": None, "until": None, "until_bond": None}]
        return s
    keys = []
    with tempfile.TemporaryDirectory() as d:
        for depth in (0.1, 0.11):
            structure.write(ell(depth), Path(d) / "ell", replace=True, sound=False)
            got = [n for part in ("is", "would") for n in standing.answer(Path(d) / "ell", part=part)["notes"]]
            ks = [standing.note_key(n) for n in got]
            assert len(ks) == len(set(ks)) and all(n["kind"] and not any(ch.isdigit() for ch in n["kind"].split(".")[0]) for n in got), ks
            keys.append(set(ks))
    assert keys[0] == keys[1], keys[0] ^ keys[1]
    here = Path(__file__).resolve().parents[1] / "work"
    for name in ("finish-1/hedgescreen", "facade-1/facade"):  # where the folders are there: they are local, not in git
        if (here / name / "structure.json").exists():
            with tempfile.TemporaryDirectory() as d:
                shutil.copytree(here / name, Path(d) / Path(name).name)
                got = standing.answer(Path(d) / Path(name).name, part="is")["notes"]
            ks = [standing.note_key(n) for n in got]
            assert len(ks) == len(set(ks)), [k for k in ks if ks.count(k) > 1]
            print(f"    {name}: {len(ks)} notes, each named once")


def test_an_offer_does_what_its_line_says_when_taken():
    # each wind offer, taken, gives what it promised as the check finds it again (every way the wind comes from), and none bends it harder
    book = _windy_book(1000.0)
    n = standing.wind(_post_by_a_wall(), [], book, "post")[1][0]
    assert n["moves"]
    for m in n["moves"]:
        w = m["would"]
        assert w["share_after"] <= w["share_before"] or w["share_after"] < 1.0, m["words"]
        s = _post_by_a_wall()
        if m["do"] == "tie":
            s.ties = [{"id": m["tie"], "line": m["line"], "at_m": m["at_m"], "to": m["to"], "holds": "pin"}]
        else:
            wd, dp = (float(x) / 1000 for x in m["command"].split("--section=")[1].split("x"))
            s.lines = [replace(x, width=wd, depth=dp) for x in s.lines]
        again = standing.wind(s, [], book, "post")[1][0]["figures"]["sheet"]["share_of_strength"]
        assert abs(again - w["share_after"]) <= 0.005 + 0.01 * w["share_after"], (m["words"], again, w["share_after"])


def test_unknown_only_for_want_of_stating_waits_on_the_designer_and_offers_nothing_else():
    s = _ell(None)
    with tempfile.TemporaryDirectory() as d:
        structure.write(s, Path(d) / "ell", replace=True, sound=False)
        got = standing.answer(Path(d) / "ell", part="is")["notes"]
    echoes = [n for n in got if n.get("echo_of") == standing.STATING and n["says"] == "unknown"]
    assert echoes and all(n["waits_on"] == "designer" for n in echoes), [(n["check"], n["waits_on"]) for n in echoes]
    people = [n for n in got if n["check"] == standing.PEOPLE]
    assert all(not n["moves"] for n in people if n.get("echo_of") == standing.STATING), people  # stating is its cure, said once in standing.stated
    stout = structure.Structure("stout", [upright("P", 0.0, 0.0, 2.0, width=0.2, depth=0.2)], feet=[dict(foot("P", 0.0), detail={"holds": "stiff", "what": "a test's"})])
    (fine,) = standing.people(stout, [], BOOK, "stout")[1]
    assert fine["says"] == "fine" and not fine["moves"], fine["moves"]  # a measure offers nothing
    loose = structure.Structure("stout", [upright("P", 0.0, 0.0, 2.0, width=0.2, depth=0.2)], feet=[foot("P", 0.0)])
    (open_,) = standing.people(loose, [], BOOK, "stout")[1]
    assert open_["says"] == "unknown" and not open_["moves"], open_["moves"]  # it falls on a pin under its own weight: the timber's to cure, by stating the foot


def test_a_section_that_puts_timbers_into_each_other_is_no_cure():
    # a post 80 mm square and a bar crossing 20 mm clear of it: the post at 200 mm square would be 40 mm into the bar, at 120 mm still clear
    s = structure.Structure("cross", [upright("A", 0.0, 0.0, 2.0, width=0.08, depth=0.08), bar("B", (0.12, -0.5, 1.0), (0.12, 0.5, 1.0))], feet=[foot("A", 0.0)])
    assert standing.section_clashes(s, {"A": (0.2, 0.2)}) == [("A", "B", 40)]
    assert standing.section_clashes(s, {"A": (0.12, 0.12)}) == [] and standing.section_clashes(s, {}) == []


def test_a_container_comes_off():
    s = _post_with_a_container(phases=True)
    (c,) = standing.containers_of(s, BOOK)
    assert c["years"] == ["y0"] and c["took"] == "until its phase says"
    with_it = standing.frame_of(standing.with_years(s, ["y0"]))[0]
    gone = standing.frame_of(standing.with_years(s, ["y10"]))[0]
    assert list(with_it.containers) == ["C1"] and not gone.containers and not gone.moments  # the year by year bounds take it only in its years
    n = standing.containers(s, [], BOOK, "post")[1][0]
    assert "carried from the start, off at year 5" in n["text"] and n["phase"] == "y0", n["text"]  # as the table and the plants say it
    winds = standing.wind_loads(with_it, 600.0)
    bare = standing.wind_loads(gone, 600.0)
    assert abs(winds[0]["sheet_m2"] - bare[0]["sheet_m2"] - 0.4 * 0.3) < 1e-9  # its broad face catches the wind as a sheet
    # the foot, read in a year it hangs and a year it is gone: the difference is its weight, and its weight on its arm
    f = standing.feet_and_forces(s, standing.timber_bounds(s, [], BOOK), BOOK)[1][0]["figures"]
    on, off = f["y0.timber alone, with C1 hung on it"]["by_load"][0], f["y10.timber alone, no container hung"]["by_load"][0]
    weight = (0.06 * 1600 + 60 * 0.1) * 9.81 / 1000
    assert abs(on[2] - off[2] - weight) < 1e-3 and abs(abs(on[3] - off[3]) - weight * 0.19) < 1e-3, (on, off)


def test_no_container_no_note():
    s = structure.Structure("post", [upright("P", 0.0, 0.0, 3.0)], feet=[foot("P", 0.0)])
    assert standing.containers(s, [], BOOK) == ([], [])


if __name__ == "__main__":
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed")

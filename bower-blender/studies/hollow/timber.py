"""The timber of the garden, as pieces a joiner could make: strakes, ribs, arches, kicks and shoes.

Pure numpy, no Blender. Every element (the deck and its tongue, the four seats with their kicks and backs, the hide's
leaf and hood, the boardwalk, the short runs of path edging) is a list of strakes, each a centre curve with, at every
sample, the direction its width lies in (W), the normal of its top face (N) and its width, plus solids for the blocks and
plates that carry them. `hollow.py` turns them into meshes and layout.json lists them; `makeability` measures every
piece: how tightly it bends edgewise (in the plane of its face) and flatwise (through its thickness), how fast it twists,
and how long its pieces are once jointed at 12 m with staggered joints. `python timber.py` prints that as a table.

One language for all four seats (land.py's seat specs): a ribbon of SEAT_N strakes that leaves the floor and rises to
seat height over a 2.5 m ramp of two opposite arcs (radius 3.70 m), tilted back 4 degrees, with no riser faces and no
legs: the land itself swells into a berm under it (land.py), and the ribbon rests on hidden bearers on the berm, its front
edge overhanging a dark kick set KICK_IN back under it. Where a seat has a back it is a shell in the hide hood's
language: bays about 5 m long, each a fan of slender laminated ribs on edge springing from one tapered shoe and landing
in the next, a row of low arches between feet.
"""

import math

import numpy as np

import land
from land import smooth

STRAKE_W, STRAKE_T, GAP = 0.090, 0.035, 0.008
PITCH = STRAKE_W + GAP
RIB_W, RIB_H = 0.045, 0.090  # path edging, on edge
ARCH_W, ARCH_D = 0.045, 0.120  # a hide arch: 45 mm thick, 120 mm deep in its plane (laminated, bent)
FOOT_UP = 0.12  # the hide's arches spring this far above the leaf
RIB_T, RIB_D = 0.035, 0.070  # a back's rib: 35 mm thick in the shell's surface, 70 mm deep through it, laminated
RIB_N = 7  # ribs in a tall bay (one fewer in a low or short one)
GAP_GROWTH = 1.15  # the crowns' spacing grows toward the top as (k / (n - 1)) ** GAP_GROWTH
BACK_LEAN = 12.0  # degrees a back leans back from the vertical
FOOT_BACK = 0.17  # a back's shoe stands this far behind the seat's back edge
KICK_T = 0.030  # the kick's thickness
KNEE = 0.35  # how softly the lowest rib leaves its arch to follow the seat up a ramp (metres along it, an easing)
PIECE_MAX = 12.0
STAGGER = 3.0
R_REVIEW, R_FLOOR = 3.0, 1.5  # bend radius for review, and the hard floor
TWIST_FLAG = 10.0  # degrees per metre
MIN_STEALER = 0.03  # a stealer's point is cut off square where it would be narrower than this
UP = np.array([0.0, 0.0, 1.0])


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def _arclen(P):
    return np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])


def flat_strake(P2, z, width, up=UP, edges=None, line=None):
    """A strake lying flat along plan points P2 at levels z. With `edges` (a, b: offsets of its two edges along W) it
    is cut asymmetrically about its nominal line, as a stealer is; `line` is that nominal line for the makeability
    measure."""
    P2 = np.asarray(P2, float)
    z = np.broadcast_to(np.asarray(z, float), (len(P2),))
    P = np.column_stack([P2, z])
    t = _unit(np.gradient(P, axis=0))
    W = _unit(np.stack([-t[:, 1], t[:, 0], np.zeros(len(t))], -1))
    N = _unit(np.cross(t, W))
    N[N[:, 2] < 0] *= -1
    st = {"P": P, "W": W, "N": N, "width": np.broadcast_to(np.asarray(width, float), (len(P),)).copy()}
    if edges is not None:
        st["edge_a"], st["edge_b"] = np.asarray(edges[0], float), np.asarray(edges[1], float)
        st["width"] = st["edge_a"] - st["edge_b"]
    if line is not None:
        st["line"] = np.column_stack([np.asarray(line, float), z])
    return st


def rib(P2, z_top, height=RIB_H, thick=RIB_W):
    """A rib on edge: width runs vertically down from z_top, its face normal horizontal."""
    P2 = np.asarray(P2, float)
    t = _unit(np.gradient(P2, axis=0))
    nrm = np.stack([-t[:, 1], t[:, 0], np.zeros(len(t))], -1)
    P = np.column_stack([P2, np.asarray(z_top) - height / 2])
    return {"P": P, "W": np.tile(UP, (len(P), 1)), "N": nrm, "width": np.full(len(P), height), "thick": thick}


def box(st, thick=STRAKE_T):
    """Vertices and quads of a strake as a solid: its top face between the two edges, dropped by its thickness."""
    P, W, N, w = st["P"], st["W"], st["N"], st["width"]
    thick = st.get("thick", thick)
    ea = st.get("edge_a", w / 2)
    eb = st.get("edge_b", -w / 2)
    a = P + W * ea[:, None]
    b = P + W * eb[:, None]
    V = np.stack([a, b, b - N * thick, a - N * thick], 1).reshape(-1, 3)
    L = len(P)
    F = []
    for i in range(L - 1):
        o, q = 4 * i, 4 * (i + 1)
        F += [(o, o + 1, q + 1, q), (o + 1, o + 2, q + 2, q + 1), (o + 2, o + 3, q + 3, q + 2), (o + 3, o, q, q + 3)]
    F += [(0, 3, 2, 1), (4 * (L - 1), 4 * (L - 1) + 1, 4 * (L - 1) + 2, 4 * (L - 1) + 3)]
    return V, F


def prism(poly, axis, thick):
    """A plate: a planar polygon (3D points, in order round) extruded thick along axis, centred on it."""
    poly = np.asarray(poly, float)
    a = np.asarray(axis, float) * thick / 2
    n = len(poly)
    V = np.vstack([poly - a, poly + a])
    F = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    F += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return V, F


def block(c, along, across, l, w, z0, z1):
    """An upright block centred on plan point c, l along and w across, from z0 to z1."""
    al, ac = np.append(_unit(np.asarray(along, float)), 0.0), np.append(_unit(np.asarray(across, float)), 0.0)
    base = np.array([c[0], c[1], z0])
    q = [base + al * sa * l / 2 + ac * sc * w / 2 for sa, sc in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return prism(np.array(q) + UP * (z1 - z0) / 2, UP, z1 - z0)


def runs(mask):
    out, cur = [], []
    for i, m in enumerate(mask):
        if m:
            cur.append(i)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [r for r in out if len(r) > 2]


def clipped(lo_edge, hi_edge, o, P2, Nn, z, line_pts=None):
    """Strakes of a floor at nominal offset o (from a centreline P2 with left normals Nn) clipped to the floor's edges:
    stealers keep their nominal line and are cut asymmetrically; their points are cut off square below MIN_STEALER."""
    lo = np.maximum(o - STRAKE_W / 2, lo_edge)
    hi = np.minimum(o + STRAKE_W / 2, hi_edge)
    out = []
    for r in runs(hi - lo > MIN_STEALER):
        line = P2[r] + Nn[r] * o
        ea, eb = hi[r] - o, lo[r] - o
        st = flat_strake(line, z[r], STRAKE_W, edges=(ea, eb), line=line)
        # the stored W is the line's own left normal; make the edges' sense agree with Nn
        flip = np.einsum("ij,ij->i", st["W"][:, :2], Nn[r]) < 0
        st["edge_a"] = np.where(flip, -eb, ea)
        st["edge_b"] = np.where(flip, -ea, eb)
        st["width"] = st["edge_a"] - st["edge_b"]
        out.append(st)
    return out


# --- the seat ribbon ------------------------------------------------------------------------------------------------

def ribbon_frames(spec):
    """At every sample of a seat spec: the centre of the seat's top face, its tangent, W (across the seat, falling
    toward the back by the tilt), N (up out of the top face) and the plan across."""
    L2 = spec["line"]
    z = spec["base_z"] + spec["z"]
    C = np.column_stack([L2, z])
    T = _unit(np.gradient(C, axis=0))
    A = np.column_stack([spec["across"], np.zeros(len(L2))])
    tl = np.radians(spec["tilt_deg"])
    W = A * np.cos(tl)[:, None] - UP * np.sin(tl)[:, None]
    W = _unit(W - T * np.einsum("ij,ij->i", W, T)[:, None])
    N = _unit(np.cross(T, W))
    N[N[:, 2] < 0] *= -1
    return C, T, W, N, A


def ribbon(spec, n=land.SEAT_N):
    """The seat's strakes: n of them side by side across the ribbon, each following it through its ramps and tilt.
    With `strake_ends` in the spec each strake ends where given (the outer first), the last `taper_len` of it cut away
    on its free side to a point."""
    C, T, W, N, A = ribbon_frames(spec)
    s = spec["s"]
    ends = spec.get("strake_ends")
    taper = spec.get("taper_len", 0.0)
    out = []
    for k in range(n):
        o = (k - (n - 1) / 2) * PITCH
        P = C + W * o
        ea, eb = np.full(len(s), STRAKE_W / 2), np.full(len(s), -STRAKE_W / 2)
        keep = np.ones(len(s), bool)
        if ends is not None:
            e = sorted(ends)[n - 1 - k]  # the strake furthest toward +across (the outside) ends first
            keep = s <= e
            f = np.clip((e - s) / max(taper, 1e-6), 0.0, 1.0)
            w = MIN_STEALER * 0.5 + (STRAKE_W - MIN_STEALER * 0.5) * f
            ea = -STRAKE_W / 2 + w  # cut away on the outside: the edge toward the strake that runs on stays straight
        st = {"P": P[keep], "W": W[keep], "N": N[keep], "edge_a": ea[keep], "edge_b": eb[keep], "line": P[keep], "index": k}
        st["width"] = st["edge_a"] - st["edge_b"]
        out.append(st)
    return out


def kicks(spec, ground=None):
    """The dark kick under a seat: a board on edge set KICK_IN back under the front edge, from just below the floor to the
    ribbon's underside, wherever the seat stands more than 5 cm clear; at a backless crossover, under both edges. On a
    platform or the deck (no berm behind) a second board closes the back, set 3 cm in from the back edge. The ribbon
    rests on hidden bearers on the berm (or the floor's bearers) between them; from outside one sees a pale ribbon over a
    line of shadow."""
    C, T, W, N, A = ribbon_frames(spec)
    z, base = spec["z"], spec["base_z"]
    front = spec.get("front", -np.sign(spec["back"]) + (spec["back"] == 0) * -1.0)
    k = land.SEAT_W / 2 - land.KICK_IN
    boards = []
    sides = [(1.0, front >= 0, k), (-1.0, front <= 0, k)]
    if spec.get("on") in ("platform", "deck"):
        sides += [(1.0, front < 0, land.SEAT_W / 2 - 0.03), (-1.0, front > 0, land.SEAT_W / 2 - 0.03)]
    for sg, mask, off in sides:
        for r in runs(mask & (z > 0.05)):
            r = np.array(r)
            top = C[r] + W[r] * (sg * off) - N[r] * STRAKE_T
            floor = base[r] - 0.03
            if ground is not None and spec.get("on") is None:
                floor = np.minimum(floor, ground(top[:, 0], top[:, 1]) - 0.03)
            mid = np.column_stack([top[:, :2], (top[:, 2] + floor) / 2])
            hgt = top[:, 2] - floor
            nrm = np.column_stack([A[r, :2] * sg, np.zeros(len(r))])  # toward the side it closes
            boards.append({"P": mid, "W": np.tile(UP, (len(r), 1)), "N": nrm, "width": hgt, "thick": KICK_T, "line": mid})
    return boards


# --- the backs: shells of ribs in the hide hood's language ------------------------------------------------------------

def shoe(c, along, across, z0, z1, base=(0.26, 0.20), top=(0.13, 0.10)):
    """A tapered timber shoe on plan point c: base (along, across) at z0 narrowing to top at z1, like a pier's base."""
    al, ac = np.append(_unit(np.asarray(along, float)), 0.0), np.append(_unit(np.asarray(across, float)), 0.0)
    q = []
    for (l, w), zz in ((base, z0), (top, z1)):
        p0 = np.array([c[0], c[1], zz])
        q += [p0 + al * sa * l / 2 + ac * sc * w / 2 for sa, sc in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    V = np.array(q)
    F = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return V, F


def shell_back(spec, bay, ground):
    """One bay of a seat's back: RIB_N slender ribs (RIB_T thick, RIB_D deep, laminated) on edge, each a long shallow
    arch springing from a bundled foot at one end of the bay and landing in the next. At the crown they fan from just
    behind the seat's back edge (the lowest) to `top` above the floor (the highest), leaning back BACK_LEAN degrees, the
    gaps between them widening toward the top. Each foot is a tapered shoe growing out of the berm behind the seat."""
    s0, s1, sg, top = bay
    s, line, A, base = spec["s"], spec["line"], spec["across"] * sg, spec["base_z"]
    C, T, W, N, Af = ribbon_frames(spec)
    # the seat's back edge, top face, at every sample (its height above the floor)
    edge3 = C + W * (sg * land.SEAT_W / 2)
    edge_h = edge3[:, 2] - base
    ss = np.arange(s0, s1 + 1e-9, 0.04)
    ip = lambda arr: np.column_stack([np.interp(ss, s, arr[:, j]) for j in range(arr.shape[1])]) if arr.ndim > 1 else np.interp(ss, s, arr)  # noqa: E731
    E2, Au, B, Eh = ip(edge3[:, :2]), _unit(ip(A)), ip(base), ip(edge_h)
    half = (s1 - s0) / 2
    sm = (s0 + s1) / 2
    a = np.clip(1 - ((ss - sm) / half) ** 2, 0.0, 1.0)  # the arch: 0 at the feet, 1 at the crown
    # the feet: shoes FOOT_BACK behind the back edge, their tops a little below the edge there
    feet = []
    for f in (s0, s1):
        e = np.array([np.interp(f, s, edge3[:, 0]), np.interp(f, s, edge3[:, 1])])
        au = _unit(np.array([np.interp(f, s, A[:, 0]), np.interp(f, s, A[:, 1])]))
        c = e + au * FOOT_BACK
        g = float(ground(np.array([c[0]]), np.array([c[1]]))[0]) if ground is not None else float(np.interp(f, s, base))
        zf = max(float(np.interp(f, s, edge3[:, 2])) + RIB_T / 2 + 0.03, g + 0.10)  # the lowest rib's height there
        feet.append((c, au, g, zf))
    zfoot = feet[0][3] + (feet[1][3] - feet[0][3]) * (ss - s0) / (s1 - s0)  # absolute
    zlin = zfoot - B  # above the floor
    n = RIB_N if top >= 0.85 and (s1 - s0) > 4.0 else RIB_N - 1
    # the lowest rib runs a hand's breadth of daylight above the seat's back edge (following it up its ramps) and dips
    # into the shoes at the feet; the highest is an arch reaching `top` at the crown; the rest fan between them
    zmid = float(np.interp(sm, ss, zlin))
    lo_c = float(np.interp(sm, ss, Eh)) + RIB_T / 2 + 0.03
    need = Eh + RIB_T / 2 + 0.03
    lo = zlin + (lo_c - zmid) * a
    for _ in range(6):  # the higher of the two, eased so that it bends no tighter than the ramp itself
        lo = land._ease(np.column_stack([ss, np.maximum(lo, need)]), KNEE, 0.04)[:, 1]
    lo = np.maximum(lo, need - 0.004)
    cn = top - RIB_T / 2
    hi = zlin + (cn - zmid) * a
    hi = np.maximum(hi, lo)
    frac = (np.arange(n) / (n - 1)) ** GAP_GROWTH
    crowns = [float(np.interp(sm, ss, lo + (hi - lo) * f_)) for f_ in frac]
    lean = math.tan(math.radians(BACK_LEAN))
    strakes, solids = [], []
    for k, f_ in enumerate(frac):
        h = lo + (hi - lo) * f_  # above the floor
        off_c = 0.03 + RIB_D / 2 + np.maximum(h - lo, 0.0) * lean
        spread = (k / (n - 1) - 0.5) * 0.08  # where it lands on the shoe's top
        off = FOOT_BACK + spread + (off_c - FOOT_BACK - spread) * a
        P = np.column_stack([E2 + Au * off[:, None], B + h])
        Tt = _unit(np.gradient(P, axis=0))
        # on edge: its depth lies across the shell, which leans back; its thickness in the shell's surface
        dirn = _unit(np.column_stack([Au * lean, np.ones(len(ss))]))  # up the shell, leaning back
        Wd = _unit(np.cross(dirn, Tt))
        Wd[np.einsum("ij,ij->i", Wd[:, :2], Au) < 0] *= -1
        Nt = _unit(np.cross(Tt, Wd))
        Nt[Nt[:, 2] < 0] *= -1
        strakes.append({"P": P + Nt * (RIB_T / 2), "W": Wd, "N": Nt, "width": np.full(len(ss), RIB_D), "thick": RIB_T, "line": P})
    for c, au, g, zf in feet:
        tg = np.array([-au[1], au[0]])
        solids.append(shoe(c, tg, au, g - 0.15, zf + 0.04 + RIB_T / 2))
    return {"strakes": strakes, "solids": solids, "feet": [f[0] for f in feet], "crowns_m": [round(float(v), 3) for v in crowns],
            "bay_m": round(float(np.sum(np.hypot(*np.diff(E2, axis=0).T))), 2), "ribs": n}


# --- the elements ---------------------------------------------------------------------------------------------------

def deck(site):
    """The deck: its outer five strakes follow the outer edge the whole way (and lift into the bench along the swell),
    the rest are offsets of the centreline, cut as stealers where the deck narrows; an upstand on the pool side, broken
    where the tongue grows out over the water."""
    s_all = np.arange(0.0, site.walk_s[-1] + 1e-9, 0.05)
    fr = [site.deck_frame(s) for s in s_all]
    P = np.array([f[0] for f in fr])
    Nn = np.array([f[1] for f in fr])
    hi = np.array([f[2] for f in fr])
    ho = np.array([f[3] for f in fr])
    z = np.array([f[4] for f in fr])
    Nn = _unit(land._ease(Nn, 0.3, 0.05))  # the segment normals, eased
    s0, s1 = site.deck_wave_s
    wave = site.seat_specs["deck_wave"]
    strakes = []
    # the outer band: five strakes along the eased outer edge, left out where they rise into the bench
    oe, on = site.deck_oe, site.deck_oe_n
    for k in range(land.SEAT_N):
        line = oe + on * (0.01 + STRAKE_W / 2 + k * PITCH)
        for r in runs((site.walk_s < s0 + 0.02) | (site.walk_s > s1 - 0.02)):
            strakes.append(flat_strake(line[r], np.interp(site.walk_s[r], site.walk_s, site.deck_level), STRAKE_W, line=line[r], ))
    # the rest: offsets of a gentler line than the centreline (eased 1.5 m), so that none bends tighter than about
    # 3.4 m; the pool edge and the band's edge are cut, as stealers
    ref = land._ease(P, 1.5, 0.05)
    tr = _unit(np.gradient(ref, axis=0))
    nr = np.stack([-tr[:, 1], tr[:, 0]], -1)
    shift = np.einsum("ij,ij->i", P - ref, nr)
    band_in = -ho + 0.01 + land.SEAT_N * PITCH + shift
    inner = hi + shift
    for o in np.arange(float(band_in.min()) - PITCH, float(inner.max()) + PITCH, PITCH):
        strakes += clipped(band_in, inner, o + STRAKE_W / 2, ref, nr, z)
    els = [{"name": "deck", "kind": "deck", "strakes": strakes,
            "why": {"edgewise": "the deck's centreline and outer edge follow the pool round", "flatwise": "the deck dips to the pool's level"}}]
    s_t = site.s_swell
    ok = np.abs(s_all - s_t) > 1.4
    els.append({"name": "deck_upstand", "kind": "upstand",
                "strakes": [rib(P[r] + Nn[r] * (hi[r, None] - 0.0175), z[r] + 0.08, height=0.08 + STRAKE_T, thick=STRAKE_T) for r in runs(ok)],
                "why": {"flatwise": "the upstand follows the deck's pool edge in plan"}})
    els += tongue(site, P, Nn, hi, z, s_all)
    els += seat_elements(site, "deck_wave", wave, ground=None)
    return els


def tongue(site, P, Nn, hi, z, s_all):
    """The tongue: straight strakes square off the deck's pool edge, cut by taper cuts to a pointed leaf 2.2 m out over
    the water, the outer 1.8 m dipping 0.25 m in two opposite arcs (radius 3.3 m)."""
    s_t = site.s_swell
    k = int(np.argmin(np.abs(s_all - s_t)))
    ax = _unit(Nn[k])
    side = np.array([ax[1], -ax[0]])
    base = P[k] + ax * hi[k]
    z0 = float(z[k])
    Lt, half0 = 2.2, 1.25
    xs = np.arange(-0.6, Lt + 1e-9, 0.04)
    u = np.clip(xs / Lt, 0, 1)
    halfw = half0 * (1 - u) ** 0.75 * (1 - 0.25 * u)
    dip = land.two_arc(xs - (Lt - 1.8), 1.8, 0.25)
    strakes = []
    for o in np.arange(-half0 + STRAKE_W / 2, half0, PITCH):
        line = base[None, :] + np.outer(xs, ax) + side * o
        de, _ = site.deck_out(line[:, 0], line[:, 1])
        lo = np.maximum(o - STRAKE_W / 2, -halfw)
        up = np.minimum(o + STRAKE_W / 2, halfw)
        inside = (de > GAP) & (up - lo > MIN_STEALER)
        for r in runs(inside):
            st = flat_strake(line[r], z0 - dip[r], STRAKE_W, line=line[r])
            flip = np.dot(st["W"][len(r) // 2, :2], side) < 0
            ea, eb = up[r] - o, lo[r] - o
            st["edge_a"], st["edge_b"] = (-eb, -ea) if flip else (ea, eb)
            st["width"] = st["edge_a"] - st["edge_b"]
            strakes.append(st)
    return [{"name": "tongue", "kind": "tongue", "strakes": strakes, "tip": base + ax * Lt, "tip_z": z0 - 0.25, "level": z0,
             "why": {"flatwise": "the dip at the tongue's end"}}]


def seat_elements(site, name, spec, ground):
    """A seat's ribbon, its kick and (where it has one) its back of ribs."""
    els = []
    st = ribbon(spec)
    els.append({"name": name, "kind": "seat", "strakes": st, "spec": spec,
                "why": {"edgewise": "the seat's plan line", "flatwise": "the ramp's two arcs (3.70 m)"}})
    els.append({"name": f"{name}_kick", "kind": "kick", "strakes": kicks(spec, ground or site.heights),
                "why": {"flatwise": "the kick follows the seat's plan line"}})
    backs = [shell_back(spec, bay, ground or site.heights) for bay in spec.get("bays", [])]
    if backs:
        els.append({"name": f"{name}_back", "kind": "back", "strakes": sum([b["strakes"] for b in backs], []),
                    "solids": sum([b["solids"] for b in backs], []), "shell": [{k: v for k, v in b.items() if k not in ("strakes", "solids")} for b in backs],
                    "why": {"edgewise": "a rib following the seat round in plan, laminated", "flatwise": "a rib's arch from foot to foot, laminated"}})
    return els


def path_timber(site):
    """Boardwalk where a channel crosses wet ground: strakes along it at a constant width (the gravel's breathing
    stops where the timber starts), with an upstand on the water side. Edging only where a channel becomes timber: a rib
    along each gravel edge that rises out of the ground over the 5 m before the timber and sinks again after it."""
    els = []
    for name, path in site.paths.items():
        pts, s, lev, bw = path["points"], path["s"], path["level"], path["boardwalk"]
        t = _unit(np.gradient(pts, axis=0))
        n = np.stack([-t[:, 1], t[:, 0]], -1)
        for r in runs(bw >= land.BOARD_FROM):
            r = np.array(r)
            nb = int(round(float(np.median(path["width"][r])) / PITCH))
            strakes = []
            for k in range(nb):
                o = (k - (nb - 1) / 2) * PITCH
                line = pts[r] + n[r] * o
                strakes.append(flat_strake(line, lev[r], STRAKE_W, line=line))
            side = 1.0 if np.einsum("ij,ij->i", n[r], site.bog[None, :] - pts[r]).mean() >= 0 else -1.0
            hw = nb * PITCH / 2
            strakes.append(rib(pts[r] + n[r] * (side * (hw - 0.03)), lev[r] + 0.08, height=0.08 + STRAKE_T, thick=0.035))
            els.append({"name": f"boardwalk_{name}", "kind": "boardwalk", "strakes": strakes, "path": name, "width_m": round(nb * PITCH - GAP, 3),
                        "why": {"edgewise": "the channel's line over the bog", "flatwise": "the boardwalk's ramps"}})
    ribs = []
    for spot in site.edging_spots:
        name, at, kind = spot[0], spot[1], spot[2]
        hp = site.paths[name]
        s, L = hp["s"], float(hp["s"][-1])
        s_at = 0.0 if at == "start" else (L if at == "end" else float(at))
        # which way the gravel lies from the timber
        if at == "start":
            sense = 1.0
        elif at == "end":
            sense = -1.0
        elif kind == "boardwalk":
            sense = 1.0 if np.interp(s_at + 0.6, s, hp["boardwalk"]) < np.interp(s_at - 0.6, s, hp["boardwalk"]) else -1.0
        else:
            sense = -1.0
        ss = np.arange(0.0, 5.0 + 1e-9, 0.05)
        sides = (1.0, -1.0) if len(spot) < 4 else ((-1.0,) if spot[3] == "right" else (1.0,))
        for side in sides:
            Q, top = [], []
            for d in ss:
                sv = s_at + sense * d
                if not (0.0 <= sv <= L):
                    Q.append(None)
                    top.append(None)
                    continue
                p, dd, nl, hw, lv = site.path_frame(name, sv)
                Q.append(p + nl * side * (hw + RIB_W / 2))
                top.append(lv - 0.05 + 0.09 * smooth(5.0, 0.6, d))
            ok = np.array([q is not None for q in Q])
            Qa = np.array([q if q is not None else [np.nan, np.nan] for q in Q])
            ta = np.array([tp if tp is not None else np.nan for tp in top])
            ok &= ta > np.nan_to_num(np.interp(0, [0], [0])) - 1e9
            # not inside another channel's gravel, nor under the deck
            for other, op in site.paths.items():
                if other == name:
                    continue
                dq, tq, _ = land.to_polyline(np.nan_to_num(Qa[:, 0]), np.nan_to_num(Qa[:, 1]), op["points"], reach=3.0)
                ohw = np.interp(tq * op["s"][-1], op["s"], op["width"]) / 2
                ok &= ~(np.isfinite(dq) & (dq < ohw + 0.02))
            de, _ = site.deck_out(np.nan_to_num(Qa[:, 0]), np.nan_to_num(Qa[:, 1]))
            ok &= ~(np.isfinite(de) & (de < 0.05))
            lv_at = np.array([site.path_frame(name, s_at + sense * d)[4] if 0 <= s_at + sense * d <= L else np.nan for d in ss])
            ok &= np.nan_to_num(ta - lv_at, nan=-1) > -0.035  # out of the ground
            for rr in runs(ok):
                if np.hypot(*np.diff(Qa[rr], axis=0).T).sum() > 0.5:
                    ribs.append(rib(Qa[rr], ta[rr]))
    els.append({"name": "path_edging", "kind": "edging", "strakes": ribs,
                "why": {"flatwise": "the edging follows the gravel's edge in plan"}})
    return els


def hide(site):
    """The hide: the leaf of straight strakes square to the boardwalk, cut by taper cuts to its outline; the hood of
    arches in their own planes from two bundled feet, each a tapered shoe; the seat ribbon along the back edge on its kick."""
    hd = site.hide
    lev = hd["level"]
    ax, out = _unit(hd["along"]), _unit(hd["out"])
    xs = np.arange(-land.LEAF_L / 2 - 0.13, land.LEAF_L / 2 + 1e-9, 0.04)
    back = np.interp(xs, hd["leaf_x"], hd["leaf_back"], left=hd["leaf_back"][0])
    front = np.interp(xs, hd["leaf_x"], hd["leaf_front"], left=hd["leaf_front"][0])
    strakes = []
    for o in np.arange(-float(front.max()) + STRAKE_W / 2, float(back.max()), PITCH):
        line = hd["axis_mid"][None, :] + np.outer(xs, ax) + out * o
        lo = np.maximum(o - STRAKE_W / 2, -front)
        up = np.minimum(o + STRAKE_W / 2, back)
        for r in runs(up - lo > MIN_STEALER):
            st = flat_strake(line[r], lev, STRAKE_W, line=line[r])
            flip = np.dot(st["W"][len(r) // 2, :2], out) < 0
            ea, eb = up[r] - o, lo[r] - o
            st["edge_a"], st["edge_b"] = (-eb, -ea) if flip else (ea, eb)
            st["width"] = st["edge_a"] - st["edge_b"]
            strakes.append(st)
    els = [{"name": "hide_leaf", "kind": "platform", "strakes": strakes, "outline": hd["outline"], "level": lev,
            "why": {}}]
    # the hood
    R, rise = hd["arch_R"], hd["arch_rise"]
    foot_z = lev + FOOT_UP
    arches, clear = [], []
    xa = np.linspace(-land.LEAF_L / 2, land.LEAF_L / 2, 241)
    rho = np.sqrt(np.maximum(R * R - xa ** 2, 0.0)) - (R - rise)
    for phi in hd["arch_phi_deg"]:
        ph = math.radians(phi)
        dirn = np.append(out * math.sin(ph), math.cos(ph))
        Q = np.column_stack([hd["axis_mid"][0] + ax[0] * xa, hd["axis_mid"][1] + ax[1] * xa, np.full(len(xa), foot_z)]) + np.outer(rho, dirn)
        nrm = _unit(np.cross(np.append(ax, 0.0), dirn))
        t = _unit(np.gradient(Q, axis=0))
        Wv = _unit(np.cross(nrm[None, :], t))
        arches.append({"P": Q + nrm * (ARCH_W / 2), "W": Wv, "N": np.tile(nrm, (len(Q), 1)), "width": np.full(len(Q), ARCH_D), "thick": ARCH_W, "line": Q})
        clear.append((phi, float(rise * math.sin(ph)), float(foot_z + rise * math.cos(ph) - lev)))
    feet = []
    for f in hd["feet"]:
        g = float(site.heights(np.array([f[0]]), np.array([f[1]]))[0])
        feet.append(shoe(f, ax, out, min(g, lev) - 0.15, foot_z + 0.04, base=(0.40, 0.34), top=(0.20, 0.17)))
    els.append({"name": "hide_hood", "kind": "hood", "strakes": arches, "solids": feet, "arch_clear": clear,
                "why": {"edgewise": "each arch, laminated", "flatwise": "each arch, laminated"}})
    els += seat_elements(site, "hide", site.seat_specs["hide"], ground=None)
    return els


EDGING_DEPTH = 0.18  # the edging stones go this far below the pavement
SETT_T = 0.08


def edge_stone(site):
    """The plot's made edge in stone: the edging (one long block per run, EDGING_W wide, its top EDGING_UP above the
    pavement and EDGING_DEPTH below it), and a flush band of setts across each gate's mouth."""
    ed = getattr(site, "edging", None)
    if not ed:
        return []
    blocks = []
    for r in ed["runs"]:
        P2, top = r["line"], r["top"]
        P = np.column_stack([P2, top])
        T = _unit(np.gradient(P, axis=0))
        Wv = _unit(np.cross(UP[None, :], T))
        Wv[:, 2] = 0.0
        Wv = _unit(Wv)
        N = np.tile(UP, (len(P), 1))
        blocks.append({"P": P, "W": Wv, "N": N, "width": np.full(len(P), land.EDGING_W), "thick": land.EDGING_UP + EDGING_DEPTH, "line": P,
                       "edge_a": np.full(len(P), land.EDGING_W / 2), "edge_b": np.full(len(P), -land.EDGING_W / 2)})
    setts = []
    for name, m in ed["mouths"].items():
        poly = np.asarray(m["polygon"], float)
        # anticlockwise in plan by its area (the first corner alone can be a reflex one), so the top faces up, the
        # bottom down and every side out
        area = 0.5 * float(np.sum(poly[:, 0] * np.roll(poly[:, 1], -1) - np.roll(poly[:, 0], -1) * poly[:, 1]))
        if area < 0:
            poly = poly[::-1].copy()
        z1, z0 = m["level"] + 0.004, m["level"] - SETT_T
        n = len(poly)
        V = np.vstack([np.column_stack([poly, np.full(n, z1)]), np.column_stack([poly, np.full(n, z0)])])
        F = [tuple(range(n)), tuple(n + i for i in range(n))[::-1]]
        F += [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
        setts.append((V, F))
    return [{"name": "edging", "kind": "stone_edging", "strakes": blocks, "why": {}},
            {"name": "gate_setts", "kind": "setts", "strakes": [], "solids": setts, "why": {}}]


def all_elements(site):
    els = deck(site) + path_timber(site) + hide(site)
    els += seat_elements(site, "eddy", site.seat_specs["eddy"], ground=site.heights)
    els += seat_elements(site, "serpentine", site.seat_specs["serpentine"], ground=site.heights)
    for name in [n for n in site.seat_specs if n.startswith("edge_seat")]:  # riding the plot's edging
        els += seat_elements(site, name, site.seat_specs[name], ground=None)
    els += edge_stone(site)
    for e in els:
        e["makeability"] = makeability(e)
    return els


def _cross2(a, b):
    return float(a[0] * b[1] - a[1] * b[0])


def seat_point(el, i, u=0.5):
    """Where a sitter's hips rest on a seat ribbon at sample i: u of the way across from the back edge to the front (the
    centreline at 0.5); the point on the strakes' top face, and the way the seat faces (plan unit vector, away from the
    back)."""
    spec = el["spec"]
    C, T, W, N, A = ribbon_frames(spec)
    sgn = seat_back_side(spec, i)
    off = sgn * (land.SEAT_W / 2) * (1 - 2 * u)
    q = C[i] + W[i] * off
    return q, -A[i, :2] * sgn


def seat_back_side(spec, i):
    """+1 if the seat's back (or, where it has none, its berm and planting) lies toward +across at sample i, else -1."""
    fr = spec.get("front")
    if fr is not None and fr[i] != 0:
        return -float(fr[i])
    b = spec["back"]
    if b[i] != 0:
        return float(b[i])
    if "crossover" in spec:
        return 1.0 if spec["s"][i] < 0.5 * sum(spec["crossover"]) else -1.0
    nz = np.nonzero(b)[0]
    return float(b[nz[np.argmin(np.abs(nz - i))]]) if len(nz) else 1.0


# --- makeability ----------------------------------------------------------------------------------------------------

def _piece_joints(L, k):
    """Joints along a strake of length L so that no piece is longer than PIECE_MAX, staggered STAGGER apart from one
    strake to the next."""
    if L <= PIECE_MAX:
        return []
    n = int(math.ceil(L / PIECE_MAX))
    first = L / n + STAGGER * ((k % 3) - 1) * min(1.0, (PIECE_MAX - L / n) / STAGGER + 0.0)
    first = float(np.clip(first, L - (n - 1) * PIECE_MAX, PIECE_MAX))
    return [first + i * (L - first) / (n - 1) for i in range(n - 1)] if n > 2 else [first]


def makeability(el, step=0.1):
    """For an element: the tightest bend edgewise and flatwise (on each strake's nominal line, its cut ends left out),
    the worst twist in degrees per metre, the longest piece once jointed, the share of its length bending tighter than
    R_REVIEW and R_FLOOR, and the named stretches tighter than R_REVIEW."""
    best_e, best_f, worst_t = (np.inf, None), (np.inf, None), (0.0, None)
    total, under3, under15 = 0.0, 0.0, 0.0
    longest, joints, exceptions = 0.0, [], []
    for k, st in enumerate(el["strakes"]):
        Pn = st.get("line", st["P"])
        if Pn.shape[1] == 2:
            Pn = np.column_stack([Pn, st["P"][:, 2]])
        cum = _arclen(Pn)
        L = float(cum[-1])
        jt = _piece_joints(L, st.get("index", k))
        pieces = np.diff([0.0] + jt + [L])
        longest = max(longest, float(pieces.max()))
        joints += [(k, round(j, 2)) for j in jt]
        if L < 0.5:
            continue
        ss = np.arange(0.15, L - 0.15, step)
        if len(ss) < 5:
            continue
        Q = np.column_stack([np.interp(ss, cum, Pn[:, j]) for j in range(3)])
        Wq = _unit(np.column_stack([np.interp(ss, cum, st["W"][:, j]) for j in range(3)]))
        Nq = _unit(np.column_stack([np.interp(ss, cum, st["N"][:, j]) for j in range(3)]))
        kv = (Q[2:] - 2 * Q[1:-1] + Q[:-2]) / step ** 2
        # a gentle easing over 0.15 m, so that sampling noise does not pass for a bend
        ker = np.ones(3) / 3
        ke = np.convolve(np.abs(np.einsum("ij,ij->i", kv, Wq[1:-1])), ker, mode="same")
        kf = np.convolve(np.abs(np.einsum("ij,ij->i", kv, Nq[1:-1])), ker, mode="same")
        T = _unit(np.gradient(Q, axis=0))
        Wp = _unit(Wq - T * np.einsum("ij,ij->i", Wq, T)[:, None])
        cr = np.einsum("ij,ij->i", np.cross(Wp[:-1], Wp[1:]), T[:-1])
        tw = np.degrees(np.abs(np.arctan2(cr, np.einsum("ij,ij->i", Wp[:-1], Wp[1:])))) / step
        tw = np.convolve(tw, np.ones(5) / 5, mode="same")
        seg = step * len(ke)
        total += seg
        kmax = np.maximum(ke, kf)
        under3 += step * float((kmax > 1 / R_REVIEW).sum())
        under15 += step * float((kmax > 1 / R_FLOOR).sum())
        for name, kk in (("edgewise", ke), ("flatwise", kf)):
            i = int(np.argmax(kk))
            r = 1 / kk[i] if kk[i] > 0 else np.inf
            if name == "edgewise" and r < best_e[0]:
                best_e = (r, Q[i + 1])
            if name == "flatwise" and r < best_f[0]:
                best_f = (r, Q[i + 1])
            for rr in runs(kk > 1 / R_REVIEW):
                j = rr[int(np.argmax(kk[rr]))]
                exceptions.append({"strake": k, "bend": name, "radius_m": round(float(1 / kk[j]), 2), "where": np.round(Q[j + 1], 2).tolist(),
                                   "length_m": round(step * len(rr), 2), "why": el.get("why", {}).get(name, "")})
        if len(tw):
            i = int(np.argmax(tw))
            if tw[i] > worst_t[0]:
                worst_t = (float(tw[i]), Q[i])
    # one line per kind of exception, worst first, so that the record stays readable
    named = {}
    for ex in sorted(exceptions, key=lambda e: e["radius_m"]):
        key = (ex["bend"], tuple(np.round(np.asarray(ex["where"][:2]) / 1.0)))
        if key not in named:
            named[key] = ex
    out = {
        "edgewise_min_radius_m": round(float(best_e[0]), 2) if np.isfinite(best_e[0]) else None,
        "edgewise_where": None if best_e[1] is None else np.round(best_e[1], 2).tolist(),
        "flatwise_min_radius_m": round(float(best_f[0]), 2) if np.isfinite(best_f[0]) else None,
        "flatwise_where": None if best_f[1] is None else np.round(best_f[1], 2).tolist(),
        "worst_twist_deg_per_m": round(worst_t[0], 1),
        "worst_twist_where": None if worst_t[1] is None else np.round(worst_t[1], 2).tolist(),
        "twist_flag": worst_t[0] > TWIST_FLAG,
        "longest_piece_m": round(longest, 2),
        "joints": len(joints),
        "share_under_3m": round(under3 / total, 4) if total else 0.0,
        "share_under_1.5m": round(under15 / total, 4) if total else 0.0,
        "exceptions": list(named.values())[:12],
    }
    return out


def _r(v):
    return "straight" if v is None or v > 1000 else f"{v}"


def table(els):
    rows = [("element", "pieces", "edge min m", "flat min m", "twist deg/m", "longest", "joints", "<3.0", "<1.5")]
    els = [e for e in els if e["kind"] not in ("stone_edging", "setts")]  # stone, not timber
    for e in els:
        m = e["makeability"]
        rows.append((e["name"], str(len(e["strakes"])), _r(m['edgewise_min_radius_m']), _r(m['flatwise_min_radius_m']),
                     f"{m['worst_twist_deg_per_m']}" + (" !" if m["twist_flag"] else ""), f"{m['longest_piece_m']}", str(m["joints"]),
                     f"{100 * m['share_under_3m']:.1f}%", f"{100 * m['share_under_1.5m']:.1f}%"))
    wd = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    lines = ["  ".join(c.ljust(wd[i]) for i, c in enumerate(r)) for r in rows]
    for e in els:
        for ex in e["makeability"]["exceptions"]:
            lines.append(f"  {e['name']}: {ex['bend']} {ex['radius_m']} m over {ex['length_m']} m at {ex['where']} ({ex['why']})")
        if e["kind"] == "back":
            for sh in e["shell"]:
                lines.append(f"  {e['name']}: bay {sh['bay_m']:.2f} m, {sh['ribs']} ribs, crowns at {sh['crowns_m']} m above the floor")
        if e["name"] == "hide_hood":
            for phi, reach, hgt in e["arch_clear"]:
                lines.append(f"  hide_hood: arch at {phi:.0f} deg reaches {reach:.2f} m back, {hgt:.2f} m above the leaf at its crown")
    return "\n".join(lines)


if __name__ == "__main__":
    import time
    t0 = time.time()
    import sys
    site = land.Site(land.load_design(land.design_arg(sys.argv)))
    els = all_elements(site)
    print(f"{len(els)} elements in {time.time() - t0:.1f} s")
    print(table(els))

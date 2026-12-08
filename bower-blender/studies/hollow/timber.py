"""The timber of the garden, as pieces a joiner could make: strakes, ribs, arches, cradles and feet.

Pure numpy, no Blender. Every element (the deck and its tongue, the four seats with their backs and cradles, the hide's
leaf and hood, the boardwalk, the short runs of path edging) is a list of strakes, each a centre curve with, at every
sample, the direction its width lies in (W), the normal of its top face (N) and its width, plus solids for the blocks and
plates that carry them. `hollow.py` turns them into meshes and layout.json lists them; `makeability` measures every
piece: how tightly it bends edgewise (in the plane of its face) and flatwise (through its thickness), how fast it twists,
and how long its pieces are once jointed at 12 m with staggered joints. `python timber.py` prints that as a table.

One language for all four seats (land.py's seat specs): a ribbon of SEAT_N strakes that leaves the floor and rises to
seat height over a 2.4 m ramp of two opposite arcs (radius 3.38 m), tilted back 4 degrees, with no riser faces and no
rolled edges: open underneath, carried on flat-cut cradles about 0.6 m apart. Where a seat has a back it is a lattice:
slender ribs springing from bundled feet 2.5 to 3 m apart, fanning and crossing in one flush layer (notched half laps),
each rib a planar curve cut from board.
"""

import math

import numpy as np

import land
from land import smooth

STRAKE_W, STRAKE_T, GAP = 0.090, 0.035, 0.008
PITCH = STRAKE_W + GAP
RIB_W, RIB_H = 0.045, 0.090  # path edging, on edge
LAT_W, LAT_D = 0.040, 0.080  # a lattice rib: 40 mm in its own plane, 80 mm deep through the back (cut from 80 mm board)
ARCH_W, ARCH_D = 0.045, 0.120  # a hide arch: 45 mm thick, 120 mm deep in its plane (laminated, bent)
CRADLE_T = 0.045
CRADLE_EVERY = 0.6
FOOT_UP = 0.12  # a lattice foot block stands this far above the floor; the ribs spring from its top
BACK_TOP = 0.90  # the lattice's top above the floor
BAY = 2.75  # the lattice's feet about this far apart (never more than 3.0)
BACK_LEAN = 12.0  # degrees the lattice leans back from the vertical
LAT_R = 5.4  # each rib, drawn on the back's surface, is an arc of this radius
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


def cradles(spec, ground=None):
    """Flat-cut plates under a ribbon, CRADLE_EVERY apart wherever the seat stands more than 8 cm clear of its floor:
    each in the plane square to the ribbon, its top following the strakes' underside (and so the tilt), set in 12 cm from
    both edges so that the seat oversails it and the space under it stays open and in shadow."""
    C, T, W, N, A = ribbon_frames(spec)
    s, z = spec["s"], spec["z"]
    solids = []
    ok = z > 0.08
    for r in runs(ok):
        s0, s1 = s[r[0]], s[r[-1]]
        nb = max(int(round((s1 - s0) / CRADLE_EVERY)), 1)
        for sc in np.linspace(s0 + 0.15, s1 - 0.15, nb + 1) if s1 - s0 > 0.4 else [0.5 * (s0 + s1)]:
            i = int(np.clip(np.searchsorted(s, sc), 0, len(s) - 1))
            half = land.SEAT_W / 2 - 0.12
            top_a = C[i] + W[i] * half - N[i] * STRAKE_T
            top_b = C[i] - W[i] * half - N[i] * STRAKE_T
            floor = float(spec["base_z"][i])
            if ground is not None:
                floor = min(floor, float(ground(np.array([C[i, 0]]), np.array([C[i, 1]]))[0]))
            bot_a = np.array([top_a[0], top_a[1], floor - 0.02])
            bot_b = np.array([top_b[0], top_b[1], floor - 0.02])
            ax = _unit(np.array([T[i, 0], T[i, 1], 0.0]))
            solids.append(prism(np.array([bot_b, bot_a, top_a, top_b]), ax, CRADLE_T))
    return solids


# --- the lattice back -----------------------------------------------------------------------------------------------

def _arc2(p0, p1, R, bulge):
    """Points along a circular arc of radius R from p0 to p1 in a plane, bulging toward the unit vector `bulge` side."""
    c = p1 - p0
    L = float(np.linalg.norm(c))
    R = max(R, L / 2 + 1e-6)
    nc = np.array([-c[1], c[0]]) / L
    if np.dot(nc, bulge) < 0:
        nc = -nc
    M = (p0 + p1) / 2
    O = M - nc * math.sqrt(R * R - L * L / 4)
    a0 = math.atan2(*(p0 - O)[::-1])
    a1 = math.atan2(*(p1 - O)[::-1])
    da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    k = max(int(abs(da) * R / 0.03), 8)
    ang = a0 + da * np.linspace(0, 1, k + 1)
    return O + R * np.column_stack([np.cos(ang), np.sin(ang)])


def lattice(spec, sign, ground):
    """A lattice back along the part of a ribbon whose back stands on side `sign`. Its surface rises from the seat's back
    edge (offset behind it as it climbs, leaning back BACK_LEAN degrees) to BACK_TOP above the floor; feet
    stand on that surface's foot, BAY apart. From every foot up to six ribs fan out: to the apexes mid-way across the
    bays either side, over the next feet, and mid-way across the bays beyond; at each end a rib runs up out of the last foot to meet them.
    Each rib is drawn on the surface as an arc of LAT_R, then flattened onto its best plane so it can be cut from board:
    how far that moves it off the surface, and how far apart two crossing ribs then lie, are reported."""
    back = spec["back"]
    sel = np.where(back == sign)[0]
    if len(sel) < 10:
        return None
    sel = np.arange(sel[0], sel[-1] + 1)
    line, A, base = spec["line"][sel], spec["across"][sel] * sign, spec["base_z"][sel]
    edge = line + A * (land.SEAT_W / 2)
    sig = _arclen(edge)
    Lb = float(sig[-1])

    def S(sv, h):
        sv, h = np.atleast_1d(sv), np.atleast_1d(h)
        ex, ey = np.interp(sv, sig, edge[:, 0]), np.interp(sv, sig, edge[:, 1])
        ax, ay = np.interp(sv, sig, A[:, 0]), np.interp(sv, sig, A[:, 1])
        n = np.hypot(ax, ay)
        ax, ay = ax / n, ay / n
        off = 0.03 + h * math.tan(math.radians(BACK_LEAN))
        return np.column_stack([ex + ax * off, ey + ay * off, np.interp(sv, sig, base) + h])
    m = max(int(round(Lb / BAY)), 1)
    D = float(np.clip(Lb / m, 2.5, 3.0)) if Lb >= 2.5 else Lb
    trim = (Lb - m * D) / 2  # the back is shortened (or run on) equally at both ends to keep its bays 2.5 to 3 m
    feet = [trim + i * D for i in range(m + 1)]
    H = BACK_TOP
    ribs2 = []  # in the development: (sigma, h) polylines
    for i, f in enumerate(feet):
        p0 = np.array([f, FOOT_UP])
        if i < m:
            ribs2.append(_arc2(p0, np.array([f + D / 2, H]), LAT_R, np.array([-1.0, 1.0])))
            ribs2.append(_arc2(p0, np.array([f + D, H]), LAT_R, np.array([-1.0, 1.0])))
        if i > 0:
            ribs2.append(_arc2(p0, np.array([f - D / 2, H]), LAT_R, np.array([1.0, 1.0])))
            ribs2.append(_arc2(p0, np.array([f - D, H]), LAT_R, np.array([1.0, 1.0])))
        # and the longest, fanning out to the middle of the bay beyond the next foot
        if i + 1 < m:
            ribs2.append(_arc2(p0, np.array([f + 1.5 * D, H]), LAT_R, np.array([-1.0, 1.0])))
        if i > 1:
            ribs2.append(_arc2(p0, np.array([f - 1.5 * D, H]), LAT_R, np.array([1.0, 1.0])))
    ribs2.append(_arc2(np.array([feet[0], FOOT_UP]), np.array([feet[0], H]), LAT_R, np.array([-1.0, 0.0])))
    ribs2.append(_arc2(np.array([feet[-1], FOOT_UP]), np.array([feet[-1], H]), LAT_R, np.array([1.0, 0.0])))
    strakes, dev, planes = [], 0.0, []
    for r2 in ribs2:
        Q = S(r2[:, 0], r2[:, 1])
        c = Q.mean(0)
        _, _, vt = np.linalg.svd(Q - c)
        nrm = vt[2]
        mid = Q[len(Q) // 2]
        outward = np.append(np.array([np.interp(r2[len(r2) // 2, 0], sig, A[:, 0]), np.interp(r2[len(r2) // 2, 0], sig, A[:, 1])]), 0.0)
        if np.dot(nrm, outward) < 0:
            nrm = -nrm  # the plane's normal points away from the sitter
        Qp = Q - np.outer((Q - c) @ nrm, nrm)
        dev = max(dev, float(np.max(np.linalg.norm(Qp - Q, axis=1))))
        t = _unit(np.gradient(Qp, axis=0))
        Wv = _unit(np.cross(nrm[None, :], t))
        P = Qp + nrm * (LAT_D / 2)  # the rib's depth centred on the surface
        strakes.append({"P": P, "W": Wv, "N": np.tile(nrm, (len(P), 1)), "width": np.full(len(P), LAT_W), "thick": LAT_D, "line": Qp,
                        "dev2": r2})
        planes.append((c, nrm))
        _ = mid
    # crossings: where two ribs cross in the development, how far apart they lie once flattened
    gaps = []
    for a in range(len(strakes)):
        for b in range(a + 1, len(strakes)):
            ra, rb = strakes[a]["dev2"], strakes[b]["dev2"]
            d = np.linalg.norm(ra[:, None, :] - rb[None, :, :], axis=2)
            i, j = np.unravel_index(int(np.argmin(d)), d.shape)
            if d[i, j] < 0.02 and 0 < i < len(ra) - 1 and 0 < j < len(rb) - 1:
                gaps.append(float(np.linalg.norm(strakes[a]["line"][i] - strakes[b]["line"][j])))
    solids = []
    for f in feet:
        p = S(f, 0.0)[0]
        i = int(np.clip(np.searchsorted(sig, f), 0, len(sig) - 1))
        tg = edge[min(i + 1, len(edge) - 1)] - edge[max(i - 1, 0)]
        g = float(ground(np.array([p[0]]), np.array([p[1]]))[0]) if ground is not None else p[2]
        solids.append(block(p[:2] + A[i] * 0.02, tg, A[i], 0.16, 0.12, min(g, p[2]) - 0.10, p[2] + FOOT_UP))
    for st in strakes:
        st.pop("dev2", None)
    return {"strakes": strakes, "solids": solids, "feet_sigma": feet, "bay_m": D, "length_m": Lb,
            "off_surface_max_m": round(dev, 4), "crossings": len(gaps), "crossing_gap_max_m": round(max(gaps), 4) if gaps else 0.0,
            "feet": [S(f, 0.0)[0, :2] for f in feet]}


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
    s0, s1 = land.DECK_WAVE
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
    """A seat's ribbon, its cradles and (where it has one) its lattice back."""
    els = []
    st = ribbon(spec)
    C, T, W, N, A = ribbon_frames(spec)
    els.append({"name": name, "kind": "seat", "strakes": st, "spec": spec, "solids": cradles(spec, ground),
                "why": {"edgewise": "the seat's plan line", "flatwise": "the ramp's two arcs (3.38 m)"}})
    backs = []
    for sign in (1.0, -1.0):
        lat = lattice(spec, sign, ground or site.heights)
        if lat is not None:
            backs.append(lat)
    if backs:
        els.append({"name": f"{name}_back", "kind": "back", "strakes": sum([b["strakes"] for b in backs], []),
                    "solids": sum([b["solids"] for b in backs], []), "lattice": [{k: v for k, v in b.items() if k not in ("strakes", "solids")} for b in backs],
                    "why": {"edgewise": "a rib's curve, cut from board", "flatwise": "a rib's curve, cut from board"}})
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
        for r in runs(bw > 0.01):
            r = np.array(r)
            nb = int(round(1.5 / PITCH))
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
    arches in their own planes from two bundled feet; the seat ribbon along the back edge on its cradles."""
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
        feet.append(block(f, ax, out, 0.34, 0.30, min(g, lev) - 0.15, foot_z + 0.05))
    els.append({"name": "hide_hood", "kind": "hood", "strakes": arches, "solids": feet, "arch_clear": clear,
                "why": {"edgewise": "each arch, laminated", "flatwise": "each arch, laminated"}})
    els += seat_elements(site, "hide", site.seat_specs["hide"], ground=None)
    return els


def all_elements(site):
    els = deck(site) + path_timber(site) + hide(site)
    els += seat_elements(site, "eddy", site.seat_specs["eddy"], ground=site.heights)
    els += seat_elements(site, "serpentine", site.seat_specs["serpentine"], ground=site.heights)
    for e in els:
        e["makeability"] = makeability(e)
    return els


def seat_point(el, i, u=0.3):
    """Where a sitter's hips rest on a seat ribbon at sample i: u of the way across from the back edge to the front; the
    point on the strakes' top face, and the way the seat faces (plan unit vector)."""
    spec = el["spec"]
    C, T, W, N, A = ribbon_frames(spec)
    b = spec["back"]
    sgn = b[i]
    if sgn == 0:
        nz = np.nonzero(b)[0]
        sgn = b[nz[np.argmin(np.abs(nz - i))]] if len(nz) else 1.0
        if "crossover" in spec:
            sgn = 1.0 if spec["s"][i] < 0.5 * sum(spec["crossover"]) else -1.0
    off = sgn * (land.SEAT_W / 2) * (1 - 2 * u)
    q = C[i] + W[i] * off
    return q, -A[i, :2] * sgn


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
            for lat in e["lattice"]:
                lines.append(f"  {e['name']}: {len(lat['feet_sigma'])} feet {lat['bay_m']:.2f} m apart, ribs off the surface by at most "
                             f"{1000 * lat['off_surface_max_m']:.0f} mm once flattened, {lat['crossings']} crossings, widest gap {1000 * lat['crossing_gap_max_m']:.0f} mm")
        if e["name"] == "hide_hood":
            for phi, reach, hgt in e["arch_clear"]:
                lines.append(f"  hide_hood: arch at {phi:.0f} deg reaches {reach:.2f} m back, {hgt:.2f} m above the leaf at its crown")
    return "\n".join(lines)


if __name__ == "__main__":
    import time
    t0 = time.time()
    site = land.Site(land.load_design())
    els = all_elements(site)
    print(f"{len(els)} elements in {time.time() - t0:.1f} s")
    print(table(els))

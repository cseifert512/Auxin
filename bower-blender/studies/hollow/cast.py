"""Who is in the hollow, where, and doing what: the cast, as data. Pure Python and numpy, no Blender.

Every place is read from the site (the tongue, the deck's bench, the stepping stones, the eddy, the serpentine, the hide,
the paths), never typed, so the cast follows the garden when it changes. `cast(site)` returns one record per person;
hollow.py (through people.py) makes the figures from it, and the web export carries the same records.

Camera manners: the website's camera walks from the deck, along it to the in-bay, down the centre channel and out to
the street, looking back at the Bower. Nobody stands within CLEAR_M of that walk, and nobody within SEEN_M of it faces
the camera while in its view (game-avatar faces do not hold up close): `manners(site, people)` checks both.
"""

import math

import numpy as np

import land

CLEAR_M = 3.0  # nobody this close to the camera's walk
TONGUE_CLEAR_M = 2.8  # but the tongue's sitter, who is the opening frame's subject: on one side of the tip, this far off
SEEN_M = 10.0  # within this, nobody faces the camera
VIEW_HALF_DEG = 55.0  # the camera's half field of view, generously
AWAY_DEG = 70.0  # at least this between a person's facing and the line to the camera: profile, three-quarters behind or behind

# avatars by role: mixed ages and builds, ordinary clothes (Microsoft Rocketbox, MIT)
AVATARS = {
    "tongue": "Female_Adult_17", "reader": "Male_Adult_14", "leaner": "Female_Adult_09", "stone_child": "Male_Child_02",
    "watcher": "Female_Adult_06", "crouch_child": "Female_Child_01", "talk_a": "Male_Adult_03", "talk_b": "Female_Adult_02",
    "lounger": "Male_Adult_16", "serp_a": "Female_Adult_14", "serp_b": "Male_Adult_12", "serp_c": "Female_Adult_13",
    "serp_child": "Female_Child_02", "hide_sit": "Male_Adult_18", "hide_stand": "Female_Adult_07",
    "loop_walker": "Male_Adult_17", "loop_walker_b": "Female_Adult_12", "loop_counter": "Male_Adult_09", "link": "Female_Adult_04",
    # the edge, the gates and the street (some avatars come round twice, far apart: the library here holds 23)
    "edge_a": "Female_Adult_01", "edge_b": "Male_Adult_04", "gate_adult": "Female_Adult_08", "gate_child": "Male_Child_02",
    "pass_a": "Female_Adult_06", "pass_b": "Male_Adult_03", "crossing": "Female_Adult_12",
}
CHILDREN = {"stone_child", "crouch_child", "serp_child", "gate_child"}
WALKERS = ("loop_walker", "loop_walker_b", "loop_counter")  # these loop a walk take on the web; the rest are still


def _unit(v):
    v = np.asarray(v, float)
    return v / max(float(np.linalg.norm(v)), 1e-9)


def _deg(v):
    return math.degrees(math.atan2(v[1], v[0])) % 360.0


def _vec(deg):
    return np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg))])


def camera_walk(site, step=0.5):
    """The website camera's walk, from the site: on the deck abreast of the tongue, along the deck to the in-bay, down
    the centre channel past pass-45 to the main gate, and on across the pavement to the crossing (in a plot; 4 m out
    into the street otherwise). A polyline, resampled every `step` metres."""
    start = site.deck_frame(site.s_swell)[0]
    i0 = int(np.argmin(np.hypot(*(site.walk - start).T)))
    end_in = site.walk[0] if np.hypot(*(site.walk[0] - site.bay["in"])) < np.hypot(*(site.walk[-1] - site.bay["in"])) else site.walk[-1]
    deck = site.walk[i0::-1] if np.allclose(end_in, site.walk[0]) else site.walk[i0:]
    cp = site.paths["centre"]["points"]
    centre = cp[::-1] if np.hypot(*(cp[0] - deck[-1])) > np.hypot(*(cp[-1] - deck[-1])) else cp
    plot = getattr(site, "plot", None)
    if plot:
        tail = np.array([plot["crossing"]["centre"]], float)
    else:
        tail = (centre[-1] + _unit(centre[-1] - centre[-5]) * 4.0)[None, :]
    pts = np.vstack([deck, centre, tail])
    line, _ = land.resample(pts, step)
    return line


def _pave_z(site, xy):
    """The pavement's level at a point outside the park edge, from the plot's pavement (its nearest vertices)."""
    V = np.asarray(site.plot["pavement"]["vertices"], float)
    d = np.hypot(*(V[:, :2] - np.asarray(xy)[:2]).T)
    k = np.argsort(d)[:3]
    w = 1.0 / np.maximum(d[k], 0.05)
    return float(np.sum(V[k, 2] * w) / np.sum(w))



# --- walkers' routes: closed loops on real paving ---------------------------------------------------------------------

ROUTE_STEP = 0.25
EDGE_MARGIN = 0.15  # a walker's line stays this far in from the edge of what it walks on (the path's width less 0.3 m)
BOARD_IN = 0.25  # on a boardwalk, how far inside its edges both feet stay
KEEP_RIGHT = 0.3  # how far right of a path's centre a walker keeps (less on a narrow spur)
WALL_CLEAR = 0.4  # a walker's line outside keeps this far off a building's wall
PROMENADE_OFF = 2.2  # along the promenade, this far out from the park edge: past the edge seat's feet, clear of the lamp row


def _walk_sd_exact(site, x, y):
    g = site.gravel_sdf(x, y)
    for p in site.paths.values():
        if p["boardwalk"].max() < 0.05:
            continue
        d, t, _ = land.to_polyline(x, y, p["points"], reach=3.0)
        ss = t * p["s"][-1]
        hw = np.interp(ss, p["s"], p["width"]) / 2
        bw = np.interp(ss, p["s"], p["boardwalk"])
        g = np.where(np.isfinite(d) & (bw >= land.BOARD_FROM), np.minimum(g, d - hw), g)
    return g


def walk_sd(site, xy):
    """Signed distance to the edge of what can be walked on inside the park (negative inside): the bound gravel of every
    channel and place, and the boardwalks. From a 0.1 m raster made once."""
    xy = np.asarray(xy, float)
    if not hasattr(site, "_walk_grid"):
        P = np.vstack([p["points"] for p in site.paths.values()])
        lo, hi = P.min(0) - 4.0, P.max(0) + 4.0
        gx, gy = np.arange(lo[0], hi[0] + 0.1, 0.1), np.arange(lo[1], hi[1] + 0.1, 0.1)
        X, Y = np.meshgrid(gx, gy)
        site._walk_grid = (lo, _walk_sd_exact(site, X.ravel(), Y.ravel()).reshape(X.shape))
    lo, G = site._walk_grid
    fx, fy = (xy[:, 0] - lo[0]) / 0.1, (xy[:, 1] - lo[1]) / 0.1
    j, i = np.clip(np.floor(fx).astype(int), 0, G.shape[1] - 2), np.clip(np.floor(fy).astype(int), 0, G.shape[0] - 2)
    u, v = np.clip(fx - j, 0, 1), np.clip(fy - i, 0, 1)
    return G[i, j] * (1 - u) * (1 - v) + G[i, j + 1] * u * (1 - v) + G[i + 1, j] * (1 - u) * v + G[i + 1, j + 1] * u * v


def _path_xy(site, name, s0, s1):
    hp = site.paths[name]
    n = max(int(abs(s1 - s0) / ROUTE_STEP), 2) + 1
    ss = np.linspace(s0, s1, n)
    ss = np.clip(ss, 0.0, float(hp["s"][-1]))
    return np.stack([np.interp(ss, hp["s"], hp["points"][:, 0]), np.interp(ss, hp["s"], hp["points"][:, 1])], -1)


def _in_triangles(V, T, q):
    """For each point of q, whether it lies in any of the triangles."""
    A, B, C = V[T[:, 0], :2], V[T[:, 1], :2], V[T[:, 2], :2]
    out = np.zeros(len(q), bool)
    for k0 in range(0, len(q), 256):
        Q = q[k0:k0 + 256, None, :]
        d1 = (Q[..., 0] - B[:, 0]) * (A[:, 1] - B[:, 1]) - (A[:, 0] - B[:, 0]) * (Q[..., 1] - B[:, 1])
        d2 = (Q[..., 0] - C[:, 0]) * (B[:, 1] - C[:, 1]) - (B[:, 0] - C[:, 0]) * (Q[..., 1] - C[:, 1])
        d3 = (Q[..., 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (Q[..., 1] - A[:, 1])
        neg = (d1 < 0) | (d2 < 0) | (d3 < 0)
        pos = (d1 > 0) | (d2 > 0) | (d3 > 0)
        out[k0:k0 + 256] = (~(neg & pos)).any(1)
    return out


def on_paving(site, q):
    """Whether each point is on the plot's pavement or the promenade (not the road)."""
    q = np.asarray(q, float)
    pl = site.plot
    V = np.asarray(pl["pavement"]["vertices"], float)
    T = np.asarray(pl["pavement"]["triangles"], int)
    po = np.asarray(pl["promenade"]["outline"], float)
    return _in_triangles(V, T, q) | land.inside_polygon(q[:, 0], q[:, 1], po)


def outside_line(site, k0, k1):
    """A line along the paving outside the park edge from edge point k0 to k1 (the short way given by the sign of
    k1 - k0): along the middle of the pavement, PROMENADE_OFF out along the promenade."""
    B = site.boundary
    n = len(B)
    step = 1 if k1 >= k0 else -1
    idx = np.arange(k0, k1 + step, step) % n
    tang = B[(np.arange(n) + 1) % n] - B[np.arange(n) - 1]
    tang /= np.linalg.norm(tang, axis=1)[:, None]
    out_n = np.stack([tang[:, 1], -tang[:, 0]], -1)  # the ring runs anticlockwise: outward is to the right
    probe = B[n // 2] + out_n[n // 2] * 1.0
    if land.inside_polygon(probe[0:1], probe[1:2], B)[0]:
        out_n = -out_n
    prom = list(site.EDGE_KINDS).index("promenade")
    offs = []
    for k in idx:
        if site.edge_kind[k] == prom:
            offs.append(PROMENADE_OFF)
            continue
        steps = np.arange(0.2, 6.0, 0.1)
        q = B[k] + out_n[k] * steps[:, None]
        ok = on_paving(site, q)
        w = steps[np.argmin(ok)] if not ok.all() else steps[-1]
        offs.append(float(np.clip(w / 2, 0.6, 2.4)))
    offs = np.convolve(np.pad(np.asarray(offs), 6, mode="edge"), np.ones(13) / 13, mode="valid")
    return B[idx] + out_n[idx] * offs[:, None]


TURN_SIDE = 0.15  # through a joint's turn a walker keeps only this far right: two meeting there still pass right
HAIRPIN_SIDE = 0.2  # round a hairpin a little right of its middle, so two people rounding it opposite ways keep right


def _cum(P):
    return np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])


def _resample_open(P, step=ROUTE_STEP):
    c = _cum(P)
    s = np.linspace(0.0, c[-1], max(int(round(c[-1] / step)), 2) + 1)
    return np.stack([np.interp(s, c, P[:, 0]), np.interp(s, c, P[:, 1])], -1)


def _trimmed(xy, a, b):
    c = _cum(xy)
    keep = (c >= a) & (c <= c[-1] - b)
    seg = xy[keep]
    return seg if len(seg) >= 2 else xy[[len(xy) // 2 - 1, len(xy) // 2]]


def turn_radii(P, closed=False, over=0.75):
    """The radius each point turns at: the change of heading across `over` metres either side over the length between
    (by turning angle, so that a cusp or a reversal reads as tight, not as straight)."""
    P = _resample_open(np.vstack([P, P[:1]]) if closed else np.asarray(P, float))
    if closed:
        P = P[:-1]
    n = len(P)
    k = max(1, int(round(over / ROUTE_STEP)))
    idx = np.arange(n)
    if closed:
        a, b, c = P[(idx - k) % n], P, P[(idx + k) % n]
    else:
        a, b, c = P[np.clip(idx - k, 0, n - 1)], P, P[np.clip(idx + k, 0, n - 1)]
    u, v = b - a, c - b
    lu, lv = np.linalg.norm(u, axis=1), np.linalg.norm(v, axis=1)
    ang = np.abs(np.arctan2(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0], (u * v).sum(1)))
    r = np.where((lu > 1e-6) & (lv > 1e-6) & (ang > 1e-6), (lu + lv) / 2 / np.maximum(ang, 1e-9), 99.0)
    return r if closed else r[k:-k] if n > 2 * k + 1 else r


def turn_radius(P, closed=False):
    r = turn_radii(P, closed)
    return float(r.min()) if len(r) else 0.0


def _bridge(A, B, h):
    """A cubic from the end of A to the start of B along their tangents, handles h metres long."""
    a, b = A[-1], B[0]
    ta = _unit(A[-1] - A[-3]) if len(A) > 2 else _unit(A[-1] - A[0])
    tb = _unit(B[2] - B[0]) if len(B) > 2 else _unit(B[-1] - B[0])
    u = np.linspace(0.0, 1.0, 60)[:, None]
    c1, c2 = a + ta * h, b - tb * h
    C = (1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * c1 + 3 * (1 - u) * u ** 2 * c2 + u ** 3 * b
    return _resample_open(C)


def _offset_open(P, o):
    t = np.gradient(P, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
    nl = np.stack([-t[:, 1], t[:, 0]], -1)
    return P - nl * np.asarray(o, float).reshape(-1, 1)


def _solve_joint(site, A, ka, B, kb, sides):
    """The joint from leg A into leg B: how much to cut off each and how long the cubic's handles are, so that the
    turn stays where a walker may be (each side given) and is as wide as it can be."""
    best = None
    for ta in np.arange(0.0, 10.01, 1.0):
        Aa = _trimmed(A, 0.0, ta)
        for tb in np.arange(0.0, 10.01, 1.0):
            Bb = _trimmed(B, tb, 0.0)
            for h in (0.6, 1.0, 1.5, 2.2, 3.0, 4.0):
                C = _bridge(Aa, Bb, h)
                W = np.vstack([Aa[-6:], C[1:-1], Bb[:6]])
                kind = np.array([ka] * 6 + ["turn"] * (len(C) - 2) + [kb] * 6)
                kk = np.where(kind == "out", "out", "in")
                bad = sum(int((~route_ok(site, _offset_open(W, sd * TURN_SIDE + 0.1 * np.sign(sd)), kk)).sum()) for sd in sides) +                     int((~route_ok(site, W, kk)).sum())
                rmin = turn_radius(W)
                score = (bad, -round(min(rmin, 3.0), 2), float(_cum(C)[-1]))  # wider than 3 m is wide enough: then the shortest
                if best is None or score < best[0]:
                    best = (score, ta, tb, h)
    return best


def _assemble(site, legs, sides=(1.0,)):
    """A closed centreline from legs (each (xy array, kind)), every joint a solved cubic; returns the centreline every
    ROUTE_STEP, each point's kind ("in", "out", or "turn") and the joints' tightest radii."""
    m = len(legs)
    cut = [[0.0, 0.0] for _ in range(m)]
    hs, notes = [], []
    for i in range(m):
        A, ka = legs[i]
        B, kb = legs[(i + 1) % m]
        (bad, negr, _), ta, tb, h = _solve_joint(site, A, ka, B, kb, sides)
        cut[i][1], cut[(i + 1) % m][0] = ta, tb
        hs.append(h)
        notes.append({"bad": bad, "radius_m": -negr})
    pts, kinds = [], []
    segs = [_trimmed(xy, cut[i][0], cut[i][1]) for i, (xy, _) in enumerate(legs)]
    for i in range(m):
        pts.append(segs[i])
        kinds += [legs[i][1]] * len(segs[i])
        A_, B_ = segs[i], segs[(i + 1) % m]
        C = _bridge(A_, B_, hs[i])[1:-1]
        pts.append(C)
        ta_, tb_ = _unit(A_[-1] - A_[-3]), _unit(B_[2] - B_[0])
        hairpin = float(np.dot(ta_, tb_)) < -0.5  # turning back by more than 120 degrees: round it down the middle
        kinds += ["hairpin" if hairpin else "turn"] * len(C)
    P = np.vstack(pts + [pts[0][:1]])
    K = np.asarray(kinds + kinds[:1])
    c = _cum(P)
    sres = np.arange(0.0, c[-1] - 1e-9, ROUTE_STEP)
    Q = np.stack([np.interp(sres, c, P[:, 0]), np.interp(sres, c, P[:, 1])], -1)
    kind = K[np.clip(np.searchsorted(c, sres, side="right") - 1, 0, len(K) - 1)]
    return Q, kind, notes


def _frame(Q):
    t = np.roll(Q, -1, axis=0) - np.roll(Q, 1, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
    return t, np.stack([-t[:, 1], t[:, 0]], -1)


def _side_offsets(site, Q, kind, side):
    """How far right of the centreline (metres) the walker keeps at each point: KEEP_RIGHT on a path (less where the
    path is narrow), TURN_SIDE through a joint's turn, none outside (the outside line is already where to walk)."""
    if not hasattr(site, "_path_widths"):
        site._path_widths = (np.vstack([p["points"] for p in site.paths.values()]), np.concatenate([p["width"] for p in site.paths.values()]) / 2)
    PP, WW = site._path_widths
    hw = np.full(len(Q), 0.65)
    for k0 in range(0, len(Q), 400):
        D = np.hypot(Q[k0:k0 + 400, 0, None] - PP[None, :, 0], Q[k0:k0 + 400, 1, None] - PP[None, :, 1])
        near = D < 0.6
        hw[k0:k0 + 400] = np.where(near.any(1), np.where(near, WW[None, :], 9.0).min(1), 0.65)
    if not hasattr(site, "_path_boards"):
        site._path_boards = np.concatenate([p["boardwalk"] for p in site.paths.values()])
    bw = np.zeros(len(Q))
    for k0 in range(0, len(Q), 400):
        D = np.hypot(Q[k0:k0 + 400, 0, None] - PP[None, :, 0], Q[k0:k0 + 400, 1, None] - PP[None, :, 1])
        bw[k0:k0 + 400] = site._path_boards[np.argmin(D, axis=1)]
    # on the boards both feet (0.11 m either side of the line) stay BOARD_IN inside the boardwalk's edges
    hw = np.where(bw >= land.BOARD_FROM, np.minimum(hw, hw - (BOARD_IN + 0.11 - EDGE_MARGIN - 0.2)), hw)
    o = np.where(kind == "in", np.minimum(KEEP_RIGHT, hw - EDGE_MARGIN - 0.2), np.where(kind == "turn", TURN_SIDE, np.where(kind == "hairpin", HAIRPIN_SIDE, 0.0))) * side
    if getattr(site, "gates", None):  # through a gate's mouth, down its middle
        g = np.array([gg["centre"] for gg in site.gates.values()])
        dg = np.min(np.hypot(Q[:, 0, None] - g[None, :, 0], Q[:, 1, None] - g[None, :, 1]), axis=1)
        o = o * np.clip((dg - 1.0) / 1.5, 0.5, 1.0)  # half as far right: two meeting in the gate still pass right
    k = 6
    return np.convolve(np.pad(o, k, mode="wrap"), np.ones(2 * k + 1) / (2 * k + 1), mode="valid")


def _route_xy(site, Q, kind, side):
    t, nl = _frame(Q)
    o = _side_offsets(site, Q, kind, side)
    return Q - nl * o[:, None]  # right of travel is -left


def _gates_near(site, X, r=1.8):
    """Whether each point is in a gate's mouth: within its clear width (less a shoulder) across, 1.5 m along."""
    if not getattr(site, "gates", None):
        return np.zeros(len(X), bool)
    X = np.asarray(X, float)
    m = np.zeros(len(X), bool)
    for g in site.gates.values():
        v = X - g["centre"]
        along = v @ g["out"]
        across = v @ np.array([-g["out"][1], g["out"][0]])
        m |= (np.abs(along) <= 1.5) & (np.abs(across) <= g.get("clear_m", 2.4) / 2 - 0.3)
    return m


def route_ok(site, X, kind):
    """Per point: is the walker's line where it may be (on gravel or boardwalk EDGE_MARGIN in from its edge inside,
    on paving outside; anything in a gate's mouth)."""
    X = np.asarray(X, float)
    kind = np.asarray(kind)
    ok = np.ones(len(X), bool)
    inside = site.garden_edge(X[:, 0], X[:, 1]) >= 0.0 if getattr(site, "plot", None) else np.ones(len(X), bool)
    if inside.any():
        ok[inside] = walk_sd(site, X[inside]) <= -EDGE_MARGIN
    if (~inside).any():
        ok[~inside] = on_paving(site, X[~inside]) & (site.garden_edge(X[~inside, 0], X[~inside, 1]) < -0.3)
        L = site.plot["lines"]
        for ln in (L["wall_27m_west"], L["building_10m_footprint"]):  # and a shoulder's width off a building's wall
            d, _, _ = land.to_polyline(X[~inside, 0], X[~inside, 1], np.asarray(ln, float))
            ok[~inside] &= ~(np.isfinite(d) & (d < WALL_CLEAR))
    return ok | _gates_near(site, X)


def routes(site):
    """The walkers' closed routes, each a centreline (plan x, y every ROUTE_STEP) and how to walk it: the loop round the
    Bower that the west and east channels make (walked both ways), the west circuit (in at the west gate, out at the
    north, round the block outside) and the east circuit (in at the east gate, out at the north, back down the wall's
    pavement). Kept off the stem and the centre path except where the loop turns across the stem at the parting."""
    J = {(j["channel"], j["with"], j["at"]): np.asarray(j["tip"], float) for j in site.joins}
    sN = lambda name, key: site._s_near(name, J[key])  # noqa: E731
    out = {}
    w0, wN = sN("west", ("west", "centre", "start")), sN("west", ("west", "north", "end"))
    e0, eN = sN("east", ("east", "centre", "start")), sN("east", ("east", "north", "end"))
    legs = [(_path_xy(site, "west", w0 - 2.0, wN + 4.0), "in"), (_path_xy(site, "east", eN + 4.0, e0 - 2.0), "in")]
    Q, kind, notes = _assemble(site, legs, sides=(1.0, -1.0))
    out["loop"] = {"centre": Q, "kind": kind, "joints": notes,
                   "legs": "west channel north, round through the confluence, east channel south, round across the stem at the parting"}
    if getattr(site, "plot", None) and "west_gate" in site.paths and "east_gate" in site.paths:
        B = site.boundary
        gi = {g: int(np.argmin(np.hypot(*(B - site.gates[g]["centre"]).T))) for g in site.gates}
        n = len(B)

        def through(gate, inward):
            g = site.gates[gate]
            pts = [g["centre"] + g["out"] * 2.0, g["centre"], g["centre"] - g["out"] * 0.8]
            return np.asarray(pts if inward else pts[::-1], float)

        gn = site.gates["north"]
        # the west circuit: in at the west gate, along the spur, round onto the west channel north, out at the north gate,
        # west along the promenade, down past the 10 m building and along the south-west pavement back to the west gate
        g = site.gates["west"]
        sp = site.paths["west_gate"]
        s_head = site._s_near("west", sp["points"][0])
        spur_in = _resample_open(np.vstack([g["centre"] + g["out"] * 2.0, _path_xy(site, "west_gate", float(sp["s"][-1]), 0.0)]))
        west_n = _resample_open(np.vstack([_path_xy(site, "west", s_head - 1.0, float(site.paths["west"]["s"][-1])), gn["centre"], gn["centre"] + gn["out"] * 2.0]))
        k0, k1 = gi["north"], gi["west"]
        outside = _resample_open(outside_line(site, k0, k1 if k1 > k0 else k1 + n))
        legs = [(spur_in, "in"), (west_n, "in"), (outside, "out")]
        Q, kind, notes = _assemble(site, legs)
        out["west_circuit"] = {"centre": Q, "kind": kind, "joints": notes,
                               "legs": "in at the west gate, along the spur, round onto the west channel north, out at the north gate, west along the promenade, "
                                       "past the 10 m building and back along the south-west pavement"}
        # the east circuit: in at the east gate, along the spur and with it down the east channel, round across the stem at
        # the parting (as the loop does), up the west channel, out at the north gate, east along the promenade and back down
        # the pavement under the 27 m building's wall. (Turning north off the spur would mean turning back on the spot.)
        g = site.gates["east"]
        sp = site.paths["east_gate"]
        s_head = site._s_near("east", sp["points"][0])
        # off the spur where it has drawn 1.2 m clear of the channel, and across onto the channel's far half in a joint of
        # its own: following the spur to where the two run together would put this walker in the face of anyone coming up
        s_off = float(np.interp(1.2, np.hypot(*(sp["points"] - site.paths["east"]["points"][np.argmin(
            np.hypot(site.paths["east"]["points"][None, :, 0] - sp["points"][:, None, 0], site.paths["east"]["points"][None, :, 1] - sp["points"][:, None, 1]), axis=1)]).T), sp["s"]))
        spur_in = _resample_open(np.vstack([g["centre"] + g["out"] * 2.0, _path_xy(site, "east_gate", float(sp["s"][-1]), s_off)]))
        east_s = _path_xy(site, "east", site._s_near("east", _path_xy(site, "east_gate", s_off, s_off)[0]), e0 - 2.0)
        west_n = _resample_open(np.vstack([_path_xy(site, "west", w0 - 2.0, float(site.paths["west"]["s"][-1])), gn["centre"], gn["centre"] + gn["out"] * 2.0]))
        k0, k1 = gi["north"], gi["east"]
        outside = _resample_open(outside_line(site, k0, k1 if k1 < k0 else k1 - n))
        legs = [(spur_in, "in"), (east_s, "in"), (west_n, "in"), (outside, "out")]
        Q, kind, notes = _assemble(site, legs, sides=(1.0, -1.0))  # the parting turned as the loop turns it, so whoever meets there keeps right
        out["east_circuit"] = {"centre": Q, "kind": kind, "joints": notes,
                               "legs": "in at the east gate, along the spur into the east channel south, round across the stem at the parting, up the west channel, "
                                       "out at the north gate, east along the promenade and back down the pavement under the 27 m wall"}
    return out


def route_set(site):
    """routes(site), made once per site."""
    if not hasattr(site, "_routes"):
        site._routes = routes(site)
    return site._routes


def route_z(site, X, kind):
    """The surface each route point stands on, from the site (paths' levels, the boardwalk tops, the pavement): a first
    value; in Blender it is replaced by what a ray down actually finds."""
    z = np.zeros(len(X))
    for i, (q, k) in enumerate(zip(X, kind)):
        if k == "out" and getattr(site, "plot", None) and site.garden_edge(q[0:1], q[1:2])[0] < 0:
            z[i] = _pave_z(site, q)
            continue
        best = None
        for name, p in site.paths.items():
            d = np.hypot(*(p["points"] - q).T)
            j = int(np.argmin(d))
            if best is None or d[j] < best[0]:
                best = (d[j], p["level"][j] + (0.0 if p["boardwalk"][j] > 0.5 else 0.014))
        z[i] = best[1] if best and best[0] < 1.2 else float(site.h1(*q))
    return z


def _push_in(site, X, kind, rounds=16, step=0.04):
    """Points of a walker's line that stray (off the gravel's width less EDGE_MARGIN inside, off the paving or onto the
    edging outside) moved a little at a time back onto where they may be, then the line eased."""
    X = X.copy()
    for _ in range(rounds):
        ok = route_ok(site, X, kind)
        if ok.all():
            break
        bad = np.where(~ok)[0]
        for k in bad:
            q = X[k]
            outside = kind[k] == "out" or (kind[k] == "turn" and getattr(site, "plot", None) is not None and float(site.garden_edge(q[0:1], q[1:2])[0]) < 0.2)
            e = 0.05
            if outside:
                f = lambda v: float(site.garden_edge(np.array([v[0]]), np.array([v[1]]))[0])  # noqa: E731
            else:
                f = lambda v: float(walk_sd(site, np.array(v)[None, :])[0])  # noqa: E731
            g = np.array([f(q + [e, 0]) - f(q - [e, 0]), f(q + [0, e]) - f(q - [0, e])]) / (2 * e)
            X[k] = q - _unit(g) * step
        if _ % 3 == 2:  # now and then eased, so that a pushed point does not leave a kink
            near = np.convolve(np.pad((~ok).astype(float), 4, mode="wrap"), np.ones(9), mode="valid") > 0
            X = _smooth_closed(X, 0.3, near * 0.5)
    return X


def _smooth_closed(P, sigma_m, weight):
    n = len(P)
    k = max(1, int(3 * sigma_m / ROUTE_STEP))
    w = np.exp(-0.5 * (np.arange(-k, k + 1) * ROUTE_STEP / max(sigma_m, 1e-6)) ** 2)
    w /= w.sum()
    S = np.zeros_like(P)
    for j, wj in zip(range(-k, k + 1), w):
        S += wj * np.roll(P, -j, axis=0)
    return P + (S - P) * np.asarray(weight)[:, None]


def walk_route(site, centre, kind, side=1.0, start_frac=0.0):
    """One walker's way round a route: the closed line it walks (right of the centre by its side), every ROUTE_STEP."""
    X = _push_in(site, _route_xy(site, centre, kind, side), kind)
    if side < 0:  # the other way round
        X, kind = X[::-1].copy(), kind[::-1].copy()
    k = int(start_frac * len(X)) % len(X)
    return np.roll(X, -k, axis=0), np.roll(kind, -k)


def _seat_sample(site, el, s_at):
    sv = np.asarray(el["spec"]["s"])
    z = np.asarray(el["spec"]["z"])
    ok = np.where(z > min(land.SEAT_H, float(z.max())) - 0.01)[0]
    return int(ok[np.argmin(np.abs(sv[ok] - s_at))]) if len(ok) else int(np.argmin(np.abs(sv - s_at)))


def _seat_xy(site, name, i):
    import timber
    q, fwd = timber.seat_point(site.timber[name], i, 0.5)
    return np.asarray(q[:2], float), np.asarray(fwd, float)


def _far(walk, p):
    return float(np.min(np.hypot(*(walk - np.asarray(p)[:2]).T)))


def _path_point(site, name, frac=None, s=None, side=0.0):
    hp = site.paths[name]
    s = float(hp["s"][-1]) * frac if s is None else s
    p, d, nl, hw, lev = site.path_frame(name, s)
    j = int(np.clip(np.searchsorted(hp["s"], s), 0, len(hp["s"]) - 1))
    z = lev + (0.0 if hp["boardwalk"][j] > 0.5 else 0.014)
    return p + nl * side, d, nl, z, s


def _clear_s(site, name, walk, frac, need=CLEAR_M + 0.6, step=0.5):
    """The point along a path nearest `frac` of its length that stands clear of the camera's walk."""
    L = float(site.paths[name]["s"][-1])
    for k in range(int(L / step)):
        for sgn in (1, -1):
            s = float(np.clip(L * frac + sgn * k * step, 0.5, L - 0.5))
            if _far(walk, site.path_frame(name, s)[0]) >= need:
                return s
    return L * frac


def _away(walk, c, p, facing_deg, spread=50.0):
    """Turn a facing by up to `spread` degrees toward whichever side is further from the camera's line of sight."""
    best, score = facing_deg, -1.0
    for dd in np.linspace(-spread, spread, 21):
        a = _min_angle(walk, c, p, facing_deg + dd)
        if a > score + 1.0:
            best, score = facing_deg + dd, a
    return best % 360.0


def _min_angle(walk, c, p, facing_deg):
    """The smallest angle, over the camera's walk where p is within SEEN_M and in view, between the facing and the line
    from p to the camera (180 when it is never in view)."""
    f = _vec(facing_deg)
    worst = 180.0
    for k, q in enumerate(walk):
        v = np.asarray(p)[:2] - q
        d = float(np.linalg.norm(v))
        if d > SEEN_M or d < 1e-6:
            continue
        look = _unit(np.asarray(c) - q) if k else _unit(np.asarray(c) - q)
        if math.degrees(math.acos(np.clip(np.dot(look, v / d), -1, 1))) > VIEW_HALF_DEG:
            continue
        worst = min(worst, math.degrees(math.acos(np.clip(np.dot(f, -v / d), -1, 1))))
    return worst


def cast(site):
    """The cast (see _cast), made once per site and handed out as a copy."""
    import copy
    if not hasattr(site, "_cast"):
        site._cast = _cast(site)
    return copy.deepcopy(site._cast)


def _cast(site):
    """One record per person: name, role, avatar, pose, place, plan position, how its height is found, facing (degrees
    anticlockwise from +x, the way the body faces), what they do, and the seat or path they use."""
    walk = camera_walk(site)
    c = site.c
    tb = site.timber
    out = []

    def add(role, pose, xy, facing, does, where, z=None, seat=None, sample=None, path=None, extra=None):
        rec = {"name": f"person_{role}", "role": role, "avatar": AVATARS[role], "child": role in CHILDREN, "pose": pose,
               "xy": [round(float(xy[0]), 3), round(float(xy[1]), 3)], "z": None if z is None else round(float(z), 3),
               "facing_deg": round(float(facing) % 360.0, 1), "does": does, "where": where}
        if seat is not None:
            rec["seat"], rec["sample"] = seat, int(sample)
        if path is not None:
            rec["path"] = path
        if extra:
            rec.update(extra)
        out.append(rec)

    # the tongue: sitting on its edge to one side of the tip, legs out over the water (feet clear of it), turned out and
    # away from the deck, so that the website's opening frame sees her back; as far out as keeps her ~3 m off the walk
    tg = tb["tongue"]
    base_p, nn0, hi0 = site.deck_frame(site.s_swell)[:3]
    ax = _unit(tg["tip"] - (base_p + nn0 * hi0))
    side = np.array([ax[1], -ax[0]])
    root = tg["tip"] - ax * 2.2
    halfw = lambda x: 1.25 * (1 - min(x / 2.2, 1.0)) ** 0.75 * (1 - 0.25 * min(x / 2.2, 1.0))  # timber.tongue's leaf  # noqa: E731

    def tongue_seat(sgn):
        x = 1.7
        for x in np.arange(1.55, 2.0, 0.05):
            q = root + ax * x + side * sgn * max(halfw(x) - 0.14, 0.0)
            if _far(walk, q) >= TONGUE_CLEAR_M:
                break
        q = root + ax * x + side * sgn * max(halfw(x) - 0.14, 0.0)
        dh = (halfw(x + 0.02) - halfw(x - 0.02)) / 0.04
        n_out = _unit(ax * (-dh) + side * sgn)  # the leaf edge's outward normal
        face = _unit(n_out + ax * 0.45)
        return x, q, face, _min_angle(walk, c, q, _deg(face))
    x, q, face, _ = max((tongue_seat(1.0), tongue_seat(-1.0)), key=lambda r: r[3])  # the side the walking camera sees her back from
    zq = tg["level"] - float(land.two_arc(np.array([x - 0.4]), 1.8, 0.25)[0])
    add("tongue", "sit_edge", q, _deg(face), "sits on one side of the tongue's tip, legs out over the water, feet just clear of it, looking out across the pool",
        "tongue", z=zq, extra={"ledge": True, "feet_above_m": round(land.WL + 0.05, 3)})

    # the deck's bench: a reader and a leaner a body's width apart, where along the bench (and how far turned on it, up
    # to 35 degrees) the camera walking the deck sees them least from the front
    wv = tb["deck_wave"]
    sv = np.asarray(wv["spec"]["s"])
    cands = [i for i in range(len(sv)) if np.asarray(wv["spec"]["z"])[i] > land.SEAT_H - 0.01]
    best = None
    for i1 in cands[::2]:
        i2 = min(cands, key=lambda i: abs((sv[i] - sv[i1]) - 0.8))
        if abs(sv[i2] - sv[i1] - 0.8) > 0.12:
            continue
        pair = []
        for i in (i1, i2):
            xy, fwd = _seat_xy(site, "deck_wave", i)
            turn = max(np.linspace(-35, 35, 15), key=lambda t: (_min_angle(walk, c, xy, _deg(fwd) + t), -abs(t)))
            pair.append((i, xy, _deg(fwd) + turn, _min_angle(walk, c, xy, _deg(fwd) + turn), _far(walk, xy)))
        score = (min(min(r[3] for r in pair), AWAY_DEG), min(min(r[4] for r in pair), CLEAR_M), min(r[3] for r in pair))
        if best is None or score > best[0]:
            best = (score, pair)
    (ra, rb) = best[1]
    for role, r, pose, does in (("reader", ra, "sit_read", "reads on the deck's bench, half turned along it, head down, a book in both hands"),
                                ("leaner", rb, "sit_lean_back", "leans back on the deck's bench, one hand resting on the bench beside her, looking over the pool")):
        add(role, pose, r[1], r[2], does, "deck bench", seat="deck_wave", sample=r[0], extra={"with": ["leaner" if role == "reader" else "reader"]})

    # the stepping stones: a child standing on a stone over the water, both feet on it, about to step to the next; an adult
    # on the deck's edge watching, and a smaller child crouched beside the adult looking into the water
    st = site.stones
    wet = [j for j, (p, size, _) in enumerate(st) if site.h1(*p) < land.WL - 0.02]
    j = wet[min(len(wet) - 1, max(1, (2 * len(wet)) // 3))] if wet else len(st) // 4
    p0, p1 = np.asarray(st[j][0]), np.asarray(st[min(j + 1, len(st) - 1)][0])
    dstep = _unit(p1 - p0)
    add("stone_child", "stand_child", p0, _deg(dstep), "stands on a stepping stone over the pool, both feet on it, about to step to the next",
        "stepping stones", z=site.h1(*p0) + 0.04, extra={"stone": j})
    s_first = float(site.walk_s[int(np.argmin(np.hypot(*(site.walk - np.asarray(st[0][0])).T)))])
    best = None
    for s in np.arange(0.4, float(site.walk_s[-1]) - 0.4, 0.2):
        p, nn, hi, ho, z = site.deck_frame(s)
        e = p + nn * (hi - 0.45)
        if _far(walk, e) >= CLEAR_M + 0.3:
            score = abs(s - s_first)
            if best is None or score < best[0]:
                best = (score, e, z, nn, s)
    if best is not None:
        _, e, z, nn, s_w = best
        look = _deg(np.asarray(st[j][0]) - e)
        fw = _away(walk, c, e, look, 25.0)
        add("watcher", "stand_watch", e, fw, "stands at the deck's edge where the stepping stones leave it, watching the child cross",
            "deck edge by the stepping stones", z=z, extra={"with": ["crouch_child"], "watches": ["stone_child"]})
        # the crouching child: beside the watcher on the deck's edge, on the side the watcher is turned to
        best2 = None
        for s in np.arange(s_w - 1.6, s_w + 1.61, 0.1):
            if not 0.3 < s < float(site.walk_s[-1]) - 0.3:
                continue
            p, nn2, hi, ho, z2 = site.deck_frame(s)
            q2 = p + nn2 * (hi - 0.32)
            dd = float(np.hypot(*(q2 - e)))
            if not 0.6 <= dd <= 0.9 or _far(walk, q2) < CLEAR_M:
                continue
            ang = abs((_deg(q2 - e) - fw + 180) % 360 - 180)
            if best2 is None or ang < best2[0]:
                best2 = (ang, q2, z2, nn2)
        if best2 is not None:
            _, q2, z2, nn2 = best2
            add("crouch_child", "crouch", q2, _away(walk, c, q2, _deg(nn2), 35.0), "crouches at the deck's edge beside the watcher, looking down into the water at the fish and the lilies",
                "pool edge by the deck", z=z2, extra={"with": ["watcher"]})

    # the sun eddy: a pair turned toward each other talking, and one lounging in the sun further round
    el = tb["eddy"]
    L = float(np.asarray(el["spec"]["s"])[-1])
    ia = _seat_sample(site, el, 0.30 * L)
    ib = _seat_sample(site, el, 0.30 * L + 0.8)
    for role, i, pose, turn, does in (("talk_a", ia, "sit_talk", 1, "sits in the sun eddy, turned toward the person beside them, talking"),
                                      ("talk_b", ib, "sit_listen", -1, "sits in the sun eddy, turned toward the person beside them, listening")):
        xy, fwd = _seat_xy(site, "eddy", i)
        other = _seat_xy(site, "eddy", ib if role == "talk_a" else ia)[0]
        add(role, pose, xy, _deg(fwd), does, "sun eddy", seat="eddy", sample=i, extra={"turn_to": [round(float(other[0]), 3), round(float(other[1]), 3)],
                                                                                      "with": ["talk_b" if role == "talk_a" else "talk_a"]})
    il = _seat_sample(site, el, 0.62 * L)
    xy, fwd = _seat_xy(site, "eddy", il)
    add("lounger", "sit_lounge", xy, _deg(fwd), "lounges in the sun eddy, legs out, leaning back with the sun on their face", "sun eddy", seat="eddy", sample=il)

    # the serpentine: three, spaced unevenly over its two bays, one with a small child standing beside them
    el = tb["serpentine"]
    L = float(np.asarray(el["spec"]["s"])[-1])
    for role, frac, pose, does in (("serp_a", 0.17, "sit_relaxed", "sits on the serpentine's west bay, facing the Bower"),
                                   ("serp_b", 0.33, "sit_neutral", "sits on the serpentine's west bay, a little apart, looking across the gathering stream"),
                                   ("serp_c", 0.76, "sit_relaxed_f", "sits on the serpentine's east bay, a small child standing beside them")):
        i = _seat_sample(site, el, frac * L)
        xy, fwd = _seat_xy(site, "serpentine", i)
        add(role, pose, xy, _deg(fwd), does, "serpentine", seat="serpentine", sample=i, extra={"with": ["serp_child"]} if role == "serp_c" else None)
        if role == "serp_c":
            sw = np.asarray(el["spec"]["s"])
            k2 = int(np.clip(i + max(1, int(0.3 / max(float(sw[1] - sw[0]), 1e-3))), 0, len(sw) - 1))
            q2, f2 = _seat_xy(site, "serpentine", k2)
            # in front of the seat, on the gravel the seat faces, not behind its back in the planting: of the two sides,
            # the one deeper in the walk, then far enough out to clear the sitter's knees
            cands = [q2 + f2 * sg * d for sg in (1.0, -1.0) for d in (0.5, 0.55, 0.6)]
            cq = min(cands, key=lambda q: (float(walk_sd(site, np.asarray([q]))[0]), -float(np.hypot(*(q - xy)))))
            add("serp_child", "stand_child", cq, _deg(xy - cq) + 25.0, "stands beside them on the gravel in front of the serpentine, leaning on their knee",
                "serpentine", z=site.h1(*cq) + 0.014, extra={"with": ["serp_c"]})

    # the hide: one sitting low under the arches watching the bog, one standing at the hood's mouth, one lying on the leaf
    hd = site.hide
    el = tb["hide"]
    L = float(np.asarray(el["spec"]["s"])[-1])
    i = _seat_sample(site, el, 0.62 * L)
    xy, fwd = _seat_xy(site, "hide", i)
    add("hide_sit", "sit_lean_forward", xy, _deg(fwd), "sits low in the hide under the arches, elbows on knees, watching the bog", "hide", seat="hide", sample=i)
    foot = np.asarray(hd["feet"][0])
    inward = _unit(np.asarray(hd["outline"]).mean(0) - foot)
    q = foot + inward * 1.5
    add("hide_stand", "stand_look_around", q, _deg(np.asarray(site.bog) - q), "stands at the hood's mouth, looking out over the bog", "hide",
        z=hd["level"])
    # (the figure lying on the leaf is left out: no take or turn of a standing figure lay down convincingly)

    # mid-stride on a path, on its right-hand side, pointing along it
    def walker(role, name, frac, foot, does, direction=None, s=None, keep=KEEP_RIGHT, extra=None):
        if s is None:
            s = _clear_s(site, name, walk, frac)
        p0, d, nl, hw, lev = site.path_frame(name, s)
        if direction is None:
            sgn = 1.0 if _min_angle(walk, c, p0, _deg(d)) >= _min_angle(walk, c, p0, _deg(-d)) else -1.0
        else:
            sgn = 1.0 if direction == "up" else -1.0
        side = -min(keep, hw - EDGE_MARGIN - 0.2) * sgn  # right of the way walked
        p, d, nl, z, s = _path_point(site, name, s=s, side=side)
        add(role, "walk_" + foot, p, _deg(d * sgn), does, f"the {name} path", z=z, path=name, extra=extra)
    walker("link", "link", 0.35, "left", "walks the link from the deck out to the east channel")

    # the walkers: each on a closed route, looping its walk on the web; their stills stand where the route starts
    R = route_set(site)
    taken = [np.asarray(r["xy"]) for r in out]

    def start_on(X, kind, prefer, need_people=1.5, extra_clear=0.0):
        """The point of a route nearest `prefer` (a fraction) that is clear of the camera's walk, not facing it, and clear
        of everyone placed so far."""
        n = len(X)
        t, _ = _frame(X)
        order = sorted(range(n), key=lambda k: min(abs(k / n - prefer), 1 - abs(k / n - prefer)))
        for k in order:
            q = X[k]
            if _far(walk, q) < CLEAR_M + 0.6 + extra_clear:
                continue
            if taken and min(float(np.hypot(*(q - tq))) for tq in taken) < need_people:
                continue
            if _min_angle(walk, c, q, _deg(t[k])) < AWAY_DEG:
                continue
            return k
        return int(prefer * n) % n

    def route_walker(role, rname, side, prefer, foot, does, behind=0.0, with_=None, k_fixed=None):
        r = R[rname]
        X, kind = walk_route(site, r["centre"], r["kind"], side)
        k = start_on(X, kind, prefer) if k_fixed is None else k_fixed
        k = (k - int(round(behind / ROUTE_STEP))) % len(X)
        X, kind = np.roll(X, -k, axis=0), np.roll(kind, -k)
        Z = route_z(site, X, kind)
        t, _ = _frame(X)
        L = float(np.hypot(*np.diff(np.vstack([X, X[:1]]), axis=0).T).sum())
        route = {"name": rname, "closed": True, "about": r["legs"], "step_m": ROUTE_STEP, "length_m": round(L, 2),
                 "direction": "as listed" if side > 0 else "the other way round from as listed",
                 "side": "right", "keeps_right_m": KEEP_RIGHT, "through_turns_m": TURN_SIDE, "starts_at": 0,
                 "polyline": [[round(float(x), 3), round(float(y), 3), round(float(z), 3)] for (x, y), z in zip(X, Z)],
                 "note": "a closed loop: the last point joins the first. x, y in plan, z the surface walked on; the walker starts at the "
                         "first point facing along the line, loops its walk in place and is carried along it at speed_mps"}
        add(role, "walk_" + foot, X[0], _deg(t[0]), does, f"the {rname.replace('_', ' ')}", z=Z[0], extra={"route": route, "with": with_} if with_ else {"route": route})
        taken.append(X[0])
        return k
    # three on the loop round the Bower, each alone: two the one way about half a loop apart, one the other way
    k1 = route_walker("loop_walker", "loop", 1.0, 0.35, "right", "walks the loop round the Bower: up the west channel, round through the confluence, down the east channel")
    X1, K1 = walk_route(site, R["loop"]["centre"], R["loop"]["kind"], 1.0)
    kb = start_on(X1, K1, ((k1 + len(X1) // 2) % len(X1)) / len(X1))  # about half a loop on, as clear of the camera as the first
    route_walker("loop_walker_b", "loop", 1.0, 0.0, "left", "walks the loop round the Bower the same way, about half a loop behind", k_fixed=kb)
    route_walker("loop_counter", "loop", -1.0, 0.62, "left", "walks the loop round the Bower the other way: up the east channel, round through the confluence, down the west channel")

    if not getattr(site, "plot", None):
        return out
    # the promenade's edge seat: two sitting side by side facing the promenade, their feet on its paving
    el = tb.get("edge_seat_promenade")
    if el is not None:
        sv = np.asarray(el["spec"]["s"])
        L = float(sv[-1])
        ia = _seat_sample(site, el, 0.42 * L)
        ib = _seat_sample(site, el, 0.42 * L + 0.85)
        for role, i, pose, does in (("edge_a", ia, "sit_relaxed", "sits on the stone edge's seat facing the promenade, watching people go by"),
                                    ("edge_b", ib, "sit_talk", "sits beside her on the edge seat, turned a little toward her, talking")):
            xy, fwd = _seat_xy(site, "edge_seat_promenade", i)
            prom_way = fwd if np.dot(fwd, np.asarray(el["spec"]["across"])[i]) < 0 else -fwd
            other = _seat_xy(site, "edge_seat_promenade", ib if role == "edge_a" else ia)[0]
            ex = {"faces": "promenade", "with": ["edge_b" if role == "edge_a" else "edge_a"]}
            if role == "edge_b":
                ex["turn_to"] = [round(float(other[0]), 3), round(float(other[1]), 3)]
            add(role, pose, xy, _deg(prom_way), does, "promenade edge seat", seat="edge_seat_promenade", sample=i, extra=ex)

    B = site.boundary
    n = len(B)
    tang = B[(np.arange(n) + 1) % n] - B[np.arange(n) - 1]
    tang /= np.linalg.norm(tang, axis=1)[:, None]
    gw = site.gates["west"]
    kw = int(np.argmin(np.hypot(*(B - gw["centre"]).T)))
    sw_kind = list(site.EDGE_KINDS).index("road_sw")
    outl = outside_line(site, kw + 40, kw - 4)  # the middle of the south-west pavement, from towards the main gate up to the west gate
    # the west gate: someone with a small child on the pavement a few steps short of the gate, about to turn in
    bol = np.asarray(site.plot["bollards"], float).reshape(-1, 2)
    for k in range(len(outl) - 1 - int(3.2 / 0.5), 2, -1):  # a few steps short of the gate, clear of the bollards
        q = outl[k]
        if not len(bol) or float(np.min(np.hypot(*(bol - q).T))) > 1.3:
            break
    t_al = _unit(outl[k + 1] - outl[k - 1])
    right = np.array([t_al[1], -t_al[0]])
    face = _deg(_unit(np.asarray(gw["centre"]) + np.asarray(gw["out"]) * 0.6 - q))
    fv = _vec(face)
    qa = q + np.array([fv[1], -fv[0]]) * 0.3  # the adult on the right, the child on their left, half a step ahead
    qc = qa + np.array([-fv[1], fv[0]]) * 0.6 + fv * 0.15
    add("gate_adult", "walk_left", qa, face, "walks up to the west gate with a small child, about to turn in", "south-west pavement by the west gate",
        z=_pave_z(site, qa), extra={"with": ["gate_child"]})
    add("gate_child", "walk_right", qc, face, "walks beside the adult to the west gate", "south-west pavement by the west gate",
        z=_pave_z(site, qc), extra={"with": ["gate_adult"]})
    # the south-west pavement: two passers-by going opposite ways, each keeping right, further down towards the main gate
    for role, kk, foot, sgn in (("pass_a", 14, "left", 1.0), ("pass_b", 30, "right", -1.0)):
        q = outl[kk]
        t_al = _unit(outl[kk + 1] - outl[kk - 1]) * sgn
        right = np.array([t_al[1], -t_al[0]])
        qq = q + right * 0.9
        add(role, "walk_" + foot, qq, _deg(t_al), "walks by on the pavement outside the park, keeping right", "south-west pavement", z=_pave_z(site, qq))
    # the crossing: one waiting on the pavement at the kerb beside it, to cross away from the park
    cr = site.plot["crossing"]
    K = np.asarray(cr["corners"], float)
    gm = np.asarray(site.gates["main"]["centre"], float)
    near = K[np.argsort(np.hypot(*(K - gm).T))[:2]]
    far = K[np.argsort(np.hypot(*(K - gm).T))[2:]]
    a = _unit(far.mean(0) - near.mean(0))
    kdir = np.array([-a[1], a[0]])
    sgn = 1.0 if np.dot(kdir, np.array([-1.0, 0.0])) > 0 else -1.0
    q = near.mean(0) - a * 0.7 + kdir * sgn * (cr["width_m"] / 2 + 1.6)
    add("crossing", "stand_watch", q, _deg(a), "waits on the pavement at the kerb by the crossing, looking across the road", "the crossing",
        z=_pave_z(site, q), extra={"looks_at": [round(float(v), 3) for v in far.mean(0)]})
    return out


def manners(site, people):
    """For each person: distance to the camera's walk, and the smallest angle between their facing and the line to the
    camera while they are within SEEN_M and in view (180 when never). Flags breaks of either rule."""
    walk = camera_walk(site)
    rows = []
    for p in people:
        d = _far(walk, p["xy"])
        a = _min_angle(walk, site.c, p["xy"], p["facing_deg"])
        rows.append({"name": p["name"], "clear_m": round(d, 2), "min_angle_deg": round(a, 1),
                     "ok": d >= CLEAR_M and a >= AWAY_DEG})
    return rows


if __name__ == "__main__":
    import sys

    import timber
    site = land.Site(land.load_design(land.design_arg(sys.argv)))
    site.timber = {e["name"]: e for e in timber.all_elements(site)}
    ppl = cast(site)
    for p, m in zip(ppl, manners(site, ppl)):
        print(f"{p['name']:22s} {p['avatar']:16s} {p['pose']:18s} {p['xy']} facing {p['facing_deg']:6.1f}  clear {m['clear_m']:5.2f}  angle {m['min_angle_deg']:5.1f}  {'ok' if m['ok'] else 'BREAKS'}")

"""The timber of the garden as strakes: long ribbons of constant section laid along the direction of travel.

Pure numpy, no Blender: every element (the deck, its tongue and bench wave, the boardwalk, the path edging, the eddy's
coil, the hide's leaf and hood, the serpentine bench) is a list of strakes, each a centre curve with, at every sample, the
direction its width lies in, its upward face normal and its width. `hollow.py` turns them into meshes and layout.json
lists them; `radii` measures how tightly each one bends, for the makeability notes.

Where a seat rises out of a floor it is the same strakes lifting: a cross-section (`section`) is laid across the edge
curve at each sample and the strakes keep their places along that section, so the seat is one flowing surface.
"""

import math

import numpy as np

import land
from land import smooth, bump

STRAKE_W, STRAKE_T, GAP = 0.090, 0.035, 0.008
PITCH = STRAKE_W + GAP
RIB_W, RIB_H = 0.045, 0.090
UP = np.array([0.0, 0.0, 1.0])


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def flat_strake(P2, z, width, up=UP):
    """A strake lying flat along plan points P2 at levels z."""
    P2 = np.asarray(P2, float)
    t = _unit(np.gradient(P2, axis=0))
    W = np.stack([-t[:, 1], t[:, 0], np.zeros(len(t))], -1)
    P = np.column_stack([P2, z])
    return {"P": P, "W": W, "N": np.tile(up, (len(P), 1)), "width": np.broadcast_to(np.asarray(width, float), (len(P),)).copy()}


def rib(P2, z_top, height=RIB_H, thick=RIB_W):
    """A rib on edge: width runs vertically down from z_top, its face normal horizontal."""
    P2 = np.asarray(P2, float)
    t = _unit(np.gradient(P2, axis=0))
    nrm = np.stack([-t[:, 1], t[:, 0], np.zeros(len(t))], -1)
    P = np.column_stack([P2, np.asarray(z_top) - height / 2])
    return {"P": P, "W": np.tile(UP, (len(P), 1)), "N": nrm, "width": np.full(len(P), height), "thick": thick}


def box(st, thick=STRAKE_T):
    """Vertices and quads of a strake as a solid ribbon."""
    P, W, N, w = st["P"], st["W"], st["N"], st["width"]
    thick = st.get("thick", thick)
    a = P + W * (w[:, None] / 2)
    b = P - W * (w[:, None] / 2)
    V = np.stack([a, b, b - N * thick, a - N * thick], 1).reshape(-1, 3)
    L = len(P)
    F = []
    for i in range(L - 1):
        o, q = 4 * i, 4 * (i + 1)
        F += [(o, o + 1, q + 1, q), (o + 1, o + 2, q + 2, q + 1), (o + 2, o + 3, q + 3, q + 2), (o + 3, o, q, q + 3)]
    F += [(0, 3, 2, 1), (4 * (L - 1), 4 * (L - 1) + 1, 4 * (L - 1) + 2, 4 * (L - 1) + 3)]
    return V, F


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


# --- the cross-section a seat rises through -------------------------------------------------------------------------

def _chaikin(P, n=3):
    for _ in range(n):
        Q = [P[0]]
        for a, b in zip(P[:-1], P[1:]):
            Q += [0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b]
        Q.append(P[-1])
        P = np.array(Q)
    return P


def _turtle(p, heading, moves, step=0.01):
    """Points along arcs and straights in the (v, z) plane: moves are ("arc", radius, turn in degrees, + turns toward +z
    when heading -v) or ("line", length)."""
    out = [np.array(p, float)]
    th = heading
    for m in moves:
        if m[0] == "line":
            k = max(int(m[1] / step), 1)
            for _ in range(k):
                out.append(out[-1] + m[1] / k * np.array([math.cos(th), math.sin(th)]))
        else:
            r, turn = m[1], math.radians(m[2])
            k = max(int(abs(turn) * r / step), 2)
            for _ in range(k):
                th -= turn / k
                out.append(out[-1] + abs(turn) * r / k * np.array([math.cos(th), math.sin(th)]))
    return np.array(out), th


def raw_section(lift, back, h=0.45, depth=0.5, back_h=0.85, hood=0.0, rear_lean_deg=12.0):
    """The seat's cross-section from its rear to its front and on along the floor, as (v, z) points: v measured inward
    from the line it rises from. Flat when lift is 0. With no back the rear rolls down to the floor; as `back` grows
    from 0 to 1 the rear rises instead, leaning back, and rolls over its top to come down again behind, so the strakes
    rise out of the ground behind the seat and over it. With `hood` the top curls forward overhead and ends there."""
    back_h = h * lift + (back_h - h) * lift  # a seat partly risen keeps its bends' radii: its heights shrink instead
    h = h * lift
    tilt = depth * math.tan(math.radians(5)) * lift
    r0 = 0.15
    fv = r0 + depth
    zr = h - tilt
    rf = rt = 0.12
    if h >= rf + rt:
        turn, drop = 90.0, h - rf - rt
    else:  # too low for two quarter turns: an S of the same radius, turned less
        turn, drop = math.degrees(math.acos(max(1 - h / (rf + rt), -1.0))), 0.0
    front, _ = _turtle((fv, h), 0.0, [("arc", rf, turn), ("line", drop), ("arc", rt, -turn), ("line", 0.3)])
    u = np.linspace(0, 1, 30)
    seat_pts = np.column_stack([r0 + depth * u, zr + tilt * u - 0.015 * lift * np.sin(np.pi * u)])
    r1, r2 = 0.14, 0.11
    a1 = -90.0 + (180.0 - rear_lean_deg) * smooth(0.0, 0.5, back)  # how far the rear turns up from heading straight back
    after = 180.0 - a1  # its heading then, in degrees (90 = straight up, 270 = straight down)
    top = h + (back_h - h) * smooth(0.3, 1.0, back)

    def tail(ls):
        if hood > 0:
            moves = [("arc", r1, a1), ("line", ls), ("arc", 0.12, hood * after), ("line", 0.15 * hood), ("arc", 0.2, 40.0 * hood)]
            return _turtle((r0, zr), math.pi, moves)[0]
        moves = [("arc", r1, a1), ("line", ls), ("arc", r2, -(266.0 - after))]
        T, th = _turtle((r0, zr), math.pi, moves)
        down = T[-1, 1] / max(-math.sin(th), 0.2)
        T2, _ = _turtle(T[-1], th, [("line", max(down, 0.0))])
        return np.vstack([T, T2[1:]])
    if hood > 0 and a1 <= 0:
        ls = max(zr - r1, 0.0) * (1 - back)
    else:
        ls = 0.0
    if a1 > 10.0:  # rising: as long a back as reaches the height wanted
        ls = max(top - zr - r1 - r2, 0.0)
        for _ in range(4):
            ls = max(ls + (top - tail(ls)[:, 1].max()) / max(math.sin(math.radians(a1)), 0.3), 0.0)
    T = tail(ls)
    S = np.vstack([T[::-1], seat_pts[1:], front[1:]])
    return S, len(T) + len(seat_pts) - 2  # and where the seat's front edge is


def _walk(poly, sig):
    """Points at arclengths sig along a polyline, with unit tangents; nan beyond its end."""
    seg = np.hypot(*np.diff(poly, axis=0).T)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    mid = cum[:-1] + seg / 2
    tang = np.diff(poly, axis=0) / np.maximum(seg, 1e-9)[:, None]
    out = np.column_stack([np.interp(sig, cum, poly[:, 0]), np.interp(sig, cum, poly[:, 1]),
                           np.interp(sig, mid, tang[:, 0]), np.interp(sig, mid, tang[:, 1])])
    out[sig > cum[-1] + 1e-6] = np.nan
    return out, cum[-1]


def section_parts(**kw):
    """The section split at the seat's front edge: the part ahead of it (front face, then floor) and the part behind it
    (seat, then the rear or back), each as a polyline starting at the front edge."""
    S, i = raw_section(**kw)
    return S[i:], S[:i + 1][::-1]


def strakes_on_section(kw, n_rear, n_front, sink=0.0):
    """Where each strake crosses this section. Strakes keep their places counted from the seat's front edge, so the k-th
    strake is always the same part of the seat however high it has risen: ahead of the edge the floor run grows or
    shrinks to keep the count, behind it the strakes run on into the ground (and out of sight) or, past a hood's tip,
    are absent. Returns v, z, the section's unit tangent (dv, dz) rear to front, whether each strake is there, the
    section as drawn, and how far inward it reaches."""
    front, rear = section_parts(**kw)
    Lf = float(np.hypot(*np.diff(front, axis=0).T).sum())
    front = np.vstack([front, front[-1] + np.array([max(n_front * PITCH - Lf, 0.0) + 0.05, 0.0])])
    if rear[-1, 1] < 0.02:  # the rear meets the floor: carry it on down into the ground
        d = rear[-1] - rear[-2]
        d = d / max(np.linalg.norm(d), 1e-9)
        if d[1] > -0.3:
            d = np.array([d[0] * 0.3, -1.0]) / math.hypot(d[0] * 0.3, 1.0)
        rear = np.vstack([rear, rear[-1] + d * (n_rear * PITCH)])
    k = np.arange(n_rear + n_front)
    sig = (k - n_rear + 0.5) * PITCH
    a, _ = _walk(front, np.where(sig > 0, sig, 0.0))
    b, _ = _walk(rear, np.where(sig < 0, -sig, 0.0))
    b[:, 2:] *= -1  # the rear runs front to rear: turn its tangent round
    out = np.where((sig > 0)[:, None], a, b)
    there = np.isfinite(out[:, 0])
    out = np.nan_to_num(out)
    z = out[:, 1] - sink * (1 - kw.get("lift", 1.0))
    drawn = np.vstack([rear[::-1], front[1:]])
    drawn[:, 1] -= sink * (1 - kw.get("lift", 1.0))
    return out[:, 0], z, out[:, 2], out[:, 3], there, drawn, float(front[-1, 0])


def seat(edge, inward, base_z, params, sink=0.0, ground=None):
    """Strakes of a seat rising from the line `edge` (its rear), the section laid across it facing `inward`. `params(i)`
    gives raw_section's keywords at sample i. Every strake keeps its place across the section; the number is set by the
    longest section, and samples of a strake sunk out of sight (or past a hood's tip) are left out."""
    edge = np.asarray(edge, float)
    lf, lr = 0.0, 0.0
    for i in range(0, len(edge), 2):
        f, r = section_parts(**params(i))
        lf = max(lf, float(np.hypot(*np.diff(f, axis=0).T).sum()))
        lr = max(lr, float(np.hypot(*np.diff(r, axis=0).T).sum()))
    n_front, n_rear = int(math.ceil(lf / PITCH)), int(math.ceil(lr / PITCH))
    n = n_front + n_rear
    t = _unit(np.column_stack([np.gradient(edge, axis=0), np.zeros(len(edge))]))
    P = np.zeros((n, len(edge), 3))
    W = np.zeros_like(P)
    Nv = np.zeros_like(P)
    ok = np.zeros((n, len(edge)), bool)
    sections = []
    for i in range(len(edge)):
        kw = params(i)
        v, z, dv, dz, there, drawn, v_end = strakes_on_section(kw, n_rear, n_front, sink)
        nin = np.array([inward[i][0], inward[i][1], 0.0])
        o = np.array([edge[i][0], edge[i][1], base_z[i]])
        P[:, i] = o + nin * v[:, None] + UP * z[:, None]
        W[:, i] = _unit(nin * dv[:, None] + UP * dz[:, None])
        Nv[:, i] = _unit(np.cross(t[i], W[:, i]))
        ok[:, i] = there & (z > -0.015)
        sections.append({"v": v, "z": z, "section": drawn, "v_end": v_end, "lift": kw.get("lift", 1.0)})
    for k in range(n):  # one face of each strake up all along it
        ref = Nv[k, np.argmax(np.abs(Nv[k, :, 2]))]
        if ref[2] < 0:
            ref = -ref
        for i in range(len(edge)):
            if np.dot(Nv[k, i], ref) < 0:
                Nv[k, i] = -Nv[k, i]
            ref = Nv[k, i]
    if ground is not None:  # strakes go out of sight where they pass below the ground itself, not only below the base line
        g = ground(P[..., 0].ravel(), P[..., 1].ravel()).reshape(n, len(edge))
        ok &= P[..., 2] > g - 0.012
    strakes = []
    for k in range(n):
        for r in runs(ok[k]):
            strakes.append({"P": P[k, r], "W": W[k, r], "N": Nv[k, r], "width": np.full(len(r), STRAKE_W), "index": k})
    return strakes, sections, n


def fan(base_pts, tip, out_dir, z_of_t, along=None, n_s=40, bulge=1.0):
    """Strakes converging from points along a base to one tip, each a quadratic curve that leaves square to the base."""
    base_pts = np.asarray(base_pts, float)
    ts = np.linspace(0, 1, n_s)
    curves = []
    for b in base_pts:
        ctrl = b + out_dir * bulge * np.linalg.norm(tip - b) * 0.55
        C = ((1 - ts) ** 2)[:, None] * b + (2 * (1 - ts) * ts)[:, None] * ctrl + (ts ** 2)[:, None] * tip
        curves.append(C)
    curves = np.array(curves)  # strakes, samples, 2
    gaps = np.full(curves.shape[:2], 2 * STRAKE_W)
    d = np.hypot(*(curves[1:] - curves[:-1]).transpose(2, 0, 1))
    gaps[:-1] = np.minimum(gaps[:-1], d)
    gaps[1:] = np.minimum(gaps[1:], d)
    out = []
    for k, C in enumerate(curves):
        w = np.clip(gaps[k] - GAP, 0.004, STRAKE_W)
        keep = np.arange(len(C)) < len(C) - 1
        st = flat_strake(C[keep], z_of_t(ts[keep]), w[keep])
        out.append(st)
    return out


# --- the elements ---------------------------------------------------------------------------------------------------

def deck_bench_range(site):
    s = site.walk_s
    k = int(np.argmax(site.hw_out))
    return float(s[k]) - 3.0, float(s[k]) + 3.0


def deck(site):
    """The deck's strakes (offset curves of its centreline, the extra ones beginning and ending in long tapers), the
    upturned edge on the pool side, the tongue over the water and the bench wave on the outer edge."""
    s_all = np.arange(0.0, site.walk_s[-1], 0.08)
    frames = [site.deck_frame(s) for s in s_all]
    P = np.array([f[0] for f in frames])
    Nn = np.array([f[1] for f in frames])
    hi = np.array([f[2] for f in frames])
    ho = np.array([f[3] for f in frames])
    z = np.array([f[4] for f in frames])
    elements = []
    # the bench wave first: the outer strakes lifting through a rounded front to a seat, and over the middle into a back
    sb0, sb1 = deck_bench_range(site)
    mid = (sb0 + sb1) / 2
    sel = np.where((s_all > sb0 - 0.3) & (s_all < sb1 + 0.3))[0]
    edge = P[sel] - Nn[sel] * ho[sel, None]
    inward = Nn[sel]
    ss = s_all[sel]

    def params(i):
        s = ss[i]
        lift = smooth(sb0, sb0 + 1.2, s) * smooth(sb1, sb1 - 1.2, s)
        back = smooth(mid - 2.1, mid - 0.9, s) * smooth(mid + 2.1, mid + 0.9, s)  # the middle 3 m, eased in and out over 1.2 m
        lounge = smooth(sb0 + 2.8, sb0 + 2.0, s)  # the end nearer the arrival is lower and deeper, for lounging
        return {"lift": float(lift), "back": float(back * (1 - lounge)), "h": 0.45 - 0.07 * lounge, "depth": 0.5 + 0.2 * lounge, "back_h": 0.85}
    bench, secs, n_bench = seat(edge, inward, z[sel], params)
    v_end = np.full(len(s_all), -1.0)
    v_end[sel] = [sc["v_end"] for sc in secs]
    # the deck's own strakes, clipped where the bench strakes lie
    o_min, o_max = -float(ho.max()) - PITCH, float(hi.max()) + PITCH
    floor_from = np.where(v_end > 0, -ho + v_end + GAP, -ho)
    strakes = []
    for o in np.arange(o_min, o_max, PITCH):
        lo = np.maximum(o, floor_from)
        up = np.minimum(o + STRAKE_W, hi)
        w = up - lo
        for r in runs(w > 0.006):
            c = (lo[r] + up[r]) / 2
            strakes.append(flat_strake(P[r] + Nn[r] * c[:, None], z[r], w[r]))
    elements.append({"name": "deck", "kind": "deck", "strakes": strakes})
    elements.append({"name": "deck_bench", "kind": "seat", "strakes": bench, "sections": secs, "edge": edge, "inward": inward, "base_z": z[sel],
                     "strake_count": n_bench, "params": [params(i) for i in range(len(ss))], "s": ss, "lift": [params(i)["lift"] for i in range(len(ss))],
                     "seat_height": [round(params(i)["h"] * params(i)["lift"], 3) for i in range(len(ss))],
                     "lounge_end": "the end toward bay B1: seat 0.38 m high and 0.7 m deep"})
    # the upturned edge on the pool side, broken where the tongue grows out
    s_t = site.s_swell
    ok = np.abs(s_all - s_t) > 1.4
    up_strakes = [rib(P[r] + Nn[r] * (hi[r, None] - 0.0175), z[r] + 0.08, height=0.08 + STRAKE_T, thick=STRAKE_T) for r in runs(ok)]
    elements.append({"name": "deck_upstand", "kind": "upstand", "strakes": up_strakes})
    # the tongue: strakes converging to a point 2.2 m out over the water, the last metre dipping 0.25 m
    k = int(np.argmin(np.abs(s_all - s_t)))
    along = P[min(k + 3, len(P) - 1)] - P[max(k - 3, 0)]
    along /= np.linalg.norm(along)
    tip = P[k] + Nn[k] * (hi[k] + 2.2) + along * 0.35
    bases = []
    for s in np.arange(s_t - 1.3, s_t + 1.3, PITCH):
        p, nn, a, b, zz = site.deck_frame(s)
        bases.append(p + nn * (a - 0.02))
    z0 = float(np.interp(s_t, site.walk_s, site.deck_level))
    tongue = fan(bases, tip, Nn[k], lambda t: z0 - 0.25 * smooth(0.55, 1.0, t), n_s=48)
    elements.append({"name": "tongue", "kind": "tongue", "strakes": tongue, "tip": tip, "tip_z": z0 - 0.25, "level": z0})
    return elements


def path_timber(site):
    """Boardwalk strakes where a path crosses the wet (with an upturned edge on the water side), and edging ribs along
    both sides of every gravel strand, cut where another strand's gravel runs in."""
    elements = []
    ribs = []
    for name, path in site.paths.items():
        pts, s, lev, bw, width = path["points"], path["s"], path["level"], path["boardwalk"], path["width"]
        t = _unit(np.gradient(pts, axis=0))
        n = np.stack([-t[:, 1], t[:, 0]], -1)
        hw = width / 2
        timber = bw > 0.01
        for r in runs(timber):
            strakes = []
            for o in np.arange(-hw[r].max() - PITCH, hw[r].max() + PITCH, PITCH):
                lo = np.maximum(o, -hw[r])
                up = np.minimum(o + STRAKE_W, hw[r])
                w = up - lo
                for rr in runs(w > 0.006):
                    idx = np.array(r)[rr]
                    c = (lo[rr] + up[rr]) / 2
                    strakes.append(flat_strake(pts[idx] + n[idx] * c[:, None], lev[idx], w[rr]))
            idx = np.array(r)
            side = np.sign(np.einsum("ij,ij->i", n[idx], site.bog[None, :] - pts[idx])).mean()
            side = 1.0 if side >= 0 else -1.0
            strakes.append(rib(pts[idx] + n[idx] * (side * (hw[idx, None] - 0.03)), lev[idx] + 0.08, height=0.08 + STRAKE_T, thick=0.035))
            elements.append({"name": f"boardwalk_{name}", "kind": "boardwalk", "strakes": strakes, "path": name})
        for side in (1, -1):
            e = pts + n * (side * (hw + RIB_W / 2))[:, None]
            inside_other = np.zeros(len(e), bool)
            for other, op in site.paths.items():
                if other == name:
                    continue
                d, tt, _ = land.to_polyline(e[:, 0], e[:, 1], op["points"], reach=3.0)
                ohw = np.interp(tt * op["s"][-1], op["s"], op["width"]) / 2
                inside_other |= np.isfinite(d) & (d < ohw - 0.01)
            de, _ = site.deck_out(e[:, 0], e[:, 1])
            ok = ~timber & ~inside_other & ~(np.isfinite(de) & (de < 0.05))
            if name in ("east", "grass", "north_east"):
                ok &= ~land.inside_polygon(e[:, 0], e[:, 1], site.eddy_outline)
            ge = np.gradient(e, axis=0)
            ok &= np.einsum("ij,ij->i", ge, t) > 0.5 * np.linalg.norm(ge, axis=1)  # not where the offset folds back on itself
            for r in runs(ok):
                if np.hypot(*np.diff(e[r], axis=0).T).sum() > 0.6:
                    ribs.append(rib(e[r], lev[r] + 0.01))
    elements.append({"name": "path_edging", "kind": "edging", "strakes": ribs})
    return elements


def eddy(site):
    """The eddy's outer edge rising as it coils: up to seat height over the first quarter turn, a seat with a back growing
    to 0.8 m for about 150 degrees, and a curled tip at the coil's inner end. Edging ribs round the rest of it."""
    u = np.radians(np.arange(-150.0, 141.0, 1.0))
    edge = site.eddy_points(u)
    curl = smooth(np.radians(95), np.radians(140), u)
    centre = site.eddy_c
    edge = edge + (centre - edge) * (0.22 * curl)[:, None]  # the tip turns in, like a fern frond
    inward = _unit(centre[None, :] - edge)
    base_z = np.full(len(u), site.sun_level)

    def params(i):
        a = u[i]
        lift = smooth(np.radians(-150), np.radians(-60), a)
        back = smooth(np.radians(-55), np.radians(40), a)
        return {"lift": float(lift), "back": float(back), "h": 0.45, "depth": 0.46, "back_h": 0.8, "hood": float(curl[i])}
    strakes, secs, n = seat(edge, inward, base_z, params, sink=0.12, ground=site.heights)
    rest = site.eddy_points(np.radians(np.arange(141.0, 211.0, 1.5)))
    out_n = _unit(rest - centre)
    edging = [rib(rest + out_n * RIB_W / 2, np.full(len(rest), site.sun_level + 0.01))]
    return [{"name": "eddy_coil", "kind": "seat", "strakes": strakes, "sections": secs, "edge": edge, "inward": inward, "base_z": base_z,
             "strake_count": n, "params": [params(i) for i in range(len(u))], "u_deg": np.degrees(u), "lift": [params(i)["lift"] for i in range(len(u))],
             "seat_height": [round(0.45 * params(i)["lift"], 3) for i in range(len(u))]},
            {"name": "eddy_edging", "kind": "edging", "strakes": edging}]


def hide(site):
    """A leaf of strakes growing out of the boardwalk's edge and meeting in a point over the bog; on its landward flank
    the edge strakes rise into a seat whose back climbs to 1.5 m and curls 0.4 m forward overhead."""
    hd = site.hide
    p, d, nrm, hw, lev = site.path_frame("north_west", hd["s"])
    if np.dot(nrm, hd["toward"]) < 0:
        nrm = -nrm
    bases = [p + nrm * (hw - 0.02) + d * a for a in np.arange(-1.35, 1.35, PITCH)]
    leaf = fan(bases, hd["tip"], hd["reach"], lambda t: np.full(len(t), lev), n_s=44, bulge=1.25)
    outline = site.hide_outline()
    n2 = len(outline) // 2
    flanks = [outline[:n2], outline[n2:][::-1]]
    pool = min(site.bog_pools, key=lambda q: np.hypot(*(q["centre"] - hd["tip"])))["centre"]
    flank = max(flanks, key=lambda f: np.hypot(*(f.mean(0) - pool)))  # the flank further from the open water
    line, _ = land.resample(flank, 0.04)
    t = np.linspace(0, 1, len(line))
    sel = (t > 0.06) & (t < 0.9)
    edge = line[sel]
    tt = (t[sel] - t[sel][0]) / (t[sel][-1] - t[sel][0])
    tg = _unit(np.gradient(edge, axis=0))
    inward = np.stack([-tg[:, 1], tg[:, 0]], -1)
    if np.dot(inward[len(inward) // 2], outline.mean(0) - edge[len(edge) // 2]) < 0:
        inward = -inward

    def params(i):
        x = tt[i]
        lift = smooth(0.0, 0.2, x) * smooth(1.0, 0.8, x)
        back = smooth(0.12, 0.35, x) * smooth(0.88, 0.65, x)
        return {"lift": float(lift), "back": float(back), "h": 0.45, "depth": 0.46, "back_h": 1.5, "hood": float(back), "rear_lean_deg": 6.0}
    strakes, secs, n = seat(edge, inward, np.full(len(edge), lev), params, sink=0.05)
    return [{"name": "hide_leaf", "kind": "platform", "strakes": leaf, "outline": outline, "level": lev},
            {"name": "hide_hood", "kind": "seat", "strakes": strakes, "sections": secs, "edge": edge, "inward": inward, "base_z": np.full(len(edge), lev),
             "strake_count": n, "params": [params(i) for i in range(len(edge))], "lift": [params(i)["lift"] for i in range(len(edge))],
             "seat_height": [round(0.45 * params(i)["lift"], 3) for i in range(len(edge))]}]


def serpentine(site):
    sc = site.serpentine_curve(0.05)
    lift, back, h = sc["lift"], sc["back"], sc["seat_h"]

    def params(i):
        return {"lift": float(lift[i]), "back": float(back[i]), "h": float(h[i]), "depth": 0.46, "back_h": 0.72}
    strakes, secs, n = seat(sc["points"], sc["inward"], sc["level"] - 0.01, params, sink=0.12, ground=site.heights)
    return [{"name": "serpentine_bench", "kind": "seat", "strakes": strakes, "sections": secs, "edge": sc["points"], "inward": sc["inward"],
             "base_z": sc["level"], "strake_count": n, "params": [params(i) for i in range(len(h))], "lift": lift.tolist(), "trees": sc["trees"],
             "seat_height": [round(float(h[i] * lift[i]), 3) for i in range(len(h))]}]


def seat_point(el, i, u=0.3):
    """Where a sitter's hips rest on a seat at sample i: u of the way from the seat's rear edge to its front; the point
    on the strakes' top face, and the way the seat faces."""
    kw = el["params"][i]
    lift = kw.get("lift", 1.0)
    h, depth = kw.get("h", 0.45) * lift, kw.get("depth", 0.5)
    tilt = depth * math.tan(math.radians(5)) * lift
    v = 0.15 + depth * u
    z = h - tilt + tilt * u - 0.015 * lift * math.sin(math.pi * u)
    e, n = np.asarray(el["edge"][i]), np.asarray(el["inward"][i])
    return np.array([*(e + n * v), float(np.asarray(el["base_z"])[i]) + z]), n


def all_elements(site):
    return deck(site) + path_timber(site) + eddy(site) + hide(site) + serpentine(site)


# --- makeability ----------------------------------------------------------------------------------------------------

def _circum(P):
    a, b, c = P[:-2], P[1:-1], P[2:]
    ab, bc, ca = np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(a - c, axis=1)
    cr = np.linalg.norm(np.cross(np.column_stack([b - a, np.zeros(len(a))]) if P.shape[1] == 2 else b - a,
                                 np.column_stack([c - a, np.zeros(len(a))]) if P.shape[1] == 2 else c - a), axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        R = ab * bc * ca / (2 * cr)
    return np.where(np.isfinite(R), R, np.inf)


def radii(el, step=0.1):
    """How tightly the strakes of an element bend, split the way timber cares about: edgewise (in the plane of the
    strake's face: for a strake lying flat this is its bend in plan, and the hard one to make) and flatwise (through its
    thickness: a seat's curl, a rib's bend in plan). The tightest of each, where it is, and what fraction of the
    element's strake length bends tighter than 1.2 m edgewise or 0.45 m flatwise. Cut ends (0.3 m) are left out."""
    best = {"edgewise": (np.inf, None), "flatwise": (np.inf, None)}
    total, tight_e, tight_f = 0.0, 0.0, 0.0
    for st in el["strakes"]:
        P = st["P"]
        if len(P) < 5:
            continue
        seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
        cum = np.concatenate([[0.0], np.cumsum(seg)])
        ss = np.arange(0.3, cum[-1] - 0.3, step)
        if len(ss) < 3:
            continue
        Q = np.column_stack([np.interp(ss, cum, P[:, j]) for j in range(3)])
        idx = np.clip(np.searchsorted(cum, ss), 0, len(P) - 1)
        W, N = st["W"][idx], st["N"][idx]
        k = (Q[2:] - 2 * Q[1:-1] + Q[:-2]) / step ** 2
        ke = np.abs(np.einsum("ij,ij->i", k, W[1:-1]))
        kf = np.abs(np.einsum("ij,ij->i", k, N[1:-1]))
        total += step * len(k)
        tight_e += step * float((ke > 1 / 1.2).sum())
        tight_f += step * float((kf > 1 / 0.45).sum())
        for name, kk in (("edgewise", ke), ("flatwise", kf)):
            i = int(np.argmax(kk))
            if kk[i] > 0 and 1 / kk[i] < best[name][0]:
                best[name] = (1 / kk[i], Q[i + 1])
    out = {}
    for name, (r, q) in best.items():
        out[f"{name}_min_radius_m"] = round(float(r), 2) if np.isfinite(r) else None
        out[f"{name}_where"] = None if q is None else np.round(q, 2).tolist()
    out["share_tighter_than_1.2m_edgewise"] = round(tight_e / total, 3) if total else 0.0
    out["share_tighter_than_0.45m_flatwise"] = round(tight_f / total, 3) if total else 0.0
    return out

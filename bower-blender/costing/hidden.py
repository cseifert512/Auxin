"""Orthographic line drawings of members, with hidden lines removed.

A member is drawn from its finished mesh where the snapshot has one (milled.py): the timber as
the building model made it, its ends cut and its joints milled, so the drawing shows what the
model's renders show. Where a snapshot has no meshes a member is drawn as its section swept
along its centre line, square-ended and with no joints cut.

A depth buffer of all the members' faces is filled in the view's own pixels, and each edge is
kept where it is the nearest thing there. An edge with nothing near behind it is a profile and
is drawn heavier; one that lies on a surface is drawn fine.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import ndimage

MESH_SPACING_M = 0.08  # length of a facet along a member
EDGE_STEPS = 6  # visibility is tested this many times along each facet's edge
PROFILE_JUMP_M = 0.06  # an edge with nothing this near behind it is a profile
FLUSH_M = 0.03  # swept members: an edge this little behind a surface is drawn, so flush members that cross both show their edges
FLUSH_CUT_M = 0.008  # finished meshes: their joints are cut, so only what is on a surface is drawn
SIMPLIFY_M = 0.002  # a drawn line is thinned to within this of itself
OWN_FACE_M = 0.06  # finished meshes: an edge may lie this far behind its own timber's face, seen steeply in the pixels beside it


class View:
    """A parallel view: `toward` points from the scene to the eye, `up` is up on the sheet."""

    def __init__(self, toward, up=(0.0, 0.0, 1.0)):
        t = np.asarray(toward, dtype=float)
        t /= np.linalg.norm(t)
        r = np.cross(np.asarray(up, dtype=float), t)
        r /= np.linalg.norm(r)
        self.right, self.up, self.toward = r, np.cross(t, r), t

    def xy(self, points) -> np.ndarray:
        points = np.asarray(points, dtype=float)
        return np.stack([points @ self.right, points @ self.up], axis=-1)

    def depth(self, points) -> np.ndarray:
        return np.asarray(points, dtype=float) @ self.toward


def plan() -> View:
    return View((0.0, 0.0, 1.0), up=(0.0, 1.0, 0.0))


def elevation(from_bearing_deg: float) -> View:
    """Seen level, from a compass bearing: 180 is from the south, looking north."""
    a = np.radians(from_bearing_deg)
    return View((np.sin(a), np.cos(a), 0.0))


def axonometric(from_bearing_deg: float = 205.0, from_above_deg: float = 30.0) -> View:
    a, e = np.radians(from_bearing_deg), np.radians(from_above_deg)
    return View((np.sin(a) * np.cos(e), np.cos(a) * np.cos(e), np.sin(e)))


@dataclass
class Solid:
    """One member, ready to draw: its edge lines and its faces."""

    index: int
    edges: list  # polylines, each n x 3
    tris: np.ndarray  # t x 3 x 3
    cut: bool = False  # its joints are cut into it: a finished mesh
    sides: list | None = None  # for each edge, the outward normals of the two faces along each segment (segments x 2 x 3), or None: seen from anywhere


def solid(index: int, corners: np.ndarray, closed: bool) -> Solid:
    """A swept section. `corners` is 4 x stations x 3: the section's four corners along the member."""
    quads = [np.stack([corners[k][:-1], corners[k][1:], corners[(k + 1) % 4][1:], corners[(k + 1) % 4][:-1]], axis=1) for k in range(4)]
    edges = [corners[k] for k in range(4)]
    if not closed:
        for end in (0, -1):
            cap = corners[:, end]
            quads.append(cap[None])
            edges.append(np.vstack([cap, cap[:1]]))
    quads = np.vstack(quads)
    return Solid(index, edges, np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]))


def mesh_solid(index: int, points: np.ndarray, faces: np.ndarray, edges: tuple) -> Solid:
    """A finished mesh (milled.read) with its drawn edges and the faces beside them (milled.edges)."""
    return Solid(index, list(edges[0]), points[faces], True, list(edges[1]))


def _kept_runs(line: np.ndarray, side: np.ndarray, beside: np.ndarray) -> list:
    """The parts of a line of points on the kept side of a plane (`side` >= 0), each brought on to the plane where it is cut.

    `beside` has one entry for each segment of the line; each part comes back with its own.
    """
    keep = side >= 0.0
    if keep.all():
        return [(line, beside)]
    out = []
    starts = np.flatnonzero(keep & ~np.r_[False, keep[:-1]])
    stops = np.flatnonzero(keep & ~np.r_[keep[1:], False])
    for a, b in zip(starts, stops):
        run, its = [line[a : b + 1]], [beside[a:b]]
        if a > 0:
            f = side[a] / (side[a] - side[a - 1])
            run.insert(0, (line[a] + f * (line[a - 1] - line[a]))[None])
            its.insert(0, beside[a - 1 : a])
        if b < len(side) - 1:
            f = side[b] / (side[b] - side[b + 1])
            run.append((line[b] + f * (line[b + 1] - line[b]))[None])
            its.append(beside[b : b + 1])
        run = np.vstack(run)
        if len(run) > 1:
            out.append((run, np.concatenate(its)))
    return out


def slice_solid(part: Solid, point, normal) -> tuple[Solid | None, list]:
    """A finished mesh cut by a plane: what lies on the normal's side of it, and the outlines of the cut faces.

    Each outline is a closed line of points on the plane, going round one cut face of the timber.
    """
    point, normal = np.asarray(point, float), np.asarray(normal, float)
    tris = part.tris

    def off(points):
        side = (points - point) @ normal
        side[np.abs(side) < 1e-6] = 0.0  # on the plane: a mitre that lies in it is kept whole, and is a cut face
        return side

    side = off(tris)  # t x 3
    keep = side >= 0.0
    count = keep.sum(axis=1)
    if not count.any():
        return None, []
    runs = [run for line, beside in zip(part.edges, part.sides) for run in _kept_runs(line, off(line), beside)]
    edges, sides = [r[0] for r in runs], [r[1] for r in runs]
    flat = (side == 0.0).all(axis=1)  # faces of the timber that lie in the plane
    faces = [t for t in tris[flat]]
    if (count == 3).all():
        return Solid(part.index, edges, tris, True, sides), faces
    kept, segments = [tris[count == 3]], []
    for lone_kept in (True, False):  # one corner on the kept side, or one corner off it
        chosen = np.flatnonzero(count == (1 if lone_kept else 2))
        if not len(chosen):
            continue
        lone = np.argmax(keep[chosen] == lone_kept, axis=1)
        order = (lone[:, None] + np.arange(3)[None]) % 3  # the odd corner first, the winding kept
        t = np.take_along_axis(tris[chosen], order[:, :, None], axis=1)
        s = np.take_along_axis(side[chosen], order, axis=1)
        ab = t[:, 0] + (s[:, 0] / (s[:, 0] - s[:, 1]))[:, None] * (t[:, 1] - t[:, 0])
        ac = t[:, 0] + (s[:, 0] / (s[:, 0] - s[:, 2]))[:, None] * (t[:, 2] - t[:, 0])
        if lone_kept:
            kept.append(np.stack([t[:, 0], ab, ac], axis=1))
        else:
            kept.append(np.stack([ab, t[:, 1], t[:, 2]], axis=1))
            kept.append(np.stack([ab, t[:, 2], ac], axis=1))
        segments.append(np.stack([ab, ac], axis=1))
    loops = _loops(np.vstack(segments)) if segments else []
    return Solid(part.index, edges + [np.vstack([loop, loop[:1]]) for loop in loops], np.vstack(kept), True, sides + [None] * len(loops)), faces + loops


def _loops(segments: np.ndarray, weld: float = 1e-6) -> list:
    """Segments (n x 2 x 3) that meet end to end, joined into closed lines of points."""
    ends = segments.reshape(-1, 3)
    _, first, index = np.unique(np.round(ends / weld).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    index = index.reshape(-1, 2)
    index = index[index[:, 0] != index[:, 1]]
    points = ends[first]
    at = {}
    for k, (a, b) in enumerate(index.tolist()):
        at.setdefault(a, []).append(k)
        at.setdefault(b, []).append(k)
    used, loops = set(), []
    for k in range(len(index)):
        if k in used:
            continue
        loop, vertex, edge = [], int(index[k][0]), k
        while edge is not None:
            used.add(edge)
            a, b = index[edge]
            loop.append(vertex)
            vertex = int(b if a == vertex else a)
            edge = next((e for e in at[vertex] if e not in used), None)
        if len(loop) >= 3 and vertex == loop[0]:
            loops.append(points[loop])
    return loops


def solids(members, clip=None, spacing: float = MESH_SPACING_M) -> list[Solid]:
    """Every member as a solid. `clip` is (point, normal): only what lies on the normal's side is kept."""
    out = []
    for i, m in enumerate(members):
        corners = m.corners(spacing)
        if clip is None:
            out.append(solid(i, corners, m.closed))
            continue
        point, normal = np.asarray(clip[0], float), np.asarray(clip[1], float)
        centre = corners.mean(axis=0)
        side = (centre - point) @ normal
        keep = side >= 0.0
        if not keep.any():
            continue
        if m.closed and keep.all():
            out.append(solid(i, corners, True))
            continue
        if m.closed and keep[0] and keep[-1]:  # start the ring on the far side, so that a kept run is not broken at its seam
            turn = int(np.argmin(keep))
            corners, side = np.roll(corners[:, :-1], -turn, axis=1), np.roll(side[:-1], -turn)
            keep = side >= 0.0
        starts = np.flatnonzero(keep & ~np.r_[False, keep[:-1]])
        stops = np.flatnonzero(keep & ~np.r_[keep[1:], False])
        for a, b in zip(starts, stops):
            run = corners[:, a : b + 1]
            if a > 0:  # bring each cut end on to the plane
                f = side[a] / (side[a] - side[a - 1])
                run = np.concatenate([(corners[:, a] + f * (corners[:, a - 1] - corners[:, a]))[:, None], run], axis=1)
            if b < len(side) - 1:
                f = side[b] / (side[b] - side[b + 1])
                run = np.concatenate([run, (corners[:, b] + f * (corners[:, b + 1] - corners[:, b]))[:, None]], axis=1)
            if run.shape[1] > 1:
                out.append(solid(i, run, False))
    return out


def cut_faces(members, point, normal) -> list[np.ndarray]:
    """The section of every member where its centre line crosses a plane: a four-sided outline each."""
    point, normal = np.asarray(point, float), np.asarray(normal, float)
    faces = []
    for m in members:
        side = (m.P - point) @ normal
        for i in np.flatnonzero(side[:-1] * side[1:] < 0.0):
            along = m.T[i] @ normal
            if abs(along) < 0.15:
                continue
            f = side[i] / (side[i] - side[i + 1])
            centre = m.P[i] + f * (m.P[i + 1] - m.P[i])
            ring = [centre + a * m.W[i] * m.width / 2 + b * m.D[i] * m.depth / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            faces.append(np.array([c - m.T[i] * ((c - point) @ normal) / along for c in ring]))
    return faces


def _depth_buffer(xy: np.ndarray, depth: np.ndarray, origin, px: float, shape, ids) -> tuple[np.ndarray, np.ndarray]:
    """Nearest depth at each pixel centre and whose it is, over triangles given as n x 3 x 2 and n x 3 with an id each."""
    buffer = np.full(shape, -np.inf, dtype=np.float64)
    whose = np.full(shape, -1, dtype=np.int32)
    X = ((xy[:, :, 0] - origin[0]) / px).tolist()
    Y = ((xy[:, :, 1] - origin[1]) / px).tolist()
    depths = depth.tolist()
    height, width = shape
    for (ax, bx, cx), (ay, by, cy), (da, db, dc), one in zip(X, Y, depths, ids.tolist()):
        area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(area) < 1e-9:
            continue
        x0, x1 = max(int(min(ax, bx, cx) - 0.5), 0), min(int(max(ax, bx, cx) + 0.5), width - 1)
        y0, y1 = max(int(min(ay, by, cy) - 0.5), 0), min(int(max(ay, by, cy) + 0.5), height - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx = np.arange(x0, x1 + 1) + 0.5
        gy = (np.arange(y0, y1 + 1) + 0.5)[:, None]
        w0 = ((bx - gx) * (cy - gy) - (cx - gx) * (by - gy)) / area
        w1 = ((cx - gx) * (ay - gy) - (ax - gx) * (cy - gy)) / area
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        window = buffer[y0 : y1 + 1, x0 : x1 + 1]
        here = np.where(inside, w0 * da + w1 * db + w2 * dc, -np.inf)
        nearer = here > window
        window[nearer] = here[nearer]
        whose[y0 : y1 + 1, x0 : x1 + 1][nearer] = one
    return buffer, whose


@dataclass
class Drawing:
    """Visible lines in view coordinates (metres): for each, its points, its member and whether it is a profile."""

    lines: list
    member: list
    profile: list
    bounds: tuple  # (xmin, ymin, xmax, ymax)

    def collect(self, weight=(0.5, 0.2), colour=None):
        """(segments, linewidths, colours) for a matplotlib LineCollection; `colour` maps a member index to a colour."""
        widths = [weight[0] if p else weight[1] for p in self.profile]
        colours = [(colour(i) if colour else "black") for i in self.member]
        return self.lines, widths, colours


def thinned(points: np.ndarray, within: float) -> np.ndarray:
    """A line of points, in the drawing or in space, without those that lie within `within` of the line through their neighbours that stay."""
    if len(points) < 3 or within <= 0.0:
        return points
    keep = np.zeros(len(points), dtype=bool)
    keep[[0, -1]] = True
    spans = [(0, len(points) - 1)]
    while spans:
        a, b = spans.pop()
        if b - a < 2:
            continue
        chord = points[b] - points[a]
        length = float(np.linalg.norm(chord))
        inner = points[a + 1 : b] - points[a]
        if length > 1e-12:
            inner = inner - np.outer(inner @ chord, chord) / length**2
        away = np.linalg.norm(inner, axis=1)
        worst = int(np.argmax(away))
        if away[worst] > within:
            keep[a + 1 + worst] = True
            spans += [(a, a + 1 + worst), (a + 1 + worst, b)]
    return points[keep]


def _runs(state: np.ndarray):
    """Each run of equal values in a row: where it starts and where the next starts."""
    breaks = np.flatnonzero(state[1:] != state[:-1]) + 1
    return zip(np.r_[0, breaks].tolist(), np.r_[breaks, len(state)].tolist())


def _steadied(visible: np.ndarray, unsure: np.ndarray, along: np.ndarray, short: float) -> np.ndarray:
    """Which points along an edge are drawn, once those not known either way have taken their neighbours' answer.

    `unsure` marks the points hidden only by something in a pixel beside their own. A run of them
    is drawn where the edge is seen on both sides of it, and so is a hidden run shorter than `short`
    (measured on the drawing): neither can be a timber passing in front. A run that is seen for less
    than `short` beside one that is hidden is not drawn.
    """
    n = len(visible)
    state = np.where(visible, 2, np.where(unsure, 1, 0))
    out = visible.copy()
    for a, b in _runs(state):
        if state[a] == 2:
            continue
        before = state[a - 1] == 2 if a > 0 else None
        after = state[b] == 2 if b < n else None
        if before is None and after is None:
            continue
        seen_both_sides = before is not False and after is not False
        if seen_both_sides and (state[a] == 1 or along[min(b, n - 1)] - along[max(a - 1, 0)] < short):
            out[a:b] = True
    for a, b in list(_runs(out)):
        if out[a] and (a > 0 or b < n) and along[b - 1] - along[a] < short:
            out[a:b] = False
    return out


def draw(parts: list[Solid], view: View, pixels: int = 3000, simplify: float = SIMPLIFY_M, shortest: float = 0.0) -> Drawing:
    """Draw solids in a view with hidden lines removed. `pixels` is the buffer's longer side.

    Each line is thinned to within `simplify` of itself, and a line shorter than `shortest` is
    left out: for a view drawn small, where neither would show.
    """
    tris = np.vstack([p.tris for p in parts])
    xy, depth = view.xy(tris), view.depth(tris)
    low, high = xy.reshape(-1, 2).min(axis=0), xy.reshape(-1, 2).max(axis=0)
    px = float((high - low).max()) / pixels
    origin = low - 4 * px
    shape = (int((high[1] - low[1]) / px) + 9, int((high[0] - low[0]) / px) + 9)
    ids = np.concatenate([np.full(len(p.tris), k) for k, p in enumerate(parts)])
    buffer, whose = _depth_buffer(xy, depth, origin, px, shape, ids)
    nearest = ndimage.maximum_filter(buffer, size=3)
    # whose the nearest of each pixel and the eight round it is
    its = np.full(shape, -1, dtype=np.int32)
    padded, padded_whose = np.pad(buffer, 1, constant_values=-np.inf), np.pad(whose, 1, constant_values=-1)
    for dy in range(3):
        for dx in range(3):
            window = padded[dy : dy + shape[0], dx : dx + shape[1]]
            same = (window == nearest) & (its < 0)
            its[same] = padded_whose[dy : dy + shape[0], dx : dx + shape[1]][same]
    behind = ndimage.minimum_filter(buffer, size=5)

    lines, member, profile = [], [], []
    for own, part in enumerate(parts):
        tolerance = max(FLUSH_CUT_M if part.cut else FLUSH_M, 3.0 * px)
        for number, edge in enumerate(part.edges):
            # tested about every 15 mm along it, and at least EDGE_STEPS times a segment on a coarse sweep
            reach = np.linalg.norm(np.diff(edge, axis=0), axis=1)
            steps = np.clip(np.ceil(reach / 0.015).astype(int), 1, EDGE_STEPS) if part.cut else np.full(len(reach), EDGE_STEPS)
            which = np.repeat(np.arange(len(reach)), steps)
            f = (np.arange(len(which)) - np.repeat(np.cumsum(steps) - steps, steps)) / steps[which]
            fine = np.vstack([edge[which] + f[:, None] * (edge[which + 1] - edge[which]), edge[-1:]])
            vertex = np.r_[f == 0.0, True]
            pts, d = view.xy(fine), view.depth(fine)
            col = np.clip(((pts[:, 0] - origin[0]) / px).astype(int), 0, shape[1] - 1)
            row = np.clip(((pts[:, 1] - origin[1]) / px).astype(int), 0, shape[0] - 1)
            visible = d >= nearest[row, col] - tolerance
            if part.cut:  # the timber's own face, seen steeply in the next pixel, does not hide its edge
                visible |= (its[row, col] == own) & (d >= nearest[row, col] - max(OWN_FACE_M, 15.0 * px))
                # Hidden only by a pixel beside its own, the point is beside something nearer and not
                # known to be behind it: an edge that runs along another timber's outline, a few
                # millimetres clear of it, would otherwise come and go and be drawn as dashes.
                under = d >= buffer[row, col] - tolerance
                under |= (whose[row, col] == own) & (d >= buffer[row, col] - max(OWN_FACE_M, 15.0 * px))
                along = np.r_[0.0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
                visible = _steadied(visible, under & ~visible, along, max(3.0 * px, 0.012))
            beside = part.sides[number] if part.sides is not None else None
            if beside is not None:  # an edge both of whose faces look away is on the far side of its own timber
                faces_us = ((beside @ view.toward) > 1e-9).any(axis=1)
                visible &= np.r_[faces_us[which], faces_us[-1]]
            heavy = (d - behind[row, col]) > PROFILE_JUMP_M
            state = np.where(visible, np.where(heavy, 2, 1), 0)
            breaks = np.flatnonzero(np.diff(state)) + 1
            for a, b in zip(np.r_[0, breaks], np.r_[breaks, len(state)]):
                if state[a] == 0 or b - a < 2:
                    continue
                end = b + 1 if b < len(state) and state[b] != 0 else b  # run on to the next line, so that no gap is left
                keep = np.arange(a, end)
                keep = keep[vertex[keep] | (keep == a) | (keep == end - 1)]
                line = thinned(pts[keep], simplify)
                if shortest and np.linalg.norm(np.diff(line, axis=0), axis=1).sum() < shortest:
                    continue
                lines.append(line)
                member.append(part.index)
                profile.append(state[a] == 2)
    return Drawing(lines, member, profile, (low[0], low[1], high[0], high[1]))

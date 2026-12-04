"""Orthographic line drawings of swept members, with hidden lines removed.

Each member is drawn as its section swept along its centre line: four long edges and, where it
is open, two ends. A depth buffer of all the members' faces is filled in the view's own pixels,
and each edge is kept where it is the nearest thing there. An edge with nothing near behind it
is a profile and is drawn heavier; one that lies on a surface (the far edge of a face, or where
two flush members cross) is drawn fine.

Joints are not cut here: two members that are halved together are both drawn whole, and their
edges cross on the shared face.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import ndimage

MESH_SPACING_M = 0.08  # length of a facet along a member
EDGE_STEPS = 6  # visibility is tested this many times along each facet's edge
PROFILE_JUMP_M = 0.06  # an edge with nothing this near behind it is a profile
FLUSH_M = 0.03  # an edge this little behind a surface is drawn: flush members that cross both show their edges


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
    """One member's swept section: its edge lines and its faces, ready to draw."""

    index: int
    edges: list  # polylines, each n x 3
    quads: np.ndarray  # q x 4 x 3


def solid(index: int, corners: np.ndarray, closed: bool) -> Solid:
    """`corners` is 4 x stations x 3: the section's four corners along the member."""
    quads = [np.stack([corners[k][:-1], corners[k][1:], corners[(k + 1) % 4][1:], corners[(k + 1) % 4][:-1]], axis=1) for k in range(4)]
    edges = [corners[k] for k in range(4)]
    if not closed:
        for end in (0, -1):
            cap = corners[:, end]
            quads.append(cap[None])
            edges.append(np.vstack([cap, cap[:1]]))
    return Solid(index, edges, np.vstack(quads))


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


def _depth_buffer(xy: np.ndarray, depth: np.ndarray, origin, px: float, shape) -> np.ndarray:
    """Nearest depth at each pixel centre, over triangles given as n x 3 x 2 and n x 3."""
    buffer = np.full(shape, -np.inf, dtype=np.float64)
    X = ((xy[:, :, 0] - origin[0]) / px).tolist()
    Y = ((xy[:, :, 1] - origin[1]) / px).tolist()
    depths = depth.tolist()
    height, width = shape
    for (ax, bx, cx), (ay, by, cy), (da, db, dc) in zip(X, Y, depths):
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
        np.maximum(window, np.where(inside, w0 * da + w1 * db + w2 * dc, -np.inf), out=window)
    return buffer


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


def draw(parts: list[Solid], view: View, pixels: int = 3000) -> Drawing:
    """Draw solids in a view with hidden lines removed. `pixels` is the buffer's longer side."""
    quads = np.vstack([p.quads for p in parts])
    tris = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])
    xy, depth = view.xy(tris), view.depth(tris)
    low, high = xy.reshape(-1, 2).min(axis=0), xy.reshape(-1, 2).max(axis=0)
    px = float((high - low).max()) / pixels
    origin = low - 4 * px
    shape = (int((high[1] - low[1]) / px) + 9, int((high[0] - low[0]) / px) + 9)
    buffer = _depth_buffer(xy, depth, origin, px, shape)
    nearest = ndimage.maximum_filter(buffer, size=3)
    behind = ndimage.minimum_filter(buffer, size=5)
    tolerance = max(FLUSH_M, 3.0 * px)

    lines, member, profile = [], [], []
    for part in parts:
        for edge in part.edges:
            f = np.linspace(0.0, 1.0, EDGE_STEPS, endpoint=False)[None, :, None]
            fine = (edge[:-1, None] + f * (edge[1:, None] - edge[:-1, None])).reshape(-1, 3)
            fine = np.vstack([fine, edge[-1:]])
            pts, d = view.xy(fine), view.depth(fine)
            col = np.clip(((pts[:, 0] - origin[0]) / px).astype(int), 0, shape[1] - 1)
            row = np.clip(((pts[:, 1] - origin[1]) / px).astype(int), 0, shape[0] - 1)
            visible = d >= nearest[row, col] - tolerance
            heavy = (d - behind[row, col]) > PROFILE_JUMP_M
            state = np.where(visible, np.where(heavy, 2, 1), 0)
            breaks = np.flatnonzero(np.diff(state)) + 1
            for a, b in zip(np.r_[0, breaks], np.r_[breaks, len(state)]):
                if state[a] == 0 or b - a < 2:
                    continue
                end = b + 1 if b < len(state) and state[b] != 0 else b  # run on to the next line, so that no gap is left
                keep = np.arange(a, end)
                keep = keep[(keep % EDGE_STEPS == 0) | (keep == a) | (keep == end - 1)]
                lines.append(pts[keep])
                member.append(part.index)
                profile.append(state[a] == 2)
    return Drawing(lines, member, profile, (low[0], low[1], high[0], high[1]))

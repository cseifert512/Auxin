"""Draw a street building's timber as a shaded picture, without Blender.

    python scripts/street_preview.py design/basket_C.json out.svg [--views axo,front,plan] [--spacing 0.2]

Every member is swept as its real section (bower/member.py `sweep`) and its faces are painted
far to near, lit from the upper left: a quick look at the form and the weave, not a render.
Views: axo (from the street side, above), front (level, along the building's first axis), side,
plan (from above), worm (from below, up into a vault), and street: a true perspective from eye
height, 1.7 m, standing across the road from the facade and looking up at it, which is how a
passer-by sees the building and what the other views, being orthographic, hide. The street view
stands off the corner of a clt_block's facade (or off the middle of a building it knows less
about); --eye and --look (x,y,z in metres) put the camera anywhere.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import street  # noqa: E402
from bower.centreline import cross, dot, norm, sub, unit  # noqa: E402
from bower.member import sweep  # noqa: E402

VIEWS = {  # azimuth the camera looks from (degrees from +x, anticlockwise), elevation above level
    "axo": (-60.0, 28.0),
    "front": (-90.0, 0.0),
    "side": (180.0, 0.0),
    "plan": (-90.0, 89.9),
    "worm": (-70.0, -35.0),
}
STREET = {"eye_m": 1.7, "across_m": 15.0, "fov_deg": 74.0, "near_m": 0.4}  # eye height, how far out across the road, vertical field of view
SKY, GROUND = (226, 230, 232), (206, 202, 194)
INK, PAPER = "#2b2118", "#f3eee4"
TONE = {"arch": (150, 104, 66), "inner": (166, 118, 76), "ridge": (140, 98, 62), "crown": (130, 92, 58), "sill": (130, 92, 58), "ring": (176, 128, 84)}
TIMBER = (196, 150, 102)


def camera(az: float, el: float):
    a, e = math.radians(az), math.radians(el)
    toward = (-math.cos(e) * math.cos(a), -math.cos(e) * math.sin(a), -math.sin(e))  # from the camera into the scene
    right = unit(cross(toward, (0.0, 0.0, 1.0))) if abs(toward[2]) < 0.999 else (1.0, 0.0, 0.0)
    up = cross(right, toward)
    return toward, right, up


def faces_of(members, spacing: float):
    out = []
    for m in members:
        verts, faces = sweep(m, m.path.stations(spacing))
        tone = TONE.get(m.family, TIMBER)
        for f in faces:
            out.append(([verts[i] for i in f], tone))
    return out


def panel(faces, view: str, width: float, height: float, light=None):
    toward, right, up = camera(*VIEWS[view])
    if light is None:  # from over the viewer's left shoulder, so the faces in view are lit in every view
        light = unit(tuple(0.7 * t + 0.35 * r - 0.6 * u for t, r, u in zip(toward, right, up)))
    drawn = []
    for corners, tone in faces:
        n = cross(sub(corners[1], corners[0]), sub(corners[2], corners[0]))
        if norm(n) < 1e-12:
            continue
        n = unit(n)
        if dot(n, toward) >= 0.0:
            continue  # faces away
        lit = 0.42 + 0.58 * max(0.0, -dot(n, light))
        depth = sum(dot(c, toward) for c in corners) / len(corners)
        drawn.append((depth, [(dot(c, right), -dot(c, up)) for c in corners], tuple(min(255, int(v * lit + 18)) for v in tone)))
    if not drawn:
        return ""
    xs = [x for _, pts, _ in drawn for x, _ in pts]
    ys = [y for _, pts, _ in drawn for _, y in pts]
    scale = min((width - 40) / max(max(xs) - min(xs), 1e-6), (height - 60) / max(max(ys) - min(ys), 1e-6))
    ox, oy = 20 - min(xs) * scale + (width - 40 - (max(xs) - min(xs)) * scale) / 2, 40 - min(ys) * scale
    drawn.sort(key=lambda d: -d[0])
    parts = []
    for _, pts, (r, g, b) in drawn:
        path = " ".join(f"{ox + x * scale:.1f},{oy + y * scale:.1f}" for x, y in pts)
        parts.append(f'<polygon points="{path}" fill="rgb({r},{g},{b})" stroke="rgb({r},{g},{b})" stroke-width="0.35"/>')
    bar = 5.0 * scale  # a five metre bar
    parts.append(f'<g stroke="{INK}" stroke-width="1.2"><line x1="20" y1="{height - 14}" x2="{20 + bar:.1f}" y2="{height - 14}"/></g>')
    parts.append(f'<text x="20" y="{height - 20}" font-family="Georgia,serif" font-size="11" fill="{INK}">5 m</text>')
    parts.append(f'<text x="20" y="22" font-family="Georgia,serif" font-size="13" fill="{INK}">{view}</text>')
    return "\n".join(parts)


def street_camera(spec, faces):
    """(eye, look) for the street view: across the road from the facade, looking up at its corner."""
    pts = [c for corners, _ in faces for c in corners]
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    height = hi[2]
    normals = {"south": (0.0, -1.0), "east": (1.0, 0.0), "north": (0.0, 1.0), "west": (-1.0, 0.0)}
    names = spec.get("facade_faces") or []
    if spec.get("footprint_m") and names:
        hx, hy = (float(x) / 2.0 for x in spec["footprint_m"])
        cx, cy = (float(x) for x in spec.get("centre_m", (0.0, 0.0)))
        mids = {"south": (cx, cy - hy), "east": (cx + hx, cy), "north": (cx, cy + hy), "west": (cx - hx, cy)}
        if len(names) > 1:  # the corner between the first two faces, seen along the diagonal
            n0, n1 = normals[names[0]], normals[names[1]]
            at = (cx + hx * (n0[0] + n1[0]), cy + hy * (n0[1] + n1[1]))
            out = (n0[0] + n1[0], n0[1] + n1[1])
            eye = (at[0] + out[0] * STREET["across_m"], at[1] + out[1] * STREET["across_m"])
        else:  # one face: across the road, off to one side of its middle, far enough back to see all of it
            n = normals[names[0]]
            m = mids[names[0]]
            along = (-n[1], n[0])
            half = hx if names[0] in ("south", "north") else hy
            at = m
            back = max(STREET["across_m"] * 1.3, 1.1 * half + 6.0)
            eye = (m[0] + n[0] * back - along[0] * half * 0.6, m[1] + n[1] * back - along[1] * half * 0.6)
    else:
        at = ((lo[0] + hi[0]) / 2.0, lo[1])
        eye = (at[0] - 0.4 * (hi[0] - lo[0]), lo[1] - 2.0 * STREET["across_m"])
    return (eye[0], eye[1], STREET["eye_m"]), (at[0], at[1], 0.42 * height)


def street_panel(faces, eye, look, width: float, height: float, title="street"):
    """A true perspective of the faces from `eye` looking at `look`, painted far to near."""
    toward = unit(sub(look, eye))
    right = unit(cross(toward, (0.0, 0.0, 1.0)))
    up = cross(right, toward)
    light = unit(tuple(0.55 * t + 0.5 * r - 0.65 * u for t, r, u in zip(toward, right, up)))
    f = 0.5 * height / math.tan(math.radians(STREET["fov_deg"]) / 2.0)
    cx, cy = width / 2.0, height / 2.0
    drawn = []
    for corners, tone in faces:
        rel = [sub(c, eye) for c in corners]
        depths = [dot(r, toward) for r in rel]
        if min(depths) < STREET["near_m"]:
            continue
        n = cross(sub(corners[1], corners[0]), sub(corners[2], corners[0]))
        if norm(n) < 1e-12:
            continue
        n = unit(n)
        mid = tuple(sum(r[k] for r in rel) / len(rel) for k in range(3))
        if dot(n, mid) >= 0.0:
            continue  # faces away
        scr = [(cx + f * dot(r, right) / d, cy - f * dot(r, up) / d) for r, d in zip(rel, depths)]
        if max(x for x, _ in scr) < -50 or min(x for x, _ in scr) > width + 50 or max(y for _, y in scr) < -50 or min(y for _, y in scr) > height + 50:
            continue
        lit = 0.45 + 0.55 * max(0.0, -dot(n, light))
        drawn.append((norm(mid), scr, tuple(min(255, int(v * lit + 18)) for v in tone)))
    drawn.sort(key=lambda d: -d[0])
    # the sky, and the ground up to the horizon
    flat = unit((toward[0], toward[1], 0.0))
    horizon = cy - f * dot(flat, up) / dot(flat, toward)
    parts = [f'<rect x="0" y="0" width="{width:.0f}" height="{height:.0f}" fill="rgb{SKY}"/>',
             f'<rect x="0" y="{max(0.0, horizon):.1f}" width="{width:.0f}" height="{max(0.0, height - horizon):.1f}" fill="rgb{GROUND}"/>']
    for _, pts, (r, g, b) in drawn:
        path = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        parts.append(f'<polygon points="{path}" fill="rgb({r},{g},{b})" stroke="rgb({r},{g},{b})" stroke-width="0.35"/>')
    parts.append(f'<text x="20" y="22" font-family="Georgia,serif" font-size="13" fill="{INK}">{title}: eye {eye[2]:.1f} m, {math.dist(eye[:2], look[:2]):.0f} m from the corner</text>')
    return "\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--views", default="axo,front,plan")
    ap.add_argument("--spacing", type=float, default=0.2)
    ap.add_argument("--size", type=float, default=760.0)
    ap.add_argument("--eye", default=None, help="x,y,z of the street view's camera, metres")
    ap.add_argument("--look", default=None, help="x,y,z it looks at")
    args = ap.parse_args()
    spec = street.load(args.spec)
    members, joints, report = street.build(spec)
    faces = faces_of(members, args.spacing) + street.preview_faces(spec, members, report)
    views = args.views.split(",")
    w = h = args.size
    body = []
    for k, view in enumerate(views):
        if view == "street":
            eye, look = street_camera(spec, faces)
            if args.eye:
                eye = tuple(float(x) for x in args.eye.split(","))
            if args.look:
                look = tuple(float(x) for x in args.look.split(","))
            inner = street_panel(faces, eye, look, w, h)
        else:
            inner = panel(faces, view, w, h)
        body.append(f'<clipPath id="c{k}"><rect x="0" y="0" width="{w:.0f}" height="{h:.0f}"/></clipPath>'
                    f'<g transform="translate({k * w},0)"><g clip-path="url(#c{k})">{inner}</g></g>')
    families = {}
    for m in members:
        families[m.family] = families.get(m.family, 0) + 1
    caption = f"{spec['id']}: {len(members)} members ({', '.join(f'{v} {k}' for k, v in sorted(families.items()))}); {sum(1 for j in joints if j.kind == 'cross_lap')} laps"
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w * len(views):.0f}" height="{h + 30:.0f}" viewBox="0 0 {w * len(views):.0f} {h + 30:.0f}">'
        f'<rect width="100%" height="100%" fill="{PAPER}"/>' + "\n".join(body)
        + f'<text x="20" y="{h + 18}" font-family="Georgia,serif" font-size="12" fill="{INK}">{caption}</text></svg>'
    )
    Path(args.out).write_text(svg, encoding="utf-8")
    print(f"wrote {args.out}: {len(faces)} faces, {caption}")


if __name__ == "__main__":
    main()

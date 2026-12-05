"""What it would take for a snapshot's lapped lattice to go together, way by way. No Blender needed.

    python scripts/lattice_entry.py                       six-bay-radial-v3
    python scripts/lattice_entry.py six-bay-radial-v3 --solids

Reads ../releases/<snapshot>/ and changes nothing in it. Prints, and draws into output/assembly/:

    <snapshot>-plans.png     on plan: where laps would open, where members would break, which layer each would be in
    <snapshot>-layers.png    the lattice as it is beside the same members stacked in layers, drawn from outside and from the room

The ways compared (costing/entry.py has the reasoning):

    1  whole members, each lap opened so that the member goes on along one straight line
    2  shorter pieces, each going on along a line of its own, so that no lap opens by more than a limit
    3  the same members stacked in layers and seated a little into each other, in place of lapped flush

Ways 1 and 2 keep the lattice flush, on one layer. An opening can be a gap at the face of the notch, or it can
come off the member that crosses, inside the joint, where it does not show: both are given.

--solids checks the sums against the snapshot's finished timbers (bower.glb). It needs Blender's Python
module (pip install bpy): each member is pulled back along its best line a millimetre at a time until it
cuts into a member that lies inside it.
"""
from __future__ import annotations

import argparse
import dataclasses
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from costing import analysis, entry, hidden, sheets  # noqa: E402

LIMITS_MM = (3, 5, 10, 15, 20)  # way 2: the most a lap may open
STACK_DEPTH_M = 0.10  # way 3: depth of a member, and how far each is seated into the one inside it
STACK_SEAT_M = 0.015
INK, SOFT, FAINT = "#191919", "#666666", "#b5b5b5"
BLUES = ("#84b9f3", "#257de0", "#0e3d7e")  # one hue, light to dark: how far a lap opens
LAYER_COLOURS = ("#257de0", "#f47230", "#00b894")
BREAK = "#f47230"


def measure(snap) -> dict:
    """Everything the table and the drawings need."""
    found = entry.laps(snap)
    on = entry.by_outer(found)
    width = {m.id: m.width for m in snap.members}
    whole, taken = {}, []  # way 1: lap ID -> how far it opens, m; and each opening as a share of the width of the member it would come off
    for group in on.values():
        if len(group) == 1:
            whole[group[0].id] = 0.0
            continue
        _, room, top = entry.best_line(group)
        whole.update({lap.id: float(max(r, t)) for lap, r, t in zip(group, room, top)})
        for lap, r, t in zip(group, room, top):
            taken += [r / width[lap.inner], t / width[lap.outer]]  # the room-side opening comes off the inner member, the top one off the outer
    broken, meeting = {}, {}  # way 2: limit in mm -> member ID -> its pieces; and the same with pieces meeting over crossings
    for limit in LIMITS_MM:
        broken[limit] = {m: entry.pieces(group, limit / 1000.0, limit / 1000.0) for m, group in on.items()}
        meeting[limit] = {m: entry.pieces(group, limit / 1000.0, limit / 1000.0, meet_on_laps=True) for m, group in on.items()}
    return {"laps": found, "on": on, "whole": whole, "taken": np.array(taken), "broken": broken, "meeting": meeting, "layers": entry.layers(found)}


def lengths(snap, split: dict) -> np.ndarray:
    """The length of every piece, a member being cut midway between the last lap of one piece and the first of the next."""
    out = []
    for m, parts in split.items():
        cuts = [0.0] + [(a[-1].at_outer + b[0].at_outer) / 2.0 for a, b in zip(parts, parts[1:])] + [snap.by_id[m].length]
        out += list(np.diff(cuts))
    return np.array(out)


def table(snap, found: dict) -> dict:
    clearance = float(snap.design["timber"]["joints"].get("lap_clearance_m", 0.001)) * 1000.0
    opens = np.array([v for v in found["whole"].values()]) * 1000.0
    many = np.array([found["whole"][lap.id] for group in found["on"].values() if len(group) > 1 for lap in group]) * 1000.0
    depth = float(np.median([lap.cut_outer for lap in found["laps"]]))
    stacked = many * STACK_SEAT_M / depth
    print(f"{snap.name}: {len(found['laps'])} laps; {len(found['on'])} members lie outside others, {sum(len(g) > 1 for g in found['on'].values())} of them at two or more laps; clearance {clearance:.0f} mm")
    print(f"layers, innermost first: {[sum(1 for v in found['layers'].values() if v == k) for k in range(max(found['layers'].values()) + 1)]} members")
    print("\n1  whole members, laps opened to one line each")
    print(f"   a lap opens by: median {np.median(many):.0f} mm, nine in ten under {np.percentile(many, 90):.0f}, worst {many.max():.0f}")
    print(f"   of {len(many)} laps: {(many <= clearance).sum()} within the clearance, {((many > clearance) & (many <= 10)).sum()} up to 10 mm, {((many > 10) & (many <= 20)).sum()} from 10 to 20, {(many > 20).sum()} over 20")
    taken = found["taken"] * 100.0
    print(f"   taken off the member that crosses instead, inside the joint: {np.median(taken):.0f}% of its width at the median, nine in ten under {np.percentile(taken, 90):.0f}%, worst {taken.max():.0f}%")
    print("\n2  shorter pieces, each on a line of its own")
    narrowest = min(snap.by_id[m].width for m in found["on"]) * 1000.0
    rows = {}
    for limit, split in found["broken"].items():
        n = sum(len(p) for p in split.values())
        long = lengths(snap, split)
        rows[limit] = (n, n - len(split), float(np.median(long)))
        print(f"   no lap opens by more than {limit:2d} mm: {n} pieces in place of {len(split)}, {n - len(split)} breaks, a piece {np.median(long):.2f} m long at the median, the shortest {long.min():.2f}")
        over = found["meeting"][limit]
        between = sum(1 for parts in over.values() for a, b in zip(parts, parts[1:]) if a[-1].id != b[0].id)
        count = sum(len(p) for p in over.values())
        print(f"      pieces meeting over a crossing: {count} pieces, {count - len(over) - between} breaks hidden from the room and {between} left between crossings; {limit} mm is {100.0 * limit / narrowest:.0f}% of the narrowest member's width")
    print(f"\n3  the same members stacked, {STACK_DEPTH_M * 1000:.0f} deep and seated {STACK_SEAT_M * 1000:.0f} into each other, in {max(found['layers'].values()) + 1} layers")
    print(f"   a seat opens by: median {np.median(stacked):.0f} mm, nine in ten under {np.percentile(stacked, 90):.0f}, worst {stacked.max():.0f}; {(stacked <= clearance).sum()} of {len(stacked)} within the clearance")
    pitch = STACK_DEPTH_M - STACK_SEAT_M
    print(f"   the lattice is {(STACK_DEPTH_M + max(found['layers'].values()) * pitch) * 1000:.0f} deep overall, where it is {max(m.depth for m in snap.members if m.id in found['layers']) * 1000:.0f} now")
    return {"clearance": clearance, "many": many, "stacked": stacked, "rows": rows}


# ---- drawings


def _plan(ax, snap, title: str, note: str):
    ax.set_aspect("equal")
    ax.axis("off")
    for m in snap.members:
        if m.family in ("arch", "crown"):
            ax.plot(m.P[:, 0], m.P[:, 1], color="#7d7d7d", lw=3.0, solid_capstyle="round", zorder=1)
    ax.set_title(title, loc="left", fontsize=13.5, fontweight="bold", color=INK, pad=20)
    ax.text(0.0, 1.012, note, transform=ax.transAxes, fontsize=10.5, color=SOFT, va="bottom")


def _lap_section(ax, depth, cut, inner_from, width, clearance, opens, title, note):
    """One crossing cut through the middle of the outer member: the outer member along the page, the inner one in section from `inner_from` up."""
    ax.set_aspect("equal")
    ax.axis("off")
    half = 290.0
    notch = [(-width / 2 - clearance, 0.0), (-width / 2 - clearance, cut), (width / 2 + clearance, cut), (width / 2 + clearance + opens, 0.0)]
    outline = [(-half, 0.0)] + notch + [(half, 0.0), (half, depth), (-half, depth)]
    ax.fill(*zip(*outline), facecolor="#efefef", edgecolor=INK, lw=1.1, zorder=2)
    inner = [(-width / 2, inner_from), (width / 2, inner_from), (width / 2, cut), (-width / 2, cut)]
    ax.fill(*zip(*inner), facecolor="#c9c9c9", edgecolor=INK, lw=1.1, zorder=3)
    for k in range(-20, 20):  # the inner member is cut across here: hatch it
        x0 = -width / 2 + k * 14.0
        xs = np.clip([x0, x0 + (cut - inner_from)], -width / 2, width / 2)
        if xs[1] > xs[0]:
            ax.plot(xs, [inner_from + (xs[0] - x0), inner_from + (xs[1] - x0)], color="#8f8f8f", lw=0.5, zorder=4)
    if opens > 1.0:
        x0, x1 = width / 2, width / 2 + clearance + opens
        for x in (x0, x1):
            ax.plot([x, x], [-12, -30], color=BLUES[2], lw=1.0, zorder=5)
        ax.plot([x0, x1], [-21, -21], color=BLUES[2], lw=1.0, zorder=5)
        ax.text(x1 + 14, -21, f"{clearance + opens:.0f}", fontsize=11.5, color=BLUES[2], va="center", ha="left", fontweight="bold")
    lean = np.arctan2(opens, cut)
    ax.annotate("", xy=(150, depth + 14), xytext=(150 + 150 * np.sin(lean), depth + 14 + 150 * np.cos(lean)), arrowprops=dict(arrowstyle="-|>", color=SOFT, lw=1.3))
    ax.text(-half, -135, title, fontsize=11.5, fontweight="bold", color=INK, va="top")
    ax.text(-half, -178, note, fontsize=10, color=SOFT, va="top")
    ax.set_xlim(-half - 10, half + 10)
    ax.set_ylim(-290, 400)  # the same for every one, so that they are all at one scale


def plans(snap, found: dict, figures: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    by_id = snap.by_id
    lattice = [m for m in snap.members if m.id in found["layers"]]
    fig = plt.figure(figsize=(16.5, 21.0), dpi=110)
    grid = fig.add_gridspec(3, 4, height_ratios=(1.0, 1.0, 0.42), hspace=0.2, wspace=0.05, left=0.03, right=0.97, top=0.955, bottom=0.005)
    fig.suptitle(f"How the lattice could go together  ·  {snap.name}", x=0.03, y=0.985, ha="left", fontsize=17, fontweight="bold", color=INK)

    # 1: whole members, laps opened
    ax = fig.add_subplot(grid[0, 0:2])
    many, clearance = figures["many"], figures["clearance"]
    _plan(ax, snap, "1   Whole members, laps opened to let each one in", f"Every member whole, as now. A dot at each lap: how far a wall of it has to open at the face.")
    for m in lattice:
        ax.plot(m.P[:, 0], m.P[:, 1], color=FAINT, lw=0.9, zorder=2)
    bins = ((-1.0, clearance, "#d9d9d9", 9, f"fits as it is, within {clearance:.0f} mm"), (clearance, 10.0, BLUES[0], 26, f"{clearance:.0f} to 10 mm"), (10.0, 20.0, BLUES[1], 40, "10 to 20 mm"), (20.0, 1e9, BLUES[2], 58, "over 20 mm"))
    xy = np.array([lap.where[:2] for lap in found["laps"]])
    opens = np.array([found["whole"][lap.id] for lap in found["laps"]]) * 1000.0
    handles = []
    for lo, hi, colour, size, label in bins:
        pick = (opens > lo) & (opens <= hi)
        ax.scatter(xy[pick, 0], xy[pick, 1], s=size, color=colour, edgecolors="white", linewidths=0.5, zorder=3 + size)
        handles.append(Line2D([], [], marker="o", ls="", color=colour, markersize=np.sqrt(size) * 1.25, label=f"{label}: {pick.sum()} laps"))
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 0.0), frameon=False, fontsize=10.5, labelcolor=INK, ncols=2, columnspacing=2.5)

    # 2a, 2b: shorter pieces
    for where, limit in ((grid[0, 2:4], 10), (grid[1, 0:2], 3)):
        ax = fig.add_subplot(where)
        split = found["broken"][limit]
        n = sum(len(p) for p in split.values())
        _plan(ax, snap, f"2   Shorter pieces, no lap opening by more than {limit} mm", f"The {len(split)} ribs become {n} pieces. An orange bar is a break: {n - len(split)} of them, each needing a joint of its own.")
        for m in lattice:
            ax.plot(m.P[:, 0], m.P[:, 1], color="#8a8a8a", lw=0.9, zorder=2)
        for m, parts in split.items():
            member = by_id[m]
            for a, b in zip(parts, parts[1:]):
                i = int(np.searchsorted(member.s, (a[-1].at_outer + b[0].at_outer) / 2.0))
                p, t = member.P[i, :2], member.T[i, :2] / np.linalg.norm(member.T[i, :2])
                across = np.array([-t[1], t[0]]) * 0.16
                ax.plot([p[0] - across[0], p[0] + across[0]], [p[1] - across[1], p[1] + across[1]], color=BREAK, lw=2.6, solid_capstyle="butt", zorder=5)

    # 3: layers
    ax = fig.add_subplot(grid[1, 2:4])
    top_layer = max(found["layers"].values())
    pitch = STACK_DEPTH_M - STACK_SEAT_M
    _plan(ax, snap, "3   The same members, stacked in layers", f"Whole members, none broken. Each layer is {STACK_DEPTH_M * 1000:.0f} deep and sits {STACK_SEAT_M * 1000:.0f} into the one inside it: {(STACK_DEPTH_M + top_layer * pitch) * 1000:.0f} deep in all.")
    names = ("inner layer, placed first", "middle layer", "outer layer, placed last")
    for level in range(top_layer + 1):
        for m in lattice:
            if found["layers"][m.id] == level:
                ax.plot(m.P[:, 0], m.P[:, 1], color=LAYER_COLOURS[level % 3], lw=1.7, zorder=2 + level)
    handles = [Line2D([], [], color=LAYER_COLOURS[k % 3], lw=2.4, label=f"{names[min(k, 2)] if top_layer == 2 else f'layer {k + 1}'}: {sum(1 for v in found['layers'].values() if v == k)} members") for k in range(top_layer + 1)]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 0.0), frameon=False, fontsize=10.5, labelcolor=INK, ncols=2, columnspacing=2.5)

    # one crossing, to scale
    depth = max(m.depth for m in lattice) * 1000.0
    cut = float(np.median([lap.cut_outer for lap in found["laps"]])) * 1000.0
    width = float(np.median([m.width for m in lattice])) * 1000.0
    stacked = figures["stacked"]
    cases = (
        (depth, cut, 0.0, 0.0, "As modelled", f"walls square to the roof, {clearance:.0f} clear\neach side: it must come straight on"),
        (depth, cut, 0.0, float(np.median(many)), "1   Opened: a middling lap", f"one wall leans: a gap {np.median(many) + clearance:.0f} wide\nat the face"),
        (depth, cut, 0.0, float(many.max()), "1   Opened: the worst lap", f"a gap {many.max() + clearance:.0f} wide at the face,\nbeside a member {width:.0f} wide"),
        (STACK_DEPTH_M * 1000.0, STACK_SEAT_M * 1000.0, (STACK_SEAT_M - STACK_DEPTH_M) * 1000.0, float(np.percentile(stacked, 90)), "3   Stacked: nine seats in ten",
         f"a gap of {np.percentile(stacked, 90) + clearance:.0f} or less at a seat {STACK_SEAT_M * 1000:.0f} deep;\nthe worst, {stacked.max() + clearance:.0f}"),
    )
    for k, (d, c, inner_from, opens_by, title, note) in enumerate(cases):
        _lap_section(fig.add_subplot(grid[2, k]), d, c, inner_from, width, clearance, opens_by, title, note)
    fig.text(0.03, 0.17, "One crossing cut through, all four at one scale. The outer member runs across the page; the inner one, hatched, comes toward you. The arrow is the line the outer member goes on along. The room is below.", fontsize=10.5, color=SOFT)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def stacked_members(snap, levels: dict) -> list:
    """Way 3's lattice: each lapped member made STACK_DEPTH_M deep and moved in or out of the roof to its layer."""
    middle = max(levels.values()) / 2.0
    pitch = STACK_DEPTH_M - STACK_SEAT_M
    out = []
    for m in snap.members:
        if m.id in levels:
            out.append(dataclasses.replace(m, depth=STACK_DEPTH_M, P=m.P - m.D * (levels[m.id] - middle) * pitch))
    return out


def layers_drawing(snap, found: dict, path: Path, bay_bearing_deg: float = 180.0) -> None:
    """The lattice as modelled beside way 3, over one bay: from outside and above, and from in the room looking up."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    a = np.radians(bay_bearing_deg)
    out = np.array([np.sin(a), np.cos(a), 0.0])  # from the middle of the room toward the bay
    side = np.array([np.cos(a), -np.sin(a), 0.0])

    def near(m):
        p = m.P - 3.4 * out
        return bool(np.any((np.abs(p @ side) < 3.3) & (p @ out > -2.2) & (m.P[:, 2] > 2.6)))

    kept = [m for m in snap.members if near(m)]
    frame = [m for m in kept if m.id not in found["layers"]]
    as_built = [hidden.mesh_solid(i, *snap.milled[m.id], snap.edges[m.id]) for i, m in enumerate(kept)] if snap.milled else hidden.solids(kept)
    stacked = [m for m in stacked_members(snap, found["layers"]) if near(m)]
    way3 = ([hidden.mesh_solid(i, *snap.milled[m.id], snap.edges[m.id]) for i, m in enumerate(frame)] if snap.milled else hidden.solids(frame))
    way3 += [dataclasses.replace(s, index=len(frame) + s.index) for s in hidden.solids(stacked, spacing=0.04)]
    views = (
        ("From outside and above", hidden.View(out * np.cos(np.radians(38.0)) + np.array([0.0, 0.0, np.sin(np.radians(38.0))]))),
        ("From in the room, looking up", hidden.View(-out * np.cos(np.radians(50.0)) - np.array([0.0, 0.0, np.sin(np.radians(50.0))]), up=out)),
    )
    centre = 3.6 * out + np.array([0.0, 0.0, 4.6])
    fig, axes = plt.subplots(2, 2, figsize=(16.5, 14.5), dpi=110)
    fig.subplots_adjust(left=0.02, right=0.98, top=0.93, bottom=0.02, hspace=0.1, wspace=0.03)
    fig.suptitle(f"The lattice over one bay  ·  {snap.name}", x=0.02, y=0.985, ha="left", fontsize=17, fontweight="bold", color=INK)
    top_layer = max(found["layers"].values())
    titles = (
        f"As modelled: one flush layer, {max(m.depth for m in kept if m.id in found['layers']) * 1000:.0f} deep, lapped at every crossing",
        f"3   Stacked: {top_layer + 1} layers of {STACK_DEPTH_M * 1000:.0f}, seated {STACK_SEAT_M * 1000:.0f} into each other (ends and seats not cut in this sketch)",
    )
    for row, (name, view) in enumerate(views):
        mid = view.xy(centre)
        for col, parts in enumerate((as_built, way3)):
            ax = axes[row, col]
            sheets.lines(ax, hidden.draw(parts, view, 2600), heavy=1.0, fine=0.4)
            ax.set_aspect("equal")
            ax.set_xlim(mid[0] - 2.9, mid[0] + 2.9)
            ax.set_ylim(mid[1] - 2.3, mid[1] + 2.3)
            ax.axis("off")
            ax.set_title(f"{titles[col]}\n{name}", loc="left", fontsize=11.5, color=INK)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor="white")
    plt.close(fig)


# ---- the check against the finished timbers


def solids_check(snap, found: dict) -> None:
    try:
        import bpy  # noqa: F401  (makes mathutils importable)
        from mathutils.bvhtree import BVHTree
    except ImportError:
        print("\n--solids needs Blender's Python module: pip install bpy")
        return
    if not snap.milled:
        print("\n--solids: this snapshot has no bower.glb")
        return
    trees = {key: BVHTree.FromPolygons(v.tolist(), f.tolist()) for key, (v, f) in snap.milled.items()}
    splayed = {j["id"] for j in snap.joints if "splayed" in j.get("review", "")}
    clearance = float(snap.design["timber"]["joints"].get("lap_clearance_m", 0.001))
    said, seen, out = [], [], 0
    for member, group in found["on"].items():
        if len(group) < 2:
            continue
        line, _, _ = entry.best_line(group)
        drift = max(max(abs(line @ lap.across_inner) / (line @ lap.out_inner), abs(line @ lap.across_outer) / (line @ lap.out_outer)) for lap in group)
        points, faces = snap.milled[member]
        first = None
        for t in np.arange(0.001, 0.2601, 0.001):
            moved = BVHTree.FromPolygons((points + t * line).tolist(), faces.tolist())
            if any(moved.overlap(trees[lap.inner]) for lap in group):
                first = t
                break
        if first is None:
            out += 1
        elif drift > 1e-9 and not any(lap.id in splayed for lap in group):  # a splayed lap bears on lands cut closer than the clearance
            said.append(clearance / drift)
            seen.append(first)
    said, seen = np.array(said) * 1000.0, np.array(seen) * 1000.0
    print(f"\non the finished timbers: {out} of {sum(len(g) > 1 for g in found['on'].values())} whole members come right off along their best line")
    print(f"   where a member first binds, mm along its line: the sums say {np.median(said):.0f} at the median, the timbers {np.median(seen):.0f}; timbers over sums, member by member: median {np.median(seen / said):.2f}, eight in ten between {np.percentile(seen / said, 10):.2f} and {np.percentile(seen / said, 90):.2f}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("snapshot", nargs="?", default="six-bay-radial-v3")
    parser.add_argument("--solids", action="store_true", help="check the sums against the finished timbers (needs bpy)")
    parser.add_argument("--no-drawings", action="store_true")
    args = parser.parse_args()
    snap = analysis.load(HERE.parent / "releases" / args.snapshot)
    found = measure(snap)
    if not found["laps"]:
        print(f"{snap.name} has no laps")
        return 0
    if not found["layers"]:
        print(f"{snap.name}: which member lies outside which runs in a loop, so there is no order to place them in")
        return 1
    figures = table(snap, found)
    if args.solids:
        solids_check(snap, found)
    if not args.no_drawings:
        folder = HERE / "output" / "assembly"
        plans(snap, found, figures, folder / f"{snap.name}-plans.png")
        print(f"\nwrote {folder / f'{snap.name}-plans.png'}")
        layers_drawing(snap, found, folder / f"{snap.name}-layers.png")
        print(f"wrote {folder / f'{snap.name}-layers.png'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

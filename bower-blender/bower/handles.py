"""Where a person can take hold of a timber in the live page: one handle for each anchor of each timber's centre line.

    handles(s) -> [{"line": id, "anchor": index, "at": [x, y, z], "kind": "end" | "middle"}]
    along(s)   -> {line: {"length": m, "points": [[x, y, z], ...], "width": [...], "depth": [...]}}: points down each centre line, evenly by length, with the section's width+ and depth+ ways at each,
                  so a page can say how far along a timber a click fell (for `container <id> <line>@<m>`)

Counted as the table's `nudge <line> <anchor> dx dy dz` counts them: the anchors of the line's own path as the
table reads the folder (bower/table.py, nudge), start to end from 0, in the same frame and in metres. So nudging
anchor i by d moves handle i by d and no other (tests/test_handles.py). Pure: it reads a Structure, writes nothing.
"""

from __future__ import annotations

DECIMALS = 6  # a micron: finer than any move a person makes by hand


def handles(s) -> list[dict]:
    out = []
    for line in s.lines:
        anchors = list(line.path.anchors)
        last = len(anchors) - 1
        closed = bool(getattr(line.path, "closed", False))
        for i, a in enumerate(anchors):
            out.append({"line": line.id, "anchor": i, "at": [round(float(v), DECIMALS) + 0.0 for v in a.co],
                        "kind": "end" if i in (0, last) and not closed else "middle"})
    return out


ALONG_STEP_M = 0.05  # how far apart the points down a centre line lie: a click is placed to within half of it


def along(s, step: float = ALONG_STEP_M) -> dict:
    out = {}
    for line in s.lines:
        length = float(line.path.length)
        n = max(1, int(-(-length // step)))
        stations = [line.path.station_at(length * k / n) for k in range(n + 1)]
        r = lambda v: [round(float(x), DECIMALS) + 0.0 for x in v]
        out[line.id] = {"length": round(length, DECIMALS), "points": [r(st.point) for st in stations],
                        "width": [r(st.width_axis) for st in stations], "depth": [r(st.depth_axis) for st in stations]}  # each point's width+ and depth+ ways, to say which face a click fell on
    return out


def nudge_words(line: str, anchor: int, by_m) -> str:
    """The table's move for a handle moved by `by_m` metres: "nudge B1 2 0.005 0 -0.01"."""
    return " ".join(["nudge", str(line), str(int(anchor))] + [f"{round(float(v), 4) + 0.0:g}" for v in by_m])

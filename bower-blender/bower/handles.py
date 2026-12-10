"""Where a person can take hold of a timber in the live page: one handle for each anchor of each timber's centre line.

    handles(s) -> [{"line": id, "anchor": index, "at": [x, y, z], "kind": "end" | "middle"}]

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


def nudge_words(line: str, anchor: int, by_m) -> str:
    """The table's move for a handle moved by `by_m` metres: "nudge B1 2 0.005 0 -0.01"."""
    return " ".join(["nudge", str(line), str(int(anchor))] + [f"{round(float(v), 4) + 0.0:g}" for v in by_m])

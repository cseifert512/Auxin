"""Make a costing set for a timber fabricator from a snapshot. No Blender needed.

    python scripts/costing_set.py                       six-bay-radial-v1, dated today
    python scripts/costing_set.py six-bay-meadow-v2     another snapshot
    python scripts/costing_set.py --date "4 December 2026" --previews

Reads ../releases/<snapshot>/ and changes nothing in it. Writes output/costing/<snapshot>/:

    <snapshot>-drawings.pdf      the drawing set, A3 sheets
    <snapshot>-schedule.xlsx     the part types, every member and the joints
    <snapshot>-centrelines.dxf   centre lines as splines and the members' edges, in millimetres
    <snapshot>-model.3dm         the same for Rhino, with the members as surfaces

Needs numpy, scipy and matplotlib. The xlsx, dxf and 3dm files also need openpyxl, ezdxf and
rhino3dm (pip install openpyxl ezdxf rhino3dm); each is skipped, and said to be, without its
library. What is measured and how is described at the top of costing/analysis.py.
"""
from __future__ import annotations

import argparse
import datetime
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from costing import analysis, exports, sheets  # noqa: E402

# Renders of a snapshot's model with its joints cut, where there are any, for the set's second sheet.
PICTURES = {
    "six-bay-radial-v1": [
        ("views/radial_exterior.png", "From the south"),
        ("views/radial_overhead.png", "From above"),
        ("views/radial_bay_outside.png", "One bay from outside: the arch, and the lattice housed into it"),
        ("views/radial_bay_inside.png", "From inside: half laps in the lattice, and the legs gathered at two piers"),
    ],
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("snapshot", nargs="?", default="six-bay-radial-v1")
    parser.add_argument("--date", default=None, help="the date written on the sheets (default: today)")
    parser.add_argument("--previews", action="store_true", help="also write each sheet as a PNG, for checking")
    args = parser.parse_args()
    today = datetime.date.today()
    date = args.date or f"{today.day} {today:%B %Y}"

    folder = HERE.parent / "releases" / args.snapshot
    out = HERE / "output" / "costing" / args.snapshot
    out.mkdir(parents=True, exist_ok=True)
    print(f"reading {folder}")
    snapshot = analysis.load(folder)
    print(f"  {len(snapshot.members)} members in {len(snapshot.types)} part types")

    written = exports.write(snapshot, out, date)
    pictures = [(HERE / p, caption) for p, caption in PICTURES.get(args.snapshot, []) if (HERE / p).exists()]
    previews = None
    if args.previews:
        previews = out / "previews"
        previews.mkdir(exist_ok=True)
    pdf = out / f"{args.snapshot}-drawings.pdf"
    count = sheets.build(snapshot, pdf, date, pictures, [f"{name}   {what}" for name, what in written], previews=previews)
    print(f"wrote {pdf.name}: {count} sheets, {pdf.stat().st_size / 1e6:.1f} MB")
    for name, _ in written:
        print(f"wrote {name}: {(out / name).stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()

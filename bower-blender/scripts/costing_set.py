"""Make a costing set for a timber fabricator from a snapshot. No Blender needed.

    python scripts/costing_set.py                       six-bay-radial-v3, dated today
    python scripts/costing_set.py six-bay-meadow-v2     another snapshot
    python scripts/costing_set.py --date "4 December 2026" --previews

Reads ../releases/<snapshot>/ and changes nothing in it. Writes output/costing/<snapshot>/:

    <snapshot>-drawings.pdf      the drawing set, A3 sheets
    <snapshot>-schedule.xlsx     the part types, every member and the joints
    <snapshot>-centrelines.dxf   centre lines as splines and the members' edges, in millimetres
    <snapshot>-model.3dm         the same for Rhino, with each member as a closed mesh
    <snapshot>-cad.zip           the dxf and the 3dm together, to send

Where the snapshot holds bower.glb, the line drawings, the edges and the solids are the finished
timbers in it, with their ends and joints cut. Without it each member is drawn as its section
swept along its centre line and cut square at both ends, and the set says so.

Needs numpy, scipy and matplotlib. The xlsx, dxf and 3dm files also need openpyxl, ezdxf and
rhino3dm (pip install openpyxl ezdxf rhino3dm); each is skipped, and said to be, without its
library. What is measured and how is described at the top of costing/analysis.py.
"""
from __future__ import annotations

import argparse
import datetime
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from costing import analysis, exports, sheets  # noqa: E402

# Renders of a snapshot's model with its joints cut, where there are any, for the set's second sheet.
# Each snapshot has its own: a render of one model is not put in the set of another.
PICTURES = {
    "six-bay-radial-v3": [
        ("views/radial_v3_exterior.png", "From the south"),
        ("views/radial_v3_overhead.png", "From above"),
        ("views/radial_v3_detail_arch.png", "One bay from outside: the two halves of its arch mitred at the apex, the lattice housed into it"),
        ("views/radial_v3_detail_pier.png", "Two arches at a pier: their legs mitred to each other, the legs of the lattice standing behind"),
    ],
    "six-bay-radial-v1": [
        ("views/radial_exterior.png", "From the south"),
        ("views/radial_overhead.png", "From above"),
        ("views/radial_bay_outside.png", "One bay from outside: the arch, and the lattice housed into it"),
        ("views/radial_bay_inside.png", "From inside: half laps in the lattice, and the legs gathered at two piers"),
    ],
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("snapshot", nargs="?", default="six-bay-radial-v3")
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
    cad = [name for name, _ in written if name.endswith((".dxf", ".3dm"))]
    if cad:
        bundle = out / f"{args.snapshot}-cad.zip"
        with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for name in cad:
                z.write(out / name, name)
        print(f"wrote {bundle.name}: {bundle.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()

"""Write a street building as a .glb for a three.js scene, without Blender.

    python scripts/street_glb.py design/basket_C.json out.glb [--tier full|phone]

Prints the triangles and bytes of each part. See bower/street_export.py for what the file holds.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import street, street_export  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--tier", choices=sorted(street_export.TIERS), default="full")
    args = ap.parse_args()
    began = time.time()
    data, summary = street_export.export(street.load(args.spec), args.tier)
    Path(args.out).write_bytes(data)
    print(street_export.summary_text(summary))
    print(f"wrote {args.out} in {time.time() - began:.1f} s")


if __name__ == "__main__":
    main()

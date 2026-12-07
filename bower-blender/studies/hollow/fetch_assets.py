"""Fetch the borrowed assets the hollow study uses. No Blender needed.

    python fetch_assets.py                  everything in assets.json
    python fetch_assets.py --only fern_02

The files go into ../inhabited-room/assets/polyhaven and .../rocketbox (shared with that study, not in git), by that
study's own fetcher. assets.lock.json here is rewritten with every file: source, size and MD5.
"""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("inhabited_fetch", HERE.parent / "inhabited-room" / "fetch_assets.py")
inhabited = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(inhabited)


def main(argv):
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else set()
    manifest = json.loads((HERE / "assets.json").read_text(encoding="utf-8"))
    lock = []
    inhabited.polyhaven(manifest["polyhaven"], only, lock)
    inhabited.rocketbox(manifest["rocketbox"], only, lock)
    if not only:
        (HERE / "assets.lock.json").write_text(json.dumps({"note": "Written by fetch_assets.py: every borrowed file (paths relative to studies/inhabited-room), where it came from and its hash.", "files": lock}, indent=1) + "\n", encoding="utf-8")
    print(f"{len(lock)} files, {sum(f['bytes'] for f in lock) / 1e6:.1f} MB in {inhabited.ASSETS}")


if __name__ == "__main__":
    main(sys.argv[1:])

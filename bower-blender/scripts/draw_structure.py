"""Draw a structure folder in a windowless Blender and render the views it pins.

    blender.exe --background --factory-startup --python scripts/draw_structure.py -- <structure folder> <folder for the pictures> [--prefix=<text>] [--blend=<file>]

Everything drawn comes from the folder (bower/structure.py, drawn by bower/blender_structure.py): its lines as timbers, its places
and beds as plain blocks, its feet as markers, the ground and the figure it is dressed with,
and one camera for each view. Nothing about any one form is known here, so a form drawn by
hand, by an agent or by a generator is drawn the same way once it is a structure folder.

Writes <pictures>/<prefix><view>.png for each view, the scene to --blend where one is named,
and prints one line of JSON that starts with STRUCTURE. The structure folder is only read.
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

SIZE = (1600, 1000)


def main(folder: Path, pictures: Path, prefix: str, blend: Path | None) -> dict:
    import bpy

    sys.path.insert(0, str(REPO))
    from bower import blender_scene as bs
    from bower import blender_structure, structure

    s = structure.read(folder)
    blender_structure.clear_factory_scene()
    scene = bpy.context.scene
    reports = blender_structure.draw(scene, s)

    pictures.mkdir(parents=True, exist_ok=True)
    made = bs.render_views(scene, {"views": s.views, "display": {"envelope": False}}, pictures, prefix=prefix, size=SIZE) if s.views else []
    if blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(blend), check_existing=False)
    return {
        **structure.summary(s),
        "blender": {
            "version": bpy.app.version_string,
            "every_mesh_closed": all(r["mesh_check"]["closed_manifold"] for r in reports),
            "largest_centreline_deviation_m": max(r["centreline_check"]["max_deviation_m"] or 0.0 for r in reports),
            "objects": len(bpy.data.objects),
        },
        "pictures": [Path(p).name for p in made],
    }


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    named = dict(a[2:].split("=", 1) for a in args if a.startswith("--") and "=" in a)
    plain = [a for a in args if not a.startswith("--")]
    if len(plain) != 2:
        print("STRUCTURE_FAILED give a structure folder and a folder for the pictures")
        sys.exit(1)
    try:
        # made whole first: Blender reads a path that is not whole from the top of the drive, not from here
        print("STRUCTURE " + json.dumps(main(Path(plain[0]).resolve(), Path(plain[1]).resolve(), named.get("prefix", ""), Path(named["blend"]).resolve() if "blend" in named else None)))
    except Exception as error:  # a windowless Blender would otherwise end with a clean exit code
        import traceback

        traceback.print_exc()
        print("STRUCTURE_FAILED " + repr(error))
        sys.exit(1)

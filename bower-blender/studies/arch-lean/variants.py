"""Three of the ring-tilt options developed with leaned arches: V06, V09 and V11 as they were, and three developments each.

    cd bower-blender
    python -I -B studies/arch-lean/variants.py            write every option's design.json and check it builds
    python -I -B studies/arch-lean/variants.py v06a       only these

Daniel picked V06 (the front lifts), V09 (arches rising round the ring) and V11 (opening to the front) from
studies/ring-tilt on 1 December 2026. Each development adds `arch_lean_deg` to some bays (see bower/envelope.py):
positive leans an arch out over the way in, negative leans it in over the room. Everything else is as the option it
develops. The south bay (R1.B1) is the front; the north bay (R1.B4) the back.

Writes studies/arch-lean/<id>/design.json and studies/arch-lean/variants.json, as studies/ring-tilt/variants.py does.
"""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("ring_tilt_variants", HERE.parent / "ring-tilt" / "variants.py")
RT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RT)

PICKED = {vid: changes for vid, _, _, _, changes in RT.VARIANTS if vid in ("v06", "v09", "v11")}
TITLES = {vid: (title, detail) for vid, _, title, detail, _ in RT.VARIANTS}
RING = ["R1.B1", "R1.B2", "R1.B3", "R1.B4", "R1.B5", "R1.B6"]


def lean(**by_bay):
    """Arch leans in degrees by bay number: lean(B1=12, B4=-8)."""

    def change(room):
        for key, deg in by_bay.items():
            RT.T.get_bay(room, "R1." + key)["arch_lean_deg"] = deg

    return change


def lean_all(deg):
    return lean(**{bay.split(".")[1]: deg for bay in RING})


VARIANTS = [
    ("v06", "as picked", *TITLES["v06"], PICKED["v06"]),
    ("v06a", "arch lean", "V06 with a porch: the front arch leans out 12 degrees", "Its apex reaches 0.7 m out over the way in.", PICKED["v06"] + [lean(B1=12)]),
    ("v06b", "arch lean", "V06 leaning forward: front arch out 12, back arch in 8 degrees", "The whole room tips toward the entrance, the way the rings already do.", PICKED["v06"] + [lean(B1=12, B4=-8)]),
    ("v06c", "arch lean", "V06 opening its front half: the three front arches out 8 degrees", "The two arches either side of the front lean out with it; the back three stay upright.", PICKED["v06"] + [lean(B1=8, B2=8, B6=8)]),
    ("v09", "as picked", *TITLES["v09"], PICKED["v09"]),
    ("v09a", "arch lean", "V09 with every arch leaning out 8 degrees", "A wider, more open ring of arches round the same climb.", PICKED["v09"] + [lean_all(8)]),
    ("v09b", "arch lean", "V09 with the lean following the climb: lowest arch in 6, tallest out 12 degrees", "Each arch leans 3.6 degrees further out than the one before it.", PICKED["v09"] + [lean(B1=-6.0, B2=-2.4, B3=1.2, B4=4.8, B5=8.4, B6=12.0)]),
    ("v09c", "arch lean", "V09 with one porch at the top of the climb: the tallest arch out 15 degrees", "Only the 5.5 m arch leans; the rest stand upright.", PICKED["v09"] + [lean(B6=15)]),
    ("v11", "as picked", *TITLES["v11"], PICKED["v11"]),
    ("v11a", "arch lean", "V11 with a deep porch: the 6.0 m front arch leans out 15 degrees", "It reaches 1.1 m out over the way in.", PICKED["v11"] + [lean(B1=15)]),
    ("v11b", "arch lean", "V11 drawn together: front arch out 15, back arch in 8, back sides in 5 degrees", "The low back closes over the room as the front opens.", PICKED["v11"] + [lean(B1=15, B4=-8, B3=-5, B5=-5)]),
    ("v11c", "arch lean", "V11 as a hood: the 6.0 m front arch leans in 10 degrees", "The tall front arch bows over the way in instead of opening it.", PICKED["v11"] + [lean(B1=-10)]),
]


def main(only) -> None:
    record_path = HERE / "variants.json"
    record = json.loads(record_path.read_text(encoding="utf-8")) if record_path.exists() else {}
    for vid, band, title, detail, changes in VARIANTS:
        if only and vid not in only:
            continue
        entry = {"band": band, "title": title, "detail": detail}
        try:
            design = RT.base()
            for change in changes:
                change(design["rooms"][0])
            design["note"] = f"Arch-lean study {vid}: {title}. {detail} " + design["note"].replace("Ring-tilt study:", "From the ring-tilt study:")
            RT.T.validate(design)
            folder = HERE / vid
            folder.mkdir(exist_ok=True)
            (folder / "design.json").write_text(json.dumps(design, indent=2) + "\n", encoding="utf-8", newline="\n")
            entry["build"] = RT.check(design)
        except Exception as error:  # an option that cannot be built is reported, not hidden
            entry["error"] = f"{type(error).__name__}: {error}"
        record[vid] = entry
        found = entry.get("build", {})
        print(vid, entry.get("error") or f"{found['members']} members, {found['joints']['joints']} joints, {found['joints_to_review']} to review, {len(found['collisions'])} collisions")
    order = [v[0] for v in VARIANTS]
    record_path.write_text(json.dumps({k: record[k] for k in order if k in record}, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(set(sys.argv[1:]))

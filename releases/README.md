# Snapshots

This folder is at the top of the repository. `bower-blender` writes it and
`drawings-in-code` reads it in place, so there is one copy of each snapshot.

Each folder here is one named, frozen copy of the generated model, for other
work (drawings, the plant simulator) to build on while the geometry keeps
changing. A snapshot is never edited or overwritten: a refined model is a new
snapshot under a new name.

| Snapshot | Date | What it is |
|---|---|---|
| `six-bay-v1` | 2026-11-14 | One six-bay room, every joint milled. Source commit `342d327`, tag `model/six-bay-v1`. |
| `six-bay-radial-v1` | 2026-11-14 | The same room set out regularly: piers on one 6.2 m circle about the crown, equal bays, one apex height (4.6 m), so every bay is the same and each is its own mirror image. From `design/six_bay_radial.json`. Made on `5ee3b94` plus work not yet committed; not tagged yet. |
| `six-bay-radial-v2` | 2026-11-14 | The same room, centre lines unchanged, with 18 of its 390 cross laps cut splayed: the laps a grown planting showed a clinging plant gets to (`bower-blender` README, "Joints the plants reach"). The joint schedule notes those 18, and 4 housings that still want a detail. Every member is milled and closed. One of the 18 does not come out clean (`R1.fine.ccw.08` with `R1.B3.hoop1`: the two still overlap by 1.8 mm at the closer fit), beside the six laps that were already not clean in v1. Made in a windowless Blender on `17eff3e` plus the scripts that made it; not tagged. |
| `six-bay-radial-v3` | 2026-12-04 | The room of `six-bay-radial-v2`, with the same members, sections and 631 joints, and its curves made fair: no member's bend steps from one radius to another, round the closed rings as well, and no section turns at a rate that steps, which had creased the edges of a hoop by up to 9 degrees (`bower-blender` README, "Fair curves"). Legs are exactly straight to a knee 0.8 m below the pier's top, and an arch's bend grows over 0.3 m where its leg ends. Centre lines have moved, by up to 16 mm in a hoop where it turns into its leg and by under 7 mm elsewhere, so this is a new model and not v2 redrawn: tightest radii 0.99 m (hoop), 1.04 m (rib), 1.63 m (arch). The two laps on a ring's seam are scheduled at their true 0.2 m. Meshes are swept at 40 mm stations in place of 80, and every lap comes out clean, the one v2 names included. Every member is milled and closed, no collisions. Made with Blender 5.3.0 as a Python module (see Making one), source commit `044133d`, tag `model/six-bay-radial-v3`. The costing set is made from this one. |
| `six-bay-radial-open-pier` | 2026-11-14 | A study, not a design that has been chosen: the room of `six-bay-radial-v1` with the ring that the lattice's legs stand on at each pier opened to 1.2 m, so that the plants at a pier stand further apart. It exists so that the drawings can show that room; its joints are as v1 cuts them. Every member is milled and closed; 18 laps do not come out clean. Made in a windowless Blender on `1788fd0` from the design the trial of it was grown on; not tagged. |
| `six-bay-meadow-v1` | 2026-11-15 | The opened-pier room standing on sloping ground: a site that falls 1 in 25, with each pier's legs cut to that pier's own level (`foot_z_m`, 0 to 0.48 m below the highest pier), so no platform is levelled for it. Nothing above the feet has moved; seven hoops are long enough to gain a scarf (620 joints). From `design/six_bay_meadow.json`, source commit `45d6fd8`, tag `model/six-bay-meadow-v1`. For `bower-blender/studies/inhabited-room/`, where its site is. |
| `six-bay-meadow-v2` | 2026-11-15 | The same room on the same sloping ground with slimmer arches, 180 by 300 mm in place of 260 by 400, so that they read as kin to the lattice they carry: the arches go from 45% of the timber to 30% (13.7 m3 in all, from 17.4). The same 620 joints, meshes closed, no collisions. A provisional section, not an engineered one. From `design/six_bay_meadow.json`, source commit `146c23a`, tag `model/six-bay-meadow-v2`. The inhabited-room study and its grown run use this one. |
| `crossed-willows-v1` | 2026-12-08 | A structure folder, not an export of the room: an example of a tree trained along the timber (`bower-blender` README, "Trees trained along the timber"). Two lattice ribs, 80 by 220 mm, that cross flush in one layer, each on a foot; a white willow (`salix-alba`, 30 mm stock, 3.5 m long, three years old, not cut) in a bed at each foot, trained along the outer face of its rib to reach 80 mm by year 10, a target nobody has sized; phases y0, y3, y5 and y10; and one bond where the two stems cross, crossed, tied, bark left, planned held by y0, grown over by y5 and tested by y10. The ribs were drawn in Python and everything else put with the table's moves (`python -m bower.table`). Not a design anyone has chosen. |

## What a snapshot holds

| File | For |
|---|---|
| `bower.blend` | Linking into another Blender file. Holds the generated collections only. |
| `bower.glb` | Any other tool. The timber meshes with their joints milled; glTF, so metres and +Y up. |
| `centrelines.json` | Per member: ID, family, section, sampled centreline and section direction, exact Bezier. Metres, Z up, Y north. |
| `members.csv`, `joints.csv` | The schedules. |
| `design.json` | The parameters the snapshot was generated from. |
| `manifest.json` | Name, source commit, counts, the checks at export, and a hash of every file. |

A structure folder (`bower-blender/bower/structure.py`) is frozen here too, by
`python -m bower.table freeze`. It holds `structure.json`, which carries the hash of its
timber, and `centrelines.json`, with each anchor's facing and each end's cut
as well; and `record.jsonl`, what was seen or measured, where there is one.
It has no `bower.blend`, `bower.glb` or manifest. Read it with
`python -m bower.structure <folder>`.

Everything is keyed by member ID (`R1.rib.ccw.03`, `R1.B2.arch.L`, ...). IDs
are persistent, so work attached to a member carries over to a later snapshot.

`centrelines.json` is this project's own neutral format. It is not the plant
simulator's input format.

The geometry is concept geometry: sections, joint depths and clearances are
provisional, and nothing in a snapshot is a structural, fabrication or
horticultural check.

## Using one in Blender

File > Link, choose the snapshot's `bower.blend`, open `Collection`, and link:

- `21_PRIMARY_MESHES` for the timber,
- `20_PRIMARY_CENTERLINES` for the centreline curves,
- `70_CAMERAS` for the view cameras, or
- `BOWER_V1` for everything generated.

Linked data stays tied to the file it came from and cannot be edited by
accident. Put your own work (people, plants, annotation, lighting) in your own
file around it.

## Moving to a newer snapshot

In the file that links it: Outliner > Blender File view > right-click the
library > Relocate, and pick the new snapshot's `bower.blend`. Everything
linked follows, and anything parented or keyed to a member by name stays with
it. The old snapshot stays here, so earlier drawings still open as they were.

## Making one

In Blender, with the building model's scene:

```python
import runpy
runpy.run_path(r"C:\BOWER\Auxin\bower-blender\scripts\export_snapshot.py")["main"]("eight-bay-v1", commit="<git commit>")
```

The script rebuilds the scene from `design.json` first, so a snapshot is what
the source generates. Then commit the folder and tag it `model/<name>`.

Without a window, `scripts/export_headless.py` does the same and writes how it
went to `bower-blender/output/export_<name>.log`:

```bash
blender --background --factory-startup --python scripts/export_headless.py -- <name> <design file> <git commit>
```

It needs Blender's Python and not the application. Where Blender is not
installed, its module from PyPI will do, in an environment of its own outside the repository
(`six-bay-radial-v3` was made this way, with `bpy` 5.3.0 on Python 3.13):

```bash
python -m venv ~/bpy-env && ~/bpy-env/Scripts/pip install bpy==5.3.0
cd bower-blender && ~/bpy-env/Scripts/python scripts/export_headless.py -- <name> <design file> <git commit>
```

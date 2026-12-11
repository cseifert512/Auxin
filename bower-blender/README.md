# Bower V1

A procedural model of a Bower: rooms, bays and crowns are edited as a small plan
graph, and the architectural envelope and the primary timber are regenerated
from it. The brief is in
`Bower_Claude_Blender_Handoff/Bower_Blender_Claude_Handoff/BOWER_V1_CLAUDE_HANDOFF.md`.

Status: Gate 4. `design.json` is one room, eight bays as it stands, with its
primary timber and every joint milled, and it can be worked on from a panel in
Blender with sliders and live handles (`scripts/panel.py`). The same code also builds a long hall, a
room whose crown is a line instead of a point (`views/gate2_hall.jpg`), and
rooms joined to each other through a shared arch: `design/two_rooms.json` is
the first pair (`views/gate3_rooms.jpg`). The earlier six-bay model is frozen
as the snapshot `../releases/six-bay-v1`. No planting. Dimensions, sections and clearances are provisional concept
values; nothing here is a structural, fabrication or horticultural check.

## Working on the model in Blender

The panel is how the model is played with. Open it once per Blender session:

```python
import runpy
runpy.run_path(r"C:\BOWER\Auxin\bower-blender\scripts\panel.py")["main"]()
```

then press N in the 3D viewport and choose the **Bower** tab
(`views/gate4_panel.png`).

| In the panel | What it does |
|---|---|
| Crown | sliders for the crown ring's height and radius, the lantern's radius and base height, the slope the crown arrives at its ring with, and the spine's length (0 is a round room; drag it out and the room becomes a hall) |
| Room | sliders for the room's radius, its number of bays, the height of all its arches together and the height of its piers |
| Lattice | sliders for ribs per hand, the ribs' lean and the number of hoops |
| Handles | drag the empties in the viewport: a pier (cube), an apex (small sphere) or a crown (large sphere, up and down for its height). Select an apex handle to split or remove its bay, or to grow a new room out of it |
| Room chooser | with more than one room, which room the sliders act on |
| Undo, Save, Revert | undo steps back through changes made in the panel; Save writes the working design to the design file; Revert reads the file again |

It runs at three speeds. While a slider or a handle is moving, the room's
boundary curves (arches, crown ring, ridges) follow at once. A moment after it
stops, all the timber is rebuilt as a draft: swept from its centrelines, with
no joints cut and nothing checked, in about three seconds for one room. **Mill
joints** builds it in full, every joint cut and every check run, in about a
minute, and reports what it found.

Every change goes through the same operations and checks as a hand edit of the
design file. One that would give an invalid design is refused: the panel says
why, the slider goes back, and a handle dragged too far is put back where it
was. The panel works on a copy of the design kept in the scene; nothing is
written to the design file until Save. A slider that cannot be used on a room
(a joined room's bay count, for one) is greyed out with the reason under it.

Use the panel's Undo rather than Ctrl+Z, which does not know about the design.
If the scene ever looks out of step with the sliders, Rebuild draft puts it
right.

## Source of truth

`design.json` holds the authored design: rooms, piers, bays, crown, shape
parameters, timber sections and rules, sampling densities, view cameras.
Everything in Blender is generated from it and can be deleted and rebuilt.
Units are metres, Z up, Y north.

Three levels, each generated from the one before:

| Level | Module | What it holds |
|---|---|---|
| A, topology | `bower/topology.py` | piers, bays, crown (a point or a spine), the number of bays, persistent IDs, edit operations |
| B, envelope | `bower/envelope.py` | the roof as one smooth surface: pointed arches at the rim, a canopy that gathers onto each pier, a lantern at the centre (a guide surface, hidden by default) |
| C, members | `bower/timber.py` | arches that are the roof's edge, hoops inside them, a flush lattice of spiralling ribs in tiers, a crown ring, and piers that are bundles of the legs of those members |
| C, joints | `bower/joints.py` | every joint between those members, the cut it makes in each, and the volume to mill out: laps, housings, mitres, seats, splices, bases |

## Round rooms and long rooms

Everything in a roof is placed by two coordinates: its bearing round the crown
and its distance from the crown. `bower/spine.py` supplies them. Round a crown
that is a point they are an angle and a radius. Give the crown a `spine_m` (two
plan points) and they wrap round that line instead: distance is measured to the
nearest point of the spine, and bearing runs once round it, as an angle round
each end and as a length along each side. The roof, the lattice, the crown ring
and the joints are written in those two coordinates only, so the same code
makes a round room or a hall with two straight sides and two round ends. Ribs
that spiral round a point run straight, as a diagonal grid, beside a spine.

A point crown is the special case of a spine with no length: a spine a micron
long gives the round room back to within five microns
(`tests/test_spine.py`).

## Joined rooms

Rooms are joined through a bay. `design["connections"]` pairs a bay of one room
with a bay of another, and the two are then the same opening seen from either
side, a portal: they stand on the same two piers and have one apex and one
arch. Each room keeps its own ring, crown, roof and IDs, so each is edited as
before; a shared pier has an ID in each room and moves in both.

`topology.add_room_from_bay(design, bay_id, bays=6, radius_m=...)` grows a new
room out of an open bay: its ring runs through the bay's two piers and round a
circle on the bay's outer side. `topology.remove_room` takes one away again and
leaves the other exactly as it was.

| What | How it is resolved |
|---|---|
| The shared arch | built once, by the room whose bay the connection names first; the lattice of both rooms is housed into it, one room into each face; each room keeps its own hoops inside it |
| A shared pier | three arch legs meet there and are mitred into one trunk, each leg keeping what lies nearer its own arch; each room's legs stand in its own angle between them |
| The two roofs | meet on the shared arch, in a fold along it, as two vaults meet at the arch between them. They are not smoothed into one surface; `envelope.check_connections` reports the fold |
| Joints and checks | found, milled and checked for the two rooms together, since they share members |
| The first room | its members are unchanged by the join, by resizing the second room and by moving its crown: only the shared arch gains joints |

A room joined to another cannot have its whole ring laid out afresh (its bay
count is changed with `add_bay` / `remove_bay`), except a room made by
`add_room_from_bay`, whose layout is a circle through its portal and can be
resized or recounted. Two rooms that overlap, or meet anywhere but on one
shared bay, are not handled.

## The timber generator

`bower/timber.py` is a small engine: one generator builds the arches, one builds
the lattice, and they share the piers. Each is chosen by name in `design.json`
and takes its own parameters, so the timber can be shifted a long way without
touching code. A new arrangement is a new generator class added to the
registry.

| `design.json` | Options | What it changes |
|---|---|---|
| `rooms[].layout.bays` | whole number, 3 or more | how many bays the room has. Change it and the next `generate.py` lays the ring out afresh on the room's present outline (same size, outline and apex heights; narrower or wider bays), keeps IDs where it can, and writes the new ring back to `design.json`. `layout.bay_weights` are the bays' relative widths. |
| `rooms[].layout.outline` | `radius_m`, `stretch`, `stretch_bearing_deg`, `taper`, `lobes`, `lobe_depth`, `centre_m` | the plan outline the piers stand on: round, oval, egg-shaped or lobed. Without it the ring keeps the outline it has. A pier moved by hand afterwards stays where it is put, and the layout then keeps only the bay count. Round a spine the outline is set off from the spine by `radius_m` (two straight sides, two round ends), the bays share out its length, and `first_pier_turn` (0 to 1) says how far round the first pier stands. |
| `connections` | list of `{id, bays: [bay, bay]}` | the bays through which rooms are joined: see Joined rooms. Made by `add_room_from_bay`; the two bays have the type `portal`. |
| `rooms[].layout.outline` in a joined room | `radius_m`, `through` (a connection ID) | the ring of a room grown out of a bay: a circle of that radius through the two piers of its portal. Change the radius (or `layout.bays`) and the next `generate.py` lays the room out afresh; the portal stays where it is and the crown moves with the circle's centre. |
| `rooms[].timber` | `lattice`, `arches`, `piers` | a room's own values for its lattice, hoops and piers, laid over the design's (a smaller room wants fewer ribs). Sections, joints and the arch type belong to the whole design. |
| `rooms[].crown.spine_m` | two plan points | draws the crown out into a straight line between them, for a long room; `centre_m` is its middle. Leave it out for a round room. The ring has to be laid out to suit (`layout.outline`), since every pier must stand clear of the lantern all the way along. |
| `rooms[].layout.apex_heights_m` | one height, or a list used in turn | the bays' apex heights, set from the layout instead of bay by bay |
| `rooms[].crown.section` | `base_slope_deg`, `top_slope_deg`, `fullness` | the shape of the crown between its base ring and its top ring. With the crown's `radius_m` and `height_m` this makes a lantern (the default), a flared basket (top slope over 90), a dome (steep base, level top), a flat ring round an open oculus (height equal to the lantern base height), or a trunk that comes down to the floor (height 0, top slope -90). |
| `timber.arches.type` | `edge`, `paired`, `none` | `edge`: one arch per bay on the roof's edge, the lattice housed into it. `paired`: the earlier light arch on the edge with a heavier one standing proud. |
| `timber.arches.hoops_m`, `hoop_nudge_m` | list of distances | hoops following each arch inside it, lying in the roof, each one member from pier to pier; empty for none |
| `timber.arches.ease_m` | metres (0.3) | the length over which an arch's bend grows from nothing where its straight leg ends, so that the leg does not give way to the arch's radius at one point. It costs a little radius: the tightest of `six-bay-radial-v3`'s arches is 1.63 m. |
| `timber.lattice.type` | `spiral`, `none` | the lattice generator |
| `timber.lattice.lean_deg`, `lean_top_deg`, `lean_rim_deg` | degrees | the angle ribs hold to the roof's meridians, and optionally the angle they straighten to at the crown and turn to by the arches |
| `timber.lattice.land_square_m`, `land_gap_m` | metres | within this distance of an arch a rib turns to meet it squarely (0 lets it hold its course), and neighbouring feet are kept this far apart along the arch |
| `timber.lattice.pair_gap_m` | metres | the two ribs that reach one point of the crown ring arrive side by side this far apart |
| `timber.lattice.ribs_per_family` | count | ribs of each hand per tier, evenly spaced along the crown ring (a long room has a longer ring and wants more) |
| `timber.lattice.tiers` | list | each tier is a family with its own section, starting at the top ring, part-way up the lantern or at a ring on the canopy |
| `timber.lattice.gather_m` | metres | ribs passing nearer than this to a pier are drawn into it and stand on the floor as legs |
| `timber.piers` | `legs`, `gap_m`, `ring_radius_m`, `knee_drop_m` | whether gathered ribs become legs, how tightly the legs of a pier are packed, and how far below the pier's top a leg stops being straight and starts to turn into the roof. Without `knee_drop_m` each leg's knee is as far down as its first run in the roof is long; a longer drop gives the corner more room, up to a point (`design/six_bay_radial.json` has 0.8 m, which takes its tightest hoop from a radius of 0.76 m to 0.99 m). |
| `timber.crown` | `seat_m` | how far the heads of the ribs are let into the crown ring |
| `timber.joints` | `lap_order`, `lap_clearance_m`, `housing_depth_m`, `max_piece_length_m`, `cut_meshes`, `solver` | which member of a lap is notched on which face, clearances and depths, where long members are spliced, and how joints are cut into the meshes: `milled` (every joint, by boolean), `notches` (laps only, stepped into the sweep) or `none` |
| `timber.sections_m` | width, depth per family | every family's section; the lattice families share one depth so that they lie flush |

Shape parameters under each room's `shape` (arch profile, canopy, pier funnel,
lantern) reshape the roof surface that all of the above lies in.

### Fair curves

A bent timber cannot change from one radius to another at a point, so no centre
line here does. Every member's centre line is drawn through its points the way a
batten would lie through them (`centreline.fair`): its bend changes gradually
all the way along, round a closed ring as well, and across the point where the
ring's curve starts and ends. A leg is exactly straight from the floor to its
knee, and its bend grows from nothing there. The way a section turns along its
member is faired in the same way, over the member's length; before, it turned
at one steady rate between two anchors and at another after, which put a crease
of up to 9 degrees across the edges of a hoop.

`tests/test_radial.py` holds a design to this: no step in any member's bend at
a join (under 0.000001 per metre), no crease in any edge (under 0.1 degrees),
every leg straight. A snapshot stores its curves rounded to 0.01 mm, which
leaves steps of up to 0.002 per metre in the files of `six-bay-radial-v3`:
nothing a timber could show. Before, a rib of `six-bay-radial-v1` was scheduled
at a radius of 0.68 m that it held for under 40 mm of its 6.5 m. The tightest
radii are now real ones: 0.99 m in a hoop 220 mm deep, 1.04 m in a rib. Whether
those can be bent is the fabricator's to say.

## Joints

`bower/joints.py` derives the joints from the members, so they regenerate with
them. Each joint names its two members, where it is, the angle they meet at and
one cut per member, set out along that member's own centreline: station, face,
length, depth and skew. Where two lattice members cross, both are notched to
half their depth; `lap_order` fixes which goes in first and is notched on its
outer face. Where a member is crossed on both faces at one place it keeps the
middle third of its depth, and those two laps are a third deep.

Members are milled by robot, so each joint is cut as the true shape of what it
receives. With `cut_meshes` set to `milled`, every lap, housing, seat and pier
mitre comes with a cutter: the mating member's own volume, a clearance larger,
on the cut side of the plane the two meet on. Lap walls follow the other
member's sides as they turn, a pocket is the shape of the end it takes, and a
shallow crossing becomes a long lap. Blender subtracts the cutters from each
member, so `TM_<id>` shows the piece as it would be machined, and the build
then measures how deeply any two members still overlap. `notches` is the
earlier, simpler model, kept as an option: flat-walled lap notches only.

A joint that still needs a detail of its own is not hidden: its `review` column
says why (two members running alongside each other, or four meeting at one
place). Depths and clearances are provisional concept values. This sets joints
out and cuts them; it does not prove them structurally.

### Joints the plants reach

A grown planting says which joints a plant that clings to the timber gets to
unaided, by the joints' own IDs, in how many of the runs and how soon. The
drawings write that list (`../drawings-in-code/scenes/<snapshot>/joints-reached.json`)
and one command copies it into the design, with where it came from:

```bash
python scripts/take_findings.py        # six-bay-radial-v1 into design/six_bay_radial.json
```

It lands in `timber.joints.reached_by_plants`. The design is the source, so a
snapshot made from it says what it was told. Each joint named is noted in the
schedule's `review` column ("a clinging plant reaches this joint in 3 of 3
grown runs, first in year 5"), and the summary counts them as
`reached_by_plants`. A design that has changed so that a named joint is gone is
refused: the planting is to be grown again on it.

What is done about them is `timber.joints.plant_detail`. With `type` set to
`splayed`, a lap among them is cut differently, and here is why. A plant that
clings travels along a face of a member, and at these joints three quarters of
its stem lies on the members' sides. Where another member crosses, the gap
between that member's side and the wall of the notch it sits in is a straight
continuation of the face the stem is on: a slot as wide as the clearance (3 mm)
and as deep as the lap (110 mm). A stem that goes in is held on both sides and
thickens there.

So the wall is not left parallel. It keeps a short land at the middle of the
member's width (`land_m`, 30 mm), cut close (`clearance_m`, 0.5 mm), which is
all the two parts bear on. Either side of the land the wall turns away from the
crossing member, by `mouth_m` (40 mm) where it meets the member's side. What
was a slot is an open pocket: a stem lies in it in the light, has room to
thicken, and can be seen and cut; at the land there is nothing it can get into.
A short land is also what lets the lap be cut close at all: 613 laps keep
their 3 mm for going together, and 18 give it up.

Each lap gains eight openings, four in each member (`_splays` in
`bower/joints.py`). `design/six_bay_radial.json` carries the 22 joints found on
`six-bay-radial-v1`: 18 are laps and are cut this way; 4 are housings into an
arch and still want a detail of their own. `scripts/joint_detail.py`, run in a
windowless Blender, mills the two members of one joint both ways and writes
what is left of each for the drawings; both come out as closed meshes.

The sizes are provisional design assumptions. The mouth is about four times the
thickest stem the three runs put at any of these joints after ten years
(10 mm); a stem goes on thickening after that, and how far is not in the plant
library. Nobody has checked what the openings do to the strength of a lap. The
whole room has not been rebuilt with them, and no snapshot holds them.

## Training lines

`bower/lines.py` strings thin steel cables on the timber for plants to climb. A
line belongs to one member: it runs along that member's centreline, a set gap
off one face of its section, on standoffs fixed into the member. So it has the
member's curve and no direction the timber does not have. Lines are derived
from the members and their joints and regenerate with them. A design without
`timber.training_lines` has none.

| `timber.training_lines` | Options | What it changes |
|---|---|---|
| `carry` | `grounded`, `all`, `none` | which members carry a line. `grounded`: every member of `families` that stands on the floor, so that a plant has one timber from the soil upward |
| `families`, `members`, `without` | families; member IDs | the families that may carry a line (the lattice's, by default: not the arches); members that carry one whatever `carry` says; members that carry none |
| `face` | `outer`, `inner` | the face the line stands off: the roof's upper side, or the room's |
| `gap_m`, `cable_diameter_m` | metres | from that face to the middle of the cable, and the cable |
| `standoff_spacing_m`, `standoff_sag_m` | metres | the furthest apart two standoffs stand, and how far the cable, which is straight between two, may stray from the member's curve: on a bend they stand closer |
| `clear_m` | metres | a line keeps this far from every other member; where it cannot, it is cut back and the schedule says why |
| `foot_clear_m`, `end_clear_m` | metres | how far above the floor a line starts, and how far short of any other end of its member it stops |
| `foot_gap_m`, `foot_taper_m` | metres | optional. The gap at the foot of a member that stands on the floor, and the length of the member over which the cable comes in from it to `gap_m`. For a stem that grows thick: held this far off, it cannot bear on the timber or work into a joint. Left out, the gap is `gap_m` all the way |

What is written: one curve per line, `LN_<member>.line`, in `40_CABLES`, with
the cable and its standoffs at their true size; `output/line_schedule.csv`, one
row per line (where it starts and ends, at which pier, its length, its
standoffs, the nearest other member); and one `standoff` row per hole in
`output/joint_schedule.csv`, set out like any other cut: station along the
member, face, diameter, depth.

The lattice is flush, so a line passes over every member that crosses its own
by the gap. `lines.check_lines` measures every cable against every member, and
`scripts/training_lines.py` measures them again in Blender against the meshes
as milled.

Known limits, none of them hidden:

- At a pier the legs stand in a tight arc behind the two arch legs, and a leg's
  outer face looks at those arch legs. A line on the outer face therefore
  starts inside the pier, in the pocket between the legs and the arches
  (`views/lines_pier_foot.png`): clear of the timber, but not where a plant can
  be put. `foot_clear_m` starts the lines higher; `face: inner` puts them on
  the room's side all the way up. Running a line up the room's side of a leg
  and over to the outer face above the pier is not built.
- Two lines whose members cross are strung at one height and touch where they
  cross. Which goes over is left to the site.
- A standoff is kept out of a lap cut in the face it is fixed to, where that
  face belongs to the crossing member. On a bend that leaves no other place a
  few stand in one; their rows in the joint schedule say so.
- End fittings and tensioners are not modelled.
- Lines are not in snapshots: `bower/snapshot.py` is unchanged.
- `build_design` on its own (the panel's rebuilds, the gate scripts) does not
  string lines, and clears those of the rooms it rebuilds. `scripts/generate.py`
  strings them.

## The ground at a pier

A draft, at one pier (`R1.P6`). `bower/ground.py` sets out what shares the
ground where the building comes down: a plant's roots, the footing the legs
stand on, and the plant's way up to its training lines. Nothing in it moves a
member; where the ground cannot be shared it says so, for the pier to be
changed or the plant moved. A design without a `ground` block has none.

| `ground` | What it is |
|---|---|
| `root_zones` | authored, as piers are: `{id, position_m, radius_m, depth_m, plant, needs_soil_m3}`, a cylinder of soil kept for one plant. `plant` and `needs_soil_m3` are the plant side's to say and are only carried here: a zone with less soil than it is said to need is marked for review. `ground.beside_pier(...)` gives the zones to author outside a pier's arch legs. |
| `footings` | generated, one under every pier, of the `type` named. `piles`: screw piles under a steel cap the feet stand on. The cap is lifted clear of the soil, so the ground stays open under the whole pier and a root zone loses only a sleeve of soil round each shaft. Piles cannot stand as close as the feet do, so they stand in a ring, `spacing_m` apart: as few as leave no foot further than `reach_m` from one, never fewer than `least`, and `plant_clear_m` from any plant; the cap reaches out to a pile that stands outside the feet. `pad`: the earlier model, kept as an option: a solid pad, the outline of the feet grown by `margin_m`, cut back beside a root zone but never to less than `least_m` beyond a foot; where that stops it, the zone loses ground and both say so. |
| `feeders` | generated: two cables on the arch leg nearest each zone, set out as training lines are. One stands off the leg's exterior face from the floor; the other stands off the arch's back, which is free only where the pier's two arches have parted (about 2.4 m up). They run side by side for `overlap_m`, so a shoot is led round one corner of the arch. |
| hand-overs | measured: from the feeder on the arch's back to each training line that starts at that pier, the shortest straight tie that passes clear of the timber, no longer than `feeders.reach_m`. Where a gardener leads a shoot across; nothing is built there. |
| entrances | measured: the clear way through each open bay, between its arch legs and between the root zones beside them; narrower than `entrances.least_m` is marked for review. |

What is written: `RS_<zone>` empties and `RZ_<zone>` soil drums in
`50_PLANTING_POINTS`, `FT_<pier>` caps (or pads) and `PL_<pier>` piles in
`45_FOOTINGS`, `HO_<pier>` ties (green) at a planted pier, the feeders with
the other lines in `40_CABLES` and in the line and joint schedules, and
`output/root_schedule.csv`. Under a cap on piles the soil lies below the feet,
so the soil drums and the piles are under the scene's ground disc: hide
`CTX_ground` to see them.

What the draft shows at `R1.P6`, and what it leaves open:

- A plant rooted outside reaches every training line that starts at the pier,
  but only above head height: the hand-overs fall between 2.8 and 3.6 m up.
  Below that the training lines are behind the arch legs, so about 3 m of each
  of them is cable no plant from outside can use.
- On screw piles the ground is no longer tight. Three piles 0.9 m apart carry
  each pier under a cap hardly larger than the feet, and a root zone 0.4 m
  from its feeder keeps 97% of its ground. A pad at that distance takes 9% and
  cannot be cut back far enough; it needs the zone 0.65 m away.
- Lifting the cap clear of the soil puts the soil at a pier 0.3 m below the
  feet (`feet_above_soil_m`). Whether that means the feet are raised above the
  ground all round, or each pier stands in a sunken bed, is not decided: the
  model only puts the root zones at that level.
- Two zones beside a pier take 0.3 m off the way through each bay beside it.
- No foundation has been designed or sized. The number of piles follows from
  where the feet stand, not from any load; the outward push of the arches on
  slender piles in soft planting soil is not looked at; nothing is known of
  the soil; and root zones are not in snapshots.

## A room on sloping ground

A room is generated standing on one level, `floor_z_m`. A pier may give
`foot_z_m`, lower than that: every member that stands at that pier then runs
on, straight along the way it already stands, until its foot is at that level
(`on_their_own_ground` in `bower/timber.py`). Nothing else moves, no member is
shortened, and a room that names no foot levels is built exactly as before.

```json
"piers": [{"id": "R1.P6", "position_m": [-6.2, 0.0], "foot_z_m": -0.479}]
```

`bower/floor.py` is the level the members stand at: one number on level
ground, as it always was, and each pier's own on a slope. Base joints,
training lines, feeders, footings and root zones are all found and set out
from it, so each sits at its own pier's level.

`design/six_bay_meadow.json` is the six-bay radial room with opened piers on
ground that falls 1 in 25, for `studies/inhabited-room/`.

What this does not do:

- The floor itself is not generated: the ground a room stands on is authored
  in a study, and the design only carries each pier's level.
- A longer leg can take a member past `max_piece_length_m`, and then it is
  spliced once more: on the meadow design, seven hoops gain a scarf.
- Piers that two joined rooms share must be given the same `foot_z_m` in both.
- Hand-overs and the upper pieces of a cut-back line stay where they were on
  the roof, so they are higher above ground that has fallen away.

## A tour of forms

`scripts/tour_states.py <tour.json>` builds every state between a list of forms of one room, for a drawing
that moves through them (`drawings-in-code`, "A turn through the forms"). A form sets some controls of
`bower/controls.py`; between two forms each control moves in a straight line. No Blender, about four seconds a
state. It writes `states.json` beside the tour's description and a trial building under `../releases/trial-tour-*`
for each form, for a planting to be grown on. Git ignores both.

Each state carries its own joints, so that a drawing cuts every form where that form's members cross and not
where a snapshot's did: the laps `bower/joints.py` sets out (which two members, where along each, which is cut on
its outer face, how deep) and the planes each member's ends are cut to. The drawing builds each member from
these as `sweep` in `bower/member.py` does, the generator's simpler model of a milled piece: flat-walled laps
stepped into the section, ends slid on to their planes. Housings, seats, pier mitres and splayed walls are in
the milled model only, which needs Blender.

Two things it found about the generator, which any drawing of a changing room has to deal with:

- **A member's name is its slot, not its place.** As the form changes, the rib of one slot comes to land on the
  next pier round. The script follows each timber by where it stands, pairing it with the nearest centre line of
  its family and hand in the next state.
- **The lattice does not change smoothly.** A rib that passes within `gather_m` of a pier is drawn into it and
  stands on the floor; one that passes wider lands on an arch. Which it does changes at once, and the rib is
  then up to 5 m longer or shorter in the next state. On the first tour this happens at 24 of 54 steps. Ribs are
  therefore measured from their heads, so that the part two states share is compared like for like.

## A costing set for a fabricator

`scripts/costing_set.py <snapshot>` makes what a timber fabricator needs to give a first price, from a snapshot and
nothing else. No Blender, about two minutes. It reads `../releases/<snapshot>/`, changes nothing there, and writes
`output/costing/<snapshot>/`, which git ignores: the set is remade the same from the snapshot.

```bash
pip install openpyxl ezdxf rhino3dm        # once; numpy, scipy and matplotlib are needed too
python scripts/costing_set.py six-bay-radial-v3 --date "4 December 2026"
```

| File | What it is |
|---|---|
| `<snapshot>-drawings.pdf` | A3 sheets: cover and notes, the model's renders where there are any, plan, elevation and section, where each part type is, one sheet a part type, the schedule, the joints |
| `<snapshot>-schedule.xlsx` | Part types, every member, joints |
| `<snapshot>-centrelines.dxf` | Centre lines as splines (the snapshot's exact curves) and each member's edges, in millimetres |
| `<snapshot>-model.3dm` | The same for Rhino, with each member as a solid: its ends cut and its joints milled |
| `<snapshot>-cad.zip` | The DXF and the 3dm together, small enough to send |

A bender prices a curved member from its section, its length, how tightly it bends and whether it bends one way or
two. `costing/analysis.py` measures exactly that on the snapshot's own curves: each member's bending in the
direction of its section's depth and in the direction of its width, and how far its section turns along it. Members
that are the same shape, or mirror images, are one part type: `six-bay-radial-v3` is 111 members in 13.

**One source for the renders and the line drawings.** A snapshot's `bower.glb` holds every member as Blender made
it: swept, its ends cut to the planes they meet on, every lap, housing, seat and mitre milled out of it. The renders
show those meshes. The line drawings, the DXF's edges and the 3dm's solids are made from the same meshes
(`costing/milled.py`), with hidden lines removed (`costing/hidden.py`), so a joint is never worked out a second
time and the two cannot disagree. An edge is drawn where the mesh turns by more than 30 degrees, the model's own
rule for a sharp edge. A part sheet looks at the face of the part with more cut into it.

The first set was not made this way. It swept each member's section along its centre line and stopped it square at
both ends, so two arch halves that the model mitres at the apex were drawn as two pieces that did not meet. A
snapshot with no `bower.glb` is still drawn like that, and its sheets say so.

Two faults the first set found in `six-bay-radial-v1`, both since put right in the generator and absent from
`six-bay-radial-v3`:

- **A centre line's bend stepped where two of its cubics met.** A rib was scheduled at a radius of 0.68 m that it
  held for under 40 mm. See Fair curves. The set still schedules two radii for each part: the tightest read over
  half a metre, as a template would read it, and the tightest at a point. On a fair curve they are close.
- **Two laps on a closed ring were scheduled as long as the ring** (24.029 m), because they sat where the ring's
  curve starts and ends. `joints.py` now measures a lap across that point like any other: 0.2 m.

One thing the set says of `six-bay-radial-v3` that the generator does not yet answer: **how the lattice goes
together.** The walls of a lap are the sides of the member that crosses, which stand square to the roof there, so
the outer member goes on along the roof's normal at that lap, give or take 1.6 degrees (a 3 mm clearance over a
notch 110 deep). A member that lies outside two or more others goes on to all of them at once. `Snapshot.entry()`
in `costing/analysis.py` asks whether one straight line serves all of those laps: for none of the 78 such members
does it, because the roof turns by up to 64 degrees between the laps of one member. Which member lies outside
which never runs in a loop, so there is an order to place them in. The joints sheet says all this and asks the
fabricator how they would have it go together: shorter pieces, or laps cut to one line of entry.

`scripts/lattice_entry.py <snapshot>` works out what each way of putting that right would take, from
`costing/entry.py`: for any group of laps that one piece goes on to together it finds the best line, and how far
each lap's wall then has to open at the face (the notch's depth times the tangent of the angle between the line
and the wall). It draws the result into `output/assembly/`, which git ignores. For `six-bay-radial-v3`:

| Way | What it takes |
|---|---|
| 1. Whole members, each lap opened to its member's one line | A lap opens by 19 mm at the median and 50 at the worst; 296 of 384 open by more than 10. Taken off the member that crosses instead, an opening is 18% of that member's width at the median and 63% at the worst |
| 2. Shorter pieces, each on a line of its own | For no lap to open by more than 3 mm the 84 ribs become 330 pieces; 10 mm, 192 pieces; 20 mm, 138. With the pieces meeting over crossings: 20 mm, 144 pieces, 54 of their 60 breaks hidden from the room |
| 3. The same members stacked in three layers, 100 deep and seated 15 into each other | Whole members; a seat opens by 3 mm at the median and 7 at the worst; the lattice is 270 deep where it is 220 |

Ways 1 and 2 keep the lattice flush, on one layer, and an opening in them need not show. It can be a gap, the
notch wider at its face. Or it can come off the member that passes through the notch, which then keeps its full
width at the face and is narrower by the opening at mid-depth, the notch's wall leaning to match: the joint is
tight on both faces of the lattice, and what is given up is timber inside the joint (20 mm is a third of the
narrowest rib's width). A break between two pieces can sit over a crossing, where the member that crosses hides it
from the room. Neither the leaned walls nor the breaks are in the generator, and no break has a fixing designed.

The opening goes with the depth of the notch and with how fast the roof turns (about 17 degrees a metre here,
a radius near 3.3 m), not with which member lies outside which: the model's order is every clockwise rib inside every anticlockwise one, and two
other orders that were tried need more pieces, not fewer.
Way 3's figures are way 1's scaled to the shallower seat, not a lattice remodelled in layers. The members' housed
ends bind as well, whichever way is taken, and are not worked out. `--solids` checks the sums against the
finished timbers and needs Blender's Python module: pulled back along its best line, none of the 78 comes off,
and each first cuts into a neighbour at 0.9 of the distance the sums give, at the median.

## The table

A working copy of a structure, open in Blender, that answers while it is shaped. Move a
line, by hand or from another program, and about half a second later the timbers are
painted with what the checks say of the structure as it now stands. Cables can be strung
on the lines and plants planted to climb them, and the plants' own check answers a moment
after the checks here, without the window waiting for it. Lines can be moved, drawn fresh
and removed, timbers joined, and the place it stands given.

```
blender --python scripts/table.py -- work/grove --from=../releases/trial-grove-stop1
```

`--from` is read once, to begin the working copy (here from the grove, a trial structure
that is not in git). After that the working folder is the structure, and the frozen one
is never changed. In the window:

- Click a timber and the curve it is swept along is picked (`CL_<line>`). `G` moves it, `Tab` goes into its points.
- A quarter of a second after the curve comes to rest, the folder has the line as it was left. Its copies in other modules of the same type have followed it, its feet have gone with its ends, its section faces as it did, turned no more than the new curve asks, and the cables strung on it have gone with it.
- Each cable is a thin tube at its true size (`CB_<id>`, in `57_CABLES`) where the timber holds it. A 4 mm cable cannot be seen from across a structure, so at the table a line of constant width on screen is laid over each one, and that line carries what is said of it. Clicking a cable that thin does not pick it reliably: pick it in the outliner, or with the arrow beside a note about it. Each plant is a named marker at its bed (`PLT_<id>`, in `58_PLANTS`), several in one bed spread a little round its middle.
- Each timber is painted along its length: its own colour where every check says fine, amber where it can be made at a cost, red where it cannot, violet where nothing is known. The line laid over each cable is coloured the same way along its length, with green for fine, and is a quiet grey where nothing is said of the cable (no plant climbs it, or the plants have not answered yet).
- The sidebar (`N`), under Table, lists what the checks say, most pressing first, with what would change each answer, marks an answer that rests on a guess, says which outside checks have not answered yet, and takes the last change back. The arrow beside a note picks what it is about and turns the view to it.
- With a line's curve picked the sidebar offers to string a cable along it (which face, how far off, how thick, filled in with the table's defaults) or to plant something to climb it; with a cable picked, to plant something to climb it or take it away; with a plant picked, to take it away. A plant is given as the plant library's id for it, typed (`wisteria-sinensis`): nothing here holds a list of plants. It goes in the bed of the module of what it climbs, or the nearest bed where that module has none, named `<module>.p<n>`. A move the table refuses is said as a warning.
- A cable or plant moved or deleted by hand in Blender is put back from the folder: they are changed by the moves above.

Anything else changes the same folder, while the window is open or not, and the window
follows it:

```
python -m bower.table new work/seat --name="a seat" --latitude=51.5 --north=0   # a table with a site and nothing on it
python -m bower.table parts work/grove                      # what is there: modules, lines and their faces in words, beds, plants, stems, years (parts <folder> <id> for one thing; --json)
python -m bower.table look work/grove                       # ask the checks, the plants' too, and print what they say (--about=<id> --check=<check id> --more)
python -m bower.table look work/grove --needs               # only what needs the designer: what it is for, every no, every unknown a move would answer, a line a question, the moves offered
python -m bower.table said work/grove                       # print what was last said, asking nothing again
python -m bower.table look work/grove --stops               # what stops it, under who must answer (--all lists every one; --json gives the groups)
python -m bower.table nudge work/grove A.E.1 2 0.2 0 0.1    # move one anchor of a line, in metres
python -m bower.table string work/grove A.E.1 --off=0.08    # a cable along a line and its copies (--side= --off= --diameter= --from= --to= --id=)
python -m bower.table span work/screen SP.1 P2@2.4 P3@2.5   # a straight cable across a gap, from a point on one line to a point on another (--diameter=<mm, 1 to 60>)
python -m bower.table restring work/grove A.E.1.c1 --off=0.1 # change a cable in place
python -m bower.table taxa willow                           # the plants the library holds, with that word in their names
python -m bower.table plant work/grove A.p1 wisteria-sinensis A.bed A.E.1.c1
python -m bower.table unplant work/grove A.p1                # refused while stems are trained from it, unless --with
python -m bower.table unstring work/grove A.E.1.c1
python -m bower.table draw work/grove A.X.1 --like=A.E.1 --anchors='[[0,0,0],[0.4,0,2],[1.2,0,4]]' --module=A   # a new line (--section=60x140 --word=)
python -m bower.table reshape work/grove A.E.1 --section=60x120   # a new section (width x depth, mm), its curve and facing kept, on its copies too
python -m bower.table reshape work/seat R3 --flat           # lay a line's curve in one plane by the making check's rule, its ends kept
python -m bower.table branch work/screen BX P2@1.4 --to=1.05,-0.35,2.6 --section=60x80   # a fork: beside its parent up to 1.4 m, then away with no kink (--over= --side= --via=)
python -m bower.table grow work/screen                      # grow its planting in the simulator (minutes, a heavy job); nothing in the design changes
python -m bower.table grow work/screen --check              # ask the simulator whether it accepts the planting, in a second, with nothing grown: do this before waiting for the laptop
python -m bower.table reshape work/grove A.E.1 --turn=77    # turn a line's section about its centre line, the same at every anchor (or --anchors= for a new curve, --depth-towards= for a facing)
python -m bower.table remove work/grove A.X.1 --with        # a line, and with --with everything that hangs on it
python -m bower.table join work/grove MT.1 A.E.1@4.86 A.E.2@4.86 --what=bound --over=1   # say what holds two timbers (lap, bolted, bound, splice; --made=shop|site)
python -m bower.table join work/screen MT.2 P1@0.56 B1@0.17 --what=lap --cut=half   # how a lap's pass is shared: half, first, second, or the share cut out of the first (0 to 1)
python -m bower.table foot work/screen P1.start.foot --holds=stiff --what="steel shoe on a pad"   # how a foot holds: stiff or pin (--unstated clears it)
python -m bower.table join work/screen MT.3 P3@1.21 B2@0 --what=bolted --with=M12 --count=2 --holds=stiff --why="two bolts apart"   # which bolt and how many, how the joint holds, and why
python -m bower.table details work/screen                   # the hardware the book holds: bolts, cable fixings, foot shoes, by id
python -m bower.table restring work/screen S9 --from=P2@2.45   # a span changed in place: its ends, --diameter=, --fixing=; all else and its plants kept
python -m bower.table restring work/screen S8 --through=B5   # a span meant to pass through a timber (a hole drilled there); --through=none clears it
python -m bower.table tie work/screen T1 P4@2.4 --to=wall   # hold a timber at a station to a neighbour (a block); --at=x,y,z --holds=pin|stiff --why=; untie <folder> <id>
python -m bower.table extend work/screen B5 --start=0.32   # run a timber on at an end, straight along its way; what is stated along it keeps its place in space (a negative figure cuts it back)
python -m bower.table unjoin work/grove MT.1
python -m bower.table site work/grove --latitude=51.5 --north=0   # where it stands: north in degrees clockwise from +Y
python -m bower.table bed work/grove C.bed --at=1.2,0 --radius=0.3   # a bed (unbed takes it away, refused while a plant is in it)
python -m bower.table view work/grove south --from=0,-7,1.6 --to=0,0,1.5 --lens=35   # a view pictures are taken from (unview)
python -m bower.table module work/grove tree A.X.1,A.X.2 --copies='[{"id":"B","at":[5.4,0,0],"turned":180}]'   # make lines one module type and place its copies
python -m bower.table stays work/grove A.X.1 --until=y10    # timber there only for some years (--from= --until=, --always clears it)
python -m bower.table sense work/grove SN.1 A.E.1 --at=4.2 --reads=movement   # a sensor on a line, a stem or a bond (unsense)
python -m bower.table place work/seat bench --at=0,0.4 --size=1.6x0.5 --headroom=2.2   # what the design is for: a box people are in (unplace)
python -m bower.table want work/seat shady shade bench --by=y10 --least=0.5   # what it is for, as a figure a measure gives (unwant)
python -m bower.table block work/screen wall --at=0,0.75 --size=7x0.3 --height=4   # a neighbour that is not ours: a wall, a building (unblock)
python -m bower.table try work/grove 2 3 4                  # what would these offered moves do? made on a scratch copy, reported, thrown away (or quoted commands)
python -m bower.table take work/grove 3                     # take the third move the checks offered at the last look (several numbers, or --check=<check id> for all of one check's; --keep)
python -m bower.table back work/grove                       # take the last change back, whoever made it
python -m bower.table phase work/grove y10 10 "Year 10"     # and the moves for a trained tree: see Trees trained along the timber
python -m bower.table freeze work/grove ../releases/trial-grove-stop2
```

A working copy holds `structure.json` and `centrelines.json` as a frozen structure does,
`notes.json` (what the checks said, and of exactly which state of the two files),
`voice.<id>.json` (the last answer of each check that lives outside this code) and
`journal.jsonl` (each change, who made it, what was there before and after). It may be
unsound for a while, and says so as a note: take a cable away that a plant climbs and the
plant is left, with a note that it climbs something that is not there. Freezing it is
refused until it holds together.

**Drawing a line.** `draw` makes a new line like an existing one: it takes that line's
section, word and role, and its section faces as the other's does, turned by the smallest
turn that takes the other's direction to the new curve's and laid square to it. The anchors
are the curve's control points as the file holds a line's, or bare points, which get a
smooth curve through them. An end on the ground gets a foot. With `--module` the line is
drawn in every module of that type, so copies stay copies. `remove` is refused while
anything hangs on the line (cables, plants climbing it, trained stems, bonds, stated
joints, its copies), naming them; `--with` takes them all, as one change that `back` puts
back to the byte.

**What a move prints.** One line saying what it did, naming every copy it made ("Trained
A.w.E1 along A.E.1 on its depth- face, and its copy B.w.E1 along B.W.1"); then only what
changed in what the checks say, set against the notes of before the move: each question
whose tally changed, each note that is new or reads differently, how many went away; then
how many notes and offers there are in all. `--all` on a move prints everything, as `look`
does. `said` prints the last notes and never asks a check again: where the folder has
changed since, its first line says the notes are of an earlier state.

**What is there, and which face is which.** `parts` lists the modules and which is a copy
of which, each line (its word, length, section, where each end is, its copies), the beds
with the lines that start in each, and the cables, plants, stems, bonds, stated meetings
and years. For each line it names the four faces in words, worked out at the line's
middle from the frame the solids are drawn with: up, down, towards or away from the
upright axis through its module's origin, clockwise or anticlockwise round it; and where a
face turns more than 30 degrees along the line it says so with the word at each end.
`train` and `string` take a face by word as well as by name (`--side=towards`), and the
move's line says which face that came to. Each face is also named by compass at the line's
middle, and `--side=north|south|east|west|up|down` picks the face that looks most that
way: on a straight screen there is no middle to face towards, and "the south face" is what
a person means. `parts <folder> <line>` says how near that line comes to every other.

**Taking an offered move.** A note may offer moves, and where the move is a whole command
`look` numbers it (`could [3]: ...`) and ends by saying how many are offered. `take <n>`
makes that move, as the command itself would: journalled the same, taken back by `back`
the same. It is refused once the folder has changed since the look (the numbers are of
that look), and `table.take(folder, command)` takes only one table move in this folder:
another program, another folder, or anything a shell would chain is refused in words, and
no shell is ever run. An offer with a blank still in it (`--north=<degrees>`) is shown and
not numbered, and neither is one whose own words say it is refused. A command offered by
two checks, or for a line and its copy, is numbered once. Several numbers, or `--check=`,
are taken in order with one look at the end, each journalled by itself; if one is refused
the rest are not made.

A taken move is guarded, because an offer is one check's and the others have not seen it.
It is taken back at once, and the notes put back as they were, if it leaves a fault in the
file, or if after it any check says a new no of anything the move touched: "move 2 was
taken back: after it, a check says no of what it touched, where it did not before: MT.4 is
stated bolted, but N.1 and E.1 pass 8.1 mm into each other there". `--keep` keeps it all the
same. A move typed by hand is the person's own and is not guarded. Only a no that was not
there before counts (see "Which note is which"): a no that only changed its figures stays
and takes nothing back.

An offer of several moves is one change. Some cures take more than one move (run a branch
on past a post, then restate the lap; move three cables' ends together): such an offer
carries `"commands": [...]` and its line says so ("Two moves, made as one change and
judged once at the end: extend B5, then join MT.2"). `take <n>` makes them in order under
one lock, judges once at the end, writes one row in the journal, and one `back` takes them
back together. Judged after the first move alone, the extend above would be taken back,
since the lap is not yet restated; that is why they are one.

An offer that says it breaks something the design is for is refused unless taken saying
so ("move 1 breaks cov-S3 (the offer says so) ... take it again saying so: ... --keep"),
and kept that way its row says why it was kept. Some wants are answered by a voice only
after the take; each change keeps on its row what the wants said before it, and where one
has broken since, the next look says that first, with the `back` that undoes it.

An offer is tried before it is shown as a cure. Each offer is made on a scratch copy and
judged by the same rule a take uses. One that would make a new no, or break something the
design is for, says so in its own line ("Cures this; makes a new no: a hole inside a
notch (T1, MT.8)") and is listed after the clean ones; taken, the answer says how to keep
it anyway. An offer the table would then take back, shown as a clean cure, is a fault of
the tool. The judging never holds up an answer: a look numbers every offer at once, one
not yet judged says "(not yet tried against the other checks)" and can still be taken (a
take judges anyway), and the judging is done apart, once for a state, kept in
`offers.kept.json` and shown by the next look; an offer keeps its number through it. The
process that judges stops as soon as the folder has moved on, works on scratch copies
without the folder's lock, and runs at low priority. `look --wait=all` judges first;
`look --no-judging` starts none.

**Every answer leaves the folder ready for the next move.** After a take, any move, a
`back`, an `accept` or an `unaccept`, the notes kept in the folder carry their offer
numbers and their cost numbers at once, with no check run again for it, and the answer ends
on what is now the designer's: "Now: Yours: 14 (9 with a move, 5 with none). ...", up to six
offers with their numbers, the `take` line, and "Costs to accept are numbered 1 to 31". So
the next command is typed from the answer before it, with no look between; an accept keeps
the other costs' numbers; and a number already printed keeps its move when a voice answers
late, or when the pass apart numbers what it finds: a printed number is matched to its
move and never to the folder's name as it was typed, new offers are numbered after the
highest number ever printed for the state, and a number whose offer has gone is not given
to another. A try opens no lock, since it works on scratch copies of its own.

Some checks answer what is so at once and look for ways out afterwards. A note whose ways
out have not been looked for yet is never listed as having none: it has a heading of its
own in `look --stops` ("yours, cures not looked for yet", group `designer_cures_pending`)
and the top line counts it apart ("Yours: 21 (10 with a move, 9 with none, 2 whose cures
are not looked for yet)", `yours_cures_pending`). They are looked for in the pass apart,
at once, and numbered after the numbers already printed.

That pass keeps its work. Each note's cures are kept in the folder (`cures.kept.json`)
against what they turn on, and each offer's verdict against the records of what its notes
are about, so after a move elsewhere they are taken up and only the rest is worked out.
What is taken up from an earlier state is not the same claim as what was tried in this
one, because the no an offer brings is often with something it is not about (a cable some
other move has since fixed where the offer would drill). So it is shown at once under a
mark of its own, "tried before the last change elsewhere: being tried again"
(`tried_before` on the offer, `offers_tried_before` in the stops), and the pass tries it
again in this state, after the offers never tried.

Called from code, as the page calls it, a move's answer holds no command line: the text
ends at "Now: ..." and the rest comes as fields under `now` (`line`, the first six
`offers` each with `n`, `words`, `about`, `unjudged` and `tried_before`, `more_offers`,
`costs` as the first and last number or nothing, `untried`, `numbered`).
`table.now_fields` gives the same from any notes, so the page draws things to press and
never a line to type.

**Saying yes to a cost.** A note that says "costs" is the designer's to accept or to
design away, and until one or the other the list of what is open cannot empty. `look
--stops` lists them under their own heading with a number each; `accept <folder> <n> [<n>
...] [--why=<words>]` (or `--note=<check>:<kind>:<about,..>[:<year>]`) says yes, to
several as one change where several numbers are given (a group's line lists its numbers;
if one of them cannot be accepted none is, and the refusal names it), and `unaccept` takes
the yes back. An accepted cost is printed under "Costs accepted" with who
accepted it and why, and is not counted as open. The yes is to the note as it stood: where
its figures change it lapses and asks again ("Accepted at 140 mm; it is 160 mm now: accept
again?"), and where the note goes, the yes goes with it. A no or an unknown cannot be
accepted, and the refusal says why. A yes is the designer's judgement of a note and not a
fact about the building, so it is kept beside the structure (`accepted.json`, covered by
the journal and by `back`) and not in it: accepting changes no state, asks no check again,
and leaves the last look's numbers good.

**Whose hand made a move.** Any move or take can carry `--by=hand|agent`; the journal row
says which, and the page passes "hand" for what a person does there. `--by=` is read as
who made the move only where its value is one of those two: any other value is the move's
own (`want ... --by=y3` is the want's year, and `want ... --by=y3 --by=agent` gives both),
and a phase cannot be called hand or agent. For a day (from the commit that added the
maker's `--by=`) every `--by=` was taken as the maker, so a want with a year was refused
at the command line; a designer's trial found it, no test did, and one holds it now.

**Stating a thing again keeps what is not given again.** `join`, `tie`, `container`, `want`,
`train`, `bond`, `route`, `block`, `place`, `foot`, `view`, `sense` and `stays`, given for a
thing that is already there, change only what the command gives and say what stayed ("kept
as it was: cut half and half, bolts 2 x M12 (give one as --<name>=- to take it away)"). A
value is dropped only by giving it as `-`. Before this the table's own offer to state the
joints stiff dropped the cut a designer had stated on five laps.

**What a try says.** It says first what happens to the very note the offer hangs on, in
the designer's terms ("What it hangs on: [costs] P.2 (making.laminate): it stays costs,
and ..."; or that the no becomes a cost, a lap to cut), then what new noes it makes; it
never prints "It cures no no". It speaks of each move by its offer's own number, and
where a set of moves fails names the move after which the new no first comes; `--each`
gives each move its own lines ("Move 1 (reshape P.1) alone: ..." and under it "If made:
..."). What a move did names what it moved and its copies ("Moved P.1 (its anchor 2 of 3,
1.00 m down), and its copy Q.1."). Every note whose verdict or figures changed is printed with before
and after and never folded away; only what did not change is folded. `try`, `take` and
`sketch --try` all take offer numbers, short moves ('restring S11 --through=B1,P2') and
whole moves, several at once; one `take` is one change, one row in the journal and one
`back`, all or none. `look --check=` takes any id the list prints in brackets.

**A lap's notch: a straight slot, or cut to the curve.** `join ... --what=lap --fit=curve`
states that the notch's walls follow the crossing timber instead of straight sides
(`--fit=slot`, or nothing, is the straight slot; `-` clears it). The straight slot's play is
measured as the room a timber needs to drop in square to the notch's floor, lean and curve
counted, and where it is over 2 mm (this tool's own figure: the book holds none) the lap
"costs" as loose and offers the cut to the curve. Stated so, the cost goes and each piece
of the lap carries an unknown for the fabricator ("five-axis work: the book holds no figure
for it, so the fabricator must confirm they can cut it, and to what fit"), with the play
that remains said in mm. The piece's record carries the walls as points in its own frame,
the step between them, the tolerance, and the way in.

The way in is chosen, one for the whole lap, for the least play: square to the floor is
tried first, then along each timber's side faces, then along both at once, then a small
search around the best; square is kept unless another saves play. Both pieces carry it in
their own frames, with how far off square it is, and the note says it ("is slid in 23.0
degrees off square, along the faces of both ... Both notches of the lap are cut for this
one way in."). A timber that leans the same all along then leaves almost no play, where
dropped in square it would leave millimetres. The walls are the crossing timber's shadow
swept along that way, and the model draws the notch from them (each body says whether it
is "notch (cut to the curve)" or "notch (straight slot)"), so what the 3D view shows is
what would be cut. Known gaps: the play that remains is measured section by section and
does not count the timber drifting along its own run as it slides, which matters most
where the way in is far off square. Where the bench order brings a timber onto two laps
in one motion, both are cut for that motion (see "In what order it can be put up"). One
notch that cannot be worked out never blanks the model: the timbers, holes and plants are
drawn, that notch is drawn cut for its own lap, the model says what it left out and why,
and the send check gives that lap an unknown naming the tool's own fault. A lap's notch is worked out once for
the two timbers that make it: a move elsewhere on the structure works out none again.

After the cut to the curve, a loose lap may be offered a turn of the held timber's section
about its centre line so that it sits square in the notch. It is a numbered offer only
where, tried, the lap comes within the fit on both its notches (2 mm, this tool's own
figure), no other slot of the timber is pushed past the fit, the laminate verdict is no
worse and the meetings check finds no new no. Its line says that it shows and by how many
degrees, what each lap of the timber is left with against what it was, and which cables
turn with its faces. Where it is not offered one sentence says why ("Turning P3 17.3
degrees would square it in B2's notch but still leave 4.8 mm ..., and add 22 glue lines:
not offered"); a turn takes away lean and not the play that curve and twist leave. A twist
between two laps is not offered while the book holds no figure for it.

**Running a timber on to make a lap.** An end that stops at another timber, stated bound or
bolted with nothing to bolt through, is offered "run on, then lap" as one change of two
moves. The run-on is searched from short to long (just through the far face, then 50 mm
more each time, five lengths, never past 0.5 m) and the shortest is offered that passes the
meetings check, the stems' room, the table's own rules and the maker's check; its line says
how far the stub then stands proud, which shows and is the designer's to judge. Where no
length passes, the note says what stood in the way at each. Where the lap would be cut
where a cable is fixed, the offer is three moves made as one change: move the fixing clear
of the notch (the least it needs along its own timber), run on, then lap, tried whole
before it is offered. A fixing is weighed against the maker's own notch for a stated lap
(its true length along the timber, slant counted, 30 mm clear each side) and against an
approximation only for a lap that is still a trial; the words say which ("the maker's
notch" or "approximated, the lap not stated yet").

**Where a hole cannot go.** A cable's fixing held by a notch or another hole names the
nearest clear place toward each end of the timber and which faces are clear there, and
offers the move to each as a numbered move with how far the fixing moves and how much less
of the cable each plant then climbs. A place a note names is a whole millimetre that was
tried as printed: typed back in, it passes. A cable that passes inside a timber is offered
first as it is, threaded through a hole drilled where it passes (`restring --through=`),
where the maker allows a hole there: nothing that shows moves. Each timber a cable is
stated through carries that hole in its piece's record, where the cable's straight line
between its ends passes through it: the faces it enters and leaves by, the axis, how far
off the centre line, how far from square to the face, and its length through the wood. It
is weighed against notches, other holes and the timber's edges like any other hole, and
the model draws it. Its diameter is the book of details' `thread_hole_mm` for the cable's
fixing, or its `thread_clearance_mm` added to the cable's diameter; where the book gives
neither the hole is an unknown that waits on the maker, and no diameter is made up. A
timber the cable's line misses is a no that says by how much. A move that states something
to be cut is not done until the piece's record carries the cut. The room check's offer to
thread a cable says what the maker's check says of the trial: any no refuses it in words; an
unknown is carried into the offer's line ("It trades this no for 1 unknown of the maker's ...
The maker cannot yet say the hole's size: the book gives no figure for a hole a cable passes
through ...; drilled 68 degrees off square through 162 mm of R.B"), and where the book sizes
the hole the line gives it ("Drilled 8 mm across ...").

**A cable no plant climbs.** A cable or support with no plant on any of it is a cost for the
designer: cure it or accept it as meant. Its note opens with why ("S2 is bare: the one
plant given it arrives at its top, and a climber goes up") and offers, each tried first: a
plant already there routed another way, another plant in a bed already there, or a new bed
at the foot of its timber with a plant, as one change. Routes are searched by where they
arrive on the cable, since a climber is taken to go up. A planting offer names the bed, the
plant in plain words and by its library name, the supports in order, and how far it gets
at the slow pace by a year ("Plant an armand clematis (Clematis armandi) in bed3 to climb
S3 then S8 then S2: all 0.8 m of S2 covered by year 3 at the slow pace").

On a seat designed at the table, the seven turns the making check offers, made by hand,
take its glue lines from 1027 to 453 and its ribs bending two ways from six to one with no
curve touched; four meetings and two trained stems then have to be stated again, which is
what the guard is saying.

**Paint, one question at a time.** `notes.json` holds the paint of all the checks laid
over each other (`paint`: the worst word wins at each step along a thing) and each check's
own paint kept apart (`paint_by_check`, by the check's id, or `voice.<id>` where a voice
gives one paint for all it asks). A check paints only where it has something to say: a
line a check says nothing of is not in that check's paint.

**A place, and a note that only measures.** A note about one place carries `at`, a point in
the structure's own coordinates, and one about a stretch `from_to`; so does an offered move
that acts at one place. A note may carry `"measure": true`: it states what is there and
judges nothing. It prints as `[measure]` and is tallied apart from the four words.

**Timber that is there only for some years.** A line may be there from one year and taken
away at another (`stays`; held as `"lines": {"P.X": {"phases": {"from": null, "until":
"y10"}}}` in `structure.json`; a line with no entry is always there). The standing sieve
then asks year by year over the timber that is there, the meetings and room checks know
which timbers are ever there together, and a phase a line's stay names cannot be taken
away.

**What it is for: a place.** A place is a box on the ground that people are in, with
headroom (`place`; held as `"places": [{"id", "at": [x, y], "size": [w, d], "turned",
"headroom_m", "note"}]`). `place.clear` asks year by year whether timber, a cable or a stem
at its planned thickness comes into it, and the sun's voice says how much sun reaches it
(`sun.place`: hours on a clear midsummer day, and the share of the afternoon the timber
alone shades; nothing of leaves, which the plant library cannot give).

**Neighbours.** A solid that is not ours, a wall, a building, a kerb, is a block: held as
`"blocks": [{"id", "at", "size", "turned", "height_m", "base_m", "note"}]` in
`structure.json`. `site.blocks` (bower/blocks.py) says no where timber, a cable or a stem
passes through one, and gives the nearest the structure comes to each as a measure; the
sketch draws them pale, named and never painted. `block` puts one (`unblock` takes it
away); it is never in a module, never travels, and `freeze` keeps it. The sun's voice does
not yet read them.

**What it is for, as a figure: a want.** A want names a figure some measure already gives,
what it is a figure of, a year, and a least or a most (`want`; held as `"wants": [{"id",
"what", "of", "by", "least", "most", "note"}]`): `cover` of a cable by a year, `sun` or
`shade` of a place, `glue-lines` of the structure, `moves` and `hums` in a year and bound,
`largest-piece`, `clear-height` of a place, `apart` from a neighbour, `hold-down` of a foot,
`flowerless-months`, and since 10 December `longest-timber`, `gate`, `in-flower`,
`made-on-site` and `canopy` (below). `wants.held` (bower/wants.py) judges each only from the measure's
figures, never its words, and is printed first in a look under "What it is for". Its
answers keep the measure's own limits: a floor (the timber alone shades 28% of the
afternoon; leaves add an amount nobody knows) can say no to a most and never fine to a
least, so a want of shade answers "not ruled out"; a sieve's figure can say no and never
fine; a band that straddles the wanted figure is unknown and says both ends. A want of
something that is not there is refused in words. A want resting on a voice goes from
unknown to its answer when the voice's answer arrives, without another move.

A want that says no or unknown gathers the moves that would mend it. An offered move may
carry what it would do to a figure (`"would": {"glue-lines": -281}`, set by the check
that tried it, for the whole structure), and the want lists the three that move its
figure furthest the right way, as the same numbered moves: "Offered moves that would
bring it down, most first: R3: lay its curve in one plane (281 glue lines fewer) ... The
first (R3) alone would bring it to 688 glue lines, under the 800 wanted." Offers with no
such figure are gathered unranked and said to be; where nothing offered helps it says so.
Nothing ever offers changing the want. A want of cover given as a percent (`"as":
"share"`) is judged against the cable's own length, so 100% is to its end.

For the figures the table can measure again in a moment (`wants.TRIED`: glue lines, the
largest piece, headroom, room from a neighbour, a foot's hold-down) an offer is listed
under a want only once it has been made on a copy and the want's own figure read again:
"T3 tied to the house 2 m along it from its foot: hold-down of T3.start.foot at most
8.816 kN to 0.040 kN, held". Only offers that move the figure the right way are listed,
best first, each with its figure; where one is not enough, up to four of one kind are
made together and offered as one change ("commands"); an offer says what it would newly
leave open. At most 30 trials a want in one look (a cap of this tool's own, said where it
is reached), each kept in `wants.kept.json` by the state it was made on. Trials cost a
look seconds, so a look's first answer makes none (`wants.check(..., cures=False)` marks
each want not held `"cures": "not looked for yet"`); they are made in the pass apart, as
the maker's cures are, and a try reads the wants and never trials them.

The rule is the same for every want: under it, only moves tried against it are listed,
each with its figure. The table measures its own figures again on a copy; for a figure
that is another check's (cover and flowering from the plants, sun and shade, how it
moves and hums from the standing check) the want lists the moves that check itself tried
against this very want (`"would": {"against": <want id>, ...}` on the move), in the
order given. A move that would break another want says so first, with both figures, and
comes last. Where none was tried it says "No move has been tried against this want
yet." and lists nothing; where the check tried and nothing moved the figure, it says
what was tried. Nothing is gathered untried any more: a cover want once listed a move
that by its own words changed nothing. Since 10 December the standing check tries its
joins and bonds against a want of `moves` or `hums`, and the plants' check tries spans,
plants and stops against a want of `canopy`. Known gaps: no move is tried against a want
of sun, shade or what is hidden (the first two are moved only by timber and cables, the
last only by growing it again). A want waiting for a check carries
`"waits_for_check"`, and every want note names its readable figures in `figures_said`.

`hidden` is what a screen is for: "hidden of wall, at least 60% by year 5". It is judged
from a grown run (`grown.hides`, the plants' voice) across every place or view the
neighbour is seen from and in June and in January, the worst deciding, and the words give
each ("from PL.1: 64% in June, 41% in January, at least 20% by timber and stems alone").
What may be said follows what the figures are: the floor alone reaching the wanted figure
is fine; the run's guess falling short is no, "not by the one grown run"; the guess
reaching it is unknown, "the one grown run suggests it would hold", and never fine, since
one run on provisional assumptions is a scenario. A want of shade by a year uses the grown
run's figure with leaves the same way, beside the timber-alone floor. Where the folder
has not been grown, or has changed since, the want says so and how to grow it.

A want of `cover` is judged by the grown run of this very state where there is one (the
plants' `grown.cover` note for that cable or timber, that year): held where the least of
the grown runs meets it, no where the most of them misses it, and otherwise unknown with
both, waiting on the plant library's figures and never on "a growth run", since one has
been made. The least and the most are of the runs, not of slow and fast growth: on a real
screen the slow run covered more of some cables than the fast one. The words say that the figure is from one grown run and rests on the
growth figures' guesses. With no run of this state, or one made before cover was
measured, the library's estimate stands as before and the want says how to grow it.

A grown figure judges nothing where the grown run could not lead a stem onto the support
at all (`not_led_onto` on the plants' note): the simulator joins two supports only where
they touch, and a designer's successive cables pass a hand's width apart, so the second
cable of a route reads 0 m grown. That is the simulator's thinness and not a finding
about the design: such a want stays on the library's estimate and says which stem could
not be led on from which support. A want held even without those stems stays held and
says so, since a stem left out only takes cover away. Since 10 December that rule is one
function every measure that reads a grown figure goes through (`wants.grown_judges`), so
a new measure cannot forget it. The plants' grown notes of shade, of what is hidden and
of canopy name those stems too, so a shade want no longer reads no from a run that left
supports bare (the fault the arbour drawn from nothing ended on): it reads unknown, "not
ruled out, and not shown". Every want left open says who answers it as a field (`waits_on`,
`missing` or `waits_for_check`), taken from the note of the check whose figure it reads.
A share typed as a bare number is refused in words ("shade is a share of the afternoon,
from 0% to 100%, not 6000% (a number without % is a fraction of the whole, so 60 is
6000%; for 60% type 60% or 0.6)").

**Trying before making.** `try <folder> <n> [<n> ...]` (or quoted commands) makes the moves
on a scratch copy, looks, prints what would change in what the checks say and then the
measures that would move, before and after, and throws the copy away: the folder is the
same to the byte and the numbers of the last look stay good. On the seat, trying all seven
offered turns at once: glue lines 1027 to 453 and the want of at most 600 held; four
meetings and two stems saying no; first frequency of the timber from 3.9 to 2.6 Hz. A try
is not guarded: it is asked in order to weigh.

**What the table does not read, it keeps.** A top-level kind in `structure.json` that this
code has no reader for, or a key on a line or a cable it has no field for, is carried
through every move and `back` unchanged and in its place, and `file.sound` says of each
that it is kept and that no check has seen it. Kinds are often put in by hand before they
have moves; a move must never drop them.

**Starting from nothing.** `new` makes a table with a site, flat ground and nothing on it.
The first line has no other to be like, so `draw` then needs `--section=` and `--word=`,
and the section's facing is given by `--depth-towards=` (a point, `up` or `middle`); left
out, the depth lies in the plane of the curve with its depth+ face on the inside of the
bend. Beds, views and modules have moves of their own (`bed`, `view`, `module`,
`unmodule`). Known gap: the first line drawn has no middle to face towards, so its
move's line can say "away" where `parts` later says "towards".

**What stops it, and who must answer.** `look --stops` (or `said --stops`) sorts every no,
every unknown and every want not held under who has to answer it. Its first line leads
with what is the designer's ("Yours: 21 (12 with a move, 9 with none). Costs to accept or
change: 34. Waiting on others: 13 (7 a growth run, 5 the plant library, 1 an engineer)."; or
"Nothing here is yours to do."), because a total goes up when a no is cured into a cost and
an engineer's question, and the designer's own count is what shows progress. The second
line says what changed since the last look of this folder, by whose it is ("Since the last
look: 3 noes of yours gone (MT.2, MT.3, MT.4); 3 costs came (a lap to cut); 3 came for an
engineer."); the command line and the page each keep their own last look
(`stops.seen.json`), so a person and an agent on one folder do not reset each other. Then a
line a group with its count and up to five items in each note's own first sentence (`--all`
lists every one). Every offer line names what it acts on. No offer number exists that this
list does not show: offers that hang on things already listed, and on things that are not
open at all, come last under "Also offered", each with its number and one line of why. A note
that carries `"waits_on"` (designer, growth, library, maker, engineer or site) is put there.
Otherwise, in this order: a note whose offer is `grow`, or a `grown.` note saying there is no
grown run, waits on a growth run; a note with a numbered offer is yours, with its numbers; a
`plants.`, `living.`, `bond.` or `gives.` note that says a test would tell waits on an
engineer, and one that names a missing library figure (it carries `missing`, or names a
`mechanics.` or `extension.` figure, or says the library holds nothing, or that something is
not known) waits on the plant library, each figure named once with how many notes wait on it;
a `making.` note saying the book has no figure waits on the fabricator, each figure named once;
any other `standing.` note waits on an engineer; a `place.`, `block.`, `site.` or `counts.`
note saying something is not given or not there waits on the site or the client; a note whose
moves are words only is yours with no move, a gap of the tool's own. What no rule sorts is
listed whole under "not sorted", never dropped: it shrinks as the checks stamp their notes.

Since 10 December: every offer's number is printed under the row it belongs to, with its
first sentence ("could [5]: ..."; a later row with the same offer says "could [5], as
above"), and an offer's words begin with the move itself, the verdict of its trial after
it ("could [9]: B2b.bound: Make it in the shop instead, glued flank to flank ...: cures
this; makes a new no: ..."); two offers under one row never read the same. A count made
while a check has not finished says so ("Yours: at least 3 (3 with a move, 0 with none);
not yet counted: what the planting gives through the year; ... (these checks have not
finished for this change)"). Costs are listed by row and accepted by row ("accept 1:
[costs] facade: As stated ..., the structure travels as 5 pieces"; a span of rows reads
"accept 1 to 22"). Headings carry no commands; each command is its own line. Two
groups are the designer's and not the tool's gaps: "a blank to fill" (a move with a
figure only the designer can give, such as `--diameter=<mm>`) and "a decision between
two things asked for" (a note carrying `decision`: the cure of one thing would break a
want). A folded row prints a range only for a figure its note names in `figures_said`
(`{key: {"words", "unit"}}`), in those words ("how far off square it is drilled: 10.6 to
51.3 degrees"); a figure with no name is never printed, where rows once read "0.6 to
0.8 least; 0.674 to 1 high". "Also offered" folds to one row a thing. The rule under all
of it: a fact is a field its check gives; where the table still learns one from a note's
words (who must answer, which figure a book lacks) it counts it by check
(`table.how_sorted_words`) so the check's builder can stamp the field and the reading of
words can go.

Later on 10 December. An offer that would break a want says the want's own first
sentence, figures and all ("it breaks piece (...: 7.40 m, over the 6.00 m allowed), so a
take of it is taken back unless it is kept anyway"). A note waiting on the tool itself
(`waits_on` "tool") has a group of its own, "the tool's own gaps", so it is never counted
as the designer's. A check that answered for this very state before the tool's own code
last changed is said as that ("The check of sun and shade answered, but the tool itself
has changed since: look again asks it again"), never as "not finished": the stamp a kept
answer carries is every Python file of the tool, so any change to the tool sets every
Python check aside until the next look. What a check says late, after a move's own look,
is said apart from the move ("Also, since the check of ... has now answered (not the
move's doing): ..."). An accepted cost is kept by the figures its note names in
`figures_said` and lapses only when one of them changes ("Off square: accepted at 30
degrees; it is 41 degrees now: accept again?"); a note that names none is still compared
by its sentence, so rewording it lapses the cost, which is a known gap of the checks that
name no figures. New at the command line: `accept` takes a run of rows ("31 to 52");
`look --year=<n> [--about=<plant>]` says how far each plant is along its route by that
year, support by support; `join --uncut=yes` states a bound meeting that is not cut;
`tie --with=<anchor id>` names the anchor from the book of details. Known gaps: six
checks set aside at once are said in six lines where one would do; a support a plant has
not reached by a year reads "0 m of the 0 m it climbs of it".

**Drawn from nothing, once (10 December).** A fresh agent given only a client's brief and
an empty folder, reading nothing but what the tool prints, stated a corner arbour in 96
commands: five curved timbers and a branch, four laps and a bolted meeting, four feet,
eight cables, six plants, seven wants, 21 costs accepted each with a reason. The tool
held it to headroom, to the walls' distance and to piece size. It did not finish: after
the growth run the shade want said no at 11% against 60%, because the estimate had
promised cover on four wires spanned from rib to rib that the simulator never reaches
(it joins two supports only where they touch) and nothing said so before the run. Also
found: no way to state a gate every piece must pass, the months something must flower,
or a wall nothing may be fixed to; ties to that wall offered again and again; two offers
taken together making two plants of one name. Each is being mended in the check it
belongs to.

**What that trial changed (10 December).** New things a designer can say:

- `want <f> <id> gate structure --opening=<width>x<height>`: every piece as it travels
  passes an opening. Held where every piece's travelling box fits, either way round; else
  by the smallest rectangle the piece passes carried straight (`least_section_m`, which
  the travel check now gives for each piece, an upper bound over 61 directions): "held,
  turned", or no, "not by a straight carry". Moves that open a piece on site
  (`figures.site_moves` on the travel note, never among its offers) are tried against it,
  and against a want of the largest piece, each said with what the pieces then need.
- `want <f> <id> in-flower structure --months=Dec-Feb [--by=<year>]`: something planted
  is in flower in each month named, read from the calendar's plant-by-plant fields
  (`flowering_by_plant`); a plant put in new each year is said beside and holds no month.
- `want <f> <id> made-on-site structure --most=<n>`: meetings put together on site, a
  count (feet are not counted: the book has no field saying which shoe is cast on site).
- `want <f> <id> longest-timber structure --most=<m>`: metres along a timber's own
  length, curve and all.
- `want <f> <id> canopy <place> --by=<year> --least=<share>`: the share of a place's
  area with timber or leaf straight overhead at sitting height. The plants' check
  estimates it on a grid (`plants.canopy`: timber alone, leaf alone as a band from slow
  to fast, and the two together, never under one name; wires are not counted) and a
  growth run measures it (`grown.canopy`). A no because even the estimate's top end falls
  short is the designer's; a band that straddles the want is unknown, the library's.
- `block <f> <id> ... --fixing=none`: a neighbour nothing of ours may be fixed to. No tie
  to it is tried or offered again, and a tie already stated to it is a no with the move
  that takes it off.
- `pass <f> <id> <line>@<m> <line>@<m> [--why=<words>]` (and `unpass`): two timbers that
  pass each other on purpose, so the near miss is no longer asked about. Held apart from
  the meetings (`"passes"` in `structure.json`); refused where the two are stated to meet.

How many timbers there are, whether two are alike and how curved it is are the look, and
are never a want.

What the checks now say that they did not:

- **Before a growth run,** every handover on a plant's route (wire to span, span to span)
  says whether a real stem can cross it and, apart, whether the simulator will show it.
  After one, no want is judged no by a grown figure for a support the run could not lead
  a stem onto.
- **Under a canopy want** the plants' check lists moves it tried, each measured again: a
  new span where the place is barest with a plant led onto it, a plant onto a span no
  plant is given, a stop taken off. Where no one move reaches the want it adds spans one
  at a time, kept 0.2 m apart, and offers a set that reaches it as one change; where none
  does it says what the best set gives and what stopped it. The grown canopy and the
  estimate are said side by side with why they part (a tapering band along one leading
  stem against a disc for each leaf where the stems ran).
- **The maker** names which catalogue distance leaves a bolt no room and offers the
  shortest run-on of the timber that cures it (`extend`); opens a laminate note on the
  way that fails first; says how a piece arrives as a person pictures it ("comes down
  into L14 59 degrees from plumb, moving towards the south-east"); offers putting a lap
  together in the shop where that cures it, with the size of the joined piece; and
  offers easing a bend that cannot be laminated at all.
- **The meetings check** offers running a timber on and then joining it where an end
  stops short, and offers `pass` where two timbers come close and are not meant to meet.
- **The standing checks** say everything without arrows or "100x140", and try their
  joins and bonds against a want of how far it moves or how it hums.
- **Two offers taken together** can no longer make two things of one name: a take of two
  offers that would give the same new id is refused in words.

What two growth runs of that arbour then settled: with its spans as drawn, the run could
lead no stem onto them (the simulator's limit, not the design's). With the spans moved by
hand to touch the ribs' wires every stem was led on, and the design still falls short of
its brief: 43% canopy over the bench by year 5 and 21% of the afternoon shaded, against
60% asked, on a guessed leaf size. The tool now says that before a run and offers what it
can; on this arbour the best it finds is 39% to 50%, stopped by how many stems the
library lets share a cable. Known gaps: no move makes a span touch a rib's wire (it needs
a wire fixed to a wire, which neither the table nor the maker knows); nothing is tried
against a want of shade.

**Waiting for a voice.** At the command line `look`, `take` and every move wait for the
checks that run as processes of their own (`--wait=<seconds>` shortens it; `0` never
waits, `all` waits for each and for the trials that look for cures). A check still
working is named in one line and left running; its answer is there at the next `said` or
`look`. The standing sieve takes about five seconds on a full grove.
A voice that has answered this very state, with the same code and run the same way, is not
asked again, by `--wait=all` either (`--fresh` asks every one); a try carries the maker's
kept answers to its scratch copy for the same reason. On a quiet machine each plants' voice
answers in about a second and standing in about four, most of that Python starting; with
other heavy work running on the same machine, several times that.

**What a curve takes, and how to keep it.** Every curved rib takes thinner lamellae than a
straight one, so at garden scale the making check says "costs" of nearly every rib, and its
only offer used to be to ease the bend: two designers straightened their curves until the
designs read as sticks. The look is the person's to hold, so the check now says what the
curve takes as something to weigh (glue lines as drawn and as a straight rib of the same
section would have, the thinnest lamella, whether it bends one way or two) and offers, in
this order: turning the section about its centre line so the same curve bends one way
("Turned 77 degrees ... the same curve would take 19 lamellae of 7 mm in its depth and the
line's own 2 layers of 30 mm in its width"), laying the curve in one plane, a slimmer
section (in words), and only then "Or ease the bend, straightening the curve". Each offer
is tried against the check itself before it is given. Easing the bend is a move that can
be taken: the smallest change of the line's anchors that brings its tightest radius to
what the stated lamella takes, with its ends, meetings and cable fixings kept where they
are, tried against the meetings (and on the line's module copies); its line says how far
the curve moves at most and anything it loosens ("it loosens the MT.7 slot in P2: 2.7 mm
of play"), and that it changes the curve, which is the designer's to judge. Where no
easing keeps the meetings, the note says so with the least it would move them. `making.count` is a measure for the
whole structure: "The 8 ribs take 1027 glue lines where straight ribs of the same sections
would take 122; 6 of them bend two ways; the thinnest lamella is 6 mm (W.1)." No price and
no time: the book has neither.

**One piece at a time, for whoever makes it.** `python -m bower.pieces <folder>
[--piece=<line id>] [--json]` says what each piece of timber is in its own coordinates,
worked out from the structure every time and never stored: its section and length; its
centre line laid in its own best-fit plane and how far it leaves that plane, so a reader
sees at once whether one flat bed forms it; how its section turns along it; what the
making check says of it; and, measured along it and by face, every foot, stated meeting,
cable, tie and sensor. A module's copies are one piece made several times, each with the
place that puts it back on site. A meeting that is found but not stated is listed as open,
never as a feature, and a lap's depth is unknown until something states how the overlap is
shared. On the grove as frozen: 24 blades are 12 pieces made twice; the 4 reach pieces lie
flat and do not twist; the 8 arch and branch pieces leave their own plane by 130.6 mm and
twist. "One flat bed" means within 2 mm, this tool's choice and no making line's figure.
Not here: tolerances, any machine's format, the make of a fixing.

Each piece carries a making plan (`making.plan`, schema `bower.making-plan/1`, under
`making.plan` in `--json`): the stack (how many lamellae of what thickness through its
depth, how many layers in its width, and each lamella's developed length along its own
middle, the outer longer than the inner), and the form as stations every 250 mm in the
piece's own frame: the inside and outside faces and the tangent for a piece that lies in
one plane, the same in three dimensions with the section's turn for one that does not,
with a plain line that a flat bed cannot form it. What the book has no figure for is
listed, never guessed: end trim, springback, glue, open time, press pressure, a machine's
format.

**The whole set, for whoever prices and makes it.** `python -m bower.pieces <folder>
--schedule [--json]` (schema `bower.schedule/1`) lists every distinct piece on one row (a
module's copies are one row, made n times): section, length, the stack, glue lines,
tightest radius, one flat bed or not, twisting or not, mass, and its features counted by
kind; then totals: timber volume, metres of lamella by thickness (a buying list), glue
lines and glued area, mass. Its first line is a verdict, the first of three that applies.
"Not fit to send": any check says no of anything in the folder, or a meeting on a piece is
found and not stated, with what stands in the way by name. "Fit to ask a price of, not to
make from": nothing says no, but something a maker needs is unknown (a twist the book
cannot judge, a lap with no depth of cut, a foot with no detail). "Fit to make from": none
of those; no design at the table reaches it today. What the standing sieve does not know
is listed last, for an engineer, and is never part of the verdict. No prices, no times, no
stock sizes: each depth is divided evenly and the schedule says so.

**Stating the details.** Two things a maker needs had no way to be said. A lap's cut
(`join ... --what=lap --cut=half|first|second|<share>`) is held on the meeting as
`cut_share`, the share of the pass cut out of the first timber named, never as
millimetres, since the pass changes when a line moves; the pieces output multiplies ("cut
26 mm deep on this piece, 26 mm on B1"). Laps stay flush, one layer: a lap is a notch in
one timber or both, never one laid on the other. A foot's detail (`foot <id>
--holds=stiff|pin --what=<words>`) is held as `{"holds", "what"}`; `holds` is read by the
standing sieve and the order of putting up, which then solve that foot as stated and try
only unstated feet both ways; `what` is free words until there is a book of foot details.
A module's copies follow. On a screen designed at the table, stating every lap's cut and
every foot takes the schedule from 23 open items to one: a twist the book cannot judge.

**Cuts a machine can make.** `python -m bower.pieces <folder> --piece=<id> --json` carries
`making.features` (schema `bower.features/2`): everything to cut in the piece or fix to
it, each in the piece's own frame. What nobody has stated is listed under `not_here` and
never guessed. `--features` prints them in words.

A lap's `notch` is a slot cut right across the piece, and is said as one: where it is
along the centre line (`at_m`), the face it is cut in, the slot's width square to its own
run (`slot_mm`), the direction it runs (`run`) and its angle from square (`skew_deg`),
what that takes along this piece (`length_mm`), the piece's own width where it is cut
(`across_mm`), its depth from the stated cut, the tilt of its floor, and the floor's
centre and three axes as numbers. `through` is true where the other timber runs on past
both edges; a stopped housing says how far from each edge the other's end falls
(`stops_mm`). In words: "0.174 m: notch for MT.2 (P1) right across its width+ face (61
mm), a slot 114.5 mm wide running -13.5 degrees from square, so 117.8 mm along this
piece, 25.8 mm deep of a 51.5 mm pass". The first version gave a length and a width that
were both the other timber's and never said how far the cut runs across; a picture drawn
from it alone showed a pocket hanging off both edges of a branch.

The slot holds the other timber as it truly runs: its sides are the envelope of the other
timber's real curve and section through the piece, and `play_mm` is the most gap that
leaves beside it (0 where the other is straight). More than 2 mm of play, a limit of this
tool's own choosing, is said as a cost: a straight slot is a poor fit there.

The test that matters is that the two pieces go together: for each lap both cuts are
rebuilt as volumes from the features and the frames alone, and every point of one timber
that lies inside the other's uncut solid must lie inside one of the two cuts, within 0.05
mm. Nine laps on a trial screen pass. Written first against straight slots, it failed on
one lap by half a millimetre: a curved branch crossing a post at 64 degrees.

Where a thinner timber stops short of the other's face ("B1 stands 14 mm below this
face"), the notch cut from that face leaves an open recess of that depth over it, and
each notch says so.

**Hardware by name.** A hole needs a size. The book holds a small catalogue
(`book/details.json`: `bolts`, cable `fixings`, foot `shoes`, each with an id, its
figures, its status and where it is from), and a design names what it uses: a meeting's
`with` and `count`, a cable's `fixing`, a foot's `shoe` (which then says how the foot
holds, unless stated). A hole then has its diameter, depth and direction; a bolted
meeting's holes are laid out and held to the catalogue's edge distance, a no where they do
not fit; the schedule counts hardware by id; an id the catalogue does not hold is said so
and never guessed. A stretch bound in the shop is scheduled as shop work with its glued
area.

The moves that name hardware: `join ... --with=<bolt id> --count=<n>`, `string`, `span`
or `restring ... --fixing=<id>`, `foot ... --shoe=<id>`; `details <folder>` lists what the
book holds, and an id it does not hold is refused, naming those it does. Every stating
move ends its line with what is now stated of the thing, whole ("MT.3: bolted, 1 x M12,
holds as a pin; P3 at 1.21 m, B2 at 0.00 m").

**How a joint holds, and why.** `join ... --holds=stiff|pin` states how a meeting holds,
as `foot --holds` does for a foot: the standing check reads it, and where it is not
stated goes on answering both ways. Stating it is a promise that a detail and an engineer
must keep, not a finding. `--why="<words>"` on join, foot, string, span and restring keeps
the reason for a choice with the thing, and `parts` shows it.

**Could a maker make it? asked at the table.** The schedule's verdict had been a separate
output, so the table could say "Nothing says no" of a design the schedule called "Not fit
to send". `making.send` ("Could a maker make each piece from what is stated?") is now a
check like any other: a no for each thing that does not fit, an unknown for each thing not
stated, about the meeting, cable or foot it is of, with the move that mends or states it.
What it holds a design to:
- Bolt holes are laid out inside the stretch where the two timbers truly face each other,
  seen along the bolt, each held to the catalogue's edge and end distances in both
  timbers. Where the stretch cannot take the count asked it says what it can take and what
  would ("the two face each other over 9 mm: room for 0 M12, not 2; a facing stretch of
  192 mm would fit"). A branch that only butts a post by its end has no such stretch.
- Features on one piece are held clear of each other and of its ends: a hole inside a
  notch, or nearer than four diameters (this tool's own figure) to a notch, another hole
  or an end, is a no naming both and how far to move one. A cable strung from the very end
  of a timber puts its fixing's hole at the end, and is offered the `restring` that moves
  it in.
- A span's hole has its axis, the face it enters by and its angle from square, from the
  span's own direction.

A note that waits on a choice from the book's catalogue offers the choice as moves, one
command for each entry that fits, in words saying what each is: the bolts that fit a
meeting whose bolts are not stated (`join ... --with=M12 --count=2`), a cable's fixing, a
foot's shoe, a container's face. With an empty catalogue it says the book holds none and
waits on the maker. A binding that is not stated as made in the shop offers the bolts
that fit, or making it in the shop. Where bolts go is this tool's own layout, so it lays
them clear of everything already on both timbers (notches, the holes of cables, ties and
hangers, the ends), judged by the same rule that says two features are too near
(`pieces.clashes`): the even spread first, then each bolt at the nearest clear
millimetre, then packed from the start of the stretch, the catalogue's edge, end and
spacing distances holding on every one. Before this an offered pair of M10 put a bolt 44
mm from a cable's eye-bolt hole where 50 mm is asked, and taking the offer made a new
no. Each bolt offer is now made on a copy and the maker asked again before it is listed.
Where the move that would cure a note would break a
want (a cable's fixings moved clear of a timber's end, leaving the cable shorter than a
cover want asks), nothing offers changing the want: the move is offered alone and says
what it breaks and by how much, and the note says it is the designer's to decide whether
the cable shortens or the want gives. It carries `"decision": {"between", "want",
"least_m", "would_m"}` so the table can list it as a decision between two things asked
for and never among the tool's own gaps. Two holes too near each other on one piece offer
the move that parts them as a command, each made on a copy first and offered only where
the clash goes and the maker finds no new fault: a cable's or span's end moved along the
piece (`restring`), or a meeting whose timbers run together restated a little along both
(`join`); a crossing is never moved, and the note says so. Known gaps: how a splice is
cut cannot be stated, and its note says so plainly and names the three ways a fabricator
would make one (a glued scarf, a halved splice, plates bolted through, on the faces or
one in a slot), a choice about how it looks as much as how it is made; nothing states
the order pieces go up in; and three putting-together noes (a shop piece no lay-up order
fits, a post that arrives sideways, one lift that makes several laps) have no move yet:
neither design taken end to end shows one.

Nothing the table's own process loads may need scipy: Blender's Python has numpy and the
standard library and no more, and the table could not start inside Blender when a search
for an eased curve reached for it. That search is skipped where scipy is absent and the
note says so once ("An eased curve was not looked for: this Python has no scipy
(Blender's has none); the table run outside Blender looks for it."); whatever truly
needs it (how it stands, the order of putting up) runs as a check apart. A test runs a
look with scipy hidden.

**The model as solids, to turn in 3D.** `python -m bower.pieces <folder>
--model=<out.glb>` writes the design as bodies from the same source as the pieces
output: each timber's section swept along its centre line with its true faces and turn,
ends closed; each notch as its slot volume, each hole as a cylinder through, a tie as a
rod to its point, a shoe as a marker; cables and spans as thin tubes; blocks and places
as boxes. GLB is binary glTF 2.0 written by hand, a node a body, named by its id, so any
viewer, Blender or a robot's simulator opens it; `--model=<out.json>` gives the same
bodies as plain JSON (`bower.model/1`: units, frame, and for each body its id, kind,
what it is of, colour, positions and indices). Cuts are bodies of their own, shown as
volumes and not cut from the timber, and the file says so. Tested: every timber body is
closed, its volume is the schedule's within 1%, and both files written twice are the
same to the byte. A ten-piece screen is 77 bodies and 6,052 triangles (564 KB as GLB).

**The years in the model.** A design is not one object: it is one for every year. The
model carries `"years"` (one for each phase: its id, year, name and how many metres of
cable are covered by then), and bodies that belong to one year say which: `cover`, a
tube along each cable as far as each plant has got by that year, once at the slow pace
and once at the fast (the plants' voice's own figures, from its last answer in the
folder); `stem`, a trained stem at that year's thickness; `plant`, a marker at each
bed. A timber or cable with a life in years carries `from` and `until`. A viewer shows
the bodies of the year it is at; the report page and the live page have a slider. On a
ten-piece screen: 172 bodies with the years, 18 m of cable covered at year 1 and 46 m
at year 10.

**A form laid flat, for each way a piece bends.** Any press for a curved laminated
piece is set from points along the form. `making.plan.set_out` gives, for each bending
direction, the piece's centre line and the stack's inner and outer faces as points on a
flat bed (millimetres along the chord and off it, at the plan's stations), with the bed's
two directions in the piece's frame. Where the piece leaves that plane it says by how
much the true curve stands off the bed. It is geometry only: no springback, no overbend,
no trim, since the book has no figure for any of them, and the plan says so.

**One piece, as a machine is told to make it.** `python -m bower.sketch <folder>
--piece=<id>` draws the piece alone from the pieces output and nothing else: its solid,
each slot cut as its numbers say, holes with what is and is not stated, the foot, the
lamellae at one end, the busiest notch close up, and the features' own words beneath. It
never reads the structure, so where the features are wrong the picture shows it; a cut
that would fall outside the piece is drawn red.

**The order of putting up, as pictures.** `python -m bower.sketch <folder> --assembly`
(`--steps=3-6` for a range) draws one panel per step from one fixed view: what is up
plain, what goes up coloured, the joins made ringed, a prop where a case calls for one
with until which step, a piece that would fall in red, and the assembly's own sentence
under each.

**Answers kept between looks.** What is slow in a look is searching how every pair of
timbers lies and how the pieces box up for a lorry. Each of those answers is kept in the
working folder (`meetings.kept.json`, `travel.kept.json`, beside `making.kept.json`),
keyed by everything it read and the code that made it, so nothing stale is served. A
second look at a 24-line grove takes about 3 s where the first takes about 14. No test
asserts a time: each check counts its work, and the tests hold it to the count.

**A check is asked again only when what it reads changed.** Each check done in the table's
own process (the maker's, room, reach, meetings, travel, places, blocks, counts) keeps its
last answer in `checks.kept.json`, keyed by the parts of the structure it reads, the
centre lines, the book and the code. A move that plants a plant no longer asks how the
timbers meet again. `look --fresh` asks everything again whatever is kept. A test fills a
structure with every kind of thing it can hold, changes each in turn, and fails wherever
an answer changes and its key does not.

**A named few checks, and nothing else.** `look <folder> --only=<check>[,<check>...]
[--lines=<line>,...]` asks those checks alone, starts no voice that was not named, and
writes nothing. The live page uses it to answer a tried move check by check. The meetings
and room checks, and the maker's send check, can also answer without looking for cures
(`cures=False`): the same notes, saying no and why at once, each marked that a cure has
not been looked for yet; the cures follow as their own pass and give exactly what one
whole look gives. With cures off a check makes no trial at all (the maker's tries no turn,
no cut to the curve, no clear place for a fixing, no restring, no other face, no wider
section). A trial asks only what it reads. A trial that the meetings or the room check
makes of its own cure reads whether a no of the maker's would come that is not there
now, so it asks the maker with cures off and compares noes by what they are about, never
by their words. The same holds for the structure's own faults: `structure.fault_notes`
gives each fault a kind and what it is about beside its words (`faults` returns the
words), and a trial is refused only for a fault that is new by kind and thing, so a
fault whose figure merely changes in a trial no longer reads as a new one. Known gap:
the kind is still read off the words with their figures taken out, until each fault
names its own kind where it is found. The places check can be asked with cures off too.
The table's own judging of an offer follows the same rule: the trial asks every
check with cures off, and is set against one look of the unchanged copy made the same
way, by what each note is about. A look asks the maker in two stages: its first pass at
once (every no and why, no cure tried), and its cures in the pass that runs apart, or at
once with `--wait=all`, numbered after the offers already printed. On 10 December 2026
this took one whole look of a finished screen from 45 s to 37 s and its first answer to
15 s, the maker asked with its cures on once where it had been sixteen times.

**A note is about one thing, and the table folds.** A check says one note for each
thing (each hole, each tie, each cable through each timber), so a note keeps its identity
when another thing is added. The table prints notes of one check, kind and short words
as one row: "21: a hole far off square or long (S1, S2 and 19 more); the book lacks
drill.most_off_square_deg, drill.longest_mm; 7 to 62 degrees off square", names in
their natural order, and a figure the book lacks said once on the row. "Waiting on
others" counts rows as printed (one question to one party about many things); what is
yours and what costs are counted note by note. Where one move cures several notes the
offer names them all and hangs on each.

**The command line waits for the checks that run apart.** A look, a move, a take, a
back and a try wait by default for the checks that run as their own processes, and say
on one line which they waited for and how long each took; `--wait=<seconds>` shortens
it and `--wait=0` does not wait. Each such check is named by the question it answers
(`voices.NAMES`): whether it stands up (its weight and a steady wind), what would help
it stand, whether it can be put together and in what order, what the plants can climb
and how far they get, sun and shade, what the planting gives through the year. A try
no longer calls an old no "new" when its check had not finished for the design as it
stands: it says it cannot yet tell. A command that is refused prints only the refusal;
a refused take says nothing was made and why, and where two offers cannot both stand
names them and says take one.

**The years on one sheet.** `python -m bower.sketch <folder> --years --sheet` draws one
picture per phase from one camera and one framing, with the year under each and what the
structure says changes in it ("T.1 is taken away; BD.1 is to be tested; three stems are
first to be 60 mm thick"): timber that comes and goes, stems at each year's thickness, and
each plant's route coloured as far as the plants' voice says it has got by then. `--plain`
paints nothing, so the look can be judged; `--plan` looks straight down over a one-metre
grid with north marked.

**What a painted picture paints.** Nearly every curved rib costs something, so a picture
painted by everything was orange all over and hid what needed the designer. By default a
painted picture paints what the short look prints: every no, and an unknown only where
its note offers a move the table can take. Its legend counts the rest ("costs: 26 notes,
not painted (--costs)"; "unknown with nothing to do at the table: 42 notes, not painted
(--unknown)"). Each numbered offer of a painted note gets a small mark with the number
`take` uses, listed under the picture ("3 Take R2 away at Year 10"), so the picture and
the moves are one thing. `--costs` paints the costs; with one check named as well
(`--check=making.laminate --costs`) they run light to dark by that check's own figure and
the legend gives both ends ("glue lines: 37 (A.NE) to 187 (B.W.2)"). In a year's picture
each trained stem is drawn at that year's thickness where the plants' voice gives one
(the low figure, with its status in the caption) and as bought where it does not, with
what is missing said.

**A fork.** Timber that grows like a tree forks, and until now a designer could only fake
one with two ribs side by side. `branch <folder> <new line> <parent>@<m> --to=x,y,z`
draws a line that runs flank to flank with its parent for a stretch (`--over=`, 0.6 m)
up to the point given, faced as the parent is there, then leaves it with no kink for the
target; the stretch is stated as bound and made in the shop. Where the departure would
bend tighter than the new line's own laminate rule allows, it is lengthened, and the
move's line says by how much. The meetings check must then find the two together over
the stretch stated, and it does.

**Laying a curve flat.** A rib whose curve leaves its plane takes lamellae in both
directions, and its glue lines multiply. `reshape <line> --flat` lays the curve in one
plane by the making check's own rule, ends kept, and says how far the furthest point
moved. On a trial seat over its budget of 800 glue lines at 969, laying one rib flat
brought it to 688.

**What is stated along a line keeps its place.** A reshape that changes a line's length
carries everything stated along it (cables, stems, bonds, meetings, sensors) by its share
of the length, and the move's line names the one that moved most. Whether a meeting still
fits is then the meetings check's to say.

**How near, and which way.** `parts <folder> <line>` lists how near the line comes to
every other, surface to surface as the meetings check measures it, where along each, and
which way the other lies ("52 mm clear, below it and to the north-east"). `try` takes a
move whole or short and quoted (`'reshape R4 --turn=30'`), several in order each on top
of the last, or with `--each` each alone with a line each.

**Run a timber on.** `extend <folder> <line> --start=<m> | --end=<m>` lengthens a timber
straight along its own way at that end, the rest of its curve unchanged to the digit.
Everything stated along it keeps its place in space: at the start every station grows by
the added length, at the end none moves ("B5 runs on 320 mm at its start, now 2.10 m; 4
things along it keep their place"). A negative figure cuts it back, refused where
something stated would fall off the end, naming it, unless `--with`. This is what lets a
branch that only butts a post be run on past it and lapped. (`reshape`, where the curve
itself changes, still carries stations by their share of the length.)

**One trouble, one line.** Every open note carries `short`, the kind of trouble in at
most eight plain words, and `look --stops` gives notes of one kind from one check as one
line with a count ("4: a hole too near a timber's end (B2.c1, B3.c1 and 2 more)"), its
offered moves under it by number; `--all` prints each in full. A note that repeats a
fact another check owns carries `echo_of` and is left out of the counts where the
owner's note is there ("N notes repeat one above and are not counted").

**Which note is which.** A note is known by its check, a fixed word for its kind of
trouble (`kind`), what it is about (in any order) and its year where it has one: never by
its words or its figures, which change as a design moves. A note that gathers many things
under one trouble carries a fixed `group` instead, and is known by that, so it stays the
same note when one thing more joins it. Each check keeps check, kind and about unique
within one answer. This is what lets a move be judged fairly: a no that was there before
and only changed its figures is said as "stays" ("23 mm where it was 27 mm") and never
takes a move back; a note whose answer changed is one line ("worse: now no, was costs");
only a no that was not there before counts against the move.

**A plant's kind has to be one the library holds.** `plant` refuses a kind the plant
library does not hold and names the nearest ones it does, since every later answer about
that plant would be unknown; `--unknown-kind` plants it anyway, for a kind the library is
still to be given.

**A plant's route can stop partway.** `plant ... --stop=<m>` ends the route that far along
its last support, kept as `stop_m` on the plant (and on its module's copies); a stop past
the support's end is refused with the support's length, and `--stop=-` clears it. It is
the move for a cable longer than a plant's stems will grow, where the design wants the
cable as it is. The distance is along that support from the support's own start (a cable's
own start, which need not be its timber's), and the words say so ("3.10 m along S3, from
S3's start"). A plant stated again in place keeps what is not given again (its stock, cut
and note) and its line says what was kept.

**A move that breaks what the design is for says so first.** After any move, take or
try, the answer leads with the wants that no longer hold, then those that got better,
then the rest. Where a want of cover stated in metres broke only because its cable got
shorter, it says how long the cable was and is, and gives the command that restates the
want as a share of the cable, always with what restating accepts ("98.2% of a cable
0.39 m shorter: 0.38 m less cover than was asked"); where the cable lost more than 5% of
its length (this tool's own figure) taking the move back is offered first.

**A near miss is asked about.** Where two timbers pass within the deeper one's section
depth of each other and do not touch (a limit of this tool's own choosing, and it says
so), the meetings check asks "did you mean them to meet?", says how far apart, which way
the other lies and where along each, and offers the nudge that brings them face to face
(then it can be stated bolted or bound) and the one that brings them onto one layer (then
a lap), each tried first. Where no nudge of one anchor passes the trial it says which
would do it and what it would then run into. Every meeting that says no offers a tried
restatement or nudge, or says why none fits; an end that runs along another timber is
offered as a binding over that run, never as a cut. A place that is not clear offers the
nudge of the timber that is in it, in millimetres; nothing ever offers changing the place.
`meetings.how_near(s, a, b)` is the one measure of how two lines lie to each other
(clear distance surface to surface, the stations, which way), and `parts` and the near
picture both use it.

**A bolt needs wood beside it as well as along it.** Where a lap is long enough and its
bolts are still refused, the maker's check says which way the wood runs out: "B5 is 60
mm wide: an M12 wants 48 mm of wood from its middle to each side and has 41", and
offers what fits, tried: the bolt size that does, or a wider section. Whether a notched
lap needs two bolts at all is an engineer's or the maker's to say, and the note says so.

**Bolted needs something to bolt through.** A meeting stated bolted is a no where, seen
along the bolt, the two timbers do not face each other over at least 20 mm (this tool's
own figure: a hole and wood round it); the measure is `pieces.facing_stretch`, the one
the maker's check lays its holes out in. A branch that only butts a post end-on is the
usual case. The cure follows the house rule, flush laps on one layer: run the branch's
end on past the post and lap the two, cut half from each. The check tries it and says
what it would take (how far, how deep the lap, how proud the end then stands); it is
offered to take only once a timber run on at its start carries what is stated along it.

**Do bonded stems touch?** (`room.bonds`) A bond between two stems, or a stem and a
timber, is a no where the two do not come together where it says, at the thickness each
has when it is tied and at the thickness asked by its last step. It says how far apart
they are at both, and offers what was tried and brings them together: training a stem
on another face of its timber or stood off it, or restating the bond where they do
touch; where nothing does, it says so. On a trial seat all four stated bonds were 116 to
205 mm apart when tied.

**Does a cable in the air run clear?** (`room.spans`) A cable spanned between two
timbers is a no where it runs through a third timber or a stem on the way, with where
and how far inside. It offers the nearest move of one end that clears everything, tried,
or stating that it is meant: `"through": [...]` on the span names the timbers it passes
through, each then drilled where said.

**Where two timbers nearly meet.** `--near=<line>,<line>` draws a close picture of where
two timbers come nearest, seen square to the gap, with the gap as a dimension in
millimetres ("52 mm clear") and a small view from above; the two are drawn full and the
rest faint, and the caption says where along each and which way the other lies. The
distance is the meetings check's own, surface to surface. A designer once made ten blind
nudges to get two ribs to meet; this is the picture that was missing.

**A person at the table.** `python -m bower.serve <working folder> [--port=5311]` serves
one folder to a browser on this machine and prints the address to open, a token in it
(new at each start). The page shows what stops the design, group by group, each offered
move with "try" and "take", "back", "look again", a box for a typed move, and the
table's answer in its own words; it asks for the state every two seconds, so moves made
from a shell in the same folder (an agent's, say) show up as they happen. One folder at
a time (another can be opened from the page, below). What it will and will not do: it listens on 127.0.0.1 only; every request must
be addressed to it by that name, and everything but the bare page needs the token, a
change also an Origin that is its own, so no other page open in the browser can read or
move a design; a typed move is one table move, read by the table's own parser, never
handed to a shell, never naming a path or another folder, and `start`, `new`, `freeze`
and `grow` are not taken; a body is at most 64 KB; text from the design is put into the
page as text, never as HTML, and the page's one script runs under a nonce. `GET /state`
(`bower.live/1`) holds the stops, offers, wants and last moves; `GET /model` the solids;
`POST /take`, `/try`, `/back`, `/look`, `/move` change or ask.

**Opening another design.** The server starts on one folder and can be given another
from the page: a fold under the heading lists the designs under `work/` (folders up to
three deep that hold a structure and are named as their structure is; `work/grove` left
out), newest first, with a search box, and "open" makes the server serve that folder from
then on, on the same address (`GET /designs`, `POST /open`, guarded like every other
request; nothing outside `work/` is ever opened). A try running on the old design is
stopped; while a move or a look is being made the open is refused, never cutting it
short. The tab's title says which design is open, and a reload stays on it. A folder that
cannot be read is said in words with the way out, not as a bare error.

**A grown planting on the page.** A growth run of the design (`python -m bower.table grow
<folder>`) now keeps where each stem ran, as lines, in `stems.json` beside its other
files (one run only, the middle one; no thickness, no leaves, and it says so). Under
"Leaves" the page offers the estimate or the grown run. With grown chosen, each cable or
timber a plant climbs is banded from pale to deep green by how much of its length the run
covers that year, the stems are drawn as thin lines (`GET /stems?phase=<id>`), and the
year control stops only at the years the run measured, its label the run's own figure
("Year 5, grown: 12.7 m of cable covered as modelled (the low run 10.3 m, the high run
12.7 m); on 4 of the 8 the run left out a plant it did not lead onto it, so the figure
there is not a reading of the design"). A run of an older state of the design is drawn
faded and said to be so. Where the simulator said something of a cable (a stem that found
no way on), a mark half way along it lists the words. The stems are drawn in greens, those
from the bed dark and thick, side shoots thin and lighter, each plant a slightly
different green or brown, and the fold that opens another design lists the twelve
changed most lately before anything is typed.

**Growing it from the page.** Under "Leaves", where the design has plants, a box says
what a growth run is and that it is a heavy job, with two presses. "Ask the simulator
first whether it takes this planting" answers in a second and grows nothing ("The
simulator accepts the plan of arbour: its 6 plants can be grown as planted, from 2027 for
5 years."). "Grow this planting in the simulator" runs `python -m bower.table grow
<folder>` as a process of its own (`POST /grow`, stopped by `POST /grow/stop`, which
ends the simulator under it too), shows the run's own lines as they come, asks the checks
again when it ends and switches the view to the grown stems ("Grown in 25 s, and the
checks asked again: the grown leaves are drawn"). One growth run at a time; where the
server was started with `BOWER_HEAVY_LOCK` naming a lock file the run holds it while it
goes, is refused while another job holds it, and never removes a lock that is not its
own. A stop says what was written: nothing (the last run's files are as they were), or
which files, or that the run is whole and only the checks were not asked.

The page it serves (`bower/live.html`) has the model on the left, turning (drag to turn;
right-drag, middle-drag or shift to slide; the wheel comes nearer where the pointer is;
the arrow keys and + and - do the same), with a slider through the design's years, a
1.75 m figure for scale, kinds to show and hide, and "what needs you" painting each
timber, box and run by its worst open note. A click picks what the pointer is on and
leaves the camera where it is: a timber, a cable, a box of soil, a run of water, a plant
or its leaves, each answering with who it is and what every check says of it (a plant's
leaves: which plant, what kind, what it climbs, how far and how broad by that year at the
slow pace and the fast). What the pointer hits wins over anything hidden behind it. A
double click brings the pick near (on nothing: frames the whole); a click on nothing, or
Escape, drops the pick. Leaves are drawn solid as far as a plant gets at its slow pace,
and pale and see-through round that as far as it gets at its fast.
On the right, what stops the design, group by group, each offer with "try" and "take".
A try comes back as a card: what would change, drawn over the model where the timber
moves, with "take it" or "leave it"; while it is being tried the page says what is being
tried and for how long. The view (`bower/view3d.mjs`) is WebGL written by hand, no
library, nothing fetched from outside; its arithmetic is tested under node
(`node tests/test_view3d.mjs`). The same view is at the top of the report page, and
`python -m bower.report <folder> --out=<dir> --model-only` writes it alone, as a page
that opens from disk.

**Taking hold of a timber.** Click a timber on the live page and a ball shows at each
anchor of its centre line (`bower/handles.py`); the first press on a ball brings the view
nearer round it, the ball staying under the pointer. Drag a ball
(shift: up and down only; alt or ctrl held, or F pressed first: a fine drag at a fifth of
the speed), or pick one with [ and ] and move it
with the arrow keys, and let go: the page asks the table to try that nudge. The folder is
not touched. A drag snaps to 10 mm, and a move under 5 mm tries nothing.

**A try answers in stages.** `POST /try` answers at once with what would change, drawn
see-through in violet over the model, whatever kind of thing it is (a timber, a box, a
run, a cable, a plant), with what the move takes away drawn faint (`POST /ghost` gives
the same with no check, in a fraction of a second). `/state` then carries the try check by check as each answers: where timbers
meet, room and the maker's first, with no cures looked for; "take it" can be pressed as
soon as those three have said. Then how it stands, the plants, the sun, what it gives and
what it is for; then the cures for each no; then whether the maker could be sent it. Each
row says what came and what went. A newer try, or any move in the folder, stops the one
in hand and leaves no process and no folder behind (`POST /try/cancel`). The staged work
is in `bower/trying.py`; `tests/test_trying.py` and `tests/test_serve.py` hold it, the
second by feeding the server's real answers to the page's own functions.

**Long work is a process of its own, and can be stopped.** The table's computing code
keeps what it has worked out in memory shared across a process, so two threads inside it
at once gave a blank model and words about the tool's own insides; and one thread at a
time meant a ghost waited half a minute behind a move's look. So the server's own process
now does only what answers in about a second (`serve.Work`, one thread at a time: the
model, a ghost, a try's copy and what is said of each stage), and everything long is a
child process the server starts, watches and can stop (`serve.Live`'s second queue, one
child at a time, in the order of what the person did): a move and the look after it,
`/look`, the hunt for cures (`python -m bower.serve --child`), and a try's checks
(`python -m bower.trying <copy> <answers> <spec>`, each stage's answer one line as it
comes). A try that is left, or overtaken by a move, has its child killed at once and its
copy removed. Moves made one after another wait their turn; a fourth while three are
being made or waiting is refused as busy (`MOVES_MOST`). The model and the ghost read the
folder while a child may be writing it, so they read again where the two files of a
structure do not yet match (`trying.steady`, forty times a fortieth of a second apart, a
cap of this tool's own, after which the ghost says the folder is being written). Reading
kept files and serving the page stay outside all of it; where something waits, the page
says behind what and for how long. A try asks the maker twice: without cures first, so
"take it" can be pressed, and once whole in the cures stage. A move waiting behind one
that was refused, failed or was stopped is not made, and the page says so ("Not made: ...,
because the move before it was refused ... Make it again if you still want it."): the
person who made it was looking at a state that never came. While a move runs only take,
make, accept, back and look are greyed: a try can be typed or dragged, and left. The
list of what is open follows `look --stops` group by group, from the table's own
headings, counts and rows (`table.stops`, `headline`, `now_fields`), with a box to type
a figure only the designer can give, and a row of costs accepted with one button.
Measured on a ten-piece screen and on a facade with 22 meetings and 21 ties: a ghost asked for while a
move's look runs came in 1.1 to 1.5 seconds, where it had waited 23 to 45 seconds behind
the look; the model, in about a tenth of a second.

**Where a design stands, as a page.** `python -m bower.report <folder> --out=<dir>`
writes one HTML page for a person with two minutes: the design as it stands, large; one
sentence of what stops it, with a line for each group of who has to answer; what it is
for, as a table of wants with fine, no or not known; what stops it, by kind with
counts; cover by year (or the pictures by year, once there is a growth run); whether it
stands, with the wind, the best offer and each foot's figures; whether it can be made,
with the schedule and each piece's picture; the order of putting up; and five lines of
what the page is not. Everything else is folded away, and outside the folded parts the
page holds at most 6,000 characters and no check's name: both are tested. It reuses the
notes already said for the folder's state and says so, with the state, so a stale page
can be told (about 45 s for a ten-piece screen). `--one-file` inlines the pictures;
`--quick` leaves out the piece pictures; `--look` asks every check again first.

**Where a design stands, on one sheet.** `--needs --sheet` puts the painted picture with
its numbered marks, the plan and each year side by side, with the moves offered listed
beneath by the numbers `take` uses.

**A picture of a tried move.** `python -m bower.sketch <folder> --try=<n>[,<n>...]` (or
`--try='<command>'`, short or whole, several separated by commas; a comma inside a move
stays in it) draws the structure as it would be after those moves: what the moves make or
change outlined in violet, what they take away as a faint red ghost, and outlined in red
only a no the moves BRING. A no that was there before is painted as in the plain picture
and not outlined, and the caption counts them ("12 no there before and still there; 6 no
there before gone; the moves bring no new no"). `--sheet` puts now and after side by side
from one camera. Under it, the three measures that moved most, before and
after, from the table's own try. Nothing in the folder changes. The look is the person's
to judge, and this is how a move is judged before it is made.

**Seeing it without Blender.** `python -m bower.sketch <folder> --out=<file.png>` draws the
folder in about a second from its files alone: every line as its real swept section,
trained stems, bonds, beds, plants and a standing figure for scale, painted with what the
checks say (`--check=<check id>` for one question), from a view the structure names
(`--view=`), from any bearing (`--from=<azimuth,elevation>`) or round it on one sheet
(`--turn=6 --sheet`). `--marks` puts a numbered dot on each note that has a place, moved
clear on a leader where dots would pile up, and lists them under the picture. `--about=<id>`
frames one thing and fades the rest to a ghost; with `--note=<n>` it frames that note's
place. A caption says the year, what the colours are and where the stems' thickness is
from. It is a sketch to work by, which is what an agent looks at between moves; the window
and `scripts/table_picture.py` are Blender's. It needs Pillow.

**Soil hung at height, and what runs to it.** The brief asks for containers at height
that feed added plants and come off once a graft has taken, and for water, nutrient,
sensor and power lines run through the structure. Two moves state them:

```
python -m bower.table container <folder> <id> <line>@<m> --volume=<litres> [--side=<face> --size=WxDxH --from=<phase> --until=<phase> --until-bond=<bond>]
python -m bower.table route <folder> <id> --what=water|nutrient|sensor|power --along=<line>:<from>-<to>[:channel|bore|clipped][@<face>][,...] --serves=<id,id> [--diameter=<mm>]
```

`uncontainer` and `unroute` take them away. A plant's bed may name a container. What
waters a container is said in one place only: the route that `--serves` it. Every part of
the table then reads them:

- `room.containers` and `room.routes`: is there room for the box in every year it hangs,
  and does a channel, bore or clipped run clear everything along it; a plant in a
  container must have what it climbs within reach of the box.
- `standing.containers`: the soil wet (1600 kg a cubic metre, this tool's own guess) on its
  lever arm, with and without it, by year, with the feet and ties that carry it, and the
  cures that help most (a tie at the container, a deeper section, the other face).
- `place.tend`: how high it is tended, from what, and what is carried down the year it
  comes off.
- the maker's check: what hangs it (the catalogue holds no hanger yet, so it waits on the
  maker), and whether a channel or bore runs into a hole already asked of that timber.
- the plants' voice (`drawings-in-code/table/`): `plants.water`, `plants.pot` (whether the
  litres are enough for the years: not known until the plant library holds a root volume
  and a season's water use) and `plants.off` (a plant whose container comes off with
  nothing joining it to one that stays has no roots after that year).
- the model: the box, the run and its groove are bodies, in the years they are there, and
  so are the plants in a box.

On the live page a picked timber gives "Hang soil on P2 at 2.79 m" and "Run water along P2
to 2.79 m" (the place is where the click fell), and a picked box gives "Water C1": each
writes the move into the box for a typed move, the next free name in it, for the person to
finish (the litres, where the run goes) and try.

**Adding things by two clicks.** A place picked on a timber also gives "Span a cable from
P3 at 3.01 m to...", "Branch...", "Join...", "Tie..." and "String a cable along P3", and a
picked bed gives "Plant in bed2 to climb..." with the kinds the plant library holds. One
press arms the move; a line follows the pointer; the next click on a timber (or a cable,
for a plant) fills the move with both places and the next free name, and Try answers it
check by check. Where the try brings a new no, the card looks for a way out and shows the
cure it found with "try it with this": the second try runs both moves, Take makes both and
names each, and Back takes them back. A take the table took back has "keep it anyway". A
cost in the list has "accept" with a box for why, a group "accept all 7", and accepted
ones fold away under their own heading with "unaccept". A tried cable, bed or plant is
drawn thick and violet so it can be seen before it is made. A join by two clicks is placed
where the two timbers' centre lines come nearest near the clicks, and the line under the
picture says where ("P3 at 1.44 m, B2 at 0.00 m, 113 mm centre to centre"); two timbers
that come no nearer than 0.3 m are refused with the gap, and the move stays armed. The
first line of the page is the table's own ("Yours: ..."), and what changed since the page's
last look sits under it in a band that shows for a moment when it changes. On a try card, a
stage that was not asked before the try says so ("8 unknown after; not asked before")
and is not set against the try as if the move had made it.

**One hand at a time.** Every move holds `table.lock` in the working folder while it reads,
changes and writes. A second mover waits ten seconds and is then told who holds it. A lock
left by a program that died is broken after half a minute, and the journal says so.

Two kinds of check answer. The checks here ask:

- **Can our own line make each rib** (`bower/making.py`): what lamellae its bend takes in its
  depth, what layers in its width, how far its section twists, whether it fits the bed.
  There is no figure yet for how much twist the line can give a rib, so the answer there
  is unknown, and unknown is never rounded up to fine.
- **Where do the timbers meet, and what does each meeting take** (`bower/meetings.py`): every
  place two timbers pass through each other, touch, run together or come within 50 mm,
  worked out from the solids. A crossing is a lap, and it says how deep each is notched for
  the lattice to stay flush and one layer. What is found is set against what the structure
  states (`meetings` in `structure.json`, made with `join`): a found meeting nobody has
  stated is unknown and offers the `join` command that would state it; a stated one where
  the timbers are not together is no. Found meetings are worked out each time and never
  stored as design.
- **Is there room for each stem, and from which year does each count** (`bower/room.py`,
  `bower/counts.py`): see Trees trained along the timber.
- **Is anything waiting to be trained** (`trees.waiting`, in `bower/table.py`): a tree put
  in with its stock and no stem yet is unknown, with the `train` command offered, not a
  fault. A tree is copied into the other modules when it is planted.
- **Can a gardener get to everything that has to be tended** (`bower/reach.py`): every tie,
  join, tip and foot of a trained stem, by its height above the ground, against the heights
  a person tends from the ground, from steps and from a tower or lift. It offers the `train`
  and `bond` commands that would bring a place lower. The heights are stand-in guesses.
  Where shortening a cable would leave a plant's stop past the cable's new end, the offer
  is two moves made as one change (the plant's stop set to the new end, then the
  restring), so two offers that could not both stand are never listed side by side; every
  length says along what and from where.
- **Can each module travel to site on a lorry** (`bower/travel.py`; also run by itself with
  `python -m bower.travel <folder>`): the smallest box each
  piece lies in, turned any way it could be laid, and its weight, against a lorry bed, the
  widths and lengths at which a load must be notified, and a lift. A piece is only what the
  structure says is held together: timbers that meet with nothing stated between them are
  not taken to be held, so the answer is unknown, with the figure for the module assembled
  whole and for its largest loose timber both given. It never says fine. The note leads
  with the design as stated: the largest piece by every timber in it, its three sizes,
  its weight and what the travel book says it needs (`figures.stated`); the other
  readings follow, each labelled (`figures.readings`: bolted and bound joints opened;
  what is not stated made on site). A want of the largest piece reads the first. Its book
  (`book/travel.json`) has two figures read from National Highways' page on abnormal loads
  and one from the Construction and Use regulations; the rest are labelled guesses, and no
  height limit was found in what was read.

Their figures are in `book/` (`making.json`, `care.json`, `travel.json`, and
`standing.json` for the standing sieve below), each with where it comes from and whether
that source was read; a figure with no source is refused. `book/` is not in git, and with
no book a check answers unknown and says so. `BOWER_MAKING_BOOK_DIR`, `BOWER_CARE_BOOK_DIR`
and `BOWER_STANDING_BOOK_DIR` point a check at another folder of books; the tests point
them at an empty one and carry their own figures, so they pass on a fresh clone.

The other kind is a voice: a check that lives outside this code and answers by command
(`bower/voices.py`). There are four: standing, the plants', the sun's, and what the planting
gives back (`../drawings-in-code/table/gives.mjs`: its calendar of leaf and flower prints
as a measure, with the twelve months as rows).

The standing sieve (`python bower/standing.py <folder>`, about two seconds on 24 lines,
most of it starting Python) asks whether the timber stands by itself and how far it moves.
Each line becomes a chain of short beams, joined where lines name the same node at an end,
where a meeting is stated, and where timbers are found passing through or touching; it is
solved under its own weight four ways (joints stiff or pinned, feet held or pinned), and a
case that falls with nothing resisting is said to fall. It says how many lines are joined
to nothing. It can say a design does not stand and never that one does: no load
combinations, no safety factors, no buckling, no wind, no strength in any joint. The timber
class is a guess. It is a voice and not a check here because it needs scipy, which
Blender's own Python does not have: it is run by a Python that has it, and where none does
it says so. It paints only a stretch that fails, never a line it has nothing to act on.

It asks three more things the same rough way. **Pushed sideways** by a small share of its
own weight (the book's allowance for a frame not built plumb, a figure not opened), each of
four ways, it says how far the top leans: a frame with nothing to stop it racking no longer
reads as well as a braced one. That push is not wind, and the check says so once. **One
piece lost** (`standing.lost`): with joints stiff and feet held, each line and each joint is
taken away in turn, and it names the single losses that fell the rest or more than double
its movement. **What the trained trees could add, year by year** (`standing.living`): for
each year, movement and first natural frequency between two bounds, living wood carrying
nothing and everything hoped for having happened; the frequency is what a sensor on the
structure would read. What living wood is like it asks of the plants' voice and holds no
plant figure itself; where a kind's green wood has no weight the stems are weightless in
both bounds and each note says which bound that flatters. Its word there is always unknown.

Where timber is there only for some years, every one of these is asked year by year over
the timber that is there. A stem whose timber has been taken away is left out of "living
wood carrying nothing", and in "everything hoped for" stands as a member of its own along
the path the timber gave it, held by its root (taken as a pin, a guess) and its bonds, its
ties gone with the timber. So the sentence the brief turns on can be read off: "In year 10,
with P.3 gone: timber alone falls as a mechanism; with the trees at their most it stands
and moves 0.17 mm. Nothing says the trees will carry that." Whether a year may lean on
living wood at all is the designer's and an engineer's to decide; nothing here decides it.

**As grown.** Where the planting has been grown and the plants' voice gives each stem's
thickness by year for the folder as it now is, each year's note gives a third reading
between the two bounds: the structure with the stems as the simulator grew them. The voice
gives the foot only, and the foot's figure taken all along a stem flatters it; the note
says so. A stem still counts only once a bond to it is planned as tested.
`--bound=grown` writes that model for an engineer.

**What each foot has to hold** (`standing.feet`) and **what each stated join has to carry**
(`standing.forces`), as measures: the most a foot must push up or hold down, hold sideways
and which way, and take in turning, with the case that gives each; the force along and
across a stated join and the moment through it. A foot that must be held DOWN is said
first, since that is what changes a footing. Under the structure's own weight and the
sideways share alone, so a floor under the real figure and never the figure.

A foot's figures are kept by case, every case with the same fields
(`standing.FOOT_FIELDS`: its kind, "own weight" or "wind", the case, and what it must be
held down by, bear and hold sideways), and every sentence about a foot reads those and
nothing else. A summary figure with no case was once read as an own-weight case, so a
hold-down in a wind as a solid sheet was said as the foot's own weight and a want answered
no where it is unknown. Where a foot is past a `hold-down` want, the check tries a tie
from that foot's own timber to the nearest neighbour within 1.5 m, at 0.5, 1 and 2 m
along the timber from its foot (`hold_offers`; the distances and the cap of nine trials
an answer are this tool's own choices, and it says so), each the wind check's own solve
on a copy, and offers only the ties that bring the foot within the want, with the figure
and what the tie itself carries. What the tie puts on the neighbour, and whether the
neighbour can take it, is not this tool's to say, and the offer says that too. No foot
detail is offered: the details book gives no figure for how hard a shoe holds a foot
down.

A figure a standing note weighs carries its limit and which way is worse in one shape
(`figures["weighed"]`, a list of `{"of", "what", "value", "limit", "worse", "unit"}`), on
the wind and feet notes and on a hold offer's `"would"`, so that a try can set before
against after ("123% to 152% of its strength: worse"). Since 10 December the people,
containers and timber checks carry it too, one figure a timber, named the same before
and after a move. A want of how far it moves or of how it hums is now met with moves
tried against it: each join or bond the sieve offers is made on a copy, the sieve run
again, and listed under the want only where it brings the want's own figure nearer
("32.3 Hz by year 10 becomes 34.7 Hz, short of the 100.0 Hz asked"); where none does it
says so ("None of the moves tried against it moves it"). A block stated as one nothing of
ours may be fixed to is never offered a tie, and a tie already stated to it holds
nothing and comes with the move that takes it off. No offer's words carry an arrow or
"100x140": a section is said "100 mm by 140 mm" and a change "65% of what it can take in
bending, where it was 126%".

**Which timbers could come out, and when** (`standing.spare`). The brief's idea is timber
first and the trees taking over part of the job, so some timber can go. The sieve takes
each timber away in turn, with its copies and the joins it states, in each year where some
stem counts, and splits what it finds. A timber the rest stands without even with no trees
is said in one measure line and never offered: under its own weight alone that is no
reason to leave it out. A timber the rest falls or moves more than twice as far without
when timber is alone, and holds without when the trees are at their most, is one the trees
would have to make good: these are ranked and offered as `stays <line> --until=<phase>`,
each saying what the trees would have to carry, and each tried first so the year's note
then says what the offer said. Its word is always unknown: nothing says the trees will
carry that; an engineer and a test decide. The same folder always gives the same answer
(a fixed order and a count from the model's size; `python bower/standing.py <folder>
--spare=all` tries every timber). On a seat designed at the table: "No timber here is one
the trees could take over: each is either spare without them or needed with them."

**Where a bond would let the trees take part** (`standing.bonds`). The other half of the
same question. The sieve tries a bond at each place one could be made: where the room
check finds two stems running into each other (its very command), where a stem lies on
its own timber with no bond stated, and where a stem comes within 50 mm of another stem or
timber (a choice of this tool). Each is put in as tested by the last year, its stems
counting at the thickness asked of them, and ranked by the timbers it lets the trees take
over, then by how far it cuts the movement. Each offer is a whole `bond` command. On a
three-post frame: "With BD.5 tested by Year 10, P.3 and P.1 become timbers the trees could
take over." On a seat designed at the table no bond does, and the note says why: every
timber there can go with the timber alone still standing, so there is nothing for the
trees to take over; they could only take over a timber the rest needs. Always unknown: an
engineer and a test decide.

**A wind, as two bounds.** A screen is a sail, and the sieve knew only the structure's
own weight. `standing.wind` asks "What does a wind do to it, bare and in full leaf?".
Nobody knows the leaves, so it gives two bounds: **bare**, a steady pressure on each
timber's own area as the wind sees it (a floor), and **as a sheet**, the same pressure on
the whole outline as if the cover were solid, shared along the timbers by their length (a
ceiling). The pressure is the book's (`standing.json`, `wind.pressure_pa`, with its
status); where the book has none the answer is unknown and names the figure. It is asked
from eight compass directions and says, for each bound, the most movement and where, how
much of the strength the timber is bent to, and what each foot must hold: above all how
hard it is pulled up and pushed sideways, which is what sizes a footing. Where the two
bounds straddle the strength the answer is unknown and gives both ends. On a trial screen
3 m tall at a guessed 1000 Pa: bent to 36% bare and 265% as a sheet, one foot pulled up
0.35 kN bare and 2 kN as a sheet. It says each time what it is not: a steady push, no
gusts, no dynamics, no snow, no people, no shelter counted from a wall beside it, and an
engineer decides. The engineer's model (`python -m bower.engineer`) carries the wind cases
as named load cases.

It also says which piece is bent most and where in each bound, and whether that is a post
acting as a cantilever from the ground, since the cure then is the post's section at its
foot or a tie to something beside it, not its joints. Offers lead with what they do in
the bound that matters, best first, and section moves are tried: on the trial screen,
"6 timbers, each half as wide again: bent to 259% -> 115% as a sheet", against 247% for
the worst post alone. A tie to a neighbour is something this tool cannot yet state. Every
foot has its own figures for each bound.

`python -m bower.sketch <folder> --check=standing.wind` draws it: an arrow at each foot
for how it is pulled up or pressed down and one for how it is pushed sideways, thin and
dark for the bare bound, thick and pale for the sheet, to a scale in the legend, with the
worst wind's direction on a compass. It draws only the figures the note gives, and names
any foot it has none for. A `hold-down` want reads the worst of own weight and the wind,
and says which case and direction it came from: held only if the sheet bound holds it,
not held if the bare bound breaks it, unknown between, with both ends.

**Is enough stated to say whether it stands?** (`standing.stated`) Every standing check
answers in two bounds, and the worse bound takes as a pin only what is not stated: a
foot or a joint stated stiff is stiff in both, stated a pin is a pin in both, a tie is
as stated, and each note says how many were stated and how many were taken both ways.
Where a design falls with its unstated joints as pins, that is said once, here, with
the fewest joints that would hold it up if stated stiff, offered as moves; the other
checks then say only what is their own and point to this note, counted once. Stating a
joint stiff is a promise the maker and the engineer must keep, not a finding, and the
offer says so.

**Does a tie run clear, and land?** (`room.ties`) A tie is a no where its straight run
from the timber's surface to its point passes through another timber, a stem at any
year or a cable, with the nearest point on the block that clears as a tried move; and a
no where its point is more than 5 mm off the block's faces (this tool's own figure). It
gives each tie's length and its angle from square to the block's face, and judges
neither: a tie far from square pulls along the wall as much as off it, and it says so.

**An offer is tried against the maker before it is offered.** A cure the meetings check
offers (a nudge that brings two timbers to touch, or parts them) is weighed against the
maker's tightest bend for the rib it moves; one that would kink the rib is not offered,
and the note says "no nudge clears this without bending the rib tighter than it can be
made" with what a person would do. A promise in an offer ("it would be a bound
meeting") is measured again as the table makes it. Where the largest piece is too long
to travel, the offer is the joint to make on site that brings it inside the lorry, tried.
Asking the maker is the slow part of a look, so nothing is asked that its own figures
already answer: where the maker's no to a bolt says not even one of that bolt fits across
the timber (`figures.would.count` is none), fewer of that bolt are not asked; the answer
is the same to the byte with and without the skip, and a first look of a finished screen
asks the maker 13 times where it asked 17.

**Someone hangs from it, or leans on it.** (`standing.people`, in `--part=is`) A Bower
stands where people are. One person's weight is hung, at one place at a time, about
every half metre along every timber within reach of the ground; and a sideways push is
put at each place between hip and shoulder height, in the worse level direction. The
weight, the push and the reach are the book's (`people.weight_kn`, `people.push_kn`,
`people.reach_m`; local guesses of 1 kN, 0.5 kN and 2.3 m, each with its status). It says
the worst of each: which piece, where, how far it moves and what share of its strength,
with every joint stiff and with the joints as pins, and offers what was tried, best
first: a tie, a section, a joint. On a trial screen a branch hung from at its tip was
bent to 47% at best, and a tie to the wall took that to 1%. It is a sieve: anything that
can be climbed brings the rest within reach, a cable pulled on is not here, nor a crowd,
nor swinging; an engineer sets the real loads.

**A tie to a neighbour.** A screen before a wall, and any Bower that is a facade on a
building, stands by what it is held to. `tie <folder> <id> <line>@<m> --to=<block>` holds a
timber at a station to a block, as a pin unless stated stiff, at the nearest point of the
block's faces unless `--at` says where ("T1: P1 at 2.40 m held to wall, 0.65 m away, as a
pin"); it is `"ties"` in the structure file, kept through every move and `back`, and
`untie` takes it away. Every voice reads it. The standing sieve takes it as a support in
every case and both wind bounds, the neighbour taken as rigid and able to hold it, and
says so each time; it gives the most each tie is pulled, pushed and sheared, and where a
block stands within 1.5 m of the piece bent most (this tool's own figure) it offers a
tie, tried at two or three heights, best first. Whether one may fix to a neighbour, and
whether it can take what the ties carry, is the site's to say, and one note says so. The
pieces output gives a tie as a feature of its piece (where, by which face, how far from
square, how long), the schedule counts them, and the order of putting up says from which
step a tie holds its piece. On a trial screen whose posts were cantilevers from the
ground, five ties at 2.4 m took the sheet bound from 259% of the strength to 111%, and a
sixth, offered, to 97%: a sieve on a guessed pressure, and the first time the tool could
say what the screen needs.

**Which joints decide it.** Where the structure "falls whenever its joints are pins", the
sieve finds by trying the fewest joints that, stated stiff, hold it up, names them, and
offers the stating move for each with the movement then, saying that stating it is a
promise a detail and an engineer must keep. A meeting's stated `holds` is read as a
foot's is; where every joint and foot is stated, it answers the one case.

**Two answers from one sieve.** `python bower/standing.py <folder> --part=is` answers what
it is (the timber, a piece lost, the living structure, the feet, the forces) and
`--part=would` what would change it (joins, sensors, a spare timber, bonds). The table
asks them as two voices side by side, so what it is lands first; with no `--part` the file
answers both, note for note the same. A foot that states how it holds is held so in every
case, and only unstated feet are tried both ways. The clock tests hold each answer to a
multiple of a yardstick of the same kind of work taken at the same moment, so a busy
laptop neither fails them nor hides a real slowing.

**In what order it can be put up** (`site.order`, bower/assembly.py; a voice of its own
since it solves as the sieve does: `python bower/assembly.py <folder>`, and
`python -m bower.assembly <folder>` for the words). A step is one piece set in place; a
piece may go up when it has somewhere to bear, its own foot or a stated meeting with a
piece already up, and pieces joined in the shop go up as one lift. Each step is solved
twice, with every foot holding stiff and with every foot a pin (a foot that states how it
holds is taken as stated), and the order is the one that needs the fewest props on pins:
"1. E.1 on its foot: stands (alone, moves 82 mm) if its foot holds it stiff; on a foot
that only pins it, falls: prop it until step 3." Timber that comes later goes up in its
year; timber that goes is a step taken away, asked in that year's bounds. The book has no
figure for how far a part-built piece may move, so each lean is given and none judged. On
the seat: no props with stiff feet; on pins two steps need one, and one pair of ribs
joined only to each other never stands on pins at all.

Where a meeting is made has one answer, read in one place (`pieces.made_where`): as stated
(`join ... --made=shop|site`), else as the travel check takes it, so a meeting within one
travel piece is made in the shop and one between two travel pieces on site. What travels as
one piece goes up as one lift, and its step names it by its timbers ("The piece of P1, P2,
B1 and B5, put together in the shop, on the feet of P1 and P2 ..."), with its box, its mass
(the timber's volume at the travel book's density; with no book, the volume and what its
mass waits on) and whether the book's crane lifts it. The order note says which laps it
took as shop for want of a statement, that stated made on site each timber would be lifted
by itself, why the first piece goes first (the most to bear on), and, where a structure
falls into more than one piece only because nothing is stated between two timbers, that
this is why. A piece said to stand alone on feet stated stiff says that it rests on the
feet's own detail, which is not checked here.

Each lap's way in is read from the piece's record. For a travel piece the note says how to
lay it so its laps drop in nearest straight down ("laid on its north side, tilted 2
degrees, each of its laps drops in within 2 degrees of straight down"). For a lap made on
site it says how the lifted piece arrives and how far from plumb; a piece that lands on its
own foot more than 30 degrees from plumb (this tool's own figure) is an unknown for the
designer, since the foot's detail must take a sideways approach; and where one lift makes
two or more site laps, one motion for all of them is searched for, with a no naming the
laps where any would need more than 2 mm of play (this tool's own figure).

For each travel piece the check also searches for an order of laying its timbers on the
bench in which each timber laid makes its laps, with what already lies there, in one
motion and within the fit, and says it among the order note's lines ("In this order each
lap drops in: P2, B1, P1, B5. B1's notches for MT.1 and MT.7 face opposite ways (it lies
against P1 on one face and P2 on the opposite face), so it cannot be laid after both.").
The orders tried are counted and capped; where none works the note is a no that names the
best order found and the play each lap would need there.

The cut and the order agree. Where the order brings a timber onto two or more laps in one
motion, those notches are cut for that one way in, and the record, the walls drawn, the
play and the note all read it from one function (`pieces.lap_notch`, whose default is the
cut as the order makes it; `pieces.cut_ways` holds the answer for a state). The lap's line
says so with what it costs: "P comes onto A1 and A2 in one motion (on the bench), so L.1
and L.2 are cut for that one way in: 1.0 and 1.0 mm of play, where each cut for itself
would leave 0.0 and 0.0." A straight slot made in one motion stays square-walled and is
cut wide enough for it. Where the order gives no answer (no order found, the search
capped, or a no on site) no lap is cut for a shared motion: each is cut for its own way in
and the note says that. The order's own search reads plays along given motions and never
the cut it decides; a guard raises if it asks.

**The model an engineer is handed.** `python -m bower.engineer <folder> [--phase=<id>]
[--bound=timber|hoped] [--out=<file.json>]` writes the very model the sieve solves, for one
year and one bound, so that an engineer can load it into a solver of their own and
disagree: nodes (and the line and distance each came from), members with their section
properties, materials with where each figure is from and whether it was read, supports,
joins (each marked as stated by the structure or assumed by the sieve), the loads as
applied, and the sieve's own answer for the same case to set theirs against. Under
`assumed` is every choice an engineer may reject, one line each: timbers as chains of
straight pieces at most 0.2 m long, no curved-beam stiffness or stress, every join rigid,
feet that do not give, no wind, snow or people, no creep or moisture, no buckling. The test
rebuilds the file into a stiffness matrix with a small assembler of its own and gets the
sieve's movement. No engineer has seen it.

**What each sensor would read** (`standing.sensors`): for a sensor that reads movement, the
first natural frequency in each bound, year by year, and how much of the first mode's
movement its place sees; for one that reads strain, the same for bending. A place that sees
little reads costs and names where on the same thing sees most. With trained stems and no
such sensor, it says nothing on the structure would show whether the trees take part.

**Which joins would do most** (`standing.joins`): the meetings check finds every place two
timbers pass within reach with nothing stated; the sieve joins each in turn and ranks them
by what the join does (a mechanism removed, then movement cut), and offers the three that
do most as numbered moves with the command the meetings check gives. On the grove as
frozen: binding a blade to its diagonal where they pass 10.6 mm apart takes that pair's
greatest movement from 17.8 to 9.5 mm. A sieve's ranking under the timber's own weight;
its word is always unknown.

The sun's (`node ../drawings-in-code/table/sun.mjs
<folder>`) asks the plant library's light model whether each plant gets the light its kind
needs where it is put, with the timber as drawn in the way and nothing in leaf; it needs
the site's latitude and says so where there is none. The other is the plants'
(`node ../drawings-in-code/table/plants.mjs <folder>`, about a quarter of a second), asked
whenever the structure has plants. It reads each plant from the plant library in
`../Horti-code-ture` with that library's own readers, and says whether the plant can hold
on to what it is given to climb, and whether and how soon it gets to the end of it. Most of
the library's figures are provisional assumptions, labelled as guesses, and a cable strung
with the table's defaults is a guess in the structure too, so most of what it says now
rests on a guess and is marked so. The window never waits for it: after a change the
checks here are painted at once and the voice is started, and its answer is painted when
it comes, about half a second later. Until then the notes say it has not answered, never
that all is fine. If the folder changes while it is running, it is asked again when it
finishes. The command line's `look` and the moves do wait for it.

Every answer is fine, costs, no or unknown, and names the figures it rests on.

Blender is only what shows the working copy and one of the hands on it
(`bower/blender_table.py`). The moves and the checks (`bower/table.py`) do not know it is
there.

Not there yet: a line is drawn and removed from the command line, not yet by hand in the
window; a cable cannot be changed (`restring`) or a span put between two lines from the
sidebar, only from Python (`bower.table.restring`, `bower.table.span`); a cable's tube
edited in edit mode is not watched; Blender's own undo has not been tried against it; what
a note offers is words and numbers, not drawn; the standing sieve asks nothing of wind,
snow, people or anything hung on the structure.

## Trees trained along the timber

A structure folder can hold a tree trained along a rib, the joins meant between stems, and
the times the design is looked at. Three kinds in `structure.json` say what is meant; what
happens is kept apart, in `record.jsonl` beside it. The building side holds no plant figure:
how fast a stem thickens, or whether two join, is the plant library's to say.

```json
"phases": [{"id": "y0", "name": "Planted", "year": 0}, {"id": "y10", "name": "Year 10", "year": 10}],
"plants": [{"id": "PL.A", "taxon": "salix-alba", "bed": "bed.A", "climbs": [],
            "stock": {"diameter_mm": 30, "length_m": 3.5, "age_years": 3, "standing": {...}}, "cut": "not_cut"}],
"living_members": [{"id": "LM.A", "plant": "PL.A", "along": "R.A", "from_m": 0.0, "to_m": null,
                    "side": "depth-", "gap_m": 0.0, "after": null, "tie_every_m": 0.5,
                    "counts": {"diameter_mm": 80, "by": "y10", "standing": {...}}}],
"bonds": [{"id": "BD.1", "joins": [{"living": "LM.A", "at_m": 2.5237}, {"living": "LM.B", "at_m": 2.5237}],
           "how": "crossed", "held_by": "tied", "bark": "left",
           "plan": [{"state": "held", "by": "y0"}, {"state": "grown_over", "by": "y5"},
                    {"state": "tested", "by": "y10", "test": {"what": "..."}}]}]
```

- **A phase** is a name and a year, a count of growing seasons after planting. Phases are in
  order of year, each year once.
- **A plant** may say what goes in the ground (`stock`) and how it is to be cut (`cut`, in the
  plant library's words: not_cut, pollarded, coppiced, pleached, clipped). Both are the
  design's choices. A tree that is trained climbs nothing, so its `climbs` may be empty.
- **A living member** is a stem as the plant is meant to grow it, said in terms of what it
  follows, as a cable is: a line or a cable, from `from_m` to `to_m` along it. Along a line it
  lies on one face (`side`) with `gap_m` clear between the face and its bark the day it goes
  in, and as it thickens its bark stays there and its centre moves out. Along a cable it lies
  on the cable. `after` is the member of the same plant it grows on from. `counts` is the
  thickness it must reach before it counts as structure, by which phase, and who gave it.
  Distances along a member are measured along what it follows from where the member starts.
- **A bond** joins two living members, or a member and a line, each end a distance along it.
  `how`, `held_by` and `bark` are the method in the plant library's words. `plan` climbs the
  ladder planned, held, grown_over, tested, never back down it, by phases in order; parted can
  only end it, and a tested step names its test.

Worked out on every write, written beside each for a reader with no curves, and never read
back: a member's `points_m` (its centre at the stock's thickness, `centre_at_mm`), `length_m`,
and its tightest bend (`tightest_bend_m`, null where it runs straight) and where; a bond's
`ends_m`, the gap between the two barks (or bark and timber) at the thickness they go in
(`gap_mm`, null with `gap_unknown` saying why where a stock has no diameter) and the angle
the two cross at (`angle_deg`). Because a stem is said along its line and a bond along its
stems, a rib moved at the table takes its stems and their bonds with it, and their gaps and
angles change with it.

A structure is refused, in words, for a member that names a plant, a line or cable, an `after`
member or a phase that is not there, or whose run goes off the end of its line; for a bond
whose end is off its member, that does not have exactly two ends, or that joins two lines;
for a plan out of order, going back down the ladder, with a word not on it, or tested with no
test named; and for phases out of order or twice over.

**Is there room for the stem?** The one question about a tree the building side answers
alone (`bower/room.py`, a check at the table beside the checks on making): at the thickness
each member is meant to reach, does it run into a timber, a cable, or another stem? Two stems
bonded to each other are meant to meet at their bond and are not told of it there. On a
flush, one-layer lattice a stem on the lattice's face (depth+ or depth-) runs clear over every
lap, and one on a side face meets every rib that crosses. It also says where two stems to be
joined would pass through each other on the day they go in.

**The record** (`bower/record.py`): one line for each thing seen or measured, about a member
(`diameter_mm` at `at_m`) or a bond (`state`), each with the day (`on`) and how it was known
(`by`). Added to, never rewritten. A line that says tested and names no test (what, result,
source) is refused, and so is merged_wood or shared_ring of a join nobody cut (`by` must be
cut): those show only in a cut section. Freezing a working copy carries its record as it
stood, and a frozen copy's record is not added to.

At the table, as a designer would:

```
python -m bower.table phase work/w y5 5 "Year 5"
python -m bower.table plant work/w PL.A salix-alba bed.A - --stock-diameter=30 --stock-length=3.5 --stock-age=3 --cut=not_cut
python -m bower.table train work/w LM.A PL.A R.A --side=depth- --gap=0 --tie=0.5 --counts=80@y10
python -m bower.table bond work/w BD.1 LM.A@2.5237 LM.B@2.5237 --how=crossed --held=tied --bark=left --plan=held@y0,grown_over@y5,tested@y10 --test="..."
python -m bower.table untrain|unbond|unphase work/w <id>
python -m bower.table planted work/w 2027-03-12
python -m bower.table look work/w --phase=y10 --more
python -m bower.table counts work/w
python -m bower.table record work/w '{"on": "2029-06-12", "about": "LM.A", "at_m": 1.2, "diameter_mm": 41, "by": "tape"}'
```

`../releases/crossed-willows-v1` was made this way: two lattice ribs that cross flush in one
layer, each on a foot, two white willows in beds at their feet, one trained along the outer
face of each rib, and a bond where they cross. The second stem stands its stock's 30 mm off
its face so that it lies over the first where they cross, barks touching.

**A stem runs from its root end to its tip, whichever way its rib was drawn.** `from_m` and
`to_m` may each be null, meaning that line's far end, and a `from_m` beyond its `to_m` runs
against the line. Everything worked out for a member is in the order it grows: its points,
where its tightest bend is, and a bond's `at_m`.

**Copies.** A tree trained on a line that has copies in other modules is trained on each
copy: its own plant of the same kind, stock and cut, in the copy of the plant's bed (or the
module's only bed; refused in words where nothing says which), its side turned by the rule a
cable's is, starting at the same end of the timber in space. A bond between two stems of one
module is made in each module where both have copies. `untrain`, `unbond`, `unplant` and
`back` take the copies with them.

**Years at the table.** A note may be about one year (`phase`). `python -m bower.table look
<folder> --phase=y10` shows that year's notes and those about no one year, with how thick
the plants say each stem is that year; `--more` prints the evidence under each short note.
`notes.json` carries the structure's `phases`, the paint for each year (`paint_by_phase`),
each stem's thickness by year as the plant side gives it (`stems`, with where it comes from:
as bought, measured on stems of this kind, or grown by the simulator), what counts in each
year (`counts`), and which state of the record it is about (`record_of`): a new line in the
record makes the notes stale.

**What counts as structure in each year** (`bower/counts.py`,
`python -m bower.table counts <folder>`) is worked out, never listed. *As planned*: a stem
counts from the year its thickness is due and every bond it is an end of is planned as
tested; a stem joined to nothing counts for nothing, and is told so with the bond that would
change it. *As recorded*: only once the record says its bonds are tested and it has been
measured at its thickness, which needs the day it was planted
(`python -m bower.table planted <folder> <date>`). As planned is what the design hopes for.
Nothing may be claimed of a stem until a test is recorded, and every answer says so.

**An offered join.** Where two stems that are not bonded would run into each other at the
thickness they are meant to reach, the room question says so and offers the exact `bond`
command that would join them there, crossed or side by side by the angle they meet at.

**The plant side's questions** are asked by the plants' voice
(`../drawings-in-code/table/plants.mjs`, described in that folder's README): is it held,
does it reach the end of its run, can it be bent to its rib, is it thick enough by its year,
can these two join here, and what can it carry. It asks the plant library and holds no
plant figure itself. On the crossed willows today every answer but the first is unknown,
each saying what has been measured and what has not.

What a client asks of a planting is read off it too. `python -m bower.table taxa
evergreen` lists the kinds the library holds that keep their leaves. Cover is kept for
every year to the last phase's, on each support (`figures.by_year`, `way_on`), so a year
that is not a phase can be answered (being built at the command line: `look
--year=<n>`). Where two beds or more have
measured plants, one note says the cover at each bed, least first, placing each bed in
words ("bed4 (east end, at 10.2, -0.4): 5.9 to 10.3 m covered of 18.7 m of support"): by
thirds of its length where the plan is at least twice as long as wide, by compass side
otherwise (a reading choice of the plants' check). A plant led from one support onto the
next is checked ahead of any growth run: each gap between successive supports is set
against that kind's own searching reach from the library, and a gap past it is said with
both figures and the moves that would close it. A growth run keeps what the simulator
itself said of a stem that found no way on (`simulator_said` in `bonds.json`), so a plant
given none of a support says why ("already full of stems") instead of a bare 0 m. The
note's own text carries such a sentence only for a plant given none of a support; the
rest are fields for the page (`figures.simulator_said`, each with its words). A growth
run also writes `stems.json`: for each year it measured, every stem as a line of points
in the design's own frame, with the plant it belongs to and its order (0 a stem from the
bed, 1 a side shoot off it, and so on); the first real one, of a hedge screen, holds 21
stems at year 1 and 1,140 at year 10. A growth run is named one way wherever a designer
is told to make one (`python -m bower.table grow <folder>`). A note that lacks only what
a growth run gives waits on growth (`waits_on` "growth"); one that lacks a figure of the
library names it (`missing`) and waits on the library.

A cover want that the library's pace does not meet gets a note of its own on its support
with the planting moves that would raise it, each made on a copy first and listed only
where it moves the want's own figure, best first, three at most: a stop taken off,
another plant of a kind already there from a bed by another way, a plant routed another
way, another kind the library holds that climbs the same way (with what changes in its
winter leaves, and never ranked above a same-kind move that meets the want). Each carries
`"would": {"against": <want>, "cover_m_before", "cover_m_after", "least_m", "meets"}` and
what it would newly leave open, and one that would break another cover want comes last
and says so ("Another Akebia quinata in bed4, to climb T4.c1 then S4 then S3: 3.00 to
3.94 m of S3 by year 5 becomes all 3.94 m, meeting cov-S3's 3.15 m at both ends."). Every
kind that can hold the support is tried from every bed; until this was built only kinds
already planted were tried and the one with the longest stems was offered nearly
everywhere, whatever its pace, so a plant covering 0.0 m by the last year was offered as
the cure for a bare cable. A longer plant at planting is never offered: the library gives
one nursery length a kind and no book says what lengths a nursery sells. Where nothing
moves the figure the note says what was tried, and that it is the designer's to say
whether the year or the figure gives. A want of months with nothing in flower is treated
the same way (`plants.flower`: every kind that climbs and flowers in the bare months,
planted as a new plant in a bed already there where a cable has room, never in place of
a plant the design has). A want of sun or shade is moved only by timber and cables, and a
want of what is hidden only by growing it again, so no planting move is tried for those.

A cable with more plants than the library lets share it is said ahead of any growth run
("p3, q2, q6 and n3 all come onto P3.c1 ...: 4 plants, 8 stems the day they are planted
... the library gives at most 3 stems for Clematis armandi (a provisional assumption, so
a guess) ... The limit is the library's choice, not a finding"). A growth run of a real
screen confirmed the reading before the check was switched on: the fourth plant got none
of that cable in every run, and the simulator said "no way on (already full of stems)".

What stands and what is put in new each year are kept apart. The cover a want is judged
by is what stands at the year's end, which is also what a grown run measures (on 31
December). A kind the library's record says is replanted each year (`ukCultivation`; one
kind of 28 today) adds nothing to that figure in any year; its one summer's growth is
said beside it, never in it. Such a kind is never offered in place of a plant the design
has, never under a cover want, and on a bare support only after every kind that stands,
its words leading with what it is. Before this the estimate grew every kind on from year
to year, and an annual was offered in place of a perennial as the cure for a five-year
cover want. Every offer of a new kind, or of one kind for another, carries the library's
hardiness rating in one clause ("hardiness H4 (RHS rating, from the library's record);
this site's winter is not stated"), and says where the new kind is rated less hardy than
the one it replaces; nothing is ranked or dropped by it, since the site states no winter
to set it against.

**In the window.** Each trained stem is drawn as a tube lying on its face (`LM_<id>`, in
`59_STEMS`) and each bond as a band where its two stems meet (`BD_<id>`, in `59_BONDS`).
The sidebar has the structure's years as a row: choosing one redraws each stem at the
thickness the plant side gives for that year and repaints with that year's answers,
without asking any check again, and says for each stem where its thickness comes from (as
bought, measured on stems of this kind, as grown by the simulator, or not known and drawn
as bought). With a line picked the sidebar offers to train a stem along it; with two stems
picked, to bond them; with a stem or bond picked, to take it away. A stem or bond moved or
deleted by hand is put back from the folder, and a new line in the record is noticed.
Checked by `scripts/table.py --check` on a copy of the crossed willows, windowless and in
a window (9 December 2026: 37 steps windowless and 14 stages in a window hold).

Also in the sidebar, from use: **Paint by** (what needs you, the default: only no and
unknown; everything; nothing; or one question by its words), so one question's colour is
not buried under another's; a **Take n** button beside every numbered move the checks
offer, refused in words when the folder has moved on; **Look at it** on a note that has a
place, which rings the place in the view; faces offered in words ("towards the middle of A
(depth+)") when training or stringing; a line that is not there in the chosen year drawn as
a wire ghost and said so ("taken away at year 10"); a sensor as a small named mark
(`SN_<id>`). A curve drawn by hand becomes a line with "Make this curve a line like
<line>", and a line is removed from the panel, not by deleting its curve (a deleted curve
is put back). Stems keep their bark colour, with the painted answer as a line laid over
them.

**A picture from Blender with no window:**
`blender --background --factory-startup --python scripts/table_picture.py -- <working folder>
--out=<png> [--view=<id>] [--phase=<id>] [--about=<id>] [--paint=needs|all|none|<check id>]
[--marks] [--note=<n>]`, four to nine seconds with Blender's start. The scale figure is
left out of these.
`--years` makes one picture per year from one camera and one framing and joins them as a
sheet, each named as the sketch names it.

The window also draws what the structure has gained: a span as a straight taut line at its
diameter, named and pickable; a place as a faint wire box to its headroom, not picked by a
stray click, coloured where `place.clear` says something comes into it; a neighbour as a
plain pale solid, named, never painted and not editable from the panel, casting its shadow
in a picture. The panel lists places and neighbours under their own headings. The
windowless check (`scripts/table.py --check=<folder> --screen=<folder> --seat=<folder>`)
has a step for each: 42 of its 44 steps hold. The two that do not: taking a place back
left the screen without its wall, which was the table dropping a kind it did not read
(being mended there); and the plants' voice answering a plant set from the panel without
the panel waiting.

Not there yet: a stem's gap is one figure for its whole run, so a stem cannot be bowed over
another only where they cross; a grown run answers only for the very
folder it was grown from, so a working copy has to be grown itself
(`python -m bower.table grow <folder>`); a year has no date until the structure says when it was planted. In the
window: the scale figure stands in front of the view the check takes, and its pictures do
not yet show the stems clearly; three voices starting together took 15 to 22 seconds to
answer on a machine short of memory (each alone answers in under two).

## Regenerate the scene

In Blender (5.1 or later), from the Python console, the Text Editor or the MCP connector:

```python
import runpy
runpy.run_path(r"C:\BOWER\Auxin\bower-blender\scripts\generate.py")["main"]()
```

| Script | What it does |
|---|---|
| `scripts/panel.py` | Opens the Bower panel in the 3D viewport's sidebar: sliders, live handles, draft and milled rebuilds. See Working on the model in Blender. |
| `scripts/generate.py` | Rebuilds handles, envelope, timber, context and cameras from `design.json`, strings the training lines, and writes `output/member_schedule.csv`, `output/joint_schedule.csv` and `output/line_schedule.csv`. Pass `views_dir=` to render the views as well, and `design_path=` to build another design file (`design/two_rooms.json`). |
| `scripts/apply_handles.py` | Reads handles you have dragged in `00_CONTROLS` back into `design.json`, then rebuilds. |
| `scripts/gate2_demo.py` | Regenerates the timber after four topology edits and checks each result. |
| `scripts/gate2_shifts.py` | Regenerates the timber under two shifts of its parameters and checks each result. |
| `scripts/gate2_forms.py` | Builds and renders seven different structures from the same code by changing the crown's section, the plan's outline and the crown's spine (`views/form_*.png`; the sheets `views/gate2_forms.jpg` and `views/gate2_hall.jpg` are put together from those). `main(only={...}, milled=True)` also mills a form's joints and records how cleanly. |
| `scripts/gate3_rooms.py` | Joins a second, smaller room to the first through one bay, writes the pair to `design/two_rooms.json`, then resizes the second room, moves its crown and moves a shared pier, checking the first room each time; last it builds the pair with every joint milled (`views/gate3_*.png`, `output/gate3_rooms.json`). Leaves the scene as the pair. |
| `scripts/gate2_notches_view.py` | Renders a close view with the ribs of one hand left out, so the lap notches can be seen. |
| `scripts/training_lines.py` | Builds the design with its training lines, measures every cable against the timber meshes as milled, and renders them: close views at true size (`views/lines_*.png`), and diagrams of where the cables run, each drawn as a plain line thick enough to follow with its standoffs left out: training lines blue, feeders red, hand-overs green (`views/lines_diagram_*.png`). Writes `output/training_lines.json`. Runs without a window too: `blender --background --factory-startup --python scripts/training_lines.py`. |
| `scripts/export_snapshot.py` | Writes a named, frozen copy of the model to `../releases/<name>/` for other work to link or read. See `../releases/README.md`. |
| `scripts/export_headless.py` | The same without a window, and without the Blender application if need be: see `../releases/README.md`, "Making one". Writes how it went to `output/export_<name>.log`. |
| `scripts/gate1_demo.py` | The same four edits, reported at envelope level. |
| `scripts/gate0.py` | Rebuilds the Gate 0 test member from `design/gate0_member.json`. |

Every member is two objects: `CL_<id>`, its Bezier centreline in
`20_PRIMARY_CENTERLINES`, and `TM_<id>`, the swept solid with its joints milled, in
`21_PRIMARY_MESHES`. `JT_<room>` in `80_DIAGNOSTICS` holds one point per joint.
A build with milled joints takes about a minute.
Set `"display": {"envelope": true}` in `design.json` to show the guide surface.

Generated objects carry a `bower_generated` flag and are replaced in place.
Objects without it are never touched. Start from an empty scene (delete or hide
the default cube, which sits inside the room).

## Tests

No Blender needed:

```
python tests/test_gate0_geometry.py
python tests/test_gate1_room.py
python tests/test_gate2_timber.py
python tests/test_snapshot.py
python tests/test_bay_count.py
python tests/test_forms.py
python tests/test_spine.py
python tests/test_rooms.py
python tests/test_controls.py
python tests/test_lines.py
python tests/test_ground.py
python tests/test_slope.py
python tests/test_structure.py
python tests/test_table.py
python tests/test_cables.py
python tests/test_counts.py
python tests/test_drawing.py
python tests/test_meetings.py
python tests/test_standing.py
python tests/test_reach.py
python tests/survey_envelope_validity.py     # slower: random walks of edits
```

`test_structure.py` is for the structure folder (`bower/structure.py`): one
folder that says what a structure is, of any form, for drawing and checking
to read, trained trees and their bonds and phases included, and the record
beside it (`bower/record.py`). It also reads the lines of `../releases/six-bay-radial-v3`.

`test_table.py` is for the table without Blender: the book of figures, the
check on making, the room for a stem, the moves (a trained tree's too, and its bond
following its rib) and the notes. `test_cables.py` is for cables,
plants and voices: where a cable's points fall, stringing one along a line and
its copies, planting, taking either away and back, and how a voice that
answers, fails, hangs or cannot be started is told; it also holds the tests for a
tree trained on a line's copies and for a stem that runs against its line.
`test_counts.py` is for what counts as structure in each year, as planned and
as recorded. `test_drawing.py` is for drawing and removing a line, the lock (two
programs moving at once, which takes half a minute), the site, stated joints and a
table with no book. `test_meetings.py` is for where timbers meet, `test_standing.py`
for the standing sieve against closed forms (it needs numpy and scipy), and
`test_reach.py` for what a gardener can get to, `test_room.py` holds the room check's
written-out geometry to the function it copies, and `test_travel.py` is for what fits a
lorry. The Blender side is checked by
running it, windowless and then in a window, on a working folder made for the
purpose (the check changes it). Both need Node and `../Horti-code-ture/species`
for the plants' voice, and say so and do not pass without them:

```
blender --background --factory-startup --python scripts/table.py -- <working folder> --from=../releases/trial-grove-stop1 --check=<folder>
blender --factory-startup --python scripts/table.py -- <another working folder> --from=../releases/trial-grove-stop1 --check=<folder>
```

The first steps the table through a hand's move, a move in edit mode, another
program's change, a curve no line can take and a deleted curve. Then, by the
sidebar's own moves, it strings a cable along a line (it is in the folder with
its copy, drawn, and every point of its tube is within its drawn radius of
where the folder has it), plants a `wisteria-sinensis` on it and waits, really,
for the plants' voice (the notes say it has not answered until it does, and no
one look of the table takes longer than half a second), moves the line and sees
the cable go with it, moves the cable's tube and deletes the plant's marker and
sees both put back, and takes the cable away from under the plant (not
refused, told as a fault). Last it takes everything back and the two files are
as begun. It renders the painted cable close up (`table_check.png`).

The second lets it run by its own clock in a window while a point is moved
with Blender's own move and another program changes the folder; then the other
program strings a cable and plants a `wisteria-sinensis` on it, and a
`thunbergia-alata` on a second cable, and each time the check waits until the
plants' answer is painted. It pictures the window with the cables in view
(`table_window.png`) and closes. Each writes `table_check.json`, with how long
each answer took to appear.

The room and timber tests name particular piers and bays, so they run on the
frozen design in `../releases/six-bay-v1`: they also show that an old snapshot
still builds. `test_bay_count.py` and `test_snapshot.py` run on `design.json`
as it stands.

## Layout

```
design.json                     authored topology and parameters
design/two_rooms.json           the same room with a second joined to it (made by scripts/gate3_rooms.py)
bower/topology.py               Level A
bower/spine.py                  bearing and distance round a crown that is a point or a line
bower/envelope.py               Level B
bower/timber.py                 Level C: member generators, clearances, schedule
bower/joints.py                 Level C: joints and the cuts they make
bower/lines.py                  training lines for plants: cables held off the members on standoffs
bower/ground.py                 the ground at a pier: root zones, footings, feeders, hand-overs
bower/blender_lines.py          writes the lines into Blender and measures them against the timber there
bower/blender_ground.py         writes root zones, footings and hand-overs into Blender
bower/snapshot.py               what a snapshot carries: centrelines, schedules, manifest
bower/structure.py              a structure folder of any form: lines, places, feet, beds, plants, modules, views, phases, living members, bonds. Reads, writes, checks
bower/record.py                 a structure's record of what happened (record.jsonl): added to, never rewritten
bower/room.py                   the check on whether there is room for each stem at the thickness it is to reach
bower/book.py                   the figures a check rests on, each with its source and whether it was read
bower/notes.py                  how a check speaks: fine, costs, no or unknown, about which lines, resting on which figures
bower/making.py                 the check on whether our own line can make each rib: its bends, its twist, its length
bower/table.py                  a working copy of a structure: moves that keep copies, feet and facing, the checks, a journal (no Blender)
bower/blender_structure.py      draws a structure folder into Blender
bower/blender_table.py          the table in Blender: follows a hand on the curves and changes to the folder, paints the answers
book/making.json                the figures on making (not in git)
work/                           working copies of structures (not in git)
../releases/                    named snapshots of the model, at the top of the repository
bower/centreline.py             Bezier paths, sampling, frames
bower/member.py                 member data and section sweep
bower/controls.py               what each slider reads from a design and changes in it
bower/blender_scene.py          writes the design into Blender, at outline, draft or full detail
bower/blender_ui.py             the panel: sliders, live handles, rebuild buttons
scripts/                        entry points run inside Blender
scripts/tour_states.py          every state between a list of forms, and a trial building at each (no Blender)
scripts/costing_set.py          a costing set for a fabricator from a snapshot: drawings, schedule, DXF, 3dm (no Blender)
scripts/lattice_entry.py        what it would take for a snapshot's lapped lattice to go together, way by way (no Blender)
scripts/draw_structure.py       draws a structure folder in a windowless Blender and renders the views it pins
scripts/table.py                opens a working copy of a structure in Blender as a table
costing/                        what that script is made of: measuring, hidden-line drawing, sheets, exports
tests/                          geometry, topology and timber tests
output/bower_v1.blend           the scene as last saved
output/member_schedule.csv      one row per primary member
output/joint_schedule.csv       one row per joint, and one per standoff hole where the design has training lines
output/line_schedule.csv        one row per training line and feeder
output/root_schedule.csv        one row per root zone
output/training_lines.json      record of the lines and the ground as set out, and of the cables as measured in the scene
output/gate2_regeneration.json  record of the Gate 2 edit checks
output/gate2_shifts.json        record of the Gate 2 parameter-shift checks
output/gate2_forms.json         record of the forms, with the long hall's milled check
output/gate3_rooms.json         record of the joined rooms: the edits, the milled check, how the roofs meet
views/                          renders and viewport captures
studies/inhabited-room/         a scene study round a snapshot: the six-bay room as a place on the day it is planted,
                                on a designed, sloping site, with a pier designed for the plant (its own README)
```

The construction of each level is described at the top of its module.

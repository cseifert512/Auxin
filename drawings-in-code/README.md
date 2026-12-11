# drawings-in-code

Bower's building and its plants, drawn together through time. One line of time runs from the design, through the
building going together, into ten years of growth. The timber is drawn as the factory drawings are, in their
projection and line, or in its own colour; the plants are in colour.

This folder reads from three others and changes none of them. The first two are beside it in this repository:

| It reads | From | For |
|---|---|---|
| a frozen snapshot of the building | `../releases/<snapshot>/`, made by `../bower-blender` | the timber: one mesh and one centre line per member |
| the plant simulator and its viewer | `../Horti-code-ture` (or `HORTI_DIR`) | growing a planting, and drawing each plant |
| the factory drawings' projection | `bower-factory`, `engine/projection.js` | the view the drawing is set up in |

## Run it

Needs Node 24 and `npm install` done once in `Horti-code-ture`. `npm install` here is needed only for films: it
brings ffmpeg.

Which building is drawn is one setting: the snapshot named in `snapshot.json`. Every command below reads it, and
so does the studio. To draw another building, name its snapshot there (snapshots are in `../releases/`) and run the same
commands again.

```bash
npm run convert                         # ../releases/<snapshot> -> scenes/<snapshot>/bower.json
npm run plant                           # the planting, from its rule -> scenes/<snapshot>/planting.json
npm run assemble                        # the order the joints allow -> scenes/<snapshot>/assembly.json
npm run grow -- <snapshot> trained 10 7 --specimen=3 --tall=wisteria:4    # ten tended years -> scenes/<snapshot>/runs/trained-10y/
npm run compare                         # the runs of a scene side by side
npm run studio                          # the drawing, on http://localhost:5310
npm run film                            # exports/approach-ink/: the line of time as a film, wide and upright
```

**Which simulator grows the plants.** The checkout beside this repository, unless `snapshot.json` names a
`simulator` folder or `HORTI_DIR` is set. Since 14 November 2026 its `main` no longer stops a main stem at a length
the model assumed (for the wisterias, the route of an earlier prototype's vault): how far a plant is taken is the
gardener's plan. Each run's `run.json` says which branch and commit grew it, and what the gardener cut off, act
by act.

**The planting is a design, and there are two to choose between** (`npm run plant -- --scheme=`; the rule and
the reasons are at the head of `pipeline/plant.mjs`):

- `piers`, the one in use: **divided**. Each pier is one character and the characters alternate round the room, so
  every plant is met on every side. A wisteria pier has two wisterias over the roof, the Chinese and the Japanese,
  and the woodbine and an evergreen beside the doorways. A vine pier has the vine and the akebia over the roof, and evergreen honeysuckle and
  ivy on the legs, held below the spring of the roof so that the piers are clothed in winter and the roof lets the
  light in. The wisterias take the warmer piers.
- `woven`: **integrated**. Every pier carries the same company (a wisteria, an akebia or the vine, a woodbine, an
  evergreen) and nothing is held back, so the plants grow through one another and the building is one texture.

Both have 24 plants, at the feet of the lines. They go in as nursery specimens standing 3 m, and the wisterias
at 4 m, a size mature wisterias are sold at (`--specimen=3 --tall=wisteria:4`); the slow first seasons the plant
models give a newly planted climber are kept. `cover` and `even` are the earlier trials, by the side of the room.

| Run of `six-bay-radial-v1` | What it is | Routes held | Framework | Timber seen in June: inside / approach / above | Evergreens in winter |
|---|---|---|---|---|---|
| `trained-10y` | **divided by pier**, as modelled: what every drawing is made from | 97% | 3,143 m | 26% / 38% / 20% | 35% |
| `woven-10y` | woven (`--plan=planting-woven.json`) | 97% | 3,094 m | 34% / 37% / 28% | 35% |
| `high-10y` | divided by pier, every plant at the high end of what is published for a year's growth (`--band=high`) | 98% | 3,390 m | 24% / 39% / 19% | 34% |
| `cover-10y` | earlier trial: by side, three vigorous climbers and an accent to a pier | 97% | 3,192 m | 48% / 44% / 23% | 31% |
| `even-10y` | earlier trial: by side, every bed alike, small plants and vigorous | 91% | 2,465 m | 50% / 59% / 57% | 35% |
| `even-loose-10y` | the same with a lighter hand (`--free=vine,akebia,honeysuckle --loose=1.2`) | 89% | 2,339 m | 45% / 56% / 55% | 35% |
| `capped-10y` | as the drawings were first grown: main stems stopped at an assumed length | 75% | 1,781 m | 85% / 73% / 71% | 28% |

`npm run compare` sets them side by side. `--band=low` is the other end of what is published, and
`--stems=2` lets twice as many stems share a member (it adds little on this building).

**The gardener's hand is a design setting too**, not a fact about a plant. A planting plan can hold a plant below
a height (the divided scheme does, for the evergreens on the legs). The simulator writes each plant the RHS's
routine for a plant kept within bounds; `--free=` and `--loose=` loosen that before it is carried out. Tried on the
earlier planting: it took the cutting from 8.7 km of stem in ten years to 0.6 km and changed what is seen by a few
points of leaf. The knife is not what keeps a planting thin: which plants are planted is.

In the studio: **Play** or drag the line of time; Space plays, the arrow keys step along it (further with Shift).
Drag to turn the drawing, scroll to come closer. **Timber / Left to silver / Ink** draws the timber in its own
colour, held by a finish that is kept up; the same left bare to weather; or as plain ink on paper. Coloured
timber is drawn glue-laminated: boards stacked through each member's depth, the glue lines on its sides, and each
board's grain drawn as a few lines at a distance and more of the real rings close to (`?grain=0` for flat colour).
`?day=3363&view=inside` opens on a day of growth and a view, `?build=0.5` half-way through the assembly,
`?timber=ink` in ink, and `?bare` hides the controls for a still. A planting grown while the studio is running
shows after it is restarted.

## Films

```bash
npm run film -- --view=approach --timber=ink                # both proportions
npm run film -- --view=approach --timber=wood --name=approach-timber    # the same with the timber in its colour
npm run film -- --camera=tour --timber=wood --name=tour-timber --format=landscape    # a camera that moves
npm run film -- --view=drawing --timber=wood --format=landscape --build=10 --grow=40
```

A film is the studio's own drawing, taken frame by frame in a headless Chrome or Edge and put together with
ffmpeg: the same page, with the buttons hidden. It writes `exports/<name>/<name>-16x9.mp4` (1920 x 1080, for a
presentation) and `<name>-9x16.mp4` (1080 x 1920, for a phone), with a still of the last frame beside each. Every
frame is worked out in full, so a film is smooth although the studio, live, may not be. On the upright sheet the
approach is walked on, to stand before the bay in front. A film ends on the last midsummer of the run
(`--to-the-end` for the whole of it). The films themselves are not committed; the stills are.

`--camera=tour` moves the camera instead of standing it at a view: from where the approach stands it goes once
round the building as it is put up and grows, rising to look down on the roof; then in under the arch in front;
and from just short of the middle of the room it looks up into the crown (`tour` in `studio/src/paper.ts`). The
path is worked out from the building's own approach view, its middle and its height, so it follows a new
building. Nothing is written over the picture in this one.

`--still=day:3399` (a day of growth) or `--still=build:0.5` (a share of the assembly) takes one picture and makes
no film. The training lines are drawn as thin as they are, which is nearly not at all; `--lines=marked`, or
`?lines=marked` in the studio, draws them in green to be looked at.

## The live drawing, for the presentation

```bash
npm run live        # -> exports/deck/a-room-through-time/: the studio as plain files, about 12 MB
```

The room through time is the one drawing that goes to the presentation live: turned by hand, played, scrubbed,
changed from view to view. Drawn from the whole record of a run it is far too heavy for that (a hundred megabytes
to read, eight and a half million triangles a frame, most of them thinner than a pixel). `npm run live` makes it
light without changing what is seen:

- `pipeline/lighten.mjs` writes a light copy of each run, `scenes/<snapshot>/light/<run>.growth`: stems kept only
  where they bend, twigs too fine to see left out with the thorns and rootlets, and, where a plant is a crowd of
  leaves, fewer of them, each a little larger. About 5 MB, from about 100.
- the studio, when it draws live, draws a leaf far across the room as the outline of each blade
  (`studio/src/coarsen.ts`) and keeps the plants' own models for the leaves nearest the eye; it brings the leaves
  up to the day a few kinds at a time while it plays, so that no frame waits for all of them.
- a still of the established room is made first. The page shows it at once, brings the drawing up over it when
  it is ready, and keeps it if the machine cannot draw at all.

What comes out is plain files. It needs a web server (any: the presentation's own) and nothing else: nothing to
install, nothing to run first. Set into a slide:

```html
<iframe src="a-room-through-time/index.html?embed&paper=EEF3EA&ink=102820&view=approach"></iframe>
```

`embed` leaves out the title and the words under the drawing; `paper` and `ink` are the slide's; `view` is where
it opens (`drawing`, `approach`, `inside`, `plan`); `play` starts it by itself. On this machine's built-in
graphics it plays at fifty to sixty frames a second, where the whole record gave fifteen.

Pictures made beforehand (plates, pieces, films) still take the whole record, and so does the studio with
`?whole`. `window.studio.bench()` and `.pools()` in the studio say what a frame costs and what is in it.

## A turn through the forms

```bash
cd ../bower-blender && python scripts/tour_states.py ../drawings-in-code/tours/first/tour.json   # every state, and a trial building at each form
cd ../drawings-in-code
node pipeline/tour.mjs first grow              # the same planting, ten years, on each form (--again: on all of them afresh)
node pipeline/tour.mjs first film              # exports/tour-first/tour-first.mp4
node pipeline/tour.mjs first film --still=12.5 # one picture, 12.5 s into the film
node pipeline/tour.mjs first film --still=7 --back=0.5 --lift=3.5   # the same from nearer and higher, to look at joints
```

A film of the room going from one form to another with a planting on it, while a year of seasons goes by and the
camera goes round. A tour is described in `tours/<name>/tour.json`: the forms (each sets some of the building's
controls, as its sliders do), and how the film is timed. `tours/first` goes from the lantern as designed to a flared
basket, an open oculus, the oculus turned down, a trunk standing on the floor, a tall close room, and back.
The planting is the one the other drawings use (`npm run plant`, then `--specimen=3 --tall=wisteria:4`), unless
the tour's `planting` says otherwise. Every form, the snapshot's own too, is grown as a trial under
`scenes/trial-tour-*`, so one command grows them all alike and no snapshot's scene is touched.

What it is, and is not:

- **The timber is the generator's at every state, joints and all.** Between two states a timber is moved point
  by point, and it is cut where it then crosses the others: each state carries the laps the building's joints
  code sets out for it. A timber is drawn as the generator's own simpler model of a milled piece, built here
  from its centre line: flat-walled laps, ends cut to their planes. It is not the milled mesh of a snapshot, so
  there are no housings, seats or splayed walls; a rib's end runs into the member it meets; and a lap too
  oblique or too near an end to step in is left uncut in both members (about 24 of 780 on the flared basket).
- **The lattice re-forms as the form changes**, and that is the generator's doing: a rib is drawn into a pier
  and stands on the floor, or lands on an arch, and which it does changes at once (`bower-blender`, README, "A
  tour of forms"). The film shows such a rib running out to its new foot or drawing back from its old one.
- **A planting is grown on each form, and on nothing between.** Away from its form a planting is carried: every
  stem point that lies on a timber keeps its place along that timber and its side of it, and what stands on it
  goes with it; shoots that hang free keep their shape. Across the middle of the way from one form to the next,
  one planting is dissolved into the other, picture into picture. So the film is taken once for each form and
  the takes are laid over each other.
- It is a picture of the forms one room can take, each with the same planting grown on it. No building moves, and
  nothing grew on the states in between. The line under the film says so.

A take draws the plants afresh for every picture in which the form has moved, so a film takes about as long as
its pictures number in seconds, several times over. `--fps`, `--scale` and `--size` make a quicker one to judge
the movement by.

## Plates for the presentation

```bash
npm run plate                     # every plate described in plates/ -> exports/deck/<name>.png and .webp
npm run plate -- 05-shaded-room   # one of them
npm run plate -- 04-plants-make-space --timber=wood    # the same with the timber in its colour: <name>-timber
npm run plate -- 04-plants-make-space --mode=light     # one mode of a piece again, leaving the others
```

A plate is a drawing made to fit one space in the presentation, on that page's paper and in its ink, with
nothing on it but the drawing. Each is described in `plates/<name>.json`, not drawn by hand, so the same command
makes it again from a new snapshot. A description is a `row` of panels (a view at a moment, with the sun of a day
and an hour), or the room `round`: the whole room unrolled as seen turning on the spot in the middle of it, where
each bay can be drawn at its own moment, so a turn of the room is also a passage of time. `shows` in each
description says what the plate shows, for the caption.

A description with `modes` makes a **piece** instead: a drawing to turn, scrub and play. Each mode is drawn at a
list of moments, and those frames go into `exports/deck/<name>/` with a small player (`deck/player/`): an
`index.html` that needs nothing but the files beside it. Dragging turns the room or moves along the day, the line
of time scrubs, and left alone it plays. On paper, or with `?print`, it shows one still for the mode, which is
also saved as `poster-<mode>.png`. Set into a slide with `?embed` it shows only the drawing, and the slide can
drive it (`__setMode`, `__setT`, `__play`, or the same by `postMessage`), as it does the factory drawings.

| Description | For |
|---|---|
| `04-plants-make-space` (piece) | Slide 4. Time, which it opens on: the whole building from above, on the approach and from inside, through design, assembly, planting, establishment and a year of seasons. Space: the room unrolled, from installation to established and through a year. Light: the floor in plan with its shade, frame alone beside established, through a midsummer day. Made in ink and, as `04-plants-make-space-timber`, in timber. |
| `05-shaded-room` (plate) | Slide 5, Shaded room: the shade wanted, the ways up from the soil, a pier with its lines |

The views a plate can use beyond the studio's three: `plan` (from straight above, cut 2 m up, so that what
shows is the floor, the shade on it and the piers with what grows at them; the arches and the crown overhead are
drawn broken, and a small red sun stands on the side the light comes from) and `round`.

### The same view, grown again

```bash
node pipeline/again.mjs                 # deck/grown-again/piece.json -> exports/deck/06-grown-again/
node pipeline/again.mjs --frames=keep   # lay out again from the pictures already made
```

One view on one day from several grown runs of the same planting: the same building, the same plants in the same
beds, the same care, and another seed. The page turns one picture from one run to the next, so the timber holds
still and the plants do not. It is laid out as a station page of the factory drawings is: a name, one short line
for what is happening now, the steps, and the same plain questions beside it (what happens, what is Bower's, still
to prove). `?embed` shows only the drawing; `?print` shows the same band of each run one above another, which is
also saved as `still.png`.

A first version set the runs against each other in red, with a measured bar for each of four marked places and a
scale of eight steps under the picture. It showed too many things at once to be read and was taken out (it is in
commit `8e53829`).

## Vignettes

```bash
node pipeline/vignette.mjs ivy-at-a-lap           # deck/ivy-at-a-lap/ -> exports/deck/ivy-at-a-lap/
node pipeline/vignette.mjs shaded-at-the-pier
node pipeline/vignette.mjs shaded-at-the-pier --only=page   # the page and its numbers again, drawing nothing
```

A vignette shows one thing happening, so that seeing it is the explanation. The measure is the factory
drawings' station pages (`bower-factory`, `review/<nn>/`): the thing itself drawn large and moving, one red
for what is moving or forced, labels of a few words on the parts they are about, steps named for what happens,
a caption of one short line, and no paragraphs.

`deck/ivy-at-a-lap` is drawn that way, and is worked out afresh for every moment: one lap of the roof, from
the two members as Blender mills them (`bower-blender/scripts/joint_detail.py`), with the view turning. It
comes in from the whole room, an ivy stem creeps along a member into the gap beside the one that crosses it,
thickens and forces the lap; the lap is milled open; the stem has room; and the view goes back out to the room
with the laps cut this way marked. It has no studio pictures: its `piece.json` asks for none.

`deck/shaded-at-the-pier` is the older kind: studio pictures of the room and one pier, made beforehand and
shown in turn, with marks and labels drawn over them where the studio says each place falls. It does not yet
show its cause happening, and is to be drawn again in the manner of the first.

`exports/deck/inhabited-room/` is not made here. It is a drawing to explore (one room, its ground, one pier,
and the pier designed three ways), packed from a Blender scene by
`../bower-blender/studies/inhabited-room/package_explorer.py`. Its own `README.md` says what it holds and how
a slide drives it.

`scenes/six-bay-meadow-v2/bower-place.json` is not made here either. That snapshot stands on sloping ground, and
`convert` strings its cables 75 mm off every leg and puts every planting place at one level. The same study's
`grow_inputs.py` writes a second description beside `bower.json` with its own cables (wider at a foot, at each
pier's own level) and its own planting places, and `npm run grow -- six-bay-meadow-v2 trained 10 7 --specimen=3
--bower=bower-place.json --name=place-10y` grows on that. The study's README says what the simulator still
gets wrong on ground that is not level.

`deck/<name>/` holds what a vignette is made from: `piece.json` (views and sets of moments, if it uses studio
pictures), `data.mjs` (what it is drawn from, worked out from the model and the runs) and `index.html` (the
page). It opens from its folder in `exports/deck/`; `.claude/launch.json` serves that folder as `pieces` on
port 5313.

## The plants at the table

```bash
node table/plants.mjs <working folder>     # one JSON object on stdout: what the plants say of the structure
node --test table/                         # its tests, on a copy of bower-blender/work/grove and of releases/crossed-willows-v1
node table/grow.mjs <working folder>       # grow the folder as it stands (npm run bonds), then say what the table now shows
```

The table is a working copy of a structure in a folder, which a hand in Blender and agents change together while
checks answer (`bower-blender`, `bower/table.py`). `table/plants.mjs` is the plants' voice there. It reads the
folder's `structure.json` and `centrelines.json` and answers in the form of `bower/notes.py` (`bower.voice/1`).
A climber, or any plant with nothing trained, is asked two things (counted under `plants` in `checks`):

- `plants.hold`: can it hold on to each cable or line it is given? The plant library's own rule says
  (`assessAttachment`), for a cable by its diameter and for timber by the round bar of the same perimeter, with
  the grasp limit the simulator's engine uses. Holds by itself is fine, a gardener ties it in is costs. Where the
  structure does not say a finish, the rule is asked both ways, and if the two answers differ the answer is unknown.
- `plants.reach`: can it get to the end of what it is given, and how soon? The route is measured from its bed
  along the points of each thing in turn. It is no only where the library publishes a length of stem shorter than
  the route. How soon is the earliest growing season the library's own figures for a year's growth allow, at the
  slow and the fast end of what is given for them. Shade and the turns a stem makes round its support are not
  taken off, so it is a lower bound and not a date.

What is planted is the design's fact and outranks the library's default. Where a plant states its stock's length
(`plants[].stock.length_m`), year 0 starts from it; where none is stated it starts from the library's nursery cane,
as the simulator's engine does. One function holds this (`plantedModel` in `table/plants.mjs`) and every sum of how
far a climber has got goes through it: cover, reach, how far up by a year, and the offer to end a route. A note that
rests on a stated stock says so ("Year 0 starts from the 1.2 m plant stated (plants[P].stock.length_m), not the
library's nursery cane of 0.6 m: what is planted is the design's fact.") and cites it in what it rests on; where the
structure gives no standing for the stock it is listed among the guesses.

A plant that does not climb, is given nothing and has nothing trained has nothing asked of it: both say unknown,
never fine.

A plant with living members is a tree trained along the timber (`bower-blender` README, "Trees trained along the
timber"), and is asked none of that: a tree neither grasps nor climbs. Each living member is asked instead, from
the library's five questions about living stems (`../Horti-code-ture/packages/core/src/living/questions.ts`,
`docs/LIVING_STRUCTURE_OBSERVATIONS.md`), counted under `stems`; each bond under `bonds`. The questions are put as
the structure grows the stem: in the ground, led and tied, cut as the plant's `cut` says, joined if it is an end
of a bond. A distance along the stem is from the ground: the straight lead from the bed to the first member, then
each member it grows on from (`after`), then along its own points.

- `living.held`: always costs, and never painted. It is tied in: how many ties (its length over `tie_every_m`, rounded up), let out as
  it thickens.
- `living.reach`: the stock's `length_m` against the stem from the ground to the end of the run. Fine where the
  stock is that long the day it goes in. Otherwise the library's `howFarLed`: by which season at the slow and the
  fast end, set against the phase in `counts.by` (there by then even at the slow end fine, not even at the fast end
  no, between unknown). Unknown where the library has no figure, quoting why.
- `living.bend`: the run's `tightest_bend_m` against `howTightBend` for a stem of the stock's diameter. A straight
  run is fine and rests on nothing.
- `living.thick`: one note for each member with `counts`, carrying `"phase"`, asked of `howThick` at that phase
  at both ends of the run. Fine only if at both ends the bottom of a measured range of stems is at or above the
  target; no if at either the top of one falls short; otherwise unknown. A median, a mean, a typical figure or one
  stem gives neither, and the note names which it is and of how many. Stems measured grown otherwise than asked
  are cited as guesses, with how they differed. Unknown lists what was seen and why it does not answer, and offers
  the phase years at which a stem of the kind was measured. A member with no `counts` is unknown: nothing says
  when it would count.
- `living.carries`: one unknown note about every member. Nothing read says what a living stem or a grown join can
  carry; a test would. What `whatGreenWood` knows of each taxon is in its figures, each with its standing and read
  flag, a relative's named as a relative's.
- `bond.join`: `haveJoined` for the two plants' taxa, by the bond's `how`, `held_by` and `bark`. Seen and none
  joined is no; a known share that took is costs (plan spares); anything else unknown, saying what has been seen
  and what has not. Every bond note gives the building side's `gap_mm` and `angle_deg`, and says that nothing read
  says when a join begins to carry, so a plan's tested step has no measurement behind it. A stem held to timber is
  unknown: nothing in the library is about it.

Each of these notes keeps `text` to the answer at a glance, a sentence or two: the reason for its word and the
figure against the target. Everything else it rests on (which observation, its statistic and n, how the stems
measured were grown otherwise, what was seen and could not answer, the building's gap and angle) is in `more`, a
list of plain sentences. Nothing is dropped, only moved; whether a note rests on a guess is still worked out from
`rests_on`.

Four keys beside the agreed ones, which an older reader ignores: a note's `phase` and `more`; `paint_by_phase`,
the shape of `paint` kept for each phase (each member painted with its thick answer point by point, only at the
phase its note is about); and `stems`, how thick each member is at its foot (0 m along) at every phase,
`{"low_mm", "high_mm", "from"}`, for a drawing to size the stem by. At a phase of year 0 the stem is its stock
(`"from": "stock"`, the stock's diameter); at others it is what `howThick` says (`"observed"`) or a grown run
(`"grown"`, below), nulls where nothing answers. In `paint` each member is painted along its points with the most
pressing of `living.reach` and `living.bend` (`living.held` is upkeep, not a judgement of the shape, and
`living.carries` is the same for every stem, so neither is painted), and each bond is one letter (`step_m` 0).

A grown run ranks below a measured range of stems and above nothing. Where `scenes/<the structure's name>/bonds/bonds.json`
(`npm run bonds`, below) says it was grown from the folder as it now stands (its `of` is the voice's `of`), the
thick note adds what the simulator grew by that phase, at the foot and at each bond, cited as guesses (its
thickening is a provisional assumption). It gives the word by the same rule (fine if every low end reaches the
target, no if any high end falls short) only where no measured range does, and the note is then marked as resting
on a guess. `stems` takes its foot from it, `"from": "grown"`, where no measured range answers. A run for another
state, or one that does not say its state (any report made before 9 December 2026), answers nothing, and the note
says one exists. A working copy made by `bower.table start` is not byte for byte its release, so a run grown from
the release does not answer for the copy: grow the copy itself.

**The record.** Where the working folder holds `record.jsonl` (`bower-blender` README, "The record"), two more
checks answer, and neither appears without one:

- `record.stems`, for each living member measured: its latest measurement (how thick, how far along it, the day,
  how many growing seasons after planting) against its `counts`. Fine once it has been measured at or above that
  thickness; no where the day it was due has passed and it is still short; otherwise unknown, with how far it has
  to go and in how many seasons. Where a grown run for this state gives a figure at the foot for that same season,
  or the library has stems measured at that age and place, the note says whether the measured stem is ahead of or
  behind it and by how much. A measurement's standing is measured.
- `record.bonds`, for each bond with a recorded state: the latest state and day against its plan. No if it has
  parted, or if a planned step's day has passed and the state recorded is below it; fine if it has reached every
  step due by today. Today is the later of the system clock's day and the last day in the record, and the note
  says which was used.

Days come from `"planted_on"` in `structure.json`: phase year n falls on that day n years on, after n growing
seasons, as `pipeline/bonds.mjs` (`phaseCalendar`) turns a phase year into a date. A measurement's season is the
count of anniversaries of planting that have come by its day. With a record and no planting date, one unknown note
says a recorded day cannot be set against a year, with the move `python -m bower.table planted <folder> <date>`.
In `living.thick`, a measurement on or after the phase's day at or above the target makes that phase fine, resting
on the measured figure; the note says it is the record's.

**Growing a working copy.** A designer's one command for it is `python -m bower.table grow <folder>`, and every note
and move that sends a designer to a growth run says that command and no other (`plants.mjs` `GROW_COMMAND`). The
table runs `node table/grow.mjs <working folder>`, which runs `pipeline/bonds.mjs` on the folder (the
script `npm run bonds` runs, called and not copied), with `--no-drawing` unless `--drawing` is given since the
table reads only `bonds.json`; other options (`--planting-year=`, `--seed=`, `--out=`) pass through. It writes to
`scenes/<the structure's name>/bonds/`, which is where the voice looks, stamped with the folder's state. Then it
asks the voice and says in two or three sentences what the table now shows. Two stems over ten years took five
seconds on 9 December 2026; a structure with many stems takes longer, so run one heavy job at a time.

Before anything heavy starts, the plan is handed to the simulator's own check with nothing grown (the folder is
converted, read, and given to `plantingOn`, which is where a plan is refused). `node table/grow.mjs <working
folder> --check` does only that, in about a second, and needs no turn at the laptop: "The simulator accepts the plan
of hedgescreen: its 17 plants can be grown as planted, from 2027 for 10 years. Nothing was grown (a dry run)." A
refusal is said in the designer's terms (which plant, which support, what is wrong, what to do), and where the tool
put the plant there itself it says the fault is the tool's. It exits 0 where the plan is accepted, 1 where it is
refused and 3 where it could not be checked because the plant library is not installed. A real grow runs the same
check first and stops there on a refusal. Run `--check` before waiting for the laptop: on 10 December 2026 a grow
waited a day for its turn and stopped in one second on a plan the simulator refused.

A place along a line is written to the simulator rounded down to the millimetre and never past the line's end
(`pipeline/structure.mjs`). Rounded to the nearest, the far end of a cable 0.68705 m long was written as 0.6871 m,
which is off the cable, and that was the refusal above.

Every figure an answer rests on is named with its standing, and a guess is called a guess in the words. Where the
library has no rule or no figure, the answer is unknown and says what is missing. It takes about a third of a
second on crossed-willows-v1, most of it loading the library, and needs no `npm install`: without
`Horti-code-ture/node_modules` the taxon and observation files are read as plain JSON, and with it the library's
own readers check them.

**What is known of each kind's green wood** (`living.wood`, and `green_wood` in the answer, by taxon): how stiff,
how strong in bending and how heavy the library's own `whatGreenWood` says living wood of that kind is, each with
the observation it comes from. A relative's figure or a specific gravity is listed and never passed off as this
kind's. The building side holds no plant figure, so this is how a standing check there will come by one. For
white willow today: one stiffness, measured on branches, and no weight, so the answer is unknown.

**Can each plant reach from its bed to the first thing it climbs?** (`plants.lead`). The simulator refuses to grow a
climber whose lead has more free stem between its bed and where it is first tied than a shoot of its kind stands out
unsupported. A designer met that only when a growth run failed, so the voice now says it while the design is drawn:
"1.0 m of free stem from W.bed to B1.c1, and the library gives 0.8 m (a provisional assumption, so a guess)". A no
offers the bed moved to within reach (a whole command, and it says which other plants the bed takes with it), a
nearer thing to start on, or a cane across the gap. Where the library gives no such figure for a kind
(`mechanics.searcherReachM`) the answer is unknown and names it.

**A route is one path.** A plant's `climbs` is a route in order: it leaves a cable where the next one meets it. The
cover and reach notes say where each plant leaves each cable, and a cable that is only partly on anyone's route gets
a note of its own with the length nobody climbs (`on_routes_m`, `on_no_route_m`, `plants`) and the offer that would
cover it.

**How thick each trained stem is, year by year** (`living.thick`, `thickness_by_phase.<phase>` with `low_mm`,
`high_mm`, `from`, `status` and `missing`), so a picture can draw the stems thickening. Where no measurement of that
kind at that age exists the year is unknown and says which is missing: for white willow today, years 3 and 5.

**What the grown planting hides, and how much it shades** (`grown.hides`, `grown.shade`). A screen is designed to
hide a wall by some year, and at the table nothing could say whether it does: cover is metres along a cable and the
library gives no crown. A grown run has the plants themselves, every stem and every leaf with the days it is on the
plant. Where a folder has places or views and phases, the table's grow keeps the run as modelled and samples each
phase at mid-June and mid-January by the run's own flush and fall dates (`pipeline/hides.mjs`; the figures go in the
run's `bonds.json` under `hides`). `grown.hides` then answers, for each neighbour seen from each place or view, the
share of its face hidden: `hidden_with_leaves_by_year.<phase>` as `{midsummer, midwinter}` (a guess: each leaf is
the library's disc, half of it counted as blocking), `hidden_share_by_year` with timber and stems only (a floor: the
stems as thin as a growing tip) and `hidden_by_timber_by_year`. `grown.shade` answers the share of a midsummer
afternoon each place is shaded with the grown leaves counted
(`afternoon_shaded_share_with_leaves_by_year.<phase>`, and the same without leaves). Each note names its run (seed,
the day it was grown, the simulator's commit) and says which figure is the floor and which the guess. It is one run
on provisional assumptions, a scenario and never a promise. Where the folder has not been grown, or has changed
since, the answer is unknown, says so first and gives the command that grows it; a stale figure is never given.

**How much of each support the grown stems cover** (`grown.cover`). `plants.cover` gives the most the library's
pace allows along a route; a grown run says what the stems did. For each cable or line a plant is given to climb
(`climbs`), the growth step measures, at the end of each phase's year and in each plain run (as modelled and each end
of the growth models' extension), the length of it the grown stems are held on, for each plant and for all together
(`pipeline/cover.mjs`; `bonds.json` under `cover`). A stretch counts where a stem is held on the support in the
simulator's own record (its runs), set square onto the support's centre line and measured from its first point, a
stretch two stems share counted once: the same measure as `plants.cover`, so the two are set side by side. No
distance is chosen within which a stem counts as on a support. `grown.cover` gives, per support, the band by phase
(`figures.by_phase.<phase>` `{low_m, as_modelled_m, high_m, plants, estimate}`), one sentence where the band and the
library's estimate part, any fall with what the simulator did then, and what the simulator was not given. It is said
only for a run of this very state; a run from before the measure says so and offers the grow.

**The handover a growth run will not show** (`plants.cover`, short `a handover a growth run will not show`). The
simulator leads a stem from one support to the next only where the two touch: within half of each one's thickness and
a slack of its own (`pipeline/structure.mjs` `chainGaps`, 25 mm for two 5 mm cables). A gardener ties across a wider
gap, so the design's route stands and the library's pace is counted along it, but a growth run will stop the stem at
the gap. One note says so for each such step, waiting on the library, with the gap and what the simulator joins
within. `grown.cover`, `grown.shade` and `grown.canopy` then name the supports the run did not lead a plant onto
(`figures.not_led_onto.<support>.<plant>`: `after`, `gap_m`, `joins_within_m`, `grown_m`, `words`), so a grown figure
is never read as the design's. Where the run holds a plant's stems on the support all the same, come there by some
other way (`grown_m` above nothing), the words say that and never "leaves it out": on arbour-pl12a P1 is not led from
C1 onto S4 (120 mm) and still has up to 0.95 m on it.

**What is straight over a place** (`plants.canopy`, `grown.canopy`). For each place with a size, at each phase, a
grid of 0.02 m over the place in plan, looked at from sitting height up (`pipeline/cover.mjs` `canopyOf`): the share
with timber over it, with leaf, and with either (`figures.by_phase.<phase>.any_share` `{low, high}`). The leaf is
each plant's covered stretch by the library's pace, as a band either side of its support, as broad as its side shoots
and leaves are guessed to reach and thinner toward the tip; low and high are the slow and fast ends. Wires are not
counted. `grown.canopy` reads the same grid against the grown run's leaf discs. The two part where the run puts
leaves the estimate's one leading stem does not (side shoots, second leaders, stems off the supports) or grows slower;
the note says which is above, why, and to lean on the grown run for that state. The estimate is what moves are tried by.

Under a want of canopy (`python -m bower.table want <folder> <id> canopy <place> --by=<phase> --least=<share>`) that
the slow end does not meet, `plants.canopy` offers what would raise it, each made on a copy and measured by the same
reading, best first, three at most, each with `would` `{against, before {low, high}, after {low, high}, unit:
'share'}`: a stop taken off or moved on; a plant led onto a span over the place no plant is given; a new span between
two timbers, crossing the place where it is barest and touching a wire a plant climbs, with that plant led on or
another of its kind planted (the span and the plant as one change, `commands`). Every changed plant is held to hold,
reach (a stop fitted so every stem gets there) and the simulator's join onto the new span; each says whether a growth
run will show it (`shown_by_growth_run`). The most one adds, and what they give together, are said against the want.
Where no one move reaches it, spans are added one at a time (at least 0.2 m apart over the place, each with a plant,
eight at most, 48 tries): a set that reaches the want is offered as one change, its commands in order; one that does
not is said in the note with what the best set gives and why it stopped (`figures.wants.<id>.set`). A want of shade
gets no moves yet.

**Hardiness.** Every offer of a kind the design does not have, or of one kind in place of another, carries the kind's
hardiness rating from its record (`hardiness` `{value, status, source}`, and a short clause in its words); where it is
rated less hardy than the plant it replaces, by the library's own order, it says so as a fact about two ratings. It is
never used to drop or rank an offer.

**A figure the library is missing** is one note for all the plants it is missing for (`group` `missing:<figure>`,
`missing: [<figure>]`), naming each kind, waiting on the library. A kind put in new each year (an annual in the UK by
the library's record) is said so in every offer that names it, adds nothing at a year's end, is never offered under a
want of cover, and never given a new bed.

**One new id an offer.** Trials each pick an id free in the design, so two offers could name the same new plant, bed
or span. Before the answer is given, each new id is renumbered to the next one free across the whole answer, in its
commands, words and figures (`renameNewIds`), so any offers can be taken together.

**Containers: plants added at height** (`plants.water`, `plants.pot`, `plants.off`; `table/containers.mjs`). A
structure's `containers` are soil hung on a line or a block, put there by the table's `container` move. A plant whose
bed names a container starts its route there. On a line, the container is taken at its station along the line's
centre, moved out on the face its `side` names by half the line's section that way and half the container's own
depth (`size_mm`, where given); with no side it is on the centre line, and the cover note says so. Its plant's cover
starts in the phase the container is hung (`from`) and, once it comes off (`until`, or `until_bond` once that bond is
tested), lives on only through a bond to a plant rooted in the ground. Where plants in containers share a support
with plants below, a cover note for the support gives each plant and the sum counted once.

- `plants.water`: does anything water each container? Yes exactly where a water route's `serves` names it; that is
  the only place watering is said. A container nothing waters is no. A bed in the ground is unknown (rain and soil
  are not held).
- `plants.pot`: is the container big enough for the years it is there? Its litres and growing seasons are stated.
  The answer is fine, no or unknown against the soil a plant of that kind needs at that age (`roots.soilVolumeL` in
  the library), which is not held for any kind yet, so today it is unknown. A season's water use
  (`water.seasonTranspirationL`) is said where held.
- `plants.off`: when a container comes off, is its plant joined to one that stays? No where nothing joins it.

### The sun at the table

```bash
node table/sun.mjs <working folder>        # one JSON object on stdout: what light each plant gets
```

A second voice, asked whenever the structure has plants (`sun.light`): does each plant get the light its kind
needs, where it is put? It asks the plant library's own light model (`packages/core/src/light/`) and holds no plant
figure itself. Light is read along what each plant grows on (its cables or lines, or a trained tree's stem) and at
its bed, with every timber line as drawn in the way. The word comes from the library's own rule: hours of direct
sun on a clear midsummer day, sorted into the RHS's classes, against the classes the plant's profile accepts.
Within them is fine, shadier is costs, sunnier or a profile the library cannot read is unknown. The library never
says no about light, so neither does this.

- It needs `site.latitude_deg`. Without one it gives a single unknown note with the move that sets it
  (`python -m bower.table site <folder> --latitude=<degrees>`), and never assumes one. `site.north_deg` is where
  true north lies, in degrees clockwise from +Y.
- It is the light of the bare structure, with nothing in leaf: the most a plant will get. The leaves of other
  plants, the trained stems themselves and anything beside the structure are not counted, so a fine is marked with
  the year of planting where the structure has years, and nothing is said of later years.
- Only the RHS's three thresholds are published figures. The reading of each profile's words, where light is
  sampled and the season's shares are provisional assumptions, so every note is marked as resting on a guess. What
  every answer rests on is said once, in the check's own `more`.
- The rule is copied from the library's `lightReport` (`sim/light-report.ts`), which cannot be called without a
  growth run; a test holds the copy to the original, and the copy goes when the library gives the rule by itself.
- Light only: nothing here is about warmth, wind or shelter. About half a second on 24 lines.

### What the planting gives back

```bash
node table/gives.mjs <working folder>      # one JSON object on stdout: what the planting gives back, and what is not known
```

A third voice, for a structure with plants, on what a Bower gives back. It measures and does not judge: a note that
states what is there is marked `"measure": true`, and its text never praises or warns. Where a figure is missing the
answer is unknown and names the figure. It asks the plants' voice (`plants.cover`, `plants.leaf_area`), the sun voice
(`sun.place`), the plant library, the building's book (`bower-blender/book/standing.json`) and, where there is one, a
grown run of this very state of the folder. The geometry (the timber's volume, the faces of the blocks, the share of
a face behind the cover) is in `table/account.mjs`, which makes no figure about plants.

The building's book is not in the public repository. The voice finds it where `BOWER_STANDING_BOOK_DIR` says, else
in `bower-blender/book`; with none, the timber is given as a volume and its mass and carbon answer unknown, for the
maker to give. Where the table already holds the plants' and the sun voice's answers for this very state, made by
this very code, the voice reads them (`voice.plants.json`, `voice.sun.json`) and otherwise works them out itself,
once, with one opening of the library: the answer is the same either way, and its `work` field counts what was done
(`plants_speaks`, `sun_speaks`, `answers_read`, `library_opens`), which is what the tests hold in place of a time.

- **Leaf facing out, by year** (`gives.leaf`): the plants' own `plants.leaf_area`, slow to fast growth, with how
  many of the library's figures it rests on are guesses. It is the area of the cover's outline facing out, not leaf.
- **Shade** (`gives.shade`): for each place, the hours of a clear midsummer day it is without direct sun at its
  middle and the share of the afternoon the timber shades there, from the sun voice. Not built: the area shaded
  (only the middle of a place is read), the shade on a block's face (the sun voice reads places, not faces), and
  what the cover adds. The last waits on a leaf area index in the library; where every kind has one, the voice gives
  the leaf in the cover by year (the cover facing out times the index) and still leaves the light it stops to a
  grown run's `grown.shade`.
- **A wall covered** (`gives.wall`): for each face of a block, the share behind the cover's outline seen straight
  on, by year, slow to fast. A cover counts where its support is within 2 m in front of the face (a choice of the
  voice). An outline, not leaves: how much light gets through is not held.
- **Carbon** (`gives.carbon`), stored, not saved: making and transport are not counted.
  - *In the timber*: its volume (each member's length along its centre times its section) times the book's density.
    Dry wood is taken as about half carbon by mass, a general published figure held as our own
    (`CARBON_SHARE_OF_DRY_WOOD`). The timber's moisture is not held, so the book's density is taken as dry wood as it
    stands: a guess, which makes the figure a ceiling, with no floor until the moisture is known.
  - *In the plants not trained*: from a density of the kind's own wood and each plant's foot by year in the grown
    run's `feet` (`npm run bonds` writes it), along as far as `plants.cover` says it has got, taken as one rod of the
    foot's thickness; the note says the thickness is from the run. Without the density, or without a run of this
    state, it is unknown and says which; a run with no `feet` is said to have "no foot thickness in this run".
  - *In the trained stems*: the dry mass by year, from the kind's own density and the thickness the plants' voice
    gives each living member. A relative's density is named and not used as the plant's own.
- **Water moved** (`gives.water`): one plant's season by its kind times the plants of that kind, where the library
  holds it for every kind; else unknown, naming the kinds.
- **What is in leaf and in flower, month by month** (`gives.calendar`): one note for the whole planting, with the
  twelve months as two rows a person can read in a terminal, and each kind below. Months in flower are the RHS's,
  published. Months in leaf are the library's provisional assumptions of when leaves open and fall, and the
  sentence says they are guesses. A plant with no flowering months in the library is named as not known, never
  counted as not flowering.
- **Who else can live on it** (`gives.wildlife`): unknown today; the library has no field for it.
- **The account** (`gives.account`): the lines above in at most 120 words, for the report page: leaf, shade, a wall,
  the timber's carbon, the plants' carbon and water, wildlife. Each line says its figure and how it stands (a guess,
  the book's, not known); it claims nothing the notes do not show and uses no word of praise.

**Names the voices look under.** Five figures are not in the plant library yet. Its own session has said the names it
expects them under: `organs.leafAreaIndex`, `water.seasonTranspirationL` and `wood.basicDensityKgM3` in `model.json`,
`roots.soilVolumeL` as a series by age in `observations.json`, and `wildlife` in `taxon.json` beside `palette.role`.
The voices look for each under exactly that name (`EXPECTS` in `table/account.mjs`), so the day one lands it is read
with its status and nothing here changes; until then the note says the name and that it is not there.
`docs/for-the-plant-library.md` lists every figure the voices looked for and did not find, for whom, and what is said
without it.

It is in the table's registry (`bower-blender/bower/voices.py`), asked whenever the structure has plants, and its
calendar prints as a measure with its rows under the note.

**Each note's identity.** Every note of the plants, sun and gives voices carries a `kind`: a short fixed word for what
it says, never a figure or a year (made from the note's `short` where it gives no kind of its own; `table/taxa.mjs`
`kindOf`). Check, kind and the `about` list sorted are unique in one answer and stay the same when only figures or
wording change, so a kept answer and a fresh one are matched by them, not by their words. A note told once for many
plants is one note whatever order its plants come in.

## The design's bonds

```bash
npm run bonds -- ../releases/crossed-willows-v1        # -> scenes/crossed-willows-v1/bonds/
npm run bonds -- <structure folder> --planting-year=2030 --seed=8 --no-drawing
npm run test:bonds                                      # its tests (node --test)
```

The building side plans a bond between two trained stems as a ladder of states by phase (held by y0, grown over
by y5, tested by y10); the plant simulator predicts the states a bind passes through. This sets the two side by
side, for any structure folder (`bower-blender`, README, "Trees trained along the timber"), and is step 4 of the
plant side's note on joins (`../Horti-code-ture/docs/LIVING_STRUCTURE_JOINS.md`).

`pipeline/structure.mjs` turns the folder into the simulator's two inputs, adding nothing to the building: each
line a member, each cable a cable, each bed a station; each plant in its bed, going in with its stock's length
(`stock.lengthM`); each living member the plant's main stem, led along its line from the bed to the line's far end
(`train.along`); each bond between two stems a bind at the middle of its two `ends_m`, in its own three words, made
on the planting day if its plan holds it from y0, else on the winter visit before its phase. A bond with one end on
a line (a stem held to timber) is not grown, and the report says why: the simulator joins stems to stems only, and
a stem to timber is "later" in the note. What the simulator cannot take (a stem's gap off its face, a run along part
of a line, the stock's thickness, a cut such as pollarding) is listed under the report.

`pipeline/bonds.mjs` grows the planting in the join sensitivity's seven runs (`../Horti-code-ture`,
`sim/join-sensitivity.ts`) and in two more at the ends of the growth models' extension, then writes, in `bonds.txt`
and `bonds.json`:

- in `bonds.json`, `of`: the state of the folder it was grown from, as the table names one (sha256 of
  `structure.json` then `centrelines.json`, read as the run starts), so the plants' voice uses it only for that state;
- first, that join timings and the share of joins that take are provisional and unmeasured, and the planting year,
  which the structure does not give: 2027 unless `--planting-year=` says otherwise, stated in every output. Phase
  year n is read on the planting day n years on, after n growing seasons;
- for each step of each bond's plan, the planned state and phase and the predicted one: the phase each timing
  reaches the planned state (every join at the low end of its seasons, its own draw, the high end), whether it
  takes at all, and the state at the step's phase. On time in every case, running behind in every case, or on time
  only in some timings. A test is not predicted, and the report says what is predicted by then;
- each living member's thickness at each phase, at its plant's foot and at each of its bonds, against the
  structure's `counts` (which does not say where along the stem it is meant), with the gap and angle the building
  side worked out;
- where the plan and the prediction part, in a few lines.

Beside them it writes `stems.json`, for the table's page to draw a grown planting in 3D: the grown stems of the run
as modelled at each phase the cover is read at, taken at the same instant as `bonds.json`'s cover figures
(`cover.mjs` `stemsNow`). Each stem standing then, cut to its points standing then, is
`{plant, order, points}`. `order` is the simulator's own count (engine `axis.order`: 0 a stem from the bed, 1 a side
shoot off it). A point is where the stem touches its support, or its middle where it stands free (engine
`axis.contact`), in metres rounded to 0.01. The frame is the design's own (`"frame": "design"`): the conversion hands
the simulator the structure's points as they are, so nothing is turned back. The file carries `of` as `bonds.json`
does, and no thickness or leaves. The radius the simulator keeps is the last day's, not the phase's, so it would be
untrue for an earlier year. One stem is written on each line of the file.

**Leads.** A bed leads the simulator on to one place on the structure, its nearest joint or member end. A stool whose
stems go to several lines (the grove: one bed, three blades for each plant), or a single stem on a line the bed does
not lead on to, is converted with `train.leads` instead of `train.along`: for each stem led from the bed, the lines of
its chain in the stem's order (a member that grows on from another, `after`, is the next line of its chain, not a lead
of its own) and where on its first line it is first tied (`fromM`, the member's `from_m`, counted from the line's
first point as the simulator counts it). Each stem grows free and straight from the bed to that place, then is tied
along its chain. The lead is the stem's own: nothing is added to the building for it, and a note says each one and its
length. `stemLeadM` in `pipeline/structure.mjs` is the one measure of a lead, used by these notes and by the plants'
voice ("0.4 m of lead, then 5.8 m tied to A.E.1"). A plant with one stem on its bed's own line converts as it always
did (`npm run test:structure` holds the crossed willows to the plan made before leads).

**No bonds.** The join runs grow a planting only where it binds stems. Where no stems are bound but some are trained,
the planting is grown plainly instead, as modelled and at each end of its growth models' extension, and every stem's
thickness by year is read as after the join runs; the report says in one line that no join was asked. "Nothing was
grown" is said only of a planting with no trained stem. The join runs give the foot per plant (the thickest of its
main stems); a plain run reads each led stem's own (the simulator marks a stem led from the stool with its lead). Where
a figure stands for several stems, the report and the plants' voice say so ("one figure for the plant's 3 stems: the
thickest"), and it gives no word for one stem's own count.

It also draws `plan-and-prediction.png` (`pipeline/bonds-chart.py`, Python with PIL): each bond's planned ladder in
black against the predicted band in grey, each stem's thickness by year against its count, red where they part.
`bonds-<id>.png` sets that beside two stills of the grown structure at the phase where the bond's plan and
prediction part (or its grown-over step), taken by the plant viewer (`npm run portrait -- <taxon> --bower <file>
--planting <file>`, which plants in 2027; the still is dated in that calendar). The stills draw the simulator's
stems, which lie on whichever face of a rib it chooses, not the face the structure names.

## What is where

- `pipeline/convert.mjs` writes the simulator's input from a snapshot, and adds what the building model does not
  hold yet: the training lines, where plants go into the ground, and where a visitor stands. Plants go in where
  the timber meets the ground and nowhere else: at the piers. `--no-lines` leaves the timber bare. Which
  members carry a line follows the building model's own rule (`bower-blender`, `bower/lines.py`): the lattice's
  members that stand on the floor, and not the arches, so no line or planting is hung on a doorway.
- `pipeline/lines.mjs` lays out the training lines. A line belongs to a member: thin cable held about 3 inches
  off its outer face on standoffs, going where the member goes, up the leg, through the curve of the pier and out
  over the roof. By default every member that reaches the ground carries one, with a bed at its foot
  (`--carry=ground+ribs`, `all`, or a pattern for others). It is a rule, not a drawing: it reads any snapshot,
  so it goes on working as the building changes. Standoffs and tension are not worked out, and the rule belongs
  in the building's own generator once it is settled.
- `pipeline/plant.mjs` writes the planting from a rule: every bed takes a plant, and which plants a pier takes
  depends on the side of the room it stands on.
- `pipeline/assemble.mjs` reads the joint schedule for what has to be in place before what (a member lapped
  under another, a member housed into another) and puts the members in an order that keeps to it. It is the order
  the joints allow, not a method statement: lifting, propping and scaffold are not worked out.
- `pipeline/grow.mjs` runs the simulator and keeps the record of every stem, leaf and flower with its days, the
  design report, and `run.json` (which simulator commit, what it warned of, what it assumed). The simulator
  plants each climber as a young cane, 0.15 to 1.2 m by kind; `--specimen=3` has it go in standing 3 m with all
  its main stems started, and changes nothing else about how it grows.
- `pipeline/reseat.mjs` moves each supported stem on to the timber faces that are really there. The simulator's
  input cannot say which way a section is turned; the snapshot can.
- `pipeline/thin.mjs` drops the points of free-hanging shoots that a drawing of a whole room cannot show.
- `pipeline/clear.mjs` keeps every stem outside the timber. The simulator winds a stem round the member it
  climbs and takes no account of the members crossing that one, so a tenth of the stem as recorded stands inside
  wood. Each such stretch is taken out by one face of the member it is in, and rests on that face from then on.
  `pipeline/solids.mjs` is the timber as solids, which this and the lines both ask.
- the studio keeps every leaf out of the timber and cables as the simulator's viewer does: it gives the plants'
  view the core's `Timber`, read from the same `bower.json` the run was grown on, and a leaf is swung clear about
  its foot or turned to another way off its stem, and not drawn only if no way clears it. A tour's carried plantings have no such
  description, and there a leaf is kept only out of the support its own stem lies on.
- `pipeline/compare.mjs` sets the runs of a scene side by side: timber held, how, and what a visitor sees.
- `pipeline/film.mjs` makes the films.
- `pipeline/tour.mjs` grows a planting on each form of a tour and makes the film of it. `studio/src/tour.ts`
  is what moves the timber and carries the plants; the studio reads it only when asked for a tour.
- `studio/` is the drawing.
- `sketches/` is for trying things, and nothing in it is a drawing for the deck. `sketches/design-space/` moves
  one control of the building through a few values and draws the timber going from one to the next, with what
  can be measured off the centre lines counting beside it. Its states are made by
  `python scripts/sweep_states.py` in `bower-blender` (about two minutes, no Blender) and are not in git. Open
  `index.html` afterwards; it needs no server. A change can also have the same planting grown at its two ends,
  which adds a line of time to the page and the stems of each end to the drawing:

  ```bash
  cd ../bower-blender && python scripts/trial_snapshot.py trial-pier-120 timber.piers.ring_radius_m=1.2
  cd ../drawings-in-code
  npm run convert -- trial-pier-120 && npm run plant -- trial-pier-120
  npm run grow -- trial-pier-120 trained 10 7 --specimen=3
  node sketches/design-space/grown.mjs pier-opens six-bay-radial-v1/trained-10y-new-growth trial-pier-120/trained-10y
  ```

  A trial is centre lines only, written into `../releases/trial-*/` because that is where the steps above read
  from. It is not a snapshot: no milled meshes, no manifest, not in git, and the studio cannot draw it.

  `sketches/design-space/shaded-at-the-pier.html` is the form a drawing for the deck would take: one finding
  from growing a planting on the room, and the change to the building it led to. It is told in the deck's own
  words (We want, We ask, We reconsider) and then the same planting is grown again on the changed room. Its
  subject is what the plants did, not a parameter of the building, and there is nothing on it to set: it plays
  by itself, and the viewer may pause it or go to a step. The whole room and one pier are drawn together. It
  follows the factory drawings' rules (`bower-factory`, `docs/STYLE.md`): one red for what is moving or at
  issue, at most two leaders and one dimension at once, nothing to hover over. A version with a tag for every
  control of the building was tried and dropped (commit `6aeac0c`): organised by what the generator can vary, it
  read as a parametric model. The page with the sliders is the workbench. Both are sketches: centre lines and
  stems.

  `sketches/design-space/found-the-joints.html` is a second finding in the same form, and one addressed to
  single joints: which of the joints the mill cuts are reached by a plant that clings to the timber, and when.
  Asking again there is growing the same planting with other seeds: some joints are reached every time, some
  only sometimes. Its list is made by `joints.mjs`, which matches the places the simulator names (`j188`) to
  rows of the snapshot's `joints.csv`:

  ```bash
  npm run grow -- six-bay-radial-v1 trained 10 8 --specimen=3 --name=trained-10y-new-growth-seed8
  npm run grow -- six-bay-radial-v1 trained 10 9 --specimen=3 --name=trained-10y-new-growth-seed9
  node sketches/design-space/joints.mjs six-bay-radial-v1 trained-10y-new-growth trained-10y-new-growth-seed8 trained-10y-new-growth-seed9
  ```

  `joints.mjs` also writes `scenes/<snapshot>/joints-reached.json`, which is kept in git: it is what goes back
  to the building (`bower-blender`, README, "Joints the plants reach"). The joint drawn close to in the
  vignette is the two members as Blender mills them, before and after the building's answer, from
  `bower-blender/scripts/joint_detail.py`, which writes `joint-detail.js` beside the page.

## What this is not

The growth is a scenario on stated assumptions, not a forecast: the statement under the drawing travels with every
picture made from it. The planting is a trial arrangement, not a planting design. The timber is concept geometry,
and its colour and ageing are pictures, not models.

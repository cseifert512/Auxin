# Stems that join: how the simulator would grow them

**A design, no code.** Written 7 December 2026 by an agent session, at the owners' request, before any tree is modelled. Not reviewed by a botanist, an arborist or an engineer.

The owners mean to graft and inosculate: to bring living stems together so that they grow into one piece of wood. Today the simulator cannot hold that. This note says what would have to change, in what order, and what each step ends in that can be shown. It sits beside the other living-structure notes: `LIVING_STRUCTURE_SHORTLIST.md` (which trees), `LIVING_STRUCTURE_GAPS.md` (what is missing, section 2 for joins), `LIVING_STRUCTURE_OBSERVATIONS.md` (what is known, and the question "have these stems joined?").

## What it is for

The building side already designs a join. Its architecture note (`docs/architecture.md` at the top of the repository, kept out of the public repository for now) calls it a **bond**: two stems, or a stem and a piece of timber, a place on each, a method, and a plan of states by year, such as held in year 0, grown over by year 5, tested by year 10. It keeps three things apart: the design (what is meant), the plant library (what such plants do) and the record (what happened).

The simulator is how the library's figures are run forward on one design. For joins it should answer, year by year:

- **Has this bond grown over yet?** As a band, not a date, because nobody knows how soon joins take.
- **How thick is each stem on either side of it?**
- **What happens if the lower stem is cut?** Does the wood above live on through the join, and does the stem that is left thicken faster?
- **What has to be done, and when?** Bind, loosen the binding before it cuts into the bark, cut below.

It predicts. It never writes the record, and it never says a join has *tested*.

## The techniques, in the library's words

The plant library already has words for how a join is made (`LIVING_STRUCTURE_OBSERVATIONS.md`): `how` crossed or side by side, `held_by` tied or screwed, `bark` left or cut. Most of what the owners might do is a combination of those, not a new kind.

| Technique | What is done | In the library's words | In the first build? |
|---|---|---|---|
| Inosculation by crossing | Two rods cross, are tied, and grow into each other where they press | crossed, tied, bark left | Yes |
| Inosculation side by side | Two stems laid along each other and bound | side by side, tied, bark left | Yes |
| Approach graft | Bark shaved from both where they meet, bound; each keeps its own roots until one is cut | side by side (or crossed), tied, bark cut | Yes |
| Screwed join | Held with a screw or bolt the wood grows round | either, screwed | Yes |
| Plant addition | Many young plants raised in containers up on a frame, joined to each other, then the lower stems and containers taken away (Baubotanik) | Joins of any kind, then cuts below them | Yes, once cuts across a join work (step 3) |
| Scion graft | A cut piece with no roots set onto a rooted stem: cleft, whip and tongue, bridge graft | Not in the library's words: one end has no roots and no life of its own | Later |
| Stem to timber | A stem held to timber by a strap or fitting the wood grows round | The building side's bond with one end a line; the same states; it never knits to glulam | Later |
| Roots that join | Roots grafting underground, or aerial roots, as on the fig bridges | Not modelled: the simulator has no roots | No |

Joins between stems of one tree work the same way as joins between two trees.

## The one big change: stems become a network

**Today** every stem has exactly one parent (`packages/core/src/sim/types.ts:65`, `Axis.parent`). A plant is a branching tree. Cutting a stem removes it and everything that grew from it (`removeAxis`, `packages/core/src/sim/engine.ts:2957`). Thickening runs from each tip down to the base, adding up what every stem carries (`thicken`, `engine.ts:2994`). Two stems may lie along the same timber, but they never touch.

**Proposed**: keep two relations, and never mix them.

1. **What it grew from.** The parent, exactly as now. It never changes. Buds, laterals, leaves, the history of a stem, and the random streams all hang off it.
2. **What it is joined to.** New. A list of joins, each linking a point on one stem to a point on another, of the same plant or of another plant, of the same taxon or (later) of another.

The wood is the first relation plus the second. That can loop (two stems joined at two places) and can cross from one plant to another. A run with no joins is exactly today's run: every existing climber test must pass unchanged, and a test should say so by name.

### A join, as the simulator holds it

- where: a point on each of the two stems, and the bond it was made for, if the design gave one;
- when it was made, and by which gardener's act;
- how: the three library words (crossed or side by side; tied or screwed; bark left or cut);
- its state by day: `held`, then `grown_over`, then `merged_wood`, then `shared_ring`; or `parted`. These are the library's words and the building side's, so a predicted state and a recorded one can be set side by side;
- the tie, while there is one: when it went on, the size of stem it holds without pressing (`holdsMm`, its loop, not the band's width), whether it has been loosened.

Whether a join takes, and how many seasons each state takes, is drawn from the place the join stands (`placeRng` in `sim/rng.ts`), as fruit is. Adding or moving one join then changes nothing else in a run.

## Cutting across a join

**The rule that changes.** `CLAUDE.md` says pruning removes lineage: what is cut off goes, with everything that grew from it. After a join that is no longer true. Cut a stem below a join that has grown together, and the part above lives on, fed through its partner. Plant addition depends on exactly this.

**Proposed rule**: a cut removes whatever is left with no way down to roots. A way down may pass through a join, but only once the join *conducts*: carries water up and sugars down.

**When a join conducts is unknown.** Nothing read for the shortlist says. The proposal is to treat a join as conducting from `merged_wood` on, as a `provisional_design_assumption` with that basis: merged wood is the first state in which the two stems share tissue. A cut below a join that has not reached it kills what is above, as a cut does today. The design report says when a planned cut would come too early, and the sensitivity run says how far the answer moves if conducting starts a state earlier or later.

A stem whose own base is gone but which lives on through a join keeps its own taxon's growth rules. How much the other plant's roots speed it up or hold it back is unknown, and is provisional where used.

When the rule is built, `CLAUDE.md` should change with it ("Pruning removes lineage, unless a conducting join gives what is above another way down"), and the tests should name that clause. Built on 8 December 2026 (step 3): `CLAUDE.md` carries the rule, `sim/network.ts` applies it, and `packages/core/test/network.test.ts` names it.

## Thickening across a join

**How it works today, in plain words.** Each stem is treated as a bundle of fine pipes. Every piece of shoot needs some pipe, and the pipes of everything a stem carries run down through it. So the area of a stem's cross-section at any point is the sum of what is above that point: a little for the tip, a little per metre of stem, and a share for each branch that comes off above (`thicken`, `engine.ts:2994`; the share is `thickening.branchShare`). This is the "pipe model" of tree form.

**It carries over to a network almost unchanged.** The pipes above a conducting join go down by two ways instead of one, and are split between them.

- **How they split is unknown.** Proposed: in proportion to the cross-section of each way just below the join, a `provisional_design_assumption`. Under that rule the thicker way takes more, and two similar stems share about evenly. The one traced field figure is not against it: white willow pairs on the Munich test field have medians of 98 and 92 mm at the foot (Mylo and others 2023, in `species/salix-alba/observations.json`).
- **After a cut below a join**, all the pipes go down the way that is left, so that stem thickens faster. That is the behaviour plant addition counts on, and a film of it is the proof that the rule works.
- **Loops** are handled by giving every piece of wood a direction: towards the nearest roots, measured along the wood. Pipes run only that way, so they cannot go round a loop.
- **The join itself** is drawn as the two stems' wood together, and is not given a swelling of its own at first. Whether a join swells, and by how much, is a figure nobody has given in what was read.

Trees need thickening numbers of their own. They would go in a `model.json`, each with its standing, and be set against what the "how thick" question answers from each tree's observations. Where that answer is unknown, as it is for black willow and American sycamore trained and joined, the numbers are provisional and the report says so.

## The gardener's acts

New words for `GARDENER_EVENT` in `vocab.ts` (a word goes in there, with its mapping, before it is used anywhere else):

- **bind**: bring two stems together at a place and fix them, with the three library words;
- **loosen or remove a binding**: a tie left on a stem that thickens cuts into the bark and can strangle it. The report should warn when a tie is narrower than the stem it holds;
- **cut at a place**: cut this stem at this height. The cuts the simulator has today are routines by kind of stem (spurs, side shoots, whole axes). Plant addition needs a cut at a named place below a named join.

Later: pollard, pleach, coppice, graft a scion. Each is written in the tree files' notes today, in words (`LIVING_STRUCTURE_GAPS.md`, section 2).

## Whether a join takes, and how soon

The library's question `haveJoined` (`packages/core/src/living/join.ts`) answers from observations. Today, for every tree:

- **whether it has been seen to join**: yes for white willow, London plane, small-leaved lime, Norway maple, silver birch, alder and hornbeam; unknown for black willow and American sycamore;
- **how many seasons after the join**: unknown for all of them. White willow's one shared ring is counted from the pith, which shows that the stems joined, not how soon;
- **the share that took**: unknown for all of them.

So the simulator cannot be given these figures. It runs with provisional ones per method (a share that takes, and seasons to each state), each with its basis, and reports what hangs on them as a band, the way `npm run sensitivity -- band` does for growth: "if joins grow over in two seasons, the cut can come in year 4; if in six, year 8". A join between two taxa with no evidence still runs, and the report leads with that.

A join between two different taxa is refused at first. Whether two species will knit is a question of how closely related they are, and the library holds no figure for it. When it does, it is the same question with a pair of taxa.

## Drawing it

Visuals are proof (`CLAUDE.md`), so each step ends in something drawn.

- The render contract (`packages/core/src/render/contract.ts`) gains joins: where each is, the two stems, its state by day, the tie while there is one.
- The viewer draws a tie or a strap while a join is held, the bark closing over as it grows over, and a split if it parts. Stems already carry a radius at every point by day, so the thickening needs no new drawing.
- The first film: two willow rods crossed and tied on a specimen frame; the tie loosened; the join grown over; the lower stem of one rod cut; the stem that is left thickening faster. The second: a small plant-addition frame.

## What has to come first: a tree that can be grown at all

None of this works before a tree can be grown. A tree in living structure is led and tied along its support, as a pleached lime is, so the first version grows only that: a leader tied in along the structure by the gardener, much as the rose is tied in today, with laterals pruned. A free-standing crown comes later. It needs:

- a `model.json` and a `morphology.json` per tree, each number with its standing;
- the lengths a tied leader is led in a season, set against the "how far a tied leader is led" question;
- the tests that now keep every tree out of plantings (`taxa.test.ts`, `palette.test.ts`) changed to keep out only the trees with no growth model.

## Build order

Each step ends in something that can be shown, and leaves every run without joins as it was.

1. **A trained rod.** *(Built 7 December 2026.)* White willow first, because its evidence is best; then black willow and American sycamore, labelled provisional throughout. Led and tied on the existing engine; no joins. Ends in portraits (`npm run portrait`) of each.
2. **The join as a thing.** *(Built 8 December 2026, as stills of `examples/crossed-rods` in place of a film.)* The bind act, the join object, states by day from provisional timings, drawn ties and grown-over bark. Nothing conducts yet: a cut below a join still kills what is above. Ends in the first film, up to the cut.
3. **The network.** *(Built 8 December 2026: the cut at a place, conducting from `merged_wood`, pipes split by cross-section; `examples/crossed-rods` and `examples/plant-addition`. Stills, not yet a film.)* Conducting from `merged_wood`, cuts across a join, the pipes split between two ways down. `CLAUDE.md`'s pruning rule changes with it. Ends in the first film with the cut, and the plant-addition film.
   *The band (built 8 December 2026):* `npm run sensitivity -- joins <bower> <planting>` runs a planting with binds as modelled, with every join's seasons at the low and the high end of its method's range, with every join made to take and to part, and with conducting a state earlier and later. It gives each join's states and each planned cut's earliest safe date under each, in the "if ..., then ..." form above. The design report gives each planned cut below a join one line: its band of earliest safe dates between the low and the high seasons, said to rest on provisional figures.
4. **The design's bonds.** *(Built 9 December 2026: `npm run bonds -- <structure folder>` in `drawings-in-code`, on `releases/crossed-willows-v1`; a report line for each step of each bond's plan, each stem's thickness by phase against what the structure counts on, and a chart beside stills of the grown structure. Here, the planting plan's general `train.along` (a stem led along named members) and `stock.lengthM`, and `train.leads` (stems of one stool led free from the bed to several lines and tied along each; docs/GROWTH_WITHOUT_STEM_CAPS.md, 1.2), and the join sensitivity's thickness year by year.)* Read the bonds from the building's snapshot (through `drawings-in-code`, which joins the two), grow them, and report each bond's predicted state as a band against its plan. Ends in a report line per bond and a drawing of where the plan and the prediction part. A bond of a stem to timber is reported as not grown, as step 5 says.
5. **Later.** Scion grafts; joins between taxa; stems grown over timber; pollard, pleach, coppice; strength, which needs the join's state and size from steps 2 and 3, and figures nobody has yet (`LIVING_STRUCTURE_GAPS.md`, section 3).

## The assumptions this rests on

Every one of these is a guess until something is measured. Each goes in as `provisional_design_assumption` with its basis, and each gets a sensitivity run.

| Assumption | Proposed | Why it matters |
|---|---|---|
| Seasons from bind to each state, per method | Provisional per method | Decides when a cut below can come |
| Share of joins that take | Provisional per method | Decides how many joins a design needs |
| State from which a join conducts | `merged_wood` | Decides whether a cut kills what is above |
| How the pipes split at a join | By cross-section below it | Decides how thick each stem gets |
| Thickening of a trained tree | Provisional, set against observations where there are any | Decides every thickness the report gives |

The owners could measure most of these on one instrumented test frame (the brief's ask for small test frames and joints): bind, tape the girths each season, cut a sample join open each year.

## Open questions for the owners

1. Which methods first? Crossed and tied with the bark left is what the Munich test field measured. Approach grafts (bark cut) may take sooner, but nothing read says how much sooner.
2. Which tree first? White willow has the most evidence. Black willow and American sycamore are the owners' natives and have none on joining: a test frame of black willow would give the library its first figures for them.
3. Should stems be grown over timber fittings as well as onto each other? The building side has already designed that kind of bond, and it would need the timber in the simulator's network too.

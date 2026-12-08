# What the library and the simulator cannot hold yet, for living structure

Written 4 December 2026, beside `LIVING_STRUCTURE_SHORTLIST.md`. A list in words. The simulator behaves as it did.

**Since 5 December 2026 the library has somewhere to put what is known.** Each tree can have an `observations.json`: what somebody measured or stated, with who says so, whether it was read, how the stems were grown, and at what age and place. Five questions are asked of these files, as `assessAttachment` is asked of a climbing mechanism: how thick, how far a tied leader is led in a season, how tightly a stem bends, whether two stems join, and what the green wood carries. `LIVING_STRUCTURE_OBSERVATIONS.md` says how. So gaps 1 to 3 below are now gaps in the evidence and in the simulator, and no longer in the taxon files. What still holds, for the simulator:

- it still thickens by length carried and not by year;
- it still joins nothing and carries no load;
- it still cannot grow a tree.

**Since 7 December 2026 three trees can be grown, as a trained rod** (step 1 of `LIVING_STRUCTURE_JOINS.md`). White willow, black willow and American sycamore have a `model.json`, a `morphology.json` and a look. The simulator grows a tree that has a growth model as led and tied: one leader, tied by the gardener on every stretch, never taking hold of anything itself, its side shoots lasting a season. Each year's thickening now keeps what the stem already had (`thickening.pipesKeptShare`, set for these three only), so a rod goes on thickening after it stops lengthening; it is checked against the willow's 92 to 98 mm and the other two's stand diameters. Still a rod only: no crown, no joins, no load, and the other eight trees are as before.

The answers are mostly unknown, because the evidence is thin.

The library was made for one question: how do climbers come to cover a timber structure? Living structure asks a different one: can a plant become part of what holds the building up? The three things that question needs most are the three the library has no place for.

## The three that matter most

### 1. How thick a stem is in a given year

- **A taxon file has nowhere to write it.** `taxon.json` holds a height band and the years to reach it, both from the RHS. It has no field for a stem's diameter at an age, for a ring width, or for a rate of thickening. The figures in the shortlist (a willow's 92 to 98 mm after 11 years, a plane's 6 mm rings) are in the shortlist only.
- **The simulator does thicken stems, but not by year.** At each year's end every point of a stem is made as thick as the length of stem it carries beyond it (`thicken` in `sim/engine.ts`, the pipe model). Three numbers set it, in each taxon's `model.json`, and all three are provisional assumptions carried over from the wisteria prototype.
- **So thickness cannot be checked against a published diameter.** There is no age in the rule. A stem thickens because it has grown long, not because it has stood ten years. Site, soil and vigour do not enter.
- **Cutting does not slow it properly.** A stem never gets thinner, which is right, but a pollarded or pleached tree keeps thickening on a small crown, and the rule would stop it until the crown had regrown past its old length.
- **Only taxa with a growth model thicken at all.** Eight of the eleven trees have none (since 7 December 2026 the other three are grown as a trained rod, and thicken by year as well as by length: see above).

### 2. Stems joining

`LIVING_STRUCTURE_JOINS.md` (7 December 2026) is the design for closing this gap: stems held as a network, a join as a thing, cuts and thickening across a join, and the order to build it in. Nothing of it is built.

- **Nothing in the plant code joins one stem to another.** A plant is a tree of stems, each borne by one parent. Two stems, of one plant or of two, can lie along the same stretch of timber, and the simulator counts them until the stretch is full. They never touch, press, graft or share wood.
- **A taxon file cannot say whether a plant fuses**, how readily, by what method (crossed, side by side, tied, screwed, bark cut or not), or how many years it takes.
- **There is no join as a thing**: nothing with a place, a date it was made, a state (tied, grown together, sharing rings) or a size.
- **The gardener has no act for it.** The events the library knows (`GARDENER_EVENT` in `vocab.ts`) are tie in, train a leader, prune in several ways, and so on. Binding two stems together to fuse, plaiting, pleaching, pollarding and coppicing are not among them. In the new taxon files these are written in the notes, in words.

### 3. Load in living wood

- **The simulator carries no load anywhere.** The only mechanics is of a single young shoot on no support, bending under its own weight (`sim/free-shoot.ts`). It uses a stiffness for green shoot and for wood. It has no strength, so nothing can ever be said to be overloaded or to break.
- **A taxon file has no place** for the stiffness or strength of green wood, for the strength of a join, or for how either changes as the stem ages or rots.
- **A plant carries nothing but itself.** No stem takes weight from the building, from another plant or from a person.
- **The design report has no structural reading.** It watches for a thick stem wound round timber (a risk to the timber), which is the opposite question.

## What follows from those

### A plant cannot be part of the structure

- The library keeps two separate things: the manufactured structure, and the living plant that grows on it (the "two graphs" rule in `CLAUDE.md`). A stretch of structure is timber, cable or a tie point. It cannot be a living stem.
- So a living column or a fused lattice has no way to be described as something a climber could then climb, or as something the building rests on.
- A plant can only grow along routes on the manufactured structure. A tree standing free, on no support, has no route and cannot be grown.

### A tree is only a name and a description

- Until this note's work the library could not say "tree" at all. A plant that did not climb had to be a shrub. One word was added to the vocabulary so that the nine could be entered honestly.
- The simulator still treats any plant with no way of climbing the same way: it is left in its bed and not grown. If one of the trees is put in a planting plan today, the note the simulator writes calls it a shrub. That wording was left alone, because changing it would be changing behaviour. (Since 7 December 2026 a tree with a growth model is led and tied instead; one without is still left in its bed.)
- The eleven trees have a `taxon.json` and a profile. Eight have no `model.json` and no `morphology.json`, cannot be grown, and are drawn with the plain stand-in look; since 7 December 2026 white willow, black willow and American sycamore have both and a look of their own, and are grown as a trained rod.
- The trunk, the crown and the form a tree is trained to (standard, pollard, pleached screen, coppice stool, woven wall) have no description anywhere.

### The design table asks a tree the wrong questions

Run on 5 December 2026: the design table's plant check (`drawings-in-code/table/plants.mjs`) on a copy of the grove with three of the trees put in it. It asks the library its two questions, which are a climber's: can the plant hold on, and can it get to the end.

- **A white willow and a London plane, each given a rib to be led up:** "no" to both questions. In the library's words the tree "is a shrub", and "it does not climb, so it gets no further than its bed". The way out it offers is to give the support to a climber.
- **A small-leaved lime given nothing:** "fine", resting on no figure. That only means it needs no hold. It reads as a pass.
- **The words come from here.** The rule for holding on (`assessAttachment` in `packages/core/src/attachment.ts`) answers any plant with no climbing mechanism with "a shrub is not a climber". It was left alone for the same reason as the simulator's note.
- **What is wrong is the question, not only the word.** A tree in a living structure is led and tied, as a pleached lime is. What a design needs to know of it is how far a tied shoot can be led in a year, how thick the stem is by which year, and whether two stems brought together will join. The library has no rule for any of the three, and no figure in a form a program can read.

So the eleven trees can be named in a design today, and the table's answers about them are not to be trusted either way.

### Smaller things the taxon file could not take

- **No place in the palette.** `palette.standing` offers primary, core, conditional, optional, annual and ground companion: all places in a planting of climbers. None means "candidate for living structure". The nine are entered as `conditional`, with the role written out in words, and are in no planting.
- **The palette's rule that every plant's flowering wood is known** no longer holds for all taxa. For eight of the eleven trees no source read says which wood carries the flowers, so it is `unknown`. The test now asks it of the climbers and the shrub only, and lists the trees for which it is unknown.
- **Years to maturity had to be a closed range.** The RHS says of hornbeam "more than 50 years". The field now accepts an open upper end, as the height field beside it always has.
- **Climate is the RHS hardiness rating and nothing else.** There is no field for a USDA zone, for drought or heat, or for the climate of a Bower site that is not in Britain. The profiles carry these in words.
- **Roots.** The RHS says to keep willow and plane well away from buildings and drains. That is a sentence in the notes; nothing can check a planting against it.
- **Decay.** Wood rotting behind pruning wounds is not modelled, and a plant has no lifespan or decline.
- **A figure in a taxon file cannot say whether its source was read or only seen cited.** The design table's book of figures has a flag for exactly this. Here it can only go in the words of the `basis`. An observation can say it (`read`, and `via` for the account that was read), but `taxon.json`, `model.json` and `morphology.json` still cannot.
- **The design table's four standings and the library's eight do not line up one to one.** "Measured" in the design table means anyone's measurement; here it means Bower's own, and someone else's is `peer_reviewed`. "Given" has no status here at all. The shortlist has the table.

## What was changed to let the trees in

Two widenings of the schema and nothing else in the code that runs:

1. `tree` was added to the life forms in `packages/core/src/vocab.ts`, and the check in `packages/core/src/taxon.ts` that a non-climber must be a shrub now reads: a shrub or a tree.
2. The upper end of `size.rhsYearsToUltimate` may be null, meaning "more than".

Neither is read by the simulator. Tests that counted 17 taxa, or expected the one non-climber to be the shrub, were brought up to date, and the viewer was given a stand-in module for each new taxon, as its own test requires.

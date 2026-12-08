# Observations of living stems, and five questions asked of them

Built 5 December 2026. The design was agreed with the design-table session that works in `bower-blender/`, which asks these questions from its plants' voice (`drawings-in-code/table/plants.mjs`). The simulator does not read any of this: its behaviour is unchanged.

The library was made to answer how climbers cover a timber structure. Living structure asks something else: how thick will this stem be by then, will these two stems join, and what can the wood carry? `LIVING_STRUCTURE_GAPS.md` says why the taxon files could not answer. This is the place the answers come from now: what somebody measured or stated, and questions asked of that. There is no curve and no default. Nothing is carried past the ages observed, and nothing is borrowed from another species.

## Where it is

| What | File |
|---|---|
| A taxon's observations | `species/<id>/observations.json`. A taxon with no file has none |
| The words | `packages/core/src/vocab.ts`, section "Living structure" |
| The shape of an observation and of an answer | `packages/core/src/living/types.ts` |
| The reader, which checks a file | `packages/core/src/living/schema.ts` (`parseObservations`). Needs zod |
| The five questions | `packages/core/src/living/questions.ts`. Loads in Node with no `node_modules`, as `attachment.ts` does |
| Reading the folder | `loadObservations` in `packages/core/src/node/load-taxa.ts` |
| Tests | `packages/core/test/living.test.ts` |

## The words

`structure.json` uses the same words for its bonds and plants. Change one only with the other.

**How two stems are brought together:** `crossed` (Mylo and others: "crosswise connection"; Wang: "crossed"); `side_by_side` (Mylo: "bending (tangential connection)"; Wang: "side by side"). Filing Mylo's words under `side_by_side` is this library's reading. **What holds them:** `tied`, `screwed`. **The bark:** `left`, `cut`.

**How far a join has gone:** `held`, `grown_over`, `merged_wood`, `shared_ring`, `parted`. Only `held`, `grown_over` and `parted` can be seen without cutting the join open. No source read says what the wood is doing under a join that has grown over.

**How a stem is grown**, four things said apart: rooted in `ground` or `container`; support `free` or `led_and_tied`; cut `not_cut`, `pollarded`, `coppiced`, `pleached` or `clipped`; `joined` or `not_joined`. A question says all four. An observation may say `not_said` of any, and not said counts as a difference.

**What an age is counted from:** `plant` (from seed or cutting), `planting`, `joining`, `section_rings` (rings counted from the pith in a cut section: the age of the wood there, not of the plant, not of a join).

## An observation

One thing somebody measured or stated. Its fields:

- **What:** `quantity` (each with one unit: `OBSERVATION_UNIT` in `vocab.ts`), `value` (one figure, or a low and a high), `statistic` (`single`, `median`, `mean`, `range`, `typical`, `count`, `not_said`), `spread`, `n`, and `says`, the source's own figure or words.
- **Of what:** `subject` (the plant as the source names it; `this_taxon`, `variety` or `relative`; `stem`, `branch` or `aerial_root`), `age` with its clock, or null, and `at`: metres above the ground or above a join, breast height, or not said.
- **How grown:** `grown`, the four words and a place. For a join, `join`: the other plant, method, what held it, the bark, and the state reached. A strength says how it was `loading`. A gain says the years `overYears`. A bend radius says the stem diameter `atDiameterMm`. A season to a join's state says what it is `counted` from.
- **Who says so:** `status`, `source`, and `read`, whether that source was itself opened. Where it was not, `via` names the account that was.
- **Bower's own:** status `measured` is Bower's own measurement and only that. It carries a `record`: site, date planted, date measured, the structure and the line of that working copy's `record.jsonl`. Someone else's measurement is `peer_reviewed`.

The reader refuses:

- a status that is a choice or unknown, because an observation is evidence;
- `measured` without a record, and a record on anything else;
- a source read that is not an https URL, except Bower's own record line;
- a source not read with no account named;
- a unit not its quantity's;
- a median given as a range, and a range given as one figure;
- a join without what was joined, and join details on anything else;
- an id that does not begin with its file's taxon id, or is used twice.

## The five questions

Each is a pure function. A caller hands in the taxon's observations, from `loadObservations` or from `parseObservations` on its own reading of the file, and gets an answer. No engine, no growth run: a thousand asks take about 20 ms.

| Question | Function | Asked with | Answers with |
|---|---|---|---|
| 1. How thick | `howThick` | taxon, seasons since planting, stock (diameter, age, either unknown), how grown, distance along the stem from the ground | a low and a high in mm |
| 2. How far a tied leader is led in a season | `howFarLed` | taxon | a low and a high in m |
| 3. How tightly a young stem bends without harm | `howTightBend` | taxon, stem diameter | least radius, low and high in m |
| 4. Join | `haveJoined` | two taxa, method, and what held it and the bark if wanted | seen (yes, no, unknown); largest count of pairs seen joined; seasons after the join to merged wood and to a shared ring; share that took; strength of a grown join |
| 5. Green wood | `whatGreenWood` | taxon | stiffness, bending strength, strength along the grain, weight per volume |

### Every answer

- `known`: false is unknown, and then `value` is null. There is never a default.
- `value`: where it is a low and a high, each end names the one observation it came from (`from`).
- `why`: one sentence in plain words, to quote.
- `restsOn`: every observation used, whole, with `how` it was used.
- `pastObservedAges`: the age asked is beyond every age observed.
- `grownDifferently` and `differences`: what was used was grown differently from what was asked, each difference in words ("observed in containers, asked in the ground").
- `alsoSeen`: what bears on the question and could not answer it, each with `whyNot`, and `wouldAnswerAt`, the seasons since planting at which it would have answered where the stock's age lets that be worked out.

### The rules

1. Only the taxon's own observations answer. A relative's or one variety's figure goes to `alsoSeen`, saying so.
2. **How thick** answers only where an observation was made. In the foot (up to 0.3 m, agreed with the design table) a distance along the stem and a height are the same. Above it, a height is not a distance along a stem led along a rib, and no source read says how a trained stem tapers, so up the stem the answer is unknown.
3. **How thick** answers only at ages an observation covers, on a clock the question can be put on. A plant's age needs the stock's age, and rings counted in a section are on no clock the question has. Nothing is carried past the ages observed, or before them.
4. A ring width answers only across ages its source covers, added to the stock's own diameter. A gain answers nothing until something gives the size it started from.
5. **Join** counts seasons from the join only. A ring counted from the pith shows that stems joined, not how soon.
6. A share that took comes only from a count of pairs tried. A study that sampled joins that had formed gives none.
7. **Green wood:** a specific gravity is dry matter per green volume, not the weight of living wood, which is mostly water. It is listed and answers nothing.
8. Low and high are the lowest and the highest figure among the observations used. A median, a mean, a typical figure or a single stem says nothing of the thinnest or the thickest stem. The answer gives the statistic and `n` of each end so the caller can say so.

## What has been entered

From `LIVING_STRUCTURE_SHORTLIST.md`, each figure re-checked against the saved text of its source on 5 December 2026: 45 observations of eight trees. Turkish hazel has none.

| Taxon | Observations |
|---|---|
| White willow | Test-field stem diameters at the foot and above the join, medians of 17 pairs (Mylo and others 2023, Table 1); 17 pairs seen joined; one traced pair's shared ring in year 6, counted from the pith; green branch stiffness about 5 GPa (van Casteren 2012, known only from Middleton 2023's account); a variety's girth (Bean); black willow's green wood (Wood handbook), a relative's |
| London plane | The same test field, 8 pairs; merged wood in year 2 in one traced pair, counted from the pith; American sycamore's green wood, a relative's and one parent's |
| Small-leaved lime | Pairs seen joined at the Delft pavilion, crossed and side by side, how many not read (Wang 2024); stem area gain of 59% and 105% in two years with no size to start from; American basswood's green wood, a relative's |
| Hornbeam | Two old pollards' girth gains over 110 years; one fused hedge tree (Trees and Shrubs Online) |
| Rubber fig | Joins of aerial roots on 48 bridges (Ludwig and others 2019); weeping fig's join strength of 0.75 MPa, a relative's (Wang 2024) |
| Norway maple, silver birch, alder | 2, 4 and 1 pairs seen joined on the test field; paper birch's and red alder's green wood, relatives' |

Held out until re-read from the PDF itself: the plane and common lime ring widths of Forestry Commission Information Note 12, which were read by counting columns in a text copy.

## What the answers are today

Asked of a tree led along a rib in the ground and not cut:

- **How thick:** white willow and London plane answer only at the foot, only for plants about 9 to 14 years old, from medians of stems kept nine years in containers and pollarded. So the answer is marked grown differently and rests on medians. At every other age and place, and for every other tree, it is unknown.
- **How far a leader is led, how tightly a stem bends:** unknown for every taxon. Nothing has been entered.
- **Join:** willow, plane, lime, maple, birch, alder and hornbeam have been seen to join their own kind. How many seasons after the join is unknown for all of them, and so is the share that took and the strength of any hardy tree's join. Two different taxa: unknown.
- **Green wood:** white willow's stiffness, from an account of a study not read, measured on branches. Every other figure is a relative's.

The answers change when someone enters better observations, above all Bower's own, with their record.

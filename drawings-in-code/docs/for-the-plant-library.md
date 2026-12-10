# For whoever is working on the plant library

Written 9 December 2026 from the `drawings-in-code` side, after the table's voices (`table/plants.mjs`,
`table/gives.mjs`) were asked about two designs: the facade (four climbers on a timber frame before the south face of
a house) and the hedge screen (three climbers, one of them in a container hung at height). It lists each figure the
voices looked for in `Horti-code-ture` and did not find: what it is, which kinds it was wanted for, which question it
would answer, and what the voice says without it. It gives no plant numbers: each figure belongs in the library,
sourced and labelled with its status, as `Horti-code-ture/CLAUDE.md` asks.

The kinds on the two designs: *Trachelospermum jasminoides* (facade only), *Akebia quinata*, *Lonicera henryi* and
*Clematis armandi*. Where the same gap is in other kinds of the library, they are named too, from the library's own
files as they stand today.

## What a missing figure does at the table

A voice never fills a gap with a figure of its own. The question is answered `unknown`, the note waits on the
library (`waits_on: "library"`), and the figure is named by its id. Notes for the same missing figure are told as one,
so a person sees one line for each gap, with the plants it holds back. Where the library's figure exists but is a
provisional assumption, the voice uses it and says it is a guess; those are not listed here.

## Names the library's session expects

The library's own session read the first version of this page and said what shape it would hold each new figure in.
Five of them have no group in the library yet: their vocabulary goes into `vocab.ts` first, when they are added. The
names below are the ones that session expects, and **none is there yet**. The voices already look for each under
exactly that name and in that place (`table/account.mjs`, `EXPECTS`), so the day one lands it is read, with its status,
and nothing on this side changes. Until then the voice says the name and that it is not there.

| Name | Where | What it is |
|---|---|---|
| `organs.leafAreaIndex` | `model.json` params | m2 of leaf for each m2 of cover |
| `water.seasonTranspirationL` | `model.json` params | litres of water one plant uses in a growing season (the session also offered a figure for each m2 of leaf; the voices read the one-plant figure) |
| `wood.basicDensityKgM3` | `model.json` params | kg of dry wood for each m3 green: kg/m3, not a specific gravity, to match the library's units |
| `roots.soilVolumeL` | `species/<id>/observations.json`, a series by age | litres of soil a plant needs at an age (`age.years`): probably a series, not one value |
| `wildlife` | `taxon.json`, beside `palette.role` | its value to wildlife; not in `model.json` |

A stem's thickness by year is not one of them: the library does not hold it as a figure. It holds what lies behind it,
the thickening model's figures (`thickening.*` in `model.json`) and measured stems in `observations.json` (quantity,
value, age, how it was grown, status, source), so far only for the trees. So the voices ask for it in two other ways:
from a grown run of the design (`npm run bonds`, which now writes each plant's foot by year as `feet` in `bonds.json`,
from the same reading join-sensitivity's `foot` and `footByYear` give), and from an observation of the kind's foot
diameter at a known age (`stem_diameter`).

## Missing on these two designs

| Figure | Wanted for | Question it would answer | What is said without it |
|---|---|---|---|
| `sideShoots.lengthM`, with `sideShoots.bearingWoodAgeYears` (how long side shoots get, and on wood how old) | *Clematis armandi*, on both designs | `plants.cover`: how broad its cover gets on older wood, so how much of a face it hides | Its cover is drawn as broad as its leaves only, and said to be the least it is. The cover note says the library holds no length of side shoot for it. |
| `organs.leafAreaIndex` (not there yet) | Every kind on both designs | `gives.shade`: how much leaf is in the cover; `gives.wall`: what lies behind the outline of the cover | The shade the timber casts is given; what the cover adds is unknown. A wall is said to be behind the outline of the cover, not behind leaves. With it, the leaf in the cover is given by year; how much light that stops is still left to a grown run's `grown.shade`. |
| `water.seasonTranspirationL` (not there yet) | Every kind on both designs | `gives.water`: how much water the plants move in a season | Unknown, said once for the whole planting. With it, one plant's season times the plants of each kind. |
| `wood.basicDensityKgM3` (not there yet) | All four kinds | `gives.carbon`: the dry mass, and so the carbon, in the plants | Unknown for each kind. The timber's carbon is given (from the building's book); the plants' is not. |
| A stem's thickness at the foot by year: from a grown run of the design, or an observation of the kind's foot diameter at a known age | All four kinds | `gives.carbon`, with the density above: how much wood there is in each stem | Where a grown run of this very state of the folder is there, its foot by year is read and said to be from the run; the library is not asked. Without one, it is named beside the density in one note for each kind. |
| `roots.soilVolumeL` by age (not there yet) | *Lonicera henryi*, in the hedge screen's container | `plants.pot`: whether the litres given are enough for the years it is in the container | Unknown. The litres and the growing seasons are stated, so a person can judge them. With it, the container is fine, too small, or within the band at the age it comes off. |
| `water.seasonTranspirationL` (not there yet) | *Lonicera henryi*, in the container | `plants.pot`: how much a container needs watering | Not said. `plants.water` says only whether a water route serves the container. |
| `wildlife` (not there yet): on a list of plants for pollinators, food for larvae, fruit eaten | Every kind on both designs | `gives.wildlife`: who else can live on it | Nothing is said, and the note names the field and where it is expected. |

## Asked for, held on these two, missing elsewhere in the library

These did not hold either design back, but the same voices ask for them, and these kinds would be held back if used.

| Figure | Kinds without it | Question it would answer | What is said without it |
|---|---|---|---|
| `architecture.maxStemLengthM` (how long its stems get) | Campsis 'Madame Galen', *Hedera helix*, *Lonicera periclymenum* 'Graham Thomas', *Vitis coignetiae*, both wisterias, *Platanus occidentalis*, both willows | `plants.reach`: whether it gets to the end of its route or stops short | Unknown: nothing says whether it gets there. The note asks for a published length of stem. |
| `mechanics.searcherReachM` (how far a shoot stands out unsupported) | *Clematis viticella* 'Étoile Violette', climbing hydrangea, rose 'The Generous Gardener', *Wisteria floribunda* 'Macrobotrys', *Platanus occidentalis*, both willows | `plants.lead`: whether it gets from its bed to the first thing it climbs; `plants.cover`: whether it crosses a gap between supports | The library's generic figure for a woody climber not measured is used and said to be a guess, not the plant's own. The simulator itself refuses a lead only on the plant's own figure. |
| `sideShoots.lengthM` and `sideShoots.bearingWoodAgeYears` | *Clematis* 'Princess Diana', *Thunbergia alata* | `plants.cover`: how broad its cover gets on older wood | Cover as broad as its leaves only, the least it is. |
| `sideShoots.branchAngleDeg` (the angle side shoots leave the stem at) | Most kinds with side shoots, among them *Lonicera henryi* | `plants.cover`: how far out from the stem its side shoots reach | Side shoots are taken square to the stem, the most they can reach, and the note says so. |
| A growth model at all (`model.json`) | The trees and shrubs in the library (*Acer platanoides*, alder, birch, hornbeam, *Corylus colurna*, *Ficus elastica*, *Platanus × hispanica*, *Sarcococca confusa*, lime) | Every growth question: reach, cover, lead | Unknown for each, and the note says the library holds no growth model for the kind. |

## Asked of trees trained along the timber

Neither design trains a tree along the timber, so these were not asked here. The code asks for them where one is.

- **What a living stem or a grown join can carry.** `living.carries` is always unknown: nothing in the library says
  it, and the note asks for a test, grown and recorded.
- **When a join begins to carry, and a stem held to timber.** Nothing in the library is about a stem held to timber,
  so a plan that counts on a join carrying by a year has no measurement behind it.
- **A stem's thickness at the foot by age**, or a ring width over those seasons, for the kind trained
  (`observations.json`). Without it the thickness of a living member at a phase is unknown, and the note names the
  observation that would give it. A grown run adds its own figure, said to be a guess.
- **A density of the kind's own wood** for the trained stems' dry mass: `wood.basicDensityKgM3` first, else a basic
  specific gravity of this kind (not a relative) in `observations.json`.

## Held, but as guesses

These are in the library and are used, but the voices say each is a guess. They are the next figures to source:

- `organs.leafLengthM` for *Clematis armandi*: the leaf area and the breadth of its cover rest on it.
- `sideShoots.lengthM`, `sideShoots.bearingWoodAgeYears` and `sideShoots.branchAngleDeg` for *Trachelospermum
  jasminoides* and *Lonicera henryi*: the breadth of their cover rests on them.
- `phenology.leafFlushDoy` and `phenology.leafFallDoy` for every deciduous kind: every leaf month in `gives.calendar`
  is a guess because of them.

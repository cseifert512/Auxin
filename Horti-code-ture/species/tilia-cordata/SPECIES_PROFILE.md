# Tilia cordata

**Common name:** Small-leaved lime
**Place in palette:** LIVING-STRUCTURE CANDIDATE — a tree, NOT a climber; in no planting yet

## Observational / horticultural baseline

| Trait | Currently supported description |
|---|---|
| Growth habit | Broadly columnar deciduous tree to about 25 m (RHS); **not a climbing plant**. |
| Climbing or support mechanism | None; it stands on a trunk of its own. |
| RHS ultimate-height envelope | RHS: higher than 12 m; 20-50 years to maturity. |
| Hardiness | H6 (RHS). |
| Flower / leaf / fruit season | Small fragrant creamy-yellow flowers in midsummer (RHS), in July in North Yorkshire (Trees and Shrubs Online); heart-shaped leaves, yellow in autumn. |
| Aspect and exposure | Full sun or partial shade; south, west or east facing; sheltered from cold winds (RHS). |
| Soil | Moist but well-drained (RHS). |

**Evidence discipline:** height classes and years to maturity are qualitative UK horticultural descriptors, **not** a rate of extension or of thickening. This file makes no claim to numerical growth rates. The few measured figures that exist for this plant are in the shortlist, each with its source and standing; they are not in `taxon.json`, which has no field for them. Those entered so far are in [`observations.json`](observations.json), which the library's questions read ([`docs/LIVING_STRUCTURE_OBSERVATIONS.md`](../../docs/LIVING_STRUCTURE_OBSERVATIONS.md)).

## For living structure: what is known

| Question | Answer, with who says so and how far to trust it |
|---|---|
| How fast a stem thickens | On two trees of a pavilion at Delft, 15 to 17 years old, the stem's cross-section at breast height grew 59% and 105% in two years (Wang 2024; measured). The diameters themselves were not read. Diameter by year: unknown. |
| Whether it fuses | Yes. Stems tied in pairs with elastic rope in 2010, side by side and crossed, were joined and tested as joined trees ten years on (Wang 2024; measured). Years to fuse and share that failed: not found. |
| Strength | Pulled sideways in 2020 and 2022, every arrangement was stiffer the second time and a crossed pair braced itself; nothing was broken (Wang 2024; measured). Strength of a join: unknown. |

Training, climate and the full figures are in [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md).

## Species-specific biological logic

A native tree that regrows freely after coppicing (Trees and Shrubs Online), and the one tree here whose RHS record names it for coppicing, pleaching and pollarding. In Britain it sets little seed and persists largely from old coppice (Trees and Shrubs Online).

## What Bower must provide: local supports

Soil bed; no climbing support. As living structure: a light training frame in the early years, and access to tie in every summer and prune every winter. What else is not worked out.

## Global structure placement logic

Not placed. The RHS asks for shelter from cold winds and a south, west or east aspect.

## Gardener intervention / pruning

Pleached: plant and prune in winter, tie in new shoots in summer, plait side shoots with the neighbours', then cut back to a single bud each year (RHS pleaching guide). Coppiced in February or March, pollarded in late winter (RHS guides). RHS pruning group 1.

## Interactions with the broader palette

Not assessed. Scented flowers in July would add to the palette's summer scent.

## Risks, exclusions and scientific caveats

The RHS record and Trees and Shrubs Online disagree by one step on its hardiness rating. Pleaching is rated difficult by the RHS and is yearly work for the life of the tree. No diameter by year was found.

## Parameters to obtain or calibrate

Diameter by year when pleached or joined; years to fuse; share of joins that take; strength of a join.

At minimum, bind all measured parameters to plant **age**, plant **part**, time step, site/climate, support properties and propagation/stock history. Keep missing values empty rather than extrapolating from species names or RHS maturity classes.

## Immediate agent task

The simulator cannot grow a tree, join two stems or carry load in living wood ([`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)). Until it can, the task is evidence: the botanical curator should confirm identity and obtain the sources the shortlist lists as seen only in someone else's account.

## Source / provenance

- Validated data for this taxon: [`taxon.json`](taxon.json) in this folder.
- Observations of its stems, each with its source and standing: [`observations.json`](observations.json) in this folder.
- RHS taxon profile: https://www.rhs.org.uk/plants/18225/tilia-cordata/details
- RHS: pleaching: https://www.rhs.org.uk/plants/types/trees/pleached-arbours
- RHS: coppicing: https://www.rhs.org.uk/plants/types/trees/coppicing
- RHS: pollarding: https://www.rhs.org.uk/plants/types/trees/pollarding
- Trees and Shrubs Online (2020): Tilia cordata: https://www.treesandshrubsonline.org/articles/tilia/tilia-cordata/
- Wang (2024), Build with nature. Doctoral thesis, Delft University of Technology: https://doi.org/10.4233/uuid:8557da44-3a73-4c6b-a32a-0e9dd3c1ae73
- The shortlist this taxon came from, with every figure and its standing: [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md)
- What the library cannot yet hold about it: [`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)

**Status:** entered 4 December 2026 from a literature search; not reviewed by a botanist, an arborist or an engineer. No growth model, no morphology, in no planting.

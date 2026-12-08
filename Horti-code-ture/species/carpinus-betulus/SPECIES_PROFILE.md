# Carpinus betulus

**Common name:** Common hornbeam
**Place in palette:** LIVING-STRUCTURE CANDIDATE — a tree, NOT a climber; in no planting yet

## Observational / horticultural baseline

| Trait | Currently supported description |
|---|---|
| Growth habit | Large deciduous tree with a fluted grey trunk (RHS); **not a climbing plant**. |
| Climbing or support mechanism | None; it stands on a trunk of its own. |
| RHS ultimate-height envelope | RHS: higher than 12 m; more than 50 years to maturity. |
| Hardiness | H7 (RHS). |
| Flower / leaf / fruit season | Catkins in spring, then hop-like fruiting catkins; ribbed leaves, yellow in autumn (RHS). |
| Aspect and exposure | Full sun or partial shade; exposed or sheltered; any aspect (RHS). |
| Soil | Fertile and well-drained (RHS). |

**Evidence discipline:** height classes and years to maturity are qualitative UK horticultural descriptors, **not** a rate of extension or of thickening. This file makes no claim to numerical growth rates. The few measured figures that exist for this plant are in the shortlist, each with its source and standing; they are not in `taxon.json`, which has no field for them. Those entered so far are in [`observations.json`](observations.json), which the library's questions read ([`docs/LIVING_STRUCTURE_OBSERVATIONS.md`](../../docs/LIVING_STRUCTURE_OBSERVATIONS.md)).

## For living structure: what is known

| Question | Answer, with who says so and how far to trust it |
|---|---|
| How fast a stem thickens | Unknown when young. Old pollards added 6% and about 35% to their girth in 110 years (Trees and Shrubs Online; book). |
| Whether it fuses | One account: an old laid hedge tree in East Sussex with a fused mass of stems 3 m wide (Trees and Shrubs Online; book, one tree). No study read. How readily: unknown. |
| Strength | No figure for green or living hornbeam wood was read: unknown. The dry timber is among the densest British hardwoods (Forestry Commission Bulletin 91; book). |

Training, climate and the full figures are in [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md).

## Species-specific biological logic

A slow, dense-wooded, long-lived tree that stands hard and repeated cutting: the tree of pleached screens, clipped hedges, coppice and pollards.

## What Bower must provide: local supports

Soil bed; no climbing support. As living structure: a light training frame in the early years, and access to tie in and prune every year. What else is not worked out.

## Global structure placement logic

Not placed. Takes sun or partial shade, exposure and any aspect (RHS).

## Gardener intervention / pruning

Pleached: plant and prune in winter, tie in new shoots in summer (RHS pleaching guide). Coppiced in February or March where kept as a stool (RHS coppicing guide). RHS pruning group 1.

## Interactions with the broader palette

Not assessed.

## Risks, exclusions and scientific caveats

Slow: the RHS gives more than 50 years to maturity. The one account of fused stems is of a single old tree. The RHS record and Trees and Shrubs Online disagree by one step on its hardiness rating.

## Parameters to obtain or calibrate

Diameter by year when young and trained; whether and how soon crossed stems fuse; strength of green wood and of a join.

At minimum, bind all measured parameters to plant **age**, plant **part**, time step, site/climate, support properties and propagation/stock history. Keep missing values empty rather than extrapolating from species names or RHS maturity classes.

## Immediate agent task

The simulator cannot grow a tree, join two stems or carry load in living wood ([`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)). Until it can, the task is evidence: the botanical curator should confirm identity and obtain the sources the shortlist lists as seen only in someone else's account.

## Source / provenance

- Validated data for this taxon: [`taxon.json`](taxon.json) in this folder.
- Observations of its stems, each with its source and standing: [`observations.json`](observations.json) in this folder.
- RHS taxon profile: https://www.rhs.org.uk/plants/3136/carpinus-betulus/details
- RHS: pleaching: https://www.rhs.org.uk/plants/types/trees/pleached-arbours
- RHS: coppicing: https://www.rhs.org.uk/plants/types/trees/coppicing
- RHS: pollarding: https://www.rhs.org.uk/plants/types/trees/pollarding
- Trees and Shrubs Online (2022): Carpinus betulus: https://www.treesandshrubsonline.org/articles/carpinus/carpinus-betulus/
- The shortlist this taxon came from, with every figure and its standing: [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md)
- What the library cannot yet hold about it: [`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)

**Status:** entered 4 December 2026 from a literature search; not reviewed by a botanist, an arborist or an engineer. No growth model, no morphology, in no planting.

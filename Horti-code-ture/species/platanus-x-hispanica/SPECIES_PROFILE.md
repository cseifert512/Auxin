# Platanus × hispanica

**Common name:** London plane
**Place in palette:** LIVING-STRUCTURE CANDIDATE — a tree, NOT a climber; in no planting yet

## Observational / horticultural baseline

| Trait | Currently supported description |
|---|---|
| Growth habit | Large deciduous tree with flaking grey and cream bark (RHS); **not a climbing plant**. |
| Climbing or support mechanism | None; it stands on a trunk of its own. |
| RHS ultimate-height envelope | RHS: higher than 12 m; 20-50 years to maturity. |
| Hardiness | H6 (RHS). |
| Flower / leaf / fruit season | Inconspicuous flowers, then burr-like fruits; maple-like leaves (RHS). No flowering months found. |
| Aspect and exposure | Full sun; exposed or sheltered; any aspect (RHS). |
| Soil | Well-drained; easy in moist, fertile soil (RHS). |

**Evidence discipline:** height classes and years to maturity are qualitative UK horticultural descriptors, **not** a rate of extension or of thickening. This file makes no claim to numerical growth rates. The few measured figures that exist for this plant are in the shortlist, each with its source and standing; they are not in `taxon.json`, which has no field for them. Those entered so far are in [`observations.json`](observations.json), which the library's questions read ([`docs/LIVING_STRUCTURE_OBSERVATIONS.md`](../../docs/LIVING_STRUCTURE_OBSERVATIONS.md)).

## For living structure: what is known

| Question | Answer, with who says so and how far to trust it |
|---|---|
| How fast a stem thickens | On a test field: median 6.6 to 7.5 cm across near the ground after 8 to 11 years, held back by pots and pollarding (Mylo and others 2023; measured). Open-grown on a good site: rings about 6 mm wide, so about 12 mm of diameter a year, to about 60 years (Forestry Commission Information Note 12; book, read from a text copy of its table). For a trained, joined plane in the ground: unknown. |
| Whether it fuses | Yes. In the one crossed, screwed pair traced, the second year's rings already show merged wood (Mylo and others 2023; measured, one sample). Two trunks drawn apart in 1822 were one by 1898 (Trees and Shrubs Online; book). How often a join takes: unknown. |
| Strength | No test of living plane wood or of a plane join was read: unknown. |

Training, climate and the full figures are in [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md).

## Species-specific biological logic

A large, long-lived hybrid tree. Its trunks flow round and fuse with what they touch, and its roots fuse with their neighbours' (Trees and Shrubs Online). It comes again after every regrown branch is cut off (RHS pollarding guide), and roots from cuttings.

## What Bower must provide: local supports

Soil bed; no climbing support. As living structure: a way to hold crossed stems together while they fuse, and room for a vigorous root system. What else is not worked out.

## Global structure placement logic

Not placed. The RHS says to keep it away from buildings because of its roots, which is the first thing to settle for a tree meant to be part of one.

## Gardener intervention / pruning

Pollarded in late winter where it is kept to a size; can be pleached (RHS guides). RHS pruning group 1.

## Interactions with the broader palette

Not assessed. A large tree in full sun: it would shade whatever climbs near it.

## Risks, exclusions and scientific caveats

Canker stain disease, not yet reported from the UK, passes between planes whose roots have fused (Trees and Shrubs Online); what deliberately fused stems would do for it is not known. Plane anthracnose. Roots near buildings. The figures on thickening are from a test field that held the trees back.

## Parameters to obtain or calibrate

Diameter by year in the ground when trained; share of joins that take; years to a join that carries load; strength of green plane wood and of a join.

At minimum, bind all measured parameters to plant **age**, plant **part**, time step, site/climate, support properties and propagation/stock history. Keep missing values empty rather than extrapolating from species names or RHS maturity classes.

## Immediate agent task

The simulator cannot grow a tree, join two stems or carry load in living wood ([`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)). Until it can, the task is evidence: the botanical curator should confirm identity and obtain the sources the shortlist lists as seen only in someone else's account.

## Source / provenance

- Validated data for this taxon: [`taxon.json`](taxon.json) in this folder.
- Observations of its stems, each with its source and standing: [`observations.json`](observations.json) in this folder.
- RHS taxon profile: https://www.rhs.org.uk/plants/96764/platanus-x-hispanica/details
- RHS: pollarding: https://www.rhs.org.uk/plants/types/trees/pollarding
- RHS: pleaching: https://www.rhs.org.uk/plants/types/trees/pleached-arbours
- Trees and Shrubs Online (2025): Platanus × hispanica: https://www.treesandshrubsonline.org/articles/platanus/platanus-x-hispanica/
- Mylo and others (2023), Conjoining trees for the provision of living architecture in future cities: a long-term inosculation study. Plants 12(6):1385: https://doi.org/10.3390/plants12061385
- White (1998), Estimating the age of large and veteran trees in Britain. Forestry Commission Information Note 12: https://cdn.forestresearch.gov.uk/1998/01/fcin012.pdf
- The shortlist this taxon came from, with every figure and its standing: [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md)
- What the library cannot yet hold about it: [`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)

**Status:** entered 4 December 2026 from a literature search; not reviewed by a botanist, an arborist or an engineer. No growth model, no morphology, in no planting.

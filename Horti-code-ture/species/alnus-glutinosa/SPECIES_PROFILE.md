# Alnus glutinosa

**Common name:** Common alder
**Place in palette:** LIVING-STRUCTURE LEAD — a tree, NOT a climber; little is known; in no planting

## Observational / horticultural baseline

| Trait | Currently supported description |
|---|---|
| Growth habit | Deciduous tree to 25 m, broadly conical when young (RHS); **not a climbing plant**. |
| Climbing or support mechanism | None; it stands on a trunk of its own. |
| RHS ultimate-height envelope | RHS: higher than 12 m; 20-50 years to maturity. |
| Hardiness | H7 (RHS). |
| Flower / leaf / fruit season | Catkins conspicuous in winter; rounded bright green leaves (RHS). No flowering months found. |
| Aspect and exposure | Full sun; exposed or sheltered; any aspect (RHS). |
| Soil | Moist or wet, even poor; moderately sensitive to drought (RHS; Trees and Shrubs Online). |

**Evidence discipline:** height classes and years to maturity are qualitative UK horticultural descriptors, **not** a rate of extension or of thickening. This file makes no claim to numerical growth rates. The few measured figures that exist for this plant are in the shortlist, each with its source and standing; they are not in `taxon.json`, which has no field for them. Those entered so far are in [`observations.json`](observations.json), which the library's questions read ([`docs/LIVING_STRUCTURE_OBSERVATIONS.md`](../../docs/LIVING_STRUCTURE_OBSERVATIONS.md)).

## For living structure: what is known

| Question | Answer, with who says so and how far to trust it |
|---|---|
| How fast a stem thickens | Unknown. |
| Whether it fuses | One joined sample on a test field (Mylo and others 2023; measured that it joined). |
| Strength | Unknown for this species. |

Training, climate and the full figures are in [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md).

## Species-specific biological logic

A pioneer of wet ground that grows fast when young, coppices, and declines early (Forestry Commission Information Note 12). It has been joined on a test field, once.

## What Bower must provide: local supports

Not known beyond wet ground.

## Global structure placement logic

Not placed. Only where the ground stays moist.

## Gardener intervention / pruning

Coppices, by the evidence of old stools; no months sourced. RHS pruning group 1.

## Interactions with the broader palette

Not assessed.

## Risks, exclusions and scientific caveats

Phytophthora alni. Drought. Invasive on wet sites in parts of North America, Australia and New Zealand. Evidence of fusing is a single sample.

## Parameters to obtain or calibrate

Everything: diameter by year, share of joins that take, response to training, strength.

At minimum, bind all measured parameters to plant **age**, plant **part**, time step, site/climate, support properties and propagation/stock history. Keep missing values empty rather than extrapolating from species names or RHS maturity classes.

## Immediate agent task

The simulator cannot grow a tree, join two stems or carry load in living wood ([`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)). Until it can, the task is evidence: the botanical curator should confirm identity and obtain the sources the shortlist lists as seen only in someone else's account.

## Source / provenance

- Validated data for this taxon: [`taxon.json`](taxon.json) in this folder.
- Observations of its stems, each with its source and standing: [`observations.json`](observations.json) in this folder.
- RHS taxon profile: https://www.rhs.org.uk/plants/897/alnus-glutinosa/details
- Trees and Shrubs Online: Alnus glutinosa: https://www.treesandshrubsonline.org/articles/alnus/alnus-glutinosa/
- Mylo and others (2023), Conjoining trees for the provision of living architecture in future cities: a long-term inosculation study. Plants 12(6):1385: https://doi.org/10.3390/plants12061385
- White (1998), Estimating the age of large and veteran trees in Britain. Forestry Commission Information Note 12: https://cdn.forestresearch.gov.uk/1998/01/fcin012.pdf
- The shortlist this taxon came from, with every figure and its standing: [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md)
- What the library cannot yet hold about it: [`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)

**Status:** entered 4 December 2026 from a literature search; not reviewed by a botanist, an arborist or an engineer. No growth model, no morphology, in no planting.

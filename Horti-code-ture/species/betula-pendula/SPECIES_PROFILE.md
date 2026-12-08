# Betula pendula

**Common name:** Silver birch
**Place in palette:** LIVING-STRUCTURE LEAD — a tree, NOT a climber; little is known; in no planting

## Observational / horticultural baseline

| Trait | Currently supported description |
|---|---|
| Growth habit | Narrowly conical deciduous tree to 25 m with drooping twigs and white bark (RHS); **not a climbing plant**. |
| Climbing or support mechanism | None; it stands on a trunk of its own. |
| RHS ultimate-height envelope | RHS: higher than 12 m; 20-50 years to maturity. |
| Hardiness | H7 (RHS). |
| Flower / leaf / fruit season | Catkins in early spring; white peeling bark all year; leaves yellow in autumn (RHS). |
| Aspect and exposure | Full sun or partial shade; exposed or sheltered; any aspect (RHS). |
| Soil | Well-drained; does not stand severe drought when mature (RHS; Trees and Shrubs Online). |

**Evidence discipline:** height classes and years to maturity are qualitative UK horticultural descriptors, **not** a rate of extension or of thickening. This file makes no claim to numerical growth rates. The few measured figures that exist for this plant are in the shortlist, each with its source and standing; they are not in `taxon.json`, which has no field for them. Those entered so far are in [`observations.json`](observations.json), which the library's questions read ([`docs/LIVING_STRUCTURE_OBSERVATIONS.md`](../../docs/LIVING_STRUCTURE_OBSERVATIONS.md)).

## For living structure: what is known

| Question | Answer, with who says so and how far to trust it |
|---|---|
| How fast a stem thickens | Unknown. Height only: 4 m or more after ten years (Trees and Shrubs Online; book). |
| Whether it fuses | Four joined samples on a test field, with no figures of their own (Mylo and others 2023; measured that it joined). |
| Strength | Unknown for this species. |

Training, climate and the full figures are in [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md).

## Species-specific biological logic

A fast, short-lived tree that colonises open ground. It has been joined on a test field, but nothing read says it takes the hard cutting that pleaching and pollarding ask for.

## What Bower must provide: local supports

Not known.

## Global structure placement logic

Not placed. On dry city sites in southern Britain the evidence is against planting it at all.

## Gardener intervention / pruning

Prune in autumn or early winter if at all: birch bleeds (RHS). RHS pruning group 1.

## Interactions with the broader palette

Not assessed.

## Risks, exclusions and scientific caveats

Drought: large losses in southern Britain in 1976, 2003 and 2026 (Trees and Shrubs Online). Short-lived. Bleeds when cut.

## Parameters to obtain or calibrate

Everything: diameter by year, share of joins that take, whether it stands hard training at all, strength.

At minimum, bind all measured parameters to plant **age**, plant **part**, time step, site/climate, support properties and propagation/stock history. Keep missing values empty rather than extrapolating from species names or RHS maturity classes.

## Immediate agent task

The simulator cannot grow a tree, join two stems or carry load in living wood ([`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)). Until it can, the task is evidence: the botanical curator should confirm identity and obtain the sources the shortlist lists as seen only in someone else's account.

## Source / provenance

- Validated data for this taxon: [`taxon.json`](taxon.json) in this folder.
- Observations of its stems, each with its source and standing: [`observations.json`](observations.json) in this folder.
- RHS taxon profile: https://www.rhs.org.uk/plants/2261/betula-pendula/details
- RHS: tree pruning: https://www.rhs.org.uk/plants/types/trees/pruning-guide
- Trees and Shrubs Online: Betula pendula: https://www.treesandshrubsonline.org/articles/betula/betula-pendula/
- Mylo and others (2023), Conjoining trees for the provision of living architecture in future cities: a long-term inosculation study. Plants 12(6):1385: https://doi.org/10.3390/plants12061385
- White (1998), Estimating the age of large and veteran trees in Britain. Forestry Commission Information Note 12: https://cdn.forestresearch.gov.uk/1998/01/fcin012.pdf
- The shortlist this taxon came from, with every figure and its standing: [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md)
- What the library cannot yet hold about it: [`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)

**Status:** entered 4 December 2026 from a literature search; not reviewed by a botanist, an arborist or an engineer. No growth model, no morphology, in no planting.

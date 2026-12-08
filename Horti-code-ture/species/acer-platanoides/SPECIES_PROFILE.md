# Acer platanoides

**Common name:** Norway maple
**Place in palette:** LIVING-STRUCTURE LEAD — a tree, NOT a climber; little is known; in no planting

## Observational / horticultural baseline

| Trait | Currently supported description |
|---|---|
| Growth habit | Vigorous, large deciduous tree (RHS); **not a climbing plant**. |
| Climbing or support mechanism | None; it stands on a trunk of its own. |
| RHS ultimate-height envelope | RHS: higher than 12 m; 20-50 years to maturity. |
| Hardiness | H7 (RHS). |
| Flower / leaf / fruit season | Scented yellow flowers on bare branches in April (Trees and Shrubs Online); five-lobed leaves colouring in autumn (RHS). |
| Aspect and exposure | Full sun or partial shade; exposed or sheltered; any aspect (RHS). |
| Soil | Moist but well-drained (RHS). |

**Evidence discipline:** height classes and years to maturity are qualitative UK horticultural descriptors, **not** a rate of extension or of thickening. This file makes no claim to numerical growth rates. The few measured figures that exist for this plant are in the shortlist, each with its source and standing; they are not in `taxon.json`, which has no field for them. Those entered so far are in [`observations.json`](observations.json), which the library's questions read ([`docs/LIVING_STRUCTURE_OBSERVATIONS.md`](../../docs/LIVING_STRUCTURE_OBSERVATIONS.md)).

## For living structure: what is known

| Question | Answer, with who says so and how far to trust it |
|---|---|
| How fast a stem thickens | Unknown. |
| Whether it fuses | Two joined samples on a test field, with no figures of their own (Mylo and others 2023; measured that it joined). One of five species in a greenhouse trial whose abstract alone was read (Faucon and others 2024, a preprint). |
| Strength | Unknown. |

Training, climate and the full figures are in [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md).

## Species-specific biological logic

A vigorous, freely seeding maple. It has been joined on a test field, but nothing was found on how it thickens, how readily it fuses or how it takes hard training.

## What Bower must provide: local supports

Not known.

## Global structure placement logic

Not placed.

## Gardener intervention / pruning

Prune only while dormant: maples bleed in spring (RHS). RHS pruning group 1.

## Interactions with the broader palette

Not assessed. Seeds itself freely.

## Risks, exclusions and scientific caveats

Invasive in the eastern United States and nearby Canada, which matters for any Bower there. Slows or stops in summer heat. Not long-lived. Bleeds if cut in spring.

## Parameters to obtain or calibrate

Everything: diameter by year, share of joins that take, response to pollarding and pleaching, strength.

At minimum, bind all measured parameters to plant **age**, plant **part**, time step, site/climate, support properties and propagation/stock history. Keep missing values empty rather than extrapolating from species names or RHS maturity classes.

## Immediate agent task

The simulator cannot grow a tree, join two stems or carry load in living wood ([`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)). Until it can, the task is evidence: the botanical curator should confirm identity and obtain the sources the shortlist lists as seen only in someone else's account.

## Source / provenance

- Validated data for this taxon: [`taxon.json`](taxon.json) in this folder.
- Observations of its stems, each with its source and standing: [`observations.json`](observations.json) in this folder.
- RHS taxon profile: https://www.rhs.org.uk/plants/246/acer-platanoides/details
- RHS: pollarding: https://www.rhs.org.uk/plants/types/trees/pollarding
- RHS: tree pruning: https://www.rhs.org.uk/plants/types/trees/pruning-guide
- Trees and Shrubs Online (2020): Acer platanoides: https://www.treesandshrubsonline.org/articles/acer/acer-platanoides/
- Mylo and others (2023), Conjoining trees for the provision of living architecture in future cities: a long-term inosculation study. Plants 12(6):1385: https://doi.org/10.3390/plants12061385
- Faucon and others (2024), a greenhouse trial of fusing in five tree species. Preprint on bioRxiv, not peer reviewed; only its abstract was read: https://doi.org/10.1101/2024.10.30.621064
- The shortlist this taxon came from, with every figure and its standing: [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md)
- What the library cannot yet hold about it: [`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)

**Status:** entered 4 December 2026 from a literature search; not reviewed by a botanist, an arborist or an engineer. No growth model, no morphology, in no planting.

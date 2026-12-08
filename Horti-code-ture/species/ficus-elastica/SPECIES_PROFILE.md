# Ficus elastica

**Common name:** Rubber plant
**Place in palette:** LIVING-STRUCTURE REFERENCE — a tropical tree, NOT a climber and NOT hardy in Britain; in no planting

## Observational / horticultural baseline

| Trait | Currently supported description |
|---|---|
| Growth habit | Large tropical evergreen tree, grown in Britain as a houseplant (RHS); **not a climbing plant**. |
| Climbing or support mechanism | None; it stands on a trunk of its own. |
| RHS ultimate-height envelope | RHS: 2.5-4 m, as a pot plant in Britain; 10-20 years to maturity. |
| Hardiness | H1b (RHS). |
| Flower / leaf / fruit season | Evergreen; large glossy leaves. Figs only on mature trees in hot climates (RHS). |
| Aspect and exposure | In Britain under heated glass, in bright filtered light; sheltered (RHS). |
| Soil | Moist but well-drained loam or houseplant compost (RHS). |

**Evidence discipline:** height classes and years to maturity are qualitative UK horticultural descriptors, **not** a rate of extension or of thickening. This file makes no claim to numerical growth rates. The few measured figures that exist for this plant are in the shortlist, each with its source and standing; they are not in `taxon.json`, which has no field for them. Those entered so far are in [`observations.json`](observations.json), which the library's questions read ([`docs/LIVING_STRUCTURE_OBSERVATIONS.md`](../../docs/LIVING_STRUCTURE_OBSERVATIONS.md)).

## For living structure: what is known

| Question | Answer, with who says so and how far to trust it |
|---|---|
| How fast a root thickens | In one bridge, roots of about 18 and of about 66 years did not differ significantly in cross-section (Ludwig and others 2019; measured, one bridge). Diameter by year: not extracted, so unknown here. |
| Whether it fuses | Yes. Aerial roots fuse where they cross; joins were recorded on 48 bridges (Ludwig and others 2019; measured by survey). |
| Strength | Not measured for a root, a join or a bridge: unknown (Ludwig and others 2019 say so). |

Training, climate and the full figures are in [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md).

## Species-specific biological logic

A tropical fig that sends down aerial roots. Where two roots touch they fuse, and roots led across a gap thicken into the members of a bridge (Ludwig and others 2019).

## What Bower must provide: local supports

In Britain: heated glass. It cannot be part of an outdoor Bower here.

## Global structure placement logic

None in the UK baseline. Of use only for a Bower under glass or in a climate without frost.

## Gardener intervention / pruning

In Britain a pot plant: RHS pruning group 1. In Meghalaya the bridges are tended and extended over generations.

## Interactions with the broader palette

None with the UK palette.

## Risks, exclusions and scientific caveats

RHS hardiness H1b. The bridges' ages are approximate. Nothing about the strength of its joins is known.

## Parameters to obtain or calibrate

Root diameter by year; strength of a root and of a join; what climate a living root structure needs.

At minimum, bind all measured parameters to plant **age**, plant **part**, time step, site/climate, support properties and propagation/stock history. Keep missing values empty rather than extrapolating from species names or RHS maturity classes.

## Immediate agent task

The simulator cannot grow a tree, join two stems or carry load in living wood ([`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)). Until it can, the task is evidence: the botanical curator should confirm identity and obtain the sources the shortlist lists as seen only in someone else's account.

## Source / provenance

- Validated data for this taxon: [`taxon.json`](taxon.json) in this folder.
- Observations of its stems, each with its source and standing: [`observations.json`](observations.json) in this folder.
- RHS taxon profile: https://www.rhs.org.uk/plants/95720/ficus-elastica/details
- Ludwig and others (2019), Living bridges using aerial roots of Ficus elastica: an interdisciplinary perspective. Scientific Reports 9:12226: https://doi.org/10.1038/s41598-019-48652-w
- The shortlist this taxon came from, with every figure and its standing: [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md)
- What the library cannot yet hold about it: [`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)

**Status:** entered 4 December 2026 from a literature search; not reviewed by a botanist, an arborist or an engineer. No growth model, no morphology, in no planting.

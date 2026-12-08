# Platanus occidentalis

**Common name:** American sycamore (American plane, buttonwood)
**Place in palette:** LIVING-STRUCTURE CANDIDATE — a tree, NOT a climber; in no planting yet

## Observational / horticultural baseline

| Trait | Currently supported description |
|---|---|
| Growth habit | Very large deciduous tree with patchwork white, cream, grey and brown bark (RHS; NRCS); **not a climbing plant**. Grows to a larger diameter than any other North American hardwood (Silvics). |
| Climbing or support mechanism | None; it stands on a trunk of its own. |
| RHS ultimate-height envelope | RHS: higher than 12 m; 20-50 years to maturity. |
| Hardiness | H6 (RHS). USDA zone 4 (Trees and Shrubs Online). Lowest temperature recorded in its native range -40 degC (Silvics). |
| Flower / leaf / fruit season | Inconspicuous flowers in balls, with the leaves; fruit balls usually one to a stalk, held over winter. American months only: May in the north of its range, late March in the south (Silvics). No British months found. |
| Aspect and exposure | Full sun; west- or south-facing; exposed or sheltered (RHS). |
| Soil | Well-drained, any pH; moist, fertile soil (RHS). In the wild, alluvial soils along streams (Silvics). |

**Evidence discipline:** height classes and years to maturity are qualitative UK horticultural descriptors, **not** a rate of extension or of thickening. This file makes no claim to numerical growth rates. The few measured or published figures that exist for this plant are in the shortlist section written for it, each with its source and standing; they are not in `taxon.json`, which has no field for them. Those entered so far are in [`observations.json`](observations.json), which the library's questions read ([`docs/LIVING_STRUCTURE_OBSERVATIONS.md`](../../docs/LIVING_STRUCTURE_OBSERVATIONS.md)).

## For living structure: what is known

| Question | Answer, with who says so and how far to trust it |
|---|---|
| How fast a stem thickens | Forest and plantation trees in the south-eastern United States: average 15 cm at breast height at 11 years in a Georgia plantation, more than 23 cm at 17 years in a North Carolina stand (Silvics; book). In England: one tree 78 cm at breast height 64 years after planting out, another only 14 cm thick after 30 years in woodland shelter (Trees and Shrubs Online; book). For a trained, joined sycamore in the ground: unknown. |
| Whether it fuses | Not studied for this species in anything read. Its hybrid, the London plane, has been seen to join on a test field (Mylo and others 2023; measured), which says nothing certain about this parent. How often its joins take, and how soon: unknown. |
| Strength | Its own clear green wood: bending strength 45 MPa, stiffness 7.3 GPa, crushing along the grain 20.1 MPa (Wood handbook; small clear test pieces, not living stems). No test of a living stem or of a join was read: unknown. |

Training, climate and the full figures are in the shortlist section written for this tree (to be merged into [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md)).

## Species-specific biological logic

A fast-growing, long-lived tree of river bottoms and streamsides in eastern North America, and one parent of the London plane (Silvics). It sprouts readily from the stump when young and is grown as short-rotation coppice for pulp in the United States; cuttings from young stems root readily, cuttings from mature trees do not (Silvics). Whether its stems fuse as the hybrid's do has not been looked at in anything read.

## What Bower must provide: local supports

Soil bed with moisture; no climbing support. As living structure: a way to hold crossed stems together while they fuse, if they fuse, and room for a very large tree with a vigorous root system (RHS). What else is not worked out.

## Global structure placement logic

Not placed. A very large, wide-rooted tree whose limbs are relatively weak in wind and ice (NRCS): where it can stand in or beside a building is the first thing to settle.

## Gardener intervention / pruning

RHS pruning group 1; tolerates severe pruning (RHS). Coppiced in the late dormant season, March cutting giving the best regrowth in American plantations (Silvics); trees died after two successive harvests in one coppice trial (NRCS). No source read describes pollarding or pleaching this species.

## Interactions with the broader palette

Not assessed. A large tree in full sun: it would shade whatever climbs near it.

## Risks, exclusions and scientific caveats

Plane anthracnose: highly susceptible, and can be wholly defoliated in warm, humid springs in Europe (Trees and Shrubs Online); in America it kills twigs and slows growth but seldom kills the tree (Silvics). The London plane replaced it in cities for its disease resistance (Silvics; NRCS). Canker stain: one source calls it naturally resistant (Trees and Shrubs Online), another reports lethal stem cankers in American plantations and a north-to-south gradient in resistance (Silvics); not reconciled. Fruit hairs irritate skin and airways (RHS). Weak limbs in wind and ice (NRCS). At Kew its shoots once failed to ripen before autumn frosts (Bean, via Trees and Shrubs Online), though several British trees have since grown well. Every thickening figure is for trees that were not trained or joined.

## Parameters to obtain or calibrate

Whether and how readily its stems fuse, by method; diameter by year in the ground when trained; share of joins that take; years to a join that carries load; strength of a living stem and of a join.

At minimum, bind all measured parameters to plant **age**, plant **part**, time step, site/climate, support properties and propagation/stock history. Keep missing values empty rather than extrapolating from species names or RHS maturity classes.

## Immediate agent task

The simulator cannot grow a tree, join two stems or carry load in living wood ([`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)). Until it can, the task is evidence: above all, any trial or built work in which this species, not the hybrid, was joined; then the canker stain question, and the full text of Silvics' sources on coppice.

## Source / provenance

- Validated data for this taxon: [`taxon.json`](taxon.json) in this folder.
- Observations of its stems, each with its source and standing: [`observations.json`](observations.json) in this folder.
- RHS taxon profile: https://www.rhs.org.uk/plants/13226/platanus-occidentalis/details
- Wells and Schmidtling (1990), Sycamore. Silvics of North America vol. 2, USDA Agriculture Handbook 654: https://research.fs.usda.gov/silvics/sycamore
- USDA NRCS plant guide, American sycamore (2000): https://plants.sc.egov.usda.gov/DocumentLibrary/plantguide/pdf/pg_ploc.pdf
- Trees and Shrubs Online (Johnson 2025): Platanus occidentalis: https://www.treesandshrubsonline.org/articles/platanus/platanus-occidentalis/
- Senalik and Farber (2021), Mechanical properties of wood. Wood handbook chapter 5, FPL-GTR-282: https://research.fs.usda.gov/download/treesearch/62244.pdf
- Mylo and others (2023), Conjoining trees for the provision of living architecture in future cities. Plants 12(6):1385 (the hybrid only): https://doi.org/10.3390/plants12061385
- What the library cannot yet hold about it: [`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)

**Status:** entered 7 December 2026 from a literature search; not reviewed by a botanist, an arborist or an engineer. No growth model, no morphology, in no planting.

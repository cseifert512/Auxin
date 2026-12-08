# Salix nigra

**Common name:** Black willow
**Place in palette:** LIVING-STRUCTURE CANDIDATE — a tree, NOT a climber; in no planting yet

## Observational / horticultural baseline

| Trait | Currently supported description |
|---|---|
| Growth habit | Deciduous tree, often with several trunks, bark dark and deeply furrowed (Bean); the largest willow of North America (USDA Silvics); **not a climbing plant**. |
| Climbing or support mechanism | None; it stands on a trunk of its own. |
| RHS ultimate-height envelope | None: the RHS record holds only the name. Not RHS: 9-18 m in the north and on poor sites, up to 43 m on the best sites of the lower Mississippi; mature at about 55 years (USDA Silvics). |
| Hardiness | No RHS rating. "Quite hardy" in Britain (Bean). USDA zones 4a-9b (NC State Extension); survives 46 to -50 degC in parts of its range (USDA Silvics). |
| Flower / leaf / fruit season | Catkins on short leafy shoots in April (Bean); February in the south of its range to late June in the north, with or just before the leaves (USDA Silvics). Male and female on separate trees. |
| Aspect and exposure | Full sun; very intolerant of shade (USDA Silvics). |
| Soil | Wet: almost any soil with a constant supply of moisture; grows at or just below water level and is not much harmed by flooding and silt (USDA Silvics). |

**Evidence discipline:** heights and years to maturity are descriptors from North American forestry handbooks, **not** a rate of extension or of thickening, and not RHS figures. The few figures that exist for this plant's stems are in the shortlist, each with its source and standing; they are not in `taxon.json`, which has no field for them. Those entered are in [`observations.json`](observations.json), which the library's questions read ([`docs/LIVING_STRUCTURE_OBSERVATIONS.md`](../../docs/LIVING_STRUCTURE_OBSERVATIONS.md)).

## For living structure: what is known

| Question | Answer, with who says so and how far to trust it |
|---|---|
| How fast a stem thickens | In natural stands on the best sites (lower Mississippi Valley), averages at breast height: 6.6 cm at 5 years, 14 cm at 10, 19 cm at 20, 49 cm at 40 (USDA Silvics; book, resting on a 1965 account not read). In the north and on poor sites trees generally stop at 15 to 46 cm (book). For a trained, joined black willow: unknown. |
| Whether it fuses | Unknown. No source read shows black willow stems joined, by a gardener or by themselves. Its relative white willow does join (Mylo and others 2023; measured). |
| Strength | Its own clear wood, green: bending strength 33 MPa, stiffness 5.4 GPa, crushing along the grain 14.1 MPa (Wood handbook; book, small clear test pieces, not living stems). A "very weak tree": almost all large trees have large broken limbs (USDA Silvics). Strength of a living stem or of a join: unknown. |

Training, climate and the full figures are in [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md).

## Species-specific biological logic

A fast pioneer of wet ground along rivers. Raised from cuttings as a matter of course; posts root, very young root stocks sprout prolifically, it suckers, and buried trunks put out new roots (USDA Silvics). Short-lived: the oldest sound tree recorded was 70 years old (USDA Silvics). Weak and prone to rot from wounds and broken tops (USDA Silvics).

## What Bower must provide: local supports

Soil bed; no climbing support. As living structure: ground that stays moist all through the growing season, full sun, and room to reach and tie the crossings. What else is not worked out.

## Global structure placement logic

Not placed. Its roots may seek out water and sewer pipes (NC State Extension), and it needs constantly moist ground: both sit badly with a tree meant to be part of a building.

## Gardener intervention / pruning

No RHS pruning group. Cuttings set in late winter (one streambank study: collected in January, planted in early February; Pezeshki and others 2007). Can be kept to the size of a shrub by cutting to the ground every 2-3 years; otherwise pruned as needed in late winter to early spring (NC State Extension). Nothing read covers pollarding, pleaching or joining it.

## Interactions with the broader palette

Not assessed. A thirsty, shade-intolerant tree in full sun: it would compete with climbers at its foot for water and shade them.

## Risks, exclusions and scientific caveats

Short-lived. Weak wood that breaks and cracks in wind, ice and snow. Rot from wounds. Roots near pipes. All the thickening figures are stand averages from the best sites, not single trees and not trained stems. Nothing read shows that it joins.

## Parameters to obtain or calibrate

Whether its stems join when tied, and how often; diameter by year in the ground when trained; years to a join that carries load; strength of a join and of a living stem; how it takes pollarding; how far rot goes after each kind of cut.

At minimum, bind all measured parameters to plant **age**, plant **part**, time step, site/climate, support properties and propagation/stock history. Keep missing values empty rather than extrapolating from species names or maturity classes.

## Immediate agent task

The simulator cannot grow a tree, join two stems or carry load in living wood ([`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)). Until it can, the task is evidence: find any record of black willow stems joined, and obtain McKnight's 1965 account, on which the Silvics growth figures rest.

## Source / provenance

- Validated data for this taxon: [`taxon.json`](taxon.json) in this folder.
- Observations of its stems, each with its source and standing: [`observations.json`](observations.json) in this folder.
- RHS plant record (names only): https://www.rhs.org.uk/plants/161029/salix-nigra/details
- Pitcher JA and McKnight JS (1990), Black willow. Silvics of North America, vol. 2: https://research.fs.usda.gov/silvics/black-willow
- USDA NRCS plant guide: black willow (2010): https://plants.usda.gov/DocumentLibrary/plantguide/pdf/pg_sani.pdf
- USDA Fire Effects Information System: Salix nigra (1992): https://www.fs.usda.gov/database/feis/plants/tree/salnig/all.html
- NC State Extension plant toolbox: Salix nigra: https://plants.ces.ncsu.edu/plants/salix-nigra/
- Trees and Shrubs Online (Bean): Salix nigra: https://www.treesandshrubsonline.org/articles/salix/salix-nigra/
- Senalik and Farber (2021), Mechanical properties of wood. Wood handbook, chapter 5: https://research.fs.usda.gov/download/treesearch/62244.pdf
- Pezeshki and others (2007), Factors governing survival of black willow cuttings in a streambank restoration project. Ecological Engineering 29:56-65: https://doi.org/10.1016/j.ecoleng.2006.07.014
- Mylo and others (2023), on white willow joins, cited as a relative's: https://doi.org/10.3390/plants12061385
- The shortlist this taxon came from, with every figure and its standing: [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md)
- What the library cannot yet hold about it: [`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)

**Status:** entered 7 December 2026 from a literature search; not reviewed by a botanist, an arborist or an engineer. No growth model, no morphology, in no planting.

# Salix alba

**Common name:** White willow
**Place in palette:** LIVING-STRUCTURE CANDIDATE — a tree, NOT a climber; in no planting yet

## Observational / horticultural baseline

| Trait | Currently supported description |
|---|---|
| Growth habit | Deciduous tree to 25 m with dark grey furrowed bark (RHS); **not a climbing plant**. |
| Climbing or support mechanism | None; it stands on a trunk of its own. |
| RHS ultimate-height envelope | RHS: higher than 12 m; 20-50 years to maturity. |
| Hardiness | H6 (RHS). |
| Flower / leaf / fruit season | Catkins with the leaves in spring (RHS); long narrow leaves, silky and silvery at a distance; yellow in autumn. |
| Aspect and exposure | Full sun; exposed or sheltered; any aspect (RHS). |
| Soil | Moist or wet soil. Its roots take water from a wide area (RHS). |

**Evidence discipline:** height classes and years to maturity are qualitative UK horticultural descriptors, **not** a rate of extension or of thickening. This file makes no claim to numerical growth rates. The few measured figures that exist for this plant are in the shortlist, each with its source and standing; they are not in `taxon.json`, which has no field for them. Those entered so far are in [`observations.json`](observations.json), which the library's questions read ([`docs/LIVING_STRUCTURE_OBSERVATIONS.md`](../../docs/LIVING_STRUCTURE_OBSERVATIONS.md)).

## For living structure: what is known

| Question | Answer, with who says so and how far to trust it |
|---|---|
| How fast a stem thickens | On a test field: median 9.2 to 9.8 cm across near the ground after about 11 years, held back by pots and pollarding (Mylo and others 2023; measured). A bat-willow cultivar on good ground: about 0.4 to 0.5 m across in 12 to 14 years (Bean; book; arithmetic from a girth). For a trained, joined willow in the ground: unknown. |
| Whether it fuses | Yes. Crossed or bent stems, tied or screwed, bark not cut. In the one pair traced: first shared ring in the sixth year (Mylo and others 2023; measured, one sample). How often a join takes: unknown. |
| Strength | Joined pairs were pulled within their elastic range; nothing was broken (Middleton and others 2023; measured). Strength of a join: unknown. |

Training, climate and the full figures are in [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md).

## Species-specific biological logic

A fast pioneer tree. Roots from a bare rod, coppices, and its stems graft where they are held together. Fast when young and then quickly into decline (Forestry Commission Information Note 12); its wood rots readily after hard pruning (Mylo and others 2023).

## What Bower must provide: local supports

Soil bed; no climbing support. As living structure: moist ground well away from buildings and drains, and room to reach and tie the crossings. What else is not worked out.

## Global structure placement logic

Not placed. The RHS distance from buildings and drains (at least 10 m) sits badly with a tree meant to be part of a building, and is the first thing to settle.

## Gardener intervention / pruning

Rods planted in winter to early spring; new growth woven in and crossings tied in winter (RHS living willow guide). Coppiced in February or March where kept as a stool (RHS coppicing guide). RHS pruning group 1.

## Interactions with the broader palette

Not assessed. A thirsty tree in full sun: it would compete with climbers at its foot for water and shade them.

## Risks, exclusions and scientific caveats

Short-lived. Decay after hard pruning. Weakly attached regrowth on pollards. Roots near buildings and drains. Its figures on thickening differ by about four times between a test field and a good open site.

## Parameters to obtain or calibrate

Diameter by year in the ground when trained; share of joins that take, by method; years to a join that carries load; strength of a join; how far decay goes after each kind of cut.

At minimum, bind all measured parameters to plant **age**, plant **part**, time step, site/climate, support properties and propagation/stock history. Keep missing values empty rather than extrapolating from species names or RHS maturity classes.

## Immediate agent task

The simulator cannot grow a tree, join two stems or carry load in living wood ([`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)). Until it can, the task is evidence: the botanical curator should confirm identity and obtain the sources the shortlist lists as seen only in someone else's account.

## Source / provenance

- Validated data for this taxon: [`taxon.json`](taxon.json) in this folder.
- Observations of its stems, each with its source and standing: [`observations.json`](observations.json) in this folder.
- RHS taxon profile: https://www.rhs.org.uk/plants/97712/salix-alba/details
- RHS: living willow structures: https://www.rhs.org.uk/garden-features/living-willow
- RHS: coppicing: https://www.rhs.org.uk/plants/types/trees/coppicing
- RHS: pollarding: https://www.rhs.org.uk/plants/types/trees/pollarding
- Trees and Shrubs Online (Bean): Salix alba: https://www.treesandshrubsonline.org/articles/salix/salix-alba/
- Mylo and others (2023), Conjoining trees for the provision of living architecture in future cities: a long-term inosculation study. Plants 12(6):1385: https://doi.org/10.3390/plants12061385
- Middleton and others (2023), Comparing structural models of linear elastic responses to bending in inosculated joints. Trees 37:891-903: https://doi.org/10.1007/s00468-023-02392-7
- The shortlist this taxon came from, with every figure and its standing: [`docs/LIVING_STRUCTURE_SHORTLIST.md`](../../docs/LIVING_STRUCTURE_SHORTLIST.md)
- What the library cannot yet hold about it: [`docs/LIVING_STRUCTURE_GAPS.md`](../../docs/LIVING_STRUCTURE_GAPS.md)

**Status:** entered 4 December 2026 from a literature search; not reviewed by a botanist, an arborist or an engineer. No growth model, no morphology, in no planting.

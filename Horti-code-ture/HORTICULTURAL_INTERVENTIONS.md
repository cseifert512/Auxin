# HORTICULTURAL_INTERVENTIONS — gardeners as agents

## 1. Operating principle

Bower's gardeners are **active state-changing agents**. They guide living plants into desired paths, keep the structure maintainable and produce the visual result. An unassisted plant simulation is not a Bower maintenance simulation. Human work should be present at the beginning of model design rather than patched in at the end.

The purpose is neither to automate gardeners away nor pretend perfect natural self-organisation: the long-term artistic result depends on biological growth **and deliberate horticultural composition**.

## 2. Event catalogue

| Event | Targets | Graph/state effect | Key recorded fields |
|---|---|---|---|
| `plant` | root station, new individual | Adds individual and root/node state | planting date, stock size/age, cultivar, root condition, soil |
| `train_leader` | living stem, desired support route | Changes growth direction/selection; may add temporary ties. Sets how far the framework is taken (to the top of the support, or held below a stated height above the plant's foot) and which main stems are led up (the first, or all). A main stem being led up is taken the shortest route to the top that has room. A later visit may change the plan: stems stopped under a height go on when it is lifted | gardener ID, route ID, angle, tie type, target position; extent and height; which stems are led up |
| `tie_in` | stem, local support | Adds explicit mechanical attachment (not self-clinging) | materials, slack/clearance, planned inspection date |
| `untie_or_reposition` | existing tie | Removes/replaces connection; tests support continuity | old/new contact, stem diameter |
| `spur_prune` | selected lateral shoots and buds | Removes descendants/flower buds; changes next flowering probability | cut position, retained buds, date |
| `hard_prune` | whole axis / plant | Removes live architecture except retained base/canes | severity, regrowth response assumptions |
| `shorten_side_shoots` | side shoots, flowered or all; optionally free shoots of the year; old canes where congested | Cuts each shoot back to a share of its length (climbing rose, RHS pruning group 17), to a count of its nodes from its base (vine: to one or two buds in winter, five or six leaves in summer; Bean, of *Vitis*), or to within a distance of where it leaves its stem (ivy's adult growth), removing what stood beyond the cut (leaves, flowers, fruit, tendrils, prickles, descendants). After a winter cut the stub bears next season's side shoot (a shoot already within the count of nodes kept is left as such a stub, and a stub does not come into leaf again at its own nodes); after a summer shortening the shoot stays and stops. Optionally cuts the oldest canes beyond a number down low to shoot again | rule and amount kept, which shoots, stub or shoot, canes kept, date |
| `trim_to_bounds` | free shoots of the year that hold nothing | Cuts off, where it leaves the timber, every free shoot whose tip stands further than a stated distance from it, with all it carried (ivy kept in bounds; RHS: "it is easy to keep ivy from straying out-of-bounds by annual pruning"). The model has no declared envelope: this distance is what "out of bounds" means in it | distance, date |
| `bind` | two living stems of one taxon, at a place | Adds a join between a point on each (`sim/joins.ts`), beside the plant graph and never in it: nothing conducts yet, so growth, thickening and lineage are unchanged and a cut below the join still takes what is above. Made in the dormant season once both stems are within reach of the place, tried again a year later where they are not. Its states by day (held, grown over, merged wood, shared ring, or parted) come from provisional seasons per method drawn at its place (`sim/join-model.ts`); a bind between two taxa is refused (docs/LIVING_STRUCTURE_JOINS.md) | place, the two plants, how (crossed or side by side; tied or screwed; bark left or cut), reach, the size of stem the tie holds (`tie.holdsMm`), date |
| `loosen_tie` | the tie of a join | Puts the tie back looser, or takes it off. The design report warns where a stem has grown thicker than the tie holds, with the year; the harm is not modelled | join, loosen or remove, the size of stem it then holds (`holdsMm`), date |
| `thin_canopy` | leaf/stem sectors | Changes light penetration, visual coverage and biomass | sector, removed volume, rationale |
| `deadhead_or_select_flowers` | inflorescences | Removes spent or excess flowers/fruit, affects visual output | target species, event date |
| `water` | root station(s) | Changes water resource state | amount, dates, soil response |
| `feed_or_mulch` | root station(s) | Changes nutrient/soil management state | material/type, quantity, caution |
| `remove_problem_growth` | invasions, stems, roots | Prevents forbidden attachment, conflicts, inspection obstruction | location, reason, before/after state |
| `annual_replant` | tender-seasonal planting pocket | Retires annual plant; installs new one in next season | source stock, season, cost, new ID |
| `monitor` | individual and supports | Adds real observations without changing the plant by default | photos, measured growth, damage, buds, pest/disease |
| `replace_failed_perennial` | dead/diseased individual | Ends old state and creates new individual; **no reset of neighbours** | cause, replacement age, establishment expectation |

Pruning should remove descendants in the plant graph and any associated organ/attachment states. Do not implement it solely as a visual trim of final mesh geometry.

## 3. Suggested annual cycle — UK baseline

**Winter (December–February):** wisteria maintenance and spur pruning (January–February); late-winter Group 3 clematis pruning; structural/tie inspections, easiest from December once deciduous stems are bare; manage evergreen competition. Wisteria is typically pruned a second time in summer.

Also in late winter: *Campsis* is spur-pruned to two or three buds (RHS pruning group 12). Climbing roses (RHS pruning group 17), December to February: flowered side shoots cut back by two thirds, and really old canes taken out at the base where the plant is congested; through the summer they are deadheaded, until the last flush where hips are wanted (`shorten_side_shoots`, `deadhead_or_select_flowers`; the routine in the core is `climbingRoseRoutine`).

The crimson glory vine (*Vitis coignetiae*, RHS pruning group 11, "in midwinter, and in midsummer, if restricted growth is required"): every shoot of the year that is not framework, flowered or not, and every free cane, cut "hard back in December or January to one or two buds (later pruning causes bleeding)", and the young shoots "shortened back once or twice during the summer" (Bean, of the genus, https://www.treesandshrubsonline.org/articles/vitis/). In the core: `vineRoutine`, 15 December, and 7 July and 15 August, to five or six leaves; a shoot ending in a bunch is left in summer, because the model puts the bunch at the shoot's end. The framework is not cut: a bound for it has to be declared by a design.

Ivy (*Hedera helix*, RHS pruning group 11, at any time): kept in bounds by annual pruning, outside the nesting season, which "generally lasts from March to August" (RHS, ivy on buildings). In the core: `ivyRoutine`, 25 February every year, free juvenile shoots standing out more than 0.5 m cut off at the timber (`trim_to_bounds`); 5 September every second year, adult growth cut back to within 0.5 m of its stem (`shorten_side_shoots`). Nothing is cut from March to August.

The trumpet vine (*Campsis* × *tagliabueana* 'Madame Galen', RHS pruning group 12): "Once a framework is established, usually in two to three years, 'spur-prune' the sideshoots annually in late winter. This involves cutting back all the sideshoots to within two or three buds of the main stems" (RHS growing guide). In the core: `trumpetVineRoutine`, 25 February every year from the third, every side shoot and free shoot of the year cut to one or two nodes (its leaves are opposite, so two or three buds are one or two nodes), stubs left to bear the year's shoots (`shorten_side_shoots`). The framework is not cut.

Lonicera periclymenum 'Graham Thomas' (RHS pruning group 11), in early spring: "wayward long shoots" cut (RHS honeysuckle guide). In the core: `honeysuckleGrahamThomasRoutine`, 1 March every year from the first after planting, free shoots more than 0.5 m out cut off at the structure (`trim_to_bounds`); and on planting day the stem it arrives with cut back by two thirds, "to encourage strong new shoots from the base" (`hard_prune`).

**Spring (March–May):** inspect winter survival; position and tie spring extension; prune Group 1 clematis (*C. cirrhosa*, *C. armandi*) immediately after flowering in mid to late spring, and only if needed, because they flower on the previous summer's shoots; replant *Thunbergia alata* after frost risk in late spring; monitor wisteria flower performance; manage roots and irrigation.

In the core, each Group 1 clematis is kept "to the space available" (RHS, of *C. armandii*) by cutting off at the structure the long free shoots that stand out beyond a stated line (`trim_to_bounds`): *C. cirrhosa* 'Freckles' (`clematisCirrhosaRoutine`) on 25 March from its second year, beyond 0.3 m, after its stems were cut to 0.3 m on planting day (RHS: Group 1 clematis are "pruned back hard the first spring after planting", to "a strong pair of leaf buds about 30cm (12in) above soil level"); *C. armandii* (`clematisArmandiRoutine`) on 20 May from its second year, beyond 0.6 m. Star jasmine (*Trachelospermum jasminoides*, RHS group 11: "Maintenance pruning, if required, should be done in spring"; `starJasmineRoutine`): 15 April from the second year, wayward free shoots beyond 0.3 m cut off, since the model cannot tie them in after the event. The distances are choices: the sources give none, and a design declares no envelope yet.

**Summer (June–August):** continuously observe and guide new leaders; summer wisteria pruning generally July–August; train rose canes, manage honeysuckle/clematis and control *Vitis*; prune climbing hydrangea and *Lonicera periclymenum* after flowering where needed (RHS pruning group 11); maintain visibility and circulation.

*Akebia quinata* (RHS group 11: "Those that flower on the previous year's growth should be pruned after flowering"; `akebiaRoutine`, from its third year, when it first flowers): 5 June, long free shoots more than 0.3 m out cut off at the timber; 1 September, those made since, beyond 0.5 m (`trim_to_bounds`). The distances are the species agent's choices. 'Graham Thomas' in early September: "Cut back flowered shoots by one-third in late summer" (RHS honeysuckle guide; `shorten_side_shoots`, keeping 60 to 70 per cent of each flowered side shoot, which stays a shoot).

**Autumn (September–November):** inspect lignification, developing flower buds and autumn colour; remove unwanted invasive/seeded spread; assess support clearance and winter exposure; stage next year's pruning/replacement plan.

**Important:** this is **not a one-visit-per-year scheme**. One *annual replanting* can be enough for the tender annual colour module, but perennial climbers demand multiple gardening/inspection interventions. Events are adjustable to plant age, site and cultivar.

## 4. Gardener objectives and preferences

Each Bower has a management policy with hard restrictions and artistic priorities:

- Preserve principal wisteria leaders and flowering spurs without sacrificing inspection/safety.
- Achieve seasonal composition while retaining chosen bands of visible timber.
- Maintain minimum public headroom, circulation and safe thorn/fruit exposure.
- Keep established evergreen sections **bounded**, not allowed to suffocate neighbouring species.
- Direct shoots to architecturally preferred branches and allow replacement of failed plants.
- Prevent root, moisture and foliage problems at sensitive timber junctions.
- Minimise maintenance burden **subject to horticultural adequacy**, not by assuming no intervention.

## 5. Gardener scheduling logic

Treat maintenance as a sequence of allowable actions with consequences:

1. Observe the current plant graph, season, meteorology and support graph.
2. Prioritise safety/inspection and health, then flower/foliage composition.
3. Select actions within feasible access and horticultural windows.
4. Apply each operation, mutate plant/contact graphs, then re-run relevant developmental responses.
5. Record expected vs actual outcome and add observations for calibration.

The first implementation may use explicit scripted maintenance calendars. Later it can evolve into interactive scheduling or a planning agent. Do not let an AI gardener silently invent botanical facts or bypass physical access constraints.

## 6. Minimum observation log for a future Bower prototype

Record plant ID, taxon/cultivar/propagation type, stock age/height, rooted soil conditions, observed leader path, monthly new shoot length, internode samples, leaf emergence, flower initiation/open dates, surviving winter leaves, contact successes/failures, pruning cut location, resulting regrowth, photographs with scale and gardener hours. Distinguish measured values from impressions.

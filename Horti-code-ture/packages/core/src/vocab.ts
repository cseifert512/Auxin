/**
 * Canonical vocabularies for the whole project.
 *
 * The specification documents were written separately and use overlapping but
 * different word lists for the same ideas (three for evidence status, two for
 * bud states). This file is the single source of truth; the `*_DOC_TERMS`
 * tables record how every term used in the documents maps on to it, and the
 * tests fail if a document term is left unmapped.
 */

// ---------------------------------------------------------------------------
// Evidence status: how far a value can be trusted.
// SIMULATION_KEY.md section 3 is the base list; `design_target` and
// `site_dependent` come from README.md "Working rules for agents".
// ---------------------------------------------------------------------------
export const EVIDENCE_STATUS = [
  /** Observed on a Bower prototype, nursery trial or monitored plant, with method and uncertainty. */
  'measured',
  /** Taken from a peer-reviewed study; applicability to this taxon and context must be stated. */
  'peer_reviewed',
  /** RHS or flora description: an observational envelope, never a growth coefficient. */
  'published_plant_profile',
  /** Fitted by this project to measured observations. */
  'calibrated',
  /** A number chosen so the model can run. Must be visible in every report that depends on it. */
  'provisional_design_assumption',
  /** A Bower design intention (for example the winter-evergreen share), not a biological fact. */
  'design_target',
  /** Cannot be fixed in the taxon library: decided per site. */
  'site_dependent',
  /** No value. The model must cope with its absence rather than invent one. */
  'unknown',
] as const;
export type EvidenceStatus = (typeof EVIDENCE_STATUS)[number];

/** Statuses that assert something about the real world and therefore need a citation. */
export const EVIDENCE_NEEDS_SOURCE: readonly EvidenceStatus[] = ['measured', 'peer_reviewed', 'published_plant_profile', 'calibrated'];
/** Statuses that are choices and therefore need a stated reason. */
export const EVIDENCE_NEEDS_BASIS: readonly EvidenceStatus[] = ['provisional_design_assumption', 'design_target'];
/** Statuses that may legitimately carry no value. */
export const EVIDENCE_MAY_BE_EMPTY: readonly EvidenceStatus[] = ['unknown', 'site_dependent'];

/** Every evidence term used in the documents, mapped to the canonical statuses it can mean. */
export const EVIDENCE_DOC_TERMS: Readonly<Record<string, readonly EvidenceStatus[]>> = {
  // SIMULATION_KEY.md section 3
  measured: ['measured'],
  published_plant_profile: ['published_plant_profile'],
  peer_reviewed: ['peer_reviewed'],
  calibrated: ['calibrated'],
  provisional_design_assumption: ['provisional_design_assumption'],
  unknown: ['unknown'],
  // SOURCES_AND_ASSUMPTIONS.md provenance template
  published: ['published_plant_profile', 'peer_reviewed'],
  'model assumption': ['provisional_design_assumption'],
  // README.md working rules
  evidence: ['measured', 'peer_reviewed', 'published_plant_profile', 'calibrated'],
  'design target': ['design_target'],
  'unresolved question': ['unknown'],
  'site-dependent decision': ['site_dependent'],
};

// ---------------------------------------------------------------------------
// Attachment: CONSTRAINTS_AND_PHENOLOGY.md section 2
// ---------------------------------------------------------------------------
export const ATTACHMENT_MECHANISM = ['stem_twining', 'petiole_twining', 'tendril', 'aerial_root', 'scramble_and_tie', 'none'] as const;
export type AttachmentMechanism = (typeof ATTACHMENT_MECHANISM)[number];

/**
 * Small parts a plant holds on or defends itself with, drawn by a viewer where
 * the engine says they are. `tendril`: a coiling organ opposite a leaf (vine).
 * `leaf_stalk_coil`: a leaf stalk wound round a support (clematis).
 * `aerial_roots`: a patch of clinging rootlets on the side of a stem that
 * touches a surface (ivy, climbing hydrangea, trumpet vine). `prickle`: a
 * thorn of the bark that hooks a scrambler on to its neighbours (rose).
 */
export const APPENDAGE_KIND = ['tendril', 'leaf_stalk_coil', 'aerial_roots', 'prickle'] as const;
export type AppendageKind = (typeof APPENDAGE_KIND)[number];

/**
 * How an inflorescence or a fruit is held from where it is attached.
 * `hanging`: it droops under its own weight (a wisteria raceme, a pod).
 * `facing_out`: it faces away from the support, or carries on the line of the
 * short shoot it ends (a clematis flower, a rose at the end of its side shoot).
 * `upright`: it stands above the shoot that bears it.
 */
export const ORGAN_HELD = ['hanging', 'facing_out', 'upright'] as const;
export type OrganHeld = (typeof ORGAN_HELD)[number];

export const ATTACHMENT_STATUS = ['searching', 'contacted', 'grasped', 'trained_by_human', 'stable', 'detached', 'failed', 'prohibited'] as const;
export type AttachmentStatus = (typeof ATTACHMENT_STATUS)[number];

/**
 * How a shoot that is not on a support stands, which its own weight decides
 * (`sim/free-shoot.ts`). No specification document names these states; they
 * are the three that the published work on searcher shoots tells apart.
 *   self_supporting  it holds its tip at or above the level, and steers it
 *                    towards up and the light
 *   pendulous        its weight has turned its tip below the level although
 *                    its growth points it above: it no longer steers, and
 *                    grows on as it hangs
 *   plumb            it hangs straight down
 */
export const SHOOT_POSTURE = ['self_supporting', 'pendulous', 'plumb'] as const;
export type ShootPosture = (typeof SHOOT_POSTURE)[number];

/**
 * Twining handedness, stated as the chirality of the helix the stem forms.
 * Chirality is intrinsic: it does not depend on the viewpoint or on which way
 * along the stem one travels, which is why it is used here instead of
 * "clockwise" / "anticlockwise".
 *
 *   right_handed  like an ordinary screw thread (Z-twist). A stem climbing a
 *                 vertical pole turns ANTICLOCKWISE when seen from above,
 *                 looking down on the growing tip. In a right-handed
 *                 coordinate system with z up: (cos t, sin t, c t), c > 0.
 *   left_handed   the mirror image (S-twist): CLOCKWISE seen from above.
 */
export const HANDEDNESS = ['right_handed', 'left_handed'] as const;
export type Handedness = (typeof HANDEDNESS)[number];

/**
 * Whether a manufactured surface may be touched by a plant. Everything is
 * `permitted` by default: the timber is the growing surface. `prohibited` and
 * `tie_only` exist so a project can declare an exclusion (a connection that
 * must stay visible, an access hatch).
 */
export const CONTACT_PERMISSION = ['prohibited', 'tie_only', 'permitted'] as const;
export type ContactPermission = (typeof CONTACT_PERMISSION)[number];

/**
 * How much of the structure a timber member is. KEY.md section 5.
 *   primary      the curved glulam beams that carry the building
 *   sub_lattice  lighter timber members and laths between them, there to
 *                refine the growing surface to the scale plants need
 */
export const MEMBER_TIER = ['primary', 'sub_lattice'] as const;
export type MemberTier = (typeof MEMBER_TIER)[number];

/**
 * The steel and fixings of the sub-lattice. Deliberately short: steel appears
 * only as slender cables where timber cannot give a plant a hold, and as tie
 * points. There are no steel rods, rails or frames in a Bower.
 */
export const SUPPORT_KIND = ['cable', 'tie_point'] as const;
export type SupportKind = (typeof SUPPORT_KIND)[number];

/** What a stretch of plant route is made of. */
export const ROUTE_MATERIAL = ['timber', ...SUPPORT_KIND] as const;
export type RouteMaterial = (typeof ROUTE_MATERIAL)[number];

// ---------------------------------------------------------------------------
// Plant habit
// ---------------------------------------------------------------------------
/**
 * `tree` was added on 4 December 2026 for the candidates for living structure (docs/LIVING_STRUCTURE_SHORTLIST.md): a
 * woody plant that stands on a trunk of its own. Like a shrub it has no climbing mechanism. Maps the RHS plant type
 * "Trees". A tree with a growth model is grown as a leader led and tied along the structure (`ON_STRUCTURE`, added
 * 7 December 2026); one without stays out of every planting (docs/LIVING_STRUCTURE_GAPS.md).
 */
export const LIFE_FORM = ['woody_climber', 'herbaceous_climber', 'shrub', 'tree'] as const;
export type LifeForm = (typeof LIFE_FORM)[number];

/**
 * How the engine puts a plant on the structure, worked out from its life form, its way of climbing and whether it
 * has a growth model (`onStructure` in attachment.ts). Added 7 December 2026 for the trees of living structure
 * (docs/LIVING_STRUCTURE_JOINS.md, "What has to come first: a tree that can be grown at all").
 *   climbs        a climber: it holds on by its own mechanism where it can, and is tied in by a gardener where it
 *                 cannot (a scrambling rose holds on nowhere by itself and is tied in everywhere)
 *   led_and_tied  a tree with a growth model. A tree does not climb: its profile keeps mechanism `none`. A leader is
 *                 led along the structure and tied in by the gardener at every stretch, as a pleached lime is or a
 *                 rose's canes are, and it never takes hold by itself. The word is the observations' own
 *                 (`STEM_SUPPORT`), for the same thing
 *   in_bed        a shrub, or a tree with no growth model: it stays in its bed and is never routed
 */
export const ON_STRUCTURE = ['climbs', 'led_and_tied', 'in_bed'] as const;
export type OnStructure = (typeof ON_STRUCTURE)[number];

/**
 * Each word in the words an observation of a stem uses for its support (`STEM_SUPPORT`), so that a plant grown in a
 * run can be asked about in the living-structure questions as it was grown. A climber is neither standing free nor
 * a leader led and tied: those words are about trees, and a climber has none.
 */
export const ON_STRUCTURE_STEM_SUPPORT: Readonly<Record<OnStructure, StemSupport | null>> = {
  climbs: null,
  led_and_tied: 'led_and_tied',
  in_bed: 'free',
};

export const LEAF_HABIT = ['deciduous', 'semi_evergreen', 'evergreen'] as const;
export type LeafHabit = (typeof LEAF_HABIT)[number];

/** How the plant is kept in the UK baseline: Thunbergia alata is perennial in warmth but replanted yearly. */
export const UK_CULTIVATION = ['perennial', 'annual_replant'] as const;
export type UkCultivation = (typeof UK_CULTIVATION)[number];

/**
 * Which of the plant's OWN shoots carry its flowers. "Wood" always means the
 * plant's stems, never the manufactured timber of the Bower.
 */
export const FLOWERING_WOOD = [
  /** Buds formed last season on shoots or spurs that must survive winter and pruning. */
  'previous_season',
  /** Flowers form on shoots grown in the same season. */
  'current_season',
  /** A first flush on older wood and a later one on new growth. */
  'both',
] as const;
export type FloweringWood = (typeof FLOWERING_WOOD)[number];

// ---------------------------------------------------------------------------
// Light. The taxon profiles describe where a plant will grow in the RHS's
// words, which the RHS defines by hours of direct sun a day at midsummer
// (rhs.org.uk/garden-design/shade-gardening):
//   full_sun        more than six
//   partial_shade   three to six
//   moderate_shade  two or three
//   deep_shade      fewer than two
// ---------------------------------------------------------------------------
export const SUN_CLASS = ['full_sun', 'partial_shade', 'moderate_shade', 'deep_shade'] as const;
export type SunClass = (typeof SUN_CLASS)[number];

/** Every phrase the taxon profiles use for the light a plant accepts, mapped to the classes it means. */
export const SUN_DOC_TERMS: Readonly<Record<string, readonly SunClass[]>> = {
  'full sun': ['full_sun'],
  sunny: ['full_sun'],
  sun: ['full_sun'],
  'partial shade': ['partial_shade'],
  'part shade': ['partial_shade'],
  'full shade': ['moderate_shade', 'deep_shade'],
  'partial to full shade': ['partial_shade', 'moderate_shade', 'deep_shade'],
  'shade to sun': ['full_sun', 'partial_shade', 'moderate_shade', 'deep_shade'],
};

/** The side of a structure a station or a stretch of route is on; `up` where it faces the sky and no side. */
export const COMPASS_QUARTER = ['north', 'east', 'south', 'west'] as const;
export type CompassQuarter = (typeof COMPASS_QUARTER)[number];

// ---------------------------------------------------------------------------
// Buds. The two documents list different single-word "bud states" that mix
// three independent things. They are separated here:
//   fate   what the bud will become
//   stage  how far along it is
//   end    why it stopped, if it did
// A dormant bud must still know whether it is floral, which a single state
// word cannot express.
// ---------------------------------------------------------------------------
export const BUD_FATE = ['undetermined', 'vegetative', 'floral'] as const;
export type BudFate = (typeof BUD_FATE)[number];

export const BUD_STAGE = ['initiated', 'dormant', 'developing', 'open', 'spent'] as const;
export type BudStage = (typeof BUD_STAGE)[number];

export const BUD_END = ['aborted', 'removed_by_pruning'] as const;
export type BudEnd = (typeof BUD_END)[number];

export interface BudStateMapping {
  fate?: BudFate;
  stage?: BudStage;
  end?: BudEnd;
  /** Set when the document term is not a bud state at all. */
  note?: string;
}

/** Every bud term used in the documents, mapped to the canonical triple. */
export const BUD_DOC_TERMS: Readonly<Record<string, BudStateMapping>> = {
  // CONSTRAINTS_AND_PHENOLOGY.md section 3 "Minimum bud states"
  undifferentiated: { fate: 'undetermined', stage: 'initiated' },
  vegetative: { fate: 'vegetative' },
  floral_induction: { fate: 'floral', stage: 'initiated' },
  floral_bud: { fate: 'floral', stage: 'initiated' },
  'dormant/overwintering': { stage: 'dormant' },
  developing: { stage: 'developing' },
  open: { stage: 'open' },
  senescent: { stage: 'spent' },
  aborted: { end: 'aborted' },
  removed_by_pruning: { end: 'removed_by_pruning' },
  // SIMULATION_KEY.md section 2 "Bud"
  competent: { note: 'Floral competence belongs to the bearing axis and plant (age, maturity), not to a bud.' },
  initiated_floral: { fate: 'floral', stage: 'initiated' },
  dormant: { stage: 'dormant' },
  spent: { stage: 'spent' },
};

// ---------------------------------------------------------------------------
// Gardener events: HORTICULTURAL_INTERVENTIONS.md section 2
// ---------------------------------------------------------------------------
export const GARDENER_EVENT = [
  'plant',
  'train_leader',
  'tie_in',
  'untie_or_reposition',
  'spur_prune',
  'hard_prune',
  /**
   * Flowered side shoots cut back to a share of their length, everything beyond the cut going with it, and old canes
   * taken out at the base where too many rise from it. Maps the RHS's routine pruning of climbing roses (pruning group
   * 17: "Prune any flowered side shoots back by two thirds of their length"; "if heavily congested, cut out any really
   * old branches from the base"; https://www.rhs.org.uk/plants/roses/climbing/pruning-guide). Not `spur_prune`, which
   * is wisteria's cut to two or three buds, and not `hard_prune`, which takes whole axes or the whole plant down.
   *
   * The same event, with its other options, maps two more routines of shoots that are not framework:
   *   a vine's (RHS pruning group 11, "in midwinter, and in midsummer, if restricted growth is required";
   *   https://www.rhs.org.uk/plants/19030/vitis-coignetiae/details). Bean, of the genus Vitis: "The young shoots are
   *   shortened back once or twice during the summer, and then cut hard back in December or January to one or two buds
   *   (later pruning causes bleeding)" (https://www.treesandshrubsonline.org/articles/vitis/). Every shoot of the year,
   *   flowered or not, and the free canes too, to a count of nodes from its base: in winter what is left is a stub
   *   that bears next year's shoot, in summer it is the same shoot, shorter.
   *   ivy's adult growth shortened where it stands out further than a stated distance from its stem (RHS, pruning
   *   group 11 at any time; the RHS ivy guide: "trim back any excess growth"; https://www.rhs.org.uk/plants/ivy/growing-guide).
   */
  'shorten_side_shoots',
  /**
   * Free shoots of the year that stand out from the structure further than a stated distance, and hold nothing, cut
   * off where they leave it. Maps the RHS's keeping of ivy in bounds: "it is easy to keep ivy from straying
   * out-of-bounds by annual pruning" (https://www.rhs.org.uk/prevention-protection/ivy-on-buildings). The model has no
   * declared envelope, so "out of bounds" is a free shoot whose tip stands further than the distance from the timber.
   * Not `remove_problem_growth`, which names no rule the engine can act on.
   */
  'trim_to_bounds',
  /**
   * Two living stems of one taxon brought together at a place and fixed there, so that they may grow into one piece
   * of wood. How, in the plant library's three words (`JOIN_METHOD`, `JOIN_HELD_BY`, `JOIN_BARK`): crossed or side by
   * side, tied or screwed, the bark left or cut. Maps docs/LIVING_STRUCTURE_JOINS.md, "The gardener's acts", **bind**;
   * the Baubotanik test fields crossed or bent shoots together and held them with thin rope or a screw (Mylo and others
   * 2023, in species/salix-alba/observations.json). Done in the dormant season, once both stems reach the place.
   * The join it makes is `Join` in sim/joins.ts.
   */
  'bind',
  /**
   * The tie of a bound join loosened, or taken off. Maps docs/LIVING_STRUCTURE_JOINS.md, "The gardener's acts",
   * **loosen or remove a binding**: "a tie left on a stem that thickens cuts into the bark and can strangle it". How:
   * `TIE_RELEASE`.
   */
  'loosen_tie',
  /**
   * One stem of one plant cut through at a named place: a point, or a height above the plant's foot, on the stem the
   * plan names (the plant's first main stem, or its stem at a join). Maps docs/LIVING_STRUCTURE_JOINS.md, "The
   * gardener's acts", **cut at a place**: "Plant addition needs a cut at a named place below a named join". Not
   * `hard_prune`, which takes whole axes or every stem back to a height. What the cut removes is what is left with no
   * way down to roots; a way down may pass through a join once it conducts (`JOIN_CONDUCTS_FROM`, sim/join-model.ts).
   * What becomes of the stub below the cut: `CUT_STUB`.
   */
  'cut_at',
  'thin_canopy',
  'deadhead_or_select_flowers',
  'water',
  'feed_or_mulch',
  'remove_problem_growth',
  'annual_replant',
  'monitor',
  'replace_failed_perennial',
] as const;
export type GardenerEventType = (typeof GARDENER_EVENT)[number];

/**
 * How far a gardener takes a plant's framework: part of a training plan (`TrainingPlan` in sim/types.ts), and a
 * decision about one plant on one building, never a fact about its kind. HORTICULTURAL_INTERVENTIONS.md section 2,
 * `train_leader` ("desired support route", "target position").
 *   top_of_support  led on for as long as there is support ahead of it
 *   height          nothing of the framework led higher than a stated height above the plant's foot
 */
export const TRAINING_EXTENT = ['top_of_support', 'height'] as const;
export type TrainingExtentKind = (typeof TRAINING_EXTENT)[number];

/**
 * Which of a plant's main stems a gardener sets to make height: part of a training plan.
 *   first  the first alone; the others run level and form the lowest tier (the Wisteria prototype's form)
 *   all    every one
 */
export const STEMS_LED_UP = ['first', 'all'] as const;
export type StemsLedUp = (typeof STEMS_LED_UP)[number];

/**
 * The standing of a figure a design gives about what is planted, such as the diameter of the stock bought: a decision
 * about the building and its planting, taken as it is given, never a finding about the plant's kind. It is not an
 * evidence status (`EVIDENCE_STATUS`), which says how far a figure about a plant can be trusted; the building side
 * writes it `given` (bower-blender's structure folders, `standing.status`).
 *   given  as the design gives it: a buying or building decision, with its source
 */
export const DESIGN_STANDING = ['given'] as const;
export type DesignStanding = (typeof DESIGN_STANDING)[number];

// ---------------------------------------------------------------------------
// Qualitative relationships between taxa: KEY.md section 3
// ---------------------------------------------------------------------------
export const RELATIONSHIP = ['complementary', 'competes_for_light', 'competes_for_root_resources', 'attachment_conflict', 'maintenance_conflict', 'seasonal_relay'] as const;
export type Relationship = (typeof RELATIONSHIP)[number];

/** Default standing of a taxon in the reference UK palette: KEY.md section 2, last column. */
export const PALETTE_STANDING = ['primary', 'core', 'conditional', 'optional', 'annual', 'ground_companion'] as const;
export type PaletteStanding = (typeof PALETTE_STANDING)[number];

/** RHS hardiness ratings. An approximate UK survival range, not a leaf-retention or flowering score. */
export const RHS_HARDINESS = ['H1a', 'H1b', 'H1c', 'H2', 'H3', 'H4', 'H5', 'H6', 'H7'] as const;
export type RhsHardiness = (typeof RHS_HARDINESS)[number];

// ---------------------------------------------------------------------------
// Living structure: observations of stems that thicken, join and carry, and
// the questions asked of them (docs/LIVING_STRUCTURE_OBSERVATIONS.md). Added
// 5 December 2026. The design table's structure file (bower-blender) uses the
// same words for its bonds and its plants: change one only with the other.
// ---------------------------------------------------------------------------

/** Written where a source does not say. Never a guess at what it would have said. */
export const NOT_SAID = 'not_said';

/**
 * How two stems are brought together to join.
 *   crossed       they cross at one point. Mylo and others (2023): "crosswise connection"; Wang (2024): "crossed".
 *   side_by_side  they are bent to touch along their length. Mylo and others (2023): "bending (tangential
 *                 connection)"; Wang (2024): "side by side". Filing Mylo's words here is this library's reading.
 */
export const JOIN_METHOD = ['crossed', 'side_by_side'] as const;
export type JoinMethod = (typeof JOIN_METHOD)[number];

/** What holds two stems together while they join: rope or elastic rope (`tied`), or a screw through both. */
export const JOIN_HELD_BY = ['tied', 'screwed'] as const;
export type JoinHeldBy = (typeof JOIN_HELD_BY)[number];

/** The bark where two stems meet: left as it is, or cut away to bare the wood. */
export const JOIN_BARK = ['left', 'cut'] as const;
export type JoinBark = (typeof JOIN_BARK)[number];

/**
 * How far a join has gone.
 *   held         fixed together, nothing grown yet
 *   grown_over   bark has closed over the join; what the wood underneath is doing is not known from outside
 *   merged_wood  in a cut section the wood of the two stems runs together
 *   shared_ring  in a cut section a year's ring runs round both stems
 *   parted       it came apart, or one side died
 * Only `held`, `grown_over` and `parted` can be seen without cutting the join open.
 */
export const JOIN_STATE = ['held', 'grown_over', 'merged_wood', 'shared_ring', 'parted'] as const;
export type JoinState = (typeof JOIN_STATE)[number];

/**
 * What a gardener does to the tie of a join (`loosen_tie`).
 *   loosen  the tie is undone and put back with room in it, so that the stems can thicken under it again
 *   remove  the tie is taken off, and the join is held by nothing but itself
 */
export const TIE_RELEASE = ['loosen', 'remove'] as const;
export type TieRelease = (typeof TIE_RELEASE)[number];

/**
 * What becomes of the stub below a cut at a place (`cut_at`).
 *   left       it stays on its roots and shoots again from below the cut, as a stub left by any hard cut does
 *   kept_bare  it stays on its roots, and the gardener rubs off every shoot it makes, so that it carries nothing and
 *              what it would have fed goes to the stems that are kept. How long a stub kept bare of leaves lives is
 *              not modelled: it stands as cut
 *   taken_out  it is dug out with its roots: in plant addition (Baubotanik) the lower stems and their containers are
 *              taken away once what is above is joined (docs/LIVING_STRUCTURE_JOINS.md, "The techniques")
 */
export const CUT_STUB = ['left', 'kept_bare', 'taken_out'] as const;
export type CutStub = (typeof CUT_STUB)[number];

/**
 * What a stem that goes on thickening where it lies against the structure does to it, as the design report names it
 * (sim/presses.ts). The model lets the stem's surface pass into the member or cable; a plant cannot, and grows round
 * it, is pinched by it, or takes it in. A tree taking in a wire fixed to it is well known.
 *   pressed   its surface would go into a member or a cable
 *   engulfed  it would go deeper into a cable than the cable is thick: the steel would be inside the living stem,
 *             a cost to the building and to the plant (CLAUDE.md, "The timber is the growing surface")
 */
export const PRESS_OUTCOME = ['pressed', 'engulfed'] as const;
export type PressOutcome = (typeof PRESS_OUTCOME)[number];

/** How a stem is grown, part 1: what its roots are in. */
export const ROOTED_IN = ['ground', 'container'] as const;
export type RootedIn = (typeof ROOTED_IN)[number];

/** How a stem is grown, part 2: whether it is led along a support and tied to it. */
export const STEM_SUPPORT = ['free', 'led_and_tied'] as const;
export type StemSupport = (typeof STEM_SUPPORT)[number];

/**
 * How a stem is grown, part 3: how it is cut, as the RHS guides use the words.
 *   pollarded  cut back to the same heads on a trunk, again and again
 *   coppiced   cut to near the ground, again and again
 *   pleached   side shoots tied flat and cut back each year
 *   clipped    sheared as a hedge
 */
export const STEM_CUT = ['not_cut', 'pollarded', 'coppiced', 'pleached', 'clipped'] as const;
export type StemCut = (typeof STEM_CUT)[number];

/** How a stem is grown, part 4: whether it is joined to another stem. */
export const STEM_JOINED = ['joined', 'not_joined'] as const;
export type StemJoined = (typeof STEM_JOINED)[number];

/**
 * What an observation measured or states, each with its one unit (OBSERVATION_UNIT).
 *   stem_diameter          across the stem
 *   stem_girth             round the stem
 *   ring_width             wood laid on each side of the stem in a year
 *   stem_area_gain         growth of the stem's cross-section over a stated number of years, as a share of the start
 *   girth_gain             growth of the girth over a stated number of years, as a share of the start
 *   leader_extension       length a leading shoot adds in a season
 *   bend_radius            the tightest radius a stem of a stated diameter is bent to without harm
 *   join_seen              pairs seen joined (the value), out of pairs tried (`n`, where said)
 *   join_seasons_to_state  the season in which a join reached a stated state, counted as the observation says
 *   join_share_taken       the share of pairs tried that joined
 *   join_strength          stress at which a grown join broke, loaded as stated
 *   green_wood_stiffness   modulus of elasticity of green wood
 *   green_wood_strength    stress at which green wood broke, loaded as stated
 *   green_wood_density     weight per volume of green wood, water and all
 *   basic_specific_gravity dry matter per green volume, against water. Not the weight of living wood, which is
 *                          mostly water
 */
export const OBSERVATION_QUANTITY = [
  'stem_diameter',
  'stem_girth',
  'ring_width',
  'stem_area_gain',
  'girth_gain',
  'leader_extension',
  'bend_radius',
  'join_seen',
  'join_seasons_to_state',
  'join_share_taken',
  'join_strength',
  'green_wood_stiffness',
  'green_wood_strength',
  'green_wood_density',
  'basic_specific_gravity',
] as const;
export type ObservationQuantity = (typeof OBSERVATION_QUANTITY)[number];

/** The unit each quantity is written in. `share` is a fraction from 0 to 1; `ratio` has no unit. */
export const OBSERVATION_UNIT: Readonly<Record<ObservationQuantity, string>> = {
  stem_diameter: 'mm',
  stem_girth: 'mm',
  ring_width: 'mm',
  stem_area_gain: 'share',
  girth_gain: 'share',
  leader_extension: 'm',
  bend_radius: 'm',
  join_seen: 'pairs',
  join_seasons_to_state: 'season',
  join_share_taken: 'share',
  join_strength: 'MPa',
  green_wood_stiffness: 'MPa',
  green_wood_strength: 'MPa',
  green_wood_density: 'kg/m3',
  basic_specific_gravity: 'ratio',
};

/**
 * What kind of figure an observation is. A median, a mean, a typical figure or a single stem says nothing of the
 * thinnest or the thickest; only a `range` of measured stems does. A `count` is a number of things seen, such as
 * pairs seen joined.
 */
export const OBSERVATION_STATISTIC = ['single', 'median', 'mean', 'range', 'typical', 'count', NOT_SAID] as const;
export type ObservationStatistic = (typeof OBSERVATION_STATISTIC)[number];

/**
 * What an age is counted from.
 *   plant          the plant's own age, from seed or cutting
 *   planting       seasons since it was planted where it stands
 *   joining        seasons since its stems were brought together
 *   section_rings  rings counted from the pith in a cut section: the age of the wood at that place, not of the
 *                  plant and not of a join
 */
export const AGE_CLOCK = ['plant', 'planting', 'joining', 'section_rings'] as const;
export type AgeClock = (typeof AGE_CLOCK)[number];

/** What plant an observation was made on, against the taxon whose file it is in. Only `this_taxon` answers. */
export const SUBJECT_RELATION = ['this_taxon', 'variety', 'relative'] as const;
export type SubjectRelation = (typeof SUBJECT_RELATION)[number];

/** Which part of the plant an observation was made on. */
export const PLANT_PART = ['stem', 'branch', 'aerial_root'] as const;
export type PlantPart = (typeof PLANT_PART)[number];

/** How a piece of wood or a join was loaded to break it. */
export const WOOD_LOADING = ['bending', 'compression_along_grain', 'tension_across_join'] as const;
export type WoodLoading = (typeof WOOD_LOADING)[number];

/** Where on a stem an observation was made: a distance above the ground or above a join, or breast height. */
export const MEASURED_FROM = ['ground', 'join', 'breast_height', NOT_SAID] as const;
export type MeasuredFrom = (typeof MEASURED_FROM)[number];

/**
 * Graph B: the living plant, and the record of what was done to it.
 * SIMULATION_KEY.md section 2.
 *
 * Nothing here is ever deleted. A cut marks what it removed with the day it
 * went, so any past moment can be shown again and every change traced to the
 * event that caused it.
 */
import type { Bower } from '../bower/types.ts';
import type { Site } from '../light/site.ts';
import type { Vec3 } from '../math/vec3.ts';
import type { TaxonProfile } from '../taxon.ts';
import type { AppendageKind, AttachmentStatus, BudEnd, BudStage, CutStub, GardenerEventType, StemsLedUp, TieRelease } from '../vocab.ts';
import type { JoinSetting, JoinStateAhead, JoinWay } from './join-model.ts';
import type { FreeShoot } from './free-shoot.ts';
import type { LightFrom } from './light-from.ts';
import type { GrowthModel } from './model.ts';
import type { Rng } from './rng.ts';
import type { StemPath } from './stem-path.ts';
import type { Viewpoint } from './view.ts';

/**
 * `side_shoot`: a short free-standing shoot thrown by an established stem,
 * leafy and ending in the inflorescence. It is not a spur: a spur is
 * wisteria's short flowering wood and has its own rules. The render contract
 * has no word for it yet and shows it as `spur`, short flowering wood.
 */
export type AxisRole = 'leader' | 'lateral' | 'whip' | 'spur' | 'side_shoot';
/** How a stretch of stem sits: wound round its support, running along it, or unsupported. Who holds it is the run's `by`. */
export type HoldMode = 'twine' | 'along' | 'free';
/** What a shoot is trying to do at the next node. */
export type Intent = 'riser' | 'tier' | 'free';

/** One stretch of an axis along one member or cable. */
export interface Run {
  edgeId: string;
  fromNode: string;
  toNode: string;
  mode: Exclude<HoldMode, 'free'>;
  status: AttachmentStatus;
  /** 'plant' when the shoot took hold by itself, otherwise the gardener event that tied it. */
  by: string;
  day: number;
  firstPoint: number;
  lastPoint: number;
}

export type Tip =
  | { state: 'at_node'; nodeId: string; came: string | null }
  | { state: 'on_route'; edgeId: string; toNode: string; path: StemPath; d: number; emitted: number; run: number }
  /** `rod` is the shoot as its mechanics see it, kept from its first free length on (`free-shoot.ts`). */
  | { state: 'free'; dir: Vec3; grownM: number; planM: number; rod?: FreeShoot }
  /**
   * A stem led from its stool to a line (`TrainingPlan.leads`), on the free stretch between: `path` runs straight from
   * where the stem stands to the place it is tied (no support, no route). There it is tied on to the line (`onto`), or,
   * where `onto` is null, stops for the reason `why` gives. With `across`, the stem is one led along a chain, crossing a
   * gap in it from one member to the next (`chain.ts`, a bridge `gapM` long, centre line to centre line).
   */
  | { state: 'led'; path: StemPath; d: number; emitted: number; onto: LeadTie | null; why: string; across?: { from: string; to: string; gapM: number } }
  /**
   * `retry` is set where the shoot stopped for want of a hold: a gardener who starts tying in can set it going again.
   * `held` is set where a gardener stopped it under the height the training plan holds the plant below, and is where
   * it was on its support: a later plan that takes the plant higher sets it going again from there.
   */
  | { state: 'stopped'; reason: string; retry?: { nodeId: string; came: string | null }; held?: Extract<Tip, { state: 'on_route' }> };

/**
 * Where a stem led from its stool is tied on to its line: the stretch of route it is tied to, the way along it, how it
 * holds it, and how far along the path laid on that stretch the place it is tied stands (`d0`).
 */
export interface LeadTie {
  edgeId: string;
  fromNode: string;
  toNode: string;
  path: StemPath;
  d0: number;
  mode: Exclude<HoldMode, 'free'>;
  tied: boolean;
}

export interface Axis {
  id: string;
  plantId: string;
  role: AxisRole;
  /** 0 for a trunk stem, 1 for a lateral off it, and so on. */
  order: number;
  parent: { axisId: string; pointIndex: number } | null;
  children: string[];
  bornDay: number;
  /** Calendar year its first growth was made: the wood's cohort. */
  bornYear: number;

  // ---- geometry, one entry per point, base to tip ----
  /** Where the stem touches its support, or its centre line where unsupported. */
  contact: Vec3[];
  /** Unit direction away from the support; zero where unsupported. */
  away: Vec3[];
  bornDayAt: number[];
  removedDayAt: (number | null)[];
  /** Stem length from the base to each point. */
  lengthAt: number[];
  radiusMm: number[];

  /** Points still on the plant. A cut lowers this; the points beyond keep their history. */
  alive: number;
  /** Set when the whole axis has gone. */
  removedDay: number | null;
  /**
   * The length at which it stops. A lateral, a long shoot and a side shoot each have one, planned when they start.
   * A main stem has one only where a length of stem is published for its taxon (`architecture.maxStemLengthM`);
   * otherwise `Infinity`: it goes on while it has support ahead and the training plan allows.
   */
  targetLengthM: number;
  ratePerSeasonM: number;
  intent: Intent;
  tip: Tip;
  runs: Run[];
  /** Edges this axis has already travelled, and those its first step must avoid. */
  used: Set<string>;
  avoid: Set<string>;
  /** Lattice nodes passed, with the point index there. */
  nodesPassed: { nodeId: string; pointIndex: number }[];

  // ---- leaf bookkeeping ----
  sinceLeafM: number;
  nextLeafM: number;
  leafSide: 1 | -1;
  /** Year in which this shoot was cut back in summer, if it was. */
  summerPrunedYear: number | null;

  // ---- appendage bookkeeping ----
  /** Leaf nodes laid down on this axis so far: the place in a repeating pattern such as a vine's tendrils. */
  leafNodeCount: number;
  /** Where the axis has got to between one prickle and the next, and between one patch of clinging rootlets and the next. */
  prickles: Spacing;
  rootlets: Spacing;
  /** For a flowering side shoot, the last calendar year it lives: it is shed before growth starts in the year after. */
  lastYear: number | null;
  /** Growth a side shoot has made but not yet laid down as stem: it lengthens by millimetres a day and is stored a step at a time. */
  owedM: number;
  /** For a flowering side shoot: the day its bud breaks. It does not grow before then. */
  breaksDay?: number;
  /** For a flowering side shoot: the length it is to make, which sets how thick it is along its length as it grows. */
  plannedM?: number;
  /** For a flowering side shoot shortened by a gardener (`shorten_side_shoots`): the growing season the cut was made for. */
  shortenedYear?: number;
  /**
   * What cuts have taken off this axis, oldest first. A cut stem that grows again grows from the cut, so at the cut
   * what went is moved here and the axis's own lists hold only what stands: `alive` is then their length.
   */
  cutOff?: CutPiece[];
  /**
   * Set where a cut went through the stem this axis grew on from, below it, and this part lived on through a join that
   * conducts (docs/LIVING_STRUCTURE_JOINS.md, "Cutting across a join"; `network.ts`): the day of the cut and the event.
   * Its `parent` is still the stem it grew from, at the cut end, and never changes; but no wood joins them from that
   * day, so nothing flows between them and a cut of the stub does not take it. Its first point stood one point above
   * the stub's cut end: the stretch between went with the cut.
   */
  cutFrom?: { day: number; by: string };
  /** Wood it went in with, for a stem planted as stock of a given girth (`Planting.stockDiameterMm`). */
  stock?: Stock;
  /**
   * For a stem led from its stool to a line (`TrainingPlan.leads`), and a shoot that grows on from it after a cut:
   * which lead (an index into `leads`), which of its stems, how long its free stretch is from the bed to the place it is
   * tied, m, where that place is, and the day it was tied there (null until it is).
   */
  led?: { lead: number; stem: number; freeM: number; tieAt: Vec3; tiedDay: number | null };
}

/**
 * The part of a stem a cut took off, kept so that a film shows it until the day it went. Its first point is the cut
 * end, which stays on the stem as well: the piece is drawn from where it was cut.
 */
export interface CutPiece {
  contact: Vec3[];
  away: Vec3[];
  bornDayAt: number[];
  removedDayAt: (number | null)[];
  radiusMm: number[];
}

/**
 * Where an organ stood on a piece a cut took off: which of its axis's `cutOff` pieces, and the point on it. Its own
 * `pointIndex` is then the cut end, so that it never names a point the stem grows after the cut.
 */
export interface OnCutPiece {
  piece: number;
  pointIndex: number;
}

/** Progress along a stem towards the next of something set at intervals. */
export interface Spacing {
  /** Stem length since the last one. */
  sinceM: number;
  /** Stem length from the last one to the next; null until it has been drawn. */
  nextM: number | null;
  /** How many have been placed. */
  count: number;
}

/** A place on a stem that bore a leaf in its first season and may carry a spur afterwards. */
export interface LeafNode {
  axisId: string;
  pointIndex: number;
  year: number;
  side: 1 | -1;
  /** True once a spur or whip has grown from it. */
  taken: boolean;
  /** The flowering side shoot growing from it, while there is one. */
  sideShootId: string | null;
  /** How many leaf nodes its axis had laid before it: its place in the turn of the leaves round the stem. */
  ordinal?: number;
}

export interface LeafSite {
  plantId: string;
  axisId: string;
  /** Set where a cut took it off with the stem it stood on. */
  cutOff?: OnCutPiece;
  pointIndex: number;
  position: Vec3;
  direction: Vec3;
  lengthM: number;
  /** First calendar year in leaf. */
  firstYear: number;
  /** Last calendar year in leaf; null for a leaf position renewed every year (a spur). */
  lastYear: number | null;
  /**
   * True where the leaf is kept through winter: every leaf of an evergreen
   * plant, unless its model has it lose a share of them; and on any other
   * plant the share its model says it keeps (`organs.winterLeafShare`).
   */
  evergreen: boolean;
  bornDay: number;
  removedDay: number | null;
  /** Which of the taxon's leaf forms it is, where its growth model names one. */
  form?: string;
  /**
   * For a leaf that a plant which is not evergreen keeps through the winter
   * after its last season: the day of the following spring on which it is to
   * be shed, as the new leaves open. `lastYear` is the year of that spring.
   * And for an evergreen leaf at the end of its life, on a plant whose model
   * gives the window its old leaves fall in (`phenology.evergreenLeafFallDoy`):
   * the day in that window on which it falls; `lastYear` is the year of that day.
   */
  shedPlannedDay?: number;
}

/**
 * One fruit, or one cluster of them, where a flower set. It has a place on
 * the plant's own wood and goes with that wood when it is cut.
 */
export interface FruitSite {
  id: string;
  plantId: string;
  axisId: string;
  /** Set where a cut took it off with the stem it stood on. */
  cutOff?: OnCutPiece;
  pointIndex: number;
  position: Vec3;
  /** Unit direction it is held in; null where it hangs. */
  direction: Vec3 | null;
  /** Length when full grown. */
  lengthM: number;
  /** Calendar year in which it set. */
  year: number;
  /** It swells from the first day to the second, and ripens from the third to the fourth. */
  swell: [number, number];
  ripen: [number, number];
  /** The day it will fall if nothing removes it first. */
  fallPlannedDay: number;
  removedDay: number | null;
  /** `fell`, or the event or cause that took its stem. */
  removedBy: string | null;
  form?: string;
}

/** A tendril, a coiled leaf stalk, a patch of clinging rootlets or a prickle, at its place on a stem. */
export interface AppendageSite {
  plantId: string;
  axisId: string;
  /** Set where a cut took it off with the stem it stood on. */
  cutOff?: OnCutPiece;
  /** The stem point it goes with when the stem is cut. */
  pointIndex: number;
  kind: AppendageKind;
  position: Vec3;
  direction: Vec3;
  lengthM: number;
  /** True where it has hold of the structure. */
  holding: boolean;
  /** Thickness of the member or cable it has hold of, in millimetres; null where it holds nothing. */
  heldDiameterMm: number | null;
  bornDay: number;
  removedDay: number | null;
}

export interface FloralBud {
  id: string;
  plantId: string;
  /** The wood that bears it: a spur or pruned stub, or a shoot of the current year. Always the plant's own wood. */
  axisId: string;
  /** Set where a cut took it off with the stem it stood on. */
  cutOff?: OnCutPiece;
  /** The point of that wood it stands on; null for the tip of a spur, wherever pruning has left that tip. */
  pointIndex: number | null;
  fate: 'floral';
  stage: BudStage;
  end: BudEnd | null;
  initiatedDay: number;
  /** Calendar year in which it should flower. */
  floweringYear: number;
  openDay: number | null;
  spentDay: number | null;
  endedDay: number | null;
  /** The event that removed it, where one did. */
  endedBy: string | null;
  /** Set when it opens. */
  position: Vec3 | null;
  /**
   * Where it stood on the day it opened. `position` moves with the stem while a shoot in the air is still being laid
   * along the shape its weight gives it; this does not, so that what is decided from the place a flower opened at
   * (whether another follows it) is decided once.
   */
  openedAt?: Vec3;
  /** Unit direction the inflorescence is held in, set when it opens; null where it hangs. */
  direction: Vec3 | null;
  /** Which of the taxon's flower forms it is, where its growth model names one. */
  form?: string;
  lengthM: number;
  /**
   * Days on which it will begin to swell, open and drop, fixed when its
   * development is set going; -1 until then. Days, not days of the year, so
   * that a winter display can open in one year and finish in the next.
   */
  developDay: number;
  openPlannedDay: number;
  spentPlannedDay: number;
  /**
   * For a plant that flowers again where a flower has gone over: which
   * flower of its place in its season this is. Absent for the first; 1 for
   * the one that follows it, and so on.
   */
  flush?: number;
  /** The flower that followed this one at the same place, where one did or is on its way. */
  followedBy?: string;
  /** The fruit this flower set, where it set one. */
  fruitId?: string;
  /** The gardener event that took its spent head off, where one did. */
  deadheadedBy?: string;
}

export interface PendingLateral {
  parentId: string;
  pointIndex: number;
  nodeId: string;
  breakYear: number;
  order: number;
  avoid: string[];
  intent: Intent;
}

export interface PendingWhip {
  hostId: string;
  pointIndex: number;
  startDay: number;
  planM: number;
}

export interface Plant {
  id: string;
  taxonId: string;
  stationId: string;
  /** The day the station was first planted. */
  plantedDay: number;
  /** The year the plant now growing was set out: the same as `firstPlantedYear` unless it has been replanted. */
  plantedYear: number;
  firstPlantedYear: number;
  /** `dead`: killed, with nothing growing until someone replants it. */
  status: 'alive' | 'dead' | 'removed';
  /**
   * Independent random streams, so that an intervention disturbs only what it
   * touches: stripping flower buds must not reroute the framework, or two
   * scenarios could not be compared.
   *   arch    routes, branching, planned lengths
   *   organ   leaves, spurs, whips
   *   flower  flower buds, their dates, and how hard each shoot is cut
   */
  rng: { arch: Rng; organ: Rng; flower: Rng };
  /**
   * Tells this plant's places apart from another's when a decision is seeded
   * from where it is made (`placeRng`): fruit set, appendages and flowering
   * side shoots are decided that way, and draw nothing from the three streams.
   */
  placeSeed: number;
  axisIds: string[];
  leafNodes: LeafNode[];
  pendingLaterals: PendingLateral[];
  pendingWhips: PendingWhip[];
  /** Stubs left by a hard prune, which will shoot again at the next bud break. */
  pendingRegrowth: string[];
  /**
   * Standing instructions from the gardener: whether framework growth is tied in along the timber sub-lattice, and
   * how far and in what form the framework is taken (`TrainingPlan`).
   */
  training: { tieToTimber: boolean; by: string | null } & TrainingPlan;
  /** Last calendar year in which the plant was summer-pruned. */
  summerPrunedYear: number | null;
  /** Last calendar year whose season start has been processed. */
  seasonStarted: number | null;
  /**
   * Set on the day the year's flower buds form along the shoots. Growth made
   * after that day goes on forming buds until `untilDay`: for a plant that
   * flowers the same year, as long as a bud could still open within its
   * season; for one that flowers after the winter, to the end of the year.
   */
  budding: { untilDay: number; jan1Day: number; chance: number; minShootM: number; openYear: number; fallYear: number; firstOpenDoy: number; lastOpenDoy: number; leadDays: number; sameYear: boolean } | null;
}

// ---------------------------------------------------------------------------
// Scenario
// ---------------------------------------------------------------------------
/**
 * How far a gardener takes a plant's framework.
 *   top_of_support  it is led on for as long as there is support ahead of it
 *   height          nothing of the framework is led higher than `heightM` above the plant's foot (its root
 *                   station): a stem that comes to that height on a rising member is stopped there, and none is
 *                   started up a member from it
 */
export type TrainingExtent = { to: 'top_of_support' } | { to: 'height'; heightM: number };

/**
 * A gardener's plan for the framework of one plant. Every part of it is a decision made for that plant on that
 * building; none is a fact about the plant's kind. What bounds a plant's own stems, where anything published does,
 * is its growth model's `architecture.maxStemLengthM`.
 */
export interface TrainingPlan {
  extent: TrainingExtent;
  /**
   * Which of the plant's main stems are set to make height when they start: the first alone, the others running
   * level as the lowest tier, or every one. It acts on a stem as it starts, so a change made by a later
   * `train_leader` reaches only the stems that start after it.
   */
  stemsLedUp: StemsLedUp;
  /**
   * The members and cables, by id, that the gardener leads the main stems set to make height along, and no others:
   * the route a designer has drawn for a trained stem. Each such stem is led from the plant's root station along
   * them, the shortest way to their far end, and is there arrived, as at the top of the support. Left out: the
   * shortest way to the top of the support, by whatever has room. A decision about this plant on this building.
   */
  along?: readonly string[];
  /**
   * How far off the face of the members it is led along the gardener holds such a stem, m: its contact line is laid
   * this far out from the face, square to it, so that its bark stands that far off the wood. A gap a design leaves on
   * purpose, as for a stem led over another where the two cross. Left out or 0: on the face. Only the main stems led
   * along the members `along` names are held off them, and only where they lie along one; a stem coiling round a member
   * is not. A decision about this plant on this building.
   */
  offFaceM?: number;
  /**
   * Which side of the members `along` names such a stem is laid on: the face that looks most nearly this way, in the
   * frame of the Bower. Left out: the face with the most room (`chooseFace`). A decision about this plant on this
   * building, as where a design has drawn the stem.
   */
  faceToward?: Vec3;
  /**
   * Stems led from the plant's stool to lines of the building, where they are several and go different ways, as a
   * gardener leads three rods of one willow stool up three blades. Each lead's stems grow from the plant's root station,
   * its bed, free (as stem, with no support and no route) straight to the place `fromM` m along the first member or
   * cable of its `along`, measured from that member's first point; there they are tied, and from there they are led
   * along that chain to its far end as `along` leads a stem, with the plan's `faceToward` and `offFaceM`. Every stem
   * of every lead goes in on planting day, each its own piece of stock, and they are the plant's main stems: the
   * further trunk stems its growth model would start are not started. Not with `along`. A decision about this plant on
   * this building: `fromM` and the free stretch are the design's, standing `given`, not figures about the plant.
   */
  leads?: readonly Lead[];
}

/** One lead of a training plan (`TrainingPlan.leads`): a chain of members and cables, where on the first the stems are tied, and how many stems. */
export interface Lead {
  along: readonly string[];
  fromM: number;
  stems: number;
}

/** The plan of a plant nobody has said anything about: to the top of the support, the first stem making the height. */
export const DEFAULT_TRAINING: TrainingPlan = { extent: { to: 'top_of_support' }, stemsLedUp: 'first' };

export interface Planting {
  plantId: string;
  taxonId: string;
  stationId: string;
  /** ISO date. */
  date: string;
  /** Whether the gardener ties framework growth in from planting day. */
  tieToTimber?: boolean;
  /** How far and in what form the framework is taken, from planting day. Left out: `DEFAULT_TRAINING`. */
  train?: Partial<TrainingPlan>;
  /**
   * The length of stem the plant goes in with, m: the stock bought, a decision about this planting. Left out: the
   * nursery cane its growth model assumes (`architecture.nurseryCaneM`).
   */
  stockLengthM?: number;
  /**
   * The diameter of that stock at its foot, mm, as the design gives it: a buying decision, not a figure about the
   * plant's kind. The stem goes in with this girth, tapering along the stock (`Stock`), and thickens from it by its
   * growth model. Left out: it goes in as thin as a growing tip, as its growth model has every new stem.
   */
  stockDiameterMm?: number;
}

/**
 * Wood a stem went in with: a stock bought with its girth, `radiusMm` at its foot and `lengthM` long. It tapers along
 * its length as the pipe model has a stem of that length that bears nothing above it (`stockRadiusMm` in engine.ts).
 * `fromM` is how far along the stock the axis's first point stands: 0 for the stem planted, more for the part above
 * a cut that lives on as an axis of its own.
 */
export interface Stock {
  radiusMm: number;
  lengthM: number;
  fromM: number;
}

/**
 * A bind a gardener means to make: two stems of one taxon brought together at a place and fixed there
 * (docs/LIVING_STRUCTURE_JOINS.md, "The gardener's acts"). Which stems is not named: a gardener takes the stem of each
 * plant that comes nearest the place, two different stems where both plants are one. The bind is made on the first
 * visit on which both reach it; until then the gardener comes back on the same day of each year.
 */
export interface BindPlan {
  /** Unique in the scenario: the join it makes is called by it. */
  id: string;
  /** The plants whose stems are bound: two, or the same one twice. */
  plants: [string, string];
  /** Where, in the frame of the Bower. */
  at: Vec3;
  /** How, in the plant library's three words. */
  way: JoinWay;
  /** How far from the place a stem may be and still be drawn to it and tied: a decision about the job, in metres. */
  reachM: number;
  /**
   * For a tied join: the diameter of stem the tie holds without pressing on it, in millimetres. Left out: it is put on
   * snug, at the thicker of the two stems where they are bound on the day.
   */
  tieHoldsMm?: number;
  /** The tie loosened or taken off, on the first visit after this many growing seasons from the bind; loosened, it is put back to hold stems up to `holdsMm`. */
  loosen?: { afterSeasons: number; release: TieRelease; holdsMm?: number };
}

/**
 * A cut at a named place (docs/LIVING_STRUCTURE_JOINS.md, "The gardener's acts", **cut at a place**): one stem of one
 * plant cut through at a point. The stem is the plant's stem at the join `stemAt` made, or the stem of the plant
 * nearest `at`, or else its first main stem; the point is the first on it at `heightM` above the plant's foot, or the
 * nearest to `at`. What it removes is what is left with no way down to roots (`network.ts`).
 */
export interface CutPlan {
  /** Unique in the scenario. */
  id: string;
  /** A bind's id: the stem of the plant at the join it made. */
  stemAt?: string;
  /** Height above the plant's root station, m: the cut is at the first point of the stem, from its foot, at or above it. */
  heightM?: number;
  /** A place in the frame of the Bower: the cut is at the stem's point nearest it. */
  at?: Vec3;
  /** How far from `at` the stem may be, m. */
  reachM: number;
  stub: CutStub;
}

export type GardenerAction =
  /** A planned bind attempted: made where both stems reach the place, and tried again a year later where they do not. */
  | { type: 'bind'; plantId: string; bind: BindPlan }
  /**
   * The tie of a join loosened (put back looser: to hold stems up to `holdsMm`, or else with the room it was first
   * given over the thicker stem as it is now) or removed.
   */
  | { type: 'loosen_tie'; plantId: string; joinId: string; release: TieRelease; holdsMm?: number }
  /** One stem cut through at a named place (`CutPlan`). */
  | { type: 'cut_at'; plantId: string; cut: CutPlan }
  /** `train` changes the plan from this day on; a part of it left out stays as it was. */
  | { type: 'train_leader'; plantId: string; tieToTimber: boolean; train?: Partial<TrainingPlan> }
  | { type: 'spur_prune'; plantId: string; season: 'summer' | 'winter' }
  | { type: 'hard_prune'; plantId: string; target: { axisId: string } | { leader: number } | { allSpursOn: { leader: number } } | { allStems: true }; keepM: number }
  | { type: 'monitor'; plantId: string }
  /**
   * Flowered side shoots shortened so that a share of each is kept, drawn for each shoot from `keepShare`; and, with
   * `renewCanes`, where more than that many canes rise from the base, the oldest beyond it cut out low down to shoot again.
   */
  | {
      type: 'shorten_side_shoots';
      plantId: string;
      /**
       * How much of each shoot is kept: one of the three. A share of its length, drawn for each shoot (a rose); a count
       * of its leaf nodes from its base, drawn for each shoot (a vine: "to one or two buds", or "five or six leaves"); or
       * what stands within this straight-line distance of where it leaves its stem (ivy's adult growth kept in bounds).
       */
      keepShare?: [number, number];
      keepNodes?: [number, number];
      withinM?: number;
      /** 'flowered' (the default): only side shoots that have flowered; 'all': every side shoot. */
      which?: 'flowered' | 'all';
      /** Also every free shoot of the year (a whip, a cane that found no place in the framework), by the same rule. */
      freeShoots?: boolean;
      /**
       * 'stub' (the default, a winter cut): what is left of a side shoot is a stub of the plant's own wood, and next
       * season's side shoot from that node breaks from its top. 'shoot' (a summer shortening): what is left is the same
       * shoot, stopped, which may flower and grow on as before.
       */
      remains?: 'stub' | 'shoot';
      /**
       * A flower or fruit at the end of a shoot stays on the plant when the shoot is shortened, and is carried to the
       * cut end. For a plant whose model puts at the end of the shoot what on the plant stands part-way along it, within
       * what the gardener keeps: a vine's bunch, at the third to sixth node from the base. Left out: what stood at the
       * end goes with the end.
       */
      keepEndFlower?: boolean;
      renewCanes?: { keep: number; stubM: number };
    }
  /** Every free shoot of the year that holds nothing and whose tip stands further than `freeBeyondM` from where it left its support, cut off there. */
  | { type: 'trim_to_bounds'; plantId: string; freeBeyondM: number }
  | { type: Exclude<GardenerEventType, 'train_leader' | 'spur_prune' | 'hard_prune' | 'monitor' | 'plant' | 'shorten_side_shoots' | 'trim_to_bounds' | 'bind' | 'loosen_tie' | 'cut_at'>; plantId: string; note?: string };

export type GardenerEvent = GardenerAction & {
  id: string;
  /** ISO date. */
  date: string;
  /** Who did it, and why: free text carried into the log. */
  author?: string;
  reason?: string;
};

export interface Scenario {
  name: string;
  /** ISO date of day 0. */
  start: string;
  seed: number;
  /**
   * Which way the light comes from, for the shoots that turn towards it. Left out, the light model is asked, and
   * where it cannot say, the open sky of the site is taken (`light-from.ts`).
   */
  lightFrom?: LightFrom;
  bower: Bower;
  taxa: ReadonlyMap<string, { profile: TaxonProfile; model: GrowthModel }>;
  plantings: readonly Planting[];
  events: readonly GardenerEvent[];
  /** Where people stand and look: the design report measures coverage from each. */
  viewpoints?: readonly Viewpoint[];
  /**
   * Where the Bower stands. Left out, the Bower's own site is used, and failing
   * that southern England is assumed (`DEFAULT_SITE`) and the report says so.
   */
  site?: Site;
  /**
   * False: light is still worked out and reported, but changes nothing in the
   * run. For asking what light did, by running a scenario both ways.
   */
  lightResponse?: boolean;
  /**
   * The state from which a join conducts, for a sensitivity run that moves it a state earlier or later. Left out:
   * `JOIN_CONDUCTS_FROM` (join-model.ts), merged wood.
   */
  joinConductsFrom?: JoinStateAhead;
  /**
   * For a join sensitivity run only (`npm run sensitivity -- joins`): every join's seasons at one end of its method's
   * range, or every join made to take or to part, in place of its draws. Left out in every ordinary run.
   */
  joinSetting?: JoinSetting;
}

// ---------------------------------------------------------------------------
// Records
// ---------------------------------------------------------------------------
export interface EventRecord {
  eventId: string;
  day: number;
  date: string;
  type: GardenerEventType;
  plantId: string;
  author: string | null;
  reason: string | null;
  /** What the action did, in a sentence. */
  outcome: string;
  effects: {
    axesCut: number;
    axesRemoved: number;
    stemRemovedM: number;
    floralBudsRemoved: number;
    leafSitesRemoved: number;
  };
  /** False where the action is recorded but the model does not yet act on it. */
  modelled: boolean;
}

/**
 * `assumed`: the model had to pick something a profile leaves unknown, in order to draw the plant at all.
 * `not_modelled`: the plant's flowers are left out, because which of its wood flowers is not known.
 * `part_not_modelled`: some other part (fruit, tendrils, coiled leaf stalks, clinging rootlets, prickles) is left
 * out, because the growth model leaves its numbers unknown. Kept apart from `not_modelled` because readers of
 * that kind take it to mean that the plant has no flowers in the run.
 * `side_shoots_broke`, `shed`: flowering side shoots started from established stems, or had lived out their time.
 * `side_shoots_grew_on`: side shoots of earlier years set off again, for a taxon whose model says they do.
 * `generic_shoot`: the plant's unsupported shoots are drawn with the generic shoot of a woody climber for the numbers
 * its growth model does not give. Said once for each plant. Kept apart from `assumed`, which is about the plant's own
 * record (which way it twines), not about the mechanics of every shoot.
 * `attached`: a shoot in the air came within reach of a support it can grasp, and took hold.
 * `not_yet_bound`: a gardener came to make a planned bind and the stems did not both reach the place yet.
 */
export type DecisionKind = 'route_chosen' | 'no_route' | 'attached' | 'tied' | 'lateral_broke' | 'side_shoots_broke' | 'side_shoots_grew_on' | 'shed' | 'regrew' | 'stopped' | 'floral_initiated' | 'flowered' | 'bud_lost' | 'not_modelled' | 'part_not_modelled' | 'assumed' | 'generic_shoot' | 'died' | 'replanted' | 'not_yet_bound';

/** Why the plant did what it did: the trace asked for by PROJECT_CONTEXT.md section 7.6. */
export interface Decision {
  day: number;
  plantId: string;
  axisId: string | null;
  kind: DecisionKind;
  text: string;
}

export interface YearSummary {
  year: number;
  plantId: string;
  /** Alive leader and lateral length at the year's end. */
  frameworkM: number;
  whipM: number;
  spurs: number;
  /** Flowering side shoots alive at the year's end. */
  sideShoots: number;
  /** Flower buds initiated this year (to open next year). */
  floralBudsInitiated: number;
  /** Flowers that opened this year. */
  flowersOpened: number;
  /** Fruits, or clusters of them, that set this year. */
  fruitsSet: number;
  floralBudsLostToPruning: number;
  /** Stretches of route this plant holds by itself, and those a gardener tied. */
  runsSelf: number;
  runsTied: number;
  /** Of `runsSelf`, those a shoot of the year took hold of from the air: they are not framework. */
  runsFromAir: number;
  /** Share of all route length in the Bower that carries this plant. */
  routeShare: number;
  /** Highest point of the permanent stems; shoots of the year standing above them are not counted. */
  highestM: number;
}

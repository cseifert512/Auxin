/**
 * The render-data contract: everything a viewer needs to show a simulated
 * Bower at any day of a run, and nothing it would have to guess.
 *
 * The idea is the prototype's, generalised. Each element carries the day it
 * appeared and the day it went, so a viewer can scrub time freely by
 * comparing those days with its clock. What differs from the prototype is
 * where the days come from: there they were computed in one pass from fixed
 * rules; here they are the record of a stepped simulation in which gardener
 * events changed the plant. A viewer must not add phenology of its own. Leaf
 * and flower timing is in `seasons` and in each flower's own days.
 *
 * Plain JSON: numbers, strings and arrays only, so it can be written to a
 * file, sent to a worker or loaded by another tool.
 *
 * Frame: right-handed, metres, x east, y north, z up.
 * three.js (x, y, z) = (x, z, -y).
 * Time: whole days since `start`.
 */
import type { AppendageKind, EvidenceStatus, JoinBark, JoinHeldBy, JoinMethod, JoinState, LeafHabit } from '../vocab.ts';

/**
 * 2: adds fruit, appendages (tendrils, coiled leaf stalks, clinging rootlets, prickles), and the optional
 *    `form` of a leaf, flower or fruit for taxa that have more than one. A reader of contract 1 data may
 *    treat the two new lists as empty.
 *    Still 2, and nothing changes in the data of a taxon that does not use them: a season entry may carry
 *    `autumnColourBefore`, `leafFallBefore` and `leafFlushAfter` where a taxon's leaf dates run through the new
 *    year; `evergreen` is said leaf by leaf, so that a plant which keeps part of its foliage has both kinds; and
 *    one place may bear several flowers in a season, one after another. A reader that asks `presence.ts` needs
 *    no change for any of them.
 *    Still 2: a run in which a gardener bound stems together carries `joins` (docs/LIVING_STRUCTURE_JOINS.md, step 2).
 *    A run with no join has no `joins` key at all, and its data is as it was.
 */
export const RENDER_CONTRACT = 2;

export type Triple = [number, number, number];

export interface RenderPlant {
  id: string;
  taxonId: string;
  /** Botanical label for captions. */
  label: string;
  stationId: string;
  plantedDay: number;
  leafHabit: LeafHabit | null;
  /** Short description of the flowers, for choosing or tinting an asset. */
  flowerDisplay: string;
}

/**
 * One stem, base to tip. Arrays are parallel, one entry per point; `contact`
 * and `away` hold three numbers per point.
 *
 * A supported stem is stored where it TOUCHES its support. Its centre at
 * any time is  contact + away * radius(t)  so it thickens outwards from the
 * timber or cable and never into it. Where `away` is zero the stem is
 * unsupported and `contact` is its centre line.
 */
export interface RenderStem {
  id: string;
  plantId: string;
  parentId: string | null;
  /**
   * leader and lateral are permanent framework; whip is a long shoot of the
   * year; spur is short flowering wood; side_shoot is a short free-standing
   * shoot thrown by an established stem, in leaf and often ending in a flower.
   */
  role: 'leader' | 'lateral' | 'whip' | 'spur' | 'side_shoot';
  order: number;
  contact: number[];
  away: number[];
  /** Day each point was laid down. */
  bornDay: number[];
  /** Day each point was cut away, or -1 if it is still on the plant at the end of the run. */
  removedDay: number[];
  /** Radius of each point at the end of the run, in millimetres. */
  radiusMm: number[];
  /**
   * Set where a cut went through the stem below this one (its `parentId`, which it grew on from) and this part lived on
   * through a join that conducts: the day of the cut. Before it, the stem runs on from its parent's last point, as one
   * piece of wood (draw no collar and no shut end there); from it, its base is a cut face, as the parent's cut end is.
   */
  baseCutDay?: number;
}

export interface RenderLeaf {
  plantId: string;
  stemId: string;
  position: Triple;
  /** Unit direction the leaf stalk leaves the stem. */
  direction: Triple;
  lengthM: number;
  /** First and last calendar years in leaf; `lastYear` null means every year until removed. */
  firstYear: number;
  lastYear: number | null;
  /**
   * False: in leaf only between that year's leaf flush and leaf fall (see `seasons`).
   * True: kept through winter, from the flush of its first year to the end of its last.
   *
   * This is said of the leaf, not of the plant. A plant that keeps part of its foliage (a semi-evergreen one, or
   * an evergreen one that thins where it stands exposed) has leaves of both kinds. On a plant that is not
   * evergreen, a leaf that is kept has the spring after its last season as its last year, and `removedDay` is
   * the day of that spring's flush on which it was shed.
   */
  evergreen: boolean;
  bornDay: number;
  /** -1 if never removed. */
  removedDay: number;
  /**
   * Which of the taxon's leaf forms this is, where it has more than one: ivy's
   * lobed climbing leaf and the unlobed leaf of its flowering shoots, for
   * example. The names are the taxon's own, listed in its growth model.
   * Absent: its ordinary leaf.
   */
  form?: string;
  /** Index of the point of its stem (`stemId`) that it stands on, so that it can be seated on the stem's surface as the stem thickens. */
  stemPoint?: number;
}

/** One inflorescence that actually opened: a flower bud that formed, survived and developed. */
export interface RenderFlower {
  plantId: string;
  stemId: string;
  /** Where it is attached. */
  position: Triple;
  lengthM: number;
  /** The year its flowering season began in: a display that runs through the new year keeps the year it started. */
  year: number;
  /** Day the bud began to lengthen, the day it opened, and the day its petals had fallen (-1 if not yet). */
  developDay: number;
  openDay: number;
  spentDay: number;
  /**
   * Unit direction of its axis from the attachment: the way its stalk runs,
   * which for a single flower is the way it faces. Absent: it hangs plumb, as
   * a wisteria raceme does. A flower that faces out from its node or stands
   * above its shoot says so here. A viewer turns the model's axis on to this
   * and its upper side as far towards the sky as that allows.
   *
   * `lengthM` is the taxon's own measure of its inflorescence, the one its
   * growth model gives as `organs.racemeLengthM`: the length of a raceme, the
   * width of a single flower or of a flat head. Each taxon's look must author
   * its model to that measure.
   */
  direction?: Triple;
  /** Which of the taxon's flower forms this is, where it has more than one. Absent: its ordinary one. */
  form?: string;
  /** Index of the point of its stem that it stands on; absent for one at the tip of a spur. */
  stemPoint?: number;
}

/**
 * One fruit, or one cluster of them where they are borne together: a pod, a
 * hip, a bunch of berries, a head of feathered seeds. It follows a flower
 * that was pollinated and set; most flowers of most climbers do not.
 */
export interface RenderFruit {
  plantId: string;
  stemId: string;
  /** Where it is attached. */
  position: Triple;
  /** Length of the fruit or cluster when full grown. */
  lengthM: number;
  year: number;
  /** It swells from the first day to the second, and ripens (colours, dries) from the third to the fourth. */
  swell: [number, number];
  ripen: [number, number];
  /** Day it fell, was eaten or was cut away with its stem; -1 if still on the plant at the end of the run. */
  removedDay: number;
  /** Unit direction of its axis from the attachment, as for a flower. Absent: it hangs plumb. */
  direction?: Triple;
  /** Which of the taxon's fruit forms this is, where it has more than one. Absent: its ordinary one. */
  form?: string;
  /** Index of the point of its stem that it stands on. */
  stemPoint?: number;
}

/**
 * A small part the plant holds on or defends itself with: a tendril, a coiled
 * leaf stalk, a patch of clinging rootlets, a prickle. The engine places them
 * where the plant's way of holding on puts them; a viewer draws them and adds
 * none of its own.
 */
export interface RenderAppendage {
  plantId: string;
  stemId: string;
  kind: AppendageKind;
  /** Where it leaves the stem. */
  position: Triple;
  /**
   * Unit direction it reaches in: towards what it holds, or outwards for a
   * prickle. For `aerial_roots` this points from the stem into the surface
   * it clings to: the patch lies on that surface, spreading to either side of
   * the stem, and a viewer draws it there and not along this direction.
   */
  direction: Triple;
  /** Length of one tendril, leaf stalk, rootlet or prickle. */
  lengthM: number;
  /** True where it has hold of the structure; false where it found nothing, or holds nothing by nature. */
  holding: boolean;
  /** Where it has hold: the thickness of the member or cable it holds, in millimetres, so that a coil can be drawn to fit. */
  heldDiameterMm?: number;
  /** Index of the point of its stem that it stands on. */
  stemPoint?: number;
  bornDay: number;
  /** Day it went with its stem, or withered; -1 if never. */
  removedDay: number;
}

/**
 * The dates one plant kept in one calendar year, as day indices. A viewer drives leaf display from these, by
 * asking `presence.ts` and handing it the entry for the calendar year the day falls in.
 *
 * A taxon's leaf dates may run through the new year. The days are then still in order, first before second,
 * and one of them lies outside the year of the entry; the three optional fields carry into this year's entry
 * what a reader would otherwise have to fetch from the year before or after. They are absent for a taxon whose
 * dates stay inside the year.
 */
export interface RenderSeason {
  plantId: string;
  year: number;
  budburstDay: number;
  growthEndDay: number;
  /** Leaves expand from the first day to the second. The first day is in the year before where the flush runs through the new year. */
  leafFlush: [number, number];
  /** The second day is in the year after where the colouring runs through the new year. */
  autumnColour: [number, number];
  /**
   * Leaves drop from the first day to the second; none remain after it on a deciduous plant.
   * The second day is in the year after where the fall runs through the new year.
   */
  leafFall: [number, number];
  /**
   * Where the fall runs through the new year: the colouring and the fall of the year before, by which that
   * year's leaves go on dropping in this one.
   */
  autumnColourBefore?: [number, number];
  leafFallBefore?: [number, number];
  /** Where the flush runs through the new year: next year's flush, which begins in this one. */
  leafFlushAfter?: [number, number];
}

/** One end of a join: the point of a stem it stands on. */
export interface RenderJoinEnd {
  plantId: string;
  /** The stem (`RenderStem.id`). */
  stemId: string;
  /**
   * Index of the point of that stem the join stands on. Its centre on a day is the stem's, as for any point. Where a
   * cut took the point, its `removedDay` is the day the join parted.
   */
  stemPoint: number;
}

/**
 * Two stems a gardener bound together so that they may grow into one piece of wood. From merged wood (provisional) it
 * conducts (docs/LIVING_STRUCTURE_JOINS.md, step 3): a cut below it then leaves what is above alive, drawn as a stem of
 * its own with `baseCutDay`, and an end of the join may stand on that stem.
 *
 * What to draw, by the day `t` of the viewer's clock, from `states`, each state lasting until the next begins:
 *   held         the stems pressed together where they cross or lie side by side, and the tie (or screw) holding them
 *   grown_over   the bark closed over the join: the two stems' surfaces running into one another there
 *   merged_wood  as grown over from outside; the wood within runs together, which only a cut section shows
 *   shared_ring  as grown over from outside; a year's ring runs round both stems, which only a cut section shows
 *   parted       the join came apart, or a stem at it was cut away or died: a split, the two stems apart again
 * The tie is drawn from `tie.onDay` until `tie.offDay`, round the stems at the join (and the member behind them, where
 * they lie on one), its loop the size in force on the day (`tie.holds`: the diameter of stem it holds without pressing,
 * not the width of the band). Where the stems are thicker than that it is cutting in, and the design report warns of it.
 */
export interface RenderJoin {
  /** The bind it was made by, as the planting plan names it. */
  id: string;
  /** Between the two stems' centre lines where they were bound, on the day it was made. */
  position: Triple;
  ends: [RenderJoinEnd, RenderJoinEnd];
  /** The day it was made. */
  day: number;
  /** How, in the plant library's three words. */
  how: JoinMethod;
  heldBy: JoinHeldBy;
  bark: JoinBark;
  /**
   * Each state and the day it begins, in order, as far as the run goes: `held` first, from `day`. A state whose day is
   * after `lastDay` is not listed. `parted` is last where the join parts; after it the join is gone.
   */
  states: { state: JoinState; day: number }[];
  /** Why it parted, where it did: it did not take, or a cut (or the death of a plant) took a stem at it. */
  partedBy?: 'did_not_take' | 'cut';
  /**
   * For a tied join: when the tie went on and came off (-1: still on at the end of the run), and from each day the
   * diameter of stem it holds without pressing, mm (the size of its loop, not the band's width).
   */
  tie: { onDay: number; offDay: number; holds: { day: number; holdsMm: number }[] } | null;
  /** Every day in `states` rests on provisional figures for the method, not on observation: say so wherever it is shown. */
  timings: 'provisional';
}

export interface RenderEvent {
  day: number;
  date: string;
  plantId: string;
  type: string;
  outcome: string;
}

export interface RenderData {
  contract: typeof RENDER_CONTRACT;
  scenario: string;
  /** ISO date of day 0. */
  start: string;
  /** The last simulated day. */
  lastDay: number;
  frame: 'right-handed, metres, x east, y north, z up';
  plants: RenderPlant[];
  stems: RenderStem[];
  leaves: RenderLeaf[];
  flowers: RenderFlower[];
  fruits: RenderFruit[];
  appendages: RenderAppendage[];
  /** Joins between stems, where a gardener bound any. Absent from a run with none. */
  joins?: RenderJoin[];
  seasons: RenderSeason[];
  /** The gardener's log, for a timeline. */
  events: RenderEvent[];
  /**
   * How to draw stem thickness between a point's birth and the end of the
   * run. The engine fixes thickness at each year's end; in between, a viewer
   * interpolates:  radius(t) = tip + (final - tip) * ((t - born) / (lastDay - born)) ^ exponent
   */
  thickening: { tipRadiusMm: number; exponent: number };
  /** Must be shown wherever the render is shown. */
  statement: string;
  /** How many of the numbers behind this run have each evidence status. */
  assumptions: Record<EvidenceStatus, number>;
}

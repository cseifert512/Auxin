/**
 * What is on the plant on a given day, read from render data.
 *
 * Every consumer of render data (a viewer, the coverage report, a test) has to
 * answer the same questions: is this leaf out, how far open, has it turned,
 * has it dropped; is this flower in bud, open or over. The answers belong in
 * one place so that a picture and a number computed from the same run agree.
 * Nothing here knows any dates of its own: they all come from the data.
 */
import type { JoinState } from '../vocab.ts';
import type { RenderAppendage, RenderData, RenderFlower, RenderFruit, RenderJoin, RenderLeaf, RenderSeason, RenderStem } from './contract.ts';

const clamp01 = (x: number) => Math.min(1, Math.max(0, x));

/** A repeatable number in [0, 1) for a position, so that leaves do not all turn or drop on the same day. */
export function jitter(x: number, y: number, z: number): number {
  const s = Math.sin(x * 127.1 + y * 311.7 + z * 74.7) * 43758.5453;
  return s - Math.floor(s);
}

export interface LeafState {
  present: boolean;
  /** 0 just breaking, 1 fully open. */
  expansion: number;
  /** 0 green, 1 fully in autumn colour. Always 0 for an evergreen leaf. */
  autumn: number;
}
const ABSENT: LeafState = { present: false, expansion: 0, autumn: 0 };

/**
 * `season` is the entry for this leaf's plant in the calendar year that `day` falls in.
 *
 * A leaf that is kept through winter (`evergreen`) is there from its first
 * opening until it is removed or its last year ends. That covers the leaves a
 * semi-evergreen plant keeps: the data gives each of those the following
 * spring as its last year and the day it was shed as the day it was removed.
 *
 * A taxon whose leaf fall runs through the new year has last year's leaves
 * still dropping in January, and one whose flush does has next year's leaves
 * opening in December: the season entry carries what is needed for both.
 */
export function leafState(leaf: RenderLeaf, season: RenderSeason | undefined, day: number): LeafState {
  if (!season || day < leaf.bornDay || (leaf.removedDay >= 0 && day >= leaf.removedDay)) return ABSENT;
  // last year's leaf fall, still going on: a leaf that was out last year hangs on until its own day in it
  if (season.leafFallBefore && !leaf.evergreen && leaf.firstYear < season.year && (leaf.lastYear === null || leaf.lastYear >= season.year - 1)) {
    const [fall0, fall1] = season.leafFallBefore;
    const own = jitter(leaf.position[0], leaf.position[1], leaf.position[2]);
    if (day <= fall0 + own * (fall1 - fall0)) {
      const [turn0, turn1] = season.autumnColourBefore ?? [fall0, fall0];
      return { present: true, expansion: 1, autumn: clamp01((day - turn0 - own * 10) / Math.max(1, turn1 - turn0)) };
    }
  }
  if (season.year < leaf.firstYear || (leaf.lastYear !== null && season.year > leaf.lastYear)) return ABSENT;
  const [flush0, flush1] = season.leafFlush;
  const j = jitter(leaf.position[0], leaf.position[1], leaf.position[2]);
  // a leaf on wood that was already there opens with the flush; one on new growth opens as that growth is made
  const opensFrom = Math.max(flush0, leaf.bornDay);
  const opensOver = leaf.bornDay > flush0 ? 21 : Math.max(1, flush1 - flush0);

  if (leaf.evergreen) {
    // kept through winter: only its first spring is an opening
    if (season.year === leaf.firstYear) {
      if (day < opensFrom) return ABSENT;
      return { present: true, expansion: clamp01((day - opensFrom) / opensOver), autumn: 0 };
    }
    return { present: true, expansion: 1, autumn: 0 };
  }

  if (day < opensFrom) return ABSENT;
  const [fall0, fall1] = season.leafFall;
  // leaves drop one by one across the fall, none remaining after it
  if (day > fall0 + j * (fall1 - fall0)) {
    // unless next year's flush has begun already, at a place that comes into leaf again next year
    const next = season.leafFlushAfter;
    if (next && day >= next[0] && (leaf.lastYear === null || leaf.lastYear > season.year)) return { present: true, expansion: clamp01((day - next[0]) / Math.max(1, next[1] - next[0])), autumn: 0 };
    return ABSENT;
  }
  const [turn0, turn1] = season.autumnColour;
  return { present: true, expansion: clamp01((day - opensFrom) / opensOver), autumn: clamp01((day - turn0 - j * 10) / Math.max(1, turn1 - turn0)) };
}

export interface FlowerState {
  /** in_bud: lengthening before it opens. open: in flower. over: petals fallen or not yet begun. */
  phase: 'absent' | 'in_bud' | 'open';
  /** 0 to 1 through the current phase. */
  progress: number;
}

export function flowerState(flower: RenderFlower, day: number): FlowerState {
  if (day < flower.developDay || (flower.spentDay >= 0 && day >= flower.spentDay)) return { phase: 'absent', progress: 0 };
  if (day < flower.openDay) return { phase: 'in_bud', progress: clamp01((day - flower.developDay) / Math.max(1, flower.openDay - flower.developDay)) };
  return { phase: 'open', progress: flower.spentDay >= 0 ? clamp01((day - flower.openDay) / Math.max(1, flower.spentDay - flower.openDay)) : 0 };
}

export interface FruitState {
  /**
   * swelling: growing to its full size. full: full grown and still unripe.
   * ripening: colouring or drying. ripe: ripe, and still on the plant.
   * absent: not yet set, or fallen, eaten or cut away.
   */
  phase: 'absent' | 'swelling' | 'full' | 'ripening' | 'ripe';
  /** Size as a share of full grown, 0 to 1. */
  size: number;
  /** 0 unripe, 1 fully ripe. */
  ripeness: number;
}

/** A fruit's days are its own: nothing here looks at the calendar. */
export function fruitState(fruit: RenderFruit, day: number): FruitState {
  if (day < fruit.swell[0] || (fruit.removedDay >= 0 && day >= fruit.removedDay)) return { phase: 'absent', size: 0, ripeness: 0 };
  const size = clamp01((day - fruit.swell[0]) / Math.max(1, fruit.swell[1] - fruit.swell[0]));
  const ripeness = clamp01((day - fruit.ripen[0]) / Math.max(1, fruit.ripen[1] - fruit.ripen[0]));
  // the days come in order, but a reader must not depend on it: ripeness outranks size
  const phase = ripeness >= 1 ? 'ripe' : day >= fruit.ripen[0] ? 'ripening' : size >= 1 ? 'full' : 'swelling';
  return { phase, size, ripeness };
}

/** Whether a tendril, coiled leaf stalk, patch of rootlets or prickle is on the plant on `day`. */
export function appendagePresent(appendage: RenderAppendage, day: number): boolean {
  return appendage.bornDay <= day && (appendage.removedDay < 0 || day < appendage.removedDay);
}

/** Whether point `i` of a stem is on the plant on `day`. */
export function stemPointAlive(stem: RenderStem, i: number, day: number): boolean {
  return stem.bornDay[i]! <= day && (stem.removedDay[i]! < 0 || day < stem.removedDay[i]!);
}

/** Radius of point `i` of a stem on `day`, in metres, by the interpolation the contract describes. */
export function stemRadiusM(data: RenderData, stem: RenderStem, i: number, day: number): number {
  const born = stem.bornDay[i]!;
  const tip = data.thickening.tipRadiusMm;
  const age = clamp01((day - born) / Math.max(1, data.lastDay - born));
  return (tip + Math.max(0, stem.radiusMm[i]! - tip) * Math.pow(age, data.thickening.exponent)) / 1000;
}

/** The seasons of one calendar year, by plant. */
export function seasonsOf(data: RenderData, year: number): Map<string, RenderSeason> {
  return new Map(data.seasons.filter((s) => s.year === year).map((s) => [s.plantId, s]));
}

/** A join as it stands on a day: its state, when that began and when the next listed state begins, and the tie. */
export interface JoinOnDay {
  /** Null before the join was made. After `parted`, the join is gone. */
  state: JoinState | null;
  /** The day the state began (-1 before the join was made). */
  since: number;
  /** The day the next listed state begins; -1 where none is listed (the last state, or the run ends first). */
  next: number;
  /** The tie's width on the day, mm; null where none is on: not yet on, taken off, or the join is screwed. */
  tieHoldsMm: number | null;
}

/** What the render contract says of a join on `day` (`RenderJoin`): each state lasts until the next begins. */
export function joinOn(join: RenderJoin, day: number): JoinOnDay {
  let at = -1;
  for (let k = 0; k < join.states.length; k++) if (join.states[k]!.day <= day) at = k;
  const state = at < 0 ? null : join.states[at]!.state;
  const since = at < 0 ? -1 : join.states[at]!.day;
  const next = at + 1 < join.states.length ? join.states[at + 1]!.day : -1;
  let tieHoldsMm: number | null = null;
  const tie = join.tie;
  if (tie && day >= tie.onDay && (tie.offDay < 0 || day < tie.offDay)) for (const w of tie.holds) if (w.day <= day) tieHoldsMm = w.holdsMm;
  return { state, since, next, tieHoldsMm };
}

// The one place where time enters the plant renderer.
//
// The prototype drove everything from a clock in "growing seasons", with the
// dates of leaf flush, flowering and leaf fall written into its shaders. Here
// the dates are the engine's. The render-data contract
// (packages/core/src/render/contract.ts) gives every element the day it
// appeared and the day it went, and the core's presence module
// (packages/core/src/render/presence.ts) answers "what is on the plant on
// this day" for every consumer, so that a picture and a number computed from
// the same run agree. This module asks it, and turns the answers into what the
// shaders and instance pools consume:
//
//   stems    a few uniforms and lines of GLSL: is this point there yet, and
//            how thick is it (the contract's interpolation rule)
//   organs   explicit states between 0 and 1 (how far a leaf has unfolded,
//            how far a raceme has opened, how ripe a fruit is), computed here
//            on the CPU
//   ages     how old a point of a stem or a tendril is, in days, for the looks
//            that change with age (a shoot turning woody, a tendril browning)
//   joins    where a gardener bound two stems together: whether the tie is on
//            and how wide, how far the bark has closed over, whether it parted
//
// Nothing else in the viewer knows what a day is. If the contract changes,
// this is the file that changes with it. It adds no dates of its own.
import {
  Calendar,
  type Sourced,
  type RenderAppendage,
  type RenderData,
  type RenderFlower,
  type RenderFruit,
  type RenderJoin,
  type RenderLeaf,
  type RenderSeason,
  type RenderStem,
  appendagePresent,
  flowerState,
  fruitState,
  joinOn,
  leafState,
  provisional,
  seasonsOf,
  stemPointAlive,
  stemRadiusM,
} from '@horti/core';

/** Stands in for "never removed" in vertex attributes, where the contract uses -1. */
export const NEVER = 1e9;
export const removalDay = (removedDay: number): number => (removedDay < 0 ? NEVER : removedDay);

const clamp01 = (x: number): number => Math.min(1, Math.max(0, x));
const smooth = (x: number): number => {
  const t = clamp01(x);
  return t * t * (3 - 2 * t);
};

// ---------------------------------------------------------------------------
// Stems: evaluated on the GPU so the day can be scrubbed without rebuilding.
// ---------------------------------------------------------------------------

/** Uniforms every clock-driven shader shares. */
export const clock = {
  /** The day being shown; may be fractional while a time-lapse plays. */
  uDay: { value: 0 },
  /** The last simulated day: stems reach their recorded radius then. */
  uLastDay: { value: 1 },
  /** Radius of a stem point on the day it is laid down, in metres. */
  uTipRadius: { value: 0.002 },
  uThickenExponent: { value: 1 },
};

/**
 * Per stem point the shader has: the day it was born, the day it was removed
 * (NEVER if still there), and its radius at the end of the run in metres.
 *
 * stemPresent and stemRadius are the GPU twins of stemPointAlive and
 * stemRadiusM in the core's presence module, which follow the contract:
 *   radius(t) = tip + (final - tip) * ((t - born) / (lastDay - born)) ^ exponent
 * One thing is added for the picture: the first day of a point's life is
 * eased in, so that a stem lengthens smoothly between whole days instead of
 * jumping a ring at a time.
 */
export const CLOCK_GLSL = /* glsl */ `
uniform float uDay;
uniform float uLastDay;
uniform float uTipRadius;
uniform float uThickenExponent;

float stemPresent( float born, float removed ) {
  return step( born, uDay ) * step( uDay, removed - 0.001 );
}

float stemRadius( float born, float finalRadius ) {
  float age = clamp( ( uDay - born ) / max( uLastDay - born, 1.0 ), 0.0, 1.0 );
  float r = uTipRadius + max( finalRadius - uTipRadius, 0.0 ) * pow( age, uThickenExponent );
  return r * clamp( uDay - born, 0.0, 1.0 );
}
`;

// ---------------------------------------------------------------------------
// Organs: explicit states for the shaders.
// ---------------------------------------------------------------------------

export interface LeafDraw {
  visible: boolean;
  /** 0 folded in the bud, 1 fully expanded. */
  expansion: number;
  /** 0 summer green, 1 full autumn colour. */
  colour: number;
}

export interface FlowerDraw {
  visible: boolean;
  /** True once the core says it is open; false while it is a bud still lengthening. */
  open: boolean;
  /** 0 a bud that has just begun to lengthen, 1 full length. */
  elongation: number;
  /** Share of the flowers that have opened, counted from the base. */
  bloom: number;
  /** Share of the flowers whose petals have dropped, counted from the base. */
  shed: number;
}

export interface FruitDraw {
  visible: boolean;
  /** 0 just set, 1 full size. */
  size: number;
  /** 0 green, 1 ripe. */
  ripeness: number;
}

export interface AppendageDraw {
  visible: boolean;
  /** Days since it formed. */
  ageDays: number;
}

export interface JoinDraw {
  /** The join has been made and has not parted. */
  held: boolean;
  /** The diameter of stem the tie holds without pressing on the day (the size of its loop, not the band's width), m; null where no tie is on. */
  tieHoldsM: number | null;
  /** A screw holds it: drawn from the day it is made until it parts. */
  screw: boolean;
  /**
   * How far the bark has closed over the crease between the two stems: 0 before `grown_over`, rising to
   * `JOIN_BARK_CLOSING.atMergedWood` by `merged_wood` and to 1 by `shared_ring`; 0 again once it has parted.
   */
  closed: number;
  /** It parted on or before the day: the two stems are drawn apart. */
  parted: boolean;
}

const NO_JOIN: JoinDraw = { held: false, tieHoldsM: null, screw: false, closed: 0, parted: false };

/**
 * How the bark closing over a join is paced between the days of its states. The core gives the day each state
 * begins (contract: RenderJoin.states) and nothing about the shape of the wood in between; these two are the
 * drawing's, so that the swelling grows rather than jumps.
 */
export const JOIN_BARK_CLOSING: { atMergedWood: Sourced<number>; unlistedDays: Sourced<number> } = {
  atMergedWood: provisional(
    0.6,
    'How far the bark has closed over the crease between two joined stems by the day their wood merges, as a share of how far it has closed by their first shared ring. Chosen so the closing is mostly done by merged wood, which the one section read (Mylo and others 2023, white willow, sample 18) shows before the shared ring; it gives no shape. A drawing assumption.',
    { range: [0.4, 0.8] },
  ),
  unlistedDays: provisional(
    365,
    'Days over which the closing is drawn to grow when the run ends before the next state begins, so that it is not held still: one growing season, the step the provisional timings move in (packages/core/src/sim/join-model.ts). A drawing assumption.',
    { unit: 'day' },
  ),
};

const HIDDEN_LEAF: LeafDraw = { visible: false, expansion: 0, colour: 0 };
const HIDDEN_FLOWER: FlowerDraw = { visible: false, open: false, elongation: 0, bloom: 0, shed: 0 };
const HIDDEN_FRUIT: FruitDraw = { visible: false, size: 0, ripeness: 0 };
const HIDDEN_APPENDAGE: AppendageDraw = { visible: false, ageDays: 0 };

/**
 * How far through a range of ages something is, 0 before it and 1 after,
 * eased at both ends. A look states such ranges (a shoot turns woody between
 * 110 and 440 days old); the age it is applied to comes from the data's days,
 * through this module.
 */
export function agedShare(ageDays: number, over: readonly [number, number]): number {
  const t = clamp01((ageDays - over[0]) / (over[1] - over[0]));
  return t * t * (3 - 2 * t);
}

/**
 * The core says an inflorescence is open and how far through its time in
 * flower it is. Drawing one needs a little more: which of its sixty flowers
 * are open. That is filled in here, as a picture of the core's progress
 * figure and nothing more: opening runs up the raceme during the first share
 * of its time in flower, and petal fall runs up it from the second share on,
 * ending on the day the core calls it spent.
 */
const WITHIN_FLOWERING = { bloomBy: 0.35, shedFrom: 0.55 } as const;

/** Reads a RenderData through time. */
export class RenderTimeline {
  readonly data: RenderData;
  readonly calendar: Calendar;
  /** The first day on which there is anything to see. */
  readonly firstDay: number;
  readonly lastDay: number;
  private readonly seasonsByYear = new Map<number, Map<string, RenderSeason>>();
  private yearCache: { day: number; year: number } | null = null;

  constructor(data: RenderData) {
    this.data = data;
    this.calendar = new Calendar(data.start);
    this.lastDay = data.lastDay;
    this.firstDay = data.plants.reduce((d, p) => Math.min(d, p.plantedDay), data.lastDay);
  }

  /** Point the shared clock at a day of this run. */
  apply(day: number): void {
    clock.uDay.value = day;
    clock.uLastDay.value = Math.max(1, this.lastDay);
    clock.uTipRadius.value = this.data.thickening.tipRadiusMm / 1000;
    clock.uThickenExponent.value = this.data.thickening.exponent;
  }

  yearOf(day: number): number {
    const whole = Math.floor(day);
    if (this.yearCache?.day !== whole) this.yearCache = { day: whole, year: this.calendar.dateOf(whole).year };
    return this.yearCache.year;
  }

  /**
   * Whole years from the day the first plant went in to `day`, as a structure's phases count them: year n is reached on
   * the planting day n years on, after n growing seasons. 0 before the first anniversary, and before planting.
   */
  yearsSincePlanting(day: number): number {
    if (!this.data.plants.length) return 0;
    const p = this.calendar.dateOf(Math.min(...this.data.plants.map((x) => x.plantedDay)));
    const d = this.calendar.dateOf(Math.floor(day));
    const before = d.month < p.month || (d.month === p.month && d.dayOfMonth < p.dayOfMonth);
    return Math.max(0, d.year - p.year - (before ? 1 : 0));
  }

  /** "12 May 2031" */
  dateLabel(day: number): string {
    const d = this.calendar.dateOf(Math.floor(day));
    const month = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][d.month - 1]!;
    return `${d.dayOfMonth} ${month} ${d.year}`;
  }

  /** The dates a plant keeps in the calendar year `day` falls in. */
  season(plantId: string, day: number): RenderSeason | undefined {
    const year = this.yearOf(day);
    let seasons = this.seasonsByYear.get(year);
    if (!seasons) this.seasonsByYear.set(year, (seasons = seasonsOf(this.data, year)));
    return seasons.get(plantId);
  }

  /** Radius of point `i` of a stem on `day`, in metres; nothing before the point exists. */
  stemRadiusM(stem: RenderStem, i: number, day: number): number {
    return stemPointAlive(stem, i, day) ? stemRadiusM(this.data, stem, i, day) : 0;
  }

  leafDraw(leaf: RenderLeaf, day: number): LeafDraw {
    const s = leafState(leaf, this.season(leaf.plantId, day), day);
    return s.present ? { visible: true, expansion: s.expansion, colour: s.autumn } : HIDDEN_LEAF;
  }

  flowerDraw(flower: RenderFlower, day: number): FlowerDraw {
    const s = flowerState(flower, day);
    if (s.phase === 'absent') return HIDDEN_FLOWER;
    if (s.phase === 'in_bud') return { visible: true, open: false, elongation: smooth(s.progress), bloom: 0, shed: 0 };
    // open. A flower the run ended on has no spent day, so the core gives no progress:
    // pace its opening by the time it took to develop instead, and shed nothing.
    const progress = flower.spentDay >= 0 ? s.progress : (day - flower.openDay) / Math.max(1, flower.openDay - flower.developDay);
    const bloom = clamp01(progress / WITHIN_FLOWERING.bloomBy);
    const shed = flower.spentDay >= 0 ? clamp01((progress - WITHIN_FLOWERING.shedFrom) / (1 - WITHIN_FLOWERING.shedFrom)) : 0;
    return { visible: true, open: true, elongation: 1, bloom, shed };
  }

  /** A fruit as the core says it is on `day`: its size as a share of full grown, and how ripe. */
  fruitDraw(fruit: RenderFruit, day: number): FruitDraw {
    const s = fruitState(fruit, day);
    return s.phase === 'absent' ? HIDDEN_FRUIT : { visible: true, size: s.size, ripeness: s.ripeness };
  }

  /** A tendril, coiled stalk, patch of rootlets or prickle: there or not, and how old. */
  appendageDraw(appendage: RenderAppendage, day: number): AppendageDraw {
    return appendagePresent(appendage, day) ? { visible: true, ageDays: day - appendage.bornDay } : HIDDEN_APPENDAGE;
  }

  /** A join between stems as it is drawn on `day`: the tie, the screw, the bark closed over it, a split. */
  joinDraw(join: RenderJoin, day: number): JoinDraw {
    const on = joinOn(join, day);
    if (on.state === null) return NO_JOIN;
    if (on.state === 'parted') return { ...NO_JOIN, parted: true };
    const span = (on.next >= 0 ? on.next : on.since + JOIN_BARK_CLOSING.unlistedDays.value!) - on.since;
    const through = clamp01((day - on.since) / Math.max(1, span));
    const merged = JOIN_BARK_CLOSING.atMergedWood.value!;
    const closed = on.state === 'grown_over' ? merged * through : on.state === 'merged_wood' ? merged + (1 - merged) * through : on.state === 'shared_ring' ? 1 : 0;
    return { held: true, tieHoldsM: on.tieHoldsMm === null ? null : on.tieHoldsMm / 1000, screw: join.heldBy === 'screwed', closed, parted: false };
  }

  /** How long ago point `i` of a stem was laid down, in days. */
  stemAgeDays(stem: RenderStem, i: number, day: number): number {
    return day - stem.bornDay[i]!;
  }

  /** The gardener's log in the order it happened. */
  get events(): readonly RenderData['events'][number][] {
    this.sortedEvents ??= [...this.data.events].sort((a, b) => a.day - b.day);
    return this.sortedEvents;
  }
  private sortedEvents: RenderData['events'][number][] | null = null;

  /** How many entries of the log had been made by the end of `day`. */
  eventsBy(day: number): number {
    const events = this.events;
    let n = 0;
    while (n < events.length && events[n]!.day <= day) n++;
    return n;
  }
}

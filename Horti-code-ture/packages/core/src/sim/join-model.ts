/**
 * How soon a bound join grows over, and how often it takes: the provisional figures the simulator runs a join on.
 * docs/LIVING_STRUCTURE_JOINS.md, "Whether a join takes, and how soon", and its table "The assumptions this rests on"
 * (seasons from bind to each state, per method; share of joins that take, per method).
 *
 * The plant library cannot give these. Its question `haveJoined` (living/join.ts) answers, for every tree: whether it
 * has been seen to join (yes for white willow), how many seasons after the join (unknown for all), and the share that
 * took (unknown for all). So every figure here is a `provisional_design_assumption` with its basis, one row per
 * method in the library's three words, and the report says that every state it gives rests on them. A taxon may
 * override its row later, from its own observations, when there are any: `joinTiming` is where that goes.
 *
 * Seasons are counted in growing seasons after the bind: a join made in the dormant season before a season's growth
 * reaches a state "after one season" at the end of that season's growth (`phenology.growthEndDoy` of the taxon).
 */
import { type Sourced, provisional } from '../provenance.ts';
import { JOIN_BARK, JOIN_HELD_BY, JOIN_METHOD, type JoinBark, type JoinHeldBy, type JoinMethod, type JoinState } from '../vocab.ts';

/** The three states after `held` that a join which takes passes through, in order. */
export const JOIN_STATES_AHEAD = ['grown_over', 'merged_wood', 'shared_ring'] as const satisfies readonly JoinState[];
export type JoinStateAhead = (typeof JOIN_STATES_AHEAD)[number];

export interface JoinWay {
  how: JoinMethod;
  heldBy: JoinHeldBy;
  bark: JoinBark;
}

export interface JoinTiming {
  /** Share of joins made this way that take. One that does not take parts when it would have grown over. */
  shareTaken: Sourced<number>;
  /** Growing seasons after the bind to the start of each state, a low and a high, drawn for each join from its place. */
  seasonsTo: Record<JoinStateAhead, Sourced<[number, number]>>;
}

/** The key of a row: `crossed.tied.left`. */
export const joinWayKey = (w: JoinWay): string => `${w.how}.${w.heldBy}.${w.bark}`;

const MYLO = 'Mylo and others 2023 (species/salix-alba/observations.json, salix-alba.mylo2023.*)';

/** The row for crossed, tied, bark left: what the Munich test field made and measured. Every other row is set from it. */
const MEASURED_WAY: JoinTiming = {
  shareTaken: provisional(0.8, `Chosen so that most joins take, as the test field found joined pairs of white willow crossed or bent and held with rope, the bark left (${MYLO}: 17 pairs joined); how many were tried is not said, so the share that took is not known`, { range: [0.5, 0.95] }),
  seasonsTo: {
    grown_over: provisional<[number, number]>([1, 3], 'Chosen, with no figure behind it: no count of seasons from a join to its bark closing over has been read for any tree. Set to come before merged wood, the next state', { unit: 'season' }),
    merged_wood: provisional<[number, number]>([2, 4], `Chosen to follow grown over: in the one section of white willow read (${MYLO}, sample 18), "no change in the annual ring geometry at the point of connection until the fourth year of growth", counted from the pith on plants joined at one to three years old, so about one to three seasons after the join, worked out here`, { unit: 'season' }),
    shared_ring: provisional<[number, number]>([3, 6], `Chosen from the same section (${MYLO}, sample 18): "the first common annual ring appears during the sixth year of growth", counted from the pith on plants joined at one to three years old, so about three to five seasons after the join, worked out here and widened by a season`, { unit: 'season' }),
  },
};

/** One season sooner at each state, never sooner than one: the guess for a join whose bark was cut. */
const sooner = (s: Sourced<[number, number]>, basis: string): Sourced<[number, number]> => provisional<[number, number]>([Math.max(1, s.value![0] - 1), Math.max(1, s.value![1] - 1)], basis, { unit: 'season' });

function rowFor(w: JoinWay): JoinTiming {
  if (w.how === 'crossed' && w.heldBy === 'tied' && w.bark === 'left') return MEASURED_WAY;
  const differs: string[] = [];
  if (w.how !== 'crossed') differs.push('side by side rather than crossed: no figure sets it apart, so it is run as crossed');
  if (w.heldBy !== 'tied') differs.push('screwed rather than tied: no figure sets it apart, so it is run as tied');
  if (w.bark === 'cut') differs.push('the bark cut: an approach graft "may take sooner, but nothing read says how much sooner" (docs/LIVING_STRUCTURE_JOINS.md), so a season sooner at each state and a larger share taking are guesses');
  const why = `As crossed, tied, bark left; ${differs.join('; ')}`;
  const base = MEASURED_WAY;
  if (w.bark !== 'cut') {
    return {
      shareTaken: provisional(base.shareTaken.value!, `${why}. ${base.shareTaken.basis}`, { range: base.shareTaken.range! }),
      seasonsTo: {
        grown_over: provisional<[number, number]>(base.seasonsTo.grown_over.value!, `${why}. ${base.seasonsTo.grown_over.basis}`, { unit: 'season' }),
        merged_wood: provisional<[number, number]>(base.seasonsTo.merged_wood.value!, `${why}. ${base.seasonsTo.merged_wood.basis}`, { unit: 'season' }),
        shared_ring: provisional<[number, number]>(base.seasonsTo.shared_ring.value!, `${why}. ${base.seasonsTo.shared_ring.basis}`, { unit: 'season' }),
      },
    };
  }
  return {
    shareTaken: provisional(0.9, `${why}.`, { range: [0.5, 0.98] }),
    seasonsTo: {
      grown_over: sooner(base.seasonsTo.grown_over, `${why}.`),
      merged_wood: sooner(base.seasonsTo.merged_wood, `${why}.`),
      shared_ring: sooner(base.seasonsTo.shared_ring, `${why}.`),
    },
  };
}

/** Every way the library's words can make a join, and its row. */
export const JOIN_TIMINGS: ReadonlyMap<string, JoinTiming> = new Map(
  JOIN_METHOD.flatMap((how) => JOIN_HELD_BY.flatMap((heldBy) => JOIN_BARK.map((bark) => [joinWayKey({ how, heldBy, bark }), rowFor({ how, heldBy, bark })] as const))),
);

/**
 * The figures a join made this way between stems of this taxon runs on. Today every taxon takes the method's row; a
 * taxon whose own observations give a figure would override it here.
 */
export function joinTiming(way: JoinWay, _taxonId: string): JoinTiming {
  return JOIN_TIMINGS.get(joinWayKey(way))!;
}

/**
 * The state from which a join conducts: carries water up and sugars down, so that a stem cut below it lives on through
 * its partner, and the pipes above it go down two ways (docs/LIVING_STRUCTURE_JOINS.md, "Cutting across a join", and
 * the table "The assumptions this rests on", "State from which a join conducts"). A sensitivity run moves it a state
 * earlier or later (its range) through `Scenario.joinConductsFrom`.
 */
export const JOIN_CONDUCTS_FROM: Sourced<JoinStateAhead> = provisional<JoinStateAhead>(
  'merged_wood',
  'When a join conducts is unknown: nothing read for the shortlist says. Merged wood is the first state in which the two stems share tissue (in a cut section the wood of the two runs together), so a join is taken to conduct from there; grown over is only bark closed outside, and a shared ring comes later still (docs/LIVING_STRUCTURE_JOINS.md, "Cutting across a join"). A choice',
  { range: ['grown_over', 'shared_ring'] },
);

/**
 * How the pipes coming down to a place where the wood goes down more than one way are shared between those ways: in
 * proportion to the cross-section of each way just below the place, so that the thicker way takes more and two similar
 * stems share about evenly. Held as the power the cross-section is raised to (1: in proportion to it). Docs
 * docs/LIVING_STRUCTURE_JOINS.md, "Thickening across a join", and the table, "How the pipes split at a join".
 */
export const PIPE_SPLIT_POWER: Sourced<number> = provisional(
  1,
  'How the pipes split at a join is unknown. In proportion to the cross-section of each way just below it, as proposed in the note: the thicker way takes more, and two similar stems share about evenly. The one traced field figure is not against it: white willow pairs on the Munich test field have medians of 98 and 92 mm at the foot (Mylo and others 2023, in species/salix-alba/observations.json). A choice',
  { range: [0, 2] },
);

/**
 * What a join sensitivity run sets in place of a join's draws (`Scenario.joinSetting`, `npm run sensitivity -- joins`):
 * every join's seasons to each state at the low or the high end of its method's range, and every join made to take or
 * to part. The draws are still made, in the same order, so that nothing else in a run moves; only what they decide
 * for the join is set aside. Never set in an ordinary run.
 */
export interface JoinSetting {
  seasonsAt?: 'low' | 'high';
  takes?: boolean;
}

/**
 * Growing seasons from the bind to each state at one end of a method's range: each state at least a season after the
 * one before, as a drawn join's are (`JoinBook.attempt`).
 */
export function seasonsAtEnd(timing: JoinTiming, end: 'low' | 'high'): Record<JoinStateAhead, number> {
  const out = {} as Record<JoinStateAhead, number>;
  let last = 0;
  for (const s of JOIN_STATES_AHEAD) {
    const [lo, hi] = timing.seasonsTo[s].value!;
    last = Math.max(last + 1, end === 'low' ? lo : hi);
    out[s] = last;
  }
  return out;
}

/** The state a join conducts from, in a run: the scenario's, for a sensitivity run, or `JOIN_CONDUCTS_FROM`. */
export const conductsFromState = (scenario: { readonly joinConductsFrom?: JoinStateAhead | undefined }): JoinStateAhead => scenario.joinConductsFrom ?? JOIN_CONDUCTS_FROM.value!;

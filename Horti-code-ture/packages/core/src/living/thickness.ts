/**
 * How thick is a stem of this taxon, at this age and this place along it, grown this way?
 * docs/LIVING_STRUCTURE_OBSERVATIONS.md, question 1.
 *
 * Answered only from the taxon's own observations of its stems:
 *   - a relative's or one variety's figure, a root, or a gain with no size to start from goes to `alsoSeen`
 *   - an observation answers only where it was made: at the foot for a question at the foot, and nowhere else,
 *     because no source read says how a trained stem tapers, and along a stem a height is a distance only within
 *     the foot
 *   - an observation answers only at ages it covers, on a clock the question can be put on. Nothing is carried to
 *     an age no observation covers, later or earlier
 *   - a ring width answers only across ages its source covers, added to the stock's own diameter
 * The low and the high are the lowest and the highest figure among the observations used, each named.
 */
import type { Aside, GrownAsked, LivingAnswer, Observation, Span, Used } from './types.ts';
import {
  FOOT_M,
  ageWords,
  answer,
  aside,
  capital,
  clockWords,
  differenceSentence,
  figureWords,
  grownDifferences,
  highOf,
  lowOf,
  notThisTaxon,
  spanOf,
  spanWords,
  statisticWords,
  use,
} from './answer.ts';

export interface ThicknessAsk {
  taxonId: string;
  /** The plant's name, for the sentences. The taxon id where left out. */
  name?: string;
  seasonsSincePlanting: number;
  /** The plant as it was planted: its stem's diameter at the foot and its age, either of which may be unknown. */
  stock: { diameterMm: number | null; ageYears: number | null };
  grown: GrownAsked;
  /** Where on the stem: a distance along it from the ground, in metres. */
  alongM: number;
}

const THICKNESS = ['stem_diameter', 'stem_girth', 'ring_width', 'stem_area_gain', 'girth_gain'];

/** Why an observation made at `o.at` cannot answer at `alongM`, or null if it can. */
function placeProblem(o: Observation, alongM: number): string | null {
  const inFoot = alongM <= FOOT_M;
  const m = o.at.m ?? 0;
  switch (o.at.from) {
    case 'ground':
      if (m <= FOOT_M) return inFoot ? null : `measured at the foot, ${m} m above the ground, and the question asks ${alongM} m along the stem`;
      return `measured ${m} m above the ground, a height: a height is a distance along the stem only within the foot`;
    case 'join':
      return `measured ${m} m above a join, and the question asks along the stem from the ground`;
    case 'breast_height':
      return 'measured at breast height, which the source does not give in metres';
    default:
      return 'where on the stem it was measured is not said';
  }
}

interface AgeCheck {
  problem: string | null;
  /** On the planting clock, where it can be worked out. */
  would: [number, number] | null;
  /** The ages it covers on the clock the question was put on, for "past every age observed". */
  covers: { lo: number; hi: number; asked: number } | null;
}

function ageCheck(o: Observation, ask: ThicknessAsk): AgeCheck {
  const stockAge = ask.stock.ageYears;
  const seasons = ask.seasonsSincePlanting;
  if (!o.age) return { problem: 'its age is not said', would: null, covers: null };
  const lo = lowOf(o.age.years);
  const hi = highOf(o.age.years);
  const words = ageWords(o.age);
  if (o.age.clock === 'planting') {
    const inside = seasons >= lo && seasons <= hi;
    return { problem: inside ? null : `observed ${words}, and the question asks ${seasons} seasons after planting`, would: [lo, hi], covers: { lo, hi, asked: seasons } };
  }
  if (o.age.clock === 'plant') {
    if (stockAge === null) return { problem: `its age is the plant's own (${words}), and the age of the stock planted was not given`, would: null, covers: null };
    const age = stockAge + seasons;
    // a ring width must cover every year from planting to the age asked; a diameter only the age asked
    const from = o.quantity === 'ring_width' ? stockAge : age;
    const inside = from >= lo && age <= hi;
    const would: [number, number] | null = hi - stockAge >= 0 ? [Math.max(0, lo - stockAge), hi - stockAge] : null;
    return { problem: inside ? null : `observed on plants ${words}, and the question asks a plant ${age} years old`, would, covers: { lo, hi, asked: age } };
  }
  return { problem: `its age is counted as ${clockWords(o.age.clock)}, which does not place it on the planting clock`, would: null, covers: null };
}

export function howThick(ask: ThicknessAsk, observations: readonly Observation[]): LivingAnswer<Span> {
  const name = ask.name ?? ask.taxonId;
  const restsOn: Used[] = [];
  const alsoSeen: Aside[] = [];
  const differences: string[] = [];
  const parts: { low: number; high: number; id: string }[] = [];
  const covered: { lo: number; hi: number; asked: number }[] = [];
  const relevant = observations.filter((o) => THICKNESS.includes(o.quantity));

  for (const o of relevant) {
    const other = notThisTaxon(o);
    if (other) {
      alsoSeen.push(aside(o, other));
      continue;
    }
    if (o.subject.part !== 'stem') {
      alsoSeen.push(aside(o, `measured on ${o.subject.part === 'aerial_root' ? 'an aerial root' : 'a branch'}, not a stem`));
      continue;
    }
    if (o.quantity === 'stem_area_gain' || o.quantity === 'girth_gain') {
      const what = o.quantity === 'stem_area_gain' ? "the stem's cross-section" : 'the girth';
      alsoSeen.push(aside(o, `a gain in ${what} over ${o.overYears} years: it needs the size it started from, and none is given`));
      continue;
    }
    const place = placeProblem(o, ask.alongM);
    const age = ageCheck(o, ask);
    if (age.covers) covered.push(age.covers);
    if (place || age.problem) {
      alsoSeen.push(aside(o, [place, age.problem].filter(Boolean).join('; '), place ? null : age.would));
      continue;
    }
    if (o.value === null) continue; // only join_seen may be empty: never reached
    if (o.quantity === 'ring_width') {
      if (ask.stock.diameterMm === null) {
        alsoSeen.push(aside(o, "a ring width adds to a diameter, and the stock's diameter was not given", age.would));
        continue;
      }
      const d0 = ask.stock.diameterMm;
      const s = ask.seasonsSincePlanting;
      const low = d0 + 2 * lowOf(o.value) * s;
      const high = d0 + 2 * highOf(o.value) * s;
      parts.push({ low, high, id: o.id });
      restsOn.push(use(o, `the stock's ${d0} mm, with a ring of ${figureWords(o.value, 'mm')} a year on each side for ${s} seasons (arithmetic here)`));
    } else if (o.quantity === 'stem_girth') {
      parts.push({ low: lowOf(o.value) / Math.PI, high: highOf(o.value) / Math.PI, id: o.id });
      restsOn.push(use(o, `a girth of ${figureWords(o.value, 'mm')} divided by pi to a diameter (arithmetic here); ${statisticWords(o)}`));
    } else {
      parts.push({ low: lowOf(o.value), high: highOf(o.value), id: o.id });
      restsOn.push(use(o, `${figureWords(o.value, 'mm')}: ${statisticWords(o)}`));
    }
    differences.push(...grownDifferences(o.grown, ask.grown));
  }

  const span = spanOf(parts, 'mm');
  const pastObservedAges = !span && covered.length > 0 && covered.every((c) => c.asked > c.hi);
  const where = ask.alongM <= FOOT_M ? 'at the foot' : `${ask.alongM} m along the stem`;
  let why: string;
  if (span) {
    const lowObs = restsOn.find((u) => u.id === span.low.from)!;
    const highObs = restsOn.find((u) => u.id === span.high.from)!;
    const [lowWords, highWords] = [statisticWords(lowObs), statisticWords(highObs)];
    const ends = span.low.from === span.high.from ? `It is ${lowWords}.` : lowWords === highWords ? `Each end is ${lowWords}.` : `The low end is ${lowWords}, the high end ${highWords}.`;
    why = `${capital(name)}, ${where}: stems have been measured at ${spanWords(span)} across. ${ends}${differenceSentence(differences)}`;
  } else if (!relevant.length) {
    why = `No stem of ${name} has been measured, in what this library holds.`;
  } else if (pastObservedAges) {
    why = `No stem of ${name} as old as the one asked about has been observed: nothing is carried past the ages observed.`;
  } else {
    why = `None of the ${relevant.length} observations of ${name} answers this: each is listed with why not.`;
  }
  return answer('thickness', span, why, { restsOn, alsoSeen, differences, pastObservedAges });
}

/**
 * What every question about living stems shares: how an observation is put into words, compared with what was
 * asked, and gathered into an answer. docs/LIVING_STRUCTURE_OBSERVATIONS.md.
 *
 * Imports nothing at run time but the vocabulary, which imports nothing, so the questions load in Node without
 * this package's dependencies.
 */
import { NOT_SAID } from '../vocab.ts';
import type { Age, Aside, End, Figure, Grown, GrownAsked, LivingAnswer, Observation, Span, Used } from './types.ts';

/**
 * How far up a stem counts as its foot, in metres: there a distance along the stem and a height above the ground
 * are the same. Not a fact about plants: agreed with the design table (bower-blender) on 5 December 2026, for the
 * test field's measurements 100 mm above the ground.
 */
export const FOOT_M = 0.3;

export const lowOf = (f: Figure): number => (Array.isArray(f) ? f[0] : f);
export const highOf = (f: Figure): number => (Array.isArray(f) ? f[1] : f);

const trim = (x: number): string => String(Math.round(x * 100) / 100);
export const figureWords = (f: Figure, unit = ''): string => {
  const u = unit ? ` ${unit}` : '';
  return Array.isArray(f) && f[0] !== f[1] ? `${trim(f[0])} to ${trim(f[1])}${u}` : `${trim(lowOf(f))}${u}`;
};

export const capital = (s: string): string => s.charAt(0).toUpperCase() + s.slice(1);

const ROOTED: Record<string, string> = { ground: 'in the ground', container: 'in containers' };
const SUPPORT: Record<string, string> = { free: 'standing free', led_and_tied: 'led and tied to a support' };
const CUT: Record<string, string> = { not_cut: 'not cut', pollarded: 'pollarded', coppiced: 'coppiced', pleached: 'pleached', clipped: 'clipped as a hedge' };
const JOINED: Record<string, string> = { joined: 'joined to another stem', not_joined: 'not joined' };
const NOT_SAID_WORDS: Record<keyof GrownAsked, string> = {
  rootedIn: 'what its roots were in is not said',
  support: 'whether it was led and tied is not said',
  cut: 'how it was cut is not said',
  joined: 'whether it was joined is not said',
};
const WORDS: Record<keyof GrownAsked, Record<string, string>> = { rootedIn: ROOTED, support: SUPPORT, cut: CUT, joined: JOINED };

/** How an observed stem was grown against how the question asks: each difference in words. Not said is a difference. */
export function grownDifferences(observed: Grown, asked: GrownAsked): string[] {
  const out: string[] = [];
  for (const key of ['rootedIn', 'support', 'cut', 'joined'] as const) {
    const seen = observed[key];
    if (seen === NOT_SAID) out.push(NOT_SAID_WORDS[key]);
    else if (seen !== asked[key]) out.push(`observed ${WORDS[key][seen]}, asked ${WORDS[key][asked[key]]}`);
  }
  return out;
}

const CLOCK: Record<string, string> = {
  plant: "the plant's own age",
  planting: 'seasons since planting',
  joining: 'seasons since the join was made',
  section_rings: 'the rings of a cut section, counted from the pith',
};
export const clockWords = (clock: string): string => CLOCK[clock] ?? clock;

export function ageWords(age: Age): string {
  const years = figureWords(age.years);
  const about = age.about ? 'about ' : '';
  if (age.clock === 'plant') return `${about}${years} years old`;
  if (age.clock === 'planting') return `${about}${years} seasons after planting`;
  if (age.clock === 'joining') return `${about}${years} seasons after the join was made`;
  return `with ${about}${years} rings at the place cut`;
}

/** What kind of figure an observation is, in words: "the middle of 17 measured". */
export function statisticWords(o: Observation): string {
  const of = o.n === null ? 'an unstated number' : String(o.n);
  switch (o.statistic) {
    case 'median':
      return `the middle figure of ${of} measured`;
    case 'mean':
      return `the average of ${of} measured`;
    case 'range':
      return `the range of ${of} measured`;
    case 'single':
      return 'one stem';
    case 'typical':
      return 'a typical figure, as the source gives it';
    case 'count':
      return 'a count of what was seen';
    default:
      return 'a figure whose kind the source does not say';
  }
}

/** Who says so, in words: the source, and whether it was read or only seen told by another. */
export const whoSays = (o: Observation): string => (o.read ? o.source : `${o.source}, not read: as told by ${o.via}`);

export const use = (o: Observation, how: string): Used => ({ ...o, how });
export const aside = (o: Observation, whyNot: string, wouldAnswerAt: [number, number] | null = null): Aside => ({ ...o, whyNot, wouldAnswerAt });

/** The lowest low and the highest high of what was used, each naming its observation. */
export function spanOf(parts: readonly { low: number; high: number; id: string }[], unit: string): Span | null {
  if (!parts.length) return null;
  let low: End = { value: parts[0]!.low, from: parts[0]!.id };
  let high: End = { value: parts[0]!.high, from: parts[0]!.id };
  for (const p of parts) {
    if (p.low < low.value) low = { value: p.low, from: p.id };
    if (p.high > high.value) high = { value: p.high, from: p.id };
  }
  return { low, high, unit };
}

export const spanWords = (s: Span): string => figureWords([s.low.value, s.high.value], s.unit);

/** Gather an answer. Unknown has a null value whatever is passed. */
export function answer<V>(
  question: LivingAnswer<V>['question'],
  value: V | null,
  why: string,
  parts: { restsOn: Used[]; alsoSeen: Aside[]; differences: readonly string[]; pastObservedAges?: boolean },
): LivingAnswer<V> {
  const differences = [...new Set(parts.differences)];
  return {
    question,
    known: value !== null,
    value,
    why,
    restsOn: parts.restsOn,
    pastObservedAges: parts.pastObservedAges ?? false,
    grownDifferently: value !== null && differences.length > 0,
    differences: value !== null ? differences : [],
    alsoSeen: parts.alsoSeen,
  };
}

/** The sentence that says what was grown differently, or nothing. */
export const differenceSentence = (differences: readonly string[]): string =>
  differences.length ? ` What was observed was not grown as asked: ${[...new Set(differences)].join('; ')}.` : '';

/** Why an observation of a relative, a variety or another part cannot answer for this taxon's stems, or null. */
export function notThisTaxon(o: Observation): string | null {
  if (o.subject.relation === 'relative') return `a relative's figure (${o.subject.name}), never this taxon's`;
  if (o.subject.relation === 'variety') return `a figure for one variety (${o.subject.name}), not for the taxon`;
  return null;
}

/**
 * How far can a tied leader of this taxon be led in a season? And how tightly does a young stem of it bend without
 * harm? docs/LIVING_STRUCTURE_OBSERVATIONS.md, questions 2 and 3.
 *
 * Both answer only from the taxon's own observations. Neither has one today, for any taxon in the library.
 */
import type { Aside, LivingAnswer, Observation, Span, Used } from './types.ts';
import { answer, aside, capital, differenceSentence, figureWords, highOf, lowOf, notThisTaxon, spanOf, spanWords, statisticWords, use } from './answer.ts';

export interface LeaderAsk {
  taxonId: string;
  name?: string;
}

export function howFarLed(ask: LeaderAsk, observations: readonly Observation[]): LivingAnswer<Span> {
  const name = ask.name ?? ask.taxonId;
  const restsOn: Used[] = [];
  const alsoSeen: Aside[] = [];
  const differences: string[] = [];
  const parts: { low: number; high: number; id: string }[] = [];
  for (const o of observations.filter((x) => x.quantity === 'leader_extension')) {
    const other = notThisTaxon(o);
    if (other || o.value === null) {
      alsoSeen.push(aside(o, other ?? 'no figure'));
      continue;
    }
    parts.push({ low: lowOf(o.value), high: highOf(o.value), id: o.id });
    restsOn.push(use(o, `${figureWords(o.value, 'm')} in a season: ${statisticWords(o)}`));
    if (o.grown.support !== 'led_and_tied') differences.push(o.grown.support === 'not_said' ? 'whether the shoot was led and tied is not said' : 'observed on a shoot standing free, asked of a leader led and tied');
  }
  const span = spanOf(parts, 'm');
  const why = span
    ? `${capital(name)}: a leader has been seen to add ${spanWords(span)} in a season.${differenceSentence(differences)}`
    : `No one, in what this library holds, has measured how far a leader of ${name} grows in a season.`;
  return answer('leader', span, why, { restsOn, alsoSeen, differences });
}

export interface BendAsk {
  taxonId: string;
  name?: string;
  /** The stem's diameter, mm. */
  stemDiameterMm: number;
}

export function howTightBend(ask: BendAsk, observations: readonly Observation[]): LivingAnswer<Span> {
  const name = ask.name ?? ask.taxonId;
  const restsOn: Used[] = [];
  const alsoSeen: Aside[] = [];
  const parts: { low: number; high: number; id: string }[] = [];
  for (const o of observations.filter((x) => x.quantity === 'bend_radius')) {
    const other = notThisTaxon(o);
    if (other || o.value === null || o.atDiameterMm === undefined) {
      alsoSeen.push(aside(o, other ?? 'no figure'));
      continue;
    }
    // a stem of another diameter is not this one: only the diameters observed answer, rounded to the millimetre
    const d = Math.round(ask.stemDiameterMm);
    if (d < Math.round(lowOf(o.atDiameterMm)) || d > Math.round(highOf(o.atDiameterMm))) {
      alsoSeen.push(aside(o, `found on stems ${figureWords(o.atDiameterMm, 'mm')} across, and the question asks a stem ${d} mm across`));
      continue;
    }
    parts.push({ low: lowOf(o.value), high: highOf(o.value), id: o.id });
    restsOn.push(use(o, `a least radius of ${figureWords(o.value, 'm')}: ${statisticWords(o)}`));
  }
  const span = spanOf(parts, 'm');
  const why = span
    ? `${capital(name)}: a stem ${Math.round(ask.stemDiameterMm)} mm across has been bent to a radius of ${spanWords(span)} without harm.`
    : `No one, in what this library holds, has measured how tightly a stem of ${name} ${Math.round(ask.stemDiameterMm)} mm across bends without harm.`;
  return answer('bend', span, why, { restsOn, alsoSeen, differences: [] });
}

/**
 * What is known of this taxon's green wood: how stiff, how strong, how heavy? docs/LIVING_STRUCTURE_OBSERVATIONS.md,
 * question 5.
 *
 * Answered from the taxon's own observations only. A relative's figure is listed in `alsoSeen` as a relative's and
 * never returned as this taxon's. A specific gravity is dry matter per green volume and is not the weight of living
 * wood, which is mostly water, so it is listed and does not answer "how heavy".
 */
import type { Aside, LivingAnswer, Observation, Span, Used } from './types.ts';
import { answer, aside, capital, differenceSentence, figureWords, highOf, lowOf, notThisTaxon, spanOf, spanWords, statisticWords, use } from './answer.ts';

export interface WoodAsk {
  taxonId: string;
  name?: string;
}

export interface WoodValue {
  /** Modulus of elasticity, MPa. */
  stiffness: Span | null;
  /** Stress at failure, MPa, by how it was loaded. */
  strength: { bending: Span | null; compressionAlongGrain: Span | null };
  /** Weight per volume of green wood, water and all, kg/m3. */
  weightPerVolume: Span | null;
}

const WOOD = ['green_wood_stiffness', 'green_wood_strength', 'green_wood_density', 'basic_specific_gravity'];

export function whatGreenWood(ask: WoodAsk, observations: readonly Observation[]): LivingAnswer<WoodValue> {
  const name = ask.name ?? ask.taxonId;
  const restsOn: Used[] = [];
  const alsoSeen: Aside[] = [];
  const differences: string[] = [];
  const stiff: { low: number; high: number; id: string }[] = [];
  const bending: { low: number; high: number; id: string }[] = [];
  const compression: { low: number; high: number; id: string }[] = [];
  const weight: { low: number; high: number; id: string }[] = [];

  for (const o of observations.filter((x) => WOOD.includes(x.quantity))) {
    const other = notThisTaxon(o);
    if (other) {
      alsoSeen.push(aside(o, other));
      continue;
    }
    if (o.quantity === 'basic_specific_gravity') {
      alsoSeen.push(aside(o, 'dry matter per green volume: not the weight of living wood, which is mostly water'));
      continue;
    }
    if (o.value === null) continue;
    if (o.quantity === 'green_wood_strength' && o.loading === 'tension_across_join') {
      alsoSeen.push(aside(o, 'the strength of a join, which the join question reports'));
      continue;
    }
    const part = { low: lowOf(o.value), high: highOf(o.value), id: o.id };
    if (o.quantity === 'green_wood_stiffness') stiff.push(part);
    else if (o.quantity === 'green_wood_density') weight.push(part);
    else if (o.loading === 'bending') bending.push(part);
    else compression.push(part);
    restsOn.push(use(o, `${figureWords(o.value, o.unit)}${o.loading ? `, loaded in ${o.loading.replaceAll('_', ' ')}` : ''}: ${statisticWords(o)}`));
    if (o.subject.part !== 'stem') differences.push(`measured on ${o.subject.part === 'branch' ? 'branches' : 'aerial roots'}, not a stem`);
  }

  const value: WoodValue = {
    stiffness: spanOf(stiff, 'MPa'),
    strength: { bending: spanOf(bending, 'MPa'), compressionAlongGrain: spanOf(compression, 'MPa') },
    weightPerVolume: spanOf(weight, 'kg/m3'),
  };
  const any = value.stiffness || value.strength.bending || value.strength.compressionAlongGrain || value.weightPerVolume;
  const relatives = alsoSeen.filter((a) => a.subject.relation !== 'this_taxon').length;
  const others = relatives ? ` A relative's figures are listed apart (${relatives}).` : '';
  let why: string;
  if (!any) {
    why = `Nothing of ${name}'s own green wood has been measured, in what this library holds.${others}`;
  } else {
    const said = [
      value.stiffness ? `stiffness ${spanWords(value.stiffness)}` : 'stiffness not known',
      value.strength.bending ? `bending strength ${spanWords(value.strength.bending)}` : 'bending strength not known',
      value.strength.compressionAlongGrain ? `strength along the grain ${spanWords(value.strength.compressionAlongGrain)}` : 'strength along the grain not known',
      value.weightPerVolume ? `weight ${spanWords(value.weightPerVolume)}` : 'weight of the green wood not known',
    ];
    why = `${capital(name)}, green wood: ${said.join('; ')}.${differenceSentence(differences)}${others}`;
  }
  return answer('green_wood', any ? value : null, why, { restsOn, alsoSeen, differences });
}

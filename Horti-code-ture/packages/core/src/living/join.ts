/**
 * Have stems of these two taxa been seen to join, brought together this way? In how many seasons, how often, and
 * how strong is the join? docs/LIVING_STRUCTURE_OBSERVATIONS.md, question 4.
 *
 * Answered from the observations of joins between exactly these two taxa, in either one's file. A relative's join
 * goes to `alsoSeen`, and so does a join of roots. A season counts towards "how soon" only if it is counted from
 * the join: rings counted from the pith of a cut section say how old the wood is there, not how long after the
 * join it was.
 */
import type { JoinBark, JoinHeldBy, JoinMethod } from '../vocab.ts';
import type { Aside, End, LivingAnswer, Observation, Span, Used } from './types.ts';
import { answer, aside, capital, clockWords, differenceSentence, figureWords, highOf, lowOf, notThisTaxon, spanOf, spanWords, statisticWords, use } from './answer.ts';

export interface JoinAsk {
  taxonA: string;
  taxonB: string;
  nameA?: string;
  nameB?: string;
  method: JoinMethod;
  heldBy?: JoinHeldBy;
  bark?: JoinBark;
}

export interface JoinValue {
  /** Seen to join: yes, no (pairs were tried and none joined), or unknown. */
  seen: 'yes' | 'no' | 'unknown';
  /** The largest count of pairs seen joined in one observation. */
  pairsSeenJoined: End | null;
  /** Seasons after the join to wood in common in a cut section. */
  seasonsToMergedWood: Span | null;
  /** Seasons after the join to a ring round both stems. */
  seasonsToSharedRing: Span | null;
  /** Share of the pairs tried that joined. */
  shareTaken: Span | null;
  /** Stress at which a grown join broke, MPa. */
  strength: Span | null;
}

const METHOD: Record<string, string> = { crossed: 'crossed', side_by_side: 'side by side' };
const HELD: Record<string, string> = { tied: 'tied', screwed: 'screwed' };
const BARK: Record<string, string> = { left: 'with the bark left', cut: 'with the bark cut' };
const STATE: Record<string, string> = { held: 'the stems held', grown_over: 'bark grown over the join', merged_wood: 'merged wood', shared_ring: 'a shared ring', parted: 'the join parted' };

function joinDifferences(o: Observation, ask: JoinAsk): string[] {
  const j = o.join!;
  const out: string[] = [];
  if (j.method === 'not_said') out.push('how the stems were brought together is not said');
  else if (j.method !== ask.method) out.push(`observed ${METHOD[j.method]}, asked ${METHOD[ask.method]}`);
  if (ask.heldBy) {
    if (j.heldBy === 'not_said') out.push('what held them is not said');
    else if (j.heldBy !== ask.heldBy) out.push(`observed ${HELD[j.heldBy]}, asked ${HELD[ask.heldBy]}`);
  }
  if (ask.bark) {
    if (j.bark === 'not_said') out.push('what was done to the bark is not said');
    else if (j.bark !== ask.bark) out.push(`observed ${BARK[j.bark]}, asked ${BARK[ask.bark]}`);
  }
  return out;
}

/** Whether an observation shows that the two stems joined. */
const showsJoined = (o: Observation): boolean =>
  (o.quantity === 'join_seen' && (o.value === null || highOf(o.value) >= 1)) ||
  (o.quantity === 'join_seasons_to_state' && o.join?.state !== 'held' && o.join?.state !== 'parted') ||
  o.quantity === 'join_strength';

export function haveJoined(ask: JoinAsk, observationsA: readonly Observation[], observationsB: readonly Observation[] = observationsA): LivingAnswer<JoinValue> {
  const nameA = ask.nameA ?? ask.taxonA;
  const nameB = ask.nameB ?? ask.taxonB;
  const same = ask.taxonA === ask.taxonB;
  const pool = new Map<string, { o: Observation; partner: string }>();
  for (const o of observationsA) if (o.join) pool.set(o.id, { o, partner: ask.taxonB });
  if (observationsB !== observationsA) for (const o of observationsB) if (o.join) pool.set(o.id, { o, partner: ask.taxonA });

  const restsOn: Used[] = [];
  const alsoSeen: Aside[] = [];
  const differences: string[] = [];
  const merged: { low: number; high: number; id: string }[] = [];
  const ring: { low: number; high: number; id: string }[] = [];
  const share: { low: number; high: number; id: string }[] = [];
  const strength: { low: number; high: number; id: string }[] = [];
  let pairs: End | null = null;
  let joined = false;
  let none = false;

  for (const { o, partner } of pool.values()) {
    const other = notThisTaxon(o);
    if (other) {
      if (same) alsoSeen.push(aside(o, other));
      continue;
    }
    if (o.join!.other !== partner) continue; // a join with some other plant: not this pair
    if (o.subject.part !== 'stem') {
      alsoSeen.push(aside(o, `a join of ${o.subject.part === 'aerial_root' ? 'aerial roots' : 'branches'}, not of stems`));
      continue;
    }
    if (showsJoined(o)) joined = true;
    if (o.quantity === 'join_seen' && o.value !== null && highOf(o.value) === 0 && o.n !== null) none = true;

    if (o.quantity === 'join_seasons_to_state') {
      if (o.counted !== 'joining') {
        alsoSeen.push(aside(o, `it shows ${STATE[o.join!.state ?? ''] ?? 'a state'} in year ${figureWords(o.value ?? 0)}, counting ${clockWords(o.counted ?? '')} and not from the join: so it shows that the stems joined, not how soon after the join`));
        continue;
      }
      const target = o.join!.state === 'merged_wood' ? merged : o.join!.state === 'shared_ring' ? ring : null;
      if (!target || o.value === null) {
        alsoSeen.push(aside(o, `a season to ${STATE[o.join!.state ?? ''] ?? 'a state'}, which this question does not report`));
        continue;
      }
      target.push({ low: lowOf(o.value), high: highOf(o.value), id: o.id });
      restsOn.push(use(o, `${STATE[o.join!.state ?? '']} ${figureWords(o.value)} seasons after the join: ${statisticWords(o)}`));
    } else if (o.quantity === 'join_seen') {
      if (o.value !== null && (!pairs || highOf(o.value) > pairs.value)) pairs = { value: highOf(o.value), from: o.id };
      if (o.value !== null && o.n !== null) share.push({ low: lowOf(o.value) / o.n, high: highOf(o.value) / o.n, id: o.id });
      restsOn.push(use(o, o.value === null ? `joins seen, how many not said: ${o.says}` : `${figureWords(o.value)} pairs seen joined${o.n === null ? ', of a number tried that is not said' : ` of ${o.n} tried`}`));
    } else if (o.quantity === 'join_share_taken' && o.value !== null) {
      share.push({ low: lowOf(o.value), high: highOf(o.value), id: o.id });
      restsOn.push(use(o, `a share of ${figureWords(o.value)} took: ${statisticWords(o)}`));
    } else if (o.quantity === 'join_strength' && o.value !== null) {
      strength.push({ low: lowOf(o.value), high: highOf(o.value), id: o.id });
      restsOn.push(use(o, `broke at ${figureWords(o.value, 'MPa')}, loaded in ${o.loading?.replaceAll('_', ' ')}: ${statisticWords(o)}`));
    } else {
      continue;
    }
    differences.push(...joinDifferences(o, ask));
  }

  const seen: JoinValue['seen'] = joined ? 'yes' : none ? 'no' : 'unknown';
  const value: JoinValue = {
    seen,
    pairsSeenJoined: pairs,
    seasonsToMergedWood: spanOf(merged, 'season'),
    seasonsToSharedRing: spanOf(ring, 'season'),
    shareTaken: spanOf(share, 'share'),
    strength: spanOf(strength, 'MPa'),
  };
  const anything = seen !== 'unknown' || value.seasonsToMergedWood || value.seasonsToSharedRing || value.shareTaken || value.strength;
  const pair = same ? `${nameA} joined to ${nameA}` : `${nameA} joined to ${nameB}`;
  let why: string;
  if (!anything) {
    const listed = alsoSeen.length ? ' What bears on it is listed.' : '';
    why = `No join of ${pair.replace(' joined to ', ' with ')} stems has been observed, in what this library holds.${listed}`;
  } else {
    const said: string[] = [];
    said.push(seen === 'yes' ? `joins have been seen${pairs ? ` (${pairs.value} pairs in the largest count)` : ''}` : seen === 'no' ? 'pairs were tried and none joined' : 'whether they join is not known');
    const soon = value.seasonsToMergedWood ?? value.seasonsToSharedRing;
    said.push(soon ? `wood in common ${spanWords(soon)} after the join` : 'how many seasons after the join they had wood in common has not been observed');
    said.push(value.shareTaken ? `a share of ${spanWords(value.shareTaken)} took` : 'how many of the pairs tried took is not known');
    said.push(value.strength ? `a grown join broke at ${spanWords(value.strength)}` : 'no grown join has been broken and its load written down');
    why = `${capital(pair)}: ${said.join('; ')}.${differenceSentence(differences)}`;
  }
  return answer('join', anything ? value : null, why, { restsOn, alsoSeen, differences });
}

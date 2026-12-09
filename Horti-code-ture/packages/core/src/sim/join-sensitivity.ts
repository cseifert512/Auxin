/**
 * How far what a design hangs on its joins moves with the figures a join runs on: docs/LIVING_STRUCTURE_JOINS.md, the
 * table "The assumptions this rests on" ("each gets a sensitivity run"), and "Whether a join takes, and how soon": "if
 * joins grow over in two seasons, the cut can come in year 4; if in six, year 8".
 *
 * One planting with binds, run once as modelled and once at each of six settings of three of the join assumptions:
 *
 *   seasons from bind to each state   every join at the low end of its method's range, and at the high end
 *   share of joins that take          every join made to take, and made to part when it would have grown over
 *   state from which a join conducts  a state earlier and a state later than `JOIN_CONDUCTS_FROM` (its range)
 *
 * The first two go through `Scenario.joinSetting`: each join's draws are still made, from its place, so nothing else
 * in a run moves until a join's state does. The third is `Scenario.joinConductsFrom`. The ends are the ranges chosen
 * for the methods, not observations: the band says what follows if a join were that quick or that slow.
 */
import type { Calendar } from '../calendar.ts';
import type { JoinState } from '../vocab.ts';
import { Simulation } from './engine.ts';
import { firstOnDayOfYear, joinsOfCut } from './join-report.ts';
import { JOIN_CONDUCTS_FROM, type JoinStateAhead, conductsFromState } from './join-model.ts';
import { type Join, conductsFromDay, statesOf } from './joins.ts';
import type { Growable } from './scenarios.ts';
import type { Scenario } from './types.ts';

const WORDS: Record<JoinState, string> = { held: 'held', grown_over: 'grown over', merged_wood: 'merged wood', shared_ring: 'a shared ring', parted: 'parted' };

export interface JoinRunSetting {
  id: string;
  /** The row of the note's table this setting moves. */
  assumption: 'as modelled' | 'seasons from bind to each state' | 'share of joins that take' | 'state from which a join conducts';
  label: string;
  apply: (s: Scenario) => Scenario;
}

const [EARLIER, LATER] = JOIN_CONDUCTS_FROM.range!;

/** The runs: as modelled first, then each setting. */
export const JOIN_SETTINGS: readonly JoinRunSetting[] = [
  { id: 'as_modelled', assumption: 'as modelled', label: "as modelled: each join's own draw", apply: (s) => s },
  { id: 'seasons_low', assumption: 'seasons from bind to each state', label: 'every join at the low end of its seasons', apply: (s) => ({ ...s, joinSetting: { seasonsAt: 'low' } }) },
  { id: 'seasons_high', assumption: 'seasons from bind to each state', label: 'every join at the high end of its seasons', apply: (s) => ({ ...s, joinSetting: { seasonsAt: 'high' } }) },
  { id: 'takes', assumption: 'share of joins that take', label: 'every join takes', apply: (s) => ({ ...s, joinSetting: { takes: true } }) },
  { id: 'parts', assumption: 'share of joins that take', label: 'every join parts', apply: (s) => ({ ...s, joinSetting: { takes: false } }) },
  { id: 'conducts_earlier', assumption: 'state from which a join conducts', label: `conducting from ${WORDS[EARLIER]}`, apply: (s) => ({ ...s, joinConductsFrom: EARLIER }) },
  { id: 'conducts_later', assumption: 'state from which a join conducts', label: `conducting from ${WORDS[LATER]}`, apply: (s) => ({ ...s, joinConductsFrom: LATER }) },
];

export interface JoinRead {
  joinId: string;
  /** ISO date it was made; null where the bind was never made in the run. */
  made: string | null;
  takes: boolean | null;
  /** Growing seasons from the bind to each state, as this run has them. */
  seasons: Record<JoinStateAhead, number> | null;
  /** The ISO date each state would begin on those seasons, whether or not the join takes. */
  ifTakes: Record<JoinStateAhead, string> | null;
  /**
   * Each state and its first day on the join's timings, including those that would come after the run ends, and those
   * a cut forestalled (`forestalled`: the join was parted first, by a cut that took either stem); then the day so parted.
   */
  states: { state: JoinState; date: string; afterRun: boolean; forestalled: boolean }[];
  conductsFrom: JoinStateAhead;
  /** ISO date it conducts from; null where it never does. */
  conducts: string | null;
  /** Diameter of each stem at the join at the last year's end it stood, mm, and how far apart their barks were then. */
  atJoin: { year: number; mm: [number, number]; gapMm: number } | null;
  /** Diameter at the foot of each plant of the join at the end, mm: its thickest main stem on its own roots; null where it has none.
   *  A plant whose stems are led from its stool (`train.leads`) also gives each led stem's own, keyed by lead and stem. */
  foot: Foot[];
  /** Diameter of each stem at the join on the day it was made, mm; null where it was never made. */
  madeMm: [number, number] | null;
  /** How far apart the two stems' barks stood where they were bound, on the day, mm (`Join.bindGapMm`); null where it was never made. */
  madeGapMm: number | null;
  /** Diameter of each stem at the join at each year's end it stood, mm. */
  girth: { year: number; mm: [number, number]; gapMm: number }[];
  /** Diameter at the foot of each plant of the join at each year's end of the run, mm, as `foot`. */
  footByYear: { year: number; foot: Foot[] }[];
}

/** One plant's diameter at the foot, mm, and where its stems are led from its stool, each led stem's own (0-based lead and stem). */
export interface Foot {
  plantId: string;
  mm: number | null;
  stems?: { lead: number; stem: number; mm: number | null }[];
}

export interface CutRead {
  cutId: string;
  plantId: string;
  planned: string;
  /** `lives_on`: what was above lived on through a join; `dies`: it went with the cut; `nothing_done`: the cut found nothing to cut; `after_run`. */
  outcome: 'lives_on' | 'dies' | 'nothing_done' | 'after_run';
  /** Per join the cut is below: when it conducts, whether the planned day comes after, and the earliest safe day on the plan's day of the year. */
  joins: { joinId: string; conducts: string | null; after: boolean | null; safe: { date: string; year: number } | null; safeIfTakes: { date: string; year: number } | null }[];
}

export interface JoinRun {
  id: string;
  assumption: JoinRunSetting['assumption'];
  label: string;
  joins: JoinRead[];
  cuts: CutRead[];
}

export interface JoinSensitivity {
  scenario: string;
  until: string;
  /** The year the plants go in: "year n" counts from it. */
  plantingYear: number;
  runs: JoinRun[];
}

/** Whether a scenario binds any stems. */
export const hasBinds = (s: Scenario): boolean => s.events.some((e) => e.type === 'bind');

const isoOf = (cal: Calendar, day: number) => cal.dateOf(day).iso;

/** A join's states on its timings, whether or not a cut parted it first; then the day a cut parted it, if one did. */
function scheduleOf(j: Join): { state: JoinState; day: number; forestalled: boolean }[] {
  const out = statesOf({ ...j, partedDay: null }).map((s) => ({ ...s, forestalled: j.partedDay !== null && s.state !== 'held' && s.day >= j.partedDay }));
  if (j.partedDay !== null && !out.some((s) => s.state === 'parted' && !s.forestalled)) out.push({ state: 'parted', day: j.partedDay, forestalled: false });
  return out;
}

/** A plant's diameter at the foot now, mm: its thickest main stem on its own roots; null where it has none. Where its stems
 *  are led from its stool, each led stem's own as well, so each can be held to its own count; a led stem cut away or dead
 *  at its foot is null. Plants with no led stems give no `stems`, so what they read is as it was. */
function footOf(sim: Simulation, plantId: string): Foot {
  const plant = sim.plants.get(plantId);
  if (!plant || plant.status !== 'alive') return { plantId, mm: null };
  const roots = plant.axisIds.map((id) => sim.axes.get(id)!).filter((a) => a.parent === null);
  const standing = (a: (typeof roots)[number]) => a.removedDay === null && a.alive > 0 && a.removedDayAt[0] === null;
  const feet = roots.filter(standing).map((a) => 2 * a.radiusMm[0]!);
  const foot: Foot = { plantId, mm: feet.length ? Math.max(...feet) : null };
  const led = roots.filter((a) => a.led !== undefined);
  if (led.length) foot.stems = led.map((a) => ({ lead: a.led!.lead, stem: a.led!.stem, mm: standing(a) ? 2 * a.radiusMm[0]! : null })).sort((x, y) => x.lead - y.lead || x.stem - y.stem);
  return foot;
}

const bindsOf = (sim: Simulation) => sim.scenario.events.flatMap((e) => (e.type === 'bind' ? [{ id: e.bind.id, plants: e.bind.plants }] : []));

/** Run to `until` a year at a time, keeping each bound plant's diameter at the foot at each year's end. */
function runByYear(sim: Simulation, until: string): Map<string, JoinRead['footByYear']> {
  const plants = [...new Set(bindsOf(sim).flatMap((b) => b.plants))];
  const out = new Map(plants.map((p) => [p, [] as JoinRead['footByYear']]));
  const first = sim.calendar.dateOf(0).year;
  const last = Number(until.slice(0, 4));
  for (let year = first; year <= last; year++) {
    const end = `${year}-12-31`;
    sim.runUntil(end < until ? end : until);
    for (const p of plants) out.get(p)!.push({ year, foot: [footOf(sim, p)] });
  }
  return out;
}

function read(sim: Simulation, setting: JoinRunSetting, feet: Map<string, JoinRead['footByYear']> = new Map()): JoinRun {
  const cal = sim.calendar;
  const lastDay = Math.max(0, sim.day);
  const from = conductsFromState(sim.scenario);
  const bindIds = bindsOf(sim);
  const joins: JoinRead[] = bindIds.map(({ id, plants }) => {
    const j = sim.joins.joins.find((x) => x.id === id);
    const own = [...new Set(plants)];
    const foot = own.map((plantId) => footOf(sim, plantId));
    const years = feet.get(own[0]!) ?? [];
    const footByYear = years.map((y, i) => ({ year: y.year, foot: own.flatMap((p) => feet.get(p)?.[i]?.foot ?? []) }));
    if (!j) return { joinId: id, made: null, takes: null, seasons: null, ifTakes: null, states: [], conductsFrom: from, conducts: null, atJoin: null, foot, madeMm: null, madeGapMm: null, girth: [], footByYear };
    const d = conductsFromDay(j, from);
    const g = j.girth[j.girth.length - 1];
    return {
      joinId: id,
      made: isoOf(cal, j.day),
      takes: j.takes,
      seasons: { ...j.seasons },
      ifTakes: { grown_over: isoOf(cal, j.stateDays.grown_over), merged_wood: isoOf(cal, j.stateDays.merged_wood), shared_ring: isoOf(cal, j.stateDays.shared_ring) },
      states: scheduleOf(j).map((s) => ({ state: s.state, date: isoOf(cal, s.day), afterRun: s.day > lastDay, forestalled: s.forestalled })),
      conductsFrom: from,
      conducts: d === null ? null : isoOf(cal, d),
      atJoin: g ? { year: g.year, mm: g.mm, gapMm: g.gapMm } : null,
      foot,
      madeMm: [j.bindMm[0], j.bindMm[1]],
      madeGapMm: j.bindGapMm,
      girth: j.girth.map((x) => ({ year: x.year, mm: x.mm, gapMm: x.gapMm })),
      footByYear,
    };
  });
  const cuts: CutRead[] = [];
  for (const e of sim.scenario.events) {
    if (e.type !== 'cut_at') continue;
    const plant = sim.plants.get(e.plantId);
    const cutDay = cal.dayOf(e.date);
    const record = sim.events.find((r) => r.eventId === e.id);
    const outcome: CutRead['outcome'] = !record ? 'after_run' : sim.livedOn.some((l) => l.eventId === e.id) ? 'lives_on' : record.outcome.startsWith('nothing done') ? 'nothing_done' : 'dies';
    const per = joinsOfCut(sim.scenario, e).map((joinId) => {
      const j = sim.joins.joins.find((x) => x.id === joinId);
      const d = j ? conductsFromDay(j, from) : null;
      const safeDay = d === null ? null : firstOnDayOfYear(cal, d, e.date);
      const ifDay = j ? firstOnDayOfYear(cal, j.stateDays[from], e.date) : null;
      const yearAfter = (day: number) => cal.dateOf(day).year - (plant?.firstPlantedYear ?? cal.dateOf(0).year) + 1;
      return {
        joinId,
        conducts: d === null ? null : isoOf(cal, d),
        after: j ? d !== null && cutDay >= d : null,
        safe: safeDay === null ? null : { date: isoOf(cal, safeDay), year: yearAfter(safeDay) },
        safeIfTakes: ifDay === null ? null : { date: isoOf(cal, ifDay), year: yearAfter(ifDay) },
      };
    });
    cuts.push({ cutId: e.cut.id, plantId: e.plantId, planned: e.date, outcome, joins: per });
  }
  return { id: setting.id, assumption: setting.assumption, label: setting.label, joins, cuts };
}

/**
 * Run the scenario once for each setting. `make` builds it from a taxon library, as the growth band does; a scenario
 * with no binds is not run at all, and gives no runs.
 */
export function joinSensitivity(make: (taxa: Growable) => Scenario, taxa: Growable, until: string, settings: readonly JoinRunSetting[] = JOIN_SETTINGS, onRun?: (run: JoinRun) => void): JoinSensitivity {
  const base = make(taxa);
  const plantingYear = Math.min(...base.plantings.map((p) => Number(p.date.slice(0, 4))));
  if (!hasBinds(base)) return { scenario: base.name, until, plantingYear, runs: [] };
  const runs = settings.map((setting) => {
    const sim = new Simulation(setting.apply(base));
    const feet = runByYear(sim, until);
    const r = read(sim, setting, feet);
    onRun?.(r);
    return r;
  });
  return { scenario: base.name, until, plantingYear, runs };
}

const yearOf = (iso: string, plantingYear: number) => Number(iso.slice(0, 4)) - plantingYear + 1;

export function formatJoinSensitivity(s: JoinSensitivity): string {
  const out: string[] = [];
  out.push(`JOIN SENSITIVITY of ${s.scenario}, to ${s.until}`);
  if (!s.runs.length) {
    out.push('The planting binds no stems: there is no join to run at other figures, and nothing was run.');
    return out.join('\n');
  }
  out.push('Each join and each planned cut below one, as modelled and with the figures a join runs on taken to the ends of their ranges.');
  out.push('Every figure moved here is a provisional design assumption (src/sim/join-model.ts): the ends are chosen ranges, not observations.');
  const runOf = (id: string) => s.runs.find((r) => r.id === id);
  const w = Math.max(...s.runs.map((r) => r.label.length)) + 2;
  const date = (d: string | null | undefined) => d ?? '-';
  const mm = (x: number | null) => (x === null ? 'none' : `${x.toFixed(0)}`);
  for (const joinId of s.runs[0]!.joins.map((j) => j.joinId)) {
    out.push('');
    out.push(`  join "${joinId}"`);
    out.push(`    ${''.padEnd(w)}${'made'.padStart(12)}${'grown over'.padStart(12)}${'merged wood'.padStart(13)}${'shared ring'.padStart(13)}${'parted'.padStart(12)}${'conducts'.padStart(12)}   at the join, mm   at the foot, mm`);
    for (const r of s.runs) {
      const j = r.joins.find((x) => x.joinId === joinId)!;
      const st = (state: JoinState) => {
        const x = j.states.find((y) => y.state === state && (state !== 'parted' || !y.forestalled));
        return x ? `${x.date}${x.forestalled ? '*' : x.afterRun ? '+' : ''}` : '-';
      };
      const at = j.atJoin ? `${j.atJoin.mm.map((d) => d.toFixed(0)).join(' and ')} (${j.atJoin.year})` : '-';
      const foot = j.foot.map((f) => `${f.plantId} ${mm(f.mm)}`).join(', ');
      out.push(`    ${r.label.padEnd(w)}${date(j.made).padStart(12)}${st('grown_over').padStart(12)}${st('merged_wood').padStart(13)}${st('shared_ring').padStart(13)}${st('parted').padStart(12)}${date(j.conducts).padStart(12)}   ${at.padEnd(16)}  ${foot}`);
    }
  }
  const cutIds = [...new Set(s.runs[0]!.cuts.map((c) => c.cutId))];
  const outcomeWords: Record<CutRead['outcome'], string> = { lives_on: 'lives on', dies: 'dies', nothing_done: 'nothing cut', after_run: 'after the run' };
  for (const cutId of cutIds) {
    const c0 = s.runs[0]!.cuts.find((c) => c.cutId === cutId)!;
    for (const joinId of c0.joins.map((j) => j.joinId)) {
      out.push('');
      out.push(`  cut "${cutId}" on ${c0.planned}, ${c0.plantId}, below join "${joinId}"`);
      out.push(`    ${''.padEnd(w)}${'conducts'.padStart(12)}${'cut after it'.padStart(14)}${'earliest safe'.padStart(15)}${'year'.padStart(6)}   what is above the cut`);
      for (const r of s.runs) {
        const c = r.cuts.find((x) => x.cutId === cutId)!;
        const j = c.joins.find((x) => x.joinId === joinId)!;
        out.push(`    ${r.label.padEnd(w)}${date(j.conducts).padStart(12)}${(j.after === null ? '-' : j.after ? 'yes' : 'no').padStart(14)}${date(j.safe?.date).padStart(15)}${(j.safe ? String(j.safe.year) : '-').padStart(6)}   ${outcomeWords[c.outcome]}`);
      }
    }
  }
  out.push('');
  out.push(`  A date marked + falls after the run ends; one marked * would have come, but a cut parted the join first. "At the join" is the last year's end the join stood; "at the foot" is each plant's thickest main stem on its own roots at the end ("none": off its roots, or dead).`);

  // the plain sentences, in the note's "if ..., then ..." form
  out.push('');
  out.push('IN PLAIN WORDS');
  const seasonsSay = (n: number | undefined) => (n === undefined ? '?' : `${n} season${n === 1 ? '' : 's'}`);
  for (const joinId of s.runs[0]!.joins.map((j) => j.joinId)) {
    const mid = runOf('as_modelled')?.joins.find((j) => j.joinId === joinId);
    const lo = runOf('seasons_low')?.joins.find((j) => j.joinId === joinId);
    const hi = runOf('seasons_high')?.joins.find((j) => j.joinId === joinId);
    const parts = runOf('parts')?.joins.find((j) => j.joinId === joinId);
    if (!mid?.made) {
      out.push(`  join "${joinId}": never made in the run, so nothing hangs on its figures here.`);
      continue;
    }
    const sayStates = (j: JoinRead | undefined) => (j?.ifTakes ? (['grown_over', 'merged_wood', 'shared_ring'] as const).map((st) => `${WORDS[st]} on ${j.ifTakes![st]}`).join(', ') : 'not made');
    const partedOn = (j: JoinRead | undefined) => j?.states.find((x) => x.state === 'parted')?.date ?? '-';
    const cutFirst = s.runs.filter((r) => r.joins.find((x) => x.joinId === joinId)?.states.some((x) => x.forestalled)).map((r) => r.label);
    const band = `if it grows over in ${seasonsSay(lo?.seasons?.grown_over)}, it is ${sayStates(lo)}; if in ${seasonsSay(hi?.seasons?.grown_over)}, ${sayStates(hi)}`;
    const said = mid.takes
      ? `${band}; on its own draw, ${sayStates(mid)}. If it does not take, it parts on ${partedOn(parts)}, when it would have grown over.`
      : `on its own draw it does not take, and parts on ${partedOn(mid)}, when it would have grown over; on the low end of its seasons that is ${lo?.ifTakes?.grown_over ?? '-'}, on the high end ${hi?.ifTakes?.grown_over ?? '-'}. Were it to take, ${band}; on its own seasons, ${sayStates(mid)}.`;
    out.push(`  join "${joinId}", made ${mid.made}: ${said}${cutFirst.length ? ` A planned cut parts it before its later states in: ${cutFirst.join('; ')}.` : ''}`);
  }
  for (const cutId of cutIds) {
    const c0 = s.runs[0]!.cuts.find((c) => c.cutId === cutId)!;
    for (const joinId of c0.joins.map((j) => j.joinId)) {
      const get = (id: string) => {
        const r = runOf(id);
        const c = r?.cuts.find((x) => x.cutId === cutId);
        return c ? { cut: c, join: c.joins.find((x) => x.joinId === joinId)!, read: r!.joins.find((x) => x.joinId === joinId) } : null;
      };
      // where on its draw the join does not take, the dates are what they would be were it to take
      const drawnTakes = get('as_modelled')?.read?.takes !== false;
      const safeSay = (x: ReturnType<typeof get>) => {
        const at = drawnTakes ? x?.join.safe : x?.join.safeIfTakes;
        return at ? `${drawnTakes ? 'can' : 'could'} come on ${at.date}, year ${at.year}` : 'has no safe date';
      };
      const lo = get('seasons_low');
      const hi = get('seasons_high');
      const mid = get('as_modelled');
      const early = get('conducts_earlier');
      const late = get('conducts_later');
      const parts = get('parts');
      const from = mid?.read?.conductsFrom ?? 'merged_wood';
      const n = (x: ReturnType<typeof get>) => seasonsSay(x?.read?.seasons?.[from]);
      const lands = s.runs.filter((r) => r.cuts.find((c) => c.cutId === cutId)?.outcome === 'lives_on').length;
      const sentence = [
        `  cut "${cutId}", planned ${c0.planned} (year ${yearOf(c0.planned, s.plantingYear)}), below join "${joinId}":`,
        ...(drawnTakes ? [] : [`on its own draw the join does not take, so no date is safe and the cut takes what is above it. Were it to take:`]),
        `if joins grow over in ${seasonsSay(lo?.read?.seasons?.grown_over)} (${WORDS[from]} in ${n(lo)}), the cut ${safeSay(lo)};`,
        `if in ${seasonsSay(hi?.read?.seasons?.grown_over)} (${WORDS[from]} in ${n(hi)}), it ${safeSay(hi)};`,
        `on the join's own ${drawnTakes ? 'draw' : 'seasons'}, it ${safeSay(mid)}.`,
        `If a join conducts from ${WORDS[EARLIER]}, it ${safeSay(early)}; if only from ${WORDS[LATER]}, it ${safeSay(late)}.`,
        ...(drawnTakes ? [] : ['(Each of these runs keeps the join not taking, as drawn: only the run that makes every join take shows the cut leaving what is above alive.)']),
        ...(drawnTakes ? [`If the join does not take, no date is safe, and the cut ${parts?.cut.outcome === 'dies' ? 'takes what is above it' : parts?.cut.outcome === 'lives_on' ? 'still leaves what is above alive, through another join' : `does: ${outcomeWords[parts?.cut.outcome ?? 'after_run']}`}.`] : []),
        `As planned, what is above lives on in ${lands} of ${s.runs.length} runs.`,
      ];
      out.push(sentence.join(' '));
    }
  }
  return out.join('\n');
}

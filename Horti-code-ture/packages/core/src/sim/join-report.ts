/**
 * The design report's account of joins between stems (docs/LIVING_STRUCTURE_JOINS.md, steps 2 and 3): a line per join
 * with its method, the day it was made and its state at the end of each year; where a tie that is not loosened in time
 * is narrower than a stem it holds; each planned bind the gardener never made, with how near the stems came; each cut
 * across a join that conducts, with what lives on through it and how the stems at the join thicken before and after;
 * and each cut that came before its join conducts, with the day it could safely have come.
 *
 * Every state given rests on provisional figures for the method (`join-model.ts`), and the report says so with each.
 */
import type { Calendar } from '../calendar.ts';
import type { JoinState } from '../vocab.ts';
import type { Simulation } from './engine.ts';
import { JOIN_STATES_AHEAD, conductsFromState, joinTiming } from './join-model.ts';
import { type Join, conductsFromDay, liesOnMember, stateOn, statesOf, tieBites } from './joins.ts';
import type { Alert } from './report.ts';

export interface JoinAccount {
  id: string;
  label: string;
  /** The two stems, as `<plant>/<stem>`. */
  stems: [string, string];
  how: Join['way']['how'];
  heldBy: Join['way']['heldBy'];
  bark: Join['way']['bark'];
  /** ISO date it was made. */
  made: string;
  /** Each state and the ISO date it begins, as far as the run goes. */
  states: { state: JoinState; date: string }[];
  /** The state at the end of each calendar year of the run from the bind on. */
  byYear: { year: number; state: JoinState }[];
  /** On the method's provisional range: the years in which each state could begin, earliest and latest. */
  band: { state: JoinState; years: [number, number] }[];
  /** Diameter of each stem at the join at each year's end, mm. */
  girth: { year: number; mm: [number, number] }[];
  /** `holdsMm`: the diameter of stem the tie holds without pressing (its loop), not the band's width. `framed`: it goes round the member the stems lie on too. */
  tie: { holdsMm: number; framed: boolean; on: string; loosened: { date: string; holdsMm: number }[]; off: string | null } | null;
  /** Year ends at which a stem was thicker than the tie on it holds. */
  bites: { year: number; stemMm: number; holdsMm: number }[];
  /** Always: the states rest on chosen figures, not on observation. */
  timings: 'provisional';
  /** ISO date it conducts from (merged wood, provisional), where it takes; absent where it never does. */
  conducts?: string;
  /** Cuts below it whose upper part lived on through it: the stem cut, what lives on, and the stems at the join by year. */
  cutsAcross?: CutAcross[];
}

export interface CutAcross {
  /** The gardener's event. */
  eventId: string;
  date: string;
  /** The stub that was cut, and the stem that lives on above it, which carries this join's end from then. */
  stub: string;
  livesOn: string;
  lengthM: number;
  /** Diameters of the two stems at the join, and one point below it on each, at the last year's end before the cut and each after, mm. */
  byYear: { year: number; atMm: [number, number]; belowMm: [number | null, number | null]; after: boolean }[];
}

export interface UnmadeBind {
  id: string;
  plants: [string, string];
  /** ISO date of the first visit and of the last. */
  first: string;
  last: string;
  visits: number;
  /** How near each plant's nearest stem came to the place on the last visit, m; null where it had none standing. */
  nearestM: [number | null, number | null];
  reachM: number;
}

const WORDS: Record<JoinState, string> = { held: 'held', grown_over: 'grown over', merged_wood: 'merged wood', shared_ring: 'a shared ring', parted: 'parted' };
const iso = (cal: Calendar, day: number) => cal.dateOf(day).iso;

/** The state at the end of a year, and how the states could fall on the method's range. */
function accountOf(sim: Simulation, j: Join): JoinAccount {
  const cal = sim.calendar;
  const lastDay = Math.max(0, sim.day);
  const { profile } = sim.scenario.taxa.get(j.taxonId)!;
  const made = cal.dateOf(j.day);
  const lastYear = cal.dateOf(lastDay).year;
  const byYear: JoinAccount['byYear'] = [];
  for (let y = made.year; y <= lastYear; y++) {
    const end = Math.min(lastDay, cal.dayOfYearDay(y + 1, 1) - 1);
    const s = stateOn(j, end);
    if (s) byYear.push({ year: y, state: s });
  }
  // a state n seasons after the bind begins in the year of that season's end; the first season is the bind's year if it was made before budburst
  const timing = joinTiming(j.way, j.taxonId);
  const firstSeason = cal.dateOf(j.stateDays.grown_over).year - j.seasons.grown_over + 1;
  const band = JOIN_STATES_AHEAD.map((s) => ({ state: s as JoinState, years: [firstSeason + timing.seasonsTo[s].value![0] - 1, firstSeason + timing.seasonsTo[s].value![1] - 1] as [number, number] }));
  const tie = j.tie
    ? { holdsMm: j.tie.holds[0]!.holdsMm, framed: liesOnMember(sim, j), on: iso(cal, j.tie.onDay), loosened: j.tie.holds.slice(1).filter((w) => w.day <= lastDay).map((w) => ({ date: iso(cal, w.day), holdsMm: w.holdsMm })), off: j.tie.offDay !== null && j.tie.offDay <= lastDay ? iso(cal, j.tie.offDay) : null }
    : null;
  const from = conductsFromState(sim.scenario);
  const conducts = conductsFromDay(j, from);
  const cutsAcross: CutAcross[] = sim.livedOn
    .filter((l) => l.through.includes(j.id))
    .map((l) => {
      const cutYear = cal.dateOf(l.day).year;
      const byYear = j.girth
        .filter((g) => g.year >= cutYear - 1)
        .map((g) => ({ year: g.year, atMm: g.mm, belowMm: j.below.find((b) => b.year === g.year)?.mm ?? ([null, null] as [null, null]), after: g.year >= cutYear }));
      return { eventId: l.eventId, date: iso(cal, l.day), stub: l.stubId, livesOn: l.upperId, lengthM: l.lengthM, byYear };
    });
  return {
    ...(conducts !== null ? { conducts: iso(cal, conducts) } : {}),
    ...(cutsAcross.length ? { cutsAcross } : {}),
    id: j.id,
    label: profile.names.label,
    stems: [j.ends[0].axisId, j.ends[1].axisId],
    how: j.way.how,
    heldBy: j.way.heldBy,
    bark: j.way.bark,
    made: made.iso,
    states: statesOf(j, lastDay).map((s) => ({ state: s.state, date: iso(cal, s.day) })),
    byYear,
    band,
    girth: j.girth,
    tie,
    bites: tieBites(j, cal),
    timings: 'provisional',
  };
}

/** The joins of a run, the binds never made, and what to keep in view about them. Null where the run planned no bind. */
export function joinReport(sim: Simulation): { joins: JoinAccount[]; unmade: UnmadeBind[]; alerts: Alert[] } | null {
  if (!sim.joins.size) return null;
  const cal = sim.calendar;
  const joins = sim.joins.joins.map((j) => accountOf(sim, j));
  const unmade: UnmadeBind[] = [...sim.joins.waiting.values()].map((w) => ({ id: w.plan.id, plants: w.plan.plants, first: iso(cal, w.firstDay), last: iso(cal, w.lastDay), visits: w.visits, nearestM: w.nearestM, reachM: w.plan.reachM }));
  const alerts: Alert[] = [];
  for (const a of joins) {
    for (const b of a.bites) {
      const later = a.tie!.loosened.find((l) => Number(l.date.slice(0, 4)) > b.year) ?? null;
      const off = a.tie!.off && Number(a.tie!.off.slice(0, 4)) > b.year ? a.tie!.off : null;
      const after = later ? `; it is loosened only on ${later.date}` : off ? `; it is taken off only on ${off}` : '; it is not loosened or taken off in the run';
      alerts.push({
        kind: 'tie_girdles',
        plantId: a.stems[0].split('/')[0]!,
        count: 1,
        text: `the tie of join "${a.id}", which holds stems up to ${b.holdsMm.toFixed(0)} mm, is tighter than the stem in it (${b.stemMm.toFixed(0)} mm) by the end of ${b.year}, and cuts into the bark from then${after}. Loosen it or take it off before ${b.year}'s growth; the run does not model the harm, it only warns`,
      });
    }
  }
  // a cut that took a join before it conducts: what was above would have lived on through it later
  const from = conductsFromState(sim.scenario);
  for (const j of sim.joins.joins) {
    if (j.partedDay === null || !j.partedBy) continue;
    const ev = sim.events.find((e) => e.eventId === j.partedBy);
    if (!ev) continue;
    const when = conductsFromDay(j, from);
    if (when !== null && when <= j.partedDay) continue;
    const state = stateOn(j, j.partedDay - 1) ?? 'held';
    const y = when === null ? 0 : cal.dateOf(when).year;
    const safe = when === null ? `on its draw this join did not take (it parted on ${iso(cal, j.stateDays.grown_over)}, when it would have grown over), so it never conducts, and no cut below it leaves what is above alive. Bind again, or keep this stem on its roots` : `it is ${WORDS[state]} that day and conducts only from ${iso(cal, when)} (when it is expected to reach merged wood, on provisional figures). Cut no sooner than that, in the dormant season of ${y} to ${y + 1}, and what is above lives on through the join`;
    alerts.push({ kind: 'cut_before_join_conducts', plantId: ev.plantId, count: 1, text: `the cut "${ev.eventId}" on ${ev.date} took join "${j.id}" with what was above it, which had no way down: ${safe}` });
  }
  for (const u of unmade) {
    const near = (id: string, m: number | null) => (m === null ? `${id} had no stem standing` : `${id}'s nearest stem was ${m.toFixed(2)} m from the place`);
    alerts.push({ kind: 'bind_not_made', plantId: u.plants[0], count: 1, text: `the planned bind "${u.id}" was never made: on ${u.visits} visit${u.visits === 1 ? '' : 's'} from ${u.first} to ${u.last} the stems did not both reach it. On the last, ${near(u.plants[0], u.nearestM[0])} and ${near(u.plants[1], u.nearestM[1])}, and the reach is ${u.reachM.toFixed(2)} m` });
  }
  return { joins, unmade, alerts };
}

/** The joins as lines of the plain-text report. */
export function formatJoins(r: { joins: JoinAccount[]; unmade: UnmadeBind[] }): string[] {
  const out: string[] = [];
  out.push('JOINS between stems: every state below rests on figures chosen for the method, not on observation. Nobody has counted how many seasons a join takes, or how many take. A join is taken to conduct from merged wood, also a choice: from then a cut below it leaves what is above alive, fed through it, and before then the cut takes what is above');
  for (const a of r.joins) {
    out.push(`  ${a.id}: ${a.stems[0]} to ${a.stems[1]} (${a.label}), ${a.how.replace('_', ' ')}, ${a.heldBy}, bark ${a.bark}; bound on ${a.made}`);
    out.push(`    at the end of each year: ${a.byYear.map((y) => `${y.year} ${WORDS[y.state]}`).join(', ')}`);
    out.push(`    each state from: ${a.states.map((s) => `${WORDS[s.state]} ${s.date}`).join('; ')}`);
    out.push(`    on the method's range, if it takes: ${a.band.map((b) => `${WORDS[b.state]} in ${b.years[0] === b.years[1] ? b.years[0] : `${b.years[0]} to ${b.years[1]}`}`).join(', ')}`);
    if (a.tie) {
      const loosened = a.tie.loosened.map((l) => `loosened to hold stems up to ${l.holdsMm.toFixed(0)} mm on ${l.date}`);
      const framed = a.tie.framed ? `, round the stems and the member they lie on (it also holds the ${a.how === 'crossed' ? 'crossing' : 'pair'} to the frame)` : '';
      out.push(`    tie holding stems up to ${a.tie.holdsMm.toFixed(0)} mm${framed}, put on ${a.tie.on}${loosened.length ? `, ${loosened.join(', ')}` : ''}${a.tie.off ? `, taken off ${a.tie.off}` : ', still on at the end of the run'}${a.bites.length ? `; tighter than the stem by the end of ${a.bites[0]!.year}` : ''}`);
    }
    if (a.conducts) out.push(`    conducts from ${a.conducts}`);
    if (a.girth.length) {
      const g = a.girth[a.girth.length - 1]!;
      out.push(`    stems at the join at the end of ${g.year}: ${g.mm.map((d) => `${d.toFixed(0)} mm`).join(' and ')}`);
    }
    const mm = (d: number | null) => (d === null ? 'none' : d.toFixed(0));
    for (const c of a.cutsAcross ?? []) {
      out.push(`    cut ${c.date} through ${c.stub} below the join (${c.eventId}): what was above, ${c.lengthM.toFixed(2)} m of stem, lives on as ${c.livesOn}, fed through this join`);
      out.push(`      stems at the join, mm, ${a.stems.join(' and ')}: ${c.byYear.map((y) => `${y.year} ${mm(y.atMm[0])} and ${mm(y.atMm[1])}${y.after ? '' : ' (before the cut)'}`).join('; ')}`);
      out.push(`      one point below the join on each: ${c.byYear.map((y) => `${y.year} ${mm(y.belowMm[0])} and ${mm(y.belowMm[1])}${y.after ? '' : ' (before the cut)'}`).join('; ')}`);
    }
  }
  for (const u of r.unmade) out.push(`  ${u.id}: planned between ${u.plants[0]} and ${u.plants[1]}, never made (under TO KEEP IN VIEW)`);
  return out;
}

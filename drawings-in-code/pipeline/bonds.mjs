// The design's bonds: read from a structure folder, grown, and each reported against its plan.
//   npm run bonds -- <structure folder> [--planting-year=2027] [--seed=7] [--out=<folder>] [--no-drawing]
// Reads  <structure folder>/structure.json and centrelines.json (a frozen snapshot in ../releases, or a working copy)
// Writes scenes/<structure name>/bonds/  bower.json, planting.json   what the simulator was given
//                                        bonds.txt, bonds.json      the report: a line for each step of each bond's plan
//                                        plan-and-prediction.png    a chart of each bond's plan against its predicted band
//                                        still-*.png, bonds-<id>.png   the grown structure at a bond's phase, beside the chart
//
// Horti-code-ture/docs/LIVING_STRUCTURE_JOINS.md, build order step 4. The building side plans each bond as a ladder of
// states by phase (held by y0, grown over by y5, tested by y10); the plant simulator predicts the states a bind passes
// through, on provisional timings. This sets the two side by side:
//
//   for each step of each bond's plan  the planned state and phase, and the predicted state at that phase's year as a
//                                      band: every join at the low end of its seasons, on its own draw, at the high
//                                      end; and whether it takes at all
//   for each living member             its thickness at each phase, at its foot and at its bonds, as a band between the
//                                      low and the high end of the growth models' extension, against the `counts` the
//                                      structure gives
//
// and says plainly where the plan and the prediction part. Nothing about plants is written here: every figure is the
// simulator's or the structure's, and is said with its standing.

import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, join, resolve, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { PLANTING_YEAR_ASSUMED, entryLinesOf, phaseYears, simulatorInputs, stemsOf } from './structure.mjs';
import { eyesOf, hidesOf } from './hides.mjs';
import { coverKey, coverNow, fallsIn, simulatorSaid, stemsNow, supportsOf, whatTookIt } from './cover.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '..');

/**
 * Minutes between the rays a place's afternoon shade is counted by (one ray from its middle towards the sun each step).
 * The library's sun path steps 20 minutes by default: 18 rays an afternoon, each ray 1/18 of the figure, too coarse for
 * timber 150 mm round (on the third designer's arbour, 11% by 18 rays where 2-minute rays give about 16%). A counting
 * choice, not a figure about plants; the cost is a ray more per segment of timber, wire and stem.
 */
export const AFTERNOON_STEP_MIN = 2;

/** The simulator's modules this reads, from the Horti-code-ture folder beside this one or HORTI_DIR. */
export async function openSimulator(dir = process.env.HORTI_DIR ?? resolve(root, '../Horti-code-ture')) {
  const core = (file) => import(pathToFileURL(resolve(dir, 'packages/core/src', file)).href);
  const [planting, description, load, joinSens, growthSens, joinModel, engine, render, view, lightModel, sun] = await Promise.all([
    core('sim/planting.ts'),
    core('bower/description.ts'),
    core('node/load-taxa.ts'),
    core('sim/join-sensitivity.ts'),
    core('sim/growth-sensitivity.ts'),
    core('sim/join-model.ts'),
    core('sim/engine.ts'),
    core('sim/render-data.ts'),
    core('sim/view.ts'),
    core('light/model.ts'),
    core('light/sun.ts'),
  ]);
  return { dir, planting, description, load, joinSens, growthSens, joinModel, engine, render, view, lightModel, sun };
}

// --- reading the runs ------------------------------------------------------------------------

const WORDS = { planned: 'planned', held: 'held', grown_over: 'grown over', merged_wood: 'merged wood', shared_ring: 'a shared ring', parted: 'parted', tested: 'tested', none: 'not yet bound' };
const RANK = { held: 1, grown_over: 2, merged_wood: 3, shared_ring: 4 };
const AHEAD = ['grown_over', 'merged_wood', 'shared_ring'];

/**
 * The calendar of phases. Phase year n is n growing seasons after planting, read on the day of the year the plants
 * went in, n years on: in the dormant season, after the n-th season's growth and before the next. Phase 0 is the
 * planting day itself.
 */
export function phaseCalendar(plantingYear, plantingDay) {
  const dayOf = (n) => `${plantingYear + n}-${plantingDay}`;
  /** The first phase by which a date has come. */
  const phaseOf = (iso) => {
    const y = Number(iso.slice(0, 4));
    return Math.max(0, y - plantingYear + (iso.slice(5) > plantingDay ? 1 : 0));
  };
  return { dayOf, phaseOf, plantingYear, plantingDay };
}

/** A join's state on a day, in one run: the last of its states to have begun by then, or `none` before it is made. */
export function stateOn(read, iso) {
  if (!read?.made || read.made > iso) return 'none';
  const begun = read.states.filter((s) => !s.forestalled && s.date <= iso);
  return begun.length ? begun[begun.length - 1].state : 'none';
}

/** The day a join would reach a state were it to take, in one run; null where it is never made. */
function dayIfTakes(read, state) {
  if (!read?.made) return null;
  if (state === 'held') return read.made;
  return read.ifTakes?.[state] ?? null;
}

const span = (xs) => {
  const lo = Math.min(...xs);
  const hi = Math.max(...xs);
  return lo === hi ? `${lo}` : `${lo} to ${hi}`;
};

/**
 * One step of a bond's plan against the runs. `runs` are the join sensitivity's, by id. Gives the predicted state at
 * the step's phase in each run, the phase each timing reaches the planned state, and the verdict.
 */
export function stepAgainstRuns(step, phase, runs, joinId, cal, share) {
  const read = (id) => runs[id]?.joins.find((j) => j.joinId === joinId) ?? null;
  const mid = read('as_modelled');
  const day = cal.dayOf(phase);
  const at = { low: stateOn(read('seasons_low'), day), as_modelled: stateOn(mid, day), high: stateOn(read('seasons_high'), day), takes: stateOn(read('takes'), day), parts: stateOn(read('parts'), day) };
  const out = { state: step.state, by: step.by, year: phase, at, verdict: null, reached: null, words: '' };
  const planned = `planned ${WORDS[step.state]} by year ${phase} (${step.by})`;
  const partsYear = (() => {
    const p = read('parts')?.states.find((s) => s.state === 'parted' && !s.forestalled);
    return p ? cal.phaseOf(p.date) : null;
  })();
  const takesWords = `Whether it takes at all is a provisional share (${share.value}, chosen between ${share.range[0]} and ${share.range[1]}): ${mid?.takes === false ? 'on its own draw it does not take, and' : 'if it does not,'} it parts in year ${partsYear ?? '?'}`;

  if (step.state === 'planned') {
    out.verdict = 'nothing_to_predict';
    out.words = `${planned}: drawn only, so there is nothing to predict.`;
    return out;
  }
  if (step.state === 'tested') {
    out.verdict = 'not_predicted';
    const reach = AHEAD.map((s) => {
      const ys = ['seasons_low', 'as_modelled', 'seasons_high'].map((id) => dayIfTakes(read(id), s)).filter(Boolean).map(cal.phaseOf);
      return ys.length ? `${WORDS[s]} by year ${span([ys[0], ys[2] ?? ys.at(-1)])} (${ys[1]} as modelled)` : null;
    }).filter(Boolean);
    out.words = `${planned}: the simulator does not predict tests. Where it takes, it predicts ${reach.join(', ')}; at year ${phase}, ${bandWords(at)}.`;
    return out;
  }
  if (step.state === 'parted') {
    out.verdict = 'not_predicted';
    out.words = `${planned}: the simulator parts a join only where it does not take, or where a cut takes a stem. At year ${phase}, ${bandWords(at)}. ${takesWords}.`;
    return out;
  }
  // held, grown_over: when each timing reaches it, were the join to take
  const timings = ['seasons_low', 'as_modelled', 'seasons_high'].map((id) => dayIfTakes(read(id), step.state));
  if (timings.some((d) => d === null)) {
    out.verdict = 'behind';
    out.words = `${planned}; never bound in the run: the two stems did not come within reach of the place by the end of it. So running behind in every case.`;
    return out;
  }
  const years = timings.map(cal.phaseOf);
  out.reached = { low: years[0], as_modelled: years[1], high: years[2] };
  const early = Math.min(...years);
  const late = Math.max(...years);
  out.verdict = late <= phase ? 'on_time' : early > phase ? 'behind' : 'depends';
  const when = step.state === 'held' ? `bound in year ${years[1]} (on ${timings[1]})` : `${WORDS[step.state]} by year ${span([early, late])} (${years[1]} as modelled)`;
  const so =
    out.verdict === 'on_time'
      ? `on time in every case${step.state === 'held' ? '' : ' where it takes'}`
      : out.verdict === 'behind'
        ? 'running behind in every case'
        : `on time only if joins are as quick as ${years.filter((y) => y <= phase).length === 1 ? 'the low end of their seasons' : 'as modelled'}; behind at the high end`;
  out.words = `${planned}; predicted ${when}, so ${so}.${step.state === 'held' ? '' : ` ${takesWords}, and is never ${WORDS[step.state]}.`}`;
  return out;
}

/** A state at a phase across the timings, in words. */
function bandWords(at) {
  const t = [at.low, at.as_modelled, at.high];
  const same = t.every((s) => s === t[0]);
  const timing = same ? `${WORDS[t[0]]} in every timing` : `${WORDS[at.low]} at the low end of the seasons, ${WORDS[at.as_modelled]} as modelled, ${WORDS[at.high]} at the high end`;
  return `${timing}; ${at.parts === 'parted' ? 'parted' : WORDS[at.parts]} if it does not take`;
}

// --- the report -------------------------------------------------------------------------------

const r0 = (x) => Math.round(x);
const r1 = (x) => Math.round(x * 10) / 10;

/** Grow a structure folder's bonds and set each against its plan. */
export async function bondsReport(folder, { plantingYear = PLANTING_YEAR_ASSUMED, seed = 7, sim = null, onRun = () => {} } = {}) {
  const of = stateOf(folder); // before anything is read: the state it is grown from
  const S = sim ?? (await openSimulator());
  const inputs = await simulatorInputs(folder, { plantingYear, horti: S.planting, description: S.description });
  const { structure } = inputs.read;
  const cal = phaseCalendar(plantingYear, S.planting.PLANTING_DAY);
  const years = phaseYears(structure);
  const bonds = inputs.bonds;
  const living = structure.living_members ?? [];
  const phaseOfId = (id) => years.get(id);
  const asked = [...bonds.flatMap((b) => (b.bond.plan ?? []).map((s) => phaseOfId(s.by))), ...living.map((m) => phaseOfId(m.counts?.by)).filter((y) => y !== undefined), ...(structure.phases ?? []).map((p) => p.year)];
  const lastPhase = Math.max(1, ...asked);
  const until = `${plantingYear + lastPhase - 1}-12-31`;

  const design = S.description.readBower(inputs.bower, `${structure.name} (converted)`);
  const plan = S.planting.parsePlantingPlan(inputs.plan, `${structure.name} planting (converted)`);
  const library = S.load.loadGrowable(resolve(S.dir, 'species'), { band: null });
  const make = (taxa) => S.planting.plantingOn(design.bower, plan, { taxa, plantingYear, years: lastPhase, seed });

  // the join assumptions at the ends of their ranges, and the growth models at the ends of theirs
  const joins = S.joinSens.joinSensitivity(make, library, until, undefined, (r) => onRun(`join run: ${r.label}`));
  const runs = Object.fromEntries(joins.runs.map((r) => [r.id, r]));
  const asModelled = S.joinSens.JOIN_SETTINGS.filter((s) => s.id === 'as_modelled');
  const growth = {};
  for (const end of ['low', 'high']) {
    const g = S.joinSens.joinSensitivity(make, S.growthSens.taxaAtBandEnd(library, end), until, asModelled, () => onRun(`growth run: every plant at the ${end} end of its extension`));
    growth[end] = g.runs[0] ?? null;
  }
  growth.as_modelled = runs.as_modelled ?? null;
  // with no stems bound the join runs grow nothing, so the planting is grown plainly instead: as modelled and at each
  // end of its growth models' extension, the library's own Simulation run to each year's end as joinSensitivity runs it
  const trainedPlan = inputs.plan.plants.some((p) => p.train);
  const plain = !joins.runs.length && trainedPlan ? {} : null;
  let geometrySim = null; // the run as modelled, kept for what it hides
  let asModelledFeet = null; // its feet by year, where it is run for that alone
  // how much of each support a plant is given to climb the grown stems cover, at the end of each phase's year, in each
  // run that grows the planting plainly (pipeline/cover.mjs)
  const supports = supportsOf(structure, inputs.read.centrelines);
  const coverPhases = (structure.phases ?? []).filter((p) => p.year > 0 && p.year <= lastPhase);
  const coverRuns = { low: null, as_modelled: null, high: null };
  const coverFalls = [];
  // what the simulator said of each climber that bears on its cover, in each run whose cover is measured (cover.mjs simulatorSaid)
  const said = { low: null, as_modelled: null, high: null };
  const climberIds = (structure.plants ?? []).filter((p) => Array.isArray(p.climbs) && p.climbs.length).map((p) => p.id);
  // the grown stems of the run as modelled, read at the very instant its cover is (cover.mjs stemsNow), for stems.json
  const stemPhases = [];
  const measureCover = (end) => {
    if (!supports.size || !coverPhases.length) return undefined;
    const byPhase = {};
    coverRuns[end] = byPhase;
    return (sim, year) => {
      for (const p of coverPhases.filter((x) => plantingYear + x.year - 1 === year)) {
        byPhase[p.id] = { day: sim.day, cover: coverNow(sim, supports) };
        if (end !== 'as_modelled') continue;
        const stems = stemsNow(sim);
        stemPhases.push({ phase: p.id, year: p.year, day: sim.day, counts: { stems: stems.length, points: stems.reduce((n, s) => n + s.points.length, 0) }, stems });
      }
    };
  };
  /** Each fall in a run's cover from one phase to the next, with what the simulator did then to the plants it is of. */
  const fallsOf = (end, sim) => {
    for (const f of fallsIn(end, coverPhases, coverRuns[end] ?? {})) {
      const [a, b] = [coverRuns[end][f.from_phase].day, coverRuns[end][f.phase].day];
      const who = f.plant ? [f.plant] : supports.get(f.support).plants;
      const why = [...new Set(who.flatMap((pid) => whatTookIt(sim, pid, a, b).map((w) => (f.plant ? w : `${pid}: ${w}`))))];
      coverFalls.push({ ...f, why: why.length ? why : ['the simulator records nothing that took stem away'] });
    }
  };
  if (plain) {
    for (const end of ['as_modelled', 'low', 'high']) {
      const one = new S.engine.Simulation(make(end === 'as_modelled' ? library : S.growthSens.taxaAtBandEnd(library, end)));
      if (end === 'as_modelled') geometrySim = one;
      plain[end] = feetByYear(one, plantingYear, until, measureCover(end));
      if (coverRuns[end]) fallsOf(end, one);
      if (coverRuns[end]) said[end] = simulatorSaid(one, plantingYear, climberIds);
      onRun(`plain run (no stems are bound, so no join is asked): ${end === 'as_modelled' ? 'as modelled' : `every plant at the ${end} end of its extension`}`);
    }
  }
  const nothingGrown = whyNothingGrown(joins.runs.length + (plain ? 1 : 0), bonds, trainedPlan);

  const plants = new Map((structure.plants ?? []).map((p) => [p.id, p]));
  const taxonName = (id) => {
    const t = library.get(id);
    return t ? (t.profile.names.common?.[0]?.toLowerCase() ?? t.profile.names.label) : id;
  };
  const thickeningStanding = (taxonId) => {
    const t = library.get(taxonId);
    const st = [...new Set(Object.entries(t?.model.params ?? {}).filter(([k]) => k.startsWith('thickening.')).map(([, v]) => v.status))];
    return st.length ? st.join(', ') : 'unknown';
  };

  // each bond
  const bondRows = bonds.map((b) => {
    const { bond } = b;
    const row = { id: bond.id, ends: bond.joins, how: bond.how, heldBy: bond.held_by, bark: bond.bark, gapMm: bond.gap_mm ?? null, gapUnknown: bond.gap_unknown ?? null, angleDeg: bond.angle_deg ?? null, grown: b.grown };
    if (!b.grown) return { ...row, notGrown: b.notGrown, steps: [] };
    const way = { how: bond.how ?? 'crossed', heldBy: bond.held_by ?? 'tied', bark: bond.bark ?? 'left' };
    const timing = S.joinModel.joinTiming(way, plants.get(b.plants[0])?.taxon);
    const share = { value: timing.shareTaken.value, range: timing.shareTaken.range, status: timing.shareTaken.status };
    const seasonsTo = Object.fromEntries(AHEAD.map((s) => [s, { value: timing.seasonsTo[s].value, status: timing.seasonsTo[s].status }]));
    const mid = runs.as_modelled?.joins.find((j) => j.joinId === bond.id);
    const steps = (bond.plan ?? []).map((step) => stepAgainstRuns(step, phaseOfId(step.by), runs, bond.id, cal, share));
    const byPhase = (structure.phases ?? []).map((p) => {
      const day = cal.dayOf(p.year);
      const st = (id) => stateOn(runs[id]?.joins.find((j) => j.joinId === bond.id), day);
      return { phase: p.id, year: p.year, low: st('seasons_low'), as_modelled: st('as_modelled'), high: st('seasons_high'), parts: st('parts') };
    });
    // the phase year each state begins in, were the join to take, at each end of the seasons and on its own draw
    const reached = Object.fromEntries(
      ['held', ...AHEAD].map((state) => {
        const at = (id) => {
          const d = dayIfTakes(runs[id]?.joins.find((j) => j.joinId === bond.id), state);
          return d ? cal.phaseOf(d) : null;
        };
        return [state, { low: at('seasons_low'), as_modelled: at('as_modelled'), high: at('seasons_high') }];
      }),
    );
    // the room between the two barks at the bind, on the day and at each year's end, as the simulator has the stems
    const gaps = (mid?.girth ?? []).map((g) => ({ year: g.year - plantingYear + 1, mm: g.gapMm }));
    const touch = gaps.find((g) => g.mm <= 0)?.year ?? null;
    return { ...row, plants: b.plants, at: b.at, made: mid?.made ?? null, madeMm: mid?.madeMm ?? null, madeGapMm: mid?.madeGapMm ?? null, gaps, touchesBy: touch, takes: mid?.takes ?? null, share, seasonsTo, steps, byPhase, reached };
  });

  // each living member's thickness by phase: at its plant's foot, and at each bond it is an end of
  // a member's own stem, as the simulator numbers a plant's led stems (structure.mjs stemsOf: lead i, stem k, from 0), or null
  const stemOf = (m) => stemsOf(structure, inputs.read.centrelines, m.plant).find((x) => x.members.includes(m.id)) ?? null;
  const stemsOfPlant = (plantId) => living.filter((x) => x.plant === plantId && !(x.after && living.find((y) => y.id === x.after)?.plant === plantId)).length;
  // a join run's foot for a plant at a year's end: { plantId, mm (the plant's thickest), stems?: [{ lead, stem, mm }] }
  // (join-sensitivity.ts: `stems` only for a plant with led stems, each its own, null where cut away or dead at the foot)
  const footEntry = (run, plantId, year) => run?.joins.flatMap((j) => j.footByYear).find((y) => y.year === year)?.foot.find((f) => f.plantId === plantId) ?? null;
  /** A member's foot from a join run's entry: its own stem's where the run gives stems, else the plant's thickest. */
  const memberFoot = (entry, st) => {
    if (!entry) return { v: null, own: false, gone: false };
    if (st && Array.isArray(entry.stems)) {
      const e = entry.stems.find((x) => x.lead === st.lead && x.stem === st.stem);
      if (e) return { v: e.mm ?? null, own: true, gone: e.mm === null };
    }
    return { v: entry.mm ?? null, own: false, gone: false };
  };
  /** A member's foot from a plain run at a year: its own stem's (the engine's axis.led), else the plant's thickest. */
  const plainMemberFoot = (run, m, st, year) => {
    const at = run.get(year)?.get(m.plant);
    if (!at) return { v: null, own: !!st, gone: false };
    if (st) {
      const v = at.stems.get(`${st.lead}:${st.stem}`);
      return { v: v ?? null, own: true, gone: at.plant !== null && v === undefined };
    }
    return { v: at.plant, own: false, gone: false };
  };
  /** A member's foot band at a year, and whether it is its own stem's and whether that stem is cut away or dead at the foot. */
  const footBand = (m, year) => {
    const st = stemOf(m);
    const get = (run) => (plain ? plainMemberFoot(run, m, st, year) : memberFoot(footEntry(run, m.plant, year), st));
    if (plain) {
      const mid = get(plain.as_modelled);
      return { band: { low: get(plain.low).v, as_modelled: mid.v, high: get(plain.high).v, joinRuns: null }, own: mid.own, gone: mid.gone };
    }
    const mid = get(growth.as_modelled);
    const joinsBand = joins.runs.map((r) => get(r).v).filter((x) => x !== null);
    return { band: { low: get(growth.low).v, as_modelled: mid.v, high: get(growth.high).v, joinRuns: joinsBand.length ? [Math.min(...joinsBand), Math.max(...joinsBand)] : null }, own: mid.own, gone: mid.gone };
  };
  const girthAt = (run, joinId, end, year) => run?.joins.find((j) => j.joinId === joinId)?.girth.find((g) => g.year === year)?.mm[end] ?? null;
  const band = (get) => {
    const g = { low: get(growth.low), as_modelled: get(growth.as_modelled), high: get(growth.high) };
    const joinsBand = joins.runs.map(get).filter((x) => x !== null);
    return { ...g, joinRuns: joinsBand.length ? [Math.min(...joinsBand), Math.max(...joinsBand)] : null };
  };
  const memberRows = living.map((m) => {
    const plant = plants.get(m.plant);
    const ofBonds = bondRows.filter((b) => b.grown && b.ends.some((e) => e.living === m.id)).map((b) => ({ id: b.id, end: b.ends.findIndex((e) => e.living === m.id) }));
    const seen = [];
    const phases = (structure.phases ?? []).map((p) => {
      if (p.year === 0) return { phase: p.id, year: 0, foot: null, bonds: [] };
      const year = plantingYear + p.year - 1;
      const f = footBand(m, year);
      seen.push(f);
      return { phase: p.id, year: p.year, foot: f.band, ...(f.gone ? { footGone: true } : {}), bonds: ofBonds.map((o) => ({ id: o.id, ...band((run) => girthAt(run, o.id, o.end, year)) })) };
    });
    const byYear = Array.from({ length: lastPhase }, (_, i) => i + 1).map((n) => {
      const year = plantingYear + n - 1;
      const f = footBand(m, year);
      seen.push(f);
      return { year: n, foot: f.band, ...(f.gone ? { footGone: true } : {}), bonds: ofBonds.map((o) => ({ id: o.id, ...band((run) => girthAt(run, o.id, o.end, year)) })) };
    });
    const counts = m.counts ? { mm: m.counts.diameter_mm, by: m.counts.by, year: phaseOfId(m.counts.by), standing: m.counts.standing } : null;
    const handed = inputs.plan.plants.find((x) => x.plantId === m.plant)?.stock?.diameterMm ?? null;
    // whose foot the figures are: this stem's own, where the run gives each led stem's; else the plant's thickest
    const n = stemsOfPlant(m.plant);
    const footIs = seen.some((f) => f.own) || n <= 1 ? { footIs: 'stem', footOf: 1 } : { footIs: 'plant', footOf: n };
    return { id: m.id, plant: m.plant, taxon: plant?.taxon, along: m.along, ...footIs, stock: plant?.stock ?? null, stockTaken: handed !== null, counts, thickeningStanding: thickeningStanding(plant?.taxon), bonds: ofBonds, phases, byYear, madeMm: ofBonds.map((o) => bondRows.find((b) => b.id === o.id)?.madeMm?.[o.end] ?? null) };
  });

  const report = {
    schema: 'drawings-in-code.bonds/1',
    structure: structure.name,
    folder: relativeTo(folder),
    of,
    plantingYear,
    plantingYearStanding: { status: 'assumed', source: plantingYear === PLANTING_YEAR_ASSUMED ? `the growth run's default (pipeline/structure.mjs PLANTING_YEAR_ASSUMED): the structure gives no planting date` : 'given on the command line: the structure gives no planting date' },
    plantingDay: S.planting.PLANTING_DAY,
    seed,
    until,
    simulator: simulatorCommit(S.dir),
    conversionNotes: inputs.notes,
    ...(nothingGrown ? { grown: false, nothingGrown } : { grown: true }),
    ...(plain ? { grownWith: 'plain', noJoinAsked: 'No join was asked: no stems are bound, so the planting was grown plainly, as modelled and at each end of the extension its growth models give.' } : { grownWith: 'joins' }),
    bonds: bondRows,
    members: memberRows,
    names: Object.fromEntries([...plants.values()].map((p) => [p.id, taxonName(p.taxon)])),
  };
  // what the grown planting hides of each neighbour, and how much of a midsummer afternoon each place is shaded with
  // its leaves: from the run as modelled, sampled at midsummer and midwinter of each phase (pipeline/hides.mjs)
  const wantHides = eyesOf(structure).length && phaseYears(structure).size && S.render?.toRenderData;
  // with stems bound, the join runs keep no geometry: the cover is measured in the one run as modelled, the one kept
  // for what the planting hides, made for the cover alone where nothing is hidden
  if (!plain && !geometrySim && !nothingGrown && supports.size && coverPhases.length) {
    geometrySim = new S.engine.Simulation(make(library));
    const feet = feetByYear(geometrySim, plantingYear, until, measureCover('as_modelled'));
    if (wantHides) asModelledFeet = feet;
    fallsOf('as_modelled', geometrySim);
    said.as_modelled = simulatorSaid(geometrySim, plantingYear, climberIds);
    onRun(wantHides ? 'a run as modelled, kept for what it hides and what it covers' : 'a run as modelled, for what it covers');
  }
  if (wantHides) {
    if (!geometrySim) {
      geometrySim = new S.engine.Simulation(make(library));
      asModelledFeet = feetByYear(geometrySim, plantingYear, until); // run to the same end, a year at a time, keeping each plant's foot
      onRun('a run as modelled, kept for what it hides');
    }
    const growth = S.render.toRenderData(geometrySim);
    const start = Date.parse(`${growth.start}T00:00:00Z`);
    const lat = structure.site?.latitude_deg;
    const north = typeof structure.site?.north_deg === 'number' ? structure.site.north_deg : 0;
    const bearingDeg = (360 - (north % 360)) % 360;
    const afternoonSun = typeof lat === 'number' ? S.sun.sunPath({ latitudeDeg: lat, bearingDeg }, S.sun.MID_MONTH_DOY[lat >= 0 ? 5 : 11], AFTERNOON_STEP_MIN).filter((x) => x.hour >= 12 && x.hour < 18) : [];
    report.hides = {
      afternoon_sun: { rays: afternoonSun.length, step_min: AFTERNOON_STEP_MIN },
      ...hidesOf({ structure, centrelines: inputs.read.centrelines, growth, dayOf: (iso) => Math.round((Date.parse(`${iso}T00:00:00Z`) - start) / 86_400_000), yearOfPhase: (n) => plantingYear + n - 1, afternoonSun, silhouette: S.view.leafSilhouetteAreaM2, projection: S.lightModel.LIGHT_MODEL.leafProjection.value }),
      run: 'as modelled',
      seed,
      leafProjection: S.lightModel.LIGHT_MODEL.leafProjection,
      latitude_deg: typeof lat === 'number' ? lat : null,
    };
  }
  // each plant's foot at the end of each phase's year, trained or not, for what its stems hold (table/gives.mjs carbon)
  const plantFoot = (run, id, year) => run?.get(year)?.get(id)?.plant ?? null;
  const footRuns = plain
    ? { ...plain, from: 'the plain runs: as modelled and at each end of the extension its growth models give' }
    : asModelledFeet ? { low: null, as_modelled: asModelledFeet, high: null, from: 'one run as modelled, the one kept for what the planting hides' } : null;
  if (footRuns) {
    report.feet = {
      from: footRuns.from,
      what: "each plant's thickest main stem on its own roots, at its foot, mm, at the end of the phase's year (join-sensitivity.ts footOf); null where it is dead or cut away",
      plants: Object.fromEntries([...plants.keys()].map((id) => [id, (structure.phases ?? []).filter((p) => p.year > 0).map((p) => {
        const year = plantingYear + p.year - 1;
        return { phase: p.id, year: p.year, low: plantFoot(footRuns.low, id, year), as_modelled: plantFoot(footRuns.as_modelled, id, year), high: plantFoot(footRuns.high, id, year) };
      })])),
    };
  }
  // how much of each support a plant is given to climb the grown stems cover, by phase (pipeline/cover.mjs)
  if (Object.values(coverRuns).some(Boolean)) {
    const climbers = (structure.plants ?? []).filter((p) => Array.isArray(p.climbs) && p.climbs.length);
    const bedsOf = new Set(climbers.map((p) => p.bed));
    // what the simulator was not given that bears on it: the conversion's notes of the plants that climb and their beds
    const notGiven = inputs.notes.filter((n) => climbers.some((p) => n.startsWith(`${p.id} `) || n.startsWith(`${p.id}'s `) || n.startsWith(`${p.id}: `)) || [...bedsOf].some((b) => n.startsWith(`${b} is `)));
    report.cover = coverKey({
      supports,
      phases: coverPhases,
      measured: coverRuns,
      from: plain ? 'the plain runs: as modelled and at each end of the extension its growth models give' : 'one run as modelled (stems are bound, and the join runs keep no geometry), so low and high are not measured',
      notGiven,
      falls: coverFalls,
      unled: inputs.unled ?? {},
    });
    report.simulator_said = {
      what: "what the simulator said of each plant that climbs, that bears on its cover: its own notes (engine decisions) of a stem that found no way on or was not tied on (no_route) and of a stem that stopped (stopped), folded where their words are the same but for figures, with how many notes and stems, the first and last year (year 1 the planting year), the supports at the place named, and the engine's words of the first and last note. what: full_of_stems (a support already carries as many stems as the arriving plant's growth model lets share it, architecture.maxStemsPerRoute or maxStemsPerPrimaryMember), crowded_off (a shoot gave up its place to the framework), no_way_on, not_tied, stopped",
      runs: said,
    };
  }
  report.parting = partings(report);
  return { report, text: formatBonds(report), inputs, stems: stemsFile(of, stemPhases) };
}

/**
 * stems.json: the grown stems of the run as modelled at each phase its cover is read at, for the table's page to draw
 * in 3D. One entry a phase, read at the same instant as bonds.json's cover figures; metres in the design's own frame.
 */
export function stemsFile(of, phases) {
  return {
    what: `The grown stems of the run as modelled, at the end of each phase's year, read at the same instant as the cover figures in bonds.json: each stem standing then, as a line of points from its base, metres in the design's own x, y and z (a point is where the stem touches its support, or its middle where it stands free), rounded to 0.01 m; order 0 is a stem from the bed, 1 a side shoot off it, and so on (the simulator's own count).${phases.length ? '' : ' No phase is given: the run read no cover, because no plant is given a support to climb or the structure names no phase after planting.'}`,
    of,
    run: 'as_modelled',
    frame: 'design',
    not_drawn: ['the low and high runs', 'thickness', 'leaves'],
    phases,
  };
}

/** stems.json's text: one stem a line, so it is read by eye and compared line by line. JSON all the same. */
export function stemsText(file) {
  const { phases, ...head } = file;
  const top = JSON.stringify(head, null, 1).replace(/\n}$/, '');
  const phase = ({ stems, ...p }) => {
    const body = stems.map((s) => `   ${JSON.stringify(s)}`).join(',\n');
    return `  ${JSON.stringify(p).replace(/}$/, '')}, "stems": [${stems.length ? `\n${body}\n  ` : ''}]}`;
  };
  return `${top},\n "phases": [${phases.length ? `\n${phases.map(phase).join(',\n')}\n ` : ''}]\n}\n`;
}

/**
 * The state of the folder this was grown from, as the table names it (bower-blender bower/notes.py `state`, and the
 * plants' voice): one sha256 of structure.json then centrelines.json, byte for byte. Read as the run starts, so a
 * folder changed while it grows is not taken for the one grown.
 */
export function stateOf(folder) {
  const h = createHash('sha256');
  h.update(readFileSync(join(folder, 'structure.json')));
  h.update(readFileSync(join(folder, 'centrelines.json')));
  return h.digest('hex');
}

/** A folder as it is named from the top of the repository, where it is in it. */
function relativeTo(folder) {
  const top = resolve(root, '..');
  const rel = folder.startsWith(top) ? folder.slice(top.length + 1) : folder;
  return rel.split(sep).join('/');
}

function simulatorCommit(dir) {
  try {
    return execFileSync('git', ['-C', dir, 'log', '-1', '--format=%h %cs', '--', '.'], { encoding: 'utf8' }).trim();
  } catch {
    return 'unknown';
  }
}

/** Where the plan and the prediction part: every step not on time in every case, and every thickness short of its count. */
export function partings(report) {
  const out = [];
  for (const b of report.bonds) {
    if (!b.grown) {
      out.push({ about: b.id, what: 'not grown', words: `${b.id} is not grown: ${b.notGrown.split('. ')[0]}.` });
      continue;
    }
    for (const s of b.steps) {
      if (s.verdict === 'on_time' || s.verdict === 'nothing_to_predict') continue;
      const lead =
        s.verdict === 'behind'
          ? `running behind in every case: ${WORDS[s.state]} by year ${span(Object.values(s.reached ?? {}))} at the soonest and the latest`
          : s.verdict === 'depends'
            ? `on time only in some timings: ${WORDS[s.state]} by year ${span(Object.values(s.reached ?? {}))}`
            : `the simulator does not predict a ${s.state === 'tested' ? 'test' : 'parting that is planned'}; at year ${s.year} it predicts ${bandWords(s.at)}`;
      out.push({ about: b.id, step: s.state, year: s.year, verdict: s.verdict, words: `${b.id}, ${WORDS[s.state]} by year ${s.year}: ${lead}.` });
    }
    if (b.takes === false) out.push({ about: b.id, verdict: 'parts', words: `${b.id}: on its own draw the join does not take, and parts.` });
  }
  for (const m of report.members) {
    if (!m.counts || !m.counts.year) continue;
    const at = m.phases.find((p) => p.year === m.counts.year);
    if (!at) continue;
    const places = [{ where: 'at the foot', b: at.foot }, ...at.bonds.map((o) => ({ where: `at ${o.id}`, b: o }))];
    for (const { where, b } of places) {
      const xs = [b.low, b.as_modelled, b.high, ...(b.joinRuns ?? [])].filter((x) => x !== null);
      if (!xs.length) continue;
      const hi = Math.max(...xs);
      const lo = Math.min(...xs);
      const thin = m.stock?.diameter_mm && !m.stockTaken ? ` The simulator was not given the stock's ${m.stock.diameter_mm} mm, and starts the stem thinner, so this leans short.` : '';
      if (hi < m.counts.mm) out.push({ about: m.id, verdict: 'short', where, words: `${m.id}, ${m.counts.mm} mm by year ${m.counts.year}, ${where}: ${mmBand(b)} predicted, short in every run.${thin}` });
      else if (lo < m.counts.mm) out.push({ about: m.id, verdict: 'depends', where, words: `${m.id}, ${m.counts.mm} mm by year ${m.counts.year}, ${where}: ${mmBand(b)} predicted, reached only in some runs.` });
    }
  }
  return out;
}

/**
 * Why nothing was grown, or null where something was. This path (npm run bonds) grows a planting with stems bound in
 * the join runs, and one with trained stems and no bind in plain runs; a planting with no trained stem it does not grow.
 */
export function whyNothingGrown(runs, bonds, trained = false) {
  if (runs > 0) return null;
  return `Nothing was grown: a growth run grows trained stems, and ${trained ? 'its runs made nothing' : 'this planting has no stem trained along the structure'}. So no thickness is predicted for any stem; a stem with no figure is not grown, not dead.`;
}

/** Each year's end, for each plant: its foot (the thickest main stem, as join-sensitivity.ts footOf reads it) and each lead's own (the stems the engine marks led from the stool, axis.led), mm. */
export function feetByYear(sim, plantingYear, until, atYearEnd = null) {
  const out = new Map();
  for (let year = plantingYear; year <= Number(until.slice(0, 4)); year++) {
    const end = `${year}-12-31`;
    sim.runUntil(end < until ? end : until);
    if (atYearEnd) atYearEnd(sim, year); // anything else read at the year's end (the cover, pipeline/cover.mjs)
    const at = new Map();
    for (const plant of sim.plants.values()) {
      if (plant.status !== 'alive') {
        at.set(plant.id, { plant: null, stems: new Map() });
        continue;
      }
      const roots = plant.axisIds.map((id) => sim.axes.get(id)).filter((a) => a && a.parent === null && a.removedDay === null && a.alive > 0 && a.removedDayAt[0] === null);
      const stems = new Map();
      for (const a of roots.filter((x) => x.led)) stems.set(`${a.led.lead}:${a.led.stem}`, 2 * a.radiusMm[0]);
      at.set(plant.id, { plant: roots.length ? Math.max(...roots.map((a) => 2 * a.radiusMm[0])) : null, stems });
    }
    out.set(year, at);
  }
  return out;
}

/** What a member's foot figure is a figure of, where it is not its own stem's alone: a sentence, or null. */
export function footWords(m) {
  if (m.footIs === 'plant' && m.footOf > 1) return `At the foot: one figure for the plant's ${m.footOf} stems, the thickest (the join runs give the foot per plant), so it is not this stem's own.`;
  if (m.footIs === 'lead' && m.footOf > 1) return `At the foot: the thickest of the ${m.footOf} stems led this way, so it is not this stem's own.`;
  return null;
}

/** A thickness band in words: one figure where nothing moves it, else low to high with the run as modelled. */
const mmBand = (b, grown = true) => {
  if (!grown) return 'not grown';
  if (!b || b.as_modelled === null) return 'not standing';
  const g = [b.low, b.as_modelled, b.high, ...(b.joinRuns ?? [])].filter((x) => x !== null);
  const lo = r0(Math.min(...g));
  const hi = r0(Math.max(...g));
  return lo === hi ? `${lo} mm` : `${lo} to ${hi} mm (${r0(b.as_modelled)} as modelled)`;
};

/** A cover band in words, m: one figure where nothing moves it, else low to high with as modelled; "all" at the support's length. */
const mBand = (b, length) => {
  const w = (x) => (x >= length - 0.0005 ? `all ${length.toFixed(2)} m` : `${x.toFixed(2)} m`);
  if (!b || b.as_modelled === null) return 'not measured';
  const g = [b.low, b.as_modelled, b.high].filter((x) => x !== null);
  const lo = Math.min(...g);
  const hi = Math.max(...g);
  if (Math.abs(hi - lo) < 0.0005) return w(lo);
  return `${w(lo)} to ${w(hi)} (${w(b.as_modelled)} as modelled)`;
};

/** The library's evidence statuses in words (Horti-code-ture vocab.ts EVIDENCE_STATUS). */
const STATUS = { provisional_design_assumption: 'a provisional design assumption', measured: 'measured', calibrated: 'fitted to measurements', peer_reviewed: 'from a peer-reviewed study', published_plant_profile: 'from a published plant profile', unknown: 'unknown', given: 'given', assumed: 'assumed' };
const status = (s) => s.split(', ').map((x) => STATUS[x] ?? x).join(', ');

/** The report in words. */
export function formatBonds(r) {
  const o = [];
  o.push(`THE DESIGN'S BONDS: ${r.structure}`);
  o.push('');
  o.push('Read this first. How soon a join grows over, merges its wood and shares a ring, and the share of joins that take at all, are provisional design assumptions: nobody has measured them for any tree (Horti-code-ture packages/core/src/sim/join-model.ts). Every predicted state below rests on them. It is given as a band, between every join at the low end of its chosen seasons and every join at the high end, with the join\'s own draw between; not as a forecast.');
  o.push(`Planted in ${r.plantingYear}: assumed (${r.plantingYearStanding.source}; change it with --planting-year=). Phase years count growing seasons after planting, and phase year n is read on ${r.plantingDay.replace('-', '/')} (month/day) of ${r.plantingYear} + n, after that many seasons' growth.`);
  o.push(`Grown by the plant simulator (Horti-code-ture, last changed ${r.simulator}), seed ${r.seed}, the gardener's care, to ${r.until}: seven runs at the ends of the join assumptions and two at the ends of the growth models' extension.`);
  for (const b of r.bonds) {
    o.push('');
    const ends = b.ends.map((e) => (e.living ? `${e.living} at ${e.at_m.toFixed(2)} m along it` : `the line ${e.line} at ${e.at_m.toFixed(2)} m along it`)).join(' and ');
    o.push(`${b.id}: ${ends}; ${[b.how, b.heldBy, b.bark && `bark ${b.bark}`].filter(Boolean).join(', ')}`);
    const gap = b.gapMm === null ? `gap unknown (${b.gapUnknown ?? 'not worked out'})` : `${r0(b.gapMm)} mm between the barks`;
    o.push(`  the building side's figures, worked out from the given geometry: ${gap}, crossing at ${b.angleDeg === null ? 'an angle not worked out' : `${r1(b.angleDeg)} degrees`}.`);
    if (!b.grown) {
      o.push(`  NOT GROWN YET: ${b.notGrown}`);
      continue;
    }
    const names = b.plants.map((p) => `${p} (${r.names[p]})`).join(' and ');
    const stock = b.plants.map((p) => r.members.find((m) => m.plant === p)).filter((m) => m?.stock?.diameter_mm);
    const thinner = b.madeMm && stock.length && b.madeMm.some((x) => x < Math.min(...stock.map((m) => m.stock.diameter_mm)) - 0.5);
    const stockWords = !stock.length ? '' : stock.every((m) => m.stockTaken) ? (thinner ? ` (the stock is given as ${[...new Set(stock.map((m) => m.stock.diameter_mm))].join(' and ')} mm at its foot; the simulator tapers it along its length as its pipe model has a stem that long, a provisional design assumption, so it is thinner here)` : '') : ` (the stock is given as ${[...new Set(stock.map((m) => m.stock.diameter_mm))].join(' and ')} mm: see what the simulator was not given)`;
    o.push(`  made in the run: ${names} bound ${b.made ? `on ${b.made}` : 'never'}${b.madeMm ? `, over stems of ${b.madeMm.map(r0).join(' and ')} mm` : ''}${stockWords}.`);
    if (b.madeGapMm !== null && b.madeGapMm !== undefined) {
      const g = r0(b.madeGapMm);
      const apart = g > 0 ? `${g} mm between the barks` : g < 0 ? `the stems ${-g} mm into each other` : 'the barks touching';
      const against = b.gapMm === null ? '' : Math.abs(b.madeGapMm - b.gapMm) < 2 ? `, as the building side worked out` : `, where the building side worked out ${r0(b.gapMm)} mm${thinner ? ' with the stock as thick at the bond as at its foot' : ''}`;
      const over = b.reached?.grown_over?.as_modelled ?? null;
      const early = g > 0 && over !== null && (b.touchesBy === null || b.touchesBy > over) ? `, after the join model has it grown over (year ${over} as modelled): it counts its seasons from the bind, not from when the barks meet, so for stems bound apart its states come before the wood could knit` : '';
      const touches = g > 0 ? (b.touchesBy !== null ? `; as the stems thicken the barks first meet by year ${b.touchesBy} (as modelled)${early}` : `; the barks do not meet by the end of the run (as modelled)${early}`) : '';
      o.push(`  where they are bound on the day, in the run: ${apart}${against}${touches}.`);
    }
    o.push(`  the figures the join runs on, each ${status(b.seasonsTo.grown_over.status)}: growing seasons from the bind to grown over ${b.seasonsTo.grown_over.value.join(' to ')}, to merged wood ${b.seasonsTo.merged_wood.value.join(' to ')}, to a shared ring ${b.seasonsTo.shared_ring.value.join(' to ')}; the share that takes ${b.share.value} (${status(b.share.status)}).`);
    for (const s of b.steps) o.push(`  ${s.words}`);
    o.push(`  state at each phase (low / as modelled / high timing; if it does not take): ${b.byPhase.map((p) => `year ${p.year}: ${WORDS[p.low]} / ${WORDS[p.as_modelled]} / ${WORDS[p.high]}; ${WORDS[p.parts]}`).join(' | ')}`);
  }
  o.push('');
  o.push('STEMS: how thick, against what the structure counts on');
  if (r.nothingGrown) o.push(`  ${r.nothingGrown}`);
  if (r.noJoinAsked) o.push(`  ${r.noJoinAsked}`);
  o.push('  The structure does not say where along a stem its count is meant, so each is given at the foot (' + (r.grownWith === 'plain' ? 'its own stem where it is led from the stool, else ' : '') + 'the plant\'s thickest main stem on its own roots) and at each of its bonds. A band runs from the lowest to the highest of the runs at the ends of the growth models\' extension and of the join assumptions; a single figure is one that none of them moves, which says the figures it rests on have no range, not that it is known.');
  for (const m of r.members) {
    o.push(`  ${m.id}: ${m.plant} (${r.names[m.plant]}) along ${m.along}. How a stem thickens is ${status(m.thickeningStanding)} in its growth model, so every predicted thickness is too.`);
    const foot = footWords(m);
    if (foot) o.push(`    ${foot}`);
    if (m.counts) o.push(`    counts on ${m.counts.mm} mm by ${m.counts.by} (year ${m.counts.year}): ${status(m.counts.standing?.status ?? 'no standing')}, ${m.counts.standing?.source ?? ''}.`);
    if (m.stock?.diameter_mm) {
      const atBonds = m.bonds.map((o2, k) => (m.madeMm[k] === null ? null : `${r0(m.madeMm[k])} mm at ${o2.id}`)).filter(Boolean).join(' and ');
      o.push(
        m.stockTaken
          ? `    year 0: goes in as stock ${m.stock.diameter_mm} mm thick at its foot (${status(m.stock.standing?.status ?? 'no standing')}); the simulator starts it so, tapering along its ${m.stock.length_m} m as its pipe model has a stem that long (${status(m.thickeningStanding)})${atBonds ? `: ${atBonds} on the day` : ''}, and thickens it from there.`
          : `    year 0: goes in as stock ${m.stock.diameter_mm} mm thick (${status(m.stock.standing?.status ?? 'no standing')}); the simulator was not given it, and has it ${m.madeMm.filter((x) => x !== null).map(r0).join(' and ') || 'not measured'} mm at its bonds on the day.`,
      );
    }
    for (const p of m.phases.filter((x) => x.year > 0)) {
      const atBonds = p.bonds.map((o2) => `at ${o2.id} ${mmBand(o2, r.grown !== false)}`).join('; ');
      const mark = m.counts && p.year === m.counts.year ? `   <- counts on ${m.counts.mm} mm` : '';
      o.push(`    year ${p.year}: ${p.footGone ? "cut away or dead at the foot" : `at the foot ${mmBand(p.foot, r.grown !== false)}`}${atBonds ? `; ${atBonds}` : ''}.${mark}`);
    }
  }
  o.push('');
  o.push('WHERE THE PLAN AND THE PREDICTION PART');
  if (r.grown === false) o.push('  Not asked: nothing was grown, so nothing is predicted to part from the plan or to meet it.');
  else if (!r.parting.length) o.push('  Nowhere: every step is on time in every case where the joins take, and every count is met.');
  for (const p of r.parting) o.push(`  ${p.words}`);
  if (r.cover) {
    o.push('');
    o.push('COVER OF THE SUPPORTS: how much of each support a plant is given to climb the grown stems cover');
    o.push(`  From ${r.cover.from}. A stretch counts where a stem is held on the support in the simulator's own record, measured along the support's centre line, a stretch two stems share counted once; the plants' voice's cover note measures its estimate the same way. Each figure is at the end of the phase's year.`);
    for (const [sid, s] of Object.entries(r.cover.supports)) {
      const rows = s.by_phase.map((p) => {
        const each = s.plants.length > 1 ? ` (${s.plants.map((pid) => `${pid} ${mBand(p.plants[pid], s.length_m)}`).join(', ')})` : '';
        return `year ${p.year}: ${mBand(p.together_m, s.length_m)}${each}`;
      });
      o.push(`  ${sid}, a ${s.kind} ${s.length_m.toFixed(2)} m long, climbed by ${s.plants.join(', ')}: ${rows.join('; ')}.`);
    }
    for (const f of r.cover.falls) o.push(`  ${f.plant ? `${f.plant}'s cover of ${f.support}` : `${f.support}'s cover`} falls from ${f.from_m} m by ${f.from_phase} to ${f.to_m} m by ${f.phase} (${f.run === 'as_modelled' ? 'as modelled' : `${f.run} end`}): ${f.why.join('; ')}.`);
  }
  if (r.simulator_said) {
    // the run as modelled where it was made, else the first made: where a stem found no way on, or gave up its place
    const run = ['as_modelled', 'low', 'high'].find((k) => r.simulator_said.runs[k]);
    const rows = run ? Object.entries(r.simulator_said.runs[run]).flatMap(([pid, folds]) => folds.filter((f) => f.what !== 'stopped').map((f) => `  ${pid}: ${f.notes} note${f.notes === 1 ? '' : 's'}, ${f.stems} stem${f.stems === 1 ? '' : 's'}, year ${f.first_year === f.last_year ? f.first_year : `${f.first_year} to ${f.last_year}`}${f.supports.length ? `, at ${f.supports.join(', ')}` : ''}: "${f.first_said}"`)) : [];
    if (rows.length) {
      o.push('');
      o.push(`WHERE A STEM FOUND NO WAY ON, as the simulator said it (${run === 'as_modelled' ? 'the run as modelled' : `the ${run} end run`}; every run's notes, and the stems that stopped, are in bonds.json simulator_said)`);
      o.push(...rows);
    }
  }
  if (r.conversionNotes.length) {
    o.push('');
    o.push('WHAT THE SIMULATOR WAS NOT GIVEN');
    for (const n of r.conversionNotes) o.push(`  ${n}.`);
  }
  return o.join('\n');
}

// --- the drawing ------------------------------------------------------------------------------

/** The year the viewer plants in (Horti-code-ture packages/viewer/src/plant/grow.ts PLANTING_YEAR), read from its source. */
function viewerPlantingYear(dir) {
  const text = readFileSync(resolve(dir, 'packages/viewer/src/plant/grow.ts'), 'utf8');
  const m = /export const PLANTING_YEAR = (\d{4});/.exec(text);
  if (!m) throw new Error('the viewer no longer says the year it plants in as PLANTING_YEAR');
  return Number(m[1]);
}

/** The phase a bond is drawn at: the first step where plan and prediction part, or its grown-over step, or its last. */
export function drawnStep(bond) {
  const steps = bond.steps.filter((s) => s.state !== 'planned');
  return steps.find((s) => s.verdict !== 'on_time') ?? steps.find((s) => s.state === 'grown_over') ?? steps.at(-1) ?? null;
}

/** Core frame (x east, y north, z up) to the viewer's three.js frame: (x, z, -y). */
const three = ([x, y, z]) => [x, z, -y];

/** Stills of the grown structure at each bond's drawn phase, and the chart beside them. */
async function draw(report, inputs, out, S, log) {
  const name = report.structure;
  const viewerYear = viewerPlantingYear(S.dir);
  const drawnPlan = await (await import('./structure.mjs')).plantingOf(inputs.read, { plantingYear: viewerYear, horti: S.planting, entryLines: entryLinesOf(S.description, inputs.bower) });
  // the viewer is handed its own copy, planted in its year; the portrait script copies it where the viewer reads examples
  const handed = mkdtempSync(join(tmpdir(), 'bonds-drawn-'));
  const bowerFile = join(handed, `${name}.bower.json`);
  const plantingFile = join(handed, `${name}.planting.json`);
  writeFileSync(bowerFile, `${JSON.stringify(inputs.bower, null, 1)}\n`);
  writeFileSync(plantingFile, `${JSON.stringify(drawnPlan.plan, null, 1)}\n`);
  const stills = [];
  for (const b of report.bonds.filter((x) => x.grown)) {
    const step = drawnStep(b);
    if (!step) continue;
    const date = `${viewerYear + step.year}-${report.plantingDay}`;
    const front = inputs.read.structure.views?.find((v) => v.projection === 'persp');
    const at = b.at;
    const shots = [
      ...(front ? [{ id: 'view', cam: [...three(front.location_m), ...three(front.target_m)] }] : []),
      // close on the bond, from the side the view stands on, a little above
      { id: 'close', cam: (() => {
        const eye = front ? front.location_m : [at[0], at[1] - 3, at[2]];
        const d = [eye[0] - at[0], eye[1] - at[1], eye[2] - at[2]];
        const n = Math.hypot(...d);
        const near = [at[0] + (d[0] / n) * 1.6, at[1] + (d[1] / n) * 1.6, at[2] + (d[2] / n) * 1.6 + 0.3];
        return [...three(near), ...three(at)];
      })() },
    ];
    for (const shot of shots) {
      const file = `still-${b.id}-${shot.id}`;
      const args = ['packages/viewer/scripts/portrait.ts', inputs.plan.plants[0].taxonId, '--bower', bowerFile, '--planting', plantingFile, '--date', date, '--years', String(Math.max(1, step.year + 1)), '--cam', shot.cam.map((v) => v.toFixed(3)).join(','), '--name', file, '--out', out];
      log(`still of ${b.id} at year ${step.year} (${date} in the viewer, which plants in ${viewerYear}), ${shot.id}`);
      const r = spawnSync(process.execPath, args, { cwd: S.dir, encoding: 'utf8' });
      if (r.status !== 0) {
        log(`  the still was not made: ${(r.stderr || r.stdout).trim().split('\n').slice(-3).join(' ')}`);
        continue;
      }
      stills.push({ bond: b.id, step: step.state, year: step.year, shot: shot.id, date, viewerPlantingYear: viewerYear, file: `${file}.png` });
    }
  }
  return stills;
}

function chart(out, report, stills, log) {
  const py = process.env.PYTHON ?? (process.platform === 'win32' ? 'python' : 'python3');
  const r = spawnSync(py, [join(here, 'bonds-chart.py'), join(out, 'bonds.json'), out], { encoding: 'utf8' });
  if (r.status !== 0) log(`the chart was not made (${py} with PIL is needed): ${(r.stderr || '').trim().split('\n').slice(-2).join(' ')}`);
  else for (const line of r.stdout.trim().split('\n')) if (line) log(`written: ${line}`);
}

// --- the command ------------------------------------------------------------------------------

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const options = Object.fromEntries(process.argv.slice(2).filter((a) => a.startsWith('--')).map((a) => [a.slice(2).split('=')[0], a.split('=').slice(1).join('=') || true]));
  const given = process.argv.slice(2).find((a) => !a.startsWith('--'));
  if (!given) {
    console.error('usage: npm run bonds -- <structure folder> [--planting-year=2027] [--seed=7] [--out=<folder>] [--no-drawing]');
    process.exit(2);
  }
  const folder = resolve(process.env.INIT_CWD ?? process.cwd(), given);
  if (!existsSync(join(folder, 'structure.json'))) throw new Error(`${folder} has no structure.json: name a structure folder (a snapshot in ../releases, or a working copy at the table)`);
  const plantingYear = options['planting-year'] ? Number(options['planting-year']) : PLANTING_YEAR_ASSUMED;
  const seed = options.seed ? Number(options.seed) : 7;
  const S = await openSimulator();
  const log = (s) => console.error(s);
  const t0 = performance.now();
  const { report, text, inputs, stems } = await bondsReport(folder, { plantingYear, seed, sim: S, onRun: (s) => log(`  ${((performance.now() - t0) / 1000).toFixed(0)} s  ${s}`) });
  const out = resolve(root, options.out ?? join('scenes', basename(report.structure), 'bonds'));
  mkdirSync(out, { recursive: true });
  const t1 = performance.now();
  writeFileSync(join(out, 'stems.json'), stemsText(stems));
  log(`  stems.json: ${stems.phases.map((p) => `${p.phase} ${p.counts.stems} stems, ${p.counts.points} points`).join('; ') || 'no phase'} (${((performance.now() - t1) / 1000).toFixed(2)} s to write)`);
  writeFileSync(join(out, 'bower.json'), `${JSON.stringify(inputs.bower, null, 1)}\n`);
  writeFileSync(join(out, 'planting.json'), `${JSON.stringify(inputs.plan, null, 1)}\n`);
  writeFileSync(join(out, 'bonds.txt'), `${text}\n`);
  const stills = options['no-drawing'] ? [] : await draw(report, inputs, out, S, log);
  writeFileSync(join(out, 'bonds.json'), `${JSON.stringify({ ...report, stills }, null, 1)}\n`);
  if (!options['no-drawing']) chart(out, report, stills, log);
  console.log(text);
  console.log(`\nwritten: ${out}`);
}

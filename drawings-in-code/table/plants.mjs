#!/usr/bin/env node
// The plants' voice at the table.
//
//   node drawings-in-code/table/plants.mjs <working folder>
//
// Reads a structure as it stands at the table (bower-blender/bower/table.py) and asks the plant
// library two things about every plant in it:
//
//   plants.hold    can it hold on to what it is given to climb?
//   plants.reach   can it get to the end of what it is given, and how soon?
//
// It prints one JSON object on stdout, in the form bower-blender/bower/notes.py describes, and
// nothing else. Anything else it has to say goes to stderr.
//
// Every answer is the plant library's. Nothing about plants is written here: the rule for holding
// on is the library's own (`assessAttachment`), and every figure comes from the taxon's own files,
// with its standing. Where the library has no rule or no figure, the answer is unknown and says
// what is missing. Unknown is never made fine.
//
// The library is the Horti-code-ture folder beside this one, or HORTI_DIR. It works without that
// folder's node_modules: then the taxon files are read as plain JSON and the fields used are
// checked here. With node_modules, the library's own readers check them.

import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

export const SCHEMA = 'bower.voice/1';
export const HOLD = 'plants.hold';
export const REACH = 'plants.reach';
const ASKS = {
  [HOLD]: 'Can each plant hold on to what it is given to climb?',
  [REACH]: 'Can each plant get to the end of what it is given, and how soon?',
};
const SAYS = ['fine', 'costs', 'no', 'unknown'];
const PRESSING = ['no', 'costs', 'unknown', 'fine']; // the order notes are told in, as bower/notes.py
const LETTER = { fine: 'f', costs: 'c', no: 'n', unknown: 'u' };
const worst = (words) => PRESSING.find((w) => words.includes(w)) ?? 'fine';

// The library's attachment rule says what it makes of each of its outcomes. In our four words:
const FROM_OUTCOME = { self: 'fine', needs_tie: 'costs', impossible: 'no', unverified: 'unknown' };

// The library's evidence statuses (vocab.ts EVIDENCE_STATUS), in the four the building side uses.
// `unknown` has no figure and so no standing: such a figure is named as missing, not cited.
export const STANDING = {
  measured: 'measured',
  calibrated: 'measured', // fitted by the library's project to measured observations
  peer_reviewed: 'book',
  published_plant_profile: 'book',
  provisional_design_assumption: 'guess',
  design_target: 'given',
  site_dependent: 'given',
};
const IN_WORDS = {
  measured: 'measured',
  calibrated: 'fitted to measurements',
  peer_reviewed: 'from a peer-reviewed study',
  published_plant_profile: 'from a published plant profile',
  provisional_design_assumption: 'a provisional assumption, so a guess',
  design_target: 'a design target',
  site_dependent: 'decided per site',
  unknown: 'not known',
};
// The two finishes the library's support edge can have (bower/types.ts SurfaceTexture).
const SURFACES = ['smooth', 'textured'];

// --- small helpers -------------------------------------------------------------------------

const r1 = (x) => Math.round(x * 10) / 10;
const r3 = (x) => Math.round(x * 1000) / 1000;
const m = (x) => `${r1(x).toFixed(1)} m`;
const mm = (x) => `${Math.round(x)} mm`;
const capital = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const sentence = (s) => (s ? capital(s.trim()).replace(/[.;,\s]*$/, '.') : '');
const isNum = (x) => typeof x === 'number' && Number.isFinite(x);
const isPoint = (p) => Array.isArray(p) && p.length === 3 && p.every(isNum);
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const list = (xs) => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs.at(-1)}`);
const plainStatus = (text) => text.replace(/\((\w+)\)/g, (all, word) => (word in IN_WORDS ? `(${IN_WORDS[word]})` : all));

/** The state of a structure folder, exactly as bower.notes.state: one sha256 of its two files. */
export function state(folder) {
  const h = createHash('sha256');
  h.update(readFileSync(join(folder, 'structure.json')));
  h.update(readFileSync(join(folder, 'centrelines.json')));
  return h.digest('hex');
}

// --- the library ---------------------------------------------------------------------------

const here = dirname(fileURLToPath(import.meta.url));

/** The plant library: its rule, and a reader for the taxa it holds. */
export async function openLibrary(dir = process.env.HORTI_DIR ?? resolve(here, '../../Horti-code-ture')) {
  const core = join(dir, 'packages', 'core', 'src');
  const load = (file) => import(pathToFileURL(join(core, file)).href);
  // These three import nothing at run time, so they load whether or not node_modules is there.
  const { assessAttachment } = await load('attachment.ts');
  const { equivalentDiameterMm } = await load('bower/types.ts');
  const { EVIDENCE_STATUS, ATTACHMENT_MECHANISM } = await load('vocab.ts');

  // The library's own readers need zod, which is there once its node_modules has been installed.
  let readers = null;
  try {
    const { parseTaxon } = await load('taxon.ts');
    const { parseGrowthModel, atBandEnd } = await load('sim/model.ts');
    readers = { parseTaxon, parseGrowthModel, atBandEnd };
  } catch (error) {
    const noZod = error.code === 'ERR_MODULE_NOT_FOUND' && /'zod'/.test(error.message);
    if (!noZod) process.stderr.write(`plants: the library's own readers would not load (${error.message.split('\n')[0]}); reading its files as plain JSON\n`);
  }
  const readWith = readers ? "the library's own readers (taxon.ts, sim/model.ts)" : 'plain JSON, the fields used checked here';

  const isSourced = (s) => s !== null && typeof s === 'object' && 'value' in s && EVIDENCE_STATUS.includes(s.status);
  const taxa = new Map();

  /** One taxon: its profile and growth model, or why it cannot be had. */
  function taxon(id) {
    if (taxa.has(id)) return taxa.get(id);
    let out;
    const folder = join(dir, 'species', String(id));
    const taxonFile = join(folder, 'taxon.json');
    const modelFile = join(folder, 'model.json');
    if (typeof id !== 'string' || !/^[a-z0-9][a-z0-9-]*$/.test(id) || !existsSync(taxonFile)) {
      out = { missing: `The plant library holds no taxon called "${id}".` };
    } else {
      try {
        let profile = JSON.parse(readFileSync(taxonFile, 'utf8'));
        let model = existsSync(modelFile) ? JSON.parse(readFileSync(modelFile, 'utf8')) : null;
        if (readers) {
          profile = readers.parseTaxon(profile, taxonFile);
          model = model && readers.parseGrowthModel(model, modelFile);
        } else {
          const wrong = [];
          if (profile?.id !== id) wrong.push('its id is not its folder name');
          if (!ATTACHMENT_MECHANISM.includes(profile?.attachment?.mechanism)) wrong.push('attachment.mechanism is not one of the library\'s');
          if (!isSourced(profile?.attachment?.maxGraspDiameterMm)) wrong.push('attachment.maxGraspDiameterMm is not a sourced value');
          if (typeof profile?.names?.label !== 'string') wrong.push('names.label is missing');
          if (model) {
            if (model.taxonId !== id) wrong.push('model.json is not for this taxon');
            for (const key of ['attachment.maxGraspDiameterMm', 'extension.leaderMPerSeason', 'extension.establishmentFactorByYear', 'architecture.nurseryCaneM']) {
              if (!isSourced(model.params?.[key])) wrong.push(`model.json has no sourced ${key}`);
            }
            const stem = model.params?.['architecture.maxStemLengthM'];
            if (stem !== undefined && !isSourced(stem)) wrong.push('model.json architecture.maxStemLengthM is not a sourced value');
          }
          if (wrong.length) throw new Error(`${taxonFile}: ${wrong.join('; ')}`);
        }
        out = { id, profile, model, taxonFile, modelFile };
      } catch (error) {
        out = { missing: `The plant library's files for "${id}" could not be read: ${error.message.split('\n')[0]}` };
      }
    }
    taxa.set(id, out);
    return out;
  }

  /** A model at the low or high end of the ranges its sources give for a year's extension. */
  function atBandEnd(model, end) {
    if (readers) return readers.atBandEnd(model, end);
    // Without the library's own function, the same choice it makes (sim/model.ts atBandEnd), and only the
    // parameters read here: the leader's extension and the first seasons, each taken to the end of its range.
    const at = end === 'low' ? 0 : 1;
    const params = { ...model.params };
    for (const key of ['extension.leaderMPerSeason', 'extension.establishmentFactorByYear']) {
      const p = params[key];
      if (p?.value !== null && Array.isArray(p?.range)) params[key] = { ...p, value: p.range[at] };
    }
    return { ...model, params };
  }

  return { dir, assessAttachment, equivalentDiameterMm, taxon, atBandEnd, readWith, validated: !!readers };
}

// --- the structure -------------------------------------------------------------------------

/** Everything a plant can be given to climb, by id: cables first, then timber lines. */
function supports(structure, timber, lib) {
  const out = new Map();
  for (const line of timber.members ?? []) {
    const points = Array.isArray(line.points_m) && line.points_m.every(isPoint) ? line.points_m : null;
    const sized = isNum(line.width_m) && isNum(line.depth_m);
    out.set(line.id, {
      id: line.id,
      kind: 'timber',
      points,
      surface: SURFACES.includes(line.surface) ? line.surface : null,
      gripMm: sized ? lib.equivalentDiameterMm({ shape: 'rect', widthMm: line.width_m * 1000, depthMm: line.depth_m * 1000 }) : null,
      size: sized ? `${Math.round(line.width_m * 1000)} by ${Math.round(line.depth_m * 1000)} mm` : null,
      sizeFigure: sized ? { id: `${line.id}.section`, value: [r3(line.width_m * 1000), r3(line.depth_m * 1000)], unit: 'mm, width by depth', standing: line.standing ?? structure.standing } : null,
    });
  }
  for (const cable of structure.cables ?? []) {
    const points = Array.isArray(cable.points_m) && cable.points_m.every(isPoint) ? cable.points_m : null;
    const d = isNum(cable.diameter_mm) && cable.diameter_mm > 0 ? cable.diameter_mm : null;
    out.set(cable.id, {
      id: cable.id,
      kind: 'cable',
      points,
      surface: SURFACES.includes(cable.surface) ? cable.surface : null,
      gripMm: d === null ? null : lib.equivalentDiameterMm({ shape: 'round', diameterMm: d }),
      size: d === null ? null : mm(d),
      sizeFigure: d === null ? null : { id: `${cable.id}.diameter_mm`, value: d, unit: 'mm', standing: cable.standing ?? structure.standing },
    });
  }
  return out;
}

/** A figure of the structure's, as a note cites it. */
function ourFigure(f) {
  const status = ['measured', 'book', 'given', 'guess'].includes(f.standing?.status) ? f.standing.status : 'guess';
  return { id: f.id, value: f.value, unit: f.unit, status, read: false };
}

/** A figure of the library's, as a note cites it, with the library's own word for its standing. */
function theirFigure(id, s, value = s.value, extra = {}) {
  return { id, value, unit: s.unit ?? '', status: STANDING[s.status], their_status: s.status, read: false, ...(s.source ? { source: s.source } : {}), ...extra };
}

/** Points along a polyline: how far along each is, from its first. */
function along(points) {
  const out = [0];
  for (let i = 1; i < points.length; i++) out.push(out[i - 1] + dist(points[i - 1], points[i]));
  return out;
}

// --- plants.hold ---------------------------------------------------------------------------

/**
 * The largest diameter the plant can grasp, chosen as the library's engine chooses it: the growth model's
 * `attachment.maxGraspDiameterMm`, which stands in for the taxon's unmeasured value (sim/engine.ts reads only
 * that). A taxon with no growth model has only its profile's value, which is unknown for every taxon so far.
 */
function graspLimit(t) {
  const fromModel = t.model?.params?.['attachment.maxGraspDiameterMm'];
  if (fromModel) return { limit: fromModel, id: `${t.id}.model.attachment.maxGraspDiameterMm` };
  return { limit: t.profile.attachment.maxGraspDiameterMm, id: `${t.id}.taxon.attachment.maxGraspDiameterMm` };
}

/** What the rule says of one plant on one support, in our words. */
function holdOne(lib, t, s, cableSizes) {
  const label = t.profile.names.label;
  const mechanism = t.profile.attachment.mechanism;
  const { limit, id: limitId } = graspLimit(t);
  const edge = (over = {}) => ({ id: s.id, from: '', to: '', kind: s.kind, gripDiameterMm: s.gripMm, surface: s.surface ?? 'smooth', contact: 'permitted', zones: [], ...over });
  const ask = (over = {}, lim = limit) => lib.assessAttachment(mechanism, edge(over), lim);

  if (s.gripMm === null) {
    // the rule needs the support's size only where the plant passes round it: ask it with none and see
    const small = ask({ gripDiameterMm: 0 });
    const large = ask({ gripDiameterMm: Infinity });
    if (small.outcome !== large.outcome) {
      return { says: 'unknown', text: `${label}: the structure does not give the size of this ${s.kind === 'cable' ? 'cable' : 'timber'}, and whether it can hold on turns on it.`, figures: { mechanism }, rests_on: [], moves: [{ words: `Give the ${s.kind === 'cable' ? "cable's diameter" : "timber's section"}.` }] };
    }
  }

  const finishes = s.surface ? [s.surface] : SURFACES;
  const verdicts = finishes.map((surface) => ask({ surface }));
  const outcomes = [...new Set(verdicts.map((v) => v.outcome))];
  const figures = { mechanism, support_mm: s.gripMm === null ? null : r1(s.gripMm), surface: s.surface ?? 'not said' };
  const thing = s.kind === 'cable' ? 'cable' : 'timber';

  if (outcomes.length > 1) {
    // the answer turns on a finish the structure does not say
    const each = finishes.map((surface, i) => `${i ? 'O' : 'o'}n a ${surface} ${s.kind === 'cable' ? 'surface' : 'finish'}, ${plainStatus(verdicts[i].reason)}.`);
    const assumed = [...new Set(verdicts.flatMap((v) => v.restsOn))].map((x) => sentence(plainStatus(x)));
    const text = `${label}: ${each.join(' ')} ${assumed.join(' ')} The structure does not say the ${s.kind === 'cable' ? 'surface of this cable' : 'finish of this timber'}, and it has to for this to be answered.`.replace(/\s+/g, ' ').trim();
    figures.outcome_by_surface = Object.fromEntries(finishes.map((f, i) => [f, verdicts[i].outcome]));
    return { says: 'unknown', text, figures, rests_on: [], moves: [{ words: `Say whether this ${thing} is ${s.kind === 'cable' ? 'smooth or textured' : 'smooth or textured in finish'}.` }] };
  }

  const v = verdicts[0];
  const says = FROM_OUTCOME[v.outcome];
  figures.outcome = v.outcome;
  const restsOn = [];
  const missing = [];
  const said = [`${label}: ${plainStatus(v.reason)}.`];
  for (const x of v.restsOn) said.push(sentence(plainStatus(x)));

  // Which figures the answer turns on: ask the rule again with each one moved, and see if the outcome moves.
  const turnsOnLimit = ask({}, { value: null, status: 'unknown' }).outcome !== v.outcome || limit.value === null && v.outcome === 'unverified';
  const turnsOnSize = s.gripMm !== null && ask({ gripDiameterMm: 0 }).outcome !== ask({ gripDiameterMm: Infinity }).outcome;
  if (turnsOnLimit) {
    figures.limit_mm = limit.value;
    figures.limit_status = limit.status;
    if (limit.value === null) missing.push(limitId);
    else restsOn.push(theirFigure(limitId, limit));
  }
  if (turnsOnSize && s.sizeFigure) {
    const f = ourFigure(s.sizeFigure);
    restsOn.push(f);
    if (f.status === 'guess') said.push(s.kind === 'cable' ? `The cable's ${s.size} is a guess in the structure.` : `The timber's section, ${s.size}, is a guess in the structure.`);
  }
  if (missing.length) figures.missing = missing;

  const moves = [];
  if (says === 'costs') {
    if (turnsOnLimit && limit.value !== null) {
      const cable = { kind: 'cable', gripDiameterMm: limit.value, surface: 'smooth' };
      if (ask(cable).outcome === 'self') {
        moves.push({ words: s.kind === 'cable' ? `A cable of ${mm(limit.value)} or thinner, which it grasps by itself (that limit is ${IN_WORDS[limit.status]}).` : `A cable beside this timber, ${mm(limit.value)} or thinner, which it grasps by itself (that limit is ${IN_WORDS[limit.status]}).` });
      }
    }
    if (s.kind === 'timber' && finishes.length === 1) {
      const other = SURFACES.find((x) => x !== finishes[0]);
      const then = ask({ surface: other });
      if (then.outcome === 'self') moves.push({ words: `A ${other} finish on this timber: then ${plainStatus(then.reason)}${then.restsOn.length ? ` (${then.restsOn.map(plainStatus).join('; ')})` : ''}.` });
    }
    if (s.kind === 'timber' && !moves.length) {
      const thinnest = Math.min(...cableSizes);
      if (Number.isFinite(thinnest) && ask({ kind: 'cable', gripDiameterMm: thinnest, surface: 'smooth' }).outcome === 'self') moves.push({ words: `A cable beside this timber like the structure's ${mm(thinnest)} ones, which it grasps by itself.` });
    }
  } else if (says === 'unknown') {
    moves.push({ words: 'Have a gardener tie it in: then it holds whether or not it can grasp this by itself.' });
    if (turnsOnLimit) moves.push({ words: `A measured grasp limit for ${label} would answer this.` });
  } else if (says === 'no' && mechanism === 'none') {
    moves.push({ words: 'Give this support to a climber, and grow this plant in its bed without one.' });
  }
  return { says, text: said.join(' '), figures, rests_on: restsOn, moves };
}

// --- plants.reach --------------------------------------------------------------------------

/**
 * The route a plant is given: from its bed to the start of the first thing it climbs, then along each in turn.
 * The start of the first is its end nearer the bed. A plant leaves one thing for the next where the two come
 * nearest each other, and goes to the far end of the last. Every length is along the points, never a height.
 */
function routeOf(plant, bed, things, step) {
  const missing = [];
  if (!bed) missing.push(`its bed "${plant.bed}" is not in the structure`);
  else if (!isPoint(bed.at_m)) missing.push(`its bed "${bed.id}" has no place`);
  const given = things.map(({ id, s }) => (s ? s : (missing.push(`"${id}" is not a cable or a line of the structure`), null)));
  for (const s of given) if (s && (!s.points || s.points.length < 2)) missing.push(`"${s.id}" has no points to measure along`);
  if (!given.length) missing.push('it is given nothing to climb');
  if (missing.length) return { missing };

  const legs = [];
  const gaps = [];
  let entry = null;
  let lead = 0;
  let base = 0;
  for (let i = 0; i < given.length; i++) {
    const s = given[i];
    const cum = along(s.points);
    if (i === 0) {
      const first = dist(bed.at_m, s.points[0]);
      const last = dist(bed.at_m, s.points.at(-1));
      entry = first <= last ? 0 : s.points.length - 1;
      lead = Math.min(first, last);
      base = lead;
    }
    let exit;
    let gap = 0;
    let nextEntry = null;
    if (i === given.length - 1) {
      // the end of the last is the end it climbs to: the higher one, or the further where they are level
      const [a, b] = [s.points[0][2], s.points.at(-1)[2]];
      if (Math.abs(a - b) > 1e-9) exit = a > b ? 0 : s.points.length - 1;
      else exit = cum[entry] >= cum.at(-1) / 2 ? 0 : s.points.length - 1;
    } else {
      const next = given[i + 1].points;
      let best = Infinity;
      for (let j = 0; j < s.points.length; j++) {
        for (let k = 0; k < next.length; k++) {
          const d = dist(s.points[j], next[k]);
          if (d < best - 1e-12) [best, exit, nextEntry] = [d, j, k];
        }
      }
      gap = best;
    }
    const stations = s.points.map((_, idx) => (Math.min(entry, exit) <= idx && idx <= Math.max(entry, exit) ? base + Math.abs(cum[idx] - cum[entry]) : null));
    const length = Math.abs(cum[exit] - cum[entry]);
    legs.push({ id: s.id, from_m: r3(cum[entry]), to_m: r3(cum[exit]), length_m: r3(length), stations });
    base += length;
    if (i < given.length - 1) {
      base += gap;
      if (gap > step) gaps.push({ from: s.id, to: given[i + 1].id, gap_m: r3(gap) });
      entry = nextEntry;
    }
  }
  return { lead_m: lead, along_m: legs.reduce((a, l) => a + l.length_m, 0), total_m: base, legs, gaps };
}

/**
 * What the library's length of stem (`architecture.maxStemLengthM`, a low and a high) says of a route this long.
 * Where it gives none, the library's engine lets a stem run on without end (sim/model.ts). That is how the engine
 * is made to run, not something known of the plant, so here it is unknown. A length that is itself a guess
 * answers like any other, and the note says that it is a guess.
 */
function byStem(stem, d) {
  if (!stem || stem.value === null) return 'unknown';
  const [low, high] = stem.value;
  if (d <= low) return 'fine';
  return d > high ? 'no' : 'unknown';
}

/**
 * How many growing seasons the library's own figures give a stem to cover a route: the nursery cane it is planted
 * with, then each season's extension of a leading stem, slowed in the first seasons as the model says, as the
 * engine adds them (sim/engine.ts). Nothing is taken off for shade, for the turns a stem makes round what it climbs,
 * or for a part season in the planting year, so this is the earliest the figures allow. Null where they never do.
 */
function seasonsToCover(model, routeM) {
  const leader = model.params['extension.leaderMPerSeason'].value;
  const slow = model.params['extension.establishmentFactorByYear'].value ?? [];
  let covered = model.params['architecture.nurseryCaneM'].value ?? 0;
  if (!(leader > 0)) return covered >= routeM ? 0 : null;
  let n = 0;
  while (covered < routeM) {
    covered += leader * (n < slow.length ? slow[n] : 1);
    n += 1;
    if (n > 10000) return null; // a guard against a figure that cannot be right, not a figure about plants
  }
  return n;
}

const seasonWords = (n) => (n === 0 ? 'on its nursery cane, the day it is planted' : `in its ${ordinal(n)} growing season`);
function ordinal(n) {
  const tail = n % 100 >= 11 && n % 100 <= 13 ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] ?? 'th');
  return `${n}${tail}`;
}

/** The words for the figures a band of seasons rests on, and those of them that are guesses. */
function growthFigures(t) {
  const p = t.model.params;
  const rest = [];
  const guesses = [];
  const leader = p['extension.leaderMPerSeason'];
  rest.push(theirFigure(`${t.id}.model.extension.leaderMPerSeason`, leader, leader.value, leader.range ? { range: leader.range } : {}));
  if (STANDING[leader.status] === 'guess') guesses.push(`a year's extension of ${leader.value} m${leader.range ? ` (${leader.range[0]} to ${leader.range[1]} m)` : ', with no range given'}`);
  const slow = p['extension.establishmentFactorByYear'];
  if (Array.isArray(slow.value)) {
    slow.value.forEach((v, i) => rest.push(theirFigure(`${t.id}.model.extension.establishmentFactorByYear[${i}]`, slow, v, { unit: 'share of a year' })));
    if (STANDING[slow.status] === 'guess') guesses.push(`its first seasons slowed to ${list(slow.value.map(String))} of that`);
  }
  const cane = p['architecture.nurseryCaneM'];
  rest.push(theirFigure(`${t.id}.model.architecture.nurseryCaneM`, cane));
  if (STANDING[cane.status] === 'guess') guesses.push(`a nursery cane of ${cane.value} m`);
  return { rest, guesses };
}

function reachOne(lib, t, route) {
  const label = t.profile.names.label;
  const stem = t.model?.params?.['architecture.maxStemLengthM'] ?? null;
  const knownStem = stem && stem.value !== null ? stem : null;
  const R = route.total_m;
  const says = byStem(knownStem, R);
  const figures = { route_m: r3(R), lead_m: r3(route.lead_m), along_m: r3(route.along_m) };
  if (route.gaps.length) figures.gaps = route.gaps;
  const restsOn = [];
  const moves = [];
  const said = [`${label}: its route is ${m(R)}, ${m(route.lead_m)} of it from the bed to the first thing it climbs, which nothing here judges.`];
  if (route.gaps.length) said.push(`It has to cross ${list(route.gaps.map((g) => m(g.gap_m)))} with nothing to climb between one support and the next, which nothing here judges either.`);

  if (knownStem) {
    const [low, high] = knownStem.value;
    const lengths = low === high ? `${low} m` : `${low} to ${high} m`;
    figures.stem_m = knownStem.value;
    restsOn.push(theirFigure(`${t.id}.model.architecture.maxStemLengthM.low`, knownStem, low), theirFigure(`${t.id}.model.architecture.maxStemLengthM.high`, knownStem, high));
    if (says === 'fine') said.push(`Its stems are given as ${lengths} long (${IN_WORDS[knownStem.status]}), and that is enough.`);
    else if (says === 'no') said.push(`Its stems are given as ${lengths} long (${IN_WORDS[knownStem.status]}): no stem of it gets to the end.`);
    else said.push(`Its stems are given as ${lengths} long (${IN_WORDS[knownStem.status]}): some stems would get to the end and some would not.`);
    if (says === 'no') moves.push({ words: `A shorter route: ${high} m at most, where this one is ${m(R)}.` }, { words: 'A bed nearer the end of the route, or a second plant to carry on from where this one stops.' });
    if (says === 'unknown') moves.push({ words: `A route of ${low} m or less, and every stem of it gets there.` });
  } else {
    said.push('The plant library has no length of stem for it, so nothing here says whether it gets to the end or stops short.');
    moves.push({ words: `A published length of stem for ${label} in the plant library would answer this.` });
  }

  if (says !== 'no') {
    const { rest, guesses } = growthFigures(t);
    restsOn.push(...rest);
    const low = seasonsToCover(lib.atBandEnd(t.model, 'low'), R);
    const high = seasonsToCover(lib.atBandEnd(t.model, 'high'), R);
    const asModelled = seasonsToCover(t.model, R);
    figures.seasons = { slow_end: low, fast_end: high, as_modelled: asModelled };
    if (low === null && high === null) {
      said.push("The library's figures for how fast it grows never cover this route.");
    } else if (low === high) {
      said.push(`How soon: ${seasonWords(high)} at the earliest. The library gives one figure for a year's growth and no range to make a band of.`);
    } else {
      said.push(`How soon: ${seasonWords(high)} at the earliest at the fast end of what is given for a year's growth, ${low === null ? 'never' : seasonWords(low).replace(/^in its /, 'its ')} at the slow end.`);
    }
    said.push('Nothing is taken off for shade or for the turns a stem makes round its support.');
    if (guesses.length) said.push(`That rests on guesses: ${list(guesses)}.`);
  }
  return { says, text: said.join(' '), figures, rests_on: restsOn, moves };
}

// --- the answer ----------------------------------------------------------------------------

/** What the plants say of the structure in a folder: the whole voice, as one object. */
export async function speak(folder, lib = null) {
  const began = performance.now();
  const of = state(folder);
  const structure = JSON.parse(readFileSync(join(folder, 'structure.json'), 'utf8'));
  const timber = JSON.parse(readFileSync(join(folder, 'centrelines.json'), 'utf8'));
  const plants = Array.isArray(structure.plants) ? structure.plants : [];
  lib ??= plants.length ? await openLibrary() : null;
  const book = lib ? `the plant library at ${lib.dir}, read with ${lib.readWith}` : 'the plant library (not opened: no plants)';

  const counts = { [HOLD]: Object.fromEntries(SAYS.map((w) => [w, 0])), [REACH]: Object.fromEntries(SAYS.map((w) => [w, 0])) };
  const grouped = new Map();
  const paint = new Map(); // support id -> letters' words, one a point
  const step = isNum(timber.sample_spacing_m) ? timber.sample_spacing_m : 0;

  const tell = (check, about, found) => {
    const key = `${check}\u0000${found.says}\u0000${found.text}`;
    const note = grouped.get(key);
    if (note) {
      for (const id of about) if (!note.about.includes(id)) note.about.push(id);
      for (const f of found.rests_on) if (!note.rests_on.some((g) => g.id === f.id)) note.rests_on.push(f);
    } else {
      grouped.set(key, { check, about: [...about], says: found.says, text: found.text, figures: found.figures, rests_on: found.rests_on, moves: found.moves });
    }
  };
  const mark = (s, words) => {
    if (!s?.points) return;
    const was = paint.get(s.id) ?? s.points.map(() => null);
    paint.set(s.id, was.map((w, i) => (words[i] === null ? w : w === null ? words[i] : worst([w, words[i]]))));
  };

  const things = lib ? supports(structure, timber, lib) : new Map();
  if (plants.length) {
    const beds = new Map((structure.beds ?? []).map((b) => [b.id, b]));
    const cableSizes = (structure.cables ?? []).map((c) => c.diameter_mm).filter(isNum);
    for (const plant of plants) {
      const taxonId = plant.taxon ?? plant.species;
      const climbs = Array.isArray(plant.climbs) ? plant.climbs : Array.isArray(plant.route) ? plant.route : [];
      const given = climbs.map((id) => ({ id, s: things.get(id) ?? null }));
      const t = lib.taxon(taxonId);

      if (t.missing) {
        const found = { says: 'unknown', text: t.missing, figures: { taxon: taxonId ?? null }, rests_on: [], moves: [{ words: 'Name a taxon the plant library holds, or add this one to it.' }] };
        tell(HOLD, [plant.id, ...climbs], found);
        tell(REACH, [plant.id, ...climbs], found);
        counts[HOLD].unknown += 1;
        counts[REACH].unknown += 1;
        for (const { s } of given) mark(s, s?.points?.map(() => 'unknown') ?? []);
        continue;
      }
      const label = t.profile.names.label;
      const climbs_at_all = t.profile.attachment.mechanism !== 'none';

      // hold: one answer for each thing it is given, the plant counted by the most pressing of them
      const holdWords = [];
      if (!given.length) {
        const found = climbs_at_all
          ? { says: 'unknown', text: `${label}: it is given nothing to climb.`, figures: {}, rests_on: [], moves: [{ words: 'Give it a cable or a line to climb.' }] }
          : { says: 'fine', text: `${label}: it does not climb, and it is given nothing to climb.`, figures: {}, rests_on: [], moves: [] };
        tell(HOLD, [plant.id], found);
        holdWords.push(found.says);
      }
      for (const { id, s } of given) {
        const found = s
          ? holdOne(lib, t, s, cableSizes)
          : { says: 'unknown', text: `${label}: it is given "${id}" to climb, and the structure has no cable or line of that name.`, figures: {}, rests_on: [], moves: [{ words: 'Name a cable or a line of the structure.' }] };
        tell(HOLD, [plant.id, id], found);
        holdWords.push(found.says);
        if (s) mark(s, s.points?.map(() => found.says) ?? []);
      }
      counts[HOLD][worst(holdWords)] += 1;

      // reach
      if (!given.length && !climbs_at_all) {
        counts[REACH].fine += 1;
        continue;
      }
      let found;
      const route = routeOf(plant, beds.get(plant.bed), given, step);
      if (!climbs_at_all) {
        found = { says: 'no', text: `${label}: it does not climb, so it gets no further than its bed.`, figures: {}, rests_on: [], moves: [{ words: 'Give this route to a climber.' }] };
      } else if (route.missing) {
        found = { says: 'unknown', text: `${label}: its route cannot be measured: ${list(route.missing)}.`, figures: {}, rests_on: [], moves: [{ words: 'Give it a bed and supports the structure has, each with its points.' }] };
      } else if (!t.model) {
        found = { says: 'unknown', text: `${label}: its route is ${m(route.total_m)}. The plant library has no growth model for it, so nothing says how long its stems get or how fast they grow.`, figures: { route_m: r3(route.total_m), lead_m: r3(route.lead_m) }, rests_on: [], moves: [{ words: `A growth model for ${label} in the plant library would answer this.` }] };
      } else {
        found = reachOne(lib, t, route);
        const stem = t.model.params['architecture.maxStemLengthM'];
        for (const leg of route.legs) mark(things.get(leg.id), leg.stations.map((d) => (d === null ? null : byStem(stem && stem.value !== null ? stem : null, d))));
      }
      tell(REACH, [plant.id, ...climbs], found);
      counts[REACH][found.says] += 1;
    }
  }

  const order = Object.fromEntries(PRESSING.map((w, i) => [w, i]));
  const byAbout = (a, b) => {
    for (let i = 0; i < Math.min(a.length, b.length); i++) if (a[i] !== b[i]) return a[i] < b[i] ? -1 : 1;
    return a.length - b.length;
  };
  const notes = [...grouped.values()].sort((a, b) => order[a.says] - order[b.says] || (a.check < b.check ? -1 : a.check > b.check ? 1 : 0) || byAbout(a.about, b.about));
  const painted = {};
  for (const [id, words] of paint) {
    const s = things.get(id);
    const length = along(s.points).at(-1);
    painted[id] = { step_m: Math.round((length / Math.max(1, s.points.length - 1)) * 1e5) / 1e5, says: words.map((w) => LETTER[w ?? 'fine']).join('') };
  }
  return {
    schema: SCHEMA,
    voice: 'plants',
    of,
    took_s: Math.round(performance.now() - began) / 1000,
    checks: [HOLD, REACH].map((id) => ({ id, asks: ASKS[id], book, plants: counts[id] })),
    notes,
    paint: painted,
  };
}

// --- run as a command ----------------------------------------------------------------------

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const folder = process.argv[2];
  if (!folder || process.argv.length > 3) {
    process.stderr.write('usage: node drawings-in-code/table/plants.mjs <working folder>\n');
    process.exit(2);
  }
  try {
    const began = performance.now();
    const out = await speak(resolve(folder));
    out.took_s = Math.round(performance.now() - began) / 1000;
    process.stdout.write(`${JSON.stringify(out)}\n`);
  } catch (error) {
    process.stderr.write(`plants: ${error.message}\n`);
    process.exit(1);
  }
}

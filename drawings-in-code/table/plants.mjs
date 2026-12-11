#!/usr/bin/env node
// The plants' voice at the table.
//
//   node drawings-in-code/table/plants.mjs <working folder>
//
// Reads a structure as it stands at the table (bower-blender/bower/table.py) and asks the plant
// library about every plant in it. A climber, and a plant with nothing trained, is asked two things:
//
//   plants.hold    can it hold on to what it is given to climb?
//   plants.reach   can it get to the end of what it is given, and how soon?
//   plants.cover   how far along its route has each plant got, year by year? (a measure)
//
// A plant that does not climb and is given nothing has nothing asked of it: both say unknown.
// A plant with living members is a tree trained along the timber, and is asked none of that.
// Each of its living members, and each bond, is asked instead (docs/architecture.md, "A tree
// trained along a rib"), from the library's five questions about living stems
// (Horti-code-ture/packages/core/src/living/questions.ts):
//
//   living.held     how it is held: tied in, how many ties, let out as it thickens (always costs)
//   living.reach    is the stock long enough for the run, or by which season is it led there?
//   living.bend     can a stem of the stock's thickness be bent to the run's tightest bend?
//   living.thick    is it as thick as it must be to count, by the phase it must be? (one note,
//                   with the phase it is about)
//   living.carries  what a stem or a join can carry: one note, always unknown
//   bond.join       have stems of these kinds been seen to join, brought together this way?
//
// It prints one JSON object on stdout, in the form bower-blender/bower/notes.py describes, and
// nothing else. Anything else it has to say goes to stderr. Beside the agreed keys it may print
// three of its own, which an older reader ignores: a note's `phase`, `paint_by_phase` (paint kept
// for each phase, the shape of `paint`) and `stems` (how thick the library says each living
// member is at its foot, at every phase, for a drawing). A grown run (npm run bonds) for this very
// state of the folder adds a second figure to the thick note, as a guess (see "a grown run").
//
// Every answer is the plant library's. Nothing about plants is written here: the rule for holding
// on is the library's own (`assessAttachment`), the questions about living stems are its own, and
// every figure comes from the taxon's own files, with its standing. Every design figure (stock,
// ties, target thickness, gaps) comes from structure.json. Where the library has no rule or no
// figure, the answer is unknown and says what is missing. Unknown is never made fine.
//
// The library is the Horti-code-ture folder beside this one, or HORTI_DIR. It works without that
// folder's node_modules: then the taxon files are read as plain JSON and the fields used are
// checked here. With node_modules, the library's own readers check them.

import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

import { chainGaps, joinSlackOf, segGap, stemLeadM } from '../pipeline/structure.mjs';
import { LEAVES, LEAVES_UNSAID, apartGroups, hardinessOf, hardinessWords, heldTaxa, nearestTaxa, replantedOf, voiceLine, withKinds } from './taxa.mjs';
import { containerBeds, containersOf, coveredOn, faceAt, lifeOf, nameOf, offOf, pointAlong, unionLength, waterRoutesOf } from './containers.mjs';
import { eyesOf as hidesEyes } from '../pipeline/hides.mjs';
import { CANOPY_GRID_M, canopyOf } from '../pipeline/cover.mjs';
import { SITTING_M, lineThere } from './sun.mjs';
import { EXPECTS, heldParam } from './account.mjs';

export const SCHEMA = 'bower.voice/1';
export const HOLD = 'plants.hold';
export const REACH = 'plants.reach';
export const COVER = 'plants.cover';
export const LEAD = 'plants.lead';
export const HIDES = 'grown.hides';
export const SHADE = 'grown.shade';
/** The clause every move that sets a stop carries: the simulator grows on past it (pipeline/structure.mjs says so too). */
export const STOP_NOT_GROWN = 'a growth run does not take stops, and shows the stem going on past it';
/** The short words of a plants.cover note about a handover from one support to the next that a growth run will not show. */
export const HANDOVER_SHORT = 'a handover a growth run will not show';
export const GCOVER = 'grown.cover';
/** The canopy over each place: the share of it with timber or leaf straight over it, by the library's pace (estimate) and from a grown run. */
export const CANOPY = 'plants.canopy';
export const GCANOPY = 'grown.canopy';
/** How near two cover figures, m, are taken as the same, and a figure as the whole support: both are given to the millimetre. A rounding, not a figure about plants. */
const COVER_ROUNDING_M = 0.001;
export const HELD = 'living.held';
export const LREACH = 'living.reach';
export const BEND = 'living.bend';
export const THICK = 'living.thick';
export const CARRIES = 'living.carries';
export const JOIN = 'bond.join';
export const TAXON = 'plants.taxon';
export const RSTEMS = 'record.stems';
export const RBONDS = 'record.bonds';
export const WOOD = 'living.wood';
export const WATER = 'plants.water';
export const POT = 'plants.pot';
export const OFF = 'plants.off';
export const LEADERS = 'plants.leaders';
export const LEAF = 'plants.leaf_area';
export const FLOWER = 'plants.flower';
const AREA_STEP_M = 0.05; // the step along a support at which the leaf area is summed: a sampling choice, not a figure about plants
const LIVING = [HELD, LREACH, BEND, THICK, CARRIES, WOOD];
const ASKS = {
  [TAXON]: 'Does the plant library hold each plant?',
  [HOLD]: 'Can each plant hold on to what it is given to climb?',
  [REACH]: 'Can each plant get to the end of what it is given, and how soon?',
  [COVER]: 'How far along its route has each plant got, year by year?',
  [LEAD]: 'Can each plant reach from its bed to the first thing it climbs?',
  [HIDES]: 'How much of each neighbour does the grown planting hide, from each place, year by year?',
  [SHADE]: 'How much of a midsummer afternoon is each place shaded, with the grown leaves counted?',
  [GCOVER]: 'How much of each support do the grown stems cover, year by year?',
  [CANOPY]: 'How much of each place has timber or leaf straight over it, year by year?',
  [GCANOPY]: 'How much of each place has timber or grown leaf straight over it, year by year?',
  [HELD]: 'How is each trained stem held?',
  [LREACH]: 'Does each trained stem reach the end of its run, and by when?',
  [BEND]: 'Can each trained stem be bent to its rib?',
  [THICK]: 'Is each trained stem as thick as it must be to count, by its phase?',
  [CARRIES]: 'What can the trained stems and their joins carry?',
  [WOOD]: "What is known of each kind's green wood?",
  [JOIN]: 'Can these two stems join here, and by when?',
  [RSTEMS]: 'How thick has each stem been measured, against what it must reach?',
  [RBONDS]: 'Where has each join been seen to be, against its plan?',
  [WATER]: 'Does anything water each container, and each bed?',
  [POT]: 'Is the container big enough for what grows in it, for the years it is there?',
  [OFF]: 'What does a plant in a container live on once the container comes off?',
  [LEAF]: 'How much leaf does the cover make, facing out, year by year?',
  [LEADERS]: 'How many leaders is each plant whose route forks asked to keep, and how many stems does the library give it?',
  [FLOWER]: 'Which kinds the library holds would be in flower in the months a want finds nothing in flower, and where could one be planted?',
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

// Who must answer an open note (bower-blender/bower/table.py's look --stops): a grown run, the plant library, the
// designer with a move at the table, the site, or an engineer. A note's own waits_on wins (a plant's cover by a year
// waits on a growth run first, its guessed figures named in rests_on); a grown note waits on a growth run; a takeable command is the designer's;
// a figure missing from the library or resting on its provisional assumptions is the library's; else the designer's.
export const WAITS_ON = ['growth', 'library', 'designer', 'site', 'engineer'];
export const OPEN = ['no', 'costs', 'unknown'];

// The kind of trouble an open note is, in at most eight plain words, no ids and no figures: the same words for
// every note of that kind from that check, so the table and the report page group by it. A note's own `short` wins;
// otherwise it is read from the check, the word and who must answer it.
const SHORTS = {
  [TAXON]: { no: 'a name the library does not hold', unknown: 'no taxon given for it' },
  [HOLD]: { no: 'cannot hold on to this support', costs: 'holds on only if tied in', 'unknown/library': 'no figure for what it can grasp', unknown: "the support's size or finish not given" },
  [REACH]: { no: 'a route longer than its stems grow', 'unknown/library': 'no figure for how long its stems get', unknown: 'its route cannot be measured' },
  [LEAD]: { no: 'a free stem too long to hold itself', unknown: 'no figure for how far a shoot stands' },
  [COVER]: { 'fine/growth': 'cover not shown without a growth run', unknown: "no figure for a year's growth" },
  [HIDES]: { unknown: 'nothing grown yet says what is hidden' },
  [SHADE]: { unknown: 'nothing grown yet says what is shaded' },
  [GCOVER]: { unknown: 'the grown run predates the cover measure' },
  [HELD]: { 'costs/designer': 'how often it is tied not given', costs: 'tied in, ties let out as it thickens', no: 'a trained stem not held', unknown: 'nothing says how it is held' },
  [LREACH]: { no: 'a trained stem late to fill its run', 'unknown/library': 'no figure for how fast a leader grows', unknown: "the stock's length or a phase not given" },
  [BEND]: { no: 'a bend tighter than its stems take', 'unknown/library': 'no figure for how tightly it bends', unknown: "the stock's diameter not given" },
  [THICK]: { no: 'a stem short of the thickness asked', 'unknown/library': 'no figure for how thick its stems grow', unknown: 'no thickness or phase given to reach' },
  [CARRIES]: { unknown: 'nothing says what a living stem carries' },
  [JOIN]: { no: 'a join not seen to take', costs: 'a join that takes some of the wood', 'unknown/library': 'nothing says whether this join takes', unknown: 'a join that cannot be asked' },
  [WOOD]: { unknown: 'no measured stiffness or weight of its wood' },
  [RSTEMS]: { no: 'a measured stem behind its plan', 'unknown/site': 'no planting date to set the record against', unknown: 'the record cannot be set against a plan' },
  [WATER]: { 'no/designer': 'a container nothing waters', 'unknown/site': 'rain and soil at the beds not held', unknown: 'a water route that cannot be read' },
  [POT]: { 'unknown/library': 'no root volume or water need held', 'no/designer': 'a container too small for its plant', unknown: 'a container whose volume is not given' },
  [LEADERS]: { 'unknown/library': 'no figure for how many stems it makes', unknown: 'more leaders asked than stems it makes' },
  [OFF]: { no: 'a container plant nothing joins to one that stays', 'unknown/growth': 'lives on only if its bond takes', unknown: 'when its container comes off is not known' },
  [RBONDS]: { no: 'a join behind its plan or parted', 'unknown/site': 'no planting date to set the record against', unknown: 'the record cannot be set against a plan' },
};
export function shortOf(check, found, waits = waitsOn(check, found)) {
  if (typeof found.short === 'string' && found.short) return found.short;
  const kinds = SHORTS[check];
  if (!kinds) return undefined;
  if (!OPEN.includes(found.says)) return kinds[`${found.says}/${waits}`]; // a measure has a kind only where it waits on someone
  return kinds[`${found.says}/${waits}`] ?? kinds[found.says];
}
const LIBRARY_WORDS = /plant library|\bthe library\b|observations\.json|\bmeasured\b|grown and recorded/i;
export function waitsOn(check, found) {
  if (WAITS_ON.includes(found.waits_on)) return found.waits_on;
  if (String(check).startsWith('grown.')) return 'growth';
  if (!OPEN.includes(found.says)) return undefined;
  const moves = Array.isArray(found.moves) ? found.moves : [];
  if (moves.some((mv) => typeof mv?.command === 'string' && !mv.command.includes('<'))) return 'designer';
  const guessed = (found.rests_on ?? []).some((r) => r?.their_status && STANDING[r.their_status] === 'guess');
  const words = [found.text, ...(found.more ?? []), ...moves.map((mv) => mv?.words ?? '')].join(' ');
  if (found.figures?.missing || guessed || LIBRARY_WORDS.test(words)) return 'library';
  return 'designer';
}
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
const isPoint2 = (p) => Array.isArray(p) && p.length >= 2 && isNum(p[0]) && isNum(p[1]);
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

/** How many times this process has opened the library (each open reads and parses every taxon it is asked for afresh): counted, so that a voice can say how much work its answer took. */
export const OPENED = { libraries: 0 };

/** The plant library: its rule, and a reader for the taxa it holds. */
export async function openLibrary(dir = process.env.HORTI_DIR ?? resolve(here, '../../Horti-code-ture')) {
  OPENED.libraries += 1;
  const core = join(dir, 'packages', 'core', 'src');
  const load = (file) => import(pathToFileURL(join(core, file)).href);
  // These three import nothing at run time, so they load whether or not node_modules is there.
  const { assessAttachment } = await load('attachment.ts');
  const { equivalentDiameterMm } = await load('bower/types.ts');
  const { EVIDENCE_STATUS, ATTACHMENT_MECHANISM, RHS_HARDINESS } = await load('vocab.ts');
  // its generic figures for a shoot of a woody climber not measured (not any taxon's): imports types only
  let genericShoot = null;
  try {
    ({ GENERIC_SHOOT: genericShoot } = await load('sim/generic-shoot.ts'));
  } catch {
    genericShoot = null;
  }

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

  /** The ids nearest a name the library does not hold, by its ids and every name it gives (common names too): taxa.mjs nearestTaxa. */
  let held = null;
  function nearest(name) {
    held ??= heldTaxa(dir);
    return nearestTaxa(name, held);
  }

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
      const near = nearest(String(id ?? ''));
      out = { missing: `The plant library holds no plant called "${id}".${near.length ? ` The nearest names it holds: ${list(near)}.` : ''}`, absent: true, nearest: near };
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
        // whether it is put in new each year (taxa.mjs replantedOf, the record's ukCultivation): carried on the model, so
        // every sum of how far it gets (lengthAfter) gives one season's growth in any year, never seasons added up
        const stands = replantedOf(profile);
        // (where the record does not settle it, the careful side: taken as not standing, and every note says so)
        if (model && stands.replanted !== false) model = { ...model, replanted: true };
        out = { id, profile, model, taxonFile, modelFile, stands };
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

  // The five questions about living stems import only the vocabulary, so they load without node_modules too.
  const questions = await load('living/questions.ts');
  let parseObservations = null;
  if (readers) {
    try {
      ({ parseObservations } = await load('living/schema.ts'));
    } catch (error) {
      process.stderr.write(`plants: the library's reader of observations would not load (${error.message.split('\n')[0]}); reading them as plain JSON\n`);
    }
  }
  const seen = new Map();

  /**
   * One taxon's observations of living stems (species/<id>/observations.json). No file: none, and every answer
   * is unknown, as the library says. A file that cannot be read: none, and `problem` says why, for the notes.
   */
  function observations(id) {
    if (seen.has(id)) return seen.get(id);
    let out = { list: [], problem: null };
    const file = typeof id === 'string' && /^[a-z0-9][a-z0-9-]*$/.test(id) ? join(dir, 'species', id, 'observations.json') : null;
    if (file && existsSync(file)) {
      try {
        const raw = JSON.parse(readFileSync(file, 'utf8'));
        const parsed = parseObservations ? parseObservations(raw, file) : raw;
        if (parsed?.taxonId !== id || !Array.isArray(parsed?.observations)) throw new Error(`${file}: not a file of observations for "${id}"`);
        out = { list: parsed.observations, problem: null };
      } catch (error) {
        out = { list: [], problem: `The plant library's observations of "${id}" could not be read: ${error.message.split('\n')[0]}` };
        process.stderr.write(`plants: ${out.problem}\n`);
      }
    }
    seen.set(id, out);
    return out;
  }

  // the day the simulator puts in a kind replanted each year (sim/planting.ts ANNUAL_PLANTING_DAY, 'MM-DD'), read from
  // its source as text, since planting.ts needs zod to load; null where it no longer says it so
  let annualPlantingDay = null;
  try { annualPlantingDay = /export const ANNUAL_PLANTING_DAY = '(\d\d-\d\d)';/.exec(readFileSync(join(core, 'sim', 'planting.ts'), 'utf8'))?.[1] ?? null; } catch { annualPlantingDay = null; }
  return { dir, assessAttachment, equivalentDiameterMm, taxon, atBandEnd, questions, observations, readWith, validated: !!readers, genericShoot, hardinessOrder: Array.isArray(RHS_HARDINESS) ? [...RHS_HARDINESS] : [], annualPlantingDay };
}

// --- the structure -------------------------------------------------------------------------

/**
 * Where the table starts measuring along a support, in metres: a cable run along a line is measured from that line's
 * start, so its own first point is its from_m (bower/table.py _climb_points); any other support from its first point.
 * A plant's stop_m is said in this measure.
 */
export const startOf = (cable) => (cable?.kind === 'along' && isNum(cable.from_m) ? cable.from_m : 0);

/**
 * A plant's stop (structure.json plants[].stop_m): how far along its last support its route ends, from that support's
 * own start (a cable's own, not its line's), as the table measures it. Null where it has none or climbs nothing.
 */
export function stopOf(plant) {
  const climbs = Array.isArray(plant?.climbs) ? plant.climbs : [];
  return isNum(plant?.stop_m) && climbs.length ? { on: climbs.at(-1), at_m: plant.stop_m } : null;
}

/**
 * Where a stopped plant's route runs on its last support, along that support's own points from its first: { on,
 * from_m, to_m, at_m, short_m }, as the plants' voice reads the route. Null where the plant has no stop, or the route
 * cannot be read. For the other voices (sun.mjs), so they measure the route the plant is given.
 */
export function stoppedStretch(structure, timber, plant) {
  if (!stopOf(plant)) return null;
  const things = new Map();
  for (const l of timber?.members ?? []) things.set(l.id, { id: l.id, points: Array.isArray(l.points_m) && l.points_m.every(isPoint) ? l.points_m : null, start_m: 0 });
  for (const c of structure.cables ?? []) things.set(c.id, { id: c.id, points: Array.isArray(c.points_m) && c.points_m.every(isPoint) ? c.points_m : null, start_m: startOf(c) });
  const beds = new Map([...(structure.beds ?? []).map((b) => [b.id, b]), ...containerBeds(structure, things, timber).map((b) => [b.id, b])]);
  const r = routeOf(plant, beds.get(plant.bed), plant.climbs.map((id) => ({ id, s: things.get(id) ?? null })), timber?.sample_spacing_m ?? 0);
  const leg = r.missing ? null : r.legs.at(-1);
  return leg?.stop ? { on: leg.id, from_m: Math.min(leg.from_m, leg.to_m), to_m: Math.max(leg.from_m, leg.to_m), at_m: leg.stop.at_m, short_m: leg.stop.short_m } : null;
}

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
  for (const cable of structure.cables ?? []) out.set(cable.id, cableThing(cable, lib, structure));
  return out;
}

/** One cable as a support a plant can be given: its points, size and surface, as plants.hold reads them. */
function cableThing(cable, lib, structure) {
  const points = Array.isArray(cable.points_m) && cable.points_m.every(isPoint) ? cable.points_m : null;
  const d = isNum(cable.diameter_mm) && cable.diameter_mm > 0 ? cable.diameter_mm : null;
  return {
    id: cable.id,
    kind: 'cable',
    points,
    start_m: startOf(cable),
    surface: SURFACES.includes(cable.surface) ? cable.surface : null,
    gripMm: d === null ? null : lib.equivalentDiameterMm({ shape: 'round', diameterMm: d }),
    size: d === null ? null : mm(d),
    sizeFigure: d === null ? null : { id: `${cable.id}.diameter_mm`, value: d, unit: 'mm', standing: cable.standing ?? structure.standing },
  };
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
      return { says: 'unknown', text: `${label}: the structure does not give the size of this ${s.kind === 'cable' ? 'cable' : 'timber'}, and whether it can hold on turns on it.`, figures: { mechanism }, rests_on: [], moves: [{ words: `Give the ${s.kind === 'cable' ? "cable's diameter" : "timber's section"}.` }], waits_on: 'designer' };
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
    return { says: 'unknown', text, figures, rests_on: [], moves: [{ words: `Say whether this ${thing} is ${s.kind === 'cable' ? 'smooth or textured' : 'smooth or textured in finish'}.` }], waits_on: 'designer' };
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
  const missingFigure = says === 'unknown' && missing.length ? { id: 'attachment.maxGraspDiameterMm', words: 'largest support it can grasp', taxon: t.id, label, asks: 'whether it holds on by itself' } : null;
  return { says, text: said.join(' '), figures, rests_on: restsOn, moves, ...(missingFigure ? { missing_figure: missingFigure } : {}) };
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
  else if (!isPoint(bed.at_m)) missing.push(bed.missing ?? `its bed "${bed.id}" has no place`);
  const given = things.map(({ id, s }) => (s ? s : (missing.push(`"${id}" is not a cable or a line of the structure`), null)));
  for (const s of given) if (s && (!s.points || s.points.length < 2)) missing.push(`"${s.id}" has no points to measure along`);
  if (!given.length) missing.push('it is given nothing to climb');
  if (missing.length) return { missing };
  // the plant's stop, where its route ends partway along its last support: only on a route whose last thing is that
  // support (a limb ending elsewhere, or a route tried on other supports, has none). `stop_on` set on the plant
  // overrides which support that is (null: no stop), for routes tried on other lists of supports.
  const stop = stopOf(plant);
  const stopOn = 'stop_on' in plant ? plant.stop_on : stop?.on ?? null;

  const legs = [];
  const gaps = [];
  let entry = null;
  let lead = 0;
  let base = 0;
  let past = null; // a stop told past the end of its support (or before its start): it does nothing, and is said as a fault
  for (let i = 0; i < given.length; i++) {
    const s = given[i];
    const cum = along(s.points);
    if (i === 0) {
      const first = dist(bed.at_m, s.points[0]);
      const last = dist(bed.at_m, s.points.at(-1));
      entry = first <= last ? 0 : s.points.length - 1;
      lead = Math.min(first, last);
      if (bed.container) {
        // a container hangs partway up: the stem meets the first thing where it comes nearest, not at an end
        s.points.forEach((q, k) => { const d = dist(bed.at_m, q); if (d < lead - 1e-12) [lead, entry] = [d, k]; });
      }
      base = lead;
      var firstAt = s.points[entry];
    }
    let exit;
    let gap = 0;
    let nextEntry = null;
    let stopAt = null;
    if (i === given.length - 1) {
      // the end of the last is the end it climbs to: the higher one, or the further where they are level
      const [a, b] = [s.points[0][2], s.points.at(-1)[2]];
      if (Math.abs(a - b) > 1e-9) exit = a > b ? 0 : s.points.length - 1;
      else exit = cum[entry] >= cum.at(-1) / 2 ? 0 : s.points.length - 1;
      // a stop: the route ends that far along the support from the support's own start (a cable's own first point, not
      // where it runs along its line), as the table measures it (bower/table.py _stop_on), whichever way that is from
      // where the stem comes onto it. One past its end, or before its start, does nothing: the route runs on, and the
      // stop is carried as a fault to be said
      if (stop && stopOn !== null && s.id === stopOn) {
        if (stop.at_m < -1e-9 || stop.at_m > cum.at(-1) + 1e-6) past = { on: s.id, at_m: r3(stop.at_m), of_m: r3(cum.at(-1)) };
        else stopAt = Math.min(Math.max(stop.at_m, 0), cum.at(-1));
      }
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
    const endAt = stopAt ?? cum[exit];
    const [lo, hi] = [Math.min(cum[entry], endAt), Math.max(cum[entry], endAt)];
    const stations = stopAt === null
      ? s.points.map((_, idx) => (Math.min(entry, exit) <= idx && idx <= Math.max(entry, exit) ? base + Math.abs(cum[idx] - cum[entry]) : null))
      : s.points.map((_, idx) => (cum[idx] >= lo - 1e-9 && cum[idx] <= hi + 1e-9 ? base + Math.abs(cum[idx] - cum[entry]) : null));
    const length = Math.abs(endAt - cum[entry]);
    // a stopped leg says where it stops, as the table measures it, and how far short of the support's end that is
    const stopped = stopAt === null ? {} : { stop: { on: s.id, at_m: r3(stop.at_m), short_m: r3(cum.at(-1) - stopAt), own_m: r3(stopAt), unstopped_to_m: r3(cum[exit]) } };
    legs.push({ id: s.id, from_m: r3(cum[entry]), to_m: r3(endAt), length_m: r3(length), of_m: r3(cum.at(-1)), stations, ...stopped, ...(i < given.length - 1 ? { gap_after_m: gap, gap_between: [s.points[exit], given[i + 1].points[nextEntry]] } : {}) });
    base += length;
    if (i < given.length - 1) {
      base += gap;
      if (gap > step) gaps.push({ from: s.id, to: given[i + 1].id, gap_m: r3(gap) });
      entry = nextEntry;
    }
  }
  return { lead_m: lead, along_m: legs.reduce((a, l) => a + l.length_m, 0), total_m: base, legs, gaps, bed_at: bed.at_m, first_at: firstAt, stop: legs.at(-1)?.stop ?? null, ...(past ? { stop_past: past } : {}) };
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
  if (!(model.params['extension.leaderMPerSeason'].value > 0)) return lengthAfter(model, 0) >= routeM ? 0 : null;
  if (model.replanted) return lengthAfter(model, 0) >= routeM ? 0 : lengthAfter(model, 1) >= routeM ? 1 : null; // one season, every year
  for (let n = 0; n <= 10000; n++) if (lengthAfter(model, n) >= routeM) return n; // a guard against a figure that cannot be right, not a figure about plants
  return null;
}

/**
 * How far a leading stem has got after n growing seasons by the library's own figures, m: the nursery cane, then
 * each season's extension, slowed in the first seasons as the model says (sim/engine.ts). The one sum behind both
 * the reach check's "how soon" and the cover check's rows. Null where the library gives no year's extension.
 */
export function lengthAfter(model, n) {
  const leader = model?.params?.['extension.leaderMPerSeason']?.value;
  if (typeof leader !== 'number') return null;
  const slow = model.params['extension.establishmentFactorByYear']?.value ?? [];
  const cane = model.params['architecture.nurseryCaneM']?.value ?? 0;
  let covered = isNum(model.plantedM) ? model.plantedM : cane;
  // a kind put in new each year (model.replanted, from the record's ukCultivation; see taxa.mjs replantedOf) gets one
  // season's growth in any year, never seasons added up: the first year's from what was planted, every later year's
  // from the nursery cane, as the simulator sets out each year's new plant (sim/engine.ts replant)
  if (model.replanted) return n <= 0 ? covered : (n === 1 ? covered : cane) + leader * (slow.length ? slow[0] : 1);
  for (let k = 0; k < n; k++) covered += leader * (k < slow.length ? slow[k] : 1);
  return covered;
}

/** The words every note about a kind put in new each year says, in the library's words; null for a kind that stands. */
export function replantWords(t) {
  const st = t?.stands ?? replantedOf(t?.profile);
  if (st.replanted === false) return null;
  return st.replanted ? st.words : `${st.words}, so it is taken here as not standing through the winter (the careful side)`;
}

/** A plant's stated stock length (plants[].stock.length_m), m, or null where it states none. */
export function stockLengthOf(plant) {
  const st = plant?.stock && typeof plant.stock === 'object' ? plant.stock : null;
  return st && isNum(st.length_m) && st.length_m >= 0 ? st.length_m : null;
}

/**
 * Where a climber's leading stem starts at year 0, decided here and nowhere else: what is planted is the design's fact
 * and outranks the library's default, so where the plant states its stock's length it starts from that, and where it
 * states none, from the library's nursery cane (architecture.nurseryCaneM), as before. The simulator does the same
 * (sim/engine.ts: the stock's length, else the nursery cane). Every sum of how far a planted climber has got
 * (lengthAfter, and so seasonsToCover) reads the model this gives; it is the model itself where no stock is stated.
 */
export function plantedModel(model, plant) {
  const len = stockLengthOf(plant);
  return len === null || !model ? model : { ...model, plantedM: len };
}

/**
 * What a planted climber's year 0 rests on, where the plant states its stock's length: the figure (ours) and the words
 * every note that rests on it says. Null where it states none: those notes stay as they were, on the nursery cane.
 */
function plantedStart(t, plant, standing) {
  const len = stockLengthOf(plant);
  if (len === null) return null;
  const cane = t?.model?.params?.['architecture.nurseryCaneM']?.value;
  return {
    m: len,
    figure: ourFigure({ id: `${plant.id}.stock.length_m`, value: len, unit: 'm', standing: plant.stock.standing ?? standing }),
    words: `Year 0 starts from the ${len} m plant stated (plants[${plant.id}].stock.length_m), not the library's nursery cane${isNum(cane) ? ` of ${cane} m` : ''}: what is planted is the design's fact.`,
  };
}

/**
 * Where a route takes a plant on each thing it climbs, in words: a route is one path, leaving each thing where the
 * next comes nearest it, and going to the far (higher) end of the last.
 */
/**
 * The route `plant` would have if it climbed `climbs` (ids) from its own bed, as the voice reads one: a tree of limbs
 * (limbsOf), each limb its own route. One route, with `limbs` the routes of all of them; `missing` where it cannot be read.
 */
function routeFor(plant, climbs, beds, things, step) {
  const given = climbs.map((id) => ({ id, s: things.get(id) ?? null }));
  // the plant's stop stays only where its last support stays, as the table keeps it (bower/table.py plant)
  const stop = stopOf(plant);
  const p = { ...plant, climbs, stop_on: stop && climbs.at(-1) === stop.on ? stop.on : null };
  const whole = routeOf(p, beds.get(plant.bed), given, step);
  if (whole.missing) return whole;
  const limbs = limbsOf(given, step).limbs.map((lg) => routeOf({ ...p, climbs: lg.map((g) => g.id) }, beds.get(plant.bed), lg, step));
  return limbs.length === 1 ? { ...limbs[0], limbs } : { ...whole, limbs };
}

/**
 * The kinds the library holds that would reach the end of a route its own kind may not: the same way of climbing
 * (attachment.mechanism), not refused by the library's rule on any support of the route (plants.hold would not say
 * no), and stems given longer than the route at their shortest (architecture.maxStemLengthM). Shortest first, at most
 * three: { id, label, low, high, status, mechanism }.
 */
function kindsThatReach(lib, t, route, given, cableSizes) {
  const mech = t.profile.attachment.mechanism;
  let ids = [];
  try { ids = readdirSync(join(lib.dir, 'species')).filter((id) => existsSync(join(lib.dir, 'species', id, 'taxon.json'))); } catch { ids = []; }
  const out = [];
  for (const id of ids) {
    if (id === t.id) continue;
    const k = lib.taxon(id);
    if (k.absent || k.missing || !k.model || k.profile?.attachment?.mechanism !== mech) continue;
    const stem = k.model.params?.['architecture.maxStemLengthM'];
    if (!stem || !Array.isArray(stem.value) || !(stem.value[0] >= route.total_m)) continue;
    if (given.some((g) => g.s && holdOne(lib, k, g.s, cableSizes).says === 'no')) continue;
    out.push({ id, label: k.profile.names.label, low: stem.value[0], high: stem.value[1], status: stem.status, mechanism: mech });
  }
  return out.sort((a, b) => a.low - b.low || a.id.localeCompare(b.id)).slice(0, 3);
}

/** How far a shoot of a kind stands out unsupported: its own figure, else the library's generic one; null where neither. */
function reachOf(t, generic) {
  const own = t?.model?.params?.['mechanics.searcherReachM'];
  if (own && isNum(own.value)) return own.value;
  return generic && isNum(generic.value) ? generic.value : null;
}

/** A kind in plain words and by its library name: "a chocolate vine (Akebia quinata)"; its library name alone where it gives no common one. */
export function kindName(t) {
  const common = (t.profile.names.common ?? []).find((x) => typeof x === 'string' && x.trim());
  if (!common) return t.profile.names.label;
  const c = common.toLowerCase();
  return `${/^[aeiou]/.test(c) ? 'an' : 'a'} ${c} (${t.profile.names.label})`;
}

/**
 * How far up the last support of a route a kind gets at the slow end of the library's pace, in words: by the year a want
 * of cover on that support asks, else the first year drawn by which it covers it all, else the last year drawn. Null
 * where no year is drawn or the kind has no growth model.
 */
function upWords(lib, t, route, structure, phases, fromYear = 0, plant = null) {
  const last = route?.legs?.at(-1);
  const sorted = [...phases].sort((a, b) => a.year - b.year);
  if (!last || !t.model || !sorted.length) return null;
  const slow = plantedModel(lib.atBandEnd(t.model, 'low'), plant);
  if (!isNum(lengthAfter(slow, 0))) return `the library gives no year's growth for ${t.profile.names.label}, so how far up ${last.id} it gets is not known`;
  const want = (Array.isArray(structure.wants) ? structure.wants : []).filter((w) => w?.what === 'cover' && w.of === last.id && sorted.some((p) => p.id === w.by)).map((w) => ({ w, p: sorted.find((p) => p.id === w.by) })).sort((a, b) => a.p.year - b.p.year)[0] ?? null;
  const first = sorted.find((p) => p.year - fromYear >= 0 && lengthAfter(slow, p.year - fromYear) >= route.total_m - 0.005) ?? null;
  const ph = want?.p ?? first ?? sorted.at(-1);
  const n = ph.year - fromYear;
  const got = n >= 0 ? lengthAfter(slow, n) : 0;
  const on = Math.min(Math.max(got - (route.total_m - last.length_m), 0), last.length_m);
  const whole = on >= last.length_m - 0.005;
  const name = ph.name ? ph.name.charAt(0).toLowerCase() + ph.name.slice(1) : `year ${ph.year}`;
  return `${whole ? `all ${m(on)}` : m(on)} of ${last.id} covered by ${name}${want ? ` (the year ${want.w.id} asks)` : ph === first ? ' (the first year drawn by which it is)' : ' (the last year drawn)'} at the slow pace${isNum(slow.plantedM) ? `, from the ${slow.plantedM} m plant stated` : ''}`;
}

function pathWords(route) {
  const legs = route.legs;
  const part = (l, i) => {
    if (i === legs.length - 1 && l.length_m < 0.01 && legs.length > 1) return `none of ${l.id} (${m(l.of_m)} long): it meets it at its top end and the support runs down from there, and a climber is taken to go up`;
    const whole = Math.abs(l.length_m - l.of_m) < 0.01;
    const on = `${whole ? 'all' : m(l.length_m)} of ${l.id} (${m(l.of_m)} long${whole ? '' : `, from ${m(Math.min(l.from_m, l.to_m))} to ${m(Math.max(l.from_m, l.to_m))} ${FROM_START}`})`;
    return i < legs.length - 1 && !whole ? `${on}, leaving it where ${legs[i + 1].id} comes nearest` : on;
  };
  return `It climbs ${list(legs.map(part))}.${route.stop ? ` ${stopWords(route.stop)}` : ''}${route.stop_past ? ` ${pastWords(route.stop_past)}` : ''}`;
}

/** How every length along a support is said in these notes: measured along it from its own start (a cable's own first point, not its line's), as the table measures a stop. */
const FROM_START = 'along it from its start';

/** A stop past the end of its support, in words: it does nothing, and plants.reach says it as a fault. */
const pastWords = (p) => `It is told to stop ${p.at_m.toFixed(2)} m along ${p.on} from its start, and ${p.on} is ${p.of_m.toFixed(2)} m long: the stop is past its end and does nothing, so its route runs on to the end (plants.reach says what to do).`;

/**
 * The flags that keep what a plant already has when the table plants it again (bower/table.py plant sets stock and cut
 * only from flags, so a command without them would drop them): its stock and its cut.
 */
export function keptFlags(plant) {
  const out = [];
  const st = plant?.stock && typeof plant.stock === 'object' ? plant.stock : {};
  for (const [key, flag] of [['diameter_mm', 'stock-diameter'], ['length_m', 'stock-length'], ['age_years', 'stock-age']]) if (isNum(st[key])) out.push(`--${flag}=${st[key]}`);
  if (typeof plant?.cut === 'string' && plant.cut.trim()) out.push(/\s/.test(plant.cut) ? `"--cut=${plant.cut}"` : `--cut=${plant.cut}`);
  return out.length ? ` ${out.join(' ')}` : '';
}

/**
 * One step of a route from one support to the next, against how far a shoot of the plant's kind stands out unsupported
 * (its own mechanics.searcherReachM; the generic figure is not about the plant), in words: crossed (tied across), too
 * wide, or not known for want of the figure. The one sentence for both this check ahead and grow.mjs's reading of the
 * simulator's refusal of the same gap. `reach` is { value, status } or null. Supports are named as the design names them.
 */
export function gapWords({ plant, after, onto, gap_m, label, reach }) {
  const gap = `${gap_m.toFixed(2)} m`;
  const standing = reach ? `the library's figure, ${IN_WORDS[reach.status] ?? 'its standing not said'}` : '';
  if (!reach || !isNum(reach.value)) return { says: 'unknown', words: `whether ${plant} can be led from ${after} onto ${onto} is not known: they pass ${gap} apart and the library gives no free reach for ${label}; the simulator refuses this planting until it does` };
  if (gap_m > reach.value + 1e-9) return { says: 'no', words: `${plant} cannot be led from ${after} onto ${onto}: they pass ${gap} apart and a shoot of ${label} reaches ${reach.value.toFixed(2)} m (${standing})` };
  return { says: 'fine', words: `${plant} is tied across ${gap} from ${after} onto ${onto} (a shoot of ${label} reaches ${reach.value.toFixed(2)} m, ${standing})` };
}

/** gapWords' words as a sentence: a plant's id is kept as the design writes it, never capitalised. */
export const gapSentence = (w) => `${w.startsWith('whether') ? capital(w) : w}.`;

/** A stop in words, in the table's own measure: "Its route is stopped 1.24 m along P.2 from its start, 1.24 m short of its end (plant --stop)." */
export const stopWords = (st) => `Its route is stopped ${st.at_m.toFixed(2)} m along ${st.on} from its start, ${st.short_m.toFixed(2)} m short of its end (plant --stop): the stop, not the plant, ends it there.`;

/**
 * The free stem from a climber's bed to where it first reaches what it climbs, against the farthest the library says a
 * shoot of its kind stands out unsupported (mechanics.searcherReachM, its own figure: the generic one is not about the
 * plant, as the simulator also holds, sim/planting.ts checkLeads). The simulator refuses a lead longer than it.
 */
function leadOne(t, route, plant, bed, structure, things, shownFolder, generic = null, timberMembers = []) {
  const label = t.profile.names.label;
  const own = t.model?.params?.['mechanics.searcherReachM'];
  const hasOwn = own && typeof own.value === 'number';
  // where the library holds no figure of this plant's own, its generic figure for a woody climber not measured is
  // taken, a guess, and said as one; the simulator itself refuses a lead only on the plant's own figure
  const reach = hasOwn ? own : generic && typeof generic.value === 'number' ? generic : null;
  const free = route.lead_m;
  const first = route.legs[0]?.id;
  const figures = { free_m: r3(free), reach_m: reach ? reach.value : null, reach_from: hasOwn ? 'its own' : reach ? 'generic' : null, first: first ?? null };
  if (!reach) {
    return { says: 'unknown', text: `${label}: ${m(free)} of free stem from ${bed.id} to ${first}, with nothing to climb. The plant library gives no figure for how far a shoot of it stands out unsupported (mechanics.searcherReachM), so whether it gets there by itself is not known.`, figures, rests_on: [], moves: [{ words: `A figure for how far a shoot of ${label} stands out unsupported (mechanics.searcherReachM) in the plant library would answer this.` }], missing_figure: { id: 'mechanics.searcherReachM', words: 'how far a shoot stands out unsupported', taxon: t.id, label, asks: 'whether it gets from its bed to the first thing it climbs' } };
  }
  const rests = [hasOwn ? theirFigure(`${t.id}.model.mechanics.searcherReachM`, reach) : theirFigure('generic.mechanics.searcherReachM', reach)];
  const whose = hasOwn ? `(${IN_WORDS[reach.status]})` : `(the library's generic figure for a woody climber not measured, not this plant's: ${IN_WORDS[reach.status]}; it holds none of its own)`;
  if (free <= reach.value + 1e-9) return { says: 'fine', text: `${label}: ${m(free)} of free stem from ${bed.id} to ${first}, with nothing to climb, within the ${reach.value} m a shoot of it stands out unsupported ${whose}.`, figures, rests_on: rests, moves: [] };
  // a plant as planted that is stated longer (plants[].stock.length_m) is taken to stand on the cane it comes on, leaned
  // from its bed toward what it climbs: the tool's own reading, said as that; only the free stem beyond it must stand out
  const stock = stockLengthOf(plant);
  const stockRest = stock === null ? null : ourFigure({ id: `${plant.id}.stock.length_m`, value: stock, unit: 'm', standing: plant.stock.standing ?? structure.standing });
  const simWords = hasOwn ? " The simulator's own planting check measures the free stem from the bed, not from the top of the plant as planted, so `grow --check` still refuses it until the simulator counts what is planted." : '';
  if (stock !== null && free - stock <= reach.value + 1e-9) return { says: 'fine', text: `${label}: ${m(free)} of free stem from ${bed.id} to ${first}, with nothing to climb; the ${stock} m plant stated (plants[${plant.id}].stock.length_m), leaned from ${bed.id} toward ${first} on the cane it comes on (this tool's reading of a plant as planted), leaves ${m(Math.max(free - stock, 0))}, within the ${reach.value} m a shoot of it stands out unsupported ${whose}.${simWords}`, figures: { ...figures, stock_m: stock, beyond_stock_m: r3(Math.max(free - stock, 0)) }, rests_on: [...rests, stockRest], moves: [] };
  const moves = [];
  // the bed moved nearer: on the line from where the stem meets the first thing back towards the bed, as near as the reach allows
  const at = route.first_at;
  const dz = at[2] - bed.at_m[2];
  if (Math.abs(dz) < reach.value && !bed.container) {
    const rh = Math.floor(Math.sqrt(reach.value ** 2 - dz ** 2) * 100) / 100;
    const [ux, uy] = [bed.at_m[0] - at[0], bed.at_m[1] - at[1]];
    const n = Math.hypot(ux, uy);
    if (n > 1e-9) {
      const xy = [at[0] + (ux / n) * rh, at[1] + (uy / n) * rh].map((v) => Math.round(v * 100) / 100);
      const radius = isNum(bed.radius_m) ? bed.radius_m : null;
      const others = (structure.plants ?? []).filter((x) => x.bed === bed.id && x.id !== plant.id).map((x) => x.id);
      moves.push({ do: 'bed', bed: bed.id, at: xy, command: `python -m bower.table bed ${shownFolder} ${bed.id} --at=${xy.join(',')}${radius ? ` --radius=${radius}` : ''}`, words: `Move ${bed.id} to ${xy.join(', ')}, within ${reach.value} m of where ${label} starts on ${first}${others.length ? ` (it moves ${list(others)} too)` : ''}.` });
    }
  }
  // a nearer thing to start on: any cable or line of the structure within reach of the bed
  const near = [...things.values()].filter((x) => x.points?.length && x.id !== first).map((x) => [x.id, Math.min(...x.points.map((q) => dist(bed.at_m, q)))]).filter(([, d]) => d <= reach.value).sort((a, b) => a[1] - b[1]).slice(0, 3);
  if (near.length) moves.push({ words: `Start it on ${list(near.map(([id, d]) => `${id} (${m(d)} from the bed)`))}, leading on to ${first}.` });
  if (bed.container) moves.push({ words: `Hang ${bed.id} nearer where ${label} starts on ${first}: within ${reach.value} m of it.` });
  // a longer plant as planted: the least length that leaves no more free stem than a shoot of it stands out, tried here
  // never shorter than the library's nursery cane, the plant as bought where none is stated
  const leastM = Math.ceil((free - reach.value) * 100 - 1e-9) / 100;
  const caneM = t.model?.params?.['architecture.nurseryCaneM']?.value;
  const needM = isNum(caneM) ? Math.max(leastM, caneM) : leastM;
  if (leastM > 0 && (stock === null || needM > stock) && free - needM <= reach.value + 1e-9) {
    const why = needM > leastM ? `the least that does is ${leastM} m, and the library's nursery cane, the plant as bought, is ${caneM} m (architecture.nurseryCaneM)` : 'the least length that does, by the library\'s figure';
    moves.push({ do: 'plant', stock_m: needM, command: `python -m bower.table plant ${shownFolder} ${plant.id} ${t.id} ${bed.id} ${(plant.climbs ?? []).join(',')}${keptFlags({ ...plant, stock: { ...(plant.stock ?? {}), length_m: needM } })}${isNum(plant.stop_m) ? ` --stop=${plant.stop_m}` : ''}`, words: `State ${plant.id} as planted ${needM} m long, leaned from ${bed.id} toward ${first} on the cane it comes on: that leaves ${Math.max(free - needM, 0).toFixed(2)} m of free stem, within the ${reach.value} m a shoot of it stands out unsupported (${why}).${simWords}` });
  }
  // a support that starts nearer the bed: the place on the timber nearest where the plant stands, on the face nearest it
  const start = startNearer(t, plant, bed, route, structure, things, timberMembers, reach.value, shownFolder);
  if (start) moves.push(start);
  // where in its bed the plant is taken to stand, and how far that is from the nearest point of what it climbs
  const s0 = things.get(first);
  const near0 = s0?.points ? nearestOn(s0.points, bed.at_m) : null;
  const stands = `${label} is taken to stand at the middle of ${bed.id}, (${bed.at_m.map((v) => r3(v)).join(', ')}); ${near0 ? `the nearest point of ${first} is ${m(near0.d)} from there, ${m(near0.along_m)} along it from its start, and ` : ''}its stem is taken to ${first} where its route meets it, ${m(free)} away.`;
  figures.stands_at = bed.at_m;
  if (near0) figures.nearest = { on: first, d_m: r3(near0.d), along_m: r3(near0.along_m) };
  return { says: 'no', short: 'a first support out of reach of its bed', text: `${label}: ${m(free)} of free stem from ${bed.id} to ${first}, with nothing to climb, and ${reach.value} m ${whose} is the farthest a shoot of it stands out unsupported: it needs something to climb that starts nearer its bed, a longer plant as planted, or its bed nearer, to get there${hasOwn ? ', and the simulator refuses to grow it so' : ''}. ${stands}`, figures, rests_on: stock === null ? rests : [...rests, stockRest], moves, waits_on: 'designer' };
}

/** The nearest point of a polyline to p: { d, along_m (from its first point), point }. */
function nearestOn(points, p) {
  let best = null;
  let run = 0;
  for (let i = 1; i < points.length; i++) {
    const [a, b] = [points[i - 1], points[i]];
    const ab = b.map((v, k) => v - a[k]);
    const L2 = ab.reduce((x, v) => x + v * v, 0);
    const f = L2 > 0 ? Math.max(0, Math.min(1, ab.reduce((x, v, k) => x + v * (p[k] - a[k]), 0) / L2)) : 0;
    const q = a.map((v, k) => v + ab[k] * f);
    const d = dist(q, p);
    if (!best || d < best.d - 1e-12) best = { d, along_m: run + Math.sqrt(L2) * f, point: q };
    run += Math.sqrt(L2);
  }
  return best;
}

/** The table's own default for how far a cable along a line stands off its face, m (bower/table.py CABLE_DEFAULTS off_m): a figure of the table's, not about plants. */
const TABLE_CABLE_OFF_M = 0.05;

/**
 * A support that starts nearer a climber's bed, as a table command, tried here: the timber line whose centre comes
 * nearest where the plant stands, at that place along it, on whichever of its four faces is nearest the plant. Where the
 * plant's first support is a cable along that very line, it is restrung to start there on that face; else a new cable is
 * strung there up the line and the plant given it first. Tried on the route it would make: its free stem within how far
 * a shoot stands out, and the air between the new cable and the next thing it climbs too. Null where nothing tried cures.
 */
function startNearer(t, plant, bed, route, structure, things, members, reachM, shownFolder) {
  const firstId = route.legs[0]?.id;
  const firstCable = (structure.cables ?? []).find((c) => c.id === firstId) ?? null;
  let best = null;
  for (const mem of members ?? []) {
    if (!Array.isArray(mem.points_m) || mem.points_m.length < 2 || !mem.points_m.every(isPoint) || !isNum(mem.width_m) || !isNum(mem.depth_m) || !Array.isArray(mem.depth_axes)) continue;
    const n = nearestOn(mem.points_m, bed.at_m);
    if (!best || n.d < best.n.d - 1e-12) best = { mem, n };
  }
  if (!best) return null;
  const { mem, n } = best;
  const own = firstCable && firstCable.kind === 'along' && firstCable.line === mem.id ? firstCable : null;
  const off = own && isNum(own.off_m) ? own.off_m : TABLE_CABLE_OFF_M;
  const at = Math.floor(n.along_m * 100 + 1e-9) / 100;
  const faces = ['depth+', 'depth-', 'width+', 'width-'].map((side) => {
    const u = faceAt(mem, at, side);
    if (!u) return null;
    const half = (side.startsWith('width') ? mem.width_m : mem.depth_m) / 2;
    const p = pointAlong(mem.points_m, at);
    return p ? { side, u, half, d: dist(bed.at_m, p.map((v, k) => v + u[k] * (half + off))) } : null;
  }).filter(Boolean).sort((a, b) => a.d - b.d);
  const face = faces[0];
  if (!face || face.d > reachM + 1e-9) return null;
  // the cable as the table would put it: the line's points from `at` on, moved out on that face
  const cum = along(mem.points_m);
  const pts = [pointAlong(mem.points_m, at), ...mem.points_m.filter((_, i) => cum[i] > at + 1e-9)].map((p, i) => {
    const u = faceAt(mem, i === 0 ? at : cum[mem.points_m.indexOf(p)] ?? at, face.side) ?? face.u;
    return p.map((v, k) => v + u[k] * (face.half + off));
  });
  const used = new Set([...things.keys()]);
  const newId = own ? own.id : (() => { for (let k = 1; k < 10000; k++) if (!used.has(`${mem.id}.c${k}`)) return `${mem.id}.c${k}`; return null; })();
  if (!newId) return null;
  const climbs = own ? plant.climbs : [newId, ...plant.climbs];
  const tried = new Map(things);
  tried.set(newId, { ...(things.get(newId) ?? {}), id: newId, kind: 'cable', points: pts, start_m: 0 });
  const r = routeOf({ ...plant, climbs, stop_on: null }, bed, climbs.map((id) => ({ id, s: tried.get(id) ?? null })), 0);
  if (r.missing || r.lead_m > reachM + 1e-9 || r.gaps.some((g) => g.gap_m > reachM + 1e-9) || r.legs[0].length_m < 0.01) return null;
  const where = `${at.toFixed(2)} m along ${mem.id} from its start, on its ${face.side} face, the face nearest where ${plant.id} stands (${m(face.d)} from it)`;
  const keep = `${keptFlags(plant)}${isNum(plant.stop_m) ? ` --stop=${plant.stop_m}` : ''}`;
  if (own) return { do: 'restring', command: `python -m bower.table restring ${shownFolder} ${own.id} --from=${at} --side=${face.side}`, words: `Start ${own.id} at ${where}. Tried: its free stem would be ${m(r.lead_m)}, within the ${reachM} m a shoot of it stands out unsupported.` };
  const plantCmd = `python -m bower.table plant ${shownFolder} ${plant.id} ${t.id} ${plant.bed} ${climbs.join(',')}${keep}`;
  return { do: 'string', commands: [`python -m bower.table string ${shownFolder} ${mem.id} --side=${face.side} --from=${at}`, plantCmd], command: `python -m bower.table string ${shownFolder} ${mem.id} --side=${face.side} --from=${at}`, words: `String a cable up ${mem.id} from ${where}, and give it to ${plant.id} first (${newId}, then ${plant.climbs.join(', then ')}). Tried: its free stem would be ${m(r.lead_m)}, within the ${reachM} m a shoot of it stands out unsupported${r.gaps.length ? `, and the widest air between supports ${m(Math.max(...r.gaps.map((g) => g.gap_m)))}` : ''}.` };
}

/**
 * A route as stretches, in the order a stem climbs it: through the air from the bed to the first thing it climbs,
 * along each thing (from_m and to_m along that thing's own points), and through the air from one to the next. An air
 * stretch has "on": null, from_m 0 and to_m its length, and the two points it is between.
 */
export function stretchesOf(route) {
  const out = [];
  const air = (len, between) => ({ on: null, from_m: 0, to_m: r3(len), between });
  if (route.lead_m > 0) out.push(air(route.lead_m, [route.bed_at, route.first_at]));
  for (const leg of route.legs) {
    out.push({ on: leg.id, from_m: leg.from_m, to_m: leg.to_m });
    if (leg.gap_after_m > 0) out.push(air(leg.gap_after_m, leg.gap_between));
  }
  return out;
}

/**
 * A route as a tree. Each thing after the first hangs from the earlier one it comes nearest (the one just before it
 * where that is as near, give or take a sample), so a list that follows on end to end is one limb, as before, and two
 * cables that both leave the one before split the route there. The limbs are the paths from the first thing to each end.
 * A thing that others leave is climbed to where the farthest of them leaves it, not on past that.
 */
export function limbsOf(given, step = 0) {
  if (given.length < 2) return { limbs: [given], parents: [null] };
  const near = (a, b) => {
    let best = Infinity;
    for (const p of a.points) for (const q of b.points) best = Math.min(best, dist(p, q));
    return best;
  };
  const parents = [null];
  for (let i = 1; i < given.length; i++) {
    const ds = given.slice(0, i).map((g) => near(g.s, given[i].s));
    const least = Math.min(...ds);
    parents.push(ds[i - 1] <= least + Math.max(step, 0.05) ? i - 1 : ds.indexOf(least));
  }
  const kids = given.map((_, i) => parents.flatMap((p, j) => (p === i ? [j] : [])));
  const limbs = [];
  const walk = (i, path) => {
    const here = [...path, given[i]];
    if (!kids[i].length) limbs.push(here);
    else for (const k of kids[i]) walk(k, here);
  };
  walk(0, []);
  return { limbs, parents: parents.map((p) => (p === null ? null : given[p].id)) };
}

/**
 * How many leaders a plant whose route forks is asked to keep: one to the end of each limb. What the library gives of
 * the stems a plant makes from its base (architecture.trunkStemStartYears: the season each starts), against that.
 */
function leadersOne(t, plant, limbs, tree, phases) {
  const label = t.profile.names.label;
  const n = limbs.length;
  const forks = [...new Set(tree.parents.filter((p, i) => p !== null && tree.parents.filter((q) => q === p).length > 1))];
  const figures = { leaders: n, forks_at: forks, limbs: limbs.map((l) => l.ids) };
  const said = [`${label}: its route forks${forks.length ? ` on ${list(forks)}` : ''}, so it is asked to keep ${n} leaders, one to the end of each limb (${limbs.map((l) => l.ids.at(-1)).join(', ')}).`];
  const starts = t.model.params['architecture.trunkStemStartYears'];
  if (!starts || !Array.isArray(starts.value)) {
    said.push('The plant library holds nothing on how many stems it makes from its base, so whether it keeps that many is not known.');
    return { says: 'unknown', waits_on: 'library', text: said.join(' '), figures, rests_on: [], moves: [{ words: `A figure for how many stems ${label} makes from its base, and when, in the plant library would answer this.` }] };
  }
  const byYear = phases.map((p) => [p.id, starts.value.filter((y) => y <= p.year).length]);
  const enough = starts.value.length >= n ? Math.max(...[...starts.value].sort((a, b) => a - b).slice(0, n)) : null;
  figures.stems_by_phase = Object.fromEntries(byYear);
  figures.stems_most = starts.value.length;
  figures.enough_from_season = enough;
  said.push(`The library gives it ${starts.value.length} stems from its base, starting in seasons ${starts.value.join(', ')} (${IN_WORDS[starts.status]})${byYear.length ? `: ${byYear.map(([id, k]) => `${k} by ${id}`).join(', ')}` : ''}.`);
  said.push(enough === null ? `That is fewer than the ${n} leaders asked: a limb would have to be led by a side shoot, which grows slower (extension.lateralMPerSeasonByOrder), or left.` : `It has a stem for each limb from its ${enough === 0 ? 'planting' : `${ordinal(enough)} season`}; each limb's rows take its leader at a leading stem's pace from planting, so a limb that waits for its stem is later than they say.`);
  const rests = [theirFigure(`${t.id}.model.architecture.trunkStemStartYears`, starts)];
  if (enough === null) return { says: 'unknown', waits_on: STANDING[starts.status] === 'guess' ? 'library' : 'designer', short: 'more leaders asked than stems it makes', text: said.join(' '), figures, rests_on: rests, moves: [{ words: `Fewer limbs: ${starts.value.length} at most.` }] };
  return { says: 'fine', measure: true, text: said.join(' '), figures, rests_on: rests, moves: [] };
}

/**
 * Whether the check of stems crowding a cable is said (plants.cover, `crowdedCables`). On since a grown run confirmed
 * that this is what shut a plant out: the hedgescreen's n3 on P3.c1 (scenes/hedgescreen/bonds/bonds.json of 10 December
 * 2026, all three runs: "stopped at j53: no way on (1 already full of stems)", 0 m of P3.c1 at every phase).
 * `speak(..., { crowding })` overrides it for a test.
 */
export const CROWDING_ON = true;

/** Planting changes tried against one want of cover in one answer: a bound of this tool's own, said where it is reached. */
export const COVER_TRIES_A_WANT = 40;
/** Offers listed under one want of cover, best first: a bound of this tool's own. */
export const OFFERS_A_WANT = 3;
/** Places tried for kinds that would flower in a want's bare months, in one answer, and for one kind: bounds of this tool's own. */
export const FLOWER_TRIES_A_WANT = 60;
/** Moves tried on a copy under one want of canopy, and the new spans among them: bounds of this tool's own, not figures about plants. */
export const CANOPY_TRIES_A_WANT = 120;
export const CANOPY_SPANS_TRIED = 24;
// the set that reaches a canopy want where no one move does: at most this many new spans, each with a plant; this many
// tries in all (each a canopy estimate on a copy); this many of the barest spans looked at for each next one; and the
// least distance between two of them where they cross the place. Bounds of this tool's own.
export const CANOPY_SET_SPANS = 8;
export const CANOPY_SET_TRIES = 48;
const CANOPY_SET_LOOKS = 6;
export const CANOPY_SET_APART_M = 0.2;
const CANOPY_SPANS_A_WIRE = 3;
/** The least a new span offered under a want of canopy crosses the place in plan, and of what is bare there: a reading choice, m. */
const CANOPY_SPAN_CROSSES_M = 0.3;
const CANOPY_TRIED = { stop: ['stop taken off or moved on', 'stops taken off or moved on'], onto: ['plant led onto a span no plant is given', 'plants led onto spans no plant is given'], span: ['try of a new span with a plant led onto it', 'tries of a new span with a plant led onto it'] };
/** The nearest points of segments ab and cd: { d, s, t }, s along ab and t along cd, each 0 to 1. */
function closestOf(a, b, c, d) {
  const u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
  const v = [d[0] - c[0], d[1] - c[1], d[2] - c[2]];
  const w = [a[0] - c[0], a[1] - c[1], a[2] - c[2]];
  const dot = (x, y) => x[0] * y[0] + x[1] * y[1] + x[2] * y[2];
  const [A, B, C, D, E] = [dot(u, u), dot(u, v), dot(v, v), dot(u, w), dot(v, w)];
  const den = A * C - B * B;
  let s = den > 1e-12 ? Math.min(Math.max((B * E - C * D) / den, 0), 1) : 0;
  let t = C > 1e-12 ? Math.min(Math.max((B * s + E) / C, 0), 1) : 0;
  s = A > 1e-12 ? Math.min(Math.max((B * t - D) / A, 0), 1) : 0;
  return { d: Math.hypot(a[0] + u[0] * s - c[0] - v[0] * t, a[1] + u[1] * s - c[1] - v[1] * t, a[2] + u[2] * s - c[2] - v[2] * t), s, t };
}
const FLOWER_PLACES_A_KIND = 8;
const MONTH_NAMES = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
/** Months as words, runs joined over the new year: [12, 1, 2] -> "from December to February" (as gives.mjs during). */
export function monthWords(months) {
  const set = new Set(months);
  if (set.size === 12) return 'in every month';
  if (!set.size) return 'in no month';
  const start = [...Array(12).keys()].map((i) => i + 1).find((mo) => !set.has(mo)) ?? 1;
  const runs = [];
  for (let k = 1; k <= 12; k++) {
    const mo = ((start - 1 + k) % 12) + 1;
    if (!set.has(mo)) continue;
    if (set.has(((mo + 10) % 12) + 1) && runs.length) runs.at(-1).push(mo);
    else runs.push([mo]);
  }
  const words = runs.map((r) => (r.length === 1 ? MONTH_NAMES[r[0] - 1] : `${MONTH_NAMES[r[0] - 1]} to ${MONTH_NAMES[r.at(-1) - 1]}`));
  const joined = words.length < 2 ? words[0] : `${words.slice(0, -1).join(', ')} and ${words.at(-1)}`;
  return runs.length === 1 && runs[0].length > 1 ? `from ${joined}` : `in ${joined}`;
}
/** The planting moves tried against a want of cover, as a designer would name each (counted: "3 stops taken off"). */
const TRIED_KINDS = {
  stop: ['stop taken off', 'stops taken off'],
  second: ['second plant of the same kind on the same route', 'second plants of the same kind on the same route'],
  reroute: ['plant on it routed another way', 'plants on it routed another way'],
  way: ['plant of a kind already on it, from a bed by another way', 'plants of a kind already on it, from a bed by another way'],
  swap: ['other kind the library holds in place of one on it', 'other kinds the library holds in place of one on it'],
};
/**
 * Why a longer plant at planting is never offered: the library gives one length a nursery plant comes at
 * (architecture.nurseryCaneM), and no book in it says what lengths a nursery sells, so there is no length to offer.
 */
export const NO_STOCK_WORDS = 'A longer plant at planting is not offered: the library gives only the one length a nursery plant is taken to come at (architecture.nurseryCaneM), and no book in it says what lengths a nursery sells.';

/**
 * Plants led onto one cable at one place, more of them than the simulator lets stems share it, as the simulator counts
 * them (sim/engine.ts stemsOn and capacity): every stem already led along a stretch of the cable counts, whichever
 * plant it is of, and the stem arriving is refused once that count reaches ITS OWN plant's limit
 * (architecture.maxStemsPerRoute for a cable). Each plant brings at least one stem, so where more plants meet at a
 * place than a plant's limit, that many and no more get on: the rest get none of it, and which they are turns on which
 * arrives first. Where a plant enters is the first point of its stretch on the cable; the plants that meet it there are
 * those whose stretch on the cable holds that point. A plant is at risk where the others met there are as many as its
 * own limit; where all share one limit, at least (plants - limit) get none. One finding a cable, the meeting with the
 * most plants; [] where none is at risk. Each: { cable, at_m, plants, limit (the least), limits (each plant's), at_risk,
 * shut_out_at_least (null where their limits differ), stems_at_planting }.
 */
export function crowdedCables(coverRecs, plantById, lib, structure) {
  const cables = new Set((structure.cables ?? []).map((c) => c.id));
  const stretches = new Map(); // cable -> [{ plant, a, b, entry }]
  for (const r of coverRecs) {
    const pid = r.plant.split(' ')[0];
    for (const x of r.figures.route) {
      if (!x.on || !cables.has(x.on)) continue;
      const [a, b] = [Math.min(x.from_m, x.to_m), Math.max(x.from_m, x.to_m)];
      const list = stretches.get(x.on) ?? stretches.set(x.on, []).get(x.on);
      if (!list.some((s) => s.plant === pid)) list.push({ plant: pid, a, b, entry: x.from_m });
    }
  }
  const out = [];
  for (const [cable, list] of stretches) {
    if (list.length < 2) continue;
    let worst = null;
    for (const s of list) {
      const meet = list.filter((o) => o.a - COVER_ROUNDING_M <= s.entry && s.entry <= o.b + COVER_ROUNDING_M).map((o) => o.plant);
      if (!worst || meet.length > worst.plants.length) worst = { at_m: r3(s.entry), plants: meet };
    }
    const limits = worst.plants.map((pid) => {
      const pl = plantById.get(pid);
      const t = pl && lib ? lib.taxon(pl.taxon ?? pl.species) : null;
      const f = t?.model?.params?.['architecture.maxStemsPerRoute'];
      const st = t?.model?.params?.['architecture.trunkStemStartYears'];
      return { plant: pid, taxon: t?.id ?? null, label: t?.profile?.names?.label ?? null, value: isNum(f?.value) ? f.value : null, status: f?.status ?? null, stems_at_planting: Array.isArray(st?.value) ? st.value.filter((y) => y <= 0).length || 1 : 1 };
    });
    const known = limits.filter((l) => l.value !== null);
    const least = known.length ? Math.min(...known.map((l) => l.value)) : null;
    // a plant is at risk where the others met there could fill its own limit before it arrives
    const atRisk = known.filter((l) => worst.plants.length - 1 >= l.value).map((l) => l.plant);
    if (least === null || !atRisk.length) continue;
    const same = known.length === limits.length && known.every((l) => l.value === least);
    out.push({ cable, at_m: worst.at_m, plants: worst.plants, limit: least, limits, at_risk: atRisk, shut_out_at_least: same ? worst.plants.length - least : null, stems_at_planting: limits.reduce((a, l) => a + l.stems_at_planting, 0) });
  }
  return out;
}

/** A crowded cable as a note of plants.cover: an unknown that waits on the library's choice of how many stems share a cable. */
function crowdedNote(c) {
  const kinds = [...new Map(c.limits.map((l) => [l.taxon, l])).values()];
  const limitWords = kinds.map((l) => (l.value === null ? `the library gives no such figure for ${l.label ?? l.taxon}` : `at most ${l.value} stems for ${l.label ?? l.taxon} (architecture.maxStemsPerRoute, ${IN_WORDS[l.status] ?? l.status ?? 'its standing not said'})`));
  const shut = c.shut_out_at_least;
  const risk = c.at_risk.length === c.plants.length ? 'any of them' : list(c.at_risk);
  const outcome = shut !== null
    ? `So by the library's figures at least ${shut} of them ${shut === 1 ? 'gets' : 'get'} none of ${c.cable}, which ${shut === 1 ? 'one' : 'ones'} turning on which arrives first`
    : `So by the library's figures ${risk} may get none of ${c.cable}: ${c.at_risk.length === 1 ? 'it is' : 'each is'} refused if it arrives when as many stems as its own limit already lie there, which turns on which arrives first`;
  return {
    says: 'unknown',
    waits_on: 'library',
    short: 'more plants on a cable than the library lets share it',
    group: `crowded:${c.cable}`,
    text: `${list(c.plants)} all come onto ${c.cable} at ${c.at_m.toFixed(2)} m along it from its start: ${c.plants.length} plants, ${c.stems_at_planting} stems the day they are planted. The simulator lets a stem onto a stretch of cable only while fewer stems lie along it than its own plant's limit, every plant's stems counted, and the library gives ${list(limitWords)}. ${outcome}; plants.cover's rows for ${c.cable} take every one of them up it, so they may be more than a grown run gives. The limit is the library's choice, not a finding: whether a real ${c.cable} carries more is not known.`,
    figures: { cable: c.cable, at_m: c.at_m, plants: c.plants, limit: c.limit, limits: c.limits, at_risk: c.at_risk, stems_at_planting: c.stems_at_planting, shut_out_at_least: shut },
    rests_on: [...new Map(c.limits.filter((l) => l.value !== null).map((l) => [l.taxon, theirFigure(`${l.taxon}.model.architecture.maxStemsPerRoute`, { value: l.value, status: l.status })])).values()],
    moves: [
      { words: `Give ${shut === null ? list(c.at_risk) : shut === 1 ? 'one of them' : `${shut} of them`} another cable to climb (string one, then plant it again with that cable in its climbs in place of ${c.cable}).` },
      { words: `Or put fewer plants on ${c.cable}: ${c.limit} at most by the library's least figure among them.` },
    ],
  };
}

/** How far along its route a climber has got by each phase, at the slow and fast ends of its year's extension: a measure. */
function coverOne(lib, t, route, phases, life = { fromYear: 0, off: null, bonds: [], container: null }, plant = null, standing = undefined) {
  const planted = plantedStart(t, plant, standing); // null where no stock is stated: the note is as it was
  const label = t.profile.names.label;
  const R = route.total_m;
  const stretches = stretchesOf(route);
  const airs = stretches.filter((x) => x.on === null);
  const figures = { route_m: r3(R), route: stretches, by_phase: {}, ...(route.stop ? { stop: route.stop } : {}) };
  const said = [`${label}: its route is ${m(R)}${life.container ? `, from container ${life.container.id}, ${m(route.bed_at[2])} up` : ''}.`, pathWords(route)];
  if (life.container) {
    figures.container = life.container.id;
    figures.planted_year = life.fromYear;
    if (life.off) figures.off_year = life.off.year;
    if (life.fromYear) said.push(`It is planted in ${life.container.id} at ${nameOf(phases, life.container.from)}, so its years are counted from there.`);
    if (life.placed) said.push(`${life.container.id} hangs ${life.placed}.`);
  }
  if (airs.length) said.push(`Of that, ${list(airs.map((a, k) => `${m(a.to_m)} ${k === 0 && route.lead_m > 0 ? 'from the bed to the first thing it climbs' : 'from one support to the next'}`))} is through the air, with nothing to climb.`);
  const leader = t.model?.params?.['extension.leaderMPerSeason'];
  if (!t.model || !leader || typeof leader.value !== 'number') {
    for (const p of phases) figures.by_phase[p.id] = { slow_m: null, fast_m: null };
    figures.by_year = yearsTo(phases).map((year) => ({ year, slow_m: null, fast_m: null, on: {} }));
    said.push(t.model ? 'The plant library gives no figure for a year\'s growth of it, so how far it gets is not known.' : 'The plant library has no growth model for it, so how far it gets is not known.');
    return { says: 'unknown', text: said.join(' '), figures, rests_on: [], moves: [{ words: `A year's extension for ${label} in the plant library would answer this.` }], waits_on: 'library', missing_figure: t.model ? { id: 'extension.leaderMPerSeason', words: "year's growth of a leading stem", taxon: t.id, label, asks: 'how far along its route it gets by each year' } : { id: 'model.json', words: 'growth model', taxon: t.id, label, asks: 'how long its stems get and how fast they grow' } };
  }
  const slowModel = plantedModel(lib.atBandEnd(t.model, 'low'), plant);
  const fastModel = plantedModel(lib.atBandEnd(t.model, 'high'), plant);
  // a stretch through the air longer than the library says a shoot of this plant stands out unsupported
  // (mechanics.searcherReachM, its own figure): by the library's figures the stem does not get across, and the
  // simulator refuses a lead longer than it (sim/planting.ts checkLeads). Where it gives none, crossing is not known.
  const reach = t.model.params['mechanics.searcherReachM'];
  const reachM = reach && typeof reach.value === 'number' ? reach.value : null;
  let stop = R;
  const restsReach = [];
  if (airs.length) {
    if (reachM === null) said.push(`The plant library gives no figure for how far a shoot of ${label} stands out unsupported (mechanics.searcherReachM), so whether it crosses the air is not known: the rows take it that it does.`);
    else {
      restsReach.push(theirFigure(`${t.id}.model.mechanics.searcherReachM`, reach));
      let at = 0;
      for (const x of stretches) {
        if (x.on === null && x.to_m > reachM) {
          stop = at;
          said.push(`The library gives ${reachM} m (${IN_WORDS[reach.status]}) as the farthest a shoot of it stands out unsupported, and the air ${at === 0 ? 'from its bed' : `${m(at)} along the route`} is ${m(x.to_m)}: by those figures it does not get across, so the rows stop there, ${stop === 0 ? 'at its bed' : `${m(stop)} along`}. The simulator refuses to grow it so.`);
          figures.stops_at_m = r3(stop);
          break;
        }
        at += x.on === null ? x.to_m : Math.abs(x.to_m - x.from_m);
      }
    }
  }
  const grown = (model, n) => r3(Math.min(stop, R, lengthAfter(model, n)));
  // a kind put in new each year (or one whose record does not settle it: the careful side) stands at no year's end: the
  // cover a want reads, and a grown run measures on 31 December, is what stands then, so it adds nothing to any row; its
  // one season's growth is said beside the rows (figures.summer), never inside them
  const annual = !!t.model.replanted;
  const got = annual ? () => 0 : grown;
  if (annual) {
    figures.replanted = { by: t.stands?.replanted === null ? 'not settled' : 'record', words: replantWords(t) };
    figures.summer = { slow_m: grown(slowModel, 2), fast_m: grown(fastModel, 2), from: 'architecture.nurseryCaneM' };
    if (planted) figures.summer_first = { slow_m: grown(slowModel, 1), fast_m: grown(fastModel, 1), from: 'stock' };
  }
  // a plant in a container: nothing before it is planted; once the container is off, only through a bond to a plant
  // that stays (and that rests on the bond taking), else gone
  const offYear = life.off && isNum(life.off.year) ? life.off.year : null;
  for (const p of phases) {
    if (p.year < life.fromYear) figures.by_phase[p.id] = { slow_m: 0, fast_m: 0, not_yet: true };
    else if (offYear !== null && p.year >= offYear && !life.bonds.length) figures.by_phase[p.id] = { slow_m: 0, fast_m: 0, gone: true };
    else figures.by_phase[p.id] = { slow_m: got(slowModel, p.year - life.fromYear), fast_m: got(fastModel, p.year - life.fromYear), ...(offYear !== null && p.year >= offYear ? { rests_on_bonds: life.bonds } : {}) };
  }
  // every year from 1 to the last phase's, as the phases are worked out (a phase is only a year with a name): how far
  // along its route, and how much of each support it climbs is covered, slow end and fast end; and the year it first
  // gets to the end of its way on each support
  const atYear = (y) => (y < life.fromYear ? { slow_m: 0, fast_m: 0, not_yet: true }
    : offYear !== null && y >= offYear && !life.bonds.length ? { slow_m: 0, fast_m: 0, gone: true }
      : { slow_m: got(slowModel, y - life.fromYear), fast_m: got(fastModel, y - life.fromYear) });
  const onEach = (d) => {
    const out = {};
    for (const x of coveredOn(stretches, d)) out[x.on] = r3((out[x.on] ?? 0) + (x.b - x.a));
    return out;
  };
  const wayOn = {}; // the length of its way on each support, m
  for (const x of stretches) if (x.on !== null) wayOn[x.on] = r3((wayOn[x.on] ?? 0) + Math.abs(x.to_m - x.from_m));
  figures.by_year = yearsTo(phases).map((year) => {
    const b = atYear(year);
    const slow = onEach(b.slow_m);
    const fast = onEach(b.fast_m);
    const on = Object.fromEntries(Object.keys(wayOn).map((sid) => [sid, { slow_m: slow[sid] ?? 0, fast_m: fast[sid] ?? 0 }]));
    return { year, slow_m: b.slow_m, fast_m: b.fast_m, ...(b.not_yet ? { not_yet: true } : {}), ...(b.gone ? { gone: true } : {}), on };
  });
  const firstYear = (sid, end) => figures.by_year.find((r) => !r.not_yet && !r.gone && r.on[sid][`${end}_m`] >= wayOn[sid] - COVER_ROUNDING_M)?.year ?? null;
  figures.way_on = Object.fromEntries(Object.keys(wayOn).map((sid) => [sid, { of_m: wayOn[sid], end_year: { fast: firstYear(sid, 'fast'), slow: firstYear(sid, 'slow') } }]));
  // how broad: from the library's side shoots and leaves (breadthOf); keys left out where it holds nothing to give it
  const B = breadthOf(t);
  if (B.tip) {
    figures.breadth = { from: B.from, same_all_along: !B.base, bearing_wood_age_years: B.age, rests_on: B.rests.map((r) => r.id) };
    for (const p of phases) {
      const b = figures.by_phase[p.id];
      if (b.not_yet || b.gone || !(b.fast_m > 0)) continue; // nothing grown, nothing broad
      const n = p.year - life.fromYear;
      const bearing = (model) => (B.base && n - B.age >= 0 ? got(model, n - B.age) : 0);
      b.bearing_m = { slow: bearing(slowModel), fast: bearing(fastModel) };
      const at = (end, len, grown) => (grown > 0 ? { base: len > 0 ? B.base[end] : B.tip[end], tip: B.tip[end] } : { base: 0, tip: 0 });
      b.breadth_m = { slow: at('low', b.bearing_m.slow, b.slow_m), fast: at('high', b.bearing_m.fast, b.fast_m) };
      b.depth_m = { slow: { ...b.breadth_m.slow }, fast: { ...b.breadth_m.fast } };
    }
    said.push(B.base
      ? `How broad: at the tip, young growth, its leaves stand ${band2(B.tip)} off the support to each side and out from it; on wood ${B.age} year${B.age === 1 ? '' : 's'} old and more its side shoots and their leaves stand ${band2(B.base)}, so it is thinner toward the tip; ${r3(B.base.high)} m is the most its side shoots could stand by the library's high figure (sideShoots.lengthM ${B.high.shoot} m, ${IN_WORDS[B.high.status] ?? 'its standing not said'}${B.high.angled ? '' : ', taken square to the stem'}), the same in the first year it bears as later. ${(() => { const cane = t.model.params['architecture.nurseryCaneM']?.value; const first = phases.find((p) => p.year - life.fromYear === B.age); if (planted) return first ? `By ${first.name ?? first.id} the only wood that old is what was planted (the ${planted.m} m plant stated), so that is where its side shoots first stand. ` : ''; return isNum(cane) && first ? `By ${first.name ?? first.id} the only wood that old is the nursery cane it was planted with (architecture.nurseryCaneM, ${cane} m), so that is where its side shoots first stand. ` : ''; })()}${B.words}`
      : `How broad: its leaves stand ${band2(B.tip)} off the support to each side and out from it, the same all along. ${B.words}`);
  }
  figures.breadth_missing = B.missing.map((x) => x.id);
  if (offYear !== null) said.push(life.bonds.length ? `Once ${life.container.id} is off (${nameOf(phases, life.off.phase)}), the rows count it only if ${list(life.bonds)} has taken (plants.off).` : `Once ${life.container.id} is off (${nameOf(phases, life.off.phase)}), nothing joins it to a plant that stays, so the rows count nothing of it (plants.off).`);
  const rows = phases.map((p) => {
    const b = figures.by_phase[p.id];
    if (b.not_yet) return `${p.id} (year ${p.year}): not yet planted`;
    if (b.gone) return `${p.id} (year ${p.year}): gone, its container off`;
    const words = (x) => (x >= r3(R) ? (route.stop ? 'its stop' : 'the end') : m(x));
    return `${p.id} (year ${p.year}): ${b.slow_m === b.fast_m ? words(b.slow_m) : `${words(b.slow_m)} to ${words(b.fast_m)}`}`;
  });
  if (rows.length) said.push(`By phase, slow end to fast end of a year's growth: ${rows.join('; ')}.`);
  else said.push('The structure gives no phases to measure by.');
  // the year it first gets to the end of its way on a support, where that year is not a phase's (figures.by_year has every year)
  const phaseYears = new Set(phases.map((p) => p.year));
  const atStart = onEach(atYear(0).fast_m);
  const between = Object.entries(figures.way_on).filter(([sid, w]) => !(life.fromYear === 0 && (atStart[sid] ?? 0) >= w.of_m - COVER_ROUNDING_M)
    && [w.end_year.fast, w.end_year.slow].some((y) => y !== null && !phaseYears.has(y))).map(([sid, w]) => {
    const { fast, slow } = w.end_year;
    const when = slow === fast ? `year ${fast}` : slow === null ? `year ${fast} at the fast end and not by year ${figures.by_year.at(-1).year} at the slow end` : fast === null ? `year ${slow}` : `year ${fast} to ${slow}`;
    return `its way on ${sid} (${m(w.of_m)}) by the end of ${when}`;
  });
  if (between.length) said.push(`Between the phases, it has climbed all of ${list(between)} (every year is in the figures, by_year).`);
  if (planted) {
    said.push(planted.words);
    figures.start = { from: 'stock', m: planted.m };
  }
  // the season it gets to the end, counted from planting, at the fast and slow ends
  const toEnd = (model) => (stop < R || annual ? null : seasonsToCover(model, R));
  figures.end_reached = { fast_season: toEnd(fastModel), slow_season: toEnd(slowModel), planted_year: life.fromYear };
  if (annual) {
    const sm = figures.summer;
    const cane = t.model.params['architecture.nurseryCaneM']?.value;
    const band = (x) => (x.slow_m === x.fast_m ? m(x.fast_m) : `${m(x.slow_m)} to ${m(x.fast_m)}`);
    const end = route.stop ? 'its stop' : 'the end';
    said.push(`It is ${figures.replanted.words}. What stands at each year's end, which a want of cover reads and a grown run measures (31 December), is none of it, so every row above is 0 m. In summer each year it adds up to ${band(sm)} along its route, gone by winter: one season's growth from the ${cane} m it is set out at (architecture.nurseryCaneM) at the library's pace for one season (extension.leaderMPerSeason), never added up over years${figures.summer_first ? `; in its first summer from the ${planted.m} m plant stated, ${band(figures.summer_first)}, and the simulator sets out each later year's plant at the nursery cane` : ''}. ${sm.fast_m >= r3(R) ? `In summer it gets to ${end}${sm.slow_m >= r3(R) ? '' : ' at the fast end only'}.` : `In one summer it never gets to ${end}.`}`);
  } else if (stop >= R) {
    const [f, sl] = [figures.end_reached.fast_season, figures.end_reached.slow_season];
    const end = route.stop ? 'its stop' : 'the end';
    said.push(f === null ? `By the library's figures it never gets to ${end}.` : `It gets to ${end} ${seasonWords(f, !!planted)} at the fast end${sl === f ? '' : sl === null ? ', never at the slow end' : `, ${seasonWords(sl, !!planted).replace(/^in its /, 'its ')} at the slow end`}.`);
  }
  if (leader.range === undefined || leader.range === null) said.push('The library gives one figure for a year\'s growth and no range, so the slow and fast ends are the same.');
  said.push('A stem is taken to grow along the route as fast as its leader extends, the air stretches too; nothing is taken off for shade or for the turns round its support, so these are the furthest the figures allow.');
  const stem = t.model.params['architecture.maxStemLengthM'];
  if (stem && Array.isArray(stem.value) && stem.value[1] < R) said.push(`Its stems are given as at most ${stem.value[1]} m long, short of the route: they stop there whatever these rows say.`);
  const { rest, guesses } = growthFigures(t, planted);
  if (guesses.length) said.push(`That rests on guesses: ${list(guesses)}.`);
  const moves = stop < R ? [{ words: `A bed within ${reachM} m of where it starts to climb, or something to lean on across the air.` }] : [];
  // the furthest the figures allow, on guesses: a grown run answers it first, the library's own figures second
  return { says: 'fine', measure: true, text: said.join(' '), figures, rests_on: [...rest, ...restsReach, ...B.rests], moves, waits_on: 'growth', breadth_missing: B.missing };
}

export const COMPASS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west']; // as bower/structure.py COMPASS

/**
 * Where a bed stands on the structure, in the structure's own terms: its middle's coordinates, and the side of the
 * structure it is on as a point of the compass seen from the middle of the plan of the structure's timber and cables
 * (true north from site.north_deg, degrees clockwise from +Y, else +Y as the structure's axes say), as
 * bower/structure.py bearing_of and compass_of turn a direction into a compass point. A bed whose middle is within its
 * own radius of that middle is at the middle. Null where the bed has no place.
 */
export const LONG_PLAN = 2; // a plan at least this many times as long as it is wide is told by its ends and middle: a reading choice of this tool, not a figure about plants
export function bedPlace(bed, plan, northDeg) {
  if (!bed || !isPoint(bed.at_m) || !plan) return null;
  const { middle, size } = plan;
  const [dx, dy] = [bed.at_m[0] - middle[0], bed.at_m[1] - middle[1]];
  const at = bed.at_m.map((v) => r3(v));
  const xy = `${r1(bed.at_m[0]).toFixed(1)}, ${r1(bed.at_m[1]).toFixed(1)}`;
  const compass = (wx, wy) => COMPASS[Math.floor(((((Math.atan2(wx, wy) * 180) / Math.PI - northDeg) % 360 + 360) % 360 + 22.5) / 45) % 8];
  const [long, short] = size[0] >= size[1] ? [0, 1] : [1, 0];
  if (size[short] > 0 ? size[long] / size[short] >= LONG_PLAN : size[long] > 0) {
    // a long plan: which third of its length the bed's middle is in, its ends named by the compass point they look to
    const t = (long === 0 ? dx : dy) / (size[long] / 2);
    if (Math.abs(t) < 1 / 3) return { at_m: at, side: 'middle', along_long: r3(t), words: `the middle third of its length, at ${xy}` };
    const way = long === 0 ? [Math.sign(t), 0] : [0, Math.sign(t)];
    const side = compass(...way);
    return { at_m: at, side, end: true, along_long: r3(t), words: `${side} end, at ${xy}` };
  }
  if (Math.hypot(dx, dy) <= (isNum(bed.radius_m) ? bed.radius_m : 0) || Math.hypot(dx, dy) < 1e-9) return { at_m: at, side: 'middle', words: `at the middle, at ${xy}` };
  const side = compass(dx, dy);
  return { at_m: at, side, words: `${side} side, at ${xy}` };
}

/**
 * Cover by bed, every year to the last phase's: the supports the plants of each bed climb, and how much of them is
 * covered (by any plant on them, a stretch two plants cover counted once) at the slow and fast ends of the library's
 * pace, as each plant's cover note gives it. A support climbed from two beds counts in both. Least first. Null where
 * fewer than two beds have a plant whose cover is measured.
 */
function bedCover({ structure, things, coverRecs, plantById, phases, beds }) {
  const bedOf = (rec) => plantById.get(rec.plant.split(' ')[0])?.bed ?? null;
  const supportsOf = new Map(); // bed -> Set of support ids
  for (const r of coverRecs) {
    const b = bedOf(r);
    if (!b) continue;
    for (const x of r.figures.route) if (x.on) (supportsOf.get(b) ?? supportsOf.set(b, new Set()).get(b)).add(x.on);
  }
  if (supportsOf.size < 2) return null; // with one bed there is nothing to set it against: each plant's cover note says it all
  const lengthOf = new Map();
  for (const ids of supportsOf.values()) for (const sid of ids) if (!lengthOf.has(sid)) { const p = things.get(sid)?.points; lengthOf.set(sid, p?.length > 1 ? along(p).at(-1) : null); }
  // the middle of the plan: of every point of the timber and cables
  const pts = [...things.values()].flatMap((x) => (Array.isArray(x.points) ? x.points.filter(isPoint) : []));
  const span = (k) => [Math.min(...pts.map((p) => p[k])), Math.max(...pts.map((p) => p[k]))];
  const plan = pts.length ? { middle: [0, 1].map((k) => (span(k)[0] + span(k)[1]) / 2), size: [0, 1].map((k) => span(k)[1] - span(k)[0]) } : null;
  const middle = plan?.middle ?? null;
  const northGiven = isNum(structure.site?.north_deg);
  const northDeg = northGiven ? structure.site.north_deg : 0;
  const bedIds = [...supportsOf.keys()].sort((a, b) => a.localeCompare(b, 'en', { numeric: true }));
  const places = Object.fromEntries(bedIds.map((b) => [b, bedPlace(beds.get(b), plan, northDeg)]));
  const shared = [...lengthOf.keys()].filter((sid) => bedIds.filter((b) => supportsOf.get(b).has(sid)).length > 1).sort();
  const years = yearsTo(phases);
  const byYear = years.map((year) => {
    const row = {};
    for (const b of bedIds) {
      const ids = [...supportsOf.get(b)].filter((sid) => isNum(lengthOf.get(sid))).sort();
      const out = { of_m: r3(ids.reduce((a, sid) => a + lengthOf.get(sid), 0)) };
      for (const end of ['slow', 'fast']) {
        let total = 0;
        for (const sid of ids) {
          const spans = coverRecs.flatMap((r) => { const y = r.figures.by_year?.find((x) => x.year === year); const d = y?.[`${end}_m`]; return isNum(d) ? coveredOn(r.figures.route, d).filter((x) => x.on === sid) : []; });
          total += Math.min(lengthOf.get(sid), unionLength(spans));
        }
        out[`${end}_m`] = r3(total);
      }
      row[b] = out;
    }
    return { year, beds: row };
  });
  const order = (row) => bedIds.slice().sort((a, b) => row[a].slow_m - row[b].slow_m || row[a].fast_m - row[b].fast_m || (a < b ? -1 : 1));
  const band = (a, b) => (r1(a) === r1(b) ? m(a) : `${r1(a).toFixed(1)} to ${m(b)}`);
  const rowWords = (r) => order(r.beds).map((b) => `${b}${places[b] ? ` (${places[b].words})` : ' (its place not given)'}: ${band(r.beds[b].slow_m, r.beds[b].fast_m)} covered of ${m(r.beds[b].of_m)} of support`).join('; ');
  const phaseRows = phases.filter((p) => p.year >= 1).map((p) => { const r = byYear.find((x) => x.year === p.year); return r ? `By ${p.id} (year ${p.year}): ${rowWords(r)}.` : null; }).filter(Boolean);
  if (!phaseRows.length) return null;
  const missing = [...lengthOf].filter(([, L]) => !isNum(L)).map(([sid]) => sid);
  const counted = [...new Set(coverRecs.map((r) => r.plant.split(' ')[0]))].sort((a, b) => a.localeCompare(b, 'en', { numeric: true }));
  const isLong = Object.values(places).some((p) => p && 'along_long' in p);
  const north = northGiven ? `true north lying ${northDeg} degrees clockwise from the drawing's +Y (site.north_deg)` : "the drawing's +Y taken as north, as the structure's axes say (no site.north_deg)";
  const how = middle ? (isLong
    ? `The plan of the timber and cables is ${m(Math.max(...plan.size))} long and ${m(Math.min(...plan.size))} wide, so a bed is placed by the third of its length its middle is in (an end or the middle third), from the plan's middle at (${r1(middle[0]).toFixed(1)}, ${r1(middle[1]).toFixed(1)}), ${north}.`
    : `A bed's side is its direction from the middle of the plan of the timber and cables, (${r1(middle[0]).toFixed(1)}, ${r1(middle[1]).toFixed(1)}), ${north}.`) : '';
  const text = `Cover at each bed, least first, slow end to fast end of a year's growth. ${phaseRows.join(' ')} A bed's supports are those its plants climb, each covered by any plant on it, a stretch two plants cover counted once${shared.length ? `; ${list(shared)} ${shared.length === 1 ? 'is' : 'are'} climbed from two beds or more and counted in each` : ''}.${missing.length ? ` ${list(missing)} cannot be measured and ${missing.length === 1 ? 'is' : 'are'} left out.` : ''} ${how} Only plants whose cover is measured count (${list(counted)}); it rests on each plant's cover note, the furthest the library's pace allows, and every year to the last phase's is in the figures (by_year).`;
  return {
    about: bedIds,
    found: {
      group: 'beds',
      says: 'fine',
      measure: true,
      waits_on: 'growth',
      text,
      figures: { beds: Object.fromEntries(bedIds.map((b) => [b, { place: places[b], supports: [...supportsOf.get(b)].sort(), of_m: byYear[0]?.beds[b].of_m ?? null }])), by_year: byYear, shared, middle_m: middle ? middle.map(r3) : null, north_deg: northGiven ? northDeg : null, plants: counted },
      rests_on: [],
      moves: [],
    },
  };
}

/** Every year from 1 to the last phase's year (none where there are no phases), for the cover figures by year. */
export const yearsTo = (phases) => {
  const last = phases.length ? Math.max(...phases.map((p) => p.year).filter(isNum)) : 0;
  return Array.from({ length: Math.max(0, Math.floor(last)) }, (_, k) => k + 1);
};

const band2 = (b) => (r3(b.low) === r3(b.high) ? `${r3(b.low)} m` : `${r3(b.low)} to ${r3(b.high)} m`);

/**
 * How far a climber's foliage stands off its support, to each side and out from it, by the library's own figures: at
 * the tip (young growth) a leaf's length (organs.leafLengthM); on wood old enough to bear side shoots
 * (sideShoots.bearingWoodAgeYears) a side shoot's length (sideShoots.lengthM), across at its angle to the stem
 * (sideShoots.branchAngleDeg) where given and square to it where not, plus the length of its leaf
 * (organs.sideShootLeafLengthM, else organs.leafLengthM). Low and high ends of each. The library gives no direction
 * for these off a face, so out from it is taken as the same as to the side. A figure missing is named, once a kind.
 */
function breadthOf(t) {
  const p = t.model?.params ?? {};
  const range = (k) => (Array.isArray(p[k]?.value) && p[k].value.every(isNum) ? p[k] : null);
  const label = t.profile.names.label;
  const leaf = range('organs.leafLengthM');
  const missing = [];
  const ask = (id, words, asks) => missing.push({ id, words, taxon: t.id, label, asks });
  if (!leaf) {
    ask('organs.leafLengthM', 'length of leaf', 'how broad its cover is');
    return { tip: null, base: null, rests: [], missing, from: null, age: null, words: '' };
  }
  const rests = [theirFigure(`${t.id}.model.organs.leafLengthM`, leaf)];
  const tip = { low: leaf.value[0], high: leaf.value[1] };
  const ss = range('sideShoots.lengthM');
  const ageF = p['sideShoots.bearingWoodAgeYears'];
  const age = isNum(ageF?.value) ? ageF.value : null;
  if (!ss) ask('sideShoots.lengthM', 'length of side shoot', 'how broad its cover gets on older wood');
  else if (age === null) ask('sideShoots.bearingWoodAgeYears', 'age of wood that bears side shoots', 'where along its stems its cover broadens');
  if (!ss || age === null || ss.value[1] <= 0) {
    const words = !ss || age === null ? 'Side shoots are not counted: the library does not hold what places them, so this is the least it is.' : 'The library gives it no side shoots of any length (its leaves come from spurs), so this is all.';
    return { tip, base: null, rests, missing, from: 'leaves', age, words };
  }
  const angle = range('sideShoots.branchAngleDeg');
  const ssLeaf = range('organs.sideShootLeafLengthM') ?? leaf;
  const sin = (d) => Math.sin((d * Math.PI) / 180);
  const base = { low: r3(ss.value[0] * (angle ? sin(angle.value[0]) : 1) + ssLeaf.value[0]), high: r3(ss.value[1] * (angle ? sin(angle.value[1]) : 1) + ssLeaf.value[1]) };
  rests.push(theirFigure(`${t.id}.model.sideShoots.lengthM`, ss), theirFigure(`${t.id}.model.sideShoots.bearingWoodAgeYears`, ageF));
  if (angle) rests.push(theirFigure(`${t.id}.model.sideShoots.branchAngleDeg`, angle));
  if (ssLeaf !== leaf) rests.push(theirFigure(`${t.id}.model.organs.sideShootLeafLengthM`, ssLeaf));
  const guessed = rests.filter((r) => r.status === 'guess').map((r) => r.id.split('.model.')[1]);
  const words = `${angle ? '' : 'The library gives no angle for its side shoots, so they are taken square to the stem: the most. '}Out from the support is taken as the same as to the side: the library gives no direction off a face.${guessed.length ? ` That rests on guesses: ${list(guessed)}.` : ''}`;
  return { tip, base, rests, missing, from: 'side shoots and leaves', age, words, high: { shoot: ss.value[1], status: ss.status, angled: !!angle } };
}

const seasonWords = (n, planted = false) => (n === 0 ? (planted ? 'as planted, the day it goes in' : 'on its nursery cane, the day it is planted') : `in its ${ordinal(n)} growing season`);
function ordinal(n) {
  const tail = n % 100 >= 11 && n % 100 <= 13 ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] ?? 'th');
  return `${n}${tail}`;
}

/**
 * The words for the figures a band of seasons rests on, and those of them that are guesses. Where the plant states its
 * stock's length (`planted`, plantedStart's), year 0 rests on that figure of ours, not on the library's nursery cane.
 */
function growthFigures(t, planted = null) {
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
  if (planted) {
    rest.push(planted.figure);
    if (planted.figure.status === 'guess') guesses.push(`a stock of ${planted.m} m planted`);
    return { rest, guesses };
  }
  const cane = p['architecture.nurseryCaneM'];
  rest.push(theirFigure(`${t.id}.model.architecture.nurseryCaneM`, cane));
  if (STANDING[cane.status] === 'guess') guesses.push(`a nursery cane of ${cane.value} m`);
  return { rest, guesses };
}

/** The row name of a route longer than the shortest stems the library gives its kind and within the longest: what is wrong, in a designer's words. */
export const STEM_BAND_SHORT = 'a route only its longest stems reach the end of';
/** The figures of a reach note a person reads, by their plain names (a folded row prints a range only under one of these). */
const REACH_SAID = { route_m: { words: 'route length', unit: 'm' }, lead_m: { words: 'free stem from the bed to the first support', unit: 'm' } };
function reachOne(lib, t, route, plant = null, standing = undefined) {
  const planted = plantedStart(t, plant, standing); // null where no stock is stated: the note is as it was
  const label = t.profile.names.label;
  const stem = t.model?.params?.['architecture.maxStemLengthM'] ?? null;
  const knownStem = stem && stem.value !== null ? stem : null;
  const R = route.total_m;
  const says = byStem(knownStem, R);
  const figures = { route_m: r3(R), lead_m: r3(route.lead_m), along_m: r3(route.along_m) };
  if (route.gaps.length) figures.gaps = route.gaps;
  const restsOn = [];
  const moves = [];
  const said = [`${label}: its route is ${m(R)}, ${m(route.lead_m)} of it from the bed to the first thing it climbs, with nothing to climb (plants.lead says whether it gets there by itself).`, pathWords(route)];
  if (route.gaps.length) said.push(`It has to cross ${list(route.gaps.map((g) => m(g.gap_m)))} with nothing to climb between one support and the next (plants.cover says whether it gets across).`);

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
    var missingFigure = { id: 'architecture.maxStemLengthM', words: 'length of stem', taxon: t.id, label, asks: 'whether it gets to the end of its route' };
  }

  if (says !== 'no') {
    const { rest, guesses } = growthFigures(t, planted);
    restsOn.push(...rest);
    const low = seasonsToCover(plantedModel(lib.atBandEnd(t.model, 'low'), plant), R);
    const high = seasonsToCover(plantedModel(lib.atBandEnd(t.model, 'high'), plant), R);
    const asModelled = seasonsToCover(plantedModel(t.model, plant), R);
    figures.seasons = { slow_end: low, fast_end: high, as_modelled: asModelled };
    if (planted) figures.start = { from: 'stock', m: planted.m };
    const sw = (n) => seasonWords(n, !!planted);
    if (low === null && high === null) {
      said.push("The library's figures for how fast it grows never cover this route.");
    } else if (low === high) {
      said.push(`How soon: ${sw(high)} at the earliest. The library gives one figure for a year's growth and no range to make a band of.`);
    } else {
      said.push(`How soon: ${sw(high)} at the earliest at the fast end of what is given for a year's growth, ${low === null ? 'never' : sw(low).replace(/^in its /, 'its ')} at the slow end.`);
    }
    if (planted) said.push(planted.words);
    said.push('Nothing is taken off for shade or for the turns a stem makes round its support.');
    if (guesses.length) said.push(`That rests on guesses: ${list(guesses)}.`);
  }
  if (t.model?.replanted) {
    figures.replanted = true;
    said.push(`It is ${replantWords(t)}: each year's plant has its one summer to get there and is gone by winter, so it gets there in a season or not at all, and plants.cover counts none of it at a year's end.`);
  }
  // a route between the shortest and the longest stems the library gives: a published band, not a missing figure; a
  // shorter route settles it, so it is the designer's
  const band = knownStem && says === 'unknown' ? { waits_on: 'designer', short: STEM_BAND_SHORT } : {};
  return { says, text: said.join(' '), figures, figures_said: REACH_SAID, rests_on: restsOn, moves, ...(says === 'no' ? { waits_on: 'designer' } : {}), ...band, ...(missingFigure ? { missing_figure: missingFigure } : {}) };
}

// --- trained trees -------------------------------------------------------------------------
//
// A tree trained along the timber is asked the library's questions about living stems. Every plant figure is the
// library's answer, quoted with the observations it rests on; every design figure (stock, ties, target, gap) is the
// structure's. The four things a question says about how a stem is grown come from the structure too: in the
// ground, led and tied (a living member is, by what it is), cut as the plant says, joined if it is an end of a bond.

const upTo = (x) => Math.ceil(x - 1e-9);
const zero = () => Object.fromEntries(SAYS.map((w) => [w, 0]));
// The library's words for a kind of figure (vocab.ts OBSERVATION_STATISTIC), put plainly.
const STATISTIC = { median: 'a median', mean: 'a mean', range: 'the end of a measured range', typical: 'a typical figure', single: 'one stem', count: 'a count', not_said: 'a figure of a kind not said' };
const statWords = (o) => `${STATISTIC[o.statistic] ?? o.statistic}${o.n === null || o.n === undefined ? '' : ` of ${o.n}`} (${o.id})`;
const yearsWords = ([a, b]) => (Math.round(a) === Math.round(b) ? `year ${Math.round(a)}` : `year ${Math.round(a)} to ${Math.round(b)}`);

/** The observation one end of a known low and high came from. */
const endObservation = (a, end) => (a.known ? a.restsOn.find((u) => u.id === a.value[end].from) ?? null : null);

/**
 * The observations a known low and high rest on, as a note cites them, each with the library's standing, or as a
 * guess where what was measured was grown otherwise than asked.
 */
function spanFigures(a, unit) {
  if (!a.known) return [];
  const byObs = new Map();
  for (const end of ['low', 'high']) {
    const o = endObservation(a, end);
    if (!o) continue;
    const was = byObs.get(o.id);
    const v = r1(a.value[end].value);
    byObs.set(o.id, was ? { ...was, value: was.value === v ? v : [was.value, v] } : {
      id: o.id, value: v, unit, status: a.grownDifferently ? 'guess' : STANDING[o.status] ?? 'guess', their_status: o.status,
      read: !!o.read, source: o.source, statistic: o.statistic, n: o.n ?? null, ...(a.grownDifferently ? { grown_differently: a.differences } : {}),
    });
  }
  return [...byObs.values()];
}

/** Every observation an answer used, as a note cites it (for a join, whose value is not one span). */
function usedFigures(a) {
  return a.restsOn.map((o) => ({
    id: o.id, value: o.value, unit: o.unit, status: a.grownDifferently ? 'guess' : STANDING[o.status] ?? 'guess', their_status: o.status,
    read: !!o.read, source: o.source, statistic: o.statistic, n: o.n ?? null, ...(a.grownDifferently ? { grown_differently: a.differences } : {}),
  }));
}

const addFigures = (into, more) => {
  for (const f of more) if (!into.some((g) => g.id === f.id)) into.push(f);
  return into;
};

/**
 * The thickness rule (docs/architecture.md, "Is it thick enough, by its phase?"), over the answers at each end
 * asked: fine only if every end is known and its low end is the bottom of a measured range of stems at or above
 * the target; no if any end is known and its high end is the top of a measured range below it; otherwise unknown.
 * A median, a mean, a typical figure or one stem gives neither.
 */
export function thickWord(answers, targetMm) {
  const isRange = (a, end) => endObservation(a, end)?.statistic === 'range';
  if (answers.length && answers.every((a) => a.known && isRange(a, 'low') && a.value.low.value >= targetMm)) return 'fine';
  if (answers.some((a) => a.known && isRange(a, 'high') && a.value.high.value < targetMm)) return 'no';
  return 'unknown';
}

/** One end's answer in full sentences, against the target: what goes in a note's `more`. */
function endMore(a, targetMm, where) {
  if (!a.known) {
    const said = [`${capital(where)}: unknown. ${a.why}`];
    for (const s of a.alsoSeen.slice(0, 3)) said.push(`Seen and not answering: ${s.id}, ${s.whyNot}.`);
    if (a.alsoSeen.length > 3) said.push(`And ${a.alsoSeen.length - 3} more seen and not answering.`);
    return said;
  }
  const [lo, hi] = [a.value.low.value, a.value.high.value];
  const [lowObs, highObs] = [endObservation(a, 'low'), endObservation(a, 'high')];
  const stance = lo >= targetMm ? `both ends are at or above ${mm(targetMm)}` : hi < targetMm ? `both ends are below ${mm(targetMm)}` : `${mm(targetMm)} lies between them`;
  const said = [`${capital(where)}: ${a.why}`, `Against ${mm(targetMm)}, ${stance}.`];
  if (lowObs?.statistic !== 'range' || highObs?.statistic !== 'range') {
    said.push(`The low end is ${statWords(lowObs)} and the high end ${statWords(highObs)}: only the ends of a measured range of stems say how thin or how thick a stem gets, so this gives neither fine nor no.`);
  } else if (lo < targetMm && hi >= targetMm) {
    said.push('Some stems measured reach it and some do not.');
  }
  if (a.grownDifferently) said.push('What was measured was grown otherwise than asked, so those figures are taken as guesses.');
  return said;
}

// The library's kinds of figure (vocab.ts OBSERVATION_STATISTIC), as a short note names several of them.
const STAT_PLURAL = { median: 'middle figures', mean: 'averages', typical: 'typical figures', single: 'single stems', count: 'counts', not_said: 'figures of a kind not said' };

/** One known end in a short clause: the band, where, and what kind of figure it is. */
function endClause(a, where) {
  const [lowObs, highObs] = [endObservation(a, 'low'), endObservation(a, 'high')];
  const band = `${Math.round(a.value.low.value) === Math.round(a.value.high.value) ? Math.round(a.value.low.value) : `${Math.round(a.value.low.value)} to ${Math.round(a.value.high.value)}`} mm`;
  const kinds = [...new Set([lowObs?.statistic, highObs?.statistic].filter((s) => s && s !== 'range'))];
  const otherwise = a.grownDifferently ? ' from stems grown otherwise (taken as guesses)' : '';
  const but = kinds.length ? `, but those are ${list(kinds.map((k) => STAT_PLURAL[k] ?? k))}${otherwise}` : otherwise ? `,${otherwise}` : '';
  return `measured ${band} ${where}${but}`;
}

/**
 * The thick note for one living member at one phase, from the library's howThick asked at each end given. Pure:
 * everything it needs is handed in, so a test can hand it observations of its own.
 *
 *   c = { questions, taxonId, name, observations, problem?, stock: {diameterMm, ageYears}, grown,
 *         phase: {id, year}, targetMm, ends: [{where, short, alongM}], ours: [figures of the structure's] }
 *
 * `text` is the answer at a glance; `more` every sentence of what it rests on.
 */
export function thickFound(c) {
  const ask = (alongM) => c.questions.howThick({ taxonId: c.taxonId, name: c.name, seasonsSincePlanting: c.phase.year, stock: c.stock, grown: c.grown, alongM: r3(alongM) }, c.observations);
  const answers = c.ends.map((e) => (isNum(e.alongM) ? ask(e.alongM) : null));
  const known = answers.filter(Boolean);
  const says = answers.every(Boolean) ? thickWord(known, c.targetMm) : thickWord(known, c.targetMm) === 'no' ? 'no' : 'unknown';
  const short = (i) => c.ends[i].short ?? c.ends[i].where;
  const clauses = answers.map((a, i) => (a?.known ? endClause(a, short(i)) : null)).filter(Boolean);
  const blank = answers.map((a, i) => (a?.known ? null : short(i))).filter(Boolean);
  let glance = clauses.length ? `Stems of this kind ${clauses.join('; and ')}` : '';
  if (blank.length) glance = glance ? `${glance}, and nothing is known ${list(blank)}` : `Nothing is known of stems of this kind ${list(blank)}`;
  const verdict = says === 'fine' ? ' So it is thick enough.' : says === 'no' ? ' So it falls short.' : '';
  const text = `By year ${c.phase.year} (${c.phase.id}) it must be ${mm(c.targetMm)}. ${glance}.${verdict}`;
  const more = [`${c.name}, by ${c.phase.id} (year ${c.phase.year}), against the ${mm(c.targetMm)} it must reach to count, ${c.ends.length > 1 ? 'at both ends of its run' : 'at its end'}.`];
  answers.forEach((a, i) => more.push(...(a ? endMore(a, c.targetMm, c.ends[i].where) : [`${capital(c.ends[i].where)}: unknown. ${c.ends[i].missing ?? 'How far it is along the stem from the ground cannot be worked out.'}`])));
  if (c.problem) more.push(c.problem);
  const rests = [];
  for (const a of known) addFigures(rests, spanFigures(a, 'mm'));
  addFigures(rests, c.ours ?? []);
  const moves = [];
  for (const a of known) {
    for (const s of a.alsoSeen) {
      if (!s.wouldAnswerAt) continue;
      const words = `A phase at ${yearsWords(s.wouldAnswerAt)} is where a stem of this kind has been measured.`;
      if (!moves.some((mv) => mv.words === words)) moves.push({ words, phase_years: s.wouldAnswerAt.map((y) => Math.round(y)) });
    }
  }
  const figures = {
    phase: c.phase.id,
    year: c.phase.year,
    target_mm: c.targetMm,
    ends: c.ends.map((e, i) => {
      const a = answers[i];
      const out = { where: e.where, along_m: isNum(e.alongM) ? r3(e.alongM) : null, known: !!a?.known };
      if (a?.known) {
        const [lo, hi] = [endObservation(a, 'low'), endObservation(a, 'high')];
        Object.assign(out, { low_mm: r1(a.value.low.value), high_mm: r1(a.value.high.value), low_from: a.value.low.from, high_from: a.value.high.from, low_statistic: lo?.statistic ?? null, high_statistic: hi?.statistic ?? null, low_n: lo?.n ?? null, high_n: hi?.n ?? null, grown_differently: a.grownDifferently, differences: a.differences });
      }
      return out;
    }),
  };
  return { says, text, more, figures, rests_on: rests, moves, answers };
}

/** living.held: a tree does not hold on; it is tied, and the ties are let out as it thickens. Upkeep, not a judgement of the shape. */
function heldFound(mem, standing, onLine = null) {
  const len = isNum(mem.length_m) ? mem.length_m : null;
  const tie = isNum(mem.tie_every_m) && mem.tie_every_m > 0 ? mem.tie_every_m : null;
  const figures = { length_m: len, tie_every_m: tie };
  const more = ['It is a tree, and a tree does not hold on: it is tied in, and each tie is let out as it thickens.'];
  if (tie === null) {
    return { says: 'costs', text: 'Tied in, ties let out as it thickens; the structure does not say how often.', more, figures, rests_on: [], moves: [{ words: 'Say how often it is tied (tie_every_m).' }] };
  }
  // a tie's spacing is a distance along what the stem follows (bower-blender README: distances along a member are
  // measured along what it follows), so the ties are counted along that stretch of the line or cable
  const run = isNum(onLine) ? onLine : len;
  const ties = run === null ? null : upTo(run / tie);
  Object.assign(figures, { ties, run_on_line_m: isNum(onLine) ? r3(onLine) : null });
  if (run !== null) more.push(`${ties} ties is the ${r3(run)} m it is tied along ${mem.along}${isNum(onLine) ? '' : " (taken as the stem's own length: the stretch of the line is not known)"}, over one tie every ${tie} m, rounded up.`);
  if (isNum(onLine) && len !== null) more.push(`The stem itself is ${r3(len)} m long along its own centre at the stock's thickness, which lies off the face of ${mem.along}; that is the length the reach note counts.`);
  const rests = [ourFigure({ id: `${mem.id}.tie_every_m`, value: tie, unit: 'm', standing })];
  return { says: 'costs', text: `Tied in: ${ties === null ? 'a tie' : `${ties} ties,`} one every ${tie} m${run === null ? '' : ` along the ${m(run)} of ${mem.along} it is tied to`}, let out as it thickens.`, more, figures, rests_on: rests, moves: [] };
}

/** living.reach: the stock's length against the run, then how far a tied leader is led in a season. */
function reachFound(q, c) {
  const { name, place, stockLen, counts, phase, obs, problem, ours } = c;
  if (!isNum(place.farM)) return { says: 'unknown', text: 'How far its run ends along the stem cannot be worked out.', more: [`${name}: how far the end of its run is along the stem from the ground cannot be worked out: ${place.missing}.`], figures: {}, rests_on: [], moves: [] };
  const D = place.farM;
  const figures = { to_end_m: r3(D), lead_m: r3(place.leadM), stock_m: stockLen };
  const more = [`${name}: the end of its run is ${m(D)} along the stem from its bed: ${c.route ?? `${m(place.leadM)} of it the lead from its bed`}. Every length here is along the stem's own centre at the stock's thickness, and the lead is straight from the bed to where it is first tied.`];
  if (!isNum(stockLen)) return { says: 'unknown', text: `Its run ends ${m(D)} along the stem from its bed (${c.route ?? `${m(place.leadM)} of lead first`}), and the structure does not give the stock's length.`, more, figures, rests_on: [], moves: [{ words: 'Give the stock its length (stock.length_m).' }] };
  const rests = [...ours];
  if (stockLen >= D) return { says: 'fine', text: `The stock is ${stockLen} m and its run ends ${m(D)} along the stem from its bed (${c.route ?? `${m(place.leadM)} of lead first`}): it is there the day it goes in.`, more, figures, rests_on: rests, moves: [] };
  const short = D - stockLen;
  figures.to_grow_m = r3(short);
  more.push(`The stock is ${stockLen} m long, so it has ${m(short)} to grow.`);
  const led = q.howFarLed({ taxonId: c.taxonId, name }, obs);
  const moves = [{ words: `Stock ${m(D)} long or longer, and it is there the day it goes in.` }];
  if (!led.known) {
    more.push(led.why);
    if (problem) more.push(problem);
    moves.push({ words: `A measured season's growth of a tied leader of ${name} in the plant library would answer this.` });
    return { says: 'unknown', text: `Its run ends ${m(D)} along the stem from its bed (${c.route ?? `${m(place.leadM)} of lead first`}) and the stock is ${stockLen} m; how fast a tied leader of this kind grows is not known.`, more, figures, rests_on: rests, moves };
  }
  addFigures(rests, spanFigures(led, 'm'));
  const [lo, hi] = [led.value.low.value, led.value.high.value];
  const slow = lo > 0 ? upTo(short / lo) : null;
  const fast = hi > 0 ? upTo(short / hi) : null;
  figures.seasons = { slow_end: slow, fast_end: fast };
  more.push(led.why, `At that, it is there ${fast === null ? 'never' : seasonWords(fast)} at the fast end, ${slow === null ? 'never' : seasonWords(slow).replace(/^in its /, 'its ')} at the slow end.`);
  if (led.grownDifferently) more.push('What was measured was grown otherwise than asked, so those figures are taken as guesses.');
  const when = `there by season ${fast ?? 'never'} to ${slow ?? 'never'}`;
  if (!counts || !phase) {
    more.push('The structure gives no phase by which it must be there, so nothing is set against that.');
    return { says: 'unknown', text: `Its run ends ${m(D)} along the stem from its bed (${c.route ?? `${m(place.leadM)} of lead first`}) and the stock is ${stockLen} m: ${when}, and no phase says by when it must be.`, more, figures, rests_on: rests, moves };
  }
  const Y = phase.year;
  const says = slow !== null && slow <= Y ? 'fine' : fast === null || fast > Y ? 'no' : 'unknown';
  const against = says === 'fine' ? `in time for year ${Y} even at the slow end` : says === 'no' ? `too late for year ${Y} even at the fast end` : `in time for year ${Y} only at the fast end`;
  return { says, text: `Its run ends ${m(D)} along the stem from its bed (${c.route ?? `${m(place.leadM)} of lead first`}) and the stock is ${stockLen} m: ${when}, ${against}.`, more, figures, rests_on: rests, moves };
}

/** living.bend: the run's tightest bend against how tightly a young stem of the stock's thickness bends. */
function bendFound(q, c) {
  const { mem, name, stockMm, obs, problem, standing } = c;
  const R = isNum(mem.tightest_bend_m) ? mem.tightest_bend_m : null;
  if (R === null) return { says: 'fine', text: 'It runs straight: there is no bend to ask about.', more: [], figures: { tightest_bend_m: null }, rests_on: [], moves: [] };
  const figures = { tightest_bend_m: R, at_m: mem.tightest_bend_at_m ?? null, stock_mm: stockMm };
  const rests = [ourFigure({ id: `${mem.id}.tightest_bend_m`, value: R, unit: 'm', standing })];
  const more = [`${name}: its tightest bend is ${R} m in radius${isNum(mem.tightest_bend_at_m) ? `, ${r1(mem.tightest_bend_at_m)} m along its run` : ''}.`];
  if (!isNum(stockMm)) return { says: 'unknown', text: `Its tightest bend is ${R} m in radius, and the structure does not give the stock's diameter.`, more, figures, rests_on: rests, moves: [{ words: "Give the stock's diameter (stock.diameter_mm)." }] };
  const a = q.howTightBend({ taxonId: c.taxonId, name, stemDiameterMm: stockMm }, obs);
  if (!a.known) {
    more.push(a.why);
    if (problem) more.push(problem);
    return { says: 'unknown', text: `Its tightest bend is ${R} m in radius; how tightly a ${mm(stockMm)} stem of this kind bends is not known.`, more, figures, rests_on: rests, moves: [{ words: `A measured least bend for a stem of ${name} ${mm(stockMm)} across would answer this.` }] };
  }
  addFigures(rests, spanFigures(a, 'm'));
  const [lo, hi] = [a.value.low.value, a.value.high.value];
  const says = R >= hi ? 'fine' : R < lo ? 'no' : 'unknown';
  Object.assign(figures, { least_radius_m: [lo, hi] });
  more.push(a.why);
  if (a.grownDifferently) more.push('What was measured was grown otherwise than asked, so those figures are taken as guesses.');
  const then = says === 'fine' ? 'gentler than any stem measured needed' : says === 'no' ? 'tighter than any stem measured was bent without harm' : 'tight enough for some stems measured and not others';
  return { says, text: `Its tightest bend is ${R} m in radius, ${then} (${lo} to ${hi} m at ${mm(stockMm)}).`, more, figures, rests_on: rests, moves: says === 'fine' ? [] : [{ words: `A bend no tighter than ${hi} m.` }] };
}

/** How far along what it follows a member is tied: from from_m to to_m (the end where none is given), along the line or cable. */
function runOnLine(mem, things) {
  const s = things.get(mem.along);
  if (!s?.points || s.points.length < 2) return null;
  const full = along(s.points).at(-1);
  const from = isNum(mem.from_m) ? mem.from_m : 0;
  const to = isNum(mem.to_m) ? mem.to_m : full;
  return to > from ? to - from : null;
}

/** A stem's length from its bed, in its parts: the lead, then each member along what it is tied to. */
function routeWords(mem, byId, place) {
  if (place.missing) return null;
  const chain = [mem];
  for (let at = mem; at.after && byId.get(at.after) && !chain.includes(byId.get(at.after)); at = byId.get(at.after)) chain.unshift(byId.get(at.after));
  return `${m(place.leadM)} of lead, then ${list(chain.map((x) => `${m(x.length_m)} tied to ${x.along}`))}`;
}

/** Where a member is along its plant's stem from the ground: the lead from the bed to the first member, then each member it grows on from. */
function placeOf(mem, byId, bed, leadOf = null) {
  const chain = [mem];
  for (let at = mem; at.after; ) {
    const next = byId.get(at.after);
    if (!next) return { missing: `it grows on from "${at.after}", which is not a living member of the structure` };
    if (chain.includes(next)) return { missing: 'the members it grows on from go round in a ring' };
    chain.unshift(next);
    at = next;
  }
  if (!bed) return { missing: 'its plant has no bed in the structure' };
  if (!isPoint(bed.at_m)) return { missing: `its bed "${bed.id}" has no place` };
  for (const x of chain) if (!Array.isArray(x.points_m) || !x.points_m.length || !x.points_m.every(isPoint) || !isNum(x.length_m)) return { missing: `"${x.id}" has no points or length worked out` };
  // the lead, by the one function the conversion's notes use too (pipeline/structure.mjs stemLeadM)
  const leadM = leadOf?.(mem) ?? dist(bed.at_m, chain[0].points_m[0]);
  const nearM = leadM + chain.slice(0, -1).reduce((s, x) => s + x.length_m, 0);
  return { leadM, nearM, farM: nearM + mem.length_m, missing: null };
}

/** What whatGreenWood says of a taxon, in figures: its own, each with its standing and read flag, and a relative's, named as such. */
function woodFigures(a) {
  const one = (o, extra = {}) => ({ id: o.id, quantity: o.quantity, value: o.value, unit: o.unit, statistic: o.statistic, n: o.n ?? null, status: STANDING[o.status] ?? 'guess', their_status: o.status, read: !!o.read, source: o.source, part: o.subject?.part, ...extra });
  return {
    own: a.restsOn.map((o) => one(o)),
    relatives: a.alsoSeen.filter((o) => o.subject?.relation === 'relative').map((o) => one(o, { relative: o.subject.name, why_not: o.whyNot })),
    other: a.alsoSeen.filter((o) => o.subject?.relation !== 'relative').map((o) => one(o, { why_not: o.whyNot })),
  };
}

/**
 * What the plant library's `whatGreenWood` says of one kind's green wood, for the building side's standing check,
 * which may hold no plant figure: each figure with the observation it came from, its standing, one sentence of why,
 * and the library's rests-on and also-seen lines. A relative's figure or a specific gravity is never this kind's: the
 * library keeps them apart, and here they are in `more` only. With it, the living.wood note. Pure.
 */
export function greenWoodOf(q, taxonId, name, observations) {
  const a = q.whatGreenWood({ taxonId, name }, observations);
  const v = a.value;
  const field = (span) => (span ? { low: span.low.value, high: span.high.value, from: span.low.from === span.high.from ? span.low.from : [span.low.from, span.high.from] } : null);
  const entry = {
    stiffness_mpa: field(v?.stiffness ?? null),
    bending_strength_mpa: field(v?.strength?.bending ?? null),
    weight_kg_m3: field(v?.weightPerVolume ?? null),
  };
  // the standing of what is given: the least of the figures used (guess below book below measured), none where nothing is
  const standings = a.restsOn.map((o) => STANDING[o.status] ?? 'guess');
  entry.standing = !standings.length ? null : standings.includes('guess') ? 'guess' : standings.includes('book') ? 'book' : standings.includes('given') ? 'given' : 'measured';
  entry.why = a.why;
  const more = [
    ...a.restsOn.map((o) => `Rests on ${o.id}: ${o.how}, measured on ${o.subject?.part === 'stem' ? 'stems' : o.subject?.part === 'branch' ? 'branches' : 'aerial roots'} (${IN_WORDS[o.status] ?? o.status}; ${o.read ? `source read: ${o.source}` : `source not read: ${o.source}, as told by ${o.via ?? 'an account not named'}`}).`),
    ...a.alsoSeen.map((o) => `Seen and not this kind's figure: ${o.id}, ${o.whyNot}.`),
  ];
  entry.more = more;

  const missing = [...(entry.stiffness_mpa ? [] : ['its stiffness']), ...(entry.weight_kg_m3 ? [] : ['the weight of the living wood'])];
  const notStem = a.restsOn.filter((o) => o.subject?.part !== 'stem');
  let says;
  let text;
  if (missing.length) {
    says = 'unknown';
    text = `Nothing measured gives ${list(missing)}${a.known ? `; what is known rests on ${a.restsOn.length} figure${a.restsOn.length === 1 ? '' : 's'}${notStem.length ? `, measured on ${notStem.some((o) => o.subject?.part === 'branch') ? 'branches' : 'roots'}, not stems` : ''}` : ''}.`;
  } else if (notStem.length) {
    says = 'unknown';
    text = `Its stiffness and weight are known, but measured on ${notStem.some((o) => o.subject?.part === 'branch') ? 'branches' : 'roots'}, not this kind's stems.`;
  } else {
    says = 'fine';
    text = `Its stiffness and weight are measured on this kind's stems.`;
  }
  const rests = a.restsOn.map((o) => ({ id: o.id, value: o.value, unit: o.unit, status: STANDING[o.status] ?? 'guess', their_status: o.status, read: !!o.read, source: o.source, statistic: o.statistic, n: o.n ?? null }));
  const found = { says, text, more: [a.why, ...more], figures: { taxon: taxonId, ...entry, more: undefined }, rests_on: rests, moves: says === 'fine' ? [] : [{ words: `Green wood of ${name}'s own stems, tested for stiffness and weighed as cut, entered in the plant library.` }] };
  return { entry, found };
}

/** bond.join: has the library seen stems of these kinds join, brought together this way? */
function joinFound(q, b, ends, standing) {
  const plan = Array.isArray(b.plan) ? b.plan : [];
  const tested = plan.find((s) => s?.state === 'tested');
  const carry = `Nothing read says when a join begins to carry, so ${tested ? `the plan's "tested by ${tested.by}"` : 'a plan that counts on it carrying by any year'} has no measurement behind it.`;
  const geometry = isNum(b.gap_mm) ? `The building side's figures: ${r1(b.gap_mm)} mm between the barks as they go in, crossing at ${isNum(b.angle_deg) ? `${r1(b.angle_deg)} degrees` : 'an angle not worked out'}.` : `The building side's figures: the gap between the barks is not worked out (${b.gap_unknown ?? 'not said why'})${isNum(b.angle_deg) ? `, crossing at ${r1(b.angle_deg)} degrees` : ''}.`;
  const ours = [];
  if (isNum(b.gap_mm)) ours.push(ourFigure({ id: `${b.id}.gap_mm`, value: b.gap_mm, unit: 'mm', standing }));
  if (isNum(b.angle_deg)) ours.push(ourFigure({ id: `${b.id}.angle_deg`, value: b.angle_deg, unit: 'degrees', standing }));
  const figures = { how: b.how ?? null, held_by: b.held_by ?? null, bark: b.bark ?? null, gap_mm: b.gap_mm ?? null, angle_deg: b.angle_deg ?? null };

  if (ends.some((e) => e.timber)) {
    return { says: 'unknown', text: 'A stem held to timber: nothing in the plant library is about that.', more: ['Nothing in the plant library is about a stem held to timber, so nothing says whether the wood grows round what holds it, or how soon.', geometry, carry], figures, rests_on: ours, moves: [{ words: 'A test of a stem held to timber the way this one is, grown and recorded.' }] };
  }
  if (ends.length !== 2 || ends.some((e) => e.missing)) {
    return { says: 'unknown', text: `It cannot be asked: ${list(ends.filter((e) => e.missing).map((e) => e.missing)) || 'it does not join exactly two stems'}.`, more: [], figures, rests_on: [], moves: [] };
  }
  const [A, B] = ends;
  const ask = { taxonA: A.taxonId, taxonB: B.taxonId, nameA: A.name, nameB: B.name, method: b.how };
  if (typeof b.held_by === 'string') ask.heldBy = b.held_by;
  if (typeof b.bark === 'string') ask.bark = b.bark;
  const a = q.haveJoined(ask, A.obs, B.obs);
  const v = a.value;
  const says = v?.seen === 'no' ? 'no' : v?.shareTaken ? 'costs' : 'unknown';
  const rests = addFigures(usedFigures(a), ours);
  Object.assign(figures, { seen: v?.seen ?? 'unknown', pairs_seen_joined: v?.pairsSeenJoined?.value ?? null, share_taken: v?.shareTaken ? [v.shareTaken.low.value, v.shareTaken.high.value] : null, seasons_to_merged_wood: v?.seasonsToMergedWood ? [v.seasonsToMergedWood.low.value, v.seasonsToMergedWood.high.value] : null, seasons_to_shared_ring: v?.seasonsToSharedRing ? [v.seasonsToSharedRing.low.value, v.seasonsToSharedRing.high.value] : null });
  const pairs = v?.pairsSeenJoined ? ` (${v.pairsSeenJoined.value} pairs)` : '';
  const same = A.taxonId === B.taxonId;
  const share = v?.shareTaken ? (v.shareTaken.low.value === v.shareTaken.high.value ? r3(v.shareTaken.low.value) : `${r3(v.shareTaken.low.value)} to ${r3(v.shareTaken.high.value)}`) : null;
  const text = v?.seen === 'no'
    ? `${same ? 'Stems of this kind were' : `${A.name} and ${B.name} were`} tried in pairs and none joined.`
    : v?.seen === 'yes'
      ? `${same ? 'Stems of this kind have' : `${A.name} and ${B.name} have`} been seen joined${pairs}, but ${share ? `only a share of ${share} took: plan spares` : 'how often a join takes, and how soon, is not known'}.`
      : `No join of ${same ? 'stems of this kind' : `${A.name} with ${B.name}`} has been seen${share ? `; a share of ${share} took: plan spares` : ''}.`;
  const more = [`${capital(b.how ?? 'how not said')}, ${b.held_by ?? 'what holds it not said'}, bark ${b.bark ?? 'not said'}.`, a.why];
  if (says === 'costs') more.push(`So not every join takes (a share of ${share}): plan spare stems or spare joins.`);
  if (says === 'unknown' && v?.seen === 'yes') more.push('Seen joined is not how often a join takes: with no count of the pairs tried, nothing says how many of these would.');
  for (const s of a.alsoSeen.slice(0, 3)) more.push(`Seen and not answering: ${s.id}, ${s.whyNot}.`);
  if (a.grownDifferently) more.push('What was seen was not done as asked, so the figures it rests on are taken as guesses.');
  more.push(geometry, carry);
  for (const e of ends) if (e.problem && !more.includes(e.problem)) more.push(e.problem);
  const moves = says === 'fine' ? [] : [{ words: "A count of pairs tried and pairs that took, for these two kinds brought together this way, would answer how often it takes; Bower's own record is where it comes from." }];
  return { says, text, more, figures, rests_on: rests, moves };
}

// --- a grown run ---------------------------------------------------------------------------
//
// `npm run bonds -- <structure folder>` (pipeline/bonds.mjs) grows a design's trained stems in the plant simulator and
// writes scenes/<folder name>/bonds/bonds.json, which says the state of the folder it was grown from (`of`). A grown
// run ranks below anything measured and above nothing: its thickening is a provisional assumption, so every figure
// from it is a guess. A run for any other state of the folder answers nothing.

/**
 * The designer's one command for a growth run, as a note or a move says it: the table's own (bower.table grow, which
 * runs table/grow.mjs and the pipeline's bonds.mjs). Nothing a designer reads names the pipeline's npm script.
 */
export const GROW_COMMAND = 'python -m bower.table grow';
export const growCommand = (folder) => `${GROW_COMMAND} ${folder ?? '<folder>'}`;

/** The grown run beside a folder: usable only where it was grown from the folder as it now stands. */
/**
 * How old the grown run in a folder is against the structure, in one line for the head of the answer: of this very
 * state, or behind it by the moves the folder's journal records since the run was written (its file's time). Null
 * where there is no run. { line, same, moves_since, file, grown_on }.
 */
export function grownAge(file, of, folder) {
  if (!file || !existsSync(file)) return null;
  let r = null;
  try { r = JSON.parse(readFileSync(file, 'utf8')); } catch { return { line: `A grown run is at ${file}, and it cannot be read.`, same: false, moves_since: null, file, grown_on: null }; }
  let when = null;
  try { when = statSync(file).mtime; } catch {}
  const on = when ? when.toISOString().slice(0, 16).replace('T', ' ') : null;
  if (r?.of === of) return { line: `The grown run (${GROW_COMMAND}${on ? `, ${on} UTC` : ''}) is of this very state of the folder.`, same: true, moves_since: [], file, grown_on: on };
  let since = null;
  try {
    since = readFileSync(join(folder, 'journal.jsonl'), 'utf8').split(String.fromCharCode(10)).filter(Boolean).map((l) => { try { return JSON.parse(l); } catch { return null; } })
      .filter((e) => e && when && Date.parse(e.at) > when.getTime()).map((e) => `${e.did} ${e.thing ?? ''}`.trim());
  } catch { since = null; }
  const moves = since === null ? 'the moves since are not in a journal' : since.length ? `${since.length} move${since.length === 1 ? '' : 's'} since: ${since.slice(0, 6).join(', ')}${since.length > 6 ? ` and ${since.length - 6} more` : ''}` : 'the journal records no move since it was written, so the folder was changed some other way';
  return { line: `The grown run (${GROW_COMMAND}${on ? `, ${on} UTC` : ''}) is of an earlier state of the folder, so it answers nothing here: ${moves}.`, same: false, moves_since: since, file, grown_on: on };
}

/** Where a growth run (bower.table grow, through pipeline/bonds.mjs) writes the grown run for a folder: scenes/<the structure's name>/bonds/bonds.json. */
export function grownFileOf(folder, structure) {
  return join(here, '..', 'scenes', basename(String(structure?.name ?? basename(resolve(folder)))), 'bonds', 'bonds.json');
}

export function grownRun(file, of) {
  if (!file || !existsSync(file)) return { run: null, other: null };
  try {
    const r = JSON.parse(readFileSync(file, 'utf8'));
    if (r?.schema !== 'drawings-in-code.bonds/1' || !Array.isArray(r.members)) return { run: null, other: `${file} is not a grown run's report (${GROW_COMMAND} writes one)` };
    if (r.of === of) return { run: r, other: null, file };
    return { run: null, other: typeof r.of === 'string' ? `A grown run exists (${GROW_COMMAND}) for an earlier state of this folder, so it answers nothing here.` : `A grown run exists (${GROW_COMMAND}) that does not say which state of the folder it was grown from, so it answers nothing here.` };
  } catch (error) {
    return { run: null, other: `The grown run at ${file} could not be read: ${error.message.split('\n')[0]}` };
  }
}

/** What a grown run says of one member at one phase: a band at its foot and at each of its bonds, or null. */
function grownAt(run, memId, phaseId) {
  const mem = run?.members?.find((x) => x.id === memId);
  const row = mem?.phases?.find((p) => p.phase === phaseId);
  if (!row) return null;
  const band = (b) => (b && isNum(b.low) && isNum(b.high) ? { low: b.low, high: b.high } : null);
  // a foot figure that is not this stem's own: the plant's thickest of several stems (the join runs), or the thickest
  // of several stems led one way (a plain run). Said, and kept out of the word for this stem's own count
  const shared = (mem.footIs === 'plant' || mem.footIs === 'lead') && mem.footOf > 1 ? { of: mem.footIs, stems: mem.footOf } : null;
  // a stem the run gives as cut away or dead at its foot (npm run bonds footGone): said, and no figure
  const out = { foot: row.footGone ? null : band(row.foot), bonds: (row.bonds ?? []).map((b) => ({ id: b.id, ...band(b) })).filter((b) => isNum(b.low)), shared, gone: !!row.footGone };
  return out.foot || out.bonds.length || out.gone ? out : null;
}

/** Words for a foot figure that is not one stem's own (grownAt `shared`). */
const sharedWords = (sh) => (sh.of === 'plant' ? `one figure for the plant's ${sh.stems} stems: the thickest` : `the thickest of the ${sh.stems} stems led this way`);

/**
 * What the simulator did to a plant, by the code a grown run's cover falls carry (bonds.mjs: the types of the
 * gardener's events between the two phases, Horti-code-ture vocab.ts GARDENER_EVENT, and what engine.ts does for
 * each), in plain words. TAKES_STEM: the events that cut stem away; the rest take none.
 */
export const TAKES_STEM = {
  trim_to_bounds: 'the gardener trimmed it to bounds (free shoots standing out from the structure further than a set distance and holding nothing, cut off where they leave it)',
  shorten_side_shoots: 'the gardener shortened its side shoots (each cut back, everything beyond the cut going with it)',
  hard_prune: 'the gardener pruned it hard (whole stems, or every stem, taken back to a height)',
  spur_prune: 'the gardener spur-pruned it (shoots cut back to two or three buds)',
  cut_at: 'the gardener cut a stem through at a named place, and what was left with no way down to its roots went with it',
  annual_replant: "it was taken out and set out new, as a kind replanted each year",
  replace_failed_perennial: 'a dead plant was replaced with a new one',
};
const TAKES_NO_STEM = {
  plant: 'planted it', train_leader: 'trained its leader', tie_in: 'tied it in', untie_or_reposition: 'untied or moved a stem', bind: 'bound two stems together',
  loosen_tie: 'loosened a tie', monitor: 'looked it over', water: 'watered it', feed_or_mulch: 'fed or mulched it', deadhead_or_select_flowers: 'took off flowers',
};
// recorded by the simulator but not acted on (engine.ts: "the model does not yet act on this kind of event")
const NOT_ACTED_ON = new Set(['thin_canopy', 'remove_problem_growth']);

/** A grown run's fall in a support's cover as one sentence: what fell, between which phases, and why in plain words. */
export function fallSentence(f, sid, mm = (x) => `${Math.round(x * 100) / 100} m`) {
  const cut = [];
  const other = [];
  const unread = [];
  let plain = null;
  for (const raw of f.why ?? []) {
    const m = /^(\S+): (.*)$/.exec(raw);
    const [who, code] = !f.plant && m ? [m[1], m[2]] : [null, raw];
    const of = who ? ` (${who})` : '';
    if (TAKES_STEM[code]) cut.push(`${TAKES_STEM[code]}${of}`);
    else if (TAKES_NO_STEM[code]) other.push(`${TAKES_NO_STEM[code]}${of}`);
    else if (NOT_ACTED_ON.has(code)) other.push(`asked for ${code.replace(/_/g, ' ')}${of}, which the simulator records but does not act on`);
    else if (/^the plant is (\w+)$/.test(code)) cut.push(`${who ?? 'the plant'} is ${/^the plant is (\w+)$/.exec(code)[1]} in the run`);
    else if (code === 'the simulator records nothing that took stem away') plain = 'the simulator records nothing it did then that took stem away (a stem it let go of is not a cut), so why is not known here';
    else unread.push(`${who ? `${who}: ` : ''}the simulator gives the reason as ${code}`);
  }
  const why = [
    ...cut,
    ...unread,
    ...(plain ? [plain] : []),
    ...(other.length ? [`${cut.length || unread.length || plain ? 'besides, the gardener ' : 'the gardener only '}${list(other)}${cut.length || unread.length || plain ? '' : ', which takes no stem away, so why is not known here'}`] : []),
  ];
  const run = f.run === 'as_modelled' ? 'as modelled' : `in the run at the ${f.run} end of the growth figures`;
  return `${f.plant ? `${f.plant}'s cover of ${sid}` : `The cover of ${sid}`} falls from ${mm(f.from_m)} by ${f.from_phase} to ${mm(f.to_m)} by ${f.phase} (${run}): ${why.length ? why.join('; ') : 'the run gives no reason'}.`;
}

/** The same low and high rule over a grown run's bands: fine if every low is at or above the target, no if any high falls short. */
export function grownWord(g, targetMm) {
  const bands = [g.foot, ...g.bonds].filter(Boolean);
  if (!bands.length) return 'unknown';
  if (bands.every((b) => b.low >= targetMm)) return 'fine';
  if (bands.some((b) => b.high < targetMm)) return 'no';
  return 'unknown';
}

const bandMm = (b) => (Math.round(b.low) === Math.round(b.high) ? mm(b.low) : `${Math.round(b.low)} to ${mm(b.high)}`);

// --- the record ----------------------------------------------------------------------------
//
// What was seen on this building (bower-blender bower/record.py): record.jsonl beside the structure, one line for
// each thing measured (a living member's `diameter_mm` at `at_m` along it) or seen (a bond's `state`), each with its
// day (`on`). The table's Python side refuses a wrong line; here a line that cannot be read is told, not used.
// A measurement is the building's own, so its standing is measured: it outranks every figure the library or a
// grown run gives.
//
// Days and years: `planted_on` in structure.json is the day it was planted, and phase year n falls on that day n
// years on, after n growing seasons. That is how pipeline/bonds.mjs (`phaseCalendar`) turns a phase year into a
// date, from its planting year and planting day; here both come from `planted_on`.

const RECORD_FILE = 'record.jsonl';
// The ladder a bond climbs, in the record's and the plan's words (bower/record.py SEEN; the plan adds planned). merged_wood
// and shared_ring are what a cut section shows of a join that has grown over, so they stand above it.
const LADDER = ['planned', 'held', 'grown_over', 'merged_wood', 'shared_ring', 'tested'];
const STATE_WORDS = { planned: 'planned', held: 'held', grown_over: 'grown over', merged_wood: 'merged wood', shared_ring: 'a shared ring', tested: 'tested', parted: 'parted' };

/** The lines of a folder's record, each with its line number; none where there is no record. */
export function readRecord(folder) {
  const file = join(folder, RECORD_FILE);
  if (!existsSync(file)) return { lines: [], problem: null };
  const lines = [];
  const wrong = [];
  readFileSync(file, 'utf8').split(/\r?\n/).forEach((text, i) => {
    if (!text.trim()) return;
    try {
      const line = JSON.parse(text);
      if (!line || typeof line.about !== 'string' || typeof line.on !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(line.on)) throw new Error('it has no thing it is about or no day');
      lines.push({ ...line, n: i + 1 });
    } catch (error) {
      wrong.push(`line ${i + 1}: ${error.message}`);
    }
  });
  return { lines, problem: wrong.length ? `Some lines of ${RECORD_FILE} could not be read and are not used (${wrong.join('; ')}).` : null };
}

/** Phase years as dates, from the day it was planted: year n is that day n years on. Null where no day is given. */
export function calendarOf(plantedOn) {
  if (typeof plantedOn !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(plantedOn)) return null;
  const y0 = Number(plantedOn.slice(0, 4));
  const day = plantedOn.slice(5);
  return {
    plantedOn,
    dayOf: (n) => `${y0 + n}-${day}`,
    /** Growing seasons after planting by a day: the anniversaries of planting that have come. */
    seasonsAt: (iso) => Number(iso.slice(0, 4)) - y0 - (iso.slice(5) < day ? 1 : 0),
  };
}

const latest = (xs) => xs.reduce((a, b) => (b.on > a.on || (b.on === a.on && b.n > a.n) ? b : a));
const measuredFigure = (line) => ({ id: `record.${line.about}.${line.on}.line${line.n}`, value: line.diameter_mm, unit: 'mm', status: 'measured', read: true, source: `${RECORD_FILE} line ${line.n}, ${line.on}, by ${line.by ?? 'not said'}`, at_m: line.at_m ?? null });

/**
 * record.stems for one living member: its latest measurement against what it must reach and by when, and against
 * what a grown run for this state or an observation gives for that same season. Pure: everything is handed in.
 *
 *   c = { lines (its measurements), counts: {diameter_mm, by} | null, phase: {id, year} | null, cal, today,
 *         nearM (how far its start is along the stem from the ground, or null), footM (the library's FOOT_M),
 *         grownFoot(season) -> {low, high} | null, observed(season, alongM) -> library answer | null }
 */
export function recordStemFound(c) {
  const last = latest(c.lines);
  const s = c.cal.seasonsAt(last.on);
  const target = c.counts?.diameter_mm ?? null;
  const rests = [measuredFigure(last)];
  const at = isNum(last.at_m) ? last.at_m : null;
  const alongM = at !== null && isNum(c.nearM) ? c.nearM + at : null;
  const figures = { measured_mm: last.diameter_mm, on: last.on, at_m: at, seasons: s, target_mm: target, due: null };
  const head = `Measured ${mm(last.diameter_mm)}${at === null ? '' : ` ${Math.round(at * 100) / 100} m along it`} on ${last.on}, ${s} season${s === 1 ? '' : 's'} after planting`;
  const more = [`The record's latest measurement: ${RECORD_FILE} line ${last.n}, ${last.diameter_mm} mm${at === null ? '' : ` at ${at} m along the member`}, on ${last.on}, by ${last.by ?? 'a means not said'}. A measurement is the building's own: its standing is measured.`];
  if (c.lines.length > 1) more.push(`${c.lines.length} measurements are recorded; the latest is told.`);
  let says = 'unknown';
  let tail;
  if (target === null || !c.phase) {
    tail = 'nothing says what it must reach, or by when.';
  } else {
    const due = c.cal.dayOf(c.phase.year);
    figures.due = due;
    const reached = c.lines.filter((l) => l.diameter_mm >= target);
    if (reached.length) {
      const first = reached.reduce((a, b) => (b.on < a.on ? b : a));
      if (first !== last) rests.push(measuredFigure(first));
      says = 'fine';
      tail = `it has been measured at or above the ${mm(target)} it must reach (${mm(first.diameter_mm)} on ${first.on}).`;
    } else if (c.today >= due) {
      says = 'no';
      tail = `it had to be ${mm(target)} by ${due} (${c.phase.id}), and is ${mm(target - last.diameter_mm)} short.`;
    } else {
      const left = c.phase.year - s;
      tail = `it has ${mm(target - last.diameter_mm)} to go to ${mm(target)} in ${left} season${left === 1 ? '' : 's'}, by ${due} (${c.phase.id}).`;
    }
  }
  // against what the simulator grew, or the library measured, for that same season and place
  const against = [];
  const footHere = alongM !== null && alongM <= c.footM;
  const g = footHere && s >= 1 ? c.grownFoot?.(s) : null;
  if (g) {
    const d = last.diameter_mm;
    const by = d < g.low ? `${mm(g.low - d)} behind` : d > g.high ? `${mm(d - g.high)} ahead of` : 'within';
    against.push(`${by} the simulator's ${bandMm(g)} at the foot for that season (a guess)`);
    more.push(`As grown by the simulator for this state of the folder, ${s} seasons after planting, at the foot: ${bandMm(g)}. Its thickening is a provisional assumption, so that figure is a guess; the measurement is ${by.replace(' of', '')} it.`);
    figures.grown = { low: g.low, high: g.high, season: s };
  } else if (c.grownFoot && alongM !== null && !footHere) {
    more.push('The grown run gives a figure at the foot and at each bond; this measurement is at neither, so it is not set against it.');
  }
  const a = alongM !== null && s >= 0 ? c.observed?.(s, alongM) : null;
  if (a?.known) {
    const d = last.diameter_mm;
    const [lo, hi] = [a.value.low.value, a.value.high.value];
    const by = d < lo ? `${mm(lo - d)} behind` : d > hi ? `${mm(d - hi)} ahead of` : 'within';
    against.push(`${by} the ${Math.round(lo)} to ${mm(hi)} stems of this kind were measured at`);
    more.push(`The plant library for that season and place: ${a.why}`, `The measurement is ${by.replace(' of', '')} that.`);
    figures.observed = { low: lo, high: hi, season: s };
    addFigures(rests, spanFigures(a, 'mm'));
  } else if (a) {
    more.push(`The plant library has nothing to set it against for that season and place: ${a.why}`);
  }
  const text = `${head}: ${tail}${against.length ? ` That is ${list(against)}.` : ''}`;
  return { says, text, more, figures, rests_on: rests, moves: [] };
}

/** record.bonds for one bond: its latest recorded state and day against its plan, as of `today`. Pure. */
export function recordBondFound(c) {
  const { lines, plan, phaseYear, cal, today } = c; // c.clock: today is the system clock's
  const last = latest(lines);
  const rests = [{ id: `record.${last.about}.${last.on}.line${last.n}`, value: last.state, unit: 'state', status: 'measured', read: true, source: `${RECORD_FILE} line ${last.n}, ${last.on}, by ${last.by ?? 'not said'}` }];
  const figures = { state: last.state, on: last.on, today, due: [] };
  const more = [`The record's latest state: ${RECORD_FILE} line ${last.n}, ${STATE_WORDS[last.state] ?? last.state}, on ${last.on}, by ${last.by ?? 'a means not said'}.`, `Judged as of ${today}, ${c.dayFrom ?? (c.clock ? 'the system date' : 'the day given')}.`];
  const head = `Recorded ${STATE_WORDS[last.state] ?? last.state} on ${last.on}`;
  if (last.state === 'parted') return { says: 'no', text: `${head}: the join has parted.`, more, figures, rests_on: rests, moves: [{ words: 'A new join, or a plan that does without this one.' }] };
  const rank = LADDER.indexOf(last.state);
  const steps = (Array.isArray(plan) ? plan : []).filter((st) => st && LADDER.includes(st.state)).map((st) => ({ ...st, year: phaseYear(st.by) }));
  const unplaced = steps.filter((st) => !Number.isInteger(st.year));
  const due = steps.filter((st) => Number.isInteger(st.year) && cal.dayOf(st.year) <= today).map((st) => ({ ...st, day: cal.dayOf(st.year) }));
  figures.due = due.map((st) => ({ state: st.state, by: st.by, day: st.day }));
  const behind = due.filter((st) => LADDER.indexOf(st.state) > rank);
  if (behind.length) {
    const st = behind.reduce((a, b) => (LADDER.indexOf(b.state) > LADDER.indexOf(a.state) ? b : a));
    return { says: 'no', text: `${head}, but the plan has it ${STATE_WORDS[st.state]} by ${st.day} (${st.by}), which has passed.`, more, figures, rests_on: rests, moves: [] };
  }
  if (unplaced.length) {
    more.push(`The plan names ${list(unplaced.map((st) => `"${st.by}"`))}, which ${unplaced.length === 1 ? 'is' : 'are'} not a phase of the structure.`);
    return { says: 'unknown', text: `${head}; some steps of its plan name a phase the structure does not have.`, more, figures, rests_on: rests, moves: [] };
  }
  const next = steps.filter((st) => cal.dayOf(st.year) > today).sort((a, b) => a.year - b.year)[0];
  const done = due.length ? `as far as every step due by ${today} (${list(due.map((st) => `${STATE_WORDS[st.state]} by ${st.by}`))})` : `and no step of its plan is due by ${today}`;
  return { says: 'fine', text: `${head}, ${done}.${next ? ` Next: ${STATE_WORDS[next.state]} by ${cal.dayOf(next.year)} (${next.by}).` : ''}`, more, figures, rests_on: rests, moves: [] };
}

// --- the answer ----------------------------------------------------------------------------

/** What the plants say of the structure in a folder: the whole voice, as one object. */
/**
 * Every move in one answer that makes a new plant or a new bed names ids that no other move of the answer and nothing in
 * the design uses. The trials pick an id free in the design (n1, bed1, ...) without knowing what other offers picked, so
 * two offers taken together could make the same plant twice, the second silently moving the first. Here, in the order
 * the moves stand, each new id is given the next one free across the whole answer (n1, n2, ...), wherever the move names
 * it: its commands, its words and its figures. Exported for the test.
 */
export function renameNewIds(notes, designIds) {
  const used = new Set(designIds);
  const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const deep = (v, f) => (typeof v === 'string' ? f(v) : Array.isArray(v) ? v.map((x) => deep(x, f)) : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, deep(x, f)])) : v);
  for (const n of notes) {
    if (!Array.isArray(n.moves)) continue;
    n.moves = n.moves.map((mv) => {
      const cmds = [mv?.command, ...(Array.isArray(mv?.commands) ? mv.commands : [])].filter((c) => typeof c === 'string');
      const made = [...new Set(cmds.map((c) => c.match(/bower\.table (?:plant|bed|span) \S+ (\S+)/)?.[1]).filter((id) => id && !designIds.has(id)))];
      if (!made.length) return mv;
      const to = new Map();
      for (const id of made) {
        const stem = id.replace(/\d+$/, '') || id;
        let k = 1;
        while (used.has(`${stem}${k}`)) k += 1;
        used.add(`${stem}${k}`);
        to.set(id, `${stem}${k}`);
      }
      if ([...to].every(([a, b]) => a === b)) return mv;
      const re = new RegExp(`(?<![\\w.\\-])(${made.map(esc).join('|')})(?![\\w\\-]|\\.\\w)`, 'g');
      return deep(mv, (s) => s.replace(re, (x) => to.get(x) ?? x));
    });
  }
}

export async function speak(folder, lib = null, { grown = null, today = null, shown = null, crowding = CROWDING_ON } = {}) {
  const shownAs = shown ?? folder; // the folder as the table was given it, for the commands a note offers
  const began = performance.now();
  const of = state(folder);
  const structure = JSON.parse(readFileSync(join(folder, 'structure.json'), 'utf8'));
  // the grown run npm run bonds writes for this folder: scenes/<the structure's name>/bonds, as bonds.mjs names it;
  // `grown` names another file (tests)
  const grownFile = grown ?? grownFileOf(folder, structure);
  // the record, and the day it is read against: the system clock's, unless a test gives one
  const record = readRecord(folder);
  const cal = calendarOf(structure.planted_on);
  // the day we stand on: the later of today (the system date, unless a test gives one) and the last day in the
  // record, since nothing can be recorded later than now
  const askedDay = today ?? new Date().toISOString().slice(0, 10);
  const lastRecorded = record.lines.reduce((d, l) => (l.on > d ? l.on : d), '');
  const day = lastRecorded > askedDay ? lastRecorded : askedDay;
  const dayFrom = lastRecorded > askedDay ? `the last day in the record, which is later than ${today ? 'the day given' : 'the system date'} (${askedDay})` : today ? 'the day given' : 'the system date';
  const timber = JSON.parse(readFileSync(join(folder, 'centrelines.json'), 'utf8'));
  const leadOf = (mem) => stemLeadM(structure, timber, mem);
  const plants = Array.isArray(structure.plants) ? structure.plants : [];
  const members = Array.isArray(structure.living_members) ? structure.living_members.filter((x) => x && typeof x.id === 'string') : [];
  const bonds = Array.isArray(structure.bonds) ? structure.bonds.filter((x) => x && typeof x.id === 'string') : [];
  const phases = Array.isArray(structure.phases) ? structure.phases.filter((p) => p && typeof p.id === 'string' && Number.isInteger(p.year)) : [];
  const trained = new Set(members.map((x) => x.plant));
  lib ??= plants.length || members.length ? await openLibrary() : null;
  const book = lib ? `the plant library at ${lib.dir}, read with ${lib.readWith}` : 'the plant library (not opened: no plants)';

  const counts = { [LEADERS]: Object.fromEntries(SAYS.map((w) => [w, 0])), [HOLD]: Object.fromEntries(SAYS.map((w) => [w, 0])), [REACH]: Object.fromEntries(SAYS.map((w) => [w, 0])), [COVER]: Object.fromEntries(SAYS.map((w) => [w, 0])), [LEAD]: Object.fromEntries(SAYS.map((w) => [w, 0])) };
  const grouped = new Map();
  const paint = new Map(); // support id -> letters' words, one a point
  const step = isNum(timber.sample_spacing_m) ? timber.sample_spacing_m : 0;

  let asked = 0; // plants asked the climber's two questions
  const taxonCounts = zero();
  /** A plant whose name the library does not hold. */
  const notHeld = (plant, taxonId, t) => {
    tell(TAXON, [plant.id], { says: 'no', waits_on: 'designer', text: t.missing, figures: { taxon: taxonId ?? null, nearest: t.nearest }, rests_on: [], moves: t.nearest.length ? t.nearest.map((n) => ({ words: `Name it ${n}.`, taxon: n })) : [{ words: 'Name a plant the library holds, or add this one to it.' }] });
    taxonCounts.no += 1;
  };
  const plantById = new Map(plants.map((p) => [p.id, p]));
  const plantIds = new Set(plantById.keys());
  const tell = (check, about, found) => {
    if (found.missing_figure && found.says === 'unknown') return tellMissing(check, about, found);
    // a cover row's route is in its key: two plants whose words are the same but whose routes run from opposite ends are
    // two rows, since a want of cover is read from each row's own route
    const key = `${check}\u0000${found.phase ?? ''}\u0000${found.says}\u0000${found.text}\u0000${JSON.stringify(found.more ?? [])}${check === COVER && Array.isArray(found.figures?.route) ? `\u0000${JSON.stringify(found.figures.route)}` : ''}`;
    const note = grouped.get(key);
    if (note) {
      for (const id of about) if (!note.about.includes(id)) note.about.push(id);
      for (const f of found.rests_on) if (!note.rests_on.some((g) => g.id === f.id)) note.rests_on.push(f);
    } else {
      const waits = waitsOn(check, found);
      const short = shortOf(check, found, waits);
      const group = found.group ?? (check === HOLD && plantIds.has(about[0]) ? `kind:${plantById.get(about[0])?.taxon ?? plantById.get(about[0])?.species ?? '?'}|${String(found.text).replace(/[0-9]+(\.[0-9]+)?/g, '#')}` : null);
      grouped.set(key, { check, about: [...about], ...(group ? { group } : {}), says: found.says, ...(found.measure ? { measure: true } : {}), ...(waits ? { waits_on: waits } : {}), ...(short ? { short } : {}), text: found.text, ...(found.phase ? { phase: found.phase } : {}), ...(found.more?.length ? { more: [...found.more] } : {}), figures: found.figures, ...(found.figures_said ? { figures_said: found.figures_said } : {}), ...(found.wants_tried ? { wants_tried: found.wants_tried } : {}), ...(Array.isArray(found.missing) && found.missing.length ? { missing: [...found.missing] } : {}), rests_on: [...found.rests_on], moves: found.moves });
    }
  };
  const MISSING_SHORT = { 'architecture.maxStemLengthM': 'no figure for how long its stems get', 'mechanics.searcherReachM': 'no figure for how far a shoot stands', 'attachment.maxGraspDiameterMm': 'no figure for what it can grasp', 'extension.leaderMPerSeason': "no figure for a year's growth", 'model.json': 'no growth model for it', 'organs.leafLengthM': 'no figure for the length of its leaf', 'sideShoots.lengthM': 'no figure for how long its side shoots get', 'sideShoots.bearingWoodAgeYears': 'no figure for what wood bears side shoots' };
  /** One note a missing figure of the library's, about every plant it is missing for, naming each species. */
  const tellMissing = (check, about, found) => {
    const f = found.missing_figure;
    const key = `missing\u0000${f.id}`;
    let note = grouped.get(key);
    if (!note) {
      note = { check, about: [], group: `missing:${f.id}`, says: 'unknown', waits_on: 'library', missing: [f.id], short: MISSING_SHORT[f.id] ?? 'a figure the library does not hold', text: '', more: [], figures: { missing: f.id, taxa: [], checks: [], notes: [] }, rests_on: [], moves: [], _f: { words: f.words, labels: new Map(), asks: new Set() } };
      grouped.set(key, note);
    }
    for (const id of about) if (!note.about.includes(id)) note.about.push(id);
    note._f.labels.set(f.taxon, f.label);
    note._f.asks.add(f.asks);
    if (!note.figures.taxa.includes(f.taxon)) note.figures.taxa.push(f.taxon);
    if (!note.figures.checks.includes(check)) note.figures.checks.push(check);
    note.more.push(`${check}: ${found.text}`);
    note.figures.notes.push({ check, about: [...about], figures: found.figures }); // each plant's own answer, whole
    for (const mv of found.moves ?? []) if (!note.moves.some((x) => x.words === mv.words)) note.moves.push(mv);
    const names = [...note._f.labels.values()];
    note.text = `The plant library holds no ${f.words} (${f.id}) for ${list(names)}, so ${list([...note._f.asks])} ${note._f.asks.size > 1 ? 'are' : 'is'} not known for the plants of ${names.length > 1 ? 'those kinds' : 'that kind'}.`;
  };
  const mark = (s, words) => {
    if (!s?.points) return;
    const was = paint.get(s.id) ?? s.points.map(() => null);
    paint.set(s.id, was.map((w, i) => (words[i] === null ? w : w === null ? words[i] : worst([w, words[i]]))));
  };

  const things = lib ? supports(structure, timber, lib) : new Map();
  // each step of each plant's chain from one support to the next, as the simulator joins supports (pipeline/structure.mjs)
  const slackNow = plants.length ? joinSlackOf(null, lib?.dir) : null;
  const gapsOf = new Map(plants.map((p) => [p.id, chainGaps(structure, timber, p, slackNow)]));
  // the move that makes the two supports of a handover the simulator does not join meet: a span's end put on the other
  // support, at that support's point nearest where the span ends now, so a stem runs on one continuous line. Tried on a
  // copy: the handover must then be one the simulator joins, and no plant's handover newly one it does not.
  const meetOffer = (g) => {
    const cables = structure.cables ?? [];
    const byId = new Map(cables.map((c) => [c.id, c]));
    const [A, B] = [byId.get(g.after), byId.get(g.onto)];
    const span = B?.kind === 'span' ? B : A?.kind === 'span' ? A : null;
    const other = span === B ? A ?? things.get(g.after) : B ?? things.get(g.onto);
    const otherId = span === B ? g.after : g.onto;
    const oPts = other?.points_m ?? other?.points;
    if (!span || !Array.isArray(span.points_m) || span.points_m.length < 2 || !Array.isArray(oPts) || oPts.length < 2 || !Array.isArray(span.ends)) return null;
    const nearestOn = (p) => {
      let best = null;
      let run = 0;
      for (let i = 1; i < oPts.length; i++) {
        const [a, b] = [oPts[i - 1], oPts[i]];
        const ab = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
        const len = Math.hypot(...ab);
        const t = len > 0 ? Math.max(0, Math.min(1, ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1] + (p[2] - a[2]) * ab[2]) / (len * len))) : 0;
        const q = [a[0] + t * ab[0], a[1] + t * ab[1], a[2] + t * ab[2]];
        const d = Math.hypot(q[0] - p[0], q[1] - p[1], q[2] - p[2]);
        if (!best || d < best.d) best = { d, q, at: run + t * len };
        run += len;
      }
      return best;
    };
    const ends = [0, span.points_m.length - 1].map((i) => ({ i, k: i === 0 ? 0 : 1, n: nearestOn(span.points_m[i]) }));
    const e = ends[0].n.d <= ends[1].n.d ? ends[0] : ends[1];
    const keep = span.points_m[e.i === 0 ? span.points_m.length - 1 : 0];
    const from = e.n.q;
    const len = Math.hypot(keep[0] - from[0], keep[1] - from[1], keep[2] - from[2]);
    const n = Math.max(1, Math.round(len / 0.1));
    const line = Array.from({ length: n + 1 }, (_, j) => [0, 1, 2].map((c) => Math.round((from[c] + ((keep[c] - from[c]) * j) / n) * 1e4) / 1e4));
    const pts = e.i === 0 ? line : line.reverse();
    const moved = { ...structure, cables: cables.map((c) => (c.id === span.id ? { ...c, points_m: pts, length_m: Math.round(len * 1e4) / 1e4 } : c)) };
    const unled = (st) => plants.flatMap((p) => chainGaps(st, timber, p, slackNow).filter((x) => x.not_led).map((x) => `${p.id}:${x.after}>${x.onto}`));
    const before = new Set(unled(structure));
    const after = unled(moved);
    const still = after.some((x) => x.endsWith(`:${g.after}>${g.onto}`));
    const newly = after.filter((x) => !before.has(x));
    if (still || newly.length) return { words: `Putting ${span.id}'s end on ${otherId} was tried and does not make them meet for the simulator${newly.length ? ` (it opens ${list(newly.map((x) => x.replace(':', "'s ").replace('>', ' to ')))})` : ''}, so no move is given.`, figures: { tried: true, meets: false } };
    const atM = Math.round(e.n.at * 100) / 100;
    const flag = e.k === 0 ? 'from' : 'to';
    const would = `python -m bower.table restring ${shownAs} ${span.id} --${flag}=${otherId}@${atM}`;
    const figures = { tried: true, meets: true, span: span.id, end: flag, on: otherId, at_m: atM, measured: `along ${otherId} from its start`, moved_m: Math.round(e.n.d * 1000) / 1000, length_m_after: Math.round(len * 1000) / 1000, would_command: would, table_takes: false };
    return {
      figures,
      words: `To make them meet: start ${span.id} on ${otherId} itself, ${atM} m along ${otherId} from its start (its end moves ${Math.round(e.n.d * 1000)} mm), so one continuous line carries the stem from wire to span, which is also the better line for a gardener. Tried on a copy: the simulator then joins them, and no other plant's handover opens. The table cannot yet put a span's end on a cable, so this is said and not given as a command; the maker has not yet tried it.`,
      move: null,
    };
  };
  const onRoutes = new Map(); // thing id -> [[from, to, plant id, stop?]] along it, of every plant's route
  const pendingStops = []; // stops offered, waiting on every route to say what each leaves on no plant's route
  const coverRecs = []; // each climber's cover by phase, for what plants share a support
  if (plants.length) {
    const beds = new Map([...(structure.beds ?? []).map((b) => [b.id, b]), ...containerBeds(structure, things, timber).map((b) => [b.id, b])]);
    const cableSizes = (structure.cables ?? []).map((c) => c.diameter_mm).filter(isNum);
    for (const plant of plants) {
      const taxonId = plant.taxon ?? plant.species;
      const t = lib.taxon(taxonId);
      if (t.absent) { // a name the library does not hold: no, about the plant, and nothing else is asked of it
        notHeld(plant, taxonId, t);
        continue;
      }
      if (trained.has(plant.id)) continue; // a tree trained along the timber: its living members are asked instead
      asked += 1;
      const climbs = Array.isArray(plant.climbs) ? plant.climbs : Array.isArray(plant.route) ? plant.route : [];
      const given = climbs.map((id) => ({ id, s: things.get(id) ?? null }));

      if (t.missing) {
        const found = { says: 'unknown', waits_on: 'designer', short: 'no taxon given for it', text: t.missing, figures: { taxon: taxonId ?? null }, rests_on: [], moves: [{ words: 'Name a taxon the plant library holds, or add this one to it.' }] };
        tell(HOLD, [plant.id, ...climbs], found);
        tell(REACH, [plant.id, ...climbs], found);
        counts[HOLD].unknown += 1;
        counts[REACH].unknown += 1;
        for (const { s } of given) mark(s, s?.points?.map(() => 'unknown') ?? []);
        continue;
      }
      const label = t.profile.names.label;
      const climbs_at_all = t.profile.attachment.mechanism !== 'none';

      // A plant that does not climb, is given nothing and has nothing trained: nothing is asked of it. That is
      // neither a pass nor open (nothing was asked), so it is said as a measure, counted in neither question.
      if (!given.length && !climbs_at_all) {
        const found = { says: 'fine', measure: true, text: `${label}: it does not climb, it is given nothing to climb and nothing of it is trained, so nothing is asked of it.`, figures: { climbs: false, given: [], trained: false }, rests_on: [], moves: [] };
        tell(HOLD, [plant.id], found);
        tell(REACH, [plant.id], found);
        continue;
      }

      // hold: one answer for each thing it is given, the plant counted by the most pressing of them
      const holdWords = [];
      if (!given.length) {
        const found = { says: 'unknown', short: 'a climber given nothing to climb', text: `${label}: it is given nothing to climb.`, figures: {}, rests_on: [], moves: [{ words: 'Give it a cable or a line to climb.' }] };
        tell(HOLD, [plant.id], found);
        holdWords.push(found.says);
      }
      for (const { id, s } of given) {
        const found = s
          ? holdOne(lib, t, s, cableSizes)
          : { says: 'unknown', short: 'climbs a support that is not there', text: `${label}: it is given "${id}" to climb, and the structure has no cable or line of that name.`, figures: {}, rests_on: [], moves: [{ words: 'Name a cable or a line of the structure.' }] };
        tell(HOLD, [plant.id, id], found);
        holdWords.push(found.says);
        if (s) mark(s, s.points?.map(() => found.says) ?? []);
      }
      counts[HOLD][worst(holdWords)] += 1;

      // reach, lead and cover: along each limb of its route. A route is read as a tree: one path from the bed,
      // splitting where two of its cables both leave the one before (limbsOf); a plain chain is one limb.
      let found;
      const whole = routeOf(plant, beds.get(plant.bed), given, step);
      const tree = whole.missing ? null : limbsOf(given, step);
      const limbs = tree ? tree.limbs.map((lg) => ({ ids: lg.map((g) => g.id), route: routeOf(plant, beds.get(plant.bed), lg, step) })) : [{ ids: climbs, route: whole }];
      const route = limbs[0].route;
      const many = limbs.length > 1;
      const limbWords = (k) => (many ? `Limb ${k + 1} of ${limbs.length} (${limbs[k].ids.join(', then ')}): ` : '');
      const withLimb = (k, f) => (many ? { ...f, text: limbWords(k) + f.text, figures: { ...f.figures, limb: k + 1, limbs: limbs.length, limb_climbs: limbs[k].ids } } : f);
      const reachWords = [];
      let reachNote = null; // the reach note of a plant whose route does not fork, which a stop may be offered on
      if (!climbs_at_all) {
        found = { says: 'no', short: 'a non-climber given a route to climb', text: `${label}: it does not climb, so it gets no further than its bed.`, figures: {}, rests_on: [], moves: [{ words: 'Give this route to a climber.' }] };
        tell(REACH, [plant.id, ...climbs], found);
        reachWords.push(found.says);
      } else if (whole.missing) {
        found = { says: 'unknown', text: `${label}: its route cannot be measured: ${list(whole.missing)}.`, figures: {}, rests_on: [], moves: [{ words: 'Give it a bed and supports the structure has, each with its points.' }] };
        tell(REACH, [plant.id, ...climbs], found);
        reachWords.push(found.says);
      } else if (!t.model) {
        found = { says: 'unknown', text: `${label}: its route is ${m(route.total_m)}. The plant library has no growth model for it, so nothing says how long its stems get or how fast they grow.`, figures: { route_m: r3(route.total_m), lead_m: r3(route.lead_m) }, rests_on: [], moves: [{ words: `A growth model for ${label} in the plant library would answer this.` }], missing_figure: { id: 'model.json', words: 'growth model', taxon: t.id, label, asks: 'how long its stems get and how fast they grow' } };
        tell(REACH, [plant.id, ...climbs], found);
        reachWords.push(found.says);
      } else {
        const stem = t.model.params['architecture.maxStemLengthM'];
        limbs.forEach((lb, k) => {
          const f = withLimb(k, reachOne(lib, t, lb.route, plant, structure.standing));
          if (!many) reachNote = f;
          if (!many && (f.short === STEM_BAND_SHORT ||(f.says === 'no' && isNum(f.figures?.stem_m?.[1])))) {
            const kinds = kindsThatReach(lib, t, lb.route, given, cableSizes);
            f.kindMoves = [...(kinds.length
              ? kinds.map((k) => ({ do: 'plant', command: `python -m bower.table plant ${shownAs} ${plant.id} ${k.id} ${plant.bed} ${climbs.join(',')}`, words: `${(() => { const kt = lib.taxon(k.id); const up = upWords(lib, kt, lb.route, structure, phases); return `Plant ${kindName(kt)} in ${plant.bed} in place of ${label}, to climb ${climbs.join(' then ')}${up ? `: ${up}` : ''}.`; })()} Its stems are given as ${k.low === k.high ? `${k.low} m` : `${k.low} to ${k.high} m`} (${IN_WORDS[k.status] ?? 'its standing not said'}), it climbs as ${label} does (${k.mechanism}), and it would reach the end of this ${m(lb.route.total_m)} route. Picking a plant is the designer's choice: these are only the kinds that would reach.` }))
              : [{ words: `The library holds no kind that climbs as ${label} does (${t.profile.attachment.mechanism}), holds on to these supports, and has stems given longer than this ${m(lb.route.total_m)} route.` }])];
          }
          if (f.short === STEM_BAND_SHORT && !many) {
            const low = f.figures.stem_m?.[0];
            let best = null;
            for (let j = climbs.length - 1; j >= 1 && isNum(low); j--) {
              const r = routeFor(plant, climbs.slice(0, j), beds, things, step);
              if (!r.missing && r.limbs.length === 1 && r.total_m <= low + 1e-9) { best = { climbs: climbs.slice(0, j), r }; break; }
            }
            f.moves = best
              ? [{ do: 'plant', command: `python -m bower.table plant ${shownAs} ${plant.id} ${taxonId} ${plant.bed} ${best.climbs.join(',')}${keptFlags(plant)}`, words: `End ${plant.id}'s route on ${best.climbs.at(-1)}: ${m(best.r.total_m)}, within the ${low} m every stem of it gets to (it then climbs ${best.climbs.at(-1)} to its end${(() => { const dropped = climbs.slice(best.climbs.length); const bare = dropped.filter((id) => !plants.some((q) => q.id !== plant.id && (Array.isArray(q.climbs) ? q.climbs : []).includes(id))); const kept = dropped.filter((id) => !bare.includes(id)); return `${bare.length ? `, and leaves ${list(bare)} with no plant` : ''}${kept.length ? `${bare.length ? ';' : ', and leaves'} ${list(kept)} to the other plants on ${kept.length === 1 ? 'it' : 'them'}` : ''}`; })()})${(() => { const up = upWords(lib, t, best.r, structure, phases, 0, plant); return up ? `: ${up}` : ''; })()}.` }]
              : [{ words: `No route on these supports is ${low} m or less: ${climbs[0]} alone, climbed to its top, is ${m(routeFor(plant, climbs.slice(0, 1), beds, things, step).total_m ?? NaN)}. A stop partway along its last support, a kind whose stems are all longer than the route, or a shorter support would answer it; or it stands, some stems stopping short.` }];
          }
          if (f.kindMoves) {
            f.kindsFrom = (f.moves ?? []).length; // a stop offered goes before the other kinds, beside the routes ended sooner
            f.moves = [...(f.moves ?? []), ...f.kindMoves];
            delete f.kindMoves;
          }
          for (const leg of lb.route.legs) mark(things.get(leg.id), leg.stations.map((d) => (d === null ? null : byStem(stem && stem.value !== null ? stem : null, d))));
          tell(REACH, [plant.id, ...lb.ids], f);
          reachWords.push(f.says);
        });
      }
      // each step from one support to the next, ahead of the simulator: a gap wider than a shoot of its kind stands out
      // is a no, and one the library gives no figure to judge is unknown (the simulator refuses both); one within it is
      // said on the cover note, as tied across
      const ownReach = t.model?.params?.['mechanics.searcherReachM'];
      const reachFig = ownReach && isNum(ownReach.value) ? { value: ownReach.value, status: ownReach.status } : null;
      const gapSaid = climbs_at_all && t.model && !whole.missing ? (gapsOf.get(plant.id) ?? []).filter((g) => g.not_led).map((g) => ({ g, ...gapWords({ plant: plant.id, after: g.after, onto: g.onto, gap_m: g.gap_m, label, reach: reachFig }) })) : [];
      for (const { g, says, words } of gapSaid.filter((x) => x.says !== 'fine')) {
        const upTo = climbs.slice(0, climbs.indexOf(g.after) + 1);
        tell(REACH, [plant.id, g.after, g.onto], {
          says,
          waits_on: says === 'no' ? 'designer' : 'library',
          short: says === 'no' ? 'a gap between supports wider than a shoot reaches' : 'no figure for how far a shoot stands',
          text: `${gapSentence(words)}`,
          figures: { gap: { after: g.after, onto: g.onto, gap_m: g.gap_m }, reach_m: reachFig?.value ?? null },
          rests_on: reachFig ? [theirFigure(`${t.id}.model.mechanics.searcherReachM`, ownReach)] : [],
          moves: says === 'no'
            ? [{ do: 'plant', command: `python -m bower.table plant ${shownAs} ${plant.id} ${taxonId} ${plant.bed} ${upTo.join(',')}${keptFlags(plant)}`, words: `End ${plant.id}'s route on ${g.after}: there is then no gap to cross.` }, { words: `Or bring ${g.onto} within ${reachFig.value} m of ${g.after} (restring it, or a support between them), so a gardener can tie ${plant.id} across.` }]
            : [{ words: `A figure for how far a shoot of ${label} stands out unsupported (mechanics.searcherReachM) in the plant library would answer this.` }],
        });
        reachWords.push(says);
      }
      // a stop told past the end of its support (its support shortened under it, or a stop of an older measure): a fault,
      // said as that, with the commands that clear it or set it again
      if (climbs_at_all && !whole.missing && whole.stop_past) {
        const p = whole.stop_past;
        const fault = {
          says: 'no',
          waits_on: 'designer',
          short: 'a stop past the end of its support',
          text: `${plant.id}'s route is told to stop ${p.at_m.toFixed(2)} m along ${p.on} from its start, which is ${p.of_m.toFixed(2)} m long: the stop is past its end and does nothing; take it off or set it again.`,
          figures: { stop_past: p },
          rests_on: [ourFigure({ id: `${plant.id}.stop_m`, value: p.at_m, unit: 'm', standing: structure.standing })],
          moves: [{ do: 'plant', command: `python -m bower.table plant ${shownAs} ${plant.id} ${taxonId} ${plant.bed} ${climbs.join(',')} --stop=-${keptFlags(plant)}`, words: `Take ${plant.id}'s stop off: it then climbs ${p.on} to its end, as it does now.` }, { words: `Or set it again, between 0 and ${p.of_m.toFixed(2)} m along ${p.on}, measured from its start: python -m bower.table plant ${shownAs} ${plant.id} ${taxonId} ${plant.bed} ${climbs.join(',')} --stop=<m>${keptFlags(plant)}.` }],
        };
        tell(REACH, [plant.id, p.on], fault);
        reachWords.push('no');
      }
      counts[REACH][worst(reachWords)] += 1;

      // lead: the free stem from the bed to the first thing it climbs (the same for every limb)
      if (climbs_at_all && !whole.missing && t.model && route.legs.length) {
        const l = leadOne(t, route, plant, beds.get(plant.bed), structure, things, shownAs, lib.genericShoot?.['mechanics.searcherReachM'] ?? null, timber.members ?? []);
        tell(LEAD, [plant.id, route.legs[0].id], l);
        counts[LEAD][l.says] += 1;
      }
      if (!whole.missing) for (const lb of limbs) for (const leg of lb.route.legs) (onRoutes.get(leg.id) ?? onRoutes.set(leg.id, []).get(leg.id)).push([Math.min(leg.from_m, leg.to_m), Math.max(leg.from_m, leg.to_m), plant.id, ...(leg.stop ? [leg.stop] : [])]);
      // cover: how far along each limb, by phase (a measure); only for a climber whose route can be measured
      if (climbs_at_all && !whole.missing) {
        const life = lifeOf(plant, beds, structure, phases);
        const coverWords = [];
        limbs.forEach((lb, k) => {
          const { breadth_missing: gaps = [], ...c0 } = coverOne(lib, t, lb.route, phases, life, plant, structure.standing);
          const c = withLimb(k, c0);
          // the steps of this limb from one support to the next that the simulator does not join: crossed or not by a
          // shoot of its kind (plants.reach says the rest), and what a grown run does with them until it ties across
          const mine = c.measure ? gapSaid.filter(({ g }) => lb.ids.includes(g.onto) && lb.ids.includes(g.after)) : [];
          if (mine.length) {
            const said = mine.map(({ g, says, words }) => `${says === 'fine' ? gapSentence(words) : `Across ${g.after} to ${g.onto} see plants.reach.`} The simulator joins supports only where they touch (${Math.round(g.joins_within_m * 1000)} mm for these two) and ${g.after} passes ${Math.round(g.gap_m * 1000)} mm from ${g.onto}: until it ties across such a gap, a grown run leads ${plant.id} no further than ${g.after}, and grown.cover leaves ${plant.id} out of ${g.onto}.`);
            c.text = `${c.text} ${said.join(' ')}`;
            c.figures = { ...c.figures, not_led_onto: mine.map(({ g, says }) => ({ after: g.after, onto: g.onto, gap_m: g.gap_m, joins_within_m: g.joins_within_m, crossed: says === 'fine' ? true : says === 'no' ? false : null })) };
          }
          // a stop offered where the route is longer than the plant gets: on the reach note where that is open,
          // else on the cover note; what it leaves is worked out once every route is known
          if (!many && t.model && c.measure) {
            const offer = stopOffer(plant, taxonId, t, lb.route, climbs, life, c, beds);
            const onReach = reachNote && reachNote.says !== 'fine' && !reachNote.missing_figure;
            if (offer) pendingStops.push({ ...offer, into: onReach ? reachNote.moves : c.moves, at: onReach ? reachNote.kindsFrom ?? reachNote.moves.length : c.moves.length });
          }
          tell(COVER, [plant.id, ...lb.ids], c);
          // and, apart from whether a real stem crosses it, whether a growth run will show it: one open note a handover
          // the simulator does not join, waiting on the plant library (its limit, to be lifted there), never a no
          for (const { g, says } of mine) {
            const meet = meetOffer(g, plant, lb, life);
            tell(COVER, [plant.id, g.after, g.onto], {
              says: 'unknown',
              waits_on: 'library',
              short: HANDOVER_SHORT,
              group: `handover:${g.after}>${g.onto}`,
              text: `A growth run will not show ${plant.id} on ${g.onto}: the simulator joins two supports only where they touch (${Math.round(g.joins_within_m * 1000)} mm for these two) and ${g.after} and ${g.onto} come no nearer than ${Math.round(g.gap_m * 1000)} mm; a gardener ties a stem across such a gap${says === 'fine' ? ` (a shoot of ${label} reaches that far, by the library's figure)` : says === 'no' ? ', where a shoot reaches that far, which plants.reach says a shoot of it does not' : ''}, so what that run gives ${plant.id} on ${g.onto} will not be a reading of the design. It is the simulator's limit, to be lifted in the plant library; until then plants.cover's estimate is the reading.${meet ? ` ${meet.words}` : ''}`,
              figures: { plant: plant.id, after: g.after, onto: g.onto, gap_m: g.gap_m, joins_within_m: g.joins_within_m, crossed: says === 'fine' ? true : says === 'no' ? false : null, ...(meet ? { meet: meet.figures } : {}) },
              rests_on: [],
              moves: meet?.move ? [meet.move] : [],
            });
          }
          if (k === 0) for (const f of gaps) tell(COVER, [plant.id], { says: 'unknown', text: `${f.label}: the plant library holds no ${f.words} (${f.id}).`, figures: {}, rests_on: [], moves: [{ words: `A ${f.words} for ${f.label} in the plant library would answer this.` }], missing_figure: f });
          coverWords.push(c.says);
          if (c.measure) coverRecs.push({ plant: many ? `${plant.id} limb ${k + 1}` : plant.id, container: life.container?.id ?? null, figures: c.figures });
        });
        counts[COVER][worst(coverWords)] += 1;
        if (many && t.model) {
          const lf = leadersOne(t, plant, limbs, tree, phases);
          tell(LEADERS, [plant.id], lf);
          counts[LEADERS][lf.says] += 1;
        }
      }
    }
  }

  /**
   * A stop offered for a route longer than its plant gets: where every stem of it gets to (the shortest its stems are
   * given), and where its route is longer than even the fast end of its pace gets by the year asked, no further than the
   * slow end gets by then; the year asked is the earliest a want of cover on one of its supports asks for (with no such
   * want, no year is asked and only its stems are judged). Where only the fast end of its pace puts it on its last support by then, that is offered and said to be
   * the most it could do. Only a stop on its last support is offered (ending on an earlier one is plants.reach's own
   * offer), and none where it does not get across the air. Tried on the route it would make; what it leaves is added
   * once every route is known.
   */
  function stopOffer(plant, taxonId, t, route, climbs, life, cover, beds) {
    const last = route.legs.at(-1);
    const s = last && things.get(last.id);
    if (!s?.points || isNum(cover.figures?.stops_at_m)) return null;
    const R = route.total_m;
    const stemF = t.model.params['architecture.maxStemLengthM'];
    const stemLow = stemF && Array.isArray(stemF.value) && isNum(stemF.value[0]) ? stemF.value[0] : null;
    const [slowM, fastM] = [plantedModel(lib.atBandEnd(t.model, 'low'), plant), plantedModel(lib.atBandEnd(t.model, 'high'), plant)];
    const stocked = isNum(fastM?.plantedM);
    if (!isNum(lengthAfter(fastM, 0))) return null;
    const wanted = (Array.isArray(structure.wants) ? structure.wants : []).filter((w) => w?.what === 'cover' && climbs.includes(w.of) && phases.some((p) => p.id === w.by)).map((w) => ({ w, p: phases.find((p) => p.id === w.by) })).sort((a, b) => a.p.year - b.p.year)[0] ?? null;
    // a year is asked only by a want of cover: without one, the years drawn are not a limit the plant must meet
    const ph = wanted?.p ?? null;
    const n = ph ? ph.year - life.fromYear : null;
    const tooLongForStems = stemLow !== null && R > stemLow + 1e-9;
    const tooLongForPace = n !== null && n >= 0 && lengthAfter(fastM, n) < R - 1e-9;
    if (!tooLongForStems && !tooLongForPace) return null;
    const startLast = R - last.length_m;
    const onLast = (b) => b && b.at - startLast >= Math.max(step, 0.01) && b.at < R - 1e-9;
    const least = (bs) => bs.reduce((a, b) => (b.at < a.at ? b : a));
    const stemBound = stemLow !== null ? [{ at: stemLow, why: 'stem' }] : [];
    let pick = least([...stemBound, ...(tooLongForPace ? [{ at: lengthAfter(slowM, n), why: 'slow' }] : [])]);
    if (!onLast(pick) && tooLongForPace) pick = least([...stemBound, { at: lengthAfter(fastM, n), why: 'fast' }]);
    if (!onLast(pick)) return null;
    const dir = last.to_m >= last.from_m ? 1 : -1;
    const own = last.from_m + dir * (pick.at - startLast);
    const ownCm = dir > 0 ? Math.floor(own * 100 + 1e-9) / 100 : Math.ceil(own * 100 - 1e-9) / 100; // toward where it comes on, so it gets there
    // from the support's own start, as the table measures a stop (bower/table.py _stop_on): worked out on the support as it stands
    const at = Math.round(ownCm * 100) / 100;
    // tried: the route the stop would make, as the voice reads one
    const tried = routeOf({ ...plant, stop_m: at, stop_on: last.id }, beds.get(plant.bed), climbs.map((id) => ({ id, s: things.get(id) ?? null })), step);
    if (tried.missing || !tried.stop) return null;
    const T = tried.total_m;
    const yearWords = ph ? `${ph.name ?? ph.id} (the year ${wanted.w.id} asks)` : '';
    const why = {
      stem: `where every stem of it gets to (the shortest its stems are given is ${stemLow} m)`,
      slow: `where it gets to by ${yearWords} at the slow end of the library's pace${stocked ? `, from the ${fastM.plantedM} m plant stated` : ''}`,
      fast: `where it gets to by ${yearWords} at the fast end of the library's pace${stocked ? `, from the ${fastM.plantedM} m plant stated` : ''}: the most it could do by then, not a promise (at the slow end it is not on ${last.id} by then)`,
    }[pick.why];
    const reachT = byStem(stemF && stemF.value !== null ? stemF : null, T);
    const [f, sl] = [seasonsToCover(fastM, T), seasonsToCover(slowM, T)];
    const when = f === null ? 'which the library\'s pace never gets to' : `reached ${seasonWords(f, stocked)}${sl === f ? ' (the library gives one pace)' : ' at the fast end'}${sl === f ? '' : sl === null ? ', never at the slow end' : `, ${seasonWords(sl, stocked).replace(/^in its /, 'its ')} at the slow end`}${stocked && pick.why === 'stem' ? `, from the ${fastM.plantedM} m plant stated` : ''}`;
    const stems = reachT === 'fine' ? 'within the shortest its stems are given' : reachT === 'no' ? 'longer than its longest stems are given' : stemLow === null ? 'the library gives no length of stem to judge it by' : 'longer than the shortest its stems are given';
    return {
      plant: plant.id,
      on: last.id,
      span: [Math.min(last.from_m, last.to_m), Math.max(last.from_m, last.to_m)],
      kept: [Math.min(tried.legs.at(-1).from_m, tried.legs.at(-1).to_m), Math.max(tried.legs.at(-1).from_m, tried.legs.at(-1).to_m)],
      move: {
        do: 'plant',
        command: `python -m bower.table plant ${shownAs} ${plant.id} ${taxonId} ${plant.bed} ${climbs.join(',')} --stop=${at}${keptFlags(plant)}`,
        words: `Stop ${plant.id}'s route ${at.toFixed(2)} m along ${last.id}, measured from its start (${last.id} is ${last.of_m.toFixed(2)} m long), ${why}. Tried: its route would be ${m(T)}, ${stems}, ${when}`,
        stop: { on: last.id, at_m: at, route_m: r3(T), by: pick.why, ...(ph ? { year: ph.year, phase: ph.id } : {}), ...(wanted ? { want: wanted.w.id } : {}) },
      },
    };
  }
  // each stop offered says what it leaves: the stretch of its last support it no longer climbs, less what other
  // plants' routes climb of it
  for (const o of pendingStops) {
    const cut = [[o.span[0], Math.min(o.span[1], o.kept[0])], [Math.max(o.span[0], o.kept[1]), o.span[1]]].filter(([a, b]) => b - a > 1e-9);
    const cutLen = cut.reduce((x, [a, b]) => x + b - a, 0);
    const others = (onRoutes.get(o.on) ?? []).filter((x) => x[2] !== o.plant);
    const held = cut.reduce((x, [a, b]) => x + unionLength(others.map(([p, q]) => ({ a: Math.max(p, a), b: Math.min(q, b) })).filter((y) => y.b > y.a)), 0);
    const bare = cutLen - held;
    const whose = [...new Set(others.filter(([p, q]) => cut.some(([a, b]) => Math.min(q, b) - Math.max(p, a) > 1e-9)).map((x) => x[2]))];
    o.move.words += `; it leaves ${m(cutLen)} of ${o.on} beyond the stop${bare > Math.max(step, 0.01) ? `, ${whose.length ? `${m(bare)} of it ` : ''}on no plant's route` : ''}${whose.length ? `${bare > Math.max(step, 0.01) ? ';' : ','} ${list(whose)} ${whose.length === 1 ? 'climbs' : 'climb'} ${bare > Math.max(step, 0.01) ? 'the rest' : 'it'}` : ''}.`;
    // a want of cover on that support that the stop puts out of reach: judged on the most any route could cover of it
    const sp = things.get(o.on);
    const L = sp?.points ? along(sp.points).at(-1) : null;
    const most = unionLength([...others.map(([p, q]) => ({ a: p, b: q })), { a: o.kept[0], b: o.kept[1] }]);
    const broken = L ? (Array.isArray(structure.wants) ? structure.wants : []).filter((w) => w?.what === 'cover' && w.of === o.on && isNum(w.least) && (w.as === 'share' ? most / L < w.least - 1e-9 : most < w.least - 1e-9)) : [];
    if (broken.length) o.move.words = o.move.words.replace(/\.$/, `; then at most ${Math.round((100 * most) / L)}% of ${o.on} (${m(most)}) is on any plant's route, so ${list(broken.map((w) => `${w.id} (at least ${w.as === 'share' ? `${Math.round(w.least * 100)}%` : `${w.least} m`} of it${w.by ? ` by ${phases.find((p) => p.id === w.by)?.name ?? w.by}` : ''})`))} cannot hold.`);
    if (broken.length) o.move.stop.breaks = broken.map((w) => w.id);
    o.move.stop.leaves_m = r3(cutLen);
    o.move.stop.bare_m = r3(Math.max(bare, 0));
    o.into.splice(o.at, 0, o.move);
  }

  // cables on nobody's route, or on it only in part: a measure, with the offers that would cover the rest, each
  // tried here on the route it would make: ending a plant's route on the cable, or a new plant of a kind already in a
  // bed, climbing a plant's way up to the support that comes nearest the cable and then the cable
  const allBeds = new Map([...(structure.beds ?? []).map((b) => [b.id, b]), ...containerBeds(structure, things, timber).map((b) => [b.id, b])]);
  const generic = lib?.genericShoot?.['mechanics.searcherReachM'] ?? null;
  const taken = new Set(plants.map((p) => p.id));
  const climbsOf = (p) => (Array.isArray(p.climbs) ? p.climbs : Array.isArray(p.route) ? p.route : []);
  const coveredBy = (spans, L) => {
    let covered = 0;
    let to = 0;
    for (const [a, b] of [...spans].sort((x, y) => x[0] - y[0])) {
      if (b > to) covered += b - Math.max(a, to);
      to = Math.max(to, b);
    }
    return L - covered;
  };
  function coverOffers(cable, L, spans) {
    const offers = [];
    const ok = (r, t) => {
      const reach = reachOf(t, generic);
      return !r.missing && reach !== null && r.limbs.every((lr) => lr.lead_m <= reach + 1e-9 && lr.gaps.every((g) => g.gap_m <= reach + 1e-9));
    };
    // the cable's stretch on the route: the longest it has on any limb (a limb's route ends on its last support)
    const leg = (r) => r.limbs.flatMap((lr) => lr.legs.filter((x) => x.id === cable.id)).sort((a, b) => b.length_m - a.length_m)[0] ?? null;
    // end a plant's route on it, where the cable is not already its last
    for (const p of plants.filter((x) => !trained.has(x.id))) {
      const cl = climbsOf(p);
      const at = cl.indexOf(cable.id);
      if (at < 0 || at === cl.length - 1) continue;
      const t = lib.taxon(p.taxon ?? p.species);
      if (t.absent) continue;
      const r = routeFor(p, cl.slice(0, at + 1), allBeds, things, step);
      const g = !r.missing && leg(r);
      if (!g) continue;
      const rest = spans.filter((x) => x[2] !== p.id).concat([[Math.min(g.from_m, g.to_m), Math.max(g.from_m, g.to_m), p.id]]);
      const bare = cl.slice(at + 1).filter((id) => !(onRoutes.get(id) ?? []).some(([a, b, who]) => who !== p.id && b - a > step));
      if (coveredBy(rest, L) > step) continue;
      // a support it strips bare that has a want of cover is not traded away; tried on a copy, it is listed only where it
      // gives this support more cover by the year asked and breaks no want of cover
      if (bare.some((id) => coverWants.some((w) => w.of === id))) continue;
      const y = yearFor(cable);
      const changed = new Map([[p.id, replanted(p, cl.slice(0, at + 1))]]);
      const recsAfter = y ? recsWith(changed) : [];
      const [before, after] = y ? [coverOn(coverRecs, cable.id, y.ph.id), coverOn(recsAfter, cable.id, y.ph.id)] : [null, null];
      if (!y || !moved(before, after) || leftOpen(recsAfter, changed).broken.length) continue;
      offers.push({ do: 'plant', command: `python -m bower.table plant ${shownAs} ${p.id} ${p.taxon ?? p.species} ${p.bed} ${cl.slice(0, at + 1).join(',')}${keptFlags(p)}`, words: `${bare.length ? `Trades ${list(bare)}'s cover for ${cable.id}'s: ` : ''}End ${p.id}'s route on ${cable.id}: ${figureWords(cable.id, y, before, after)}; it then climbs ${cable.id} to its end, and none of it is left off a route${bare.length ? `; ${list(bare)}, which ${p.id} climbs now, would then be on no plant's route` : ''}.`, onto: { cable: cable.id, plant: p.id, cover_m_before: before, cover_m_after: after, ...(bare.length ? { strips: bare } : {}) } });
    }
    // a new plant, or one already there routed another way: the ways onto the cable a voice can find (ontoOffers)
    return offers.concat(ontoOffers(cable, L, spans).offers);
  }

  // --- the ways onto a support: from a bed, up the supports a kind holds by itself, each step within how far a shoot of
  // it stands out unsupported, then up the support. Searched shortest first over where a stem comes onto each support
  // (as routeOf measures a route: it leaves one where the next comes nearest), then each tried as the voice reads a
  // route. WAY_HOPS bounds the search; it is not a figure about plants.
  const WAY_HOPS = 5;
  const WAY_TRIES = 12;
  const PLANTINGS_A_SUPPORT = 3; // new plantings offered for one support, best first: a bound of this tool's own, not a figure about plants
  const groundZ = isNum(structure.site?.ground?.level_m) ? structure.site.ground.level_m : 0;
  const cumMemo = new Map();
  const cumOf = (s) => cumMemo.get(s.id) ?? cumMemo.set(s.id, along(s.points)).get(s.id);
  const pairMemo = new Map();
  const nearPair = (a, b) => {
    const key = `${a.id}\u0000${b.id}`;
    if (pairMemo.has(key)) return pairMemo.get(key);
    let best = { d: Infinity, i: 0, j: 0 };
    for (let i = 0; i < a.points.length; i++) for (let j = 0; j < b.points.length; j++) {
      const d = dist(a.points[i], b.points[j]);
      if (d < best.d - 1e-12) best = { d, i, j };
    }
    pairMemo.set(key, best);
    return best;
  };
  const holdMemo = new Map();
  const holdsOf = (t, s) => {
    const key = `${t.id}\u0000${s.id}`;
    return holdMemo.get(key) ?? holdMemo.set(key, holdOne(lib, t, s, cableSizes0)).get(key);
  };
  const cableSizes0 = (structure.cables ?? []).map((c) => c.diameter_mm).filter(isNum);
  const entryFrom = (bed, s) => {
    if (bed.container) {
      let e = { d: Infinity, k: 0 };
      s.points.forEach((q, k) => { const d = dist(bed.at_m, q); if (d < e.d - 1e-12) e = { d, k }; });
      return e;
    }
    const [a, b] = [dist(bed.at_m, s.points[0]), dist(bed.at_m, s.points.at(-1))];
    return a <= b ? { d: a, k: 0 } : { d: b, k: s.points.length - 1 };
  };
  const upEnd = (s) => (s.points[0][2] > s.points.at(-1)[2] ? 0 : s.points.length - 1);
  /** The ways from `bed` onto `target` for kind `t`, shortest first: [{ way: [ids], total_m }]. */
  function waysOnto(target, t, bed) {
    ontoWork.searches += 1;
    const reach = reachOf(t, generic);
    if (reach === null || !isPoint(bed?.at_m)) return [];
    const pool = [...things.values()].filter((s) => s.points?.length >= 2 && s.id !== target.id && holdsOf(t, s).says === 'fine');
    const tc = cumOf(target);
    const climbT = (j) => Math.abs(tc[upEnd(target)] - tc[j]);
    const found = new Map();
    const add = (way, total) => { const k = way.join(','); if (!found.has(k) || found.get(k).total_m > total) found.set(k, { way, total_m: total }); };
    const direct = entryFrom(bed, target);
    if (direct.d <= reach + 1e-9) add([target.id], direct.d + climbT(direct.k));
    const best = new Map();
    let open = [];
    for (const s of pool) {
      const e = entryFrom(bed, s);
      if (e.d <= reach + 1e-9) open.push({ s, k: e.k, cost: e.d, path: [s.id] });
    }
    while (open.length) {
      open.sort((a, b) => a.cost - b.cost);
      const st = open.shift();
      const key = `${st.s.id}@${st.k}`;
      if (best.has(key)) continue;
      best.set(key, st.cost);
      const c = cumOf(st.s);
      const toT = nearPair(st.s, target);
      if (toT.d <= reach + 1e-9) add([...st.path, target.id], st.cost + Math.abs(c[toT.i] - c[st.k]) + toT.d + climbT(toT.j));
      if (st.path.length >= WAY_HOPS) continue;
      for (const s2 of pool) {
        if (st.path.includes(s2.id)) continue;
        const np = nearPair(st.s, s2);
        if (np.d > reach + 1e-9) continue;
        open.push({ s: s2, k: np.j, cost: st.cost + Math.abs(c[np.i] - c[st.k]) + np.d, path: [...st.path, s2.id] });
      }
    }
    return [...found.values()].sort((a, b) => a.total_m - b.total_m);
  }
  const wayOk = (r, t) => {
    const reach = reachOf(t, generic);
    return reach !== null && r.limbs.every((lr) => lr.lead_m <= reach + 1e-9 && lr.gaps.every((g) => g.gap_m <= reach + 1e-9));
  };
  /** A way tried as the voice reads a route: one path, lead and gaps within reach, and what it climbs of `cable`. */
  function tryWay(plant, way, t, beds, cable, L, spans, lax = false) {
    ontoWork.tries += 1;
    const r = routeFor(plant, way, beds, things, step);
    if (r.missing) return { fail: 'missing' };
    if (r.limbs.length !== 1) return { fail: 'fork' };
    if (!wayOk(r, t)) return { fail: 'reach' };
    // a support on the way that the stem only touches, climbing none of it, is no part of the way: the way without it is tried
    if (r.legs.slice(0, -1).some((x) => x.length_m <= Math.max(step, 0.01))) return { fail: 'idle' };
    const g = r.legs.at(-1);
    if (!g || g.id !== cable.id || g.length_m <= Math.max(step, 0.01)) return { fail: 'down' };
    const left = coveredBy(spans.filter((x) => x[2] !== plant.id).concat([[Math.min(g.from_m, g.to_m), Math.max(g.from_m, g.to_m), plant.id]]), L);
    const stem = t.model?.params?.['architecture.maxStemLengthM'] ?? null;
    // the reach rule plants.reach reads the route by, run on the way before it is offered: a way no stem of the kind is
    // long enough for is one plants.reach would refuse once it was planted, so it is not offered (lax: the caller fits
    // a stop to it before offering, as the moves under a want do)
    if (!lax && byStem(stem, r.total_m) === 'no') return { fail: 'stem' };
    return { r, g, left, within: byStem(stem, r.total_m) === 'fine', stemKnown: !!(stem && stem.value !== null) };
  }
  /** The year a planting offer is said by: the earliest a want of cover on the cable asks, else the last drawn. */
  const yearFor = (cable) => {
    const w = (Array.isArray(structure.wants) ? structure.wants : []).filter((x) => x?.what === 'cover' && x.of === cable.id && phases.some((p) => p.id === x.by)).map((x) => ({ w: x, p: phases.find((p) => p.id === x.by) })).sort((a, b) => a.p.year - b.p.year)[0];
    if (w) return { ph: w.p, want: w.w.id };
    const last = [...phases].sort((a, b) => a.year - b.year).at(-1);
    return last ? { ph: last, want: null } : null;
  };
  const phaseName = (ph) => ph.name ? ph.name.charAt(0).toLowerCase() + ph.name.slice(1) : `year ${ph.year}`;
  /** How far up `cable` a tried way gets by the year asked at the slow end of the library's pace, in words and figures. */
  function upBy(t, plant, beds, tried, cable) {
    const slow = t.model ? plantedModel(lib.atBandEnd(t.model, 'low'), plant) : null;
    const stocked = isNum(slow?.plantedM);
    let y = yearFor(cable);
    if (y && !y.want && isNum(lengthAfter(slow, 0))) {
      const life0 = lifeOf(plant, beds, structure, phases);
      const first = [...phases].sort((a, b) => a.year - b.year).find((p) => p.year - life0.fromYear >= 0 && lengthAfter(slow, p.year - life0.fromYear) >= tried.r.total_m - 0.005);
      if (first) y = { ph: first, want: null, first: true };
    }
    if (!y) return { words: `${m(tried.g.length_m)} of ${cable.id} on its route (no year is drawn to say how soon)`, figures: null };
    if (!isNum(lengthAfter(slow, 0))) return { words: `${m(tried.g.length_m)} of ${cable.id} on its route; the library gives no year's growth for it, so how soon is not known`, figures: null };
    const life = lifeOf(plant, beds, structure, phases);
    const n = y.ph.year - life.fromYear;
    const got = n >= 0 ? lengthAfter(slow, n) : 0;
    const start = tried.r.total_m - tried.g.length_m;
    const on = Math.min(Math.max(got - start, 0), tried.g.length_m);
    const all = seasonsToCover(slow, tried.r.total_m);
    const whole = on >= tried.g.length_m - 0.005;
    const later = whole ? '' : all === null ? '; the slow pace never gets it to the end' : `; all of it ${seasonWords(all + life.fromYear, stocked).replace(/^in its/, 'in its')} at the slow pace`;
    return {
      words: `${whole ? `all ${m(on)}` : m(on)} of ${cable.id} covered by ${phaseName(y.ph)}${y.want ? ` (the year ${y.want} asks)` : y.first ? ' (the first year drawn by which it is)' : ' (the last year drawn)'} at the slow pace${later}${stocked ? `, from the ${slow.plantedM} m plant stated` : ''}`,
      figures: { phase: y.ph.id, year: y.ph.year, ...(y.want ? { want: y.want } : {}), covered_m: r3(on), of_m: r3(tried.g.length_m), slow_m: r3(got), ...(stocked ? { start: { from: 'stock', m: slow.plantedM } } : {}) },
    };
  }
  const kindWords = kindName;
  const triedWords = (t, tried) => {
    const reach = reachOf(t, generic);
    return `Tried: its lead and gaps within the ${reach} m a shoot of it stands out unsupported${tried.within ? ', and its route of ' + m(tried.r.total_m) + ' within the shortest its stems are given' : tried.stemKnown ? `; its route of ${m(tried.r.total_m)} is longer than the shortest its stems are given, so plants.reach will ask whether every stem gets there` : '; the library gives no length of stem for it, so plants.reach cannot say whether it gets to the end'}${tried.left > step ? `; ${m(tried.left)} of ${tried.r.legs.at(-1).id} is still on no plant's route after it` : ''}.`;
  };
  const plantedKinds = () => [...new Set(plants.filter((x) => !trained.has(x.id)).map((p) => p.taxon ?? p.species))].map((id) => lib.taxon(id)).filter((t) => !t.absent && !t.missing && t.model && t.profile.attachment.mechanism !== 'none');
  let libKinds = null;
  const libraryKinds = () => {
    if (libKinds) return libKinds;
    let ids = [];
    try { ids = readdirSync(join(lib.dir, 'species')).filter((id) => existsSync(join(lib.dir, 'species', id, 'taxon.json'))); } catch { ids = []; }
    libKinds = ids.map((id) => lib.taxon(id)).filter((t) => !t.absent && !t.missing && t.model && t.profile.attachment.mechanism !== 'none');
    return libKinds;
  };
  const allIds = new Set([...(structure.beds ?? []), ...(structure.cables ?? []), ...plants, ...(timber.members ?? []), ...(structure.places ?? []), ...(structure.blocks ?? []), ...(structure.containers ?? [])].map((x) => x?.id).filter(Boolean));
  const freeId = (stem) => { let n = 1; while (allIds.has(`${stem}${n}`) || taken.has(`${stem}${n}`)) n += 1; return `${stem}${n}`; };
  const timberById = new Map((timber.members ?? []).map((x) => [x.id, x]));
  // a plant as an offer would leave it, held to plants.reach's rule: as it is where reach would not refuse it; with a stop
  // on its last support where the route is longer than the library's longest stem of its kind (the stop where the route
  // is as long as its shortest stem, so every stem gets there), measured along that support from its start; null where
  // no stop on its last support makes it so
  // (strict: a route only the longest stems reach is fitted too, so an offer opens no question of reach for the designer)
  const fitStop = (p, inThings = things, strict = false) => {
    const tp = lib.taxon(p.taxon ?? p.species);
    if (tp.absent || tp.missing) return { p };
    const stem = tp.model?.params?.['architecture.maxStemLengthM'] ?? null;
    const r = routeFor(p, climbsOf(p), allBeds, inThings, step);
    const says = byStem(stem, r.total_m);
    if (r.missing || (r.limbs?.length ?? 1) !== 1 || !(says === 'no' || (strict && says === 'unknown' && stem?.value !== null && stem?.value !== undefined))) return { p };
    const leg = r.legs.at(-1);
    const excess = r.total_m - stem.value[0];
    if (!leg || excess >= leg.length_m - 0.01) return null;
    const dir = Math.sign(leg.to_m - leg.from_m) || 1;
    const at = dir > 0 ? Math.floor((leg.to_m - excess) * 100) / 100 : Math.ceil((leg.to_m + excess) * 100) / 100;
    const q = { ...p, stop_m: at };
    const r2 = routeFor(q, climbsOf(q), allBeds, inThings, step);
    return !r2.missing && byStem(stem, r2.total_m) === 'fine' ? { p: q, stop: at, on: leg.id } : null;
  };

  // --- a planting change tried on a copy held in memory: the cover rows of every plant it touches, worked out as above
  // (routeOf, limbsOf, coverOne, the library's figures and nothing else), and a support's cover by a phase from all the
  // rows, a stretch two plants share counted once, as bower/wants.py reads a want of cover from these notes
  const recsBy = new Map(); // plant id -> its cover rows as the design stands
  for (const r of coverRecs) { const pid = r.plant.split(' ')[0]; (recsBy.get(pid) ?? recsBy.set(pid, []).get(pid)).push(r); }
  function recsFor(plant, beds = allBeds, inThings = things) {
    const t = lib.taxon(plant.taxon ?? plant.species);
    if (t.absent || t.missing || !t.model || t.profile.attachment.mechanism === 'none') return [];
    const given = climbsOf(plant).map((id) => ({ id, s: inThings.get(id) ?? null }));
    if (routeOf(plant, beds.get(plant.bed), given, step).missing) return [];
    const lg = limbsOf(given, step).limbs;
    const life = lifeOf(plant, beds, structure, phases);
    return lg.flatMap((g, k) => {
      const c = coverOne(lib, t, routeOf(plant, beds.get(plant.bed), g, step), phases, life, plant, structure.standing);
      return c.measure ? [{ plant: lg.length > 1 ? `${plant.id} limb ${k + 1}` : plant.id, figures: c.figures }] : [];
    });
  }
  /** A support's cover by a phase from cover rows: { slow, fast }, m. */
  function coverOn(recs, sid, phId) {
    const sp = { slow: [], fast: [] };
    for (const r of recs) {
      const b = r.figures.by_phase?.[phId];
      if (b) for (const e of ['slow', 'fast']) if (isNum(b[`${e}_m`])) for (const x of coveredOn(r.figures.route, b[`${e}_m`])) if (x.on === sid) sp[e].push(x);
    }
    return { slow: r3(unionLength(sp.slow)), fast: r3(unionLength(sp.fast)) };
  }
  /** What the rows' kinds put in new each year add to a support in summer, gone by winter: { slow, fast }, m (figures.summer). */
  function summerOn(recs, sid) {
    const sp = { slow: [], fast: [] };
    for (const r of recs) {
      const b = r.figures.summer;
      if (b) for (const e of ['slow', 'fast']) if (isNum(b[`${e}_m`])) for (const x of coveredOn(r.figures.route, b[`${e}_m`])) if (x.on === sid) sp[e].push(x);
    }
    return { slow: r3(unionLength(sp.slow)), fast: r3(unionLength(sp.fast)) };
  }
  /** The words for a kind put in new each year, said where it is offered: what it gives first, then why. */
  const summerWords = (t, c, sid) => `summer cover each year, none in winter: up to ${bandM(c)} of ${sid} each summer, gone by winter, put in new every year (${replantWords(t)})`;
  /** The cover rows with `changed` made (plant id -> the plant as changed, or null where it goes). */
  function recsWith(changed, beds = allBeds, inThings = things) {
    const out = coverRecs.filter((r) => !changed.has(r.plant.split(' ')[0]));
    for (const p of changed.values()) if (p) out.push(...recsFor(p, beds, inThings));
    return out;
  }
  /** A plant planted again on `climbs`: its stop kept only while its last support stays, as bower/table.py plant keeps it. */
  const replanted = (p, climbs) => { const { stop_m: st, ...q } = p; return { ...q, climbs, ...(isNum(st) && climbsOf(p).at(-1) === climbs.at(-1) ? { stop_m: st } : {}) }; };
  const onAny = (recs) => new Set(recs.flatMap((r) => r.figures.route.filter((x) => x.on && Math.abs(x.to_m - x.from_m) > Math.max(step, 0.01)).map((x) => x.on)));
  const coverWants = (Array.isArray(structure.wants) ? structure.wants : []).filter((w) => w?.what === 'cover' && typeof w.of === 'string' && isNum(w.least) && !isNum(w.most) && phases.some((p) => p.id === w.by) && things.get(w.of)?.points?.length >= 2);
  const leastOf = (w) => (w.as === 'share' ? w.least * along(things.get(w.of).points).at(-1) : w.least);
  /** How a want of cover is met by a cover figure: 2 at both ends of the library's pace, 1 at the fast end only, 0 not. */
  const metAt = (w, c) => (c.slow >= leastOf(w) - COVER_ROUNDING_M ? 2 : c.fast >= leastOf(w) - COVER_ROUNDING_M ? 1 : 0);
  const MEETS = ['no, nearer', 'at the fast end', 'at both ends'];
  const metNow = new Map(coverWants.map((w) => [w.id, metAt(w, coverOn(coverRecs, w.of, w.by))]));
  const crowdedNow = new Set(lib && coverRecs.length ? crowdedCables(coverRecs, plantById, lib, structure).map((c) => `${c.cable}|${c.at_risk.join(',')}`) : []);
  /**
   * What a change newly leaves open, read from the copy's own rows: supports left on no plant's route, wants of cover it
   * breaks (met at an end now, less so after), cables newly holding more plants than the library lets share one.
   */
  function leftOpen(recsAfter, changed) {
    const now = onAny(recsAfter);
    const bare = [...onAny(coverRecs)].filter((id) => !now.has(id));
    const broken = coverWants.filter((w) => metAt(w, coverOn(recsAfter, w.of, w.by)) < metNow.get(w.id));
    const byId = new Map([...plantById, ...[...changed].filter(([, p]) => p)]);
    const crowded = crowdedCables(recsAfter, byId, lib, structure).filter((c) => !crowdedNow.has(`${c.cable}|${c.at_risk.join(',')}`));
    return { bare, broken, crowded };
  }
  const openWords = (o) => [
    o.bare.length ? `${list(o.bare)} would then be on no plant's route` : null,
    o.crowded.length ? `${list(o.crowded.map((c) => `${c.cable} (${c.plants.length} plants come onto it at ${c.at_m.toFixed(2)} m)`))} would then hold more plants than the library lets share a cable (plants.cover says it as an unknown)` : null,
  ].filter(Boolean);
  const m2 = (x) => `${x.toFixed(2)} m`;
  const bandM = (c) => (c.fast.toFixed(2) === c.slow.toFixed(2) ? m2(c.slow) : `${c.slow.toFixed(2)} to ${m2(c.fast)}`);
  /** A cover figure after a change, in words: "all 3.94 m of S3" where both ends reach the support's whole length, else the band. */
  const afterM = (c, sid) => { const L = things.get(sid)?.points ? along(things.get(sid).points).at(-1) : null; return isNum(L) && c.slow >= L - 0.005 ? `all ${m2(L)} of ${sid}` : bandM(c); };
  const moved = (before, after) => (after.fast > before.fast + COVER_ROUNDING_M || after.slow > before.slow + COVER_ROUNDING_M) && after.fast >= before.fast - COVER_ROUNDING_M && after.slow >= before.slow - COVER_ROUNDING_M;
  /** A support's cover by a year before and after a change, in words that lead with the figure. */
  const figureWords = (sid, y, before, after) => {
    const when = `${phaseName(y.ph)}${y.want ? ` (the year ${y.want} asks)` : y.first ? '' : ' (the last year drawn)'}`;
    return before.fast <= COVER_ROUNDING_M ? `${bandM(after)} of ${sid} covered by ${when}, slow to fast pace` : `${bandM(before)} of ${sid} covered by ${when} becomes ${afterM(after, sid)}, slow to fast pace`;
  };
  /** Whether a kind keeps its leaves in winter, as a clause naming it, in taxa.mjs's words (the library's leafHabit). */
  const leafSaid = (t) => { if (t.model?.replanted) return `${t.profile.names.label} is ${replantWords(t)}, so nothing of it is there in winter`; const v = t.profile?.leafHabit?.value; const name = t.profile.names.label; return !LEAVES[v] ? LEAVES_UNSAID.replace(/whether it/, `whether ${name}`) : `${name} ${v === 'deciduous' ? 'is ' : ''}${LEAVES[v]}`; };

  /**
   * For a cable on no plant's route, or partly so: the offers that would put a plant on what is bare, each tried here,
   * and, where no plant is routed on it, why none of those already there gets onto it; where nothing does, what would
   * have to change. In order: a plant already there that is given it but climbs none of it, routed another way; a new
   * plant of a kind already planted, in a bed already there; where none of those does, a new bed at the foot of a timber
   * it hangs from (or under its low end) with a kind from the library that grasps it, as one change of two moves.
   */
  function ontoOffers(cable, L, spans) {
    if (ontoMemo.has(cable.id)) return ontoMemo.get(cable.id);
    const s = things.get(cable.id);
    const offers = [];
    const why = [];
    const brief = { top: 0, leaves: 0 }; // the why in short, for the note's first sentence
    const out = { offers, why, brief, change: null, figures: {}, plantings: { kinds: 0, none: 0, tried: 0, phase: null } };
    ontoMemo.set(cable.id, out);
    const workBefore = { ...ontoWork };
    const kinds = plantedKinds();
    const holders = kinds.filter((t) => holdsOf(t, s).says === 'fine');
    const fails = new Set();
    // plants given it that climb none of it
    const lowZ = Math.min(s.points[0][2], s.points.at(-1)[2]);
    const highZ = Math.max(s.points[0][2], s.points.at(-1)[2]);
    for (const p of plants.filter((x) => !trained.has(x.id) && climbsOf(x).includes(cable.id))) {
      const r = routeFor(p, climbsOf(p), allBeds, things, step);
      if (r.missing) continue;
      const legs = r.limbs.flatMap((lr) => lr.legs.filter((x) => x.id === cable.id));
      if (legs.some((x) => x.length_m > Math.max(step, 0.01))) continue;
      const last = r.limbs.some((lr) => lr.legs.at(-1)?.id === cable.id);
      brief[last && highZ - lowZ > 0.01 ? 'top' : 'leaves'] += 1;
      why.push(last && highZ - lowZ > 0.01
        ? `${p.id} is given it, but its route comes onto it at its top end, ${highZ.toFixed(2)} m up, and it runs down from there to ${lowZ.toFixed(2)} m: a climber is taken to go up, so it climbs none of it`
        : `${p.id} is given it, but leaves it where it comes onto it, for the support after`);
      const t = lib.taxon(p.taxon ?? p.species);
      if (t.absent || t.missing || !t.model || holdsOf(t, s).says !== 'fine') continue;
      let got = null;
      for (const w of waysOnto(s, t, allBeds.get(p.bed)).slice(0, WAY_TRIES)) {
        const tr = tryWay(p, w.way, t, allBeds, cable, L, spans);
        if (tr.fail) { fails.add(tr.fail); continue; }
        if (tr.left > step) { fails.add('short'); continue; }
        got = { w, tr };
        break;
      }
      if (!got) continue;
      // tried on a copy: listed only where it gives this support more cover by the year asked and breaks no want of cover
      const y = yearFor(cable);
      const changed = new Map([[p.id, replanted(p, got.w.way)]]);
      const recsAfter = y ? recsWith(changed) : [];
      const [before, after] = y ? [coverOn(coverRecs, cable.id, y.ph.id), coverOn(recsAfter, cable.id, y.ph.id)] : [null, null];
      if (!y || !moved(before, after)) { fails.add('none'); continue; }
      const open = leftOpen(recsAfter, changed);
      if (open.broken.length) { fails.add('breaks'); continue; }
      const dropped = climbsOf(p).filter((id) => !got.w.way.includes(id));
      const left = openWords(open);
      const up = upBy(t, p, allBeds, got.tr, cable);
      offers.push({ do: 'plant', command: `python -m bower.table plant ${shownAs} ${p.id} ${p.taxon ?? p.species} ${p.bed} ${got.w.way.join(',')}${keptFlags(p)}`, words: `Route ${p.id}, ${kindWords(t)} in ${p.bed}, another way, to climb ${got.w.way.join(' then ')}: ${figureWords(cable.id, y, before, after)}. ${triedWords(t, got.tr)}${dropped.length ? ` It no longer climbs ${list(dropped)}${left.length ? `; ${list(left)}` : ', which other plants climb'}.` : left.length ? ` ${capital(list(left))}.` : ''}`, onto: { cable: cable.id, plant: p.id, route_m: r3(got.tr.r.total_m), cover_m_before: before, cover_m_after: after, ...(up.figures ? { by: up.figures } : {}) } });
    }
    // a new plant in a bed already there: every kind the library holds that holds on to it by itself is tried from every
    // bed, by its shortest way that gets onto it, on a copy; listed only where it gives this support more cover by the
    // year asked, best first by the slow end, then the fast, one a kind, at most PLANTINGS_A_SUPPORT. No kind is picked
    // by a fixed order.
    const y = yearFor(cable);
    const before = y ? coverOn(coverRecs, cable.id, y.ph.id) : null;
    const able = [...holders, ...libraryKinds().filter((t) => !holders.some((h) => h.id === t.id) && holdsOf(t, s).says === 'fine')];
    const byKind = new Map();
    const annuals = new Map(); // kinds put in new each year, by their summer cover
    for (const t of able) {
      for (const bed of allBeds.values()) {
        const id = freeId('n');
        const plant = { id, taxon: t.id, bed: bed.id, climbs: [] };
        for (const w of waysOnto(s, t, bed).slice(0, WAY_TRIES)) {
          const tr = tryWay(plant, w.way, t, allBeds, cable, L, spans);
          if (tr.fail) { fails.add(tr.fail); continue; }
          if (tr.left > step) { fails.add('short'); continue; }
          if (!y) break;
          const changed = new Map([[id, { ...plant, climbs: w.way }]]);
          const recsAfter = recsWith(changed);
          out.plantings.tried += 1;
          // a kind put in new each year adds nothing that stands at a year's end: judged by its summer on the cover, and
          // offered only after every kind that stands
          if (t.model.replanted) {
            const summer = summerOn(recsFor({ ...plant, climbs: w.way }), cable.id);
            if (!(summer.fast > COVER_ROUNDING_M)) break;
            const open = leftOpen(recsAfter, changed);
            if (open.broken.length) break;
            const was = annuals.get(t.id);
            if (!was || summer.slow > was.summer.slow + COVER_ROUNDING_M) annuals.set(t.id, { plant, t, w, tr, bed, summer, open });
            break;
          }
          const after = coverOn(recsAfter, cable.id, y.ph.id);
          if (!moved(before, after)) break;
          const open = leftOpen(recsAfter, changed);
          if (open.broken.length) break;
          const was = byKind.get(t.id);
          if (!was || after.slow > was.after.slow + COVER_ROUNDING_M || (Math.abs(after.slow - was.after.slow) <= COVER_ROUNDING_M && after.fast > was.after.fast + COVER_ROUNDING_M)) byKind.set(t.id, { plant, t, w, tr, bed, after, open });
          break;
        }
      }
    }
    out.plantings.kinds = able.length;
    out.plantings.none = able.length - byKind.size - annuals.size;
    if (y) out.plantings.phase = y.ph.id;
    const ranked = [...byKind.values()].sort((a, b) => b.after.slow - a.after.slow || b.after.fast - a.after.fast || (holders.includes(b.t) ? 1 : 0) - (holders.includes(a.t) ? 1 : 0)).slice(0, PLANTINGS_A_SUPPORT);
    const best = ranked[0] ?? null;
    for (const c of ranked) {
      const left = openWords(c.open);
      offers.push({ do: 'plant', command: `python -m bower.table plant ${shownAs} ${c.plant.id} ${c.t.id} ${c.bed.id} ${c.w.way.join(',')}`, words: `Plant ${kindWords(c.t)} in ${c.bed.id} to climb ${c.w.way.join(' then ')}: ${figureWords(cable.id, y, before, c.after)}. ${holders.includes(c.t) ? 'A kind already planted here.' : `A kind not yet planted here: ${leafSaid(c.t)}.`} ${triedWords(c.t, c.tr)}${left.length ? ` ${capital(list(left))}.` : ''}`, onto: { cable: cable.id, plant: c.plant.id, route_m: r3(c.tr.r.total_m), cover_m_before: before, cover_m_after: c.after } });
    }
    // then, in what places are left, the kinds put in new each year: their words lead with what they give
    for (const c of [...annuals.values()].sort((a, b) => b.summer.slow - a.summer.slow || b.summer.fast - a.summer.fast).slice(0, Math.max(PLANTINGS_A_SUPPORT - ranked.length, 0))) {
      const left = openWords(c.open);
      offers.push({ do: 'plant', command: `python -m bower.table plant ${shownAs} ${c.plant.id} ${c.t.id} ${c.bed.id} ${c.w.way.join(',')}`, words: `${capital(summerWords(c.t, c.summer, cable.id))}: ${kindWords(c.t)} in ${c.bed.id} to climb ${c.w.way.join(' then ')}. It adds nothing to ${cable.id}'s cover at a year's end, so no want of cover counts it. ${triedWords(c.t, c.tr)}${left.length ? ` ${capital(list(left))}.` : ''}`, onto: { cable: cable.id, plant: c.plant.id, route_m: r3(c.tr.r.total_m), cover_m_before: before, cover_m_after: before, summer_m: c.summer, replanted: true } });
    }
    // a new bed, where no bed already there gives a way on: at the foot of a timber the cable hangs from, or under its
    // low end, as wide as the nearest bed; a kind already planted first, then any the library holds that grasps it
    const radii = [...allBeds.values()].filter((b) => !b.container && isNum(b.radius_m) && isPoint(b.at_m));
    if (!offers.length && radii.length) {
      const lines = [cable.line, ...(Array.isArray(cable.ends) ? cable.ends.map((e) => e?.line) : [])].filter((x) => typeof x === 'string');
      const spots = [];
      for (const id of lines) {
        const tl = timberById.get(id);
        const pts = tl?.points_m;
        if (!Array.isArray(pts) || !pts.length || !pts.every(isPoint)) continue;
        const low = pts.reduce((a, b) => (b[2] < a[2] ? b : a));
        spots.push({ at: [low[0], low[1]], foot: `at the foot of ${id}` });
      }
      const lowPt = s.points[0][2] <= s.points.at(-1)[2] ? s.points[0] : s.points.at(-1);
      spots.push({ at: [lowPt[0], lowPt[1]], foot: `under ${cable.id}'s low end` });
      // never a kind put in new each year: a bed is made for what stands, and such a kind adds nothing at a year's end
      const lib2 = [...holders, ...libraryKinds().filter((t) => !holders.some((h) => h.id === t.id) && holdsOf(t, s).says === 'fine')].filter((t) => !t.model?.replanted);
      let pick = null;
      for (const sp of spots) {
        const xy = sp.at.map((v) => Math.round(v * 100) / 100);
        const near = radii.reduce((a, b) => (Math.hypot(b.at_m[0] - xy[0], b.at_m[1] - xy[1]) < Math.hypot(a.at_m[0] - xy[0], a.at_m[1] - xy[1]) ? b : a));
        const r0 = near.radius_m;
        if (radii.some((b) => Math.hypot(b.at_m[0] - xy[0], b.at_m[1] - xy[1]) < b.radius_m + r0)) continue; // a bed already there: tried above
        const bedId = freeId('bed');
        const bed = { id: bedId, at_m: [xy[0], xy[1], groundZ], radius_m: r0 };
        const beds2 = new Map([...allBeds, [bedId, bed]]);
        // every kind that grasps it, tried on a copy: the one that covers most of it by the year asked, slow end first
        for (const t of lib2) {
          const plant = { id: freeId('n'), taxon: t.id, bed: bedId, climbs: [] };
          const w = waysOnto(s, t, bed).slice(0, WAY_TRIES).map((x) => ({ x, tr: tryWay(plant, x.way, t, beds2, cable, L, spans) })).find((z) => !z.tr.fail && z.tr.left <= step);
          if (!w || !y) continue;
          out.plantings.tried += 1;
          const after = coverOn(recsWith(new Map([[plant.id, { ...plant, climbs: w.x.way }]]), beds2), cable.id, y.ph.id);
          if (!moved(before, after)) continue;
          if (!pick || after.slow > pick.after.slow + COVER_ROUNDING_M || (Math.abs(after.slow - pick.after.slow) <= COVER_ROUNDING_M && after.fast > pick.after.fast + COVER_ROUNDING_M)) pick = { sp, bed, beds2, plant, t, w: w.x, tr: w.tr, planted: holders.includes(t), after };
        }
        if (pick) break;
      }
      if (pick) {
        const up = { figures: { cover_m_before: before, cover_m_after: pick.after }, words: figureWords(cable.id, y, before, pick.after) };
        const bedCmd = `python -m bower.table bed ${shownAs} ${pick.bed.id} --at=${pick.bed.at_m[0]},${pick.bed.at_m[1]} --radius=${pick.bed.radius_m}`;
        const plantCmd = `python -m bower.table plant ${shownAs} ${pick.plant.id} ${pick.t.id} ${pick.bed.id} ${pick.w.way.join(',')}`;
        offers.push({ do: 'plant', command: bedCmd, commands: [bedCmd, plantCmd], words: `Make a bed, ${pick.bed.id}, at ${pick.bed.at_m[0]}, ${pick.bed.at_m[1]} (${pick.sp.foot}, as wide as the bed nearest), and plant ${kindWords(pick.t)} in it to climb ${pick.w.way.join(' then ')}: ${up.words}. ${pick.planted ? 'A kind already planted here.' : 'A kind not yet planted here, one the library holds that grasps it.'} ${triedWords(pick.t, pick.tr)}`, onto: { cable: cable.id, plant: pick.plant.id, bed: pick.bed.id, route_m: r3(pick.tr.r.total_m), ...(up.figures ? { by: up.figures } : {}) } });
      }
    }
    // why none of the plants already there gets onto it, with the figures
    const cannot = kinds.filter((t) => holdsOf(t, s).says !== 'fine');
    if (cannot.length) brief.grasp = `${list(cannot.map((t) => t.profile.names.label))} cannot grasp its ${s.size ?? 'size, not given'}`;
    if (cannot.length) why.push(`${list(cannot.map((t) => t.profile.names.label))} cannot hold on to its ${s.size ?? 'unsized cable'} by ${cannot.length === 1 ? 'itself' : 'themselves'} (${list(cannot.map((t) => { const g = graspLimit(t).limit; return isNum(g?.value) ? `${t.profile.names.label} grasps at most ${mm(g.value)}, ${IN_WORDS[g.status] ?? 'its standing not said'}` : `the library gives no grasp for ${t.profile.names.label}`; }))})`);
    if (holders.length && !best) {
      const reach = Math.max(...holders.map((t) => reachOf(t, generic)).filter(isNum));
      const bedsNear = [...allBeds.values()].filter((b) => isPoint(b.at_m)).map((b) => ({ b, d: Math.min(dist(b.at_m, s.points[0]), dist(b.at_m, s.points.at(-1))) })).sort((a, b) => a.d - b.d);
      const others = [...things.values()].filter((x) => x.points?.length >= 2 && x.id !== cable.id && holders.some((t) => holdsOf(t, x).says === 'fine')).map((x) => ({ x, d: nearPair(x, s).d })).sort((a, b) => a.d - b.d);
      const how = [`its low end is ${lowZ.toFixed(2)} m up`];
      if (bedsNear.length) how.push(`the nearest bed, ${bedsNear[0].b.id}, is ${m(bedsNear[0].d)} from its nearer end`);
      if (others.length) how.push(`the nearest support a plant here holds, ${others[0].x.id}, comes ${m(others[0].d)} from it`);
      const reasons = [fails.has('fork') ? `a way through the supports near it is read as forking, since it hangs nearer an earlier support of that way than the last` : null, fails.has('down') ? 'every way found comes onto it at its top end' : null, fails.has('short') ? 'every way found leaves part of it bare' : null, fails.has('stem') ? "a way found is longer than the library's longest stem of the kind, so plants.reach would refuse it" : null].filter(Boolean);
      brief.way = 'no route from a bed gets onto it from below, each step within how far a shoot stands out';
      why.push(`no route from any bed reaches it climbing up, each step within the ${isNum(reach) ? `${reach} m` : 'reach'} a shoot of ${list(holders.map((t) => t.profile.names.label))} stands out unsupported at the most: ${list(how)}${reasons.length ? `; ${list(reasons)}` : ''}`);
      out.figures = { low_end_m: r3(lowZ), ...(bedsNear.length ? { nearest_bed: bedsNear[0].b.id, nearest_bed_m: r3(bedsNear[0].d) } : {}), ...(others.length ? { nearest_support: others[0].x.id, nearest_support_m: r3(others[0].d) } : {}), reach_m: isNum(reach) ? reach : null };
    }
    if (!offers.length) {
      const anyHolds = holders.length || libraryKinds().some((t) => holdsOf(t, s).says === 'fine');
      if (!anyHolds) {
        const most = Math.max(...libraryKinds().map((t) => graspLimit(t).limit?.value).filter(isNum));
        out.change = Number.isFinite(most) ? `a cable no thicker than ${mm(most)}, the most any kind the library holds grasps by itself` : 'a cable a kind in the library is known to grasp';
      } else {
        const reach = Math.max(...(holders.length ? holders : libraryKinds()).map((t) => reachOf(t, generic)).filter(isNum));
        out.change = `a support from a bed up to within ${isNum(reach) ? `${reach} m` : 'reach'} of its low end (${lowZ.toFixed(2)} m up), or its low end brought down within that of a support a plant here climbs`;
      }
    }
    out.work = { searches: ontoWork.searches - workBefore.searches, tries: ontoWork.tries - workBefore.tries };
    return out;
  }
  const ontoMemo = new Map();
  const ontoWork = { searches: 0, tries: 0 }; // ways searched for and tried, over every cable: work counted, not timed
  for (const cable of structure.cables ?? []) {
    const s = things.get(cable.id);
    if (!s?.points || s.points.length < 2 || !counts[COVER]) continue;
    const L = along(s.points).at(-1);
    const spans = (onRoutes.get(cable.id) ?? []).sort((a, b) => a[0] - b[0]);
    let covered = 0;
    let reachTo = 0;
    for (const [a, b] of spans) {
      if (b > reachTo) covered += b - Math.max(a, reachTo);
      reachTo = Math.max(reachTo, b);
    }
    const free = L - covered;
    if (free <= step) continue;
    const who = [...new Set(spans.filter(([a, b]) => b - a > step).map((x) => x[2]))];
    const moves = coverOffers(cable, L, spans);
    const onto = ontoOffers(cable, L, spans);
    // a support no plant climbs at all is a cost the designer sees and answers (an offer, or a yes); one partly climbed
    // is a measure, its offers beside it
    const bare = !who.length;
    const b = onto.brief;
    const shortWhy = [b.top ? `${b.top === 1 ? 'the one plant given it arrives' : 'the plants given it arrive'} at its top, and a climber goes up` : null, b.leaves ? `${b.leaves === 1 ? 'the plant given it leaves' : 'the plants given it leave'} it where ${b.leaves === 1 ? 'it arrives' : 'they arrive'}` : null, b.grasp ?? null, b.way ?? null].filter(Boolean);
    const whyWords = bare && onto.why.length ? ` Why: ${onto.why.join('; ')}.` : '';
    const pl = onto.plantings;
    const yp = pl.phase ? phases.find((p) => p.id === pl.phase) : null;
    const kindsHeld = `${pl.kinds} kind${pl.kinds === 1 ? '' : 's'} the library holds that hold${pl.kinds === 1 ? 's' : ''} on to ${cable.id} by ${pl.kinds === 1 ? 'itself' : 'themselves'}`;
    const kindsWords = !pl.kinds || !yp ? '' : pl.none === pl.kinds
      ? ` ${pl.kinds === 1 ? `The one ${kindsHeld}` : `None of the ${kindsHeld}`} covers any more of it by ${phaseName(yp)}, planted in a bed already there.`
      : pl.none ? ` Of the ${kindsHeld}, ${pl.none} cover${pl.none === 1 ? 's' : ''} no more of it by ${phaseName(yp)}, planted in a bed already there.` : '';
    const head = bare ? `${cable.id} is bare: ${shortWhy.length ? list(shortWhy) : 'no plant is given it'}. It is ${m(L)} long, none of it on a plant's route.` : `${m(free)} of ${cable.id}'s ${m(L)} is on no plant's route`;
    const found = {
      says: bare ? 'costs' : 'fine',
      // one fact in both places: where a plant is given it but its route climbs none of it, the short words say that, as
      // the head does, never "no plant climbs" beside "the one plant given it arrives at its top"
      ...(bare ? { waits_on: 'designer', short: plants.some((p) => climbsOf(p).includes(cable.id)) ? 'a support its plants climb none of' : 'a support no plant is given' } : { measure: true }),
      text: `${head}${who.length ? `; ${list(spans.filter(([a, b]) => b - a > step).map(([x, y, id, st]) => `${id} climbs it from ${m(x)} to ${m(y)} ${FROM_START}${st ? `, where its route is stopped (plant --stop; without the stop it would climb on to ${m(st.unstopped_to_m)})` : ''}`))}, each route being one path that meets or leaves it where the thing before or after comes nearest.` : ''}${whyWords}${kindsWords}${moves.length ? '' : ` Nothing is offered: nothing the library holds, from a bed already there or a new one at the foot of what it hangs from, gets onto it going up with its lead and gaps within how far a shoot of it stands out unsupported.${onto.change ? ` What would change that: ${onto.change}.` : ''}`}`,
      figures: { cable: cable.id, length_m: r3(L), on_routes_m: r3(covered), on_no_route_m: r3(free), plants: who, given_to: plants.filter((p) => climbsOf(p).includes(cable.id)).map((p) => p.id), work: onto.work, plantings: onto.plantings, ...(onto.why.length && bare ? { why: onto.why, ...onto.figures } : {}), ...(onto.change ? { change: onto.change } : {}), ...(spans.some((x) => x[3]) ? { stopped: spans.filter((x) => x[3]).map(([, , id, st]) => ({ plant: id, at_m: st.at_m, short_m: st.short_m })) } : {}) },
      figures_said: { length_m: { words: 'length of the support', unit: 'm' }, on_no_route_m: { words: "length on no plant's route", unit: 'm' } },
      rests_on: [],
      moves,
    };
    tell(COVER, [cable.id], found);
    counts[COVER][bare ? 'costs' : 'fine'] += 1;
  }

  // --- a want of cover the library's pace does not meet at both ends by its year: the planting moves a grower would make,
  // each tried on a copy held in memory with the library's figures, kept only where it moves the want's own figure up
  if (lib && coverRecs.length) for (const w of coverWants) {
    const before = coverOn(coverRecs, w.of, w.by);
    const at0 = metAt(w, before);
    if (at0 === 2) continue;
    const s = things.get(w.of);
    const L = along(s.points).at(-1);
    const least = leastOf(w);
    const ph = phases.find((p) => p.id === w.by);
    const y = { ph, want: w.id };
    const spans = (onRoutes.get(w.of) ?? []).slice();
    const on = [...recsBy.keys()].filter((pid) => recsBy.get(pid).some((r) => r.figures.route.some((x) => x.on === w.of && Math.abs(x.to_m - x.from_m) > Math.max(step, 0.01))));
    const work = { tried: 0, by: {}, capped: false };
    const found = [];
    const cmd = (p, taxon, climbs, extra = '') => `python -m bower.table plant ${shownAs} ${p.id} ${taxon} ${p.bed} ${climbs.join(',')}${extra}${keptFlags(p)}`;
    const tryIt = (kind, changed, lead, extra) => {
      if (work.tried >= COVER_TRIES_A_WANT) { work.capped = true; return; }
      work.tried += 1;
      work.by[kind] = (work.by[kind] ?? 0) + 1;
      // the reach rule run on each changed plant's route before it is offered: where plants.reach would refuse it (no
      // stem of the kind as long as the route), it is offered with the stop that makes every stem get there, said, or
      // not at all where no stop on its last support does
      const fitted = new Map();
      for (const [id, p] of changed) {
        const f = fitStop(p);
        if (!f) { work.refused_by_reach = (work.refused_by_reach ?? 0) + 1; return; }
        fitted.set(id, f);
      }
      const stops = [...fitted.values()].filter((f) => f.stop);
      if (stops.length) {
        changed = new Map([...fitted].map(([id, f]) => [id, f.p]));
        extra = { ...extra, commands: (extra.commands ?? []).map((c) => { const f = stops.find((x) => c.includes(` ${x.p.id} `) && /bower\.table plant /.test(c)); return f ? `${c.replace(/ --stop=\S+/, '')} --stop=${f.stop}` : c; }), stops: stops.map((f) => ({ plant: f.p.id, on: f.on, at_m: f.stop })) };
        lead = kind === 'stop' ? `Move ${stops[0].p.id}'s stop on ${w.of} further along, to ${stops[0].stop} m` : lead;
        lead = `${lead}, ${list(stops.map((f) => `with ${f.p.id}'s stop at ${f.stop} m along ${f.on} measured from its start`))}, so every stem of it gets there by the library's shortest (plants.reach would refuse the route without it; ${STOP_NOT_GROWN})`;
      }
      const recs = recsWith(changed);
      const after = coverOn(recs, w.of, w.by);
      if (!moved(before, after)) return;
      const open = leftOpen(recs, changed);
      if (kind === 'second' && open.crowded.some((c) => c.cable === w.of)) return; // no room on it by the library's count of stems
      found.push({ kind, after, open, lead, ...extra, breaks: open.broken.filter((x) => x.id !== w.id).map((x) => ({ want: x.id, cover_m_before: coverOn(coverRecs, x.of, x.by), cover_m_after: coverOn(recs, x.of, x.by) })) });
    };
    const plantsOn = on.map((pid) => plantById.get(pid)).filter(Boolean);
    // (d) a stop on it taken off, where the route stops short on it
    for (const p of plantsOn) if (isNum(p.stop_m) && climbsOf(p).at(-1) === w.of) {
      const { stop_m: _, ...q } = p;
      tryIt('stop', new Map([[p.id, q]]), `Take ${p.id}'s stop off ${w.of}, so it climbs to the end`, { same: true, commands: [cmd(p, p.taxon ?? p.species, climbsOf(p), ' --stop=-')], plant: p.id });
    }
    // (b) a second plant of the same kind in the same bed on the same route
    const seen = new Set();
    for (const p of plantsOn) {
      const key = `${p.taxon ?? p.species}|${p.bed}|${climbsOf(p).join(',')}|${p.stop_m ?? ''}`;
      if (seen.has(key)) continue;
      seen.add(key);
      const id = freeId('n');
      const t = lib.taxon(p.taxon ?? p.species);
      tryIt('second', new Map([[id, { ...p, id }]]), `A second ${t.profile?.names?.label ?? p.taxon} in ${p.bed} on ${climbsOf(p).join(' then ')}`, { same: true, commands: [cmd({ ...p, id }, p.taxon ?? p.species, climbsOf(p), isNum(p.stop_m) ? ` --stop=${p.stop_m}` : '')], plant: id });
    }
    // (c) a plant of a kind already on it from another bed, or one on it routed another way (entering from its other end)
    const kindsOn = [...new Map(plantsOn.map((p) => [p.taxon ?? p.species, lib.taxon(p.taxon ?? p.species)])).values()].filter((t) => !t.absent && !t.missing && t.model);
    const firstWay = (plant, t, bed) => waysOnto(s, t, bed).slice(0, WAY_TRIES).find((x) => x.way.join(',') !== climbsOf(plant).join(',') && !tryWay(plant, x.way, t, allBeds, { id: w.of }, L, spans, true).fail);
    for (const p of plantsOn) {
      const t = lib.taxon(p.taxon ?? p.species);
      if (t.absent || t.missing || !t.model) continue;
      const x = firstWay(p, t, allBeds.get(p.bed));
      if (x) tryIt('reroute', new Map([[p.id, replanted(p, x.way)]]), `Route ${p.id} another way, to climb ${x.way.join(' then ')}`, { same: true, commands: [cmd(p, p.taxon ?? p.species, x.way)], plant: p.id });
    }
    for (const t of kindsOn) for (const bed of allBeds.values()) {
      const id = freeId('n');
      const plant = { id, taxon: t.id, bed: bed.id, climbs: [] };
      if (plantsOn.some((p) => p.bed === bed.id && (p.taxon ?? p.species) === t.id && waysOnto(s, t, bed)[0]?.way.join(',') === climbsOf(p).join(','))) continue; // that is (b)
      const x = firstWay(plant, t, bed);
      if (x) tryIt('way', new Map([[id, { ...plant, climbs: x.way }]]), `Another ${t.profile.names.label} in ${bed.id}, to climb ${x.way.join(' then ')}`, { same: true, commands: [cmd(plant, t.id, x.way)], plant: id });
    }
    // (e) another kind the library holds in place of one on it: the same way of climbing, held on every support it climbs
    for (const p of plantsOn) {
      const tp = lib.taxon(p.taxon ?? p.species);
      if (tp.absent || tp.missing) continue;
      for (const k of libraryKinds()) {
        if (k.id === tp.id || k.profile.attachment.mechanism !== tp.profile.attachment.mechanism) continue;
        if (k.model?.replanted) continue; // a kind put in new each year is never offered in place of a plant the design has

        if (!climbsOf(p).every((id) => things.get(id)?.points && holdsOf(k, things.get(id)).says !== 'no')) continue;
        tryIt('swap', new Map([[p.id, { ...p, taxon: k.id }]]), `${capital(kindName(k))} in place of ${p.id}'s ${tp.profile.names.label}, on the same route`, { same: false, commands: [cmd(p, k.id, climbsOf(p), isNum(p.stop_m) ? ` --stop=${p.stop_m}` : '')], plant: p.id, other: `What else changes: ${leafSaid(k)}; ${leafSaid(tp)}` });
      }
    }
    // best first: what breaks no other want before what does; then how it meets the want; another kind never above a
    // move of the same kind that meets it; then the slow end, then the fast
    const sameMeets = found.some((f) => f.same && !f.breaks.length && metAt(w, f.after) > 0);
    const tier = (f) => (f.breaks.length ? 10 : 0) + (2 - metAt(w, f.after)) + (!f.same && sameMeets ? 1.5 : 0);
    const seenCmd = new Set();
    const best = found.sort((a, b) => tier(a) - tier(b) || b.after.slow - a.after.slow || b.after.fast - a.after.fast).filter((f) => !seenCmd.has(f.commands.join('|')) && seenCmd.add(f.commands.join('|'))).slice(0, OFFERS_A_WANT);
    const leastWords = w.as === 'share' ? `${Math.round(w.least * 1000) / 10}% of it (${m2(least)})` : m2(least);
    const meetWords = (a) => { const k = metAt(w, a); return k === 2 ? `meeting ${w.id}'s ${m2(least)} at both ends` : k === 1 ? `meeting ${w.id}'s ${m2(least)} at the fast end only` : `still short of ${w.id}'s ${m2(least)}, ${m2(Math.max(a.fast - before.fast, a.slow - before.slow))} nearer`; };
    const moves = best.map((f) => {
      const leaves = [...openWords(f.open).map((x) => `${capital(x)}.`), ...f.breaks.map((b) => `${b.want} would no longer be met: ${bandM(b.cover_m_before)} becomes ${bandM(b.cover_m_after)}.`)];
      return {
        do: 'plant',
        command: f.commands[0],
        ...(f.commands.length > 1 ? { commands: f.commands } : {}),
        cable: w.of,
        plant: f.plant,
        words: `${f.lead}: ${bandM(before)} of ${w.of} by ${phaseName(ph)} becomes ${afterM(f.after, w.of)}, ${meetWords(f.after)}.${f.other ? ` ${f.other}.` : ''} Tried on a copy with the library's figures.${leaves.length ? ` ${leaves.join(' ')}` : ''}`,
        would: { against: w.id, cover_m_before: before, cover_m_after: f.after, least_m: r3(least), meets: MEETS[metAt(w, f.after)], ...(leaves.length ? { leaves } : {}), ...(f.breaks.length ? { breaks: f.breaks } : {}) },
      };
    });
    const triedWords = Object.entries(work.by).map(([k, n]) => `${n} ${TRIED_KINDS[k][n === 1 ? 0 : 1]}`);
    const meets = best.some((f) => metAt(w, f.after) > 0 && !f.breaks.length);
    const noneWords = `${work.tried ? `Tried on a copy: ${list(triedWords)}${best.length ? '' : ', and none moves it'}` : 'There is no planting move to try on it'}; by the library's figures no planting move reaches ${leastWords} by ${phaseName(ph)}, so whether the year or the figure gives is the designer's to say.`;
    // beside the figure, never inside it: what the kinds put in new each year add to it in summer
    const summers = on.map((pid) => ({ p: plantById.get(pid), c: summerOn(recsBy.get(pid), w.of) })).filter(({ p, c }) => p && c.fast > COVER_ROUNDING_M);
    const summerSaid = summers.length ? ` ${capital(list(summers.map(({ p, c }) => { const t = lib.taxon(p.taxon ?? p.species); return `in summer each year ${p.id} (${kindName(t)}, ${replantWords(t)}) adds up to ${bandM(c)} of ${w.of}, gone by winter`; })))}: not counted in the figure, which is what stands at the year's end.` : '';
    const text = `${w.id} asks ${leastWords} of ${w.of} by ${phaseName(ph)}; by the library's pace the plants on it cover ${bandM(before)} by then, ${at0 === 1 ? 'meeting it at the fast end only' : 'short of it even at the fast end'}.${summerSaid} ${meets ? `Tried on a copy: ${list(triedWords)}; ${found.length} move${found.length === 1 ? 's' : ''} it, the best ${best.length} offered.` : noneWords} ${NO_STOCK_WORDS}${work.capped ? ` The trials stop at ${COVER_TRIES_A_WANT} a want, a bound of this tool's own, so some moves were not tried.` : ''}`;
    tell(COVER, [w.of], {
      says: 'fine',
      measure: true,
      group: `want:${w.id}`,
      text,
      figures: { want: w.id, of: w.of, by: w.by, least_m: r3(least), length_m: r3(L), cover_m: before, held: false, met: MEETS[at0], tried: work.tried, tried_by: work.by, moved: found.length, cap: COVER_TRIES_A_WANT, capped: work.capped, offers: moves.length },
      figures_said: { cover_m: { words: `cover of ${w.of} by ${phaseName(ph)}, slow to fast pace`, unit: 'm' }, least_m: { words: `least ${w.id} asks`, unit: 'm' } },
      ...(moves.length ? {} : { wants_tried: { [w.id]: { tried: work.tried, words: noneWords } } }),
      rests_on: [],
      moves,
    });
  }

  // --- a want of at most so many months with nothing in flower that the library's months do not hold: each kind the
  // library holds whose months in flower fall in the bare months, planted on a copy in a bed already there, on a cable it
  // holds by itself where the crowding count leaves room for it; never in place of a plant the design has
  let flowerCount = 0;
  const flowerWants = (Array.isArray(structure.wants) ? structure.wants : []).filter((w) => w?.what === 'flowerless-months' && isNum(w.most));
  if (lib && plants.length && flowerWants.length) {
    const monthsOf = (t) => { const fm = t?.profile?.flowering?.monthsUK; return Array.isArray(fm?.value) && fm.value.length ? { months: fm.value, status: fm.status } : null; };
    // the planting's flower row as gives.calendar makes it: in flower where any kind is, not known where none is and one is not known
    const row = Array(12).fill('.');
    for (const p of plants) {
      const t = lib.taxon(p.taxon ?? p.species);
      const f = t.absent || t.missing ? null : monthsOf(t);
      for (let i = 0; i < 12; i++) if (f?.months.includes(i + 1)) row[i] = 'F'; else if (!f && row[i] !== 'F') row[i] = '?';
    }
    const bare = row.flatMap((c, i) => (c === '.' ? [i + 1] : []));
    const lastPh = [...phases].sort((a, b) => a.year - b.year).at(-1) ?? null;
    for (const w of flowerWants) {
      if (bare.length <= w.most) continue;
      const ph = phases.find((p) => p.id === w.by) ?? lastPh;
      const work = { tried: 0, capped: false };
      const flowering = libraryKinds().map((k) => ({ k, f: monthsOf(k) })).filter(({ f }) => f && f.months.some((mo) => bare.includes(mo)));
      const found = [];
      for (const { k, f } of flowering) {
        let place = null;
        let tries = 0;
        for (const cable of structure.cables ?? []) {
          const s = things.get(cable.id);
          if (!s?.points || s.points.length < 2 || holdsOf(k, s).says !== 'fine') continue;
          for (const bed of allBeds.values()) {
            if (tries >= FLOWER_PLACES_A_KIND) break;
            if (work.tried >= FLOWER_TRIES_A_WANT) { work.capped = true; break; }
            const id = freeId('n');
            const plant = { id, taxon: k.id, bed: bed.id, climbs: [] };
            const x = waysOnto(s, k, bed).slice(0, WAY_TRIES).find((y) => !tryWay(plant, y.way, k, allBeds, { id: s.id }, along(s.points).at(-1), onRoutes.get(s.id) ?? []).fail);
            if (!x) continue;
            tries += 1;
            work.tried += 1;
            const changed = new Map([[id, { ...plant, climbs: x.way }]]);
            const recs = recsWith(changed);
            const open = leftOpen(recs, changed);
            if (open.crowded.some((c) => c.at_risk.includes(id))) continue; // no room for it on its way, by the library's count of stems
            const was = ph ? coverOn(coverRecs, s.id, ph.id) : null;
            const cov = ph ? coverOn(recs, s.id, ph.id) : null;
            const gain = cov ? cov.slow - was.slow + cov.fast - was.fast : 0;
            if (!place || gain > place.gain + COVER_ROUNDING_M) place = { s, bed, way: x.way, id, was, cov, gain, open };
          }
        }
        if (place) found.push({ k, f, after: bare.filter((mo) => !f.months.includes(mo)), place });
      }
      // every kind that stands before any put in new each year
      const yearly = (k) => (k.model?.replanted ? 1 : 0);
      const best = found.sort((a, b) => yearly(a.k) - yearly(b.k) || a.after.length - b.after.length || (b.place.cov?.slow ?? 0) - (a.place.cov?.slow ?? 0)).slice(0, OFFERS_A_WANT);
      const within = (n) => (n <= w.most ? `within the ${w.most} asked` : `still more than the ${w.most} asked`);
      const moves = best.map(({ k, f, after, place }) => {
        const annual = !!k.model?.replanted;
        const summer = annual ? summerOn(recsFor({ id: place.id, taxon: k.id, bed: place.bed.id, climbs: place.way }), place.s.id) : null;
        const leaves = [
          ...(annual ? [`It adds nothing to ${place.s.id}'s cover at a year's end; in summer each year up to ${bandM(summer)} of it, gone by winter.`] : place.cov ? [place.was.fast > COVER_ROUNDING_M ? `Cover of ${place.s.id} by ${phaseName(ph)}: ${bandM(place.was)} becomes ${afterM(place.cov, place.s.id)}, slow to fast pace.` : `It covers ${bandM(place.cov)} of ${place.s.id} by ${phaseName(ph)}, slow to fast pace.`] : []),
          `${capital(leafSaid(k))}.`,
          ...openWords(place.open).map((x) => `${capital(x)}.`),
        ];
        return {
          do: 'plant',
          command: `python -m bower.table plant ${shownAs} ${place.id} ${k.id} ${place.bed.id} ${place.way.join(',')}`,
          plant: place.id,
          cable: place.s.id,
          words: `${annual ? `Put in new every year, ${replantWords(k)}: ` : ''}${annual ? kindName(k) : capital(kindName(k))} in ${place.bed.id} on ${place.s.id}${place.way.length > 1 ? ` (climbing ${place.way.join(' then ')})` : ''}: in flower ${monthWords(f.months)}${annual ? ' in each year it is planted' : ''} (the library's months, ${IN_WORDS[f.status] ?? 'its standing not said'}); ${bare.length} months with nothing in flower becomes ${after.length}, ${within(after.length)}. Tried on a copy with the library's figures. ${leaves.join(' ')}`,
          would: { against: w.id, before: bare.length, after: after.length, unit: 'months', leaves, ...(annual ? { replanted: true } : {}) },
        };
      });
      const unknownMonths = row.flatMap((c, i) => (c === '?' ? [i + 1] : []));
      const noneWords = !flowering.length
        ? `No kind the library holds that climbs flowers in ${monthWords(bare)}, so no planting move brings the bare months down; whether the months or the planting gives is the designer's to say.`
        : `${flowering.length} kind${flowering.length === 1 ? '' : 's'} the library holds that climb${flowering.length === 1 ? 's' : ''} flower${flowering.length === 1 ? 's' : ''} in some of those months, and none has a place: no bed already there gives ${flowering.length === 1 ? 'it' : 'one'} a way onto a cable it holds by itself with room (${work.tried} tried). Only in place of a plant the design has could one go in, and that changes what was planted for another reason, so none is offered; whether the months or the planting gives is the designer's to say.`;
      flowerCount += 1;
      tell(FLOWER, plants.map((p) => p.id), {
        says: 'fine',
        measure: true,
        group: `want:${w.id}`,
        text: `${w.id} asks at most ${w.most} month${w.most === 1 ? '' : 's'} with nothing in flower; by the library's months nothing is in flower ${monthWords(bare)}, ${bare.length} months${unknownMonths.length ? `, and whether anything is in flower ${monthWords(unknownMonths)} is not known` : ''}. ${moves.length ? `Of the ${flowering.length} kinds the library holds that climb and flower in some of those months, ${found.length} ${found.length === 1 ? 'has' : 'have'} a place in a bed already there (${work.tried} places tried); the best ${moves.length} offered, none in place of a plant the design has.` : noneWords}${work.capped ? ` The trials stop at ${FLOWER_TRIES_A_WANT} a want, a bound of this tool's own, so some places were not tried.` : ''}`,
        figures: { want: w.id, months_nothing_in_flower: bare, most: w.most, kinds_flowering_then: flowering.map(({ k }) => k.id), placed: found.length, tried: work.tried, cap: FLOWER_TRIES_A_WANT, capped: work.capped, offers: moves.length },
        figures_said: { months_nothing_in_flower: { words: 'months with nothing in flower', unit: 'months' } },
        ...(moves.length ? {} : { wants_tried: { [w.id]: { tried: work.tried, words: noneWords } } }),
        rests_on: best.map(({ k, f }) => theirFigure(`${k.id}.taxon.flowering.monthsUK`, { value: f.months, status: f.status })),
        moves,
      });
    }
  }

  // --- more plants on one cable than the library lets stems share it, as the simulator counts them (crowdedCables)
  if (crowding && coverRecs.length && lib) for (const c of crowdedCables(coverRecs, plantById, lib, structure)) tell(COVER, [c.cable, ...c.plants], crowdedNote(c));

  // --- cover by bed, by year: which bed's supports are least covered (plants.cover, where a designer asking after cover
  // looks; gives speaks of what the cover gives, not of where it is)
  if (phases.length && coverRecs.length) {
    const byBed = bedCover({ structure, things, coverRecs, plantById, phases, beds: new Map([...(structure.beds ?? []).map((b) => [b.id, b]), ...containerBeds(structure, things, timber).map((b) => [b.id, b])]) });
    if (byBed) tell(COVER, byBed.about, byBed.found);
  }

  // --- the leaf the cover makes, facing out, by year: one measure for the design. Along each support, each step
  // counted once at the broadest any plant's cover is there (the breadth to both sides), so two plants on one stretch
  // are not counted twice; air stretches are left out.
  let leafNote = null;
  if (phases.length && coverRecs.length) {
    const sized = coverRecs.filter((r) => r.figures.breadth);
    const unsized = [...new Set(coverRecs.filter((r) => !r.figures.breadth).map((r) => r.plant.split(' ')[0]))];
    if (sized.length) {
      const bySupport = new Map();
      for (const r of sized) for (const x of r.figures.route) if (x.on) (bySupport.get(x.on) ?? bySupport.set(x.on, new Set()).get(x.on)).add(r);
      const byPhase = {};
      for (const ph of phases) {
        const row = {};
        for (const end of ['slow', 'fast']) {
          let area = 0;
          for (const [sid, recs] of bySupport) {
            const sp = things.get(sid);
            if (!sp?.points) continue;
            const L = along(sp.points).at(-1);
            const strips = [...recs].map((r) => {
              const b = r.figures.by_phase[ph.id];
              if (!b?.breadth_m) return null;
              const grown = coveredOn(r.figures.route, b[`${end}_m`]).filter((x) => x.on === sid);
              const old = coveredOn(r.figures.route, b.bearing_m[end]).filter((x) => x.on === sid);
              return { grown, old, base: 2 * b.breadth_m[end].base, tip: 2 * b.breadth_m[end].tip };
            }).filter(Boolean);
            for (let d = AREA_STEP_M / 2; d < L; d += AREA_STEP_M) {
              let w = 0;
              for (const st of strips) {
                if (st.old.some((x) => x.a <= d && d <= x.b)) w = Math.max(w, st.base);
                else if (st.grown.some((x) => x.a <= d && d <= x.b)) w = Math.max(w, st.tip);
              }
              area += w * AREA_STEP_M;
            }
          }
          row[`${end}_m2`] = Math.round(area * 100) / 100;
        }
        byPhase[ph.id] = row;
      }
      const rows = phases.map((ph) => `${ph.id}: ${byPhase[ph.id].slow_m2 === byPhase[ph.id].fast_m2 ? byPhase[ph.id].slow_m2 : `${byPhase[ph.id].slow_m2} to ${byPhase[ph.id].fast_m2}`} m2`);
      const rests = [];
      for (const r of sized) for (const id of r.figures.breadth.rests_on) if (!rests.includes(id)) rests.push(id);
      leafNote = {
        says: 'fine',
        measure: true,
        waits_on: 'growth',
        text: `The cover makes this much leaf facing out, by phase, slow end to fast end of a year's growth: ${rows.join('; ')}. Each plant's cover as far as its cover note gives it, as broad as its side shoots and leaves stand to both sides (thinner toward the tip), a stretch two plants share counted once at the broader; the air between supports left out.${unsized.length ? ` ${list(unsized)} ${unsized.length === 1 ? 'is' : 'are'} not counted: the library holds nothing that gives ${unsized.length === 1 ? 'its' : 'their'} breadth.` : ''} It rests on the furthest the growth figures allow and on the side shoot and leaf figures named, mostly guesses: a grown run answers it first.`,
        figures: { by_phase: byPhase, plants: [...new Set(sized.map((r) => r.plant.split(' ')[0]))], not_counted: unsized, step_m: AREA_STEP_M, rests_on: rests },
        rests_on: [],
        moves: [],
      };
      tell(LEAF, leafNote.figures.plants, { ...leafNote, group: 'planting' });
    }
  }

  // --- containers: what plants in containers and plants below share, what waters each, how big, and what is left
  const containers = containersOf(structure);
  const containerCounts = { [WATER]: zero(), [POT]: zero(), [OFF]: zero() };
  if (plants.length && lib) {
    const allBeds = new Map([...(structure.beds ?? []).map((b) => [b.id, b]), ...containerBeds(structure, things, timber).map((b) => [b.id, b])]);
    const inContainer = plants.filter((pl) => allBeds.get(pl.bed)?.container);

    // a support climbed both by a plant from a container and by another: each one's stretch by phase, and together,
    // a stretch two of them cover counted once
    const bySupport = new Map();
    for (const rec of coverRecs) for (const x of rec.figures.route) if (x.on) (bySupport.get(x.on) ?? bySupport.set(x.on, new Set()).get(x.on)).add(rec);
    for (const [sid, recSet] of bySupport) {
      const recs = [...recSet];
      if (recs.length < 2 || !recs.some((r) => r.container)) continue;
      const s = things.get(sid);
      const L = s?.points ? along(s.points).at(-1) : null;
      const byPhase = {};
      const rows = [];
      for (const ph of phases) {
        const row = { slow_m: null, fast_m: null, by_plant: {} };
        for (const end of ['slow', 'fast']) {
          const spans = [];
          for (const r of recs) {
            const d = r.figures.by_phase[ph.id]?.[`${end}_m`];
            const mine = isNum(d) ? coveredOn(r.figures.route, d).filter((x) => x.on === sid) : [];
            spans.push(...mine);
            const len = unionLength(mine);
            (row.by_plant[r.plant] ??= {})[`${end}_m`] = r3(len);
            if (mine.length) row.by_plant[r.plant][`${end}_span_m`] = [r3(Math.min(...mine.map((x) => x.a))), r3(Math.max(...mine.map((x) => x.b)))];
          }
          row[`${end}_m`] = r3(unionLength(spans));
          row[`${end}_sum_m`] = r3(recs.reduce((a, r) => a + row.by_plant[r.plant][`${end}_m`], 0));
        }
        byPhase[ph.id] = row;
        const band = (a, b) => (a === b ? m(a) : `${m(a)} to ${m(b)}`);
        const each = recs.map((r) => {
          const b = row.by_plant[r.plant];
          const span = b.fast_span_m ? ` (${r3(b.fast_span_m[0]).toFixed(2)} to ${r3(b.fast_span_m[1]).toFixed(2)} m ${FROM_START})` : '';
          return `${r.plant}${r.container ? ` from ${r.container}` : ''} ${band(b.slow_m, b.fast_m)}${span}`;
        });
        const twice = row.fast_sum_m - row.fast_m > 0.005 ? `, ${m(row.fast_sum_m - row.fast_m)} of it covered more than once and counted once` : '';
        rows.push(`${ph.id}: ${list(each)}; together ${band(row.slow_m, row.fast_m)}${twice}`);
      }
      tell(COVER, [sid, ...recs.map((r) => r.plant)], {
        group: `support:${sid}`,
        says: 'fine',
        measure: true,
        waits_on: 'growth',
        text: `${sid}${isNum(L) ? ` (${m(L)} long)` : ''}, climbed from a container above and from below: by phase, slow end to fast end of a year's growth, ${rows.join('; ')}. Each plant's stretch is as its own cover note gives it, the furthest the figures allow, on guesses; a stretch two plants cover is counted once in the total.`,
        figures: { support: sid, length_m: isNum(L) ? r3(L) : null, plants: recs.map((r) => r.plant), by_phase: byPhase },
        rests_on: [],
        moves: [],
      });
    }

    // what waters each container, and each bed
    const routes = waterRoutesOf(structure);
    const servedBy = (id) => routes.filter((r) => Array.isArray(r.serves) && r.serves.includes(id)).map((r) => r.id);
    for (const c of containers) {
      const by = servedBy(c.id);
      const theirs = plants.filter((pl) => pl.bed === c.id).map((pl) => pl.id);
      if (by.length) {
        tell(WATER, [c.id, ...by], { says: 'fine', text: `${c.id} is watered by ${list(by)}.`, figures: { container: c.id, routes: by }, rests_on: [], moves: [] });
        containerCounts[WATER].fine += 1;
      } else {
        const why = 'no water route serves it (the serves of a route says what it waters)';
        tell(WATER, [c.id, ...theirs], {
          says: 'no', waits_on: 'designer',
          text: `${c.id}: ${why}. Nothing here counts rain on soil hung above the ground.`,
          figures: { container: c.id, routes: [] },
          rests_on: [],
          moves: [{ do: 'route', words: `Give it a water route: python -m bower.table route <folder> <id> --what=water --along=<the lines or cables it runs along> --serves=${c.id} (the shape of the move; no path is guessed here).` }],
        });
        containerCounts[WATER].no += 1;
      }
    }
    const usedBeds = [...new Set(plants.map((pl) => pl.bed))].filter((id) => allBeds.has(id) && !allBeds.get(id).container);
    const wateredBeds = usedBeds.filter((id) => servedBy(id).length);
    for (const id of wateredBeds) {
      tell(WATER, [id, ...servedBy(id)], { says: 'fine', text: `${id} is watered by ${list(servedBy(id))}.`, figures: { bed: id, routes: servedBy(id) }, rests_on: [], moves: [] });
      containerCounts[WATER].fine += 1;
    }
    const dryBeds = usedBeds.filter((id) => !servedBy(id).length);
    if (dryBeds.length && (containers.length || routes.length)) {
      tell(WATER, dryBeds, { says: 'unknown', waits_on: 'site', text: 'The beds in the ground are watered by rain and what the soil holds, and neither is held here: whether that is enough is the site\'s to say.', figures: { beds: dryBeds }, rests_on: [], moves: [] });
      containerCounts[WATER].unknown += 1;
    }

    // whether each container is big enough: the library holds no root volume or water need, so this is named, once a kind
    const kinds = new Map();
    for (const pl of inContainer) {
      const id = pl.taxon ?? pl.species;
      (kinds.get(id) ?? kinds.set(id, []).get(id)).push(pl);
    }
    for (const [id, pls] of kinds) {
      const t = lib.taxon(id);
      if (t.absent || t.missing) continue; // told once, about the plant
      const label = t.profile.names.label;
      const uses = [...new Set(pls.map((pl) => pl.bed))].map((cid) => {
        const c = allBeds.get(cid).container;
        const from = typeof c.from === 'string' ? c.from : null;
        const off = offOf(c, structure, phases);
        const fromY = from ? phases.find((x) => x.id === from)?.year ?? null : 0;
        const seasons = off && isNum(off.year) && isNum(fromY) ? off.year - fromY : null;
        return { id: cid, volume_l: isNum(c.volume_l) ? c.volume_l : null, from, until: off?.phase ?? null, seasons, plants: pls.filter((pl) => pl.bed === cid).map((pl) => pl.id) };
      });
      const noVolume = uses.filter((u) => u.volume_l === null);
      const when = (u) => `${u.from ? `from ${nameOf(phases, u.from)}` : 'from planting'}${u.until ? ` until ${nameOf(phases, u.until)}${u.seasons !== null ? `, ${u.seasons} growing season${u.seasons === 1 ? '' : 's'}` : ''}` : ', with nothing saying it comes off'}`;
      const where = uses.map((u) => `${list(u.plants)} in ${u.id} (${u.volume_l === null ? 'its volume not given' : `${u.volume_l} litres`}, ${when(u)})`);
      if (noVolume.length) {
        tell(POT, [...noVolume.map((u) => u.id), ...noVolume.flatMap((u) => u.plants)], { group: `kind:${id}`, says: 'unknown', waits_on: 'designer', text: `${label}: ${list(where)}. Give each container its volume (volume_l), so a person can judge it.`, figures: { taxon: id, containers: uses }, rests_on: [], moves: [{ words: `Say how many litres ${list(noVolume.map((u) => u.id))} hold${noVolume.length === 1 ? 's' : ''} (volume_l).` }] });
        containerCounts[POT].unknown += 1;
      }
      const sized = uses.filter((u) => u.volume_l !== null);
      if (!sized.length) continue;
      const inPots = lib.observations(id).list.filter((o) => o?.grown?.rootedIn === 'container');
      const amount = ([a, b], unit) => (a === b ? `${a} ${unit}` : `${a} to ${b} ${unit}`);
      // the soil a plant of it needs by age: a series of observations (roots.soilVolumeL, EXPECTS.soilVolume)
      const pair = (v) => (Array.isArray(v) && v.length === 2 && v.every(isNum) ? v : isNum(v) ? [v, v] : null);
      const soil = lib.observations(id).list.filter((o) => o?.quantity === EXPECTS.soilVolume && (o.subject?.relation ?? 'this_taxon') === 'this_taxon' && pair(o.age?.years) && pair(o.value));
      const used = heldParam(t, EXPECTS.transpiration);
      const missing = [
        ...(soil.length ? [] : [`${id}: ${EXPECTS.soilVolume}, the litres of soil a plant of it needs, by age`]),
        ...(used ? [] : [`${id}: ${EXPECTS.transpiration}, the litres of water a plant of it uses in a growing season`]),
      ];
      const missingNames = [...(soil.length ? [] : [EXPECTS.soilVolume]), ...(used ? [] : [EXPECTS.transpiration])];
      const judged = sized.map((u) => {
        const at = isNum(u.seasons) ? soil.find((o) => pair(o.age.years)[0] <= u.seasons && u.seasons <= pair(o.age.years)[1]) ?? null : null;
        if (!at) return { u, at: null, word: 'unknown' };
        const [lo, hi] = pair(at.value);
        return { u, at, word: hi <= u.volume_l ? 'fine' : lo > u.volume_l ? 'no' : 'unknown' };
      });
      const word = judged.some((j) => j.word === 'no') ? 'no' : judged.some((j) => j.word === 'unknown') ? 'unknown' : 'fine';
      const soilWords = judged.map((j) => (j.at ? `${j.u.id}: a plant of it ${j.u.seasons} seasons old needs ${amount(pair(j.at.value), 'litres')} of soil (${IN_WORDS[j.at.status] ?? 'its standing not said'}), against ${j.u.volume_l}` : null)).filter(Boolean);
      const said = [`${label}: ${list(sized.map((u) => where[uses.indexOf(u)]))}.`];
      if (soilWords.length) said.push(`${soilWords.join('; ')}.`);
      if (word === 'unknown') said.push(soil.length ? 'For the years it is there, the library holds no soil a plant of it needs at that age.' : `Whether that is enough is not known: the plant library holds no soil a plant of it needs by age (${EXPECTS.soilVolume}).`);
      said.push(used ? `It uses ${amount(pair(used.value), 'litres')} of water in a growing season (${IN_WORDS[used.status] ?? 'its standing not said'}; ${EXPECTS.transpiration}).` : `How much water it uses in a season is not held either (${EXPECTS.transpiration}).`);
      if (inPots.length) said.push(`It holds ${inPots.length} observation${inPots.length === 1 ? '' : 's'} of stems grown rooted in a container, none of which gives the container's size.`);
      const rests = [...new Set(judged.map((j) => j.at).filter(Boolean))].map((o) => ({ id: o.id ?? `${id}.observations.${EXPECTS.soilVolume}`, value: o.value, unit: 'litres', status: STANDING[o.status] ?? 'guess', their_status: o.status, read: o.read === true, ...(o.source ? { source: o.source } : {}), age_years: o.age.years }));
      if (used) rests.push(theirFigure(`${id}.model.${EXPECTS.transpiration}`, used));
      tell(POT, [...sized.map((u) => u.id), ...sized.flatMap((u) => u.plants)], {
        group: `kind:${id}`,
        says: word, ...(word === 'fine' ? { measure: true } : {}), waits_on: word === 'no' ? 'designer' : word === 'unknown' ? 'library' : undefined,
        ...(word === 'unknown' && missingNames.length ? { missing: missingNames } : {}),
        text: said.join(' '),
        figures: { taxon: id, containers: sized, ...(missing.length ? { missing } : {}), judged: judged.map((j) => ({ container: j.u.id, seasons: j.u.seasons, volume_l: j.u.volume_l, needs_l: j.at ? pair(j.at.value) : null, says: j.word })), water_l_per_season: used ? used.value : null },
        rests_on: rests,
        moves: word === 'no' ? judged.filter((j) => j.word === 'no').map((j) => ({ words: `A container of ${pair(j.at.value)[1]} litres or more for ${list(j.u.plants)}, or one that comes off sooner.` })) : word === 'unknown' ? [{ words: `A soil volume by age (${EXPECTS.soilVolume}) and a season's water use (${EXPECTS.transpiration}) for ${label} in the plant library would answer this; until then a person judges the litres and the years above.` }] : [],
      });
      containerCounts[POT][word === 'fine' ? 'fine' : word] += 1;
    }

    // when a container comes off: what its plant lives on after
    for (const pl of inContainer) {
      const c = allBeds.get(pl.bed).container;
      const life = lifeOf(pl, allBeds, structure, phases);
      if (!life.off) continue; // nothing says it comes off: nothing is asked
      const at = life.off.phase ? nameOf(phases, life.off.phase) : null;
      if (life.off.problem || !at) {
        tell(OFF, [c.id, pl.id], { says: 'unknown', waits_on: 'designer', text: `${c.id}: when it comes off is not known: ${life.off.problem ?? 'no phase says when'}.`, figures: { container: c.id, plant: pl.id }, rests_on: [], moves: [{ words: `Say the phase ${c.id} comes off (until), or a bond of the design it waits on (until_bond).` }] });
        containerCounts[OFF].unknown += 1;
      } else if (!life.bonds.length) {
        tell(OFF, [c.id, pl.id], {
          says: 'no', waits_on: 'designer',
          text: `${c.id} comes off at ${at} and nothing joins its plant ${pl.id} to one that stays: after that ${pl.id} has no roots and no join to live through.`,
          figures: { container: c.id, plant: pl.id, off: life.off.phase, by: life.off.by, bonds: [] },
          rests_on: [],
          moves: [{ words: `Train ${pl.id} as a living member and join it by a bond to a stem rooted in the ground before ${at}; or keep ${c.id} on.` }],
        });
        containerCounts[OFF].no += 1;
      } else {
        tell(OFF, [c.id, pl.id, ...life.bonds], {
          says: 'unknown', waits_on: 'growth',
          text: `${c.id} comes off at ${at}${life.off.by === 'until_bond' ? ` (when ${life.off.bond} is tested)` : ''}; ${pl.id} then lives only through ${list(life.bonds)}, joining it to a plant that stays, so its life rests on ${life.bonds.length === 1 ? 'that bond' : 'those bonds'} having taken, which a test of ${life.bonds.length === 1 ? 'it' : 'them'} shows (bond.join says what is known of it).`,
          figures: { container: c.id, plant: pl.id, off: life.off.phase, by: life.off.by, bonds: life.bonds },
          rests_on: [],
          moves: [],
        });
        containerCounts[OFF].unknown += 1;
      }
    }
  }

  // --- trained trees: each living member, then each bond, then what they carry
  const livingCounts = Object.fromEntries(LIVING.map((id) => [id, zero()]));
  const recordStemCounts = zero();
  const greenWood = {};
  const recordBondCounts = zero();
  const bondCounts = zero();
  const livingPaint = {};
  const paintByPhase = {};
  const stems = {};
  const bondPaint = {};
  if (members.length || bonds.length) {
    const q = lib.questions;
    const G = members.length ? grownRun(grownFile, of) : { run: null, other: null };
    const byId = new Map(members.map((x) => [x.id, x]));
    const plantsById = new Map(plants.map((p) => [p.id, p]));
    const beds = new Map([...(structure.beds ?? []).map((b) => [b.id, b]), ...containerBeds(structure, things, timber).map((b) => [b.id, b])]);
    const phaseById = new Map(phases.map((p) => [p.id, p]));
    const standing = structure.standing;
    const bonded = new Set(bonds.flatMap((b) => (Array.isArray(b.joins) ? b.joins : []).map((j) => j?.living).filter((x) => typeof x === 'string')));

    /** What a living member's plant gives the questions: taxon, name, observations, stock, how it is grown. */
    const plantOf = (mem) => {
      const plant = plantsById.get(mem.plant) ?? null;
      const taxonId = plant ? plant.taxon ?? plant.species : null;
      const t = plant ? lib.taxon(taxonId) : { missing: `It names a plant "${mem.plant}" the structure does not have.` };
      const o = plant ? lib.observations(taxonId) : { list: [], problem: null };
      const stock = plant?.stock && typeof plant.stock === 'object' ? plant.stock : {};
      const stockStanding = stock.standing ?? standing;
      return {
        absent: !!t.absent,
        plant, taxonId, name: t.missing ? String(taxonId ?? mem.plant) : t.profile.names.label,
        obs: o.list, problem: [t.missing, o.problem].filter(Boolean).join(' ') || null,
        stock: { diameterMm: isNum(stock.diameter_mm) ? stock.diameter_mm : null, ageYears: isNum(stock.age_years) ? stock.age_years : null },
        stockLen: isNum(stock.length_m) ? stock.length_m : null,
        stockFigures: [
          ...(isNum(stock.length_m) ? [ourFigure({ id: `${mem.plant}.stock.length_m`, value: stock.length_m, unit: 'm', standing: stockStanding })] : []),
        ],
        thickFigures: [
          ...(isNum(stock.diameter_mm) ? [ourFigure({ id: `${mem.plant}.stock.diameter_mm`, value: stock.diameter_mm, unit: 'mm', standing: stockStanding })] : []),
          ...(isNum(stock.age_years) ? [ourFigure({ id: `${mem.plant}.stock.age_years`, value: stock.age_years, unit: 'years', standing: stockStanding })] : []),
        ],
        grown: { rootedIn: 'ground', support: 'led_and_tied', cut: typeof plant?.cut === 'string' ? plant.cut : 'not_cut', joined: bonded.has(mem.id) ? 'joined' : 'not_joined' },
        bed: plant ? beds.get(plant.bed) : null,
      };
    };

    for (const mem of members) {
      const p = plantOf(mem);
      if (p.absent) continue; // told once, about the plant: nothing is asked of its stems
      const place = placeOf(mem, byId, p.bed, leadOf);
      const counts_ = mem.counts && isNum(mem.counts.diameter_mm) ? mem.counts : null;
      const phase = counts_ ? phaseById.get(counts_.by) ?? null : null;
      const said = []; // [check, found] for the paint

      const held = heldFound(mem, standing, runOnLine(mem, things));
      said.push([HELD, held]);

      const reach = reachFound(q, { taxonId: p.taxonId, name: p.name, place, route: routeWords(mem, byId, place), stockLen: p.stockLen, counts: counts_, phase, obs: p.obs, problem: p.problem, ours: p.stockFigures });
      said.push([LREACH, reach]);

      const bend = bendFound(q, { mem, taxonId: p.taxonId, name: p.name, stockMm: p.stock.diameterMm, obs: p.obs, problem: p.problem, standing });
      said.push([BEND, bend]);

      for (const [check, found] of said) {
        tell(check, [mem.id], found);
        livingCounts[check][found.says] += 1;
      }

      // thickness: one note, at the phase by which it must count
      const ask = (year, alongM) => q.howThick({ taxonId: p.taxonId, name: p.name, seasonsSincePlanting: year, stock: p.stock, grown: p.grown, alongM: r3(alongM) }, p.obs);
      let thick;
      if (!counts_) {
        thick = { says: 'unknown', text: 'It has no thickness to reach, so nothing says when it would count.', more: [], figures: {}, rests_on: [], moves: [{ words: 'Give it the thickness it must reach to count, and the phase by which (counts).' }] };
      } else if (!phase) {
        thick = { says: 'unknown', text: `It must reach ${mm(counts_.diameter_mm)} by "${counts_.by}", which is not a phase of the structure.`, more: [], figures: { target_mm: counts_.diameter_mm }, rests_on: [], moves: [{ words: `Add a phase "${counts_.by}", or name one the structure has.` }] };
      } else {
        const ends = [
          { where: place.missing ? 'at the near end of its run' : `at the near end of its run, ${m(place.nearM)} along the stem from its bed`, short: isNum(place.nearM) && place.nearM <= q.FOOT_M ? 'at the foot' : 'at the near end', alongM: place.nearM ?? null, missing: place.missing },
          { where: place.missing ? 'at the far end of its run' : `at the far end of its run, ${m(place.farM)} along the stem from its bed`, short: 'at the far end', alongM: place.farM ?? null, missing: place.missing },
        ];
        const target = ourFigure({ id: `${mem.id}.counts.diameter_mm`, value: counts_.diameter_mm, unit: 'mm', standing: counts_.standing ?? standing });
        const found = thickFound({ questions: q, taxonId: p.taxonId, name: p.name, observations: p.obs, problem: p.problem, stock: p.stock, grown: p.grown, phase, targetMm: counts_.diameter_mm, ends, ours: [target, ...p.thickFigures] });
        thick = { says: found.says, text: found.text, more: found.more, figures: found.figures, rests_on: found.rests_on, moves: found.moves, phase: phase.id };
        // the record outranks everything: measured at or above the target on or after the phase's day is fine
        const recorded = cal
          ? record.lines.filter((l) => l.about === mem.id && isNum(l.diameter_mm) && l.diameter_mm >= counts_.diameter_mm && l.on >= cal.dayOf(phase.year)).sort((a, b) => (a.on < b.on ? -1 : 1))[0] ?? null
          : null;
        if (recorded) {
          thick.says = 'fine';
          thick.text = `${thick.text} The record has it at ${mm(recorded.diameter_mm)} on ${recorded.on}, at or after ${cal.dayOf(phase.year)} (${phase.id}): fine, on the record's measurement.`;
          thick.rests_on = [measuredFigure(recorded), ...thick.rests_on.filter((f) => f.status !== 'guess')];
          thick.more.push(`The record's measurement (${RECORD_FILE} line ${recorded.n}, by ${recorded.by ?? 'a means not said'}) is the building's own and outranks every figure the library or a grown run gives; the library's figures are still told above, and no longer decide.`);
          thick.figures.recorded = { mm: recorded.diameter_mm, on: recorded.on, at_m: recorded.at_m ?? null };
        }
        // a grown run for this very state: a second figure, a guess, which gives the word only where no measured
        // range of stems has
        const g = grownAt(G.run, mem.id, phase.id);
        if (g) {
          // a foot figure shared by several stems says nothing of this stem's own count
          const word = grownWord(g.shared ? { ...g, foot: null } : g, counts_.diameter_mm);
          const where = [...(g.gone ? ['cut away or dead at the foot'] : []), ...(g.foot ? [`at the foot ${bandMm(g.foot)}${g.shared ? ` (${sharedWords(g.shared)}, so not this stem's own)` : ''}`] : []), ...g.bonds.map((b) => `at ${b.id} ${bandMm(b)}`)];
          const source = `${GROW_COMMAND} (drawings-in-code/pipeline/bonds.mjs), grown from this state of the folder; the simulator ${G.run.simulator ?? 'at a commit not said'}, seed ${G.run.seed ?? 'not said'}`;
          const cite = (id, b) => ({ id, value: [r1(b.low), r1(b.high)], unit: 'mm', status: 'guess', their_status: 'provisional_design_assumption', read: false, source });
          const decided = found.says === 'fine' || found.says === 'no' || !!recorded;
          if (!decided) { // what the word rests on: where a measured range decides, the run is told and rests nothing
            if (g.foot && !g.shared) thick.rests_on.push(cite(`grown.${mem.id}.${phase.id}.foot`, g.foot));
            for (const b of g.bonds) thick.rests_on.push(cite(`grown.${mem.id}.${phase.id}.${b.id}`, b));
          }
          thick.figures.grown = { foot: g.foot, bonds: g.bonds, says: word, standing: 'guess', source };
          const so = word === 'fine' ? `every low end is at or above ${mm(counts_.diameter_mm)}` : word === 'no' ? `it falls short of ${mm(counts_.diameter_mm)}` : `${mm(counts_.diameter_mm)} lies within its band`;
          thick.text += ` Grown in the simulator (a guess): ${list(where)}${decided ? `; ${recorded ? 'the record' : 'a measured range'} outranks it.` : word === 'fine' ? ', enough.' : word === 'no' ? ', short.' : ', within its band.'}`;
          thick.more.push(`As grown by the simulator for this state of the folder, by ${phase.id}: ${list(where)}. Its thickening is a provisional assumption, so this rests on a guess: ${so}${decided ? `, and ${recorded ? "the record's measurement" : 'a measured range of stems'} outranks it.` : `, so ${word === 'unknown' ? 'it gives no word either' : `the word is ${word}, resting on that guess`}.`}`, `The run: ${source}.`);
          if (!decided) thick.says = word;
        } else if (G.other) {
          thick.more.push(G.other);
        }
      }
      // how thick at the foot, every phase, for a drawing and for the thickness note (figures.thickness_by_phase)
      // in the order things rank: a measured range of stems, a grown run for this state, any other observation, nothing
      // at year 0 the stem is its stock, which the structure gives. Each with its standing, or the library figure missing.
      const footRows = Object.fromEntries(phases.map((ph) => {
        if (ph.year === 0) {
          return [ph.id, isNum(p.stock.diameterMm)
            ? { low_mm: p.stock.diameterMm, high_mm: p.stock.diameterMm, from: 'stock', status: 'given' }
            : { low_mm: null, high_mm: null, from: null, status: 'unknown', missing: `the stock's diameter (plants[${mem.plant}].stock.diameter_mm, given)` }];
        }
        const a = ask(ph.year, 0);
        const ranged = a.known && endObservation(a, 'low')?.statistic === 'range' && endObservation(a, 'high')?.statistic === 'range';
        const foot = grownAt(G.run, mem.id, ph.id)?.foot ?? null;
        if (!ranged && foot) return [ph.id, { low_mm: r1(foot.low), high_mm: r1(foot.high), from: 'grown', status: 'guess' }];
        if (a.known) {
          const st = spanFigures(a, 'mm').map((f) => f.status);
          return [ph.id, { low_mm: r1(a.value.low.value), high_mm: r1(a.value.high.value), from: 'observed', status: st.includes('guess') || !st.length ? 'guess' : st[0], low_from: a.value.low.from, high_from: a.value.high.from }];
        }
        return [ph.id, { low_mm: null, high_mm: null, from: null, status: 'unknown', missing: `a stem of ${p.taxonId} measured at the foot ${ph.year} seasons after planting (stem_diameter or stem_girth at that age), or a ring width (ring_width) covering those seasons, in Horti-code-ture/species/${p.taxonId}/observations.json${isNum(p.stock.diameterMm) ? '' : "; a ring width also needs the stock's diameter given"}` }];
      }));
      if (phases.length) thick.figures = { ...thick.figures, thickness_by_phase: footRows };
      tell(THICK, [mem.id], thick);
      livingCounts[THICK][thick.says] += 1;
      livingCounts[CARRIES].unknown += 1;

      // paint along the member's points: the most pressing of living.reach and living.bend, point by point where reach
      // turns on how far along the stem the point is (within the stock's length it is there on the day). living.held is
      // upkeep, not a judgement of the shape, and living.carries is about every stem alike: neither is painted
      const pts = Array.isArray(mem.points_m) && mem.points_m.length && mem.points_m.every(isPoint) ? mem.points_m : null;
      if (pts) {
        const cum = along(pts);
        const step = Math.round((cum.at(-1) / Math.max(1, pts.length - 1)) * 1e5) / 1e5;
        const alongAt = (i) => (isNum(place.nearM) ? place.nearM + cum[i] : null);
        const words = pts.map((_, i) => {
          const a = alongAt(i);
          const reachHere = reach.says !== 'fine' && isNum(p.stockLen) && a !== null && a <= p.stockLen ? 'fine' : reach.says;
          return worst([reachHere, bend.says]);
        });
        livingPaint[mem.id] = { step_m: step, says: words.map((w) => LETTER[w]).join('') };
        if (phase && counts_) {
          const letters = pts.map((_, i) => {
            const a = alongAt(i);
            return LETTER[a === null ? 'unknown' : thickWord([ask(phase.year, a)], counts_.diameter_mm)];
          });
          (paintByPhase[phase.id] ??= {})[mem.id] = { step_m: step, says: letters.join('') };
        }
      }

      stems[mem.id] = footRows;
    }

    for (const b of bonds) {
      const ends = (Array.isArray(b.joins) ? b.joins : []).map((j) => {
        if (!j || typeof j.living !== 'string') return { timber: true };
        const mem = byId.get(j.living);
        if (!mem) return { missing: `"${j.living}" is not a living member of the structure` };
        const p = plantOf(mem);
        if (p.absent) return { missing: `"${mem.id}" is a stem of ${mem.plant}, whose plant the library does not hold` };
        return { id: mem.id, taxonId: p.taxonId, name: p.name, obs: p.obs, problem: p.problem };
      });
      const found = joinFound(q, b, ends, standing);
      tell(JOIN, [b.id, ...ends.filter((e) => e.id).map((e) => e.id)], found);
      bondCounts[found.says] += 1;
      bondPaint[b.id] = { step_m: 0, says: LETTER[found.says] };
    }

    if (members.length) {
      const taxa = [...new Set(members.map((x) => plantOf(x)).filter((p) => p.plant && !p.absent).map((p) => p.taxonId))];
      const wood = {};
      const words = [];
      for (const id of taxa) {
        const p = plantOf(members.find((x) => plantOf(x).taxonId === id));
        const a = q.whatGreenWood({ taxonId: id, name: p.name }, p.obs);
        wood[id] = woodFigures(a);
        words.push(a.why);
        // what the building side's standing check may use, and the note on it
        const { entry, found } = greenWoodOf(q, id, p.name, p.obs);
        if (p.problem) entry.more.push(p.problem);
        greenWood[id] = entry;
        const ofKind = members.filter((x) => plantOf(x).taxonId === id).map((x) => x.id);
        tell(WOOD, ofKind, found);
        livingCounts[WOOD][found.says] += ofKind.length;
      }
      const found = {
        says: 'unknown',
        text: 'Nothing read says what a living stem or a grown join can carry; a test would.',
        more: ['Nothing read says what a living stem or a grown join can carry, so nothing here says what these do.', 'A test would: a grown join of the kind planned loaded until it gives, and a stem of it loaded in bending, each written down.', 'What the plant library knows of the green wood, none of which is a stem or a join carrying, follows.', ...words],
        figures: { green_wood: wood },
        rests_on: [],
        moves: [{ words: 'A test of a grown join and of a living stem, loaded until they give, entered in the record.' }],
        waits_on: 'engineer',
      };
      tell(CARRIES, members.filter((x) => !plantOf(x).absent).map((x) => x.id), found);
    }

    // --- the record: what was measured and seen on this building, against what it must reach and its plan
    const measures = record.lines.filter((l) => isNum(l.diameter_mm) && byId.has(l.about));
    const states = record.lines.filter((l) => typeof l.state === 'string' && bonds.some((b) => b.id === l.about));
    if (measures.length || states.length) {
      const measured = [...new Set(measures.map((l) => l.about))];
      const seen = [...new Set(states.map((l) => l.about))];
      if (!cal) {
        const found = {
          says: 'unknown',
          text: 'No planting date is given, so a day in the record cannot be set against a year.',
          more: [`The record holds ${measures.length} measurement${measures.length === 1 ? '' : 's'} and ${states.length} state${states.length === 1 ? '' : 's'} seen; a phase is a count of growing seasons after planting, and with no day of planting (planted_on) none has a date.`],
          figures: {}, rests_on: [], moves: [{ words: `Say the day it was planted: python -m bower.table planted ${shownAs} <YYYY-MM-DD>.` }], waits_on: 'site',
        };
        tell(measures.length ? RSTEMS : RBONDS, [...measured, ...seen], found);
        for (const _ of measured) recordStemCounts.unknown += 1;
        for (const _ of seen) recordBondCounts.unknown += 1;
      } else {
        for (const id of measured) {
          const mem = byId.get(id);
          const p = plantOf(mem);
          const place = placeOf(mem, byId, p.bed, leadOf);
          const counts_ = mem.counts && isNum(mem.counts.diameter_mm) ? mem.counts : null;
          const run = G.run?.members?.find((x) => x.id === id);
          const found = recordStemFound({
            lines: measures.filter((l) => l.about === id), counts: counts_, phase: counts_ ? phaseById.get(counts_.by) ?? null : null, cal, today: day,
            nearM: place.nearM ?? null, footM: q.FOOT_M,
            grownFoot: run ? (season) => { const b = run.byYear?.find((y) => y.year === season)?.foot; return b && isNum(b.low) && isNum(b.high) ? { low: b.low, high: b.high } : null; } : null,
            observed: (season, alongM) => q.howThick({ taxonId: p.taxonId, name: p.name, seasonsSincePlanting: season, stock: p.stock, grown: p.grown, alongM: r3(alongM) }, p.obs),
          });
          if (record.problem) found.more.push(record.problem);
          tell(RSTEMS, [id], found);
          recordStemCounts[found.says] += 1;
        }
        for (const id of seen) {
          const b = bonds.find((x) => x.id === id);
          const found = recordBondFound({ lines: states.filter((l) => l.about === id), plan: b.plan, phaseYear: (pid) => phaseById.get(pid)?.year, cal, today: day, clock: !today, dayFrom });
          if (record.problem) found.more.push(record.problem);
          tell(RBONDS, [id], found);
          recordBondCounts[found.says] += 1;
        }
      }
    }
  }

  const order = Object.fromEntries(PRESSING.map((w, i) => [w, i]));
  const byAbout = (a, b) => {
    for (let i = 0; i < Math.min(a.length, b.length); i++) if (a[i] !== b[i]) return a[i] < b[i] ? -1 : 1;
    return a.length - b.length;
  };
  // --- what a grown run hides, and the shade of its leaves: from the latest grown run for this very state
  const hideCounts = zero();
  const shadeCounts = zero();
  const gcanopyCounts = zero();
  const canopyEstimate = new Map(); // place -> its canopy by the library's pace, by phase (plants.canopy)
  {
    const eyes = hidesEyes(structure);
    const blocksHere = (Array.isArray(structure.blocks) ? structure.blocks : []).filter((b) => b && typeof b.id === 'string');
    const placesHere = (Array.isArray(structure.places) ? structure.places : []).filter((x) => x && typeof x.id === 'string');
    const phasesHere = phases.filter((ph) => ph.year > 0);
    const wantHides = blocksHere.length && eyes.length && phasesHere.length;
    const wantShade = placesHere.length && phasesHere.length;
    if (wantHides || wantShade) {
      const H = grownRun(grownFile, of);
      // the table's own grow move (python -m bower.table grow), so the offer is one the table can take
      const command = `python -m bower.table grow ${shownAs}`;
      const notYet = (why, short = null) => {
        const found = { says: 'unknown', ...(short ? { short } : {}), text: `${why} Grow it: ${command}.`, figures: {}, rests_on: [], moves: [{ do: 'grow', command, words: `Grow it (a heavy job of some minutes; nothing in the design changes): ${command}.` }] };
        if (wantHides) { tell(HIDES, blocksHere.map((b) => b.id), found); hideCounts.unknown += 1; }
        if (wantShade) { tell(SHADE, placesHere.map((x) => x.id), found); shadeCounts.unknown += 1; }
      };
      if (!H.run) H.other ? notYet(`The folder has changed since it was last grown, so that run's figures are stale and none is given. ${H.other}`, 'the grown run is of an earlier design') : notYet('No grown run for this folder, so nothing says what the grown planting hides or shades.');
      else if (!H.run.hides) notYet('The grown run for this folder was made before what a run hides was kept.', 'the grown run predates what is hidden');
      else {
        const h = H.run.hides;
        let when = 'on a day not said';
        try { when = `on ${statSync(H.file).mtime.toISOString().slice(0, 10)}`; } catch {}
        const from = `From one grown run of this very state of the folder (${GROW_COMMAND}, the run as modelled, seed ${h.seed ?? H.run.seed ?? 'not said'}, grown ${when}; the simulator ${H.run.simulator ?? 'at a commit not said'}): a scenario on provisional assumptions, not what the plants will do.`;
        const leafRule = `each leaf a disc of the silhouette its length gives, ${h.leafProjection?.value ?? 'a share'} of it in the way (light/model.ts leafProjection, a provisional assumption, so a guess)`;
        const pctOf = (x) => (x === null || x === undefined ? 'not read' : `${Math.round(100 * x)}%`);
        const rests = h.leafProjection ? [{ id: 'light.model.leafProjection', value: h.leafProjection.value, unit: 'share', status: STANDING[h.leafProjection.status] ?? 'guess', their_status: h.leafProjection.status, read: false }] : [];
        for (const row of h.rows ?? []) {
          const ys = phasesHere.filter((ph) => row.hidden_share_by_year[ph.id] !== undefined);
          const words = ys.map((ph) => { const w = row.hidden_with_leaves_by_year[ph.id] ?? {}; return `by ${ph.id} about ${pctOf(w.midsummer)} hidden in June and ${pctOf(w.midwinter)} in January with the leaves, at least ${pctOf(row.hidden_share_by_year[ph.id])} by timber and stems alone`; });
          const found = {
            says: 'fine',
            measure: true,
            text: `${row.block} seen from ${row.from}: ${words.join('; ')}. With leaves it is a guess (${leafRule}); stems and timber alone are a floor (every stem as thin as a growing tip, the run giving thickness only at its end). ${h.leaves_in_run ? '' : 'The run holds no leaves, so only the floor is known. '}${from}`,
            figures: { from: row.from, block: row.block, hidden_share_by_year: row.hidden_share_by_year, hidden_with_leaves_by_year: row.hidden_with_leaves_by_year, hidden_by_timber_by_year: row.hidden_by_timber_by_year, floor: 'hidden_share_by_year', guess: 'hidden_with_leaves_by_year', samples: row.samples, sample_m: h.sample_m },
            rests_on: rests,
            moves: [],
          };
          tell(HIDES, [row.block, row.from], found);
          hideCounts.fine += 1;
        }
        // two figures by the same rays from the place's middle towards the sun: what the timber, the wires and the
        // neighbours shade alone, and what they shade with the grown stems and leaves added. The second counts all the
        // first counts and more, so it is never the less: where a run says otherwise its figures are not trusted.
        // sun.place counts the same timber another way (the library's sky map, in patches), so its figure can differ.
        const rays = h.afternoon_sun ?? null;
        const raysSaid = rays ? `${rays.rays} rays from the place's middle at sitting height towards the sun, one each ${rays.step_min} minutes of the afternoon` : "rays from the place's middle at sitting height towards the sun, one each 20 minutes of the afternoon (the run says no more)";
        for (const row of h.shade ?? []) {
          const withL = row.afternoon_shaded_share_with_leaves_by_year;
          const alone = row.afternoon_shaded_share_without_leaves_by_year;
          const ys = phasesHere.filter((ph) => withL[ph.id] !== undefined);
          const less = ys.filter((ph) => isNum(withL[ph.id]) && isNum(alone[ph.id]) && withL[ph.id] < alone[ph.id] - 0.0005);
          const figures = { place: row.place, afternoon_shaded_share_with_leaves_by_year: withL, afternoon_shaded_share_without_leaves_by_year: alone, without_leaves_is: 'the timber, the wires and the neighbours alone', with_leaves_is: 'the timber, the wires and the neighbours with the grown stems and leaves', counted_by: rays ? { rays: rays.rays, step_min: rays.step_min } : { rays: null, step_min: 20 } };
          const found = less.length
            ? { says: 'unknown', short: 'the grown shade figures disagree', text: `${row.place}: the grown run gives less shade with its stems and leaves added than without them (${less.map((ph) => `by ${ph.id} ${pctOf(withL[ph.id])} against ${pctOf(alone[ph.id])}`).join('; ')}), and the first counts everything the second does, so neither figure is given as a reading. Grow it again: ${command}; if the new run says the same, the growth step is at fault, not the design.`, figures, rests_on: rests, moves: [{ do: 'grow', command, words: `Grow it (a heavy job of some minutes; nothing in the design changes): ${command}.` }] }
            : {
              says: 'fine',
              measure: true,
              text: `${row.place}: of a midsummer afternoon (noon to six by the sun), ${ys.map((ph) => `by ${ph.id} ${pctOf(withL[ph.id])} shaded with the grown stems and leaves, ${pctOf(alone[ph.id])} by the timber, the wires and the neighbours alone`).join('; ')}. With leaves it is a guess (${leafRule}); both counted by the same ${raysSaid}, with the timber there that year, so the first is never the less. sun.place counts the same timber from the library's sky map, in patches of sky, so its figure for the timber alone can differ from this one by the counting. ${from}`,
              figures,
              rests_on: rests,
              moves: [],
            };
          tell(SHADE, [row.place], found);
          shadeCounts[found.says] += 1;
        }
        // the canopy over each place from the same run: timber, and the grown stems and leaves, straight over it
        for (const row of h.canopy ?? []) {
          const ys = phasesHere.filter((ph) => row.by_year[ph.id] !== undefined);
          const pc = (x) => (isNum(x) ? `${Math.round(100 * x)}%` : 'not read');
          tell(GCANOPY, [row.place], {
            says: 'fine',
            measure: true,
            text: `${row.place}: looking straight up from its sitting height, ${ys.map((ph) => `by ${ph.id} timber or grown leaf is over ${pc(row.by_year[ph.id].any_share)} of it (the timber alone ${pc(row.by_year[ph.id].timber_share)}, the grown stems and leaves ${pc(row.by_year[ph.id].leaf_share)})`).join('; ')}. Each leaf is ${leafRule}, laid flat; wires are not counted. Read at ${row.points} points ${row.grid_m} m apart over the place. ${from}`,
            figures: { place: row.place, points: row.points, grid_m: row.grid_m, by_phase: Object.fromEntries(ys.map((ph) => [ph.id, row.by_year[ph.id]])) },
            figures_said: { timber_share: { words: 'share of the place with timber straight over it', unit: 'share' }, leaf_share: { words: 'share of the place with grown stems or leaves straight over it', unit: 'share' }, any_share: { words: 'share of the place with timber or grown leaf straight over it', unit: 'share' } },
            rests_on: rests,
            moves: [],
          });
          gcanopyCounts.fine += 1;
        }
        if (wantShade && !(h.shade ?? []).length) notYet('The grown run has no afternoon shade: the site gave no latitude when it was grown.', "grown without the site's latitude");
      }
    }
  }

  // --- the canopy over each place, by the library's pace: the share of the place's rectangle with timber or leaf
  // straight over it, from its sitting height (pipeline/cover.mjs canopyOf). The leaf is each plant's covered stretch
  // (the cover rows above) as a band either side of its support, as broad as the cover note's breadth, tapering from the
  // base to the tip; low and high are the library's two side-shoot breadths. Wires are read but not counted.
  const canopyCounts = zero();
  const canopyPlaces = (Array.isArray(structure.places) ? structure.places : []).filter((x) => x && typeof x.id === 'string' && isPoint2(x.at) && Array.isArray(x.size) && x.size.length >= 2 && x.size.every((v) => isNum(v) && v > 0));
  const canopyPhases = phases.filter((ph) => ph.year > 0);
  if (canopyPlaces.length && canopyPhases.length) {
    const ground = isNum(structure.site?.ground?.level_m) ? structure.site.ground.level_m : 0;
    const segsOf = (pts, r) => (Array.isArray(pts) ? pts.slice(1).map((b, i) => [pts[i], b, r]) : []);
    const timberIn = (year) => (timber.members ?? []).filter((l) => isNum(l.width_m) && isNum(l.depth_m) && lineThere(structure, l.id, year)).flatMap((l) => segsOf(l.points_m, (l.width_m + l.depth_m) / Math.PI));
    const wires = (structure.cables ?? []).filter((c) => isNum(c.diameter_mm)).flatMap((c) => segsOf(c.points_m, c.diameter_mm / 2000));
    // a plant's leaf by a phase at one end: its covered stretch, cut into pieces of 0.05 m, each as broad as the breadth
    // at that distance along its route (base at the start, tip at the end it has reached); `inThings` holds the supports
    // (a copy with a new span, for the moves under a want)
    const leafOf = (rec, ph, end, inThings = things) => {
      const supportPts = (id) => inThings.get(id)?.points ?? null;
      const bp = rec.figures.by_phase?.[ph.id];
      const reach = bp?.[`${end}_m`];
      const br = bp?.breadth_m?.[end];
      if (!isNum(reach) || !br || !isNum(br.base) || !isNum(br.tip)) return null;
      const out = [];
      let at = 0;
      for (const x of rec.figures.route) {
        const len = Math.abs(x.to_m - x.from_m);
        const got = Math.min(len, Math.max(0, reach - at));
        if (x.on && got > 0 && supportPts(x.on)) {
          const pts = supportPts(x.on);
          const dir = x.to_m >= x.from_m ? 1 : -1;
          const k = Math.max(1, Math.round(got / 0.05));
          for (let j = 0; j < k; j++) {
            const [d0, d1] = [x.from_m + (dir * got * j) / k, x.from_m + (dir * got * (j + 1)) / k];
            const f = reach > 0 ? (at + (got * (j + 0.5)) / k) / reach : 0;
            const [p0, p1] = [pointAlong(pts, Math.max(0, d0)), pointAlong(pts, Math.max(0, d1))];
            if (p0 && p1) out.push([p0, p1, br.base + (br.tip - br.base) * f]);
          }
        }
        at += len;
      }
      return out;
    };
    const recs = coverRecs.filter((r) => Array.isArray(r.figures?.route));
    const broadNames = [...new Set(recs.flatMap((r) => (r.figures.breadth?.rests_on ?? []).map((id) => id.replace(/^.*?\.model\./, ''))))];
    const leavesOnly = [...new Set(recs.filter((r) => r.figures.breadth?.from === 'leaves').map((r) => r.plant.split(' ')[0]))];
    const sitOf = (pl) => (isNum(pl.sit_m) ? pl.sit_m : SITTING_M.value);
    /** The share of a place with timber or leaf straight over it by a phase, from cover rows on the supports given: { low, high }. */
    const canopyAt = (pl, ph, rows, inThings = things) => {
      const leaf = { low: [], high: [] };
      for (const r of rows) if (Array.isArray(r.figures?.route)) for (const [band, end] of [['low', 'slow'], ['high', 'fast']]) { const segs = leafOf(r, ph, end, inThings); if (segs) leaf[band].push(...segs); }
      const c = canopyOf(pl, ground + sitOf(pl), { timber: timberIn(ph.year), low: leaf.low, high: leaf.high });
      return { low: c.any(['timber', 'low']), high: c.any(['timber', 'high']) };
    };
    const canopyWants = lib ? (Array.isArray(structure.wants) ? structure.wants : []).filter((w) => w?.what === 'canopy' && typeof w.of === 'string' && isNum(w.least) && !isNum(w.most) && canopyPhases.some((p) => p.id === w.by)) : [];
    /**
     * Under a want of canopy the library's pace does not meet at its slow end: the moves that would raise it, each made on a
     * copy held in memory and measured by this very reading (canopyAt) for that place and year, best first, OFFERS_A_WANT
     * at most: (a) a new span between two timbers, crossing over the place where it is barest and touching a wire a plant
     * climbs, with that plant (or another of its kind from its bed) led onto it, as one change; (b) a plant led onto a span
     * over the place that no plant is given; (c) a stop taken off, or moved on, where a route ends short. Each kept only where
     * the table's own command makes it and plants' own checks (hold, reach, lead, the handover a growth run does not show)
     * say no new no; each says whether a growth run will show it.
     */
    const canopyCure = (pl, w, byPhase) => {
      const ph = canopyPhases.find((p) => p.id === w.by);
      const before = byPhase[ph.id].any_share;
      const least = w.least;
      const pts = (x) => Math.round(100 * x);
      const bandP = (b) => (pts(b.low) === pts(b.high) ? `${pts(b.low)}%` : `${pts(b.low)}% to ${pts(b.high)}%`);
      if (before.low >= least - 0.0005) return null;
      const work = { tried: 0, by: {}, capped: false, spans_found: 0 };
      const found = [];
      // a new id for each trial, held so two trials never share one (the answer numbers them again: renameNewIds)
      const newId = (stem) => { const id = freeId(stem); taken.add(id); return id; };
      const cableSizes1 = (structure.cables ?? []).map((c) => c.diameter_mm).filter(isNum);
      const slack = slackNow?.value;
      const crowdKey = (c) => `${c.cable}|${c.at_risk.join(',')}`;
      /** One move tried on a copy: every changed plant held to plants.reach (a stop fitted where its stems need one), its supports held to plants.hold, its chain read as the simulator joins it; measured by canopyAt. */
      const trial = (kind, changed, { inThings = things, inStructure = structure, commands, lead, plant, span = null, onto = null }) => {
        if (work.tried >= CANOPY_TRIES_A_WANT) { work.capped = true; return; }
        work.tried += 1;
        work.by[kind] = (work.by[kind] ?? 0) + 1;
        const fitted = new Map();
        for (const [id, p] of changed) {
          const f = fitStop(p, inThings, true);
          if (!f) return;
          const t = lib.taxon(p.taxon ?? p.species);
          if (climbsOf(f.p).some((sid) => !inThings.get(sid)?.points || holdOne(lib, t, inThings.get(sid), cableSizes1).says === 'no')) return;
          if (onto && climbsOf(f.p).includes(onto) && holdOne(lib, t, inThings.get(onto), cableSizes1).says !== 'fine') return;
          fitted.set(id, f);
        }
        const stops = [...fitted.values()].filter((f) => f.stop);
        let cmds = commands;
        if (stops.length) cmds = cmds.map((c) => { const f = stops.find((x) => c.includes(` ${x.p.id} `) && /bower\.table plant /.test(c)); return f ? `${c.replace(/ --stop=\S+/, '')} --stop=${f.stop}` : c; });
        const now = new Map([...fitted].map(([id, f]) => [id, f.p]));
        // the handover a growth run will not show: any step of a changed plant's chain the simulator does not join
        const unled = [...now.values()].flatMap((p) => chainGaps(inStructure, timber, p, slackNow).filter((g) => g.not_led).map((g) => ({ plant: p.id, ...g })));
        if (onto && unled.some((g) => g.onto === onto)) return; // the span was to touch: if the simulator does not join it, it is no cure
        const rows = recsWith(now, allBeds, inThings);
        const after = canopyAt(pl, ph, rows, inThings);
        if (!(after.low > before.low + 0.0005 || after.high > before.high + 0.0005) || after.low < before.low - 0.0005 || after.high < before.high - 0.0005) return;
        const open = leftOpen(rows, now);
        const byId = new Map([...plantById, ...now]);
        open.crowded = crowdedCables(rows, byId, lib, inStructure).filter((c) => !crowdedNow.has(crowdKey(c)));
        found.push({ kind, after, open, lead, commands: cmds, plant, span, stops: stops.map((f) => ({ plant: f.p.id, on: f.on, at_m: f.stop })), unled, changed: now, inThings, inStructure });
      };

      // (c) a stop taken off, or moved further along, where a route ends short
      for (const p of plants.filter((x) => isNum(x.stop_m) && !trained.has(x.id))) {
        const { stop_m: _, ...q } = p;
        const f = fitStop(q, things, true);
        if (!f || (f.stop !== undefined && Math.abs(f.stop - p.stop_m) < 0.005)) continue;
        const cmd = `python -m bower.table plant ${shownAs} ${p.id} ${p.taxon ?? p.species} ${p.bed} ${climbsOf(p).join(',')} --stop=${f.stop ?? '-'}${keptFlags(p)}`;
        const last = climbsOf(p).at(-1);
        trial('stop', new Map([[p.id, f.p]]), { commands: [cmd], plant: p.id, lead: f.stop === undefined ? `Take ${p.id}'s stop off ${last}, so it climbs to the end` : `Move ${p.id}'s stop on ${last} further along, to ${f.stop} m measured from its start, as far as every stem of it gets by the library's shortest (${STOP_NOT_GROWN})` });
      }

      // where the place lies in plan, and how far a straight run crosses it there
      const turn = ((isNum(pl.turned) ? pl.turned : 0) * Math.PI) / 180;
      const [cs, sn] = [Math.cos(turn), Math.sin(turn)];
      const localOf = (place, p) => { const t2 = ((isNum(place.turned) ? place.turned : 0) * Math.PI) / 180; const [c2, s2] = [Math.cos(t2), Math.sin(t2)]; const x = p[0] - place.at[0]; const y = p[1] - place.at[1]; return [c2 * x + s2 * y, -s2 * x + c2 * y]; };
      const crossing = (place, a, b) => {
        // the part of segment ab over the place's rectangle in plan, as [t0, t1] along it (Liang-Barsky), or null
        const [au, av] = localOf(place, a);
        const [bu, bv] = localOf(place, b);
        let [t0, t1] = [0, 1];
        for (const [p, q] of [[-(bu - au), au + place.size[0] / 2], [bu - au, place.size[0] / 2 - au], [-(bv - av), av + place.size[1] / 2], [bv - av, place.size[1] / 2 - av]]) {
          if (Math.abs(p) < 1e-12) { if (q < 0) return null; continue; }
          const r = q / p;
          if (p < 0) t0 = Math.max(t0, r); else t1 = Math.min(t1, r);
          if (t0 > t1) return null;
        }
        return [t0, t1];
      };
      const planLen = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);
      const placesHigh = canopyPlaces.filter((x) => isNum(x.headroom_m));
      const clearOver = (a, b, r) => placesHigh.every((x) => { const c = crossing(x, a, b); if (!c) return true; const z = Math.min(a[2] + (b[2] - a[2]) * c[0], a[2] + (b[2] - a[2]) * c[1]); return z - r >= ground + x.headroom_m - 1e-9; });

      // (b) a plant led onto a span over the place that no plant is given
      const givenAny = new Set(plants.flatMap((p) => climbsOf(p)));
      const kinds = plantedKinds();
      for (const cable of (structure.cables ?? []).filter((c) => !givenAny.has(c.id) && things.get(c.id)?.points?.length >= 2)) {
        const s = things.get(cable.id);
        if (!s.points.slice(1).some((b, i) => { const c = crossing(pl, s.points[i], b); return c && c[1] > c[0]; })) continue;
        const L = along(s.points).at(-1);
        const spans = (onRoutes.get(cable.id) ?? []).slice();
        for (const p of plants.filter((x) => !trained.has(x.id))) {
          const t = lib.taxon(p.taxon ?? p.species);
          if (t.absent || t.missing || !t.model || holdsOf(t, s).says !== 'fine') continue;
          const x = waysOnto(s, t, allBeds.get(p.bed)).slice(0, WAY_TRIES).find((y) => !tryWay(p, y.way, t, allBeds, cable, L, spans, true).fail);
          if (x) trial('onto', new Map([[p.id, replanted(p, x.way)]]), { commands: [`python -m bower.table plant ${shownAs} ${p.id} ${p.taxon ?? p.species} ${p.bed} ${x.way.join(',')}${keptFlags(p)}`], plant: p.id, lead: `Lead ${p.id} onto ${cable.id}, which no plant is given, to climb ${x.way.join(' then ')}` });
        }
        for (const t of kinds) for (const bed of allBeds.values()) {
          if (holdsOf(t, s).says !== 'fine') continue;
          const id = newId('n');
          const plant = { id, taxon: t.id, bed: bed.id, climbs: [] };
          const x = waysOnto(s, t, bed).slice(0, WAY_TRIES).find((y) => !tryWay(plant, y.way, t, allBeds, cable, L, spans, true).fail);
          if (x) trial('onto', new Map([[id, { ...plant, climbs: x.way }]]), { commands: [`python -m bower.table plant ${shownAs} ${id} ${t.id} ${bed.id} ${x.way.join(',')}`], plant: id, lead: `${capital(kindName(t))} in ${bed.id}, to climb ${x.way.join(' then ')} onto ${cable.id}, which no plant is given` });
        }
      }

      // (a) a new span between two timbers, over the place where it is barest, touching a wire a plant climbs
      const lineList = (timber.members ?? []).filter((l) => Array.isArray(l.points_m) && l.points_m.length >= 2 && l.points_m.every(isPoint) && isNum(l.width_m) && isNum(l.depth_m) && lineThere(structure, l.id, ph.year));
      const climbed = [...onRoutes.entries()].filter(([id, xs]) => (structure.cables ?? []).some((c) => c.id === id) && xs.some(([a, b]) => b - a > Math.max(step, 0.01)) && things.get(id)?.points?.length >= 2);
      const zFloor = ground + Math.max(sitOf(pl), isNum(pl.headroom_m) ? pl.headroom_m : 0);
      const baseLeaf = [];
      for (const r of recs) { const segs = leafOf(r, ph, 'slow'); if (segs) baseLeaf.push(...segs); }
      const base = canopyOf(pl, ground + sitOf(pl), { base: [...timberIn(ph.year), ...baseLeaf] });
      const candidates = [];
      // every straight run between two timbers, each end at a station 0.05 m apart on the part of its timber above the
      // place's headroom, that crosses over the place; then, for each wire a plant climbs that it passes near, the far end
      // moved by centimetres until the two touch as the simulator joins them
      const wiresClimbed = isNum(slack) ? climbed.map(([xid]) => { const X = (structure.cables ?? []).find((c) => c.id === xid); const xs = things.get(xid).points; return { id: xid, X, xs, cum: along(xs), r: X.diameter_mm / 2000 }; }) : [];
      const highStations = (l) => { const cum = along(l.points_m); const out = []; for (let k = 1; k * 0.05 <= cum.at(-1) - 0.05 + 1e-9; k++) { const at = Math.round(k * 5) / 100; const p = pointAlong(l.points_m, at); if (p && p[2] >= zFloor) out.push({ at, p }); } return out; };
      const stationsOf = new Map(lineList.map((l) => [l.id, highStations(l)]));
      const gapTo = (P, Q, x) => { let g = Infinity; let at = 0; for (let k = 1; k < x.xs.length; k++) { const n = closestOf(P, Q, x.xs[k - 1], x.xs[k]); if (n.d < g) { g = n.d; at = x.cum[k - 1] + n.t * (x.cum[k] - x.cum[k - 1]); } } return { g, at }; };
      const crossesEnough = (P, Q) => { const c = crossing(pl, P, Q); return c && (c[1] - c[0]) * planLen(P, Q) >= CANOPY_SPAN_CROSSES_M ? c : null; };
      for (let ia = 0; ia < lineList.length; ia++) for (let ib = ia + 1; ib < lineList.length; ib++) {
        const [A, B] = [lineList[ia], lineList[ib]];
        for (const a of stationsOf.get(A.id)) for (const b of stationsOf.get(B.id)) {
          if (dist(a.p, b.p) < 0.5 || !crossesEnough(a.p, b.p)) continue;
          for (const x of wiresClimbed) {
            const rN = x.r;
            const within = x.r + rN + slack;
            if (gapTo(a.p, b.p, x).g > within + 0.06) continue;
            // the far end moved along B, a centimetre at a time, to where the run comes nearest the wire
            let bestB = null;
            for (let k = -6; k <= 6; k++) {
              const at = Math.round((b.at + k / 100) * 100) / 100;
              const Q = pointAlong(B.points_m, at);
              if (!Q || Q[2] < zFloor) continue;
              const near = gapTo(a.p, Q, x);
              if (!bestB || near.g < bestB.g) bestB = { atB: at, Q, g: near.g, onX: near.at };
            }
            if (!bestB || bestB.g > within - 0.004) continue;
            const [P, Q] = [a.p, bestB.Q];
            const c = crossesEnough(P, Q);
            if (!c || dist(P, Q) < 0.5 || !clearOver(P, Q, rN)) continue;
            // clear of every other timber by its half section, so it runs through none
            if (lineList.some((l) => l.id !== A.id && l.id !== B.id && l.points_m.slice(1).some((q, k) => segGap(P, Q, l.points_m[k], q) < Math.max(l.width_m, l.depth_m) / 2 + rN + 0.01))) continue;
            // the bare stretch it crosses: its centre line over the place, where nothing is over it now at the slow end
            let bare = 0;
            const n = Math.max(1, Math.ceil(((c[1] - c[0]) * planLen(P, Q)) / CANOPY_GRID_M));
            for (let k = 0; k < n; k++) { const tt = c[0] + ((c[1] - c[0]) * (k + 0.5)) / n; const q = P.map((v, kk) => v + (Q[kk] - v) * tt); if (q[2] >= ground + sitOf(pl) && !base.over(['base'], q)) bare += ((c[1] - c[0]) * planLen(P, Q)) / n; }
            if (bare < CANOPY_SPAN_CROSSES_M) continue;
            candidates.push({ A: A.id, atA: a.at, B: B.id, atB: bestB.atB, P, Q, X: x.id, W: bestB.onX, bare, diameter: x.X.diameter_mm, fixing: x.X.fixing ?? null, surface: x.X.surface ?? null });
          }
        }
      }
      work.spans_found = candidates.length;
      // the barest first for each wire it would touch, CANOPY_SPANS_A_WIRE of each, one of each pair of ends alike (both
      // within 0.3 m of a span already kept)
      const picked = [];
      for (const c of candidates.sort((a, b) => b.bare - a.bare)) {
        if (picked.length >= CANOPY_SPANS_TRIED) break;
        if (picked.filter((o) => o.X === c.X).length >= CANOPY_SPANS_A_WIRE) continue;
        if (picked.some((o) => (dist(o.P, c.P) < 0.3 && dist(o.Q, c.Q) < 0.3) || (dist(o.P, c.Q) < 0.3 && dist(o.Q, c.P) < 0.3))) continue;
        picked.push(c);
      }
      for (const c of picked) {
        const sid = newId('S');
        const L = dist(c.P, c.Q);
        const k = Math.max(1, Math.ceil((L / (step || 0.1)) * (1 - 1e-6)));
        const cable = { id: sid, kind: 'span', ends: [{ line: c.A, at_m: c.atA }, { line: c.B, at_m: c.atB }], diameter_mm: c.diameter, ...(c.surface ? { surface: c.surface } : {}), points_m: Array.from({ length: k + 1 }, (_, j) => c.P.map((v, kk) => Math.round((v + ((c.Q[kk] - v) * j) / k) * 1e4) / 1e4)), length_m: r3(L) };
        const inStructure = { ...structure, cables: [...(structure.cables ?? []), cable] };
        const inThings = new Map([...things, [sid, cableThing(cable, lib, structure)]]);
        const spanCmd = `python -m bower.table span ${shownAs} ${sid} ${c.A}@${c.atA} ${c.B}@${c.atB} --diameter=${c.diameter}${c.fixing ? ` --fixing=${c.fixing}` : ''}`;
        const span = { id: sid, from: { line: c.A, at_m: c.atA }, to: { line: c.B, at_m: c.atB }, touches: c.X, at_m: r3(c.W), length_m: r3(L), bare_m: r3(c.bare) };
        const spanWords = `a new span, ${sid}, from ${c.A} ${c.atA} m along it to ${c.B} ${c.atB} m along it (${L.toFixed(2)} m), over ${pl.id} where it is barest (${c.bare.toFixed(2)} m of it crossing what has nothing over it now), touching ${c.X} ${c.W.toFixed(2)} m along it from its start`;
        for (const pid of [...new Set((onRoutes.get(c.X) ?? []).filter(([a, b]) => c.W >= a - 0.05 && c.W <= b + 0.05).map((x) => x[2]))]) {
          const p = plantById.get(pid);
          if (!p || trained.has(pid)) continue;
          const cl = climbsOf(p);
          const upTo = cl.slice(0, cl.indexOf(c.X) + 1);
          if (!upTo.length) continue;
          const t = lib.taxon(p.taxon ?? p.species);
          if (t.absent || t.missing || !t.model) continue;
          const { stop_m: _s, ...bare } = p;
          trial('span', new Map([[pid, { ...bare, climbs: [...upTo, sid] }]]), { inThings, inStructure, onto: sid, span, plant: pid, commands: [spanCmd, `python -m bower.table plant ${shownAs} ${pid} ${p.taxon ?? p.species} ${p.bed} ${[...upTo, sid].join(',')}${keptFlags(p)}`], lead: `String ${spanWords}, and lead ${pid} on from ${c.X} onto it${cl.length > upTo.length ? ` in place of ${list(cl.slice(upTo.length))}` : ''}` });
          const nid = newId('n');
          trial('span', new Map([[nid, { id: nid, taxon: t.id, bed: p.bed, climbs: [...upTo, sid] }]]), { inThings, inStructure, onto: sid, span, plant: nid, commands: [spanCmd, `python -m bower.table plant ${shownAs} ${nid} ${t.id} ${p.bed} ${[...upTo, sid].join(',')}`], lead: `String ${spanWords}, and plant another ${t.profile.names.label} in ${p.bed} to climb ${[...upTo, sid].join(' then ')}` });
        }
      }

      // best first: breaking no want of cover before what does; then the slow end, then the fast; one offer a span
      const seenSpan = new Set();
      const seenCmd = new Set();
      const best = found
        .sort((a, b) => (a.open.broken.length ? 1 : 0) - (b.open.broken.length ? 1 : 0) || b.after.low - a.after.low || b.after.high - a.after.high)
        .filter((f) => { const key = f.commands.join('|'); if (seenCmd.has(key) || (f.span && seenSpan.has(f.span.id + f.span.from.line + f.span.from.at_m + f.span.to.line + f.span.to.at_m))) return false; seenCmd.add(key); if (f.span) seenSpan.add(f.span.id + f.span.from.line + f.span.from.at_m + f.span.to.line + f.span.to.at_m); return true; })
        .slice(0, OFFERS_A_WANT);
      const phaseSaid = `year ${ph.year}`;
      const meetWords = (a) => (a.low >= least - 0.0005 ? `meeting ${w.id}'s ${pts(least)}% at both ends` : a.high >= least - 0.0005 ? `meeting ${w.id}'s ${pts(least)}% at the fast end only` : `still short of ${w.id}'s ${pts(least)}%`);
      const moves = best.map((f) => {
        const p = f.changed.get(f.plant);
        const shown = !f.unled.length;
        const showWords = f.kind === 'stop'
          ? 'A growth run takes no stop, so it shows the stem going on in any case.'
          : shown
            ? `A growth run will show it: every step of ${f.plant}'s way${f.span ? `, ${f.span.touches} to ${f.span.id} among them,` : ''} is one the simulator joins (they touch).`
            : `A growth run will not show ${f.plant} there: the simulator does not join ${list(f.unled.map((g) => `${g.after} to ${g.onto} (${Math.round(g.gap_m * 1000)} mm apart, it joins within ${Math.round(g.joins_within_m * 1000)} mm)`))}, so the run leads it no further than ${f.unled[0].after}; a gardener ties across.`;
        const leaves = [...openWords(f.open).map((x) => `${capital(x)}.`), ...f.open.broken.map((x) => `${x.id} would no longer be met as it is now.`)];
        const routeM = routeFor(p, climbsOf(p), allBeds, f.inThings, step).total_m;
        const stemSays = byStem(lib.taxon(p.taxon ?? p.species).model?.params?.['architecture.maxStemLengthM'] ?? null, routeM);
        const stemWords = stemSays === 'fine' ? 'within the shortest its stems are given' : stemSays === 'unknown' ? 'longer than the shortest its stems are given and within the longest, so plants.reach will ask whether every stem gets there' : 'longer than its stems are given';
        const checked = `Tried on a copy with the library's figures: ${f.kind === 'stop' ? '' : `${p.id} holds on to each support it climbs by itself; `}its route of ${m(routeM)} is ${stemWords}${f.stops.length && f.kind !== 'stop' ? `, with ${list(f.stops.map((x) => `${x.plant}'s stop at ${x.at_m} m along ${x.on} measured from its start`))} (${STOP_NOT_GROWN})` : ''}.`;
        const spanSaid = f.span ? ` ${f.span.id} is kept ${placesHigh.length ? `above the headroom stated over ${list(placesHigh.map((x) => x.id))} and ` : ''}clear of the other timbers; the maker's checks (its holes and fixings) see it only once it is tried or taken.` : '';
        return {
          do: f.span ? 'span' : 'plant',
          command: f.commands[0],
          ...(f.commands.length > 1 ? { commands: f.commands } : {}),
          place: pl.id,
          plant: f.plant,
          ...(f.span ? { span: f.span } : {}),
          shown_by_growth_run: f.kind === 'stop' ? null : shown,
          words: `${f.lead}: timber or leaf over ${pl.id} by ${phaseSaid} ${bandP(before)} becomes ${bandP(f.after)}, ${meetWords(f.after)}. ${checked} ${showWords}${spanSaid}${leaves.length ? ` ${leaves.join(' ')}` : ''}`,
          would: { against: w.id, before: { low: before.low, high: before.high }, after: { low: f.after.low, high: f.after.high }, unit: 'share', ...(leaves.length ? { leaves } : {}), ...(f.open.broken.length ? { breaks: f.open.broken.map((x) => ({ want: x.id, cover_m_before: coverOn(coverRecs, x.of, x.by), cover_m_after: coverOn(recsWith(f.changed, allBeds, f.inThings), x.of, x.by) })) } : {}) },
        };
      });
      // the most these give, taken together where they touch no plant twice, set against what is wanted
      let together = null;
      if (best.length > 1 && best.every((f, i) => best.every((g, j) => i === j || ![...f.changed.keys()].some((id) => g.changed.has(id))))) {
        // each new span under its own id, as the answer will number them
        const allChanged = new Map();
        let inThings = things;
        best.forEach((f, i) => {
          let ren = (x) => x;
          if (f.span) {
            const id = `${f.span.id}#${i}`;
            ren = (x) => (x === f.span.id ? id : x);
            inThings = new Map([...inThings, [id, { ...f.inThings.get(f.span.id), id }]]);
          }
          for (const [pid, p] of f.changed) allChanged.set(pid, { ...p, climbs: climbsOf(p).map(ren) });
        });
        together = canopyAt(pl, ph, recsWith(allChanged, allBeds, inThings), inThings);
      }
      const reaches = best.some((f) => f.after.low >= least - 0.0005);
      // the set that reaches it, where no one move does: new spans added one at a time, each the best next by this very
      // reading, crossing the place where it is then barest and kept CANOPY_SET_APART_M from those before over the place,
      // each with another plant of the kind already on the wire it touches, from that plant's bed, held to the same checks
      // (reach with a stop fitted, hold, the simulator's join onto the span, no cable newly crowded, no want of cover broken),
      // until the want's slow end holds or CANOPY_SET_SPANS are in
      let set = null;
      if (!reaches && candidates.length && isNum(slack)) {
        const t0 = performance.now();
        const sw = { tried: 0, capped: false, steps: [], stopped: null, crowded: 0 };
        let cur = before;
        let inS = structure;
        let inT = things;
        const changed = new Map();
        const overPart = (c) => { const x = crossing(pl, c.P, c.Q); return x ? [x[0], x[1]].map((tt) => c.P.map((v, k) => v + (c.Q[k] - v) * tt)) : [c.P, c.Q]; };
        const sameEnds = (o, c) => (dist(o.P, c.P) < 0.05 && dist(o.Q, c.Q) < 0.05) || (dist(o.P, c.Q) < 0.05 && dist(o.Q, c.P) < 0.05);
        while (sw.steps.length < CANOPY_SET_SPANS && cur.low < least - 0.0005 && !sw.capped) {
          const leafNow = recsWith(changed, allBeds, inT).flatMap((r) => (Array.isArray(r.figures?.route) ? leafOf(r, ph, 'slow', inT) ?? [] : []));
          const now = canopyOf(pl, ground + sitOf(pl), { base: [...timberIn(ph.year), ...leafNow] });
          const bareNow = (c) => {
            const x = crossing(pl, c.P, c.Q);
            if (!x) return 0;
            const run = (x[1] - x[0]) * planLen(c.P, c.Q);
            const n = Math.max(1, Math.ceil(run / CANOPY_GRID_M));
            let bare = 0;
            for (let k = 0; k < n; k++) { const tt = x[0] + ((x[1] - x[0]) * (k + 0.5)) / n; const q = c.P.map((v, kk) => v + (c.Q[kk] - v) * tt); if (!now.over(['base'], q)) bare += run / n; }
            return bare;
          };
          const pool = candidates
            .filter((c) => sw.steps.every((s) => !sameEnds(s.c, c) && segGap(...overPart(c), ...overPart(s.c)) >= CANOPY_SET_APART_M - 1e-9))
            .map((c) => ({ c, bare: bareNow(c) }))
            .filter((x) => x.bare >= CANOPY_SPAN_CROSSES_M)
            .sort((a, b) => b.bare - a.bare)
            .slice(0, CANOPY_SET_LOOKS);
          let pick = null;
          for (const { c, bare } of pool) {
            const p = [...new Set((onRoutes.get(c.X) ?? []).filter(([a, b]) => c.W >= a - 0.05 && c.W <= b + 0.05).map((x) => x[2]))].map((pid) => plantById.get(pid)).find((q) => q && !trained.has(q.id) && climbsOf(q).includes(c.X) && lib.taxon(q.taxon ?? q.species).model);
            if (!p) continue;
            if (sw.tried >= CANOPY_SET_TRIES) { sw.capped = true; break; }
            sw.tried += 1;
            const t = lib.taxon(p.taxon ?? p.species);
            const sid = newId('S');
            const L = dist(c.P, c.Q);
            const k = Math.max(1, Math.ceil((L / (step || 0.1)) * (1 - 1e-6)));
            const cable = { id: sid, kind: 'span', ends: [{ line: c.A, at_m: c.atA }, { line: c.B, at_m: c.atB }], diameter_mm: c.diameter, ...(c.surface ? { surface: c.surface } : {}), points_m: Array.from({ length: k + 1 }, (_, j) => c.P.map((v, kk) => Math.round((v + ((c.Q[kk] - v) * j) / k) * 1e4) / 1e4)), length_m: r3(L) };
            const inS2 = { ...inS, cables: [...(inS.cables ?? []), cable] };
            const inT2 = new Map([...inT, [sid, cableThing(cable, lib, structure)]]);
            const cl = climbsOf(p);
            const nid = newId('n');
            const f = fitStop({ id: nid, taxon: t.id, bed: p.bed, climbs: [...cl.slice(0, cl.indexOf(c.X) + 1), sid] }, inT2, true);
            if (!f) continue;
            if (climbsOf(f.p).some((s2) => !inT2.get(s2)?.points || holdOne(lib, t, inT2.get(s2), cableSizes1).says === 'no') || holdOne(lib, t, inT2.get(sid), cableSizes1).says !== 'fine') continue;
            const gaps = chainGaps(inS2, timber, f.p, slackNow).filter((g) => g.not_led);
            if (gaps.some((g) => g.onto === sid)) continue;
            const ch2 = new Map([...changed, [nid, f.p]]);
            const rows = recsWith(ch2, allBeds, inT2);
            if (crowdedCables(rows, new Map([...plantById, ...ch2]), lib, inS2).some((x) => !crowdedNow.has(crowdKey(x)))) { sw.crowded += 1; continue; }
            if (leftOpen(rows, ch2).broken.length) continue;
            const after = canopyAt(pl, ph, rows, inT2);
            if (after.low <= cur.low + 0.0005) continue;
            if (!pick || after.low > pick.after.low + 0.0005 || (Math.abs(after.low - pick.after.low) <= 0.0005 && after.high > pick.after.high)) pick = { c, bare, sid, nid, t, p, f, gaps, after, inS2, inT2, ch2, L };
          }
          if (!pick) { sw.stopped = sw.capped ? 'capped' : pool.length ? (sw.crowded ? 'crowded' : 'none raises') : 'no room'; break; }
          sw.steps.push({ c: pick.c, sid: pick.sid, nid: pick.nid, kind: pick.t, bed: pick.p.bed, from: pick.p.id, stop: pick.f.stop, on: pick.f.on, gaps: pick.gaps, after: pick.after, L: pick.L, bare: pick.bare,
            commands: [`python -m bower.table span ${shownAs} ${pick.sid} ${pick.c.A}@${pick.c.atA} ${pick.c.B}@${pick.c.atB} --diameter=${pick.c.diameter}${pick.c.fixing ? ` --fixing=${pick.c.fixing}` : ''}`, `python -m bower.table plant ${shownAs} ${pick.nid} ${pick.t.id} ${pick.p.bed} ${climbsOf(pick.f.p).join(',')}${pick.f.stop !== undefined ? ` --stop=${pick.f.stop}` : ''}`] });
          [cur, inS, inT] = [pick.after, pick.inS2, pick.inT2];
          for (const [id, q] of pick.ch2) changed.set(id, q);
        }
        if (!sw.steps.length && !sw.stopped) sw.stopped = 'no room';
        const n = sw.steps.length;
        const held = cur.low >= least - 0.0005;
        const breadths = recs.map((r) => r.figures.by_phase?.[ph.id]?.breadth_m?.slow?.base).filter(isNum).sort((a, b) => a - b);
        const typical = breadths.length ? breadths[Math.floor(breadths.length / 2)] : null;
        const apartWords = `kept at least ${CANOPY_SET_APART_M} m apart where they cross ${pl.id} (a bound of this tool's own${isNum(typical) ? `: about twice the ${typical.toFixed(2)} m a stem's leaf reaches either side at the slow end here, by the library's guess,` : ''} so two do not lie on each other)`;
        const kindsSaid = [...new Set(sw.steps.map((s) => s.kind.profile.names.label))];
        const unled = sw.steps.flatMap((s) => s.gaps.map((g) => ({ plant: s.nid, ...g })));
        const metres = sw.steps.reduce((a, s) => a + s.L, 0);
        const seconds = (performance.now() - t0) / 1000;
        set = { spans: n, plants: n, apart_m: CANOPY_SET_APART_M, cap_spans: CANOPY_SET_SPANS, tried: sw.tried, cap_tries: CANOPY_SET_TRIES, capped: sw.capped, seconds: Math.round(seconds * 10) / 10, reaches: held, gives: n ? cur : null, stopped: held ? 'held' : n >= CANOPY_SET_SPANS ? 'cap' : sw.stopped, span_m: r3(metres), by_step: sw.steps.map((s) => ({ span: s.sid, plant: s.nid, low: s.after.low, high: s.after.high })) };
        if (held) {
          const words = `${n} more span${n === 1 ? '' : 's'} over ${pl.id}, ${r3(metres).toFixed(1)} m of wire in all, ${apartWords}, and ${n} more plant${n === 1 ? '' : 's'} (${list(kindsSaid)}), each led from a wire a plant of its kind already climbs onto its own new span: timber or leaf over ${pl.id} by ${phaseSaid} ${bandP(before)} becomes ${bandP(cur)}, ${meetWords(cur)}. Added one at a time, each the best next by this reading where ${pl.id} was then barest, and each tried on a copy with the library's figures: every new plant holds on to each support it climbs by itself and gets as far as its stems are given${sw.steps.some((s) => s.stop !== undefined) ? `, with a stop fitted where they end (${STOP_NOT_GROWN})` : ''}; no cable is newly crowded and no want of cover broken. ${unled.length ? `A growth run will not show all of it: the simulator does not join ${list([...new Set(unled.map((g) => `${g.after} to ${g.onto} (${Math.round(g.gap_m * 1000)} mm apart, it joins within ${Math.round(g.joins_within_m * 1000)} mm)`))])}; a gardener ties across.` : 'A growth run will show it: every step of every new plant\'s way is one the simulator joins.'} The spans are kept above the headroom stated and clear of the other timbers; the maker's checks see them only once tried or taken.`;
          const commands = sw.steps.flatMap((s) => s.commands);
          moves.push({ do: 'span', command: commands[0], commands, place: pl.id, set: set, shown_by_growth_run: !unled.length, words, would: { against: w.id, before: { low: before.low, high: before.high }, after: { low: cur.low, high: cur.high }, unit: 'share' } });
        }
        const why = { cap: null, 'no room': `no further span crossing it where it is bare could be kept ${CANOPY_SET_APART_M} m from the others and touch a wire a plant climbs`, crowded: 'every further span tried would crowd a cable past what the library lets stems share', 'none raises': 'no further span tried raises it', capped: `the trials stop at ${CANOPY_SET_TRIES}, a bound of this tool's own, so this is not the most wires could give` }[set.stopped];
        set.words = held
          ? `A set reaches it: ${n} spans and ${n} plants, offered as one change (${sw.tried} tries on a copy, ${set.seconds} s).`
          : n
            ? `Spans added one at a time, each with a plant led onto it, each the best next by this reading and ${apartWords}: the best set${n >= CANOPY_SET_SPANS ? ` of ${n}, the most this tool adds,` : ` of ${n}`} gives ${bandP(cur)} by ${phaseSaid}, short of ${w.id}'s ${pts(least)}%${why ? `, and ${why}` : ''}. ${set.stopped === 'capped' ? 'So wires alone are not shown to fall short; more trials would say.' : set.stopped === 'crowded' ? `Each plant of the set is led up a wire one of its kind already climbs; to go on, new wires from the ground to further spans are needed, which this tool does not try, or timber over ${pl.id}.` : `So wires alone will not reach it here: timber over ${pl.id}, or something broader than a wire, is needed.`} (${sw.tried} tries on a copy, ${set.seconds} s.)`
            : `No set of new spans was tried further: ${why ?? 'none could be added'}.`;
      }
      const top = best[0]?.after ?? null;
      const triedWords = Object.entries(work.by).map(([k, n]) => `${n} ${CANOPY_TRIED[k][n === 1 ? 0 : 1]}`);
      const shortWords = top && !reaches
        ? ` The most one of these adds is ${pts(top.low - before.low) === pts(top.high - before.high) ? `${pts(top.low - before.low)} points` : `${pts(top.low - before.low)} to ${pts(top.high - before.high)} points`}: ${pl.id} has ${bandP(before)} by ${phaseSaid}, ${w.id} wants ${pts(least)}%. ${together ? `All ${best.length} taken together, tried on one copy, give ${bandP(together)}${together.low >= least - 0.0005 ? `, meeting it at both ends.` : together.high >= least - 0.0005 ? `, meeting it at the fast end only: more than these is needed to meet it at the slow end` : `: more than these is needed to reach it`}` : 'More than these is needed to reach it'}${together && together.low >= least - 0.0005 ? '' : `, more supports over ${pl.id} or timber over it.`}`
        : '';
      const noneWords = `${work.tried ? `Tried on a copy: ${list(triedWords)}, and none raises it` : 'There was no move to try'}${work.spans_found ? '' : `; no straight span between two timbers was found that crosses ${pl.id}, keeps its headroom and touches a wire a plant climbs`}: more than a move of the planting is needed, more supports over ${pl.id} or timber over it.`;
      const text = `${w.id} asks timber or leaf over ${pts(least)}% of ${pl.id} by ${phaseSaid}; by the library's pace it is ${bandP(before)}, ${before.high >= least - 0.0005 ? 'meeting it at the fast end only' : 'short of it even at the fast end'}. ${best.length ? `Tried on a copy: ${list(triedWords)}; ${found.length} raise${found.length === 1 ? 's' : ''} it, the best ${best.length} offered.${shortWords}` : noneWords}${set ? ` ${set.words}` : ''}${work.capped ? ` The trials stop at ${CANOPY_TRIES_A_WANT} a want, a bound of this tool's own, so some moves were not tried.` : ''}`;
      return {
        want: w.id,
        text,
        moves,
        figures: { want: w.id, by: w.by, least: least, any_share: before, met: before.high >= least - 0.0005 ? 'at the fast end' : 'no', tried: work.tried, tried_by: work.by, spans_found: work.spans_found, moved: found.length, offers: moves.length, cap: CANOPY_TRIES_A_WANT, capped: work.capped, ...(top && !reaches ? { most_one_gives: top, short_words: shortWords.trim() } : {}), ...(together ? { together } : {}), ...(set ? { set } : {}) },
        ...(moves.length ? {} : { wants_tried: { [w.id]: { tried: work.tried, words: noneWords } } }),
      };
    };
    for (const pl of canopyPlaces) {
      const sit = isNum(pl.sit_m) ? pl.sit_m : SITTING_M.value;
      const byPhase = {};
      const notKnown = new Set();
      let points = 0;
      let grid = CANOPY_GRID_M;
      let wiresShare = 0;
      for (const ph of canopyPhases) {
        const leaf = { low: [], high: [] };
        for (const r of recs) for (const [band, end] of [['low', 'slow'], ['high', 'fast']]) {
          const segs = leafOf(r, ph, end);
          if (segs === null) notKnown.add(r.plant.split(' ')[0]);
          else leaf[band].push(...segs);
        }
        const c = canopyOf(pl, ground + sit, { timber: timberIn(ph.year), wires, low: leaf.low, high: leaf.high });
        points = c.points;
        grid = c.grid_m;
        wiresShare = c.share.wires;
        byPhase[ph.id] = { timber_share: c.share.timber, leaf_share: { low: c.share.low, high: c.share.high }, any_share: { low: c.any(['timber', 'low']), high: c.any(['timber', 'high']) } };
      }
      const pc = (x) => `${Math.round(100 * x)}%`;
      const band = (b) => (pc(b.low) === pc(b.high) ? pc(b.low) : `between ${pc(b.low)} and ${pc(b.high)}`);
      const rows = canopyPhases.map((ph) => { const b = byPhase[ph.id]; return `by ${ph.id} the timber is over ${pc(b.timber_share)} of it, and timber or leaf ${band(b.any_share)}`; });
      const spread = canopyPhases.some((ph) => pc(byPhase[ph.id].any_share.low) !== pc(byPhase[ph.id].any_share.high));
      const text = `${pl.id}: of its ${pl.size[0]} by ${pl.size[1]} m, looking straight up from ${sit} m (${isNum(pl.sit_m) ? `${pl.id}.sit_m` : 'sitting height, our guess'}), ${rows.join('; ')}.${spread ? ` The whole of that spread is how far the leaves and side shoots are guessed to stand off their supports (the library's ${list(broadNames.length ? broadNames : ['sideShoots.lengthM', 'organs.leafLengthM'])}, provisional), low at the slow end and high at the fast.` : ''} The leaf is each plant's cover by the library's pace (plants.cover), a band either side of its support as broad as its breadth there; what stands only, so a kind put in new each year adds nothing. The wires are over ${pc(wiresShare)} of it and not counted: a 5 mm wire shelters nobody. Timber is taken as the round bar of its girth, as the light model takes it. Read at ${points} points ${grid} m apart over the place.${notKnown.size ? ` No breadth is known for ${list([...notKnown])}, so their leaf is not counted.` : ''}`;
      const found = {
        says: 'fine',
        measure: true,
        waits_on: 'library',
        text,
        figures: { place: pl.id, points, grid_m: grid, sit_m: sit, by_phase: byPhase, wires_share: wiresShare, provisional: broadNames, ...(leavesOnly.length ? { breadth_from_leaves_only: leavesOnly } : {}), ...(notKnown.size ? { leaf_not_known: [...notKnown] } : {}) },
        figures_said: { timber_share: { words: 'share of the place with timber straight over it', unit: 'share' }, leaf_share: { words: 'share of the place with leaf straight over it, low and high by the two side-shoot breadths', unit: 'share' }, any_share: { words: 'share of the place with timber or leaf straight over it', unit: 'share' } },
        ...(leavesOnly.length ? { missing: ['sideShoots.lengthM'] } : {}),
        rests_on: [],
        moves: [],
      };
      // under each want of canopy of this place the pace does not meet: the moves that raise it, on this very note
      for (const w of canopyWants.filter((x) => x.of === pl.id)) {
        const c = canopyCure(pl, w, byPhase);
        if (!c) continue;
        found.text = `${found.text} ${c.text}`;
        found.moves.push(...c.moves);
        found.figures.wants = { ...(found.figures.wants ?? {}), [c.want]: c.figures };
        if (c.wants_tried) found.wants_tried = { ...(found.wants_tried ?? {}), ...c.wants_tried };
      }
      tell(CANOPY, [pl.id], found);
      canopyEstimate.set(pl.id, byPhase);
      canopyCounts.fine += 1;
    }
  }

  // --- how much of each support the grown stems cover: from the latest grown run for this very state, beside the
  // library's pace (plants.cover). Said only where a run of this state is there: without one, plants.cover already
  // says a growth run settles it, and a stale run answers nothing (the head of the answer says how old it is).
  const gcoverCounts = zero();
  const unledAll = new Map(); // support -> the plants the run did not lead onto it, with words, and the estimate by phase
  {
    const climbedHere = [...new Set(plants.flatMap((pl) => (Array.isArray(pl.climbs) ? pl.climbs : [])))].filter((sid) => things.get(sid)?.points);
    const phasesHere = phases.filter((ph) => ph.year > 0);
    const G = climbedHere.length && phasesHere.length ? grownRun(grownFile, of) : { run: null };
    if (G.run && !G.run.cover) {
      const command = `python -m bower.table grow ${shownAs}`;
      tell(GCOVER, climbedHere, { says: 'unknown', short: 'the grown run predates the cover measure', text: `The grown run for this folder was made before the growth step measured how much of each support the grown stems cover, so plants.cover's estimate stands alone. Grow it again: ${command}.`, figures: {}, rests_on: [], moves: [{ do: 'grow', command, words: `Grow it (a heavy job of some minutes; nothing in the design changes): ${command}.` }] });
      gcoverCounts.unknown += 1;
    } else if (G.run) {
      const C = G.run.cover;
      let when = 'on a day not said';
      try { when = `on ${statSync(G.file).mtime.toISOString().slice(0, 10)}`; } catch {}
      const from = `From the grown run of this very state of the folder (${GROW_COMMAND}, ${C.from}, seed ${G.run.seed ?? 'not said'}, grown ${when}; the simulator ${G.run.simulator ?? 'at a commit not said'}): a scenario on provisional assumptions, not what the plants will do.`;
      const mm = (x) => `${r3(x).toFixed(2)} m`;
      const bandOf = (b, L) => {
        if (!b || !isNum(b.as_modelled)) return 'not measured';
        const g = [b.low, b.as_modelled, b.high].filter(isNum);
        const w = (x) => (x >= L - COVER_ROUNDING_M ? `all ${mm(L)}` : mm(x));
        const [lo, hi] = [Math.min(...g), Math.max(...g)];
        return hi - lo < COVER_ROUNDING_M ? w(lo) : `${w(lo)} to ${w(hi)} (${w(b.as_modelled)} as modelled)`;
      };
      for (const sid of climbedHere) {
        const s = C.supports?.[sid];
        if (!s) continue;
        const L = s.length_m;
        // the plants the simulator did not lead onto it, gardener's ties not being in its plan: the run's own mark where
        // it carries one, else the same reading of this state (pipeline/structure.mjs chainGaps)
        const notLed = s.not_led_onto ?? Object.fromEntries([...gapsOf].flatMap(([pid, gs]) => gs.filter((g) => g.not_led && g.onto === sid && s.plants.includes(pid)).map((g) => [pid, { after: g.after, gap_m: g.gap_m, joins_within_m: g.joins_within_m }])));
        const unledIds = Object.keys(notLed);
        // the one sentence a designer reads for each plant the simulator did not lead onto it: in the text, and on its
        // entry of not_led_onto (words), so a reader need not pick it out of the text
        // a plant can still be held on some of it in the run, come there another way than its chain (through a timber, or a
        // support that touches both): said as that, never as "left out" beside a figure that is not nothing
        const grownOn = (pid) => { const last = s.by_phase.at(-1)?.plants?.[pid]; const xs = last ? [last.low, last.as_modelled, last.high].filter(isNum) : []; return xs.length ? { least: Math.min(...xs), most: Math.max(...xs), as_modelled: last.as_modelled } : null; };
        const unledWords = Object.fromEntries(unledIds.map((pid) => {
          const n = notLed[pid];
          const g = grownOn(pid);
          const head = `The simulator did not lead ${pid} onto ${sid} from ${n.after}: it joins supports only where they touch (${Math.round(n.joins_within_m * 1000)} mm for these two) and ${n.after} passes ${Math.round(n.gap_m * 1000)} mm away; a gardener ties across such a gap`;
          if (g && g.most > COVER_ROUNDING_M) {
            const band = g.most - g.least < COVER_ROUNDING_M ? mm(g.most) : `${mm(g.least)} to ${mm(g.most)}${isNum(g.as_modelled) ? ` (${mm(g.as_modelled)} as modelled)` : ''}`;
            return [pid, `${head}. ${pid}'s stems are held on ${band} of ${sid} in the run all the same, come there another way than its chain from ${n.after}, so the grown figure is not a reading of ${pid} on ${sid} as designed.`];
          }
          return [pid, `${head}, so the grown ${g ? mm(g.most) : 'figure'} leaves ${pid} out and is not a reading of the design.`];
        }));
        // the library's pace on this support, from plants.cover: each climber's stretch on it, a stretch two share counted once
        const recs = coverRecs.filter((r) => r.figures.route.some((x) => x.on === sid));
        const estimate = (ph) => {
          if (!recs.length) return null;
          const at = (end) => {
            const spans = recs.flatMap((r) => { const d = r.figures.by_phase[ph.id]?.[`${end}_m`]; return isNum(d) ? coveredOn(r.figures.route, d).filter((x) => x.on === sid) : []; });
            return r3(Math.min(L, unionLength(spans)));
          };
          return { slow_m: at('slow'), fast_m: at('fast') };
        };
        if (unledIds.length) unledAll.set(sid, { length_m: L, plants: Object.fromEntries(unledIds.map((pid) => [pid, { after: notLed[pid].after, gap_m: notLed[pid].gap_m, joins_within_m: notLed[pid].joins_within_m, grown_m: r3(grownOn(pid)?.most ?? 0), words: unledWords[pid] }])), estimate: Object.fromEntries(phasesHere.map((ph) => [ph.id, estimate(ph)])) });
        const byPhase = {};
        const rows = [];
        const parts = [];
        for (const ph of phasesHere) {
          const row = s.by_phase.find((x) => x.phase === ph.id);
          if (!row) continue;
          const est = estimate(ph);
          const t = row.together_m;
          // low and high name the runs; least and most are the band (the slow run can cover more than the fast one)
          const ends = (b) => { const xs = [b.low, b.as_modelled, b.high].filter(isNum); return { least_m: xs.length ? Math.min(...xs) : null, most_m: xs.length ? Math.max(...xs) : null }; };
          byPhase[ph.id] = { year: ph.year, low_m: t.low, as_modelled_m: t.as_modelled, high_m: t.high, ...ends(t), plants: Object.fromEntries(Object.entries(row.plants).map(([pid, b]) => [pid, { low_m: b.low, as_modelled_m: b.as_modelled, high_m: b.high, ...ends(b) }])), ...(est ? { estimate: est } : {}) };
          const each = s.plants.length > 1 ? ` (${s.plants.map((pid) => `${pid} ${bandOf(row.plants[pid], L)}`).join(', ')})` : '';
          rows.push(`by ${ph.id} ${bandOf(t, L)}${each}`);
          // the grown band and the library's pace apart, by more than either's spread: the most useful thing here
          const g = [t.low, t.as_modelled, t.high].filter(isNum);
          if (est && g.length) {
            const [lo, hi] = [Math.min(...g), Math.max(...g)];
            const estWords = est.slow_m === est.fast_m ? (est.slow_m >= L - COVER_ROUNDING_M ? `all ${mm(L)}` : mm(est.slow_m)) : `${est.slow_m >= L - COVER_ROUNDING_M ? `all ${mm(L)}` : mm(est.slow_m)} to ${est.fast_m >= L - COVER_ROUNDING_M ? `all ${mm(L)}` : mm(est.fast_m)}`;
            if (hi < est.slow_m - COVER_ROUNDING_M) parts.push({ phase: ph.id, way: 'short', words: `By ${ph.id} the library's pace (plants.cover) gives ${estWords} of ${sid} and the grown run ${bandOf(t, L)}: the grown stems fall short of the estimate even at its slow end, ${unledIds.length ? `but the run leaves out ${list(unledIds)}, which the simulator did not lead onto it, so the grown figure is not a reading of the design here: read the cover want by the estimate.` : 'so read the cover want by the grown figure.'}` });
            else if (lo > est.fast_m + COVER_ROUNDING_M) parts.push({ phase: ph.id, way: 'ahead', words: `By ${ph.id} the library's pace (plants.cover) gives ${estWords} of ${sid} and the grown run ${bandOf(t, L)}: the grown stems cover more than the estimate even at its fast end (the grown figure counts every stem held on it, side shoots and a second leader too).` });
          }
        }
        // what the simulator did that took stem away, and what it was not given that bears on it
        const falls = (C.falls ?? []).filter((f) => f.support === sid).map((f) => ({ ...f, words: fallSentence(f, sid, mm) }));
        const fallWords = falls.map((f) => f.words);
        const notGiven = (C.not_given ?? []).filter((n) => s.plants.some((pid) => n.startsWith(`${pid} `) || n.startsWith(`${pid}'s `) || n.startsWith(`${pid}: `)));
        // what it rests on: each climber's growth figures in the library, which the run grows on and whose ends make the band
        const rests = [];
        const guesses = [];
        for (const pid of s.plants) {
          const pl = plants.find((x) => x.id === pid);
          const t = pl && lib ? lib.taxon(pl.taxon ?? pl.species) : null;
          if (!t?.model?.params?.['extension.leaderMPerSeason']) continue;
          const gf = growthFigures(t, plantedStart(t, pl, structure.standing));
          for (const r of gf.rest) if (!rests.some((x) => x.id === r.id)) rests.push(r);
          const said = `${t.profile.names.label}: ${list(gf.guesses)}`;
          if (gf.guesses.length && !guesses.includes(said)) guesses.push(said);
        }
        const kindWords = s.kind === 'cable' ? 'cable' : 'line';
        // a plant given it that the grown run puts on none of it in any run at any phase, and what the simulator said
        // of it there (the run's simulator_said, bonds.mjs): the reason in its words, the library's limit named
        const runsSaid = G.run.simulator_said?.runs ?? null;
        const noneGiven = {};
        const noneWords = [];
        for (const pid of s.plants.filter((p) => !unledIds.includes(p))) {
          const rowsOf = s.by_phase.map((r) => r.plants?.[pid]).filter(Boolean);
          if (!rowsOf.length || rowsOf.some((b) => [b.low, b.as_modelled, b.high].some((x) => isNum(x) && x > COVER_ROUNDING_M))) continue;
          const folds = runsSaid ? ['as_modelled', 'low', 'high'].map((run) => [run, runsSaid[run]]).flatMap(([run, byPlant]) => (byPlant?.[pid] ?? []).filter((f) => f.what !== 'stopped' && f.supports.includes(sid)).map((f) => ({ run, ...f }))) : [];
          const full = folds.find((f) => f.what === 'full_of_stems');
          const others = s.plants.filter((q) => q !== pid && s.by_phase.at(-1)?.plants?.[q] && [s.by_phase.at(-1).plants[q].low, s.by_phase.at(-1).plants[q].as_modelled, s.by_phase.at(-1).plants[q].high].some((x) => isNum(x) && x > COVER_ROUNDING_M));
          const pl = plants.find((x) => x.id === pid);
          const t = pl && lib ? lib.taxon(pl.taxon ?? pl.species) : null;
          const label = t?.profile?.names?.label ?? pl?.taxon ?? pid;
          const runWords = (f) => (f.run === 'as_modelled' ? 'as modelled' : `the ${f.run} end run`);
          if (t?.model?.replanted) {
            // put in new each year: gone by every year's end, which is when the run measures; not a finding about the design
            noneGiven[pid] = { why: 'replanted', summer_kept: false };
            noneWords.push(`${pid} (${label}) is ${replantWords(t)}: its grown figure is 0 m at every phase because cover is measured on 31 December, after the simulator has taken it out with the cold, and the run keeps no summer figure of it. That says nothing about the design: plants.cover says what it adds in summer.`);
          } else if (!runsSaid) {
            noneGiven[pid] = { why: null, kept: false };
            noneWords.push(`${pid} was given none of ${sid} in the grown run, and the run kept none of what the simulator said, so why is not known here: grow it again (python -m bower.table grow ${shownAs}) and this note will say.`);
          } else if (full) {
            const key = s.kind === 'cable' ? 'architecture.maxStemsPerRoute' : null;
            const lim = key ? t?.model?.params?.[key] : null;
            const limWords = lim && isNum(lim.value) ? `the library lets at most ${lim.value} stems of ${label} share a ${kindWords} (${key}, ${IN_WORDS[lim.status] ?? lim.status ?? 'its standing not said'})` : key ? `the library gives no figure for how many stems of ${label} may share a ${kindWords} (${key})` : `the library lets a member carry so many stems of ${label} (architecture.maxStemsPerRoute, or maxStemsPerPrimaryMember on a primary member)`;
            noneGiven[pid] = { why: 'full_of_stems', run: full.run, notes: full.notes, first_year: full.first_year, last_year: full.last_year, said: full.first_said, on_it: others, ...(lim && isNum(lim.value) ? { limit: { id: `${t.id}.model.${key}`, value: lim.value, status: lim.status } } : {}) };
            noneWords.push(`${pid} was given none of ${sid}: the simulator found it already full of stems (${runWords(full)}, ${full.notes} time${full.notes === 1 ? '' : 's'}, year ${full.first_year === full.last_year ? full.first_year : `${full.first_year} to ${full.last_year}`}: "${full.first_said}"): ${limWords}${others.length ? `, with ${list(others)} on it` : ''}. Another support for ${pid}, or fewer plants on ${sid}, would make room.`);
          } else if (folds.length) {
            noneGiven[pid] = { why: folds[0].what, run: folds[0].run, said: folds[0].first_said };
            noneWords.push(`${pid} was given none of ${sid}: the simulator said "${folds[0].first_said}" (${runWords(folds[0])}, year ${folds[0].first_year}).`);
          } else {
            noneGiven[pid] = { why: null, kept: true };
            noneWords.push(`${pid} was given none of ${sid}, and the simulator said nothing of a stem of it stopping at ${sid}.`);
          }
        }
        // everything the run said of a plant at this support (bonds.json simulator_said), one entry for each plant and
        // each kind of thing said, from the run as modelled where it said it, else the low, else the high run; its words
        // the very sentence the note's text holds for a plant given none of it (in_text), else one of its own, kept here only
        const SAID_WORDS = { full_of_stems: 'found it already full of stems', crowded_off: 'had a shoot give up its place on it to the framework', no_way_on: 'had a stem find no way on there', not_tied: 'had a stem not tied on there', stopped: 'had a stem stop there' };
        const saidOn = [];
        if (runsSaid) for (const pid of s.plants) {
          const seen = new Set();
          for (const run of ['as_modelled', 'low', 'high']) for (const f of (runsSaid[run]?.[pid] ?? []).filter((x) => x.supports.includes(sid))) {
            if (seen.has(f.what)) continue;
            seen.add(f.what);
            const years = f.first_year === f.last_year ? `${f.first_year}` : `${f.first_year} to ${f.last_year}`;
            const ng = noneGiven[pid];
            const fromNone = ng && ng.run === run && ng.why === f.what && ng.said === f.first_said ? noneWords.find((w) => w.startsWith(`${pid} was given none of ${sid}:`)) : null;
            const words = fromNone ?? `Of ${pid} at ${sid}, the simulator ${SAID_WORDS[f.what] ?? `said ${f.what}`} (${run === 'as_modelled' ? 'as modelled' : `the ${run} end run`}, ${f.notes} time${f.notes === 1 ? '' : 's'}, year ${years}), in its words: "${f.first_said}".`;
            // the text says the simulator's sentence only for a plant given none of the support; the rest is the field's
            saidOn.push({ plant: pid, run, kind: f.what, years: [f.first_year, f.last_year], words, in_text: !!fromNone });
          }
        }
        tell(GCOVER, [sid, ...s.plants], {
          says: 'fine',
          measure: true,
          text: [
            `${sid} (a ${kindWords} ${mm(L)} long), climbed by ${list(s.plants)}: grown, ${rows.join('; ')}, the least to the most of the runs at each end of the growth models' extension and as modelled (the slow run can cover more of a support than the fast one).`,
            ...parts.map((p) => p.words),
            ...unledIds.map((pid) => unledWords[pid]),
            ...noneWords,
            ...fallWords,
            `Covered means a stretch of ${sid} a stem is held on in the simulator's own record, measured along it from its first point, a stretch two stems share counted once: plants.cover's measure, so the two can be set side by side.`,
            guesses.length ? `It rests on the growth figures the run grows on, guesses: ${guesses.join('; ')}; and on the rest of the simulator's model.` : "It rests on the growth figures the run grows on and the rest of the simulator's model.",
            ...(notGiven.length ? [`The simulator was not given: ${notGiven.join('; ')}.`] : []),
            from,
          ].join(' '),
          figures: { support: sid, kind: s.kind, length_m: L, plants: s.plants, by_phase: byPhase, ...(parts.length ? { parts: parts.map(({ phase, way }) => ({ phase, way })) } : {}), falls, not_given: notGiven, rounding_m: COVER_ROUNDING_M, ...(unledIds.length ? { not_led_onto: Object.fromEntries(unledIds.map((pid) => [pid, { ...notLed[pid], grown_m: r3(grownOn(pid)?.most ?? 0), words: unledWords[pid] }])) } : {}), ...(Object.keys(noneGiven).length ? { none_given: noneGiven } : {}), ...(saidOn.length ? { simulator_said: saidOn } : {}) },
          rests_on: rests,
          moves: [],
        });
        gcoverCounts.fine += 1;
      }
    }
  }

  // the grown shade leaves out every support the run could not lead a stem onto, as the grown cover does: the same
  // field (not_led_onto, each plant with its one sentence), and beside it the library's pace on those supports, so no
  // want is judged by a grown figure that leaves them out. What leaf on them would shade is not estimated (the library
  // gives no crown, so sun.place counts no leaves): the estimate given is of their cover.
  for (const n of grouped.values()) {
    if (![SHADE, GCANOPY].includes(n.check) || n.says !== 'fine' || !n.figures?.place) continue;
    const canopy = n.check === GCANOPY;
    const sids = [...unledAll.keys()];
    if (sids.length) {
      n.figures.not_led_onto = Object.fromEntries(sids.map((sid) => [sid, unledAll.get(sid).plants]));
      n.figures.left_out_estimate = Object.fromEntries(sids.map((sid) => [sid, unledAll.get(sid).estimate]));
      const last = Object.keys(canopy ? n.figures.by_phase : n.figures.afternoon_shaded_share_with_leaves_by_year).at(-1);
      const est = sids.map((sid) => { const e = unledAll.get(sid).estimate[last]; return e ? `${bandM({ slow: e.slow_m, fast: e.fast_m })} of ${sid}` : null; }).filter(Boolean);
      const what = canopy ? 'canopy' : 'shade';
      const estSaid = canopy ? (canopyEstimate.get(n.figures.place)?.[last] ? `; beside it, the library's pace (plants.canopy) gives timber or leaf over ${(() => { const b = canopyEstimate.get(n.figures.place)[last].any_share; return Math.round(100 * b.low) === Math.round(100 * b.high) ? `${Math.round(100 * b.low)}%` : `between ${Math.round(100 * b.low)}% and ${Math.round(100 * b.high)}%`; })()} of it by ${last}` : '') : est.length && last ? `; beside it, the library's pace (plants.cover) gives ${list(est)} covered by ${last}, and what that leaf would shade is not estimated` : '';
      const pairs = sids.flatMap((sid) => Object.entries(unledAll.get(sid).plants).map(([pid, p]) => ({ sid, pid, got: p.grown_m > COVER_ROUNDING_M })));
      const none = pairs.filter((x) => !x.got);
      const some = pairs.filter((x) => x.got);
      const ledWords = [none.length ? `the simulator led no stem of ${list([...new Set(none.map((x) => x.pid))])} onto ${list([...new Set(none.map((x) => x.sid))])} along ${none.length === 1 ? 'its chain' : 'their chains'}` : null, some.length ? `${none.length ? 'it' : 'the simulator'} brought ${list(some.map((x) => `${x.pid} onto ${x.sid}`))} only by another way than ${some.length === 1 ? 'its chain' : 'their chains'}` : null].filter(Boolean);
      n.text = `${n.text} The grown ${what} leaves out what the design puts on ${list(sids)}: ${ledWords.join('; ')}; the simulator joins supports only where they touch, where a gardener ties a stem across. So it is not a reading of the design's ${what}${estSaid}. ${sids.map((sid) => Object.values(unledAll.get(sid).plants).map((p) => p.words).join(' ')).join(' ')}`;
    } else if (canopy && canopyEstimate.has(n.figures.place)) {
      // every stem led on: the grown figure set beside the estimate's band, and said where it falls outside it
      const est = canopyEstimate.get(n.figures.place);
      const outside = Object.entries(n.figures.by_phase).filter(([ph, g]) => est[ph] && isNum(g.any_share) && (g.any_share < est[ph].any_share.low - 0.005 || g.any_share > est[ph].any_share.high + 0.005));
      n.figures.estimate_by_phase = Object.fromEntries(Object.keys(n.figures.by_phase).filter((ph) => est[ph]).map((ph) => [ph, est[ph].any_share]));
      n.figures.within_estimate = outside.length === 0;
      if (outside.length) {
        const way = (ph, g) => (g.any_share > est[ph].any_share.high ? 'above' : 'below');
        n.figures.outside_estimate = Object.fromEntries(outside.map(([ph, g]) => [ph, way(ph, g)]));
        n.text = `${n.text} The grown run and the library's pace (plants.canopy, the estimate) part here: ${outside.map(([ph, g]) => `by ${ph} the grown ${Math.round(100 * g.any_share)}% is ${way(ph, g)} the estimate's ${Math.round(100 * est[ph].any_share.low)}% to ${Math.round(100 * est[ph].any_share.high)}%`).join('; ')}. They count leaf two ways: the estimate lays a band either side of the stretch of each support a plant covers by the library's pace, one leading stem, as broad as its side shoots are guessed to reach; the run lays a disc for each leaf where its grown stems put it, side shoots, second leaders and stems off the supports counted too, and grows at its own pace year by year. So the run can stand above the band (more stem than one leader) or below it (a slower start). Neither contradicts the other, and neither is what the plants will do. For this state, lean on the grown run: it is the fuller reading of the same design; the estimate is the reading where no run is made, and the one moves are tried by.`;
      }
    }
  }

  for (const n of grouped.values()) delete n._f;
  const notes = [...grouped.values()].sort((a, b) => order[a.says] - order[b.says] || (a.check < b.check ? -1 : a.check > b.check ? 1 : 0) || byAbout(a.about, b.about));
  const painted = {};
  for (const [id, words] of paint) {
    const s = things.get(id);
    const length = along(s.points).at(-1);
    painted[id] = { step_m: Math.round((length / Math.max(1, s.points.length - 1)) * 1e5) / 1e5, says: words.map((w) => LETTER[w ?? 'fine']).join('') };
  }
  Object.assign(painted, livingPaint, bondPaint);
  // The climber's two questions are listed where a plant was asked them, or where there are no plants at all.
  const checks = plants.length && !asked ? [] : [HOLD, REACH].map((id) => ({ id, asks: ASKS[id], book, plants: counts[id] }));
  if (Object.values(hideCounts).some(Boolean)) checks.push({ id: HIDES, asks: ASKS[HIDES], book: `a grown run of this state of the folder (${GROW_COMMAND}), pipeline/hides.mjs`, measure: true, places: hideCounts });
  if (Object.values(gcanopyCounts).some(Boolean)) checks.push({ id: GCANOPY, asks: ASKS[GCANOPY], book: `a grown run of this state of the folder (${GROW_COMMAND}), pipeline/hides.mjs`, measure: true, places: gcanopyCounts });
  if (Object.values(canopyCounts).some(Boolean)) checks.push({ id: CANOPY, asks: ASKS[CANOPY], book: "the plants' cover by the library's pace (plants.cover) and the timber drawn, read as a plan from each place's sitting height", measure: true, places: canopyCounts });
  if (Object.values(shadeCounts).some(Boolean)) checks.push({ id: SHADE, asks: ASKS[SHADE], book: `a grown run of this state of the folder (${GROW_COMMAND}), pipeline/hides.mjs`, measure: true, places: shadeCounts });
  if (Object.values(gcoverCounts).some(Boolean)) checks.push({ id: GCOVER, asks: ASKS[GCOVER], book: `a grown run of this state of the folder (${GROW_COMMAND}), pipeline/cover.mjs`, measure: true, supports: gcoverCounts });
  if (Object.values(counts[LEAD]).some(Boolean)) checks.push({ id: LEAD, asks: ASKS[LEAD], book, plants: counts[LEAD] });
  if (Object.values(counts[COVER]).some(Boolean)) checks.push({ id: COVER, asks: ASKS[COVER], book, measure: true, plants: counts[COVER] });
  if (leafNote) checks.push({ id: LEAF, asks: ASKS[LEAF], book, measure: true, plants: { fine: leafNote.figures.plants.length, costs: 0, no: 0, unknown: 0 } });
  if (flowerCount) checks.push({ id: FLOWER, asks: ASKS[FLOWER], book: `${book}: months in flower from each taxon.json (flowering.monthsUK)`, measure: true, wants: flowerCount });
  if (Object.values(counts[LEADERS]).some(Boolean)) checks.push({ id: LEADERS, asks: ASKS[LEADERS], book, plants: counts[LEADERS] });
  for (const id of [WATER, POT, OFF]) if (Object.values(containerCounts[id]).some(Boolean)) checks.push({ id, asks: ASKS[id], book: id === POT ? book : 'the structure\'s containers, beds and water routes', containers: containerCounts[id] });
  if (taxonCounts.no) checks.unshift({ id: TAXON, asks: ASKS[TAXON], book, plants: taxonCounts });
  if (members.length) for (const id of LIVING) checks.push({ id, asks: ASKS[id], book, stems: livingCounts[id] });
  if (bonds.length) checks.push({ id: JOIN, asks: ASKS[JOIN], book, bonds: bondCounts });
  const recordBook = `the record (${RECORD_FILE}) beside the structure, read against ${cal ? `planting on ${cal.plantedOn}` : 'no planting date'}, judged as of ${day}, ${dayFrom}`;
  if (Object.values(recordStemCounts).some(Boolean)) checks.push({ id: RSTEMS, asks: ASKS[RSTEMS], book: recordBook, stems: recordStemCounts });
  if (Object.values(recordBondCounts).some(Boolean)) checks.push({ id: RBONDS, asks: ASKS[RBONDS], book: recordBook, bonds: recordBondCounts });
  // every move that plants a kind the library says is put in new each year says so, in the library's words, wherever it
  // was made (a stop, a route ended sooner, a kind that would reach): one place, so no offer of one goes without it
  // and every offer of a kind the design does not have, or of one kind in place of another, carries the kind's hardiness
  // rating from its record (a field and one short clause), and where it is rated less hardy than the plant it replaces,
  // by the order of the library's own RHS_HARDINESS, says so as a fact about two ratings: never used to drop or rank one
  renameNewIds(notes, new Set([...allIds, ...allBeds.keys()]));
  // every move that sets a stop says, once, that a growth run does not take stops: it shows the stem going on
  for (const n of notes) for (const mv of n.moves ?? []) {
    if (typeof mv?.words !== 'string') continue;
    const sets = [mv.command, ...(mv.commands ?? [])].some((c) => typeof c === 'string' && / --stop=(?!-)\S/.test(c)) || / --stop=<m>/.test(mv.words);
    if (sets && !mv.words.includes(STOP_NOT_GROWN)) mv.words = `${mv.words.replace(/\s*$/, '')} ${capital(STOP_NOT_GROWN)}.`;
  }
  const designKinds = new Set(plants.map((p) => p.taxon ?? p.species));
  const rank = (h) => (h ? (lib?.hardinessOrder ?? []).indexOf(h.value) : -1);
  if (lib) for (const n of notes) for (const mv of n.moves ?? []) {
    if (typeof mv?.words !== 'string') continue;
    const planted = [mv.command, ...(mv.commands ?? [])].filter((c) => typeof c === 'string').map((c) => c.match(/bower\.table plant \S+ (\S+) (\S+) /)).filter(Boolean).map((x) => ({ pid: x[1], id: x[2] }));
    for (const id of new Set(planted.map((x) => x.id))) {
      const t = lib.taxon(id);
      const w = t.absent || t.missing ? null : replantWords(t);
      if (w && !mv.words.includes(w)) mv.words = `${mv.words.replace(/\s*$/, '')} ${t.profile.names.label} is ${w}: each year's plant has one summer, gone by winter.`;
    }
    const pl = planted[0];
    const t = pl ? lib.taxon(pl.id) : null;
    if (!t || t.absent || t.missing) continue;
    const was = plantById.get(pl.pid);
    const wasKind = was ? was.taxon ?? was.species : null;
    const swap = !!was && wasKind !== pl.id;
    if (!swap && (was || designKinds.has(pl.id))) continue; // the same kind again, or a kind the design has: nothing new to rate
    const h = hardinessOf(t.profile);
    mv.hardiness = h ?? { value: null, status: null, source: null };
    let order = '';
    if (swap) {
      const tw = lib.taxon(wasKind);
      const hw = tw.absent || tw.missing ? null : hardinessOf(tw.profile);
      if (h && hw && rank(h) >= 0 && rank(hw) >= 0 && rank(h) < rank(hw)) order = `; rated ${h.value}, where the ${tw.profile.names.label} it replaces is rated ${hw.value}`;
    }
    mv.words = `${mv.words.replace(/\s*$/, '')} ${capital(t.profile.names.label)}: ${hardinessWords(t.profile)}${order}.`;
  }
  const out = {
    schema: SCHEMA,
    voice: 'plants',
    of,
    ...(grownAge(grownFile, of, folder) ? { grown_run: grownAge(grownFile, of, folder) } : {}),
    took_s: Math.round(performance.now() - began) / 1000,
    checks,
    notes: withKinds(apartGroups(notes, plantIds)),
    paint: painted,
  };
  if (members.length) Object.assign(out, { paint_by_phase: paintByPhase, stems, green_wood: greenWood });
  return out;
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
    const out = await speak(resolve(folder), null, { shown: folder });
    out.took_s = Math.round(performance.now() - began) / 1000;
    process.stdout.write(voiceLine(out)); // every character past ASCII escaped: any reader decodes it
  } catch (error) {
    process.stderr.write(`plants: ${error.message}\n`);
    process.exit(1);
  }
}

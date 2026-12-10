#!/usr/bin/env node
// The sun's voice at the table.
//
//   node drawings-in-code/table/sun.mjs <working folder>
//
// Reads a structure as it stands at the table (bower-blender/bower/table.py) and asks one thing of
// every plant in it:
//
//   sun.light   does each plant get the light its kind needs, where it is put?
//
// Every figure and every rule is the plant library's light model
// (Horti-code-ture/packages/core/src/light/): where the sun is (sun.ts), how much of the sky and of
// the sun's path the timber as drawn hides from a place (exposure.ts, LightGeometry), what a taxon's
// profile says it accepts (tolerance.ts) and the numbers it assumes (model.ts), each with its
// standing. Nothing about plants and nothing about light is written here.
//
// The word is the library's own rule, the one its design report gives each plant (sim/light-report.ts):
// the hours of direct sun on a clear midsummer day, put in the RHS's classes (`sunClassOf`), against
// the classes the plant's profile accepts (`readLight`). In those four words:
//
//   within the classes it accepts         fine
//   shadier than any it accepts           costs: the library holds its growth back (and says by how much)
//   sunnier than any it accepts           unknown: the library does not act on too much sun
//   its profile's words cannot be read    unknown
//
// The light over the growing season, as a share of an open site's, and what the library's engine would
// multiply its growth by, are told beside the word as measures; they rest on guesses the word does not.
//
// Light is read where the library reads it: a short way off what the plant grows on (a climber's cables
// or lines, a trained tree's living members), and a short way above its bed. Light only: the library
// shades and nothing else.
//
// It prints one JSON object on stdout, in the form bower-blender/bower/notes.py describes (schema
// bower.voice/1), and nothing else. It reads the folder and writes nothing.

import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

import { OPEN, STANDING, openLibrary, state, stoppedStretch, waitsOn } from './plants.mjs';
import { voiceLine, withKinds } from './taxa.mjs';

export const SCHEMA = 'bower.voice/1';
export const LIGHT = 'sun.light';
const ASKS = 'Does each plant get the light its kind needs, where it is put?';
export const PLACE = 'sun.place';
const PLACE_ASKS = 'How much sun reaches each place?';
/**
 * The height light is read at in a place, above the ground: a seated adult's head. A figure about people, not plants,
 * and ours: a guess, said as one, until a place says its own (`sit_m`).
 */
export const SITTING_M = { value: 1.2, unit: 'm', status: 'guess', source: "about a seated adult's head; ours, made for the table" };
// noon to six by the sun: the afternoon a place is asked about (solar hours, as the library's sun path counts them)
const AFTERNOON = [12, 18];
const PRESSING = ['no', 'costs', 'unknown', 'fine']; // the order notes are told in, as bower/notes.py
const LETTER = { fine: 'f', costs: 'c', no: 'n', unknown: 'u' };
const worst = (words) => PRESSING.find((w) => words.includes(w)) ?? 'fine';

// What the library's report calls a plant's light against its profile (LightPlant.light), in our four words.
const FROM_VERDICT = { within: 'fine', less_sun: 'costs', more_sun: 'unknown', unread: 'unknown' };

// How far apart light is read along a thing a plant grows on, in metres. A sampling choice of this voice,
// not a fact about any plant: the table's own spacing of points along a line today. The library itself reads
// one place every metre and a half of route (exposure.ts); this is finer, so that the paint shows where along
// a line the shade falls, and it is cheap: 24 lines, each climbed, answer in under half a second.
export const READ_EVERY_M = 0.1;
// Half the length of the short straight stretch the library is given at each place light is read, so that
// it reads at exactly that place (it reads in the middle of a stretch shorter than its own spacing).
const TINY_M = 1e-3;

const here = dirname(fileURLToPath(import.meta.url));
const isNum = (x) => typeof x === 'number' && Number.isFinite(x);
const isPoint = (p) => Array.isArray(p) && p.length === 3 && p.every(isNum);
const r1 = (x) => Math.round(x * 10) / 10;
const r3 = (x) => Math.round(x * 1000) / 1000;
const pct = (x) => `${Math.round(100 * x)}%`;
const list = (xs, last = 'and') => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} ${last} ${xs.at(-1)}`);
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const IN_WORDS = {
  measured: 'measured',
  calibrated: 'fitted to measurements',
  peer_reviewed: 'from a peer-reviewed study',
  published_plant_profile: 'published',
  provisional_design_assumption: 'a provisional assumption, so a guess',
  design_target: 'a design target',
  site_dependent: 'decided per site',
  unknown: 'not known',
};

// --- the library's light model -------------------------------------------------------------

/** The light model, or why it cannot be had. Its files need zod, which is there once Horti-code-ture's node_modules is. */
export async function openLight(dir = process.env.HORTI_DIR ?? resolve(here, '../../Horti-code-ture')) {
  const core = join(dir, 'packages', 'core', 'src');
  const load = (file) => import(pathToFileURL(join(core, file)).href);
  try {
    const exposure = await load('light/exposure.ts');
    const { LIGHT_MODEL } = await load('light/model.ts');
    const tolerance = await load('light/tolerance.ts');
    const { MID_MONTH_DOY, sunPath } = await load('light/sun.ts');
    const { Polyline } = await load('math/polyline.ts');
    const { SUN_CLASS } = await load('vocab.ts');
    return { dir, ...exposure, LIGHT_MODEL, ...tolerance, MID_MONTH_DOY, sunPath, Polyline, SUN_CLASS };
  } catch (error) {
    // a package the library needs is not there: Horti-code-ture's npm install has not been run. Said in words, not as a stack
    const notInstalled = error.code === 'ERR_MODULE_NOT_FOUND' && /Cannot find package/.test(error.message);
    return { dir, notInstalled, missing: `The plant library's light model at ${core} would not load (${error.message.split('\n')[0]}). Run npm install in Horti-code-ture.` };
  }
}

/** A figure of the library's, as a note cites it, with the library's own word for its standing. */
function cite(id, s, extra = {}) {
  return { id, value: s.value, unit: s.unit ?? '', status: STANDING[s.status] ?? 'guess', their_status: s.status, read: false, ...(s.source ? { source: s.source } : {}), ...extra };
}

/** One of the library's figures in a sentence, with its standing in plain words. */
function said(what, s) {
  const range = Array.isArray(s.range) ? ` (its range ${s.range[0]} to ${s.range[1]})` : '';
  const why = s.basis ? ` ${s.basis}` : s.source ? ` Source: ${s.source}.` : '';
  return `${what}: ${s.value}${s.unit ? ` ${s.unit}` : ''}${range}, ${IN_WORDS[s.status] ?? s.status}.${why}`;
}

// --- the library's rule, copied --------------------------------------------------------------

/**
 * A plant's light against its profile: 'within', 'less_sun', 'more_sun' or 'unread'.
 *
 * A COPY of the rule inside `lightReport` in Horti-code-ture/packages/core/src/sim/light-report.ts (the lines that
 * set `LightPlant.light`): midsummer hours, in the RHS's classes (`sunClassOf`), against the classes the profile
 * accepts. It is copied because the library gives it only inside a report of a whole run. It must go, and the
 * library's own function be called, as soon as the library gives the rule as a function of its own. sun.test.mjs
 * fails if this and the library's report disagree.
 */
export function ruleOf(light, reading, hours) {
  const at = light.SUN_CLASS.indexOf(light.sunClassOf(hours));
  const accepted = reading.accepts.map((c) => light.SUN_CLASS.indexOf(c));
  return !accepted.length ? 'unread' : accepted.includes(at) ? 'within' : at > Math.max(...accepted) ? 'less_sun' : 'more_sun';
}

// --- the structure, as the light model reads one ---------------------------------------------

/** Distance along a polyline of points to each of them. */
function cumulative(points) {
  const out = [0];
  for (let i = 1; i < points.length; i++) out.push(out[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1], points[i][2] - points[i - 1][2]));
  return out;
}

/** The point at a distance along a polyline of points. */
function pointAt(points, cum, s) {
  const sc = Math.min(cum.at(-1), Math.max(0, s));
  let i = 0;
  while (i < cum.length - 2 && cum[i + 1] < sc) i++;
  const seg = cum[i + 1] - cum[i];
  const t = seg > 0 ? (sc - cum[i]) / seg : 0;
  return points[i].map((v, k) => v + (points[i + 1][k] - v) * t);
}

/** The nearest point to `p` on a polyline of points. */
function nearestOn(points, p) {
  let best = points[0];
  let least = Infinity;
  for (let i = 0; i + 1 < points.length; i++) {
    const a = points[i];
    const b = points[i + 1];
    const ab = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
    const len2 = ab[0] ** 2 + ab[1] ** 2 + ab[2] ** 2;
    const t = len2 > 0 ? Math.max(0, Math.min(1, ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1] + (p[2] - a[2]) * ab[2]) / len2)) : 0;
    const q = [a[0] + ab[0] * t, a[1] + ab[1] * t, a[2] + ab[2] * t];
    const d = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 + (q[2] - p[2]) ** 2;
    if (d < least) {
      least = d;
      best = q;
    }
  }
  return best;
}

const vec = (p) => ({ x: p[0], y: p[1], z: p[2] });

/**
 * The places light is read along one thing a plant grows on: `count + 1` places from its start to its end,
 * each with the centre line of the timber or cable it lies on beside it (the library reads light off the
 * face a route lies on, or straight up where the route is on the centre line).
 */
function placesAlong(points, hostPoints, every) {
  const cum = cumulative(points);
  const length = cum.at(-1);
  const count = Math.max(1, Math.ceil(length / every - 1e-9));
  const out = [];
  for (let k = 0; k <= count; k++) {
    const s = (length * k) / count;
    const p = pointAt(points, cum, s);
    const a = pointAt(points, cum, s - TINY_M);
    const b = pointAt(points, cum, s + TINY_M);
    let t = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
    const tl = Math.hypot(...t) || 1;
    t = t.map((v) => (v / tl) * TINY_M);
    const c = hostPoints ? nearestOn(hostPoints, p) : p;
    out.push({ along_m: s, p, c, t });
  }
  return { length, step: length / count, places: out };
}

/**
 * The light model's Bower, as much of one as LightGeometry reads: every timber line and cable as something in
 * the way, one short stretch of route at each place light is read along each thing a plant grows on, and the
 * plants' beds as root stations.
 */
function bowerFor(lib, timber, structure, things, beds) {
  const members = [];
  const unsized = [];
  for (const line of timber.members ?? []) {
    if (!Array.isArray(line.points_m) || line.points_m.length < 2 || !line.points_m.every(isPoint)) continue;
    if (!(isNum(line.width_m) && isNum(line.depth_m) && line.width_m > 0 && line.depth_m > 0)) {
      unsized.push(line.id);
      continue;
    }
    members.push({ id: line.id, curve: new lib.Polyline(line.points_m.map(vec)), section: { shape: 'rect', widthMm: line.width_m * 1000, depthMm: line.depth_m * 1000 } });
  }
  const supports = [];
  for (const cable of structure.cables ?? []) {
    if (!Array.isArray(cable.points_m) || cable.points_m.length < 2 || !cable.points_m.every(isPoint)) continue;
    if (!(isNum(cable.diameter_mm) && cable.diameter_mm > 0)) {
      unsized.push(cable.id);
      continue;
    }
    supports.push({ id: cable.id, kind: 'cable', curve: new lib.Polyline(cable.points_m.map(vec)), diameterMm: cable.diameter_mm });
  }
  const nodes = new Map();
  for (const m of [...members, ...supports]) {
    nodes.set(`${m.id}.start`, { id: `${m.id}.start`, position: m.curve.start });
    nodes.set(`${m.id}.end`, { id: `${m.id}.end`, position: m.curve.end });
  }
  const edges = new Map();
  for (const thing of things.values()) {
    thing.places.forEach((pl, k) => {
      const id = `${thing.id}#${k}`;
      const curve = new lib.Polyline([vec(pl.p.map((v, i) => v - pl.t[i])), vec(pl.p.map((v, i) => v + pl.t[i]))]);
      const axis = new lib.Polyline([vec(pl.c.map((v, i) => v - pl.t[i])), vec(pl.c.map((v, i) => v + pl.t[i]))]);
      edges.set(id, { id, curve, axis, host: { id: thing.host } });
      nodes.set(`${id}.at`, { id: `${id}.at`, position: vec(pl.p) });
    });
  }
  const rootStations = [...beds.values()].map((b) => ({ id: b.id, position: vec(b.at_m) }));
  if (!nodes.size) for (const st of rootStations) nodes.set(`${st.id}.station`, { id: `${st.id}.station`, position: st.position }); // the light model finds the middle of the structure from its nodes
  return { bower: { members, supports, graph: { nodes, edges }, rootStations }, unsized };
}

// --- places people are in ------------------------------------------------------------------

/** The places of a structure (a box people are in): a missing key is none; one without a middle is kept to be said so. */
export function placesOf(structure) {
  return (Array.isArray(structure.places) ? structure.places : []).filter((p) => p && typeof p.id === 'string');
}

// --- what is there in a year: timber that comes and goes, and neighbours that are always there ----

/** The structure's phases, by id: { id, year }. */
export function phasesOf(structure) {
  return (Array.isArray(structure.phases) ? structure.phases : []).filter((p) => p && typeof p.id === 'string' && Number.isInteger(p.year));
}

/**
 * Whether a timber line is there in a year: from the start of its `from` phase until the start of its `until` phase
 * (lines.<id>.phases, bower/structure.py `present`); a line with no entry is there always. Null year: every line.
 */
export function lineThere(structure, id, year) {
  if (year === null) return true;
  const stay = structure.lines?.[id]?.phases;
  if (!stay) return true;
  const years = new Map(phasesOf(structure).map((p) => [p.id, p.year]));
  const from = stay.from == null ? null : years.get(stay.from);
  const until = stay.until == null ? null : years.get(stay.until);
  return (from == null || from <= year) && (until == null || year < until);
}

/** Whether any line comes or goes by phase. */
export const linesComeAndGo = (structure) => phasesOf(structure).length > 0 && Object.values(structure.lines ?? {}).some((l) => l?.phases && (l.phases.from != null || l.phases.until != null));

/**
 * The neighbours (structure.json `blocks`: solids that are not ours, a wall, a building) as the light model takes a
 * building: its footprint, solid from the ground to its top. Each block's corners by the rule of bower/blocks.py box.
 * A block raised off the ground (`base_m`) is taken solid down to it: the light model has no other kind.
 */
export function blocksOf(structure) {
  const level = isNum(structure.site?.ground?.level_m) ? structure.site.ground.level_m : 0;
  const out = [];
  const said = [];
  for (const b of Array.isArray(structure.blocks) ? structure.blocks : []) {
    if (!b || typeof b.id !== 'string') continue;
    const ok = Array.isArray(b.at) && isNum(b.at[0]) && isNum(b.at[1]) && Array.isArray(b.size) && isNum(b.size[0]) && isNum(b.size[1]) && b.size[0] > 0 && b.size[1] > 0 && isNum(b.height_m) && level + b.height_m > 0;
    if (!ok) {
      said.push(`The neighbour ${b.id} has no place, size or height the light model can take, so its shade is not counted.`);
      continue;
    }
    const turn = ((isNum(b.turned) ? b.turned : 0) * Math.PI) / 180;
    const [c, sn] = [Math.cos(turn), Math.sin(turn)];
    const [w, d] = [b.size[0] / 2, b.size[1] / 2];
    const footprint = [[-w, -d], [w, -d], [w, d], [-w, d]].map(([u, v]) => [b.at[0] + c * u - sn * v, b.at[1] + sn * u + c * v]);
    out.push({ id: b.id, kind: 'building', footprint, heightM: level + b.height_m });
    if (isNum(b.base_m) && b.base_m > 0) said.push(`The neighbour ${b.id} stands ${b.base_m} m off the ground; the light model takes it solid down to the ground, so it may shade more than it does.`);
  }
  return { obstructions: out, said };
}

/** A copy of the drawing's timber with only the lines there in a year. */
const timberIn = (structure, timber, year) => ({ ...timber, members: (timber.members ?? []).filter((l) => lineThere(structure, l.id, year)) });

/**
 * The library's direct sun at a point of a light geometry over one month's sun path, between two solar hours: the
 * hours of sun and the share of that time shaded. Read from the library's own sky map of the point (LightGeometry's
 * mask, the one its hours are summed from) and its own sun path; null where the whole day read so differs from the
 * library's own hours (no leaves are counted, so the two must agree).
 */
function sunBetween(light, g, i, month, [a, b]) {
  const path = light.sunPath(g.site, light.MID_MONTH_DOY[month]); // the library's own steps, its default (exposure.ts reads each month so)
  const mask = g.mask(i);
  const cells = g.sunCell[month];
  const hrs = g.sunHours[month];
  if (!mask || !cells || cells.length !== path.length) return null;
  let all = 0;
  let shaded = 0;
  let day = 0;
  path.forEach((sp, k) => {
    day += (1 - mask[cells[k]] / 255) * hrs[k];
    if (sp.hour < a || sp.hour >= b) return;
    all += hrs[k];
    shaded += (mask[cells[k]] / 255) * hrs[k];
  });
  if (!(all > 0) || Math.abs(day - g.light(i).hours[month]) >= 1e-3) return null;
  return shaded / all;
}

/**
 * The sun at the middle of each place, at sitting height, from the library's light geometry: the hours of direct sun
 * on a clear day at midsummer and in the months of the equinoxes, and the share of a midsummer afternoon (noon to six
 * by the sun) shaded, said apart for the neighbours (blocks) and the timber. Counted with every line drawn, and, where
 * lines come and go by phase, for each phase with the timber there that year; neighbours in every year. A measure.
 *
 * figures: at, sit_m, possible_hours_midsummer, then (for every line drawn, and in by_phase.<phase id> for each phase
 * where lines come and go) hours_midsummer, hours_march, hours_september, afternoon_shaded_share,
 * afternoon_shaded_by_blocks, afternoon_shaded_by_timber (the share the timber shades beyond the blocks); and
 * leaves_counted: false, blocks_counted: the ids of the blocks counted.
 */
/**
 * The work an answer took, counted rather than timed, so a test can hold the voice to it on any machine: how many light
 * geometries it built (each casts the library's rays once) and how many readings it took from them, for the plants and
 * for the places. One geometry serves every plant; each place along a support and each bed is read once, however many
 * plants share it.
 */
export const newWork = () => ({ plant_geometries: 0, plant_readings: 0, place_geometries: 0, place_readings: 0 });

/**
 * Who must answer an open note of the sun's, and the kind of trouble it is in a few plain words (as plants.mjs shortOf):
 * set where a note does not say. A note that is not open is left as it is: nothing waits on it.
 */
const SUN_KINDS = [
  [/where on earth/, 'site', 'no latitude given for the site'],
  [/not installed|could not be opened/, 'designer', 'the light model is not installed'],
  [/no middle to read/, 'designer', 'a place with no middle given'],
  [/holds no plant called|could not be read:/, 'designer', 'no taxon given for it'],
  [/shadier than its profile accepts/, 'designer', 'shadier than its kind accepts'],
  [/sunnier than its profile accepts/, 'library', 'the library does not say what too much sun does'],
  [/profile cannot be read|what its profile says about light cannot be read/, 'library', 'nothing read of the light it needs'],
];
export function stamped(n) {
  if (!OPEN.includes(n.says)) return n;
  const k = SUN_KINDS.find(([re]) => re.test(n.text));
  n.waits_on ??= k ? k[1] : waitsOn(n.check, n);
  n.short ??= k ? k[2] : 'a bed or support that cannot be read';
  return n;
}

export function sayPlaces({ places, structure, timber, light, latitude, bearingDeg, placeFigures, north, work = newWork() }) {
  const notes = [];
  const counts = { fine: 0, costs: 0, no: 0, unknown: 0 };
  const ground = isNum(structure.site?.ground?.level_m) ? structure.site.ground.level_m : 0;
  const M = light.LIGHT_MODEL;
  const ok = [];
  for (const pl of places) {
    if (!(Array.isArray(pl.at) && pl.at.length >= 2 && isNum(pl.at[0]) && isNum(pl.at[1]))) {
      notes.push({ check: PLACE, about: [pl.id], says: 'unknown', text: `${pl.id}: it has no middle to read the sun at (its "at" is not [x, y]).`, figures: {}, rests_on: [], moves: [{ words: 'Give the place its middle, [x, y] in metres.' }] });
      counts.unknown += 1;
    } else ok.push(pl);
  }
  if (!ok.length) return { notes, counts };
  const sitOf = (pl) => (isNum(pl.sit_m) ? { value: pl.sit_m, unit: 'm', status: 'given', source: `${pl.id}.sit_m` } : SITTING_M);
  // a place's middle as a station: the library reads a station its own height above the point it is given
  const stations = new Map(ok.map((pl) => [`place:${pl.id}`, { id: `place:${pl.id}`, at_m: [pl.at[0], pl.at[1], ground + sitOf(pl).value - M.stationHeightM.value] }]));
  const blocks = blocksOf(structure);
  const geometries = new Map(); // which lines and whether the blocks -> { g, unsized }
  const geometryOf = (year, withTimber, withBlocks) => {
    const t = withTimber ? timberIn(structure, timber, year) : { ...timber, members: [] };
    const key = `${t.members.map((l) => l.id).join('|')}#${withTimber && (structure.cables ?? []).length ? 'c' : ''}#${withBlocks ? 'b' : ''}`;
    if (!geometries.has(key)) {
      const { bower, unsized } = bowerFor(light, t, withTimber ? structure : { ...structure, cables: [] }, new Map(), stations);
      work.place_geometries += 1;
      geometries.set(key, { g: new light.LightGeometry(bower, { latitudeDeg: latitude, longitudeDeg: 0, bearingDeg, obstructions: withBlocks ? blocks.obstructions : [], name: 'the table', assumed: false, basis: 'structure.json' }), unsized });
    }
    return geometries.get(key);
  };
  const summer = light.midsummerMonth(latitude);
  const [march, september] = [MONTHS.indexOf('March'), MONTHS.indexOf('September')];
  const byYear = linesComeAndGo(structure);
  const phases = phasesOf(structure);
  const hasBlocks = blocks.obstructions.length > 0;
  /** One place's figures with the timber there in a year (null: every line drawn). */
  const read = (pl, year) => {
    const { g } = geometryOf(year, true, true);
    const i = g.byStation.get(`place:${pl.id}`);
    const l = g.light(i);
    work.place_readings += 1;
    const all = sunBetween(light, g, i, summer, AFTERNOON);
    let byBlocks = 0;
    if (hasBlocks) {
      const b = geometryOf(year, false, true).g;
      byBlocks = sunBetween(light, b, b.byStation.get(`place:${pl.id}`), summer, AFTERNOON);
    }
    return {
      hours_midsummer: r1(l.hours[summer]),
      hours_march: r1(l.hours[march]),
      hours_september: r1(l.hours[september]),
      afternoon_shaded_share: all === null ? null : r3(all),
      afternoon_shaded_by_blocks: byBlocks === null || all === null ? null : r3(byBlocks),
      afternoon_shaded_by_timber: byBlocks === null || all === null ? null : r3(Math.max(0, all - byBlocks)),
    };
  };
  const { g: g0, unsized } = geometryOf(null, true, true);
  const more = [
    `Direct sun on a clear day, as the library's light model gives it (light/exposure.ts), at ${list(ok.map((pl) => pl.id))}: the middle of each place, ${SITTING_M.value} m above the ground unless the place says its own height (sit_m). ${SITTING_M.value} m is ours, a guess at a seated adult's head.`,
    `Midsummer is the middle of ${MONTHS[summer]}; the equinoxes are read in the middle of ${MONTHS[march]} and of ${MONTHS[september]}, the library's days nearest them, each a few days before.`,
    `In the way: every timber line in centrelines.json and every cable, as the light model sees them (each a strip as wide as a round bar of its girth)${byYear ? ', and, phase by phase, only the lines there that year (lines.<id>.phases)' : ''}${hasBlocks ? `; and the neighbours ${list(blocks.obstructions.map((b) => b.id))} (structure.json blocks), solid, in every year` : ''}. Nothing in leaf is counted, at any time of year: the plant library gives no crown for a plant, so how much the leaves shade a place by year 5, or any year, is not known.${hasBlocks ? ' Nothing off the structure is known to it but the blocks drawn.' : ' Nothing off the structure is known to it: a wall, a neighbour, a tree beside it shade nothing here.'}`,
    `The site at latitude ${latitude} degrees, the ground flat at ${ground} m.${north === null ? " The drawing's +Y is taken as true north." : ` True north lies ${north} degrees clockwise from the drawing's +Y.`}`,
    ...blocks.said,
  ];
  if (unsized.length) more.push(`${list(unsized)} ${unsized.length === 1 ? 'has' : 'have'} no section in the drawing and ${unsized.length === 1 ? 'is' : 'are'} not counted as in the way.`);
  const shadeWords = (f) => {
    if (f.afternoon_shaded_share === null) return 'how much of a midsummer afternoon is shaded could not be read';
    if (!hasBlocks) return `the timber alone shades ${pct(f.afternoon_shaded_share)} of a midsummer afternoon (noon to six by the sun)`;
    return `the neighbours shade ${pct(f.afternoon_shaded_by_blocks)} of a midsummer afternoon (noon to six by the sun), the timber ${pct(f.afternoon_shaded_by_timber)} more`;
  };
  for (const pl of ok) {
    const f = read(pl, null);
    const figures = { at: pl.at, sit_m: sitOf(pl).value, possible_hours_midsummer: r1(g0.possibleHours[summer]), ...f, leaves_counted: false, blocks_counted: blocks.obstructions.map((b) => b.id) };
    const said = [`${pl.id}: ${f.hours_midsummer} h of direct sun on a clear midsummer day (of ${figures.possible_hours_midsummer} h from sunrise to sunset), ${f.hours_march} h in mid-${MONTHS[march]} and ${f.hours_september} h in mid-${MONTHS[september]}, with nothing in leaf and every line drawn; ${shadeWords(f)}.`];
    if (byYear) {
      figures.by_phase = Object.fromEntries(phases.map((p) => [p.id, read(pl, p.year)]));
      said.push(`By phase, with the timber there that year: ${phases.map((p) => { const b = figures.by_phase[p.id]; return `${p.id} ${b.hours_midsummer} h at midsummer, ${b.afternoon_shaded_share === null ? 'afternoon not read' : `${pct(b.afternoon_shaded_share)} of the afternoon shaded`}`; }).join('; ')}.`);
    }
    said.push(`Leaves are not counted, because the plant library gives no crown, so the shade by year 5 is not known; ${hasBlocks ? 'nothing off the structure is known to it but the neighbours drawn' : 'nothing off the structure (a wall, a neighbour) is known to it'}.`);
    const sit = sitOf(pl);
    const restsOn = [...placeFigures, { id: `${pl.id}.sit_m`, value: sit.value, unit: 'm', status: sit.status, read: false, source: sit.source }];
    notes.push({ check: PLACE, about: [pl.id], says: 'fine', measure: true, text: said.join(' '), more, figures, rests_on: restsOn, moves: [] });
    counts.fine += 1;
  }
  return { notes, counts };
}

// --- the answer ----------------------------------------------------------------------------

/** What the sun says of the structure in a folder: the whole voice, as one object. */
export async function speak(folder, { light = null, library = null, every = READ_EVERY_M } = {}) {
  const began = performance.now();
  const of = state(folder);
  const structure = JSON.parse(readFileSync(join(folder, 'structure.json'), 'utf8'));
  const timber = JSON.parse(readFileSync(join(folder, 'centrelines.json'), 'utf8'));
  const plants = (Array.isArray(structure.plants) ? structure.plants : []).filter((p) => p && typeof p.id === 'string');
  const members = (Array.isArray(structure.living_members) ? structure.living_members : []).filter((x) => x && typeof x.id === 'string');
  const counts = { fine: 0, costs: 0, no: 0, unknown: 0 };
  const notes = [];
  const paint = {};
  const site = structure.site && typeof structure.site === 'object' ? structure.site : {};
  const latitude = site.latitude_deg;
  const checkMore = []; // what every answer rests on, said once (the check's own `more`)
  const places = placesOf(structure);
  const placeCounts = { fine: 0, costs: 0, no: 0, unknown: 0 };
  const work = newWork(); // the work the answer took, counted (newWork)
  let placeBook = null;
  const done = (book, extra = {}) => {
    notes.forEach(stamped);
    const order = Object.fromEntries(PRESSING.map((w, i) => [w, i]));
    notes.sort((a, b) => order[a.says] - order[b.says] || (a.check < b.check ? -1 : a.check > b.check ? 1 : 0) || (a.about.join() < b.about.join() ? -1 : 1));
    return {
      schema: SCHEMA,
      voice: 'sun',
      of,
      took_s: Math.round(performance.now() - began) / 1000,
      checks: [{ id: LIGHT, asks: ASKS, book, plants: counts, ...(checkMore.length ? { more: checkMore } : {}) }, ...(places.length ? [{ id: PLACE, asks: PLACE_ASKS, book: placeBook ?? book, measure: true, places: placeCounts }] : [])],
      notes: withKinds(notes),
      paint,
      work,
      ...extra,
    };
  };
  /** Every place unknown, for one reason. */
  const placesUnknown = (text, more, moves) => {
    if (!places.length) return;
    notes.push({ check: PLACE, about: places.map((p) => p.id), says: 'unknown', text, more, figures: {}, rests_on: [], moves });
    placeCounts.unknown = places.length;
  };
  if (!plants.length && !places.length) return done('the light model of the plant library (not opened: no plants)');

  // nowhere on earth: one note, and nothing assumed
  if (!isNum(latitude)) {
    placesUnknown('Nothing says where on earth it stands, so nothing says how much sun reaches a place.', ['The site has no latitude (site.latitude_deg), and none is assumed here.'], [{ do: 'site', command: `python -m bower.table site ${folder} --latitude=<degrees>`, words: 'Say where it stands: python -m bower.table site <folder> --latitude=<degrees> (north positive).' }]);
    if (!plants.length) return done('the light model of the plant library (not asked: no latitude)');
    counts.unknown = plants.length;
    notes.push({
      check: LIGHT,
      about: plants.map((p) => p.id),
      group: 'planting',
      says: 'unknown',
      text: 'Nothing says where on earth it stands, so nothing says where the sun is.',
      more: ['The site has no latitude (site.latitude_deg). Where the sun goes, and so what the timber hides from each plant, turns on it, and no latitude is assumed here.'],
      figures: { latitude_deg: null },
      rests_on: [],
      moves: [{ do: 'site', command: `python -m bower.table site ${folder} --latitude=<degrees>`, words: 'Say where it stands: python -m bower.table site <folder> --latitude=<degrees> (north positive).' }],
    });
    return done('the light model of the plant library (not asked: no latitude)');
  }

  light ??= await openLight();
  if (light.missing) {
    placesUnknown(light.notInstalled ? 'The plant library is not installed (run npm install in Horti-code-ture), so nothing is said about sun on a place.' : "The plant library's light model could not be opened, so nothing is said about sun on a place.", [light.missing], [{ words: 'Run npm install in Horti-code-ture.' }]);
    if (!plants.length) return done(light.notInstalled ? 'the light model of the plant library (not installed: run npm install in Horti-code-ture)' : 'the light model of the plant library (could not be opened)');
    counts.unknown = plants.length;
    notes.push({ check: LIGHT, about: plants.map((p) => p.id), group: 'planting', says: 'unknown', text: light.notInstalled ? 'The plant library is not installed (run npm install in Horti-code-ture), so nothing is said about light.' : 'The plant library\'s light model could not be opened, so nothing is said about light.', more: [light.missing], figures: {}, rests_on: [], moves: [{ words: 'Run npm install in Horti-code-ture.' }] });
    return done(light.notInstalled ? 'the light model of the plant library (not installed: run npm install in Horti-code-ture)' : 'the light model of the plant library (could not be opened)');
  }
  library ??= await openLibrary(light.dir);
  const M = light.LIGHT_MODEL;
  const book = `the light model of the plant library at ${light.dir} (light/exposure.ts, light/tolerance.ts, light/model.ts), its rule as its design report gives it (sim/light-report.ts)`;

  // which way the drawing is turned: the structure's own axes put true north on +Y; site.north_deg, where given, is
  // the way true north lies, degrees clockwise from +Y seen from above (bower/structure.py). The library wants the
  // compass bearing of +Y, degrees clockwise from true north (light/site.ts bearingDeg): the same turn the other way.
  const north = isNum(site.north_deg) ? site.north_deg : null;
  const bearingDeg = north === null ? 0 : (360 - (north % 360)) % 360;
  const siteStanding = site.standing && typeof site.standing === 'object' ? site.standing : {};
  const siteFigure = (key, value, unit) => {
    const st = siteStanding[key] ?? structure.standing;
    return { id: `site.${key}`, value, unit, status: ['measured', 'book', 'given', 'guess'].includes(st?.status) ? st.status : 'guess', read: false, ...(st?.source ? { source: st.source } : {}) };
  };
  const placeFigures = [siteFigure('latitude_deg', latitude, 'degrees north'), ...(north === null ? [] : [siteFigure('north_deg', north, 'degrees clockwise from +Y to true north')])];

  if (places.length) {
    placeBook = `the light model of the plant library at ${light.dir} (light/exposure.ts, light/sun.ts), the timber and cables alone in the way`;
    const said = sayPlaces({ places, structure, timber, light, latitude, bearingDeg, placeFigures, north, work });
    notes.push(...said.notes);
    Object.assign(placeCounts, said.counts);
  }
  if (!plants.length) return done('the light model of the plant library (not opened: no plants)');

  // what each plant grows on
  const lines = new Map((timber.members ?? []).filter((l) => Array.isArray(l.points_m) && l.points_m.length > 1 && l.points_m.every(isPoint)).map((l) => [l.id, l]));
  const cables = new Map((structure.cables ?? []).filter((c) => Array.isArray(c.points_m) && c.points_m.length > 1 && c.points_m.every(isPoint)).map((c) => [c.id, c]));
  const allBeds = new Map((structure.beds ?? []).filter((b) => b && typeof b.id === 'string').map((b) => [b.id, b]));
  const things = new Map(); // id -> { id, kind, host, places, length, step }
  const beds = new Map();
  const asked = []; // { plant, given: [{id, missing}], bed, bedMissing }
  for (const plant of plants) {
    const given = [];
    const mine = members.filter((x) => x.plant === plant.id);
    const climbs = Array.isArray(plant.climbs) ? plant.climbs : [];
    for (const mem of mine) {
      const pts = Array.isArray(mem.points_m) && mem.points_m.length > 1 && mem.points_m.every(isPoint) ? mem.points_m : null;
      const host = lines.get(mem.along) ?? null;
      if (!pts) given.push({ id: mem.id, missing: `its living member ${mem.id} has no points` });
      else {
        if (!things.has(mem.id)) things.set(mem.id, { id: mem.id, kind: 'living member', host: host ? host.id : mem.id, ...placesAlong(pts, host ? host.points_m : null, every) });
        given.push({ id: mem.id });
      }
    }
    for (const id of climbs) {
      const cable = cables.get(id);
      const line = lines.get(id);
      const pts = cable?.points_m ?? line?.points_m ?? null;
      if (!pts) given.push({ id, missing: `it is given "${id}" to climb, and the structure has no cable or line of that name with points` });
      else {
        // a route on the centre line, as the library lays one: light is read straight up from it
        if (!things.has(id)) things.set(id, { id, kind: cable ? 'cable' : 'timber line', host: id, ...placesAlong(pts, null, every) });
        given.push({ id });
      }
    }
    const bed = allBeds.get(plant.bed);
    const bedOk = bed && isPoint(bed.at_m);
    if (bedOk) beds.set(bed.id, bed);
    asked.push({ plant, given, bed: bedOk ? bed : null, bedMissing: bedOk ? null : bed ? `its bed "${bed.id}" has no place` : `its bed "${plant.bed}" is not in the structure` });
  }

  // the light of the year it is planted: the lines there at its first phase, and the neighbours (blocks)
  const blocks = blocksOf(structure);
  const plantYear = phasesOf(structure).length ? Math.min(...phasesOf(structure).map((p) => p.year)) : null;
  const { bower, unsized } = bowerFor(light, timberIn(structure, timber, plantYear), structure, things, beds);
  const g = new light.LightGeometry(bower, { latitudeDeg: latitude, longitudeDeg: 0, bearingDeg, obstructions: blocks.obstructions, name: 'the table', assumed: false, basis: 'structure.json' });
  work.plant_geometries += 1;
  const summer = light.midsummerMonth(latitude);
  const readAt = (i) => { work.plant_readings += 1; return g.light(i); }; // no foliage: nothing has grown at the table
  const lightOf = new Map(); // thing id -> per place {hours, share}
  for (const thing of things.values()) {
    lightOf.set(thing.id, thing.places.map((_, k) => {
      const [i] = g.byEdge.get(`${thing.id}#${k}`);
      return readAt(i);
    }));
  }
  const bedLight = new Map([...beds.keys()].map((id) => [id, readAt(g.byStation.get(id))]));

  const verdictOf = (reading, hours) => ruleOf(light, reading, hours);
  const meanOver = (readings, weights) => {
    const total = weights.reduce((s, w) => s + w, 0) || 1;
    return { hours: MONTHS.map((_, m) => readings.reduce((s, r, k) => s + weights[k] * r.hours[m], 0) / total), share: MONTHS.map((_, m) => readings.reduce((s, r, k) => s + weights[k] * r.share[m], 0) / total) };
  };
  const weightsOf = (thing) => thing.places.map((_, k) => (k === 0 || k === thing.places.length - 1 ? thing.step / 2 : thing.step));

  // what every answer rests on, and the sentences that go with it
  const classFigures = [cite('light.model.fullSunHours', M.fullSunHours), cite('light.model.partialShadeHours', M.partialShadeHours), cite('light.model.moderateShadeHours', M.moderateShadeHours)];
  const commonMore = [
    `What counts as shade is the RHS's: full sun is more than ${M.fullSunHours.value} hours of direct sun a day at midsummer, partial shade ${M.partialShadeHours.value} to ${M.fullSunHours.value}, moderate shade ${M.moderateShadeHours.value} to ${M.partialShadeHours.value}, deep shade less (published, ${M.fullSunHours.source}).`,
    `The hours are direct sun on a clear day in the middle of ${MONTHS[summer]}, as the geometry allows, a half-shaded minute counting as half: not sunshine records. Cloud is not in them. That a clear day stands for the year is the light model's own reading of the RHS's words; model.ts gives it no standing of its own.`,
    `In the way: every timber line as drawn in centrelines.json${bower.supports.length ? ' and every cable' : ''}, each taken by the light model as the strip it presents on average, and the line a plant lies on as its own face. Not in the way: the leaves of other plants, because nothing has grown at the table (the library would shade by the leaf other plants carried the season before, its leaf in the way taken as ${M.leafProjection.value} of its area, a provisional assumption, so a guess), and the trained stems themselves. So this is the light of the bare structure, the most a plant will get: once anything is in leaf it gets less. It is true of the year of planting, and nothing is said here of later years.`,
    said('Light along what a plant grows on is read this far off it, where its leaves are taken to be', M.standOffM),
    said('Light at a bed is read this far above it', M.stationHeightM),
    `The site at latitude ${latitude} degrees, the ground flat, ${blocks.obstructions.length ? 'nothing beside the structure casting shade but the neighbours drawn' : 'nothing beside the structure casting shade'}.${north === null ? ' The drawing\'s +Y is taken as true north, as structure.json\'s axes say.' : ` True north lies ${north} degrees clockwise from the drawing's +Y (site.north_deg), so +Y points to compass bearing ${bearingDeg}.`}`,
    said('Where a share of light is given, it mixes light from the whole sky with the sun\'s beam; the share from the sky is taken as', M.diffuseShare),
    `Sampled: light is read every ${every} m along each thing a plant grows on (finer than the library's own reading of a route), the sun's path, the days and the sky as the library samples them (exposure.ts: the sun's path on the 15th of each month). Nothing was coarsened.`,
  ];
  if (blocks.obstructions.length) commonMore.push(`The neighbours ${list(blocks.obstructions.map((b) => b.id))} (structure.json blocks) are counted as solid, shading everything behind them.`, ...blocks.said);
  if (linesComeAndGo(structure)) commonMore.push(`Only the timber there in the year of planting is counted (lines.<id>.phases): ${list((timber.members ?? []).filter((l) => !lineThere(structure, l.id, plantYear)).map((l) => l.id)) || 'every line is'}${(timber.members ?? []).some((l) => !lineThere(structure, l.id, plantYear)) ? ' not there then' : ''}.`);
  if (Array.isArray(site.nearby) && site.nearby.length) commonMore.push(`The site names ${site.nearby.length} thing${site.nearby.length === 1 ? '' : 's'} nearby; none is read here, so whatever shade ${site.nearby.length === 1 ? 'it casts' : 'they cast'} is not counted.`);
  if (unsized.length) commonMore.push(`${list(unsized)} ${unsized.length === 1 ? 'has' : 'have'} no section in the drawing and ${unsized.length === 1 ? 'is' : 'are'} not counted as in the way.`);

  checkMore.push(...commonMore);

  // the light of the bare structure is true of the year it is planted and of no other: the note is about that phase
  const planting = (Array.isArray(structure.phases) ? structure.phases : []).find((ph) => ph && typeof ph.id === 'string' && ph.year === 0) ?? null;

  for (const { plant, given, bed, bedMissing } of asked) {
    const t = library.taxon(plant.taxon ?? plant.species);
    const about = [plant.id, ...given.map((x) => x.id)];
    const paintEach = (word) => {
      for (const x of given) if (!x.missing) paint[x.id] = { step_m: r3(things.get(x.id).step), says: LETTER[word].repeat(things.get(x.id).places.length) };
    };
    if (t.missing) {
      notes.push({ check: LIGHT, about, says: 'unknown', text: t.missing, figures: { taxon: plant.taxon ?? null }, rests_on: [], moves: [{ words: 'Name a taxon the plant library holds, or add this one to it.' }] });
      counts.unknown += 1;
      paintEach('unknown');
      continue;
    }
    const label = t.profile.names.label;
    const reading = light.readLight(t.profile);
    const readingFigure = { id: `${t.id}.taxon.site.aspect`, value: reading.accepts, unit: 'classes of light accepted', status: STANDING[reading.status] ?? null, their_status: reading.status, read: false, source: `${t.taxonFile}: "${reading.words}"` };
    const accepts = list(reading.accepts.map((c) => light.SUN_CLASS_WORDS[c]), 'or');

    // along what it grows on, and at its bed
    const placed = given.filter((x) => !x.missing);
    const parts = []; // [where words, hours, verdict]
    const words = [];
    // a plant whose route stops partway along its last support (plants[].stop_m) is read only as far as its stop
    const stopped = stoppedStretch(structure, timber, plant);
    const onRoute = (x, k) => {
      if (!stopped || x.id !== stopped.on) return true;
      const thing = things.get(x.id);
      const at = thing.places[k].along_m;
      return at >= stopped.from_m - thing.step / 2 - TINY_M && at <= stopped.to_m + thing.step / 2 + TINY_M;
    };
    if (placed.length) {
      const readings = placed.flatMap((x) => lightOf.get(x.id));
      const weights = placed.flatMap((x) => weightsOf(things.get(x.id)).map((w, k) => (onRoute(x, k) ? w : 0)));
      const over = meanOver(readings, weights);
      const v = verdictOf(reading, over.hours[summer]);
      parts.push({ where: `along ${list(placed.map((x) => (stopped && x.id === stopped.on ? `${x.id} as far as its stop` : x.id)))}`, light: over, verdict: v });
      words.push(FROM_VERDICT[v]);
      // paint: each place by the same rule
      for (const x of placed) {
        const thing = things.get(x.id);
        const letters = lightOf.get(x.id).map((r) => LETTER[FROM_VERDICT[verdictOf(reading, r.hours[summer])]]).join('');
        const was = paint[x.id]?.says;
        paint[x.id] = { step_m: r3(thing.step), says: was && was.length === letters.length ? [...letters].map((l, i) => LETTER[worst([l, was[i]].map((c) => Object.keys(LETTER).find((w) => LETTER[w] === c)))]).join('') : letters };
      }
    }
    if (bed) {
      const b = bedLight.get(bed.id);
      const v = verdictOf(reading, b.hours[summer]);
      parts.push({ where: `at its bed ${bed.id}`, light: b, verdict: v });
      words.push(FROM_VERDICT[v]);
    }
    const missing = [...given.filter((x) => x.missing).map((x) => x.missing), ...(bedMissing ? [bedMissing] : [])];
    if (missing.length) words.push('unknown');
    // a plant given nothing to grow on is read at its bed alone: nothing else is there to ask, so nothing is open for it
    const bedOnly = !placed.length && !missing.length && bed;
    if (!placed.length && !missing.length && !bed) missing.push('it is given nothing to grow on');
    if (!parts.length) words.push('unknown');
    const says = worst(words);

    // the season, as measures: the library's engine's own reading (sim/light.ts), over its growing months
    const model = t.model;
    const burst = model?.params?.['phenology.budburstDoy'];
    const end = model?.params?.['phenology.growthEndDoy'];
    const needed = light.lightNeeded(reading);
    const growing = isNum(burst?.value) && isNum(end?.value) ? light.MID_MONTH_DOY.map((d, m) => (d >= burst.value && d <= end.value ? m : -1)).filter((m) => m >= 0) : [];
    const seasonOf = (l) => (growing.length ? growing.reduce((s, m) => s + l.share[m], 0) / growing.length : null);
    const growthOf = (l) => (growing.length ? growing.reduce((s, m) => s + light.lightFactor(l.share[m], needed?.value ?? null), 0) / growing.length : null);

    const sentence = parts.map((p) => `${r1(p.light.hours[summer])} h ${p.where} (${light.SUN_CLASS_WORDS[light.sunClassOf(p.light.hours[summer])]})`);
    const hoursSaid = parts.length ? `${list(sentence)} of direct sun on a clear midsummer day with nothing in leaf` : '';
    const whereIs = (verdict) => list(parts.filter((p) => p.verdict === verdict).map((p) => p.where));
    const clauses = [];
    if (!reading.accepts.length) clauses.push('what its profile says about light cannot be read');
    else if (parts.length && parts.every((p) => p.verdict === 'within')) clauses.push(`its profile accepts ${accepts}`);
    else {
      if (parts.some((p) => p.verdict === 'less_sun')) clauses.push(`${whereIs('less_sun')} that is shadier than its profile accepts (${accepts}), and the library holds its growth back`);
      if (parts.some((p) => p.verdict === 'more_sun')) clauses.push(`${whereIs('more_sun')} that is sunnier than its profile accepts (${accepts}), and the library does not say what too much sun does${reading.fullSunOnlyIf ? `; its profile says "${reading.fullSunOnlyIf}"` : ''}`);
    }
    clauses.push(...missing);
    if (bedOnly) clauses.push('it is given nothing to grow on, so its bed alone is read');
    const text = `${label}: ${[hoursSaid, ...clauses].filter(Boolean).join('; ')}.`;

    const more = [reading.accepts.length
      ? `${label}'s profile, as the library reads its words on sun and shade (taxon.json site.aspect), accepts ${accepts}. That reading is the library's interpretation of published words: ${IN_WORDS[reading.status]}.`
      : `The library cannot read ${label}'s profile's words on sun and shade (taxon.json site.aspect), so it says nothing of what light it needs.`];
    for (const p of parts) {
      const season = seasonOf(p.light);
      const growth = growthOf(p.light);
      more.push(`${p.where[0].toUpperCase()}${p.where.slice(1)}: ${r1(p.light.hours[summer])} h of direct sun on a clear day in ${MONTHS[summer]}, of ${r1(g.possibleHours[summer])} h from sunrise to sunset; ${light.SUN_CLASS_WORDS[light.sunClassOf(p.light.hours[summer])]} by the RHS's classes.${season === null ? '' : ` Over its growing months (${MONTHS[growing[0]]} to ${MONTHS[growing.at(-1)]}) it has ${pct(season)} of an open site's light, and the library's engine would hold its growth to ${pct(growth)} of what its model gives.`}`);
    }
    if (stopped) more.push(`Its route is stopped ${stopped.at_m.toFixed(2)} m along ${stopped.on} from its start, ${stopped.short_m.toFixed(2)} m short of its end (plant --stop): the light along ${stopped.on} is read only as far as that.`);
    if (growing.length) {
      if (needed) more.push(said(`The light at which ${label}'s growth stops being held back, for a plant that accepts ${light.SUN_CLASS_WORDS[light.shadiestAccepted(reading)]} at its shadiest`, needed));
      more.push(`Its growing months are those of its growth model's budburst (day ${burst.value}, ${IN_WORDS[burst.status]}) to end of growth (day ${end.value}, ${IN_WORDS[end.status]}). None of this decides the word, which is the RHS's classes alone.`);
    } else {
      more.push(`The plant library has no growing months for ${label} (phenology.budburstDoy and phenology.growthEndDoy in its growth model), so nothing is said of its light over the season.`);
    }
    if (reading.floweringNeedsSun) more.push(`Its profile ties its flowers to sun; the library would hold the chance of a flower bud in proportion to the light lost (${said('the light at which that stops', M.floweringLightNeeded)})`);
    if (reading.aspects.length) more.push(`Its profile also names which way it should face (${list(reading.aspects, 'or')}); the library does not count that as light, and it is not judged here.`);

    const restsOn = parts.length ? [...placeFigures, ...classFigures, ...(reading.status === 'unknown' ? [] : [readingFigure]), ...(placed.length ? [cite('light.model.standOffM', M.standOffM)] : []), ...(bed ? [cite('light.model.stationHeightM', M.stationHeightM)] : [])] : [];
    const figures = {
      taxon: t.id,
      accepts: reading.accepts,
      midsummer_month: MONTHS[summer],
      latitude_deg: latitude,
      bearing_deg: bearingDeg,
      ...Object.fromEntries(parts.map((p) => [p.where.startsWith('at') ? 'bed' : 'along', { hours: r1(p.light.hours[summer]), class: light.sunClassOf(p.light.hours[summer]), verdict: p.verdict, season_share: seasonOf(p.light) === null ? null : r3(seasonOf(p.light)), growth: growthOf(p.light) === null ? null : r3(growthOf(p.light)) }])),
    };
    const moves = [];
    if (says === 'costs') moves.push({ words: `Move the timber that stands between it and the sun, or move ${label} to where the paint along what it grows on says fine.` });
    if (says === 'unknown' && missing.length) moves.push({ words: 'Give it a bed the structure has, and things to grow on with their points.' });
    notes.push({ check: LIGHT, about, says, text, more, figures, rests_on: restsOn, moves, ...(planting ? { phase: planting.id } : {}) });
    counts[says] += 1;
  }

  return done(book);
}

// --- run as a command ----------------------------------------------------------------------

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const folder = process.argv[2];
  if (!folder || process.argv.length > 3) {
    process.stderr.write('usage: node drawings-in-code/table/sun.mjs <working folder>\n');
    process.exit(2);
  }
  try {
    const began = performance.now();
    const out = await speak(resolve(folder));
    out.took_s = Math.round(performance.now() - began) / 1000;
    process.stdout.write(voiceLine(out)); // every character past ASCII escaped: any reader decodes it
  } catch (error) {
    process.stderr.write(`sun: ${error.message}\n`);
    process.exit(1);
  }
}

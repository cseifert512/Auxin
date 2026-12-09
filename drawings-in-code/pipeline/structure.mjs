// A structure folder (structure.json and centrelines.json, bower-blender/bower/structure.py) -> what the plant
// simulator reads: a Bower description and a planting plan.
//
//   import { readStructure, simulatorInputs } from './structure.mjs'
//
// The structure says what is built and what is meant to grow on it: its lines and cables, its beds, the plants in
// them, each living member (a stem the gardener leads along a line), its phases (growing seasons after planting) and
// its bonds (stems meant to grow together). This turns each into the simulator's words and adds nothing to the
// building:
//
//   a line              a member, its section the line's own; every line is primary timber
//   a cable             a cable, its diameter the structure's
//   a bed               a root station where it stands
//   a plant             a plant in its bed, going in with the length of stem its stock gives (`stock.lengthM`)
//   a living member     the plant's main stem, led along the line or cable it follows (`train.along`)
//   a bond, stem to stem   a bind at the middle of its two ends (`ends_m`), in its own three words, made in the phase
//                          its plan first holds it, on the day the plants go in for the first phase
//   a bond, stem to timber    nothing: the simulator has no join between a stem and timber (`notGrown` says why)
//
// The structure has no planting date. Phase years count growing seasons after planting, so the calendar year the
// plants go in is a stated assumption, given by whoever calls this (`plantingYear`), and every output says so.

import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const round = (v, places = 4) => Number(v.toFixed(places));
const mid = (a, b) => a.map((c, i) => round((c + b[i]) / 2));

/** The calendar year the plants go in, where nobody gives one: a stated assumption, not the structure's. */
export const PLANTING_YEAR_ASSUMED = 2027;

/** A structure folder, read. */
export function readStructure(folder) {
  const structure = JSON.parse(readFileSync(join(folder, 'structure.json'), 'utf8'));
  const centrelines = JSON.parse(readFileSync(join(folder, centrelinesFile(structure)), 'utf8'));
  if (structure.schema !== 'bower.structure/1') throw new Error(`${folder}: structure.json is ${structure.schema}, not bower.structure/1`);
  if (structure.units !== 'm' || structure.axes?.up !== '+Z' || structure.axes?.north !== '+Y') throw new Error(`${folder}: structure.json is not in metres with Z up and Y north`);
  if (centrelines.units !== 'm' || centrelines.axes?.up !== '+Z' || centrelines.axes?.north !== '+Y') throw new Error(`${folder}: centrelines.json is not in metres with Z up and Y north`);
  return { folder, structure, centrelines };
}
const centrelinesFile = (structure) => structure.timber?.file ?? 'centrelines.json';

/** Phase id -> its year, growing seasons after planting. */
export const phaseYears = (structure) => new Map((structure.phases ?? []).map((p) => [p.id, p.year]));

/**
 * Each bond in the simulator's terms: a stem-to-stem bond as the bind it becomes, or a stem-to-timber bond with why
 * it is not grown.
 */
export function bondsOf(structure) {
  const living = new Map((structure.living_members ?? []).map((m) => [m.id, m]));
  const years = phaseYears(structure);
  return (structure.bonds ?? []).map((bond) => {
    const ends = bond.joins ?? [];
    const lines = ends.filter((e) => e.line !== undefined);
    if (lines.length) {
      return {
        bond,
        grown: false,
        notGrown: `one end is ${lines.map((e) => `the line ${e.line}`).join(' and ')}, so this is a stem held to timber. The simulator joins stems to stems only: a stem to timber is "later" in the plant side's build order (Horti-code-ture/docs/LIVING_STRUCTURE_JOINS.md, "The techniques" and step 5), because it needs the timber in the simulator's network of wood, and a stem never knits to glulam. So it is not grown, and no state is predicted for it.`,
      };
    }
    const members = ends.map((e) => living.get(e.living));
    if (members.some((m) => !m)) throw new Error(`bond ${bond.id}: an end names a living member that is not in the structure`);
    const first = (bond.plan ?? [])[0];
    if (!first) throw new Error(`bond ${bond.id}: it has no plan`);
    if (!years.has(first.by)) throw new Error(`bond ${bond.id}: its plan names the phase ${first.by}, which is not in the structure`);
    if (!Array.isArray(bond.ends_m) || bond.ends_m.length !== 2) throw new Error(`bond ${bond.id}: it has no worked-out ends (ends_m); write the structure again at the table`);
    return { bond, grown: true, members, plants: members.map((m) => m.plant), at: mid(bond.ends_m[0], bond.ends_m[1]), madeIn: years.get(first.by) };
  });
}

/** The vertical field of view of a lens on a 35 mm frame (24 mm high), degrees: camera geometry, not a plant figure. */
const fovOf = (lensMm) => round((2 * Math.atan(12 / lensMm) * 180) / Math.PI, 1);

/** The Bower description: the lines, the cables, the beds and the views. Nothing is added to them. */
export function bowerOf({ structure, centrelines }) {
  const name = structure.name ?? 'structure';
  return {
    schemaVersion: 1,
    id: name,
    name: `the structure ${name}`,
    frame: 'x east, y north, z up, metres',
    members: centrelines.members.map((m) => ({
      id: m.id,
      tier: 'primary',
      role: m.family ?? m.role ?? 'line',
      section: { shape: 'rect', widthMm: round(m.width_m * 1000, 1), depthMm: round(m.depth_m * 1000, 1) },
      material: 'glulam',
      points: m.points_m.map((p) => p.map((c) => round(c))),
    })),
    ...(structure.cables?.length
      ? { cables: structure.cables.map((c) => ({ id: c.id, diameterMm: c.diameter_mm, ...(c.material ? { material: c.material } : {}), points: c.points_m.map((p) => p.map((v) => round(v))) })) }
      : {}),
    stations: (structure.beds ?? []).map((b) => ({ id: b.id, position: b.at_m.map((c) => round(c)), note: `the bed ${b.id} of ${name}` })),
    viewpoints: (structure.views ?? [])
      .filter((v) => v.projection === 'persp')
      .map((v) => ({ id: v.id, label: `${name}, the view ${v.id}`, eye: v.location_m, target: v.target_m, fovDeg: fovOf(v.lens_mm ?? 35) })),
  };
}

/** The day of the year perennials go in (`plantingOn`, Horti-code-ture packages/core/src/sim/planting.ts PLANTING_DAY). */
async function plantingDay(horti) {
  if (!horti) return '03-12';
  return horti.PLANTING_DAY;
}

/**
 * The planting plan. `plantingYear` is the stated assumption the phases are counted from. `horti` is the simulator's
 * planting module, for its planting day; without it, the day it plants perennials on.
 */
export async function plantingOf(read, { plantingYear = PLANTING_YEAR_ASSUMED, horti = null } = {}) {
  const { structure } = read;
  const living = structure.living_members ?? [];
  const notes = [];
  const plants = (structure.plants ?? []).map((p) => {
    const own = living.filter((m) => m.plant === p.id);
    for (const m of own) {
      if ((m.from_m ?? 0) > 1e-6 || m.to_m !== null) notes.push(`${m.id} runs from ${m.from_m} m to ${m.to_m ?? 'the end'} along ${m.along}: the simulator leads a stem along whole lines, from the plant's bed to the far end, so it is grown along the whole of ${m.along}`);
      if ((m.gap_m ?? 0) > 1e-6) notes.push(`${m.id} stands ${round(m.gap_m * 1000, 0)} mm off its face; the simulator lays a stem on the face, so the gap is not grown (the bond's place is the middle of its two ends)`);
      if (m.after) notes.push(`${m.id} grows on from ${m.after}: the simulator leads it on from the plant's bed, as the plant's main stem`);
    }
    const along = [...new Set(own.map((m) => m.along))];
    const length = p.stock?.length_m;
    if (p.stock?.diameter_mm) notes.push(`${p.id} goes in as stock ${p.stock.diameter_mm} mm thick: the simulator takes the stock's length and not its thickness, and thickens the stem from its own model from the day it goes in, so every thickness it predicts starts thinner than the stock`);
    if (p.cut && p.cut !== 'not_cut') notes.push(`${p.id} is to be ${p.cut}: the simulator has no such cut yet (Horti-code-ture/docs/LIVING_STRUCTURE_JOINS.md, step 5), so it is grown not cut`);
    return {
      plantId: p.id,
      taxonId: p.taxon,
      stationId: p.bed,
      ...(along.length ? { train: { along } } : {}),
      ...(typeof length === 'number' && length > 0 ? { stock: { lengthM: length } } : {}),
    };
  });
  const day = await plantingDay(horti);
  const binds = bondsOf(structure)
    .filter((b) => b.grown)
    .map((b) => ({
      id: b.bond.id,
      plants: b.plants,
      at: b.at,
      how: b.bond.how ?? 'crossed',
      heldBy: b.bond.held_by ?? 'tied',
      bark: b.bond.bark ?? 'left',
      year: plantingYear + b.madeIn,
      // held from the first phase: bound the day the plants go in; held from a later one, on the winter visit before it
      ...(b.madeIn === 0 ? { date: day } : {}),
    }));
  const plan = { schemaVersion: 1, name: `the plants of ${structure.name}, planted in ${plantingYear} (assumed)`, plants, ...(binds.length ? { binds } : {}) };
  return { plan, notes };
}

/** Both of the simulator's inputs for a structure folder. */
export async function simulatorInputs(folder, options = {}) {
  const read = readStructure(folder);
  const { plan, notes } = await plantingOf(read, options);
  return { read, bower: bowerOf(read), plan, notes, bonds: bondsOf(read.structure) };
}

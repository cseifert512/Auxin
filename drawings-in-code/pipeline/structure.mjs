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
//   a line              a member, its section the line's own, turned as the line's own depth axes turn it
//                       (`depth_axes`, one at each point: the member's `depthAxes`); every line is primary timber
//   a cable             a cable, its diameter the structure's
//   a bed               a root station where it stands
//   a plant             a plant in its bed, going in with the length of stem its stock gives (`stock.lengthM`) and,
//                       where the stock's diameter is given, that diameter at its foot, with its standing
//                       (`stock.diameterMm`)
//   a living member     the plant's main stem, led along the line or cable it follows (`train.along`), on the face of
//                       the line its `side` names (`train.faceToward`, the way that face looks at the middle of the
//                       line, from the line's own depth axis) and held its `gap_m` off it (`train.offFaceM`)
//   a bond, stem to stem   a bind at the middle of its two ends (`ends_m`), in its own three words, made in the phase
//                          its plan first holds it, on the day the plants go in for the first phase
//   a bond, stem to timber    nothing: the simulator has no join between a stem and timber (`notGrown` says why)
//
// What the simulator does not take (how far apart a stem is tied, how old its stock is, how big a bed is, a cut it
// has no way to make) is said in the notes, one for each, so that a report can list it.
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

/** Whether a line says how its section is turned at each of its points (`depth_axes`, one for one). */
const turnGiven = (m) => Array.isArray(m.depth_axes) && m.depth_axes.length === m.points_m.length;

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
      ...(turnGiven(m) ? { depthAxes: m.depth_axes.map((a) => a.map((c) => round(c))) } : {}),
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

/**
 * The way the face of a line that a living member's `side` names looks, at the middle of the line: the line's own depth
 * axis there, or its width axis (depth x tangent: bower-blender's section frame has width x depth = tangent), signed.
 * Null where the line gives no depth axis or the side is not one of the four.
 */
export function faceOf(centrelines, lineId, side) {
  const m = centrelines.members.find((x) => x.id === lineId);
  const [way, sign] = { 'depth+': ['depth', 1], 'depth-': ['depth', -1], 'width+': ['width', 1], 'width-': ['width', -1] }[side] ?? [];
  if (!m || !way || !m.depth_axes?.length || m.points_m.length < 2) return null;
  const i = Math.min(m.points_m.length - 2, Math.floor((m.points_m.length - 1) / 2));
  const d = m.depth_axes[Math.min(i, m.depth_axes.length - 1)];
  const t = m.points_m[i + 1].map((c, k) => c - m.points_m[i][k]);
  const n = Math.hypot(...t);
  const tu = t.map((c) => c / n);
  const w = [d[1] * tu[2] - d[2] * tu[1], d[2] * tu[0] - d[0] * tu[2], d[0] * tu[1] - d[1] * tu[0]];
  return (way === 'depth' ? d : w).map((c) => round(sign * c));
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
  const { structure, centrelines } = read;
  const living = structure.living_members ?? [];
  const notes = [];
  const plants = (structure.plants ?? []).map((p) => {
    const own = living.filter((m) => m.plant === p.id);
    for (const m of own) {
      if ((m.from_m ?? 0) > 1e-6 || m.to_m !== null) notes.push(`${m.id} runs from ${m.from_m} m to ${m.to_m ?? 'the end'} along ${m.along}: the simulator leads a stem along whole lines, from the plant's bed to the far end, so it is grown along the whole of ${m.along}`);
      if (m.after) notes.push(`${m.id} grows on from ${m.after}: the simulator leads it on from the plant's bed, as the plant's main stem`);
      if (m.tie_every_m > 0) notes.push(`${m.id} is tied every ${m.tie_every_m} m: the simulator takes no spacing of ties, and holds a stem it is given to lead along ${m.along} to it all the way, as trained by the gardener`);
    }
    const along = [...new Set(own.map((m) => m.along))];
    // the side and the gap: the simulator holds every main stem of a plant the same way, so a plant's members must agree
    const onLines = own.filter((m) => m.side && centrelines.members.some((x) => x.id === m.along));
    const faces = onLines.map((m) => ({ m, to: faceOf(centrelines, m.along, m.side) }));
    for (const { m, to } of faces) if (!to) notes.push(`${m.id} lies on the ${m.side} face of ${m.along}, which gives no depth axis to find that face by: the simulator lays it on the face with most room`);
    const sides = [...new Set(faces.filter((f) => f.to).map((f) => f.to.join(',')))];
    const gaps = [...new Set(onLines.map((m) => m.gap_m ?? 0))];
    if (sides.length > 1) notes.push(`${p.id}'s living members lie on different sides of their lines (${onLines.map((m) => `${m.id} ${m.side}`).join(', ')}); the simulator lays every main stem of a plant on one side, so it is grown on the side of ${onLines[0].id}`);
    if (gaps.length > 1) notes.push(`${p.id}'s living members stand different gaps off their faces (${onLines.map((m) => `${m.id} ${round((m.gap_m ?? 0) * 1000, 0)} mm`).join(', ')}); the simulator holds every main stem of a plant the same gap off, so it is grown at the gap of ${onLines[0].id}`);
    const faceToward = faces.find((f) => f.to)?.to ?? null;
    const offFaceM = onLines.length ? (onLines[0].gap_m ?? 0) : 0;
    const length = p.stock?.length_m;
    const diameter = p.stock?.diameter_mm;
    if (diameter && p.stock?.standing?.status !== 'given') notes.push(`${p.id} goes in as stock ${diameter} mm thick, but the structure does not give that as given (its standing is ${p.stock?.standing?.status ?? 'not said'}): the simulator is handed only what the design gives, so it starts the stem as thin as a growing tip`);
    const stockDiameter = diameter && p.stock?.standing?.status === 'given' ? { value: diameter, unit: 'mm', status: 'given', source: p.stock.standing.source ?? 'the structure' } : null;
    if (p.stock?.age_years) notes.push(`${p.id} goes in as stock ${p.stock.age_years} years old: the simulator takes the stock's length and diameter, not its age`);
    if (p.cut && p.cut !== 'not_cut') notes.push(`${p.id} is to be ${p.cut}: the simulator has no such cut yet (Horti-code-ture/docs/LIVING_STRUCTURE_JOINS.md, step 5), so it is grown not cut`);
    return {
      plantId: p.id,
      taxonId: p.taxon,
      stationId: p.bed,
      ...(along.length ? { train: { along, ...(faceToward ? { faceToward } : {}), ...(offFaceM > 0 ? { offFaceM } : {}) } } : {}),
      ...(typeof length === 'number' && length > 0 ? { stock: { lengthM: length, ...(stockDiameter ? { diameterMm: stockDiameter } : {}) } } : {}),
    };
  });
  for (const b of structure.beds ?? []) {
    const size = [b.radius_m ? `${round(b.radius_m * 2, 2)} m across` : null, b.depth_m ? `${b.depth_m} m deep` : null].filter(Boolean);
    if (size.length) notes.push(`${b.id} is ${size.join(' and ')}: the simulator takes where a bed is and not its size, and holds the soil a plant has as unknown`);
  }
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

/**
 * Lines the simulator is not told how to turn: a rectangular section that gives no depth axis at each of its points.
 * The simulator turns such a section by its own rule (Horti-code-ture packages/core/src/sim/stem-path.ts, `frames`):
 * its depth up, square to the line, for a line read from a file. A line that gives its depth axes is handed them
 * (`bowerOf`), and is turned as the structure has it.
 */
export function sectionNotes({ centrelines }) {
  const mm = (v) => round(v * 1000, 0);
  return centrelines.members
    .filter((m) => m.width_m && m.depth_m && Math.abs(m.width_m - m.depth_m) > 1e-6 && !turnGiven(m))
    .map((m) => `${m.id} is ${mm(m.width_m)} by ${mm(m.depth_m)} mm and gives no depth axis at each of its points, so the simulator is not told how it is turned, and turns its depth up, square to the line: the faces a stem lies on may not be where the structure has them`);
}

/** Both of the simulator's inputs for a structure folder. */
export async function simulatorInputs(folder, options = {}) {
  const read = readStructure(folder);
  const { plan, notes } = await plantingOf(read, options);
  return { read, bower: bowerOf(read), plan, notes: [...sectionNotes(read), ...notes], bonds: bondsOf(read.structure) };
}

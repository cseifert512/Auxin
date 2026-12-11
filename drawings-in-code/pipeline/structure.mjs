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
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const round = (v, places = 4) => Number(v.toFixed(places));
/**
 * A place along a line that is never past the line's end: rounded DOWN to the millimetre. Rounded to the nearest, the
 * far end of a line 0.68705 m long was written as 0.6871 m, and the simulator rightly refused the plan as tied off the
 * member (planting.ts checkLeads allows a thousandth of a millimetre). A millimetre short of the end is nothing to a plant.
 */
const down = (v, places = 3) => Math.floor(v * 10 ** places + 1e-9) / 10 ** places;
/** A polyline's length, m, as the sum of its pieces: how the simulator measures a line it is handed as points. */
const lengthOf = (points) => points.slice(1).reduce((sum, q, i) => sum + Math.hypot(q[0] - points[i][0], q[1] - points[i][1], q[2] - points[i][2]), 0);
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

// ---- leads: a stool's stems led from the bed to the lines they are tied to --------------------------------------

/** The point `s` m along a polyline from its first point (clamped to its ends), and the polyline's length. */
export function pointAlong(points, s) {
  let gone = 0;
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1];
    const b = points[i];
    const len = Math.hypot(...b.map((c, k) => c - a[k]));
    if (gone + len >= s && len > 0) return a.map((c, k) => c + ((b[k] - c) * (s - gone)) / len);
    gone += len;
  }
  return points.at(-1);
}

/**
 * How long a stem's lead is, m: straight from its bed to the place `fromM` along its first line's centre line, from
 * the line's first point. The plant library's own measure of a lead's free stretch (Horti-code-ture
 * packages/core/src/sim/planting.ts `leadFreeM`), so that what the conversion hands the simulator and what the plants'
 * voice says of a lead are one figure. A figure of the design.
 */
export function leadFreeM(bedAt, linePoints, fromM) {
  const at = pointAlong(linePoints, fromM);
  return Math.hypot(...at.map((c, k) => c - bedAt[k]));
}

/**
 * A living member's chain, root first: the members it grows on from (`after`), then itself. A chain is one stem, led
 * from the bed to its root member's line and tied on along each member in turn. Null where `after` names no member or
 * goes round in a ring.
 */
export function chainOf(member, byId) {
  const chain = [member];
  for (let at = member; at.after; ) {
    const next = byId.get(at.after);
    if (!next || chain.includes(next)) return null;
    chain.unshift(next);
    at = next;
  }
  return chain;
}

/**
 * A plant's leads, as the simulator's planting plan takes them (`train.leads`): one for each stem the structure leads
 * from the bed, that is each living member that grows on from none (`after`), with the lines of its chain in the
 * stem's order (`along`), and where on its first line it is first tied (`fromM`, the member's `from_m`, which counts
 * from the line's first point as the simulator's does). Stems led the same way are one lead with `stems` > 1. Each
 * carries what the conversion's notes and the plants' voice need beside: the members, and the free stretch (`freeM`).
 */
export function leadsOf(structure, centrelines, plantId) {
  const living = structure.living_members ?? [];
  const byId = new Map(living.map((m) => [m.id, m]));
  const plant = (structure.plants ?? []).find((p) => p.id === plantId);
  const bed = (structure.beds ?? []).find((b) => b.id === plant?.bed);
  const lines = new Map([...(centrelines.members ?? []), ...(structure.cables ?? [])].map((l) => [l.id, l]));
  const leads = [];
  for (const m of living.filter((x) => x.plant === plantId && !(x.after && byId.get(x.after)?.plant === plantId))) {
    // the stems that grow on from this one, in order: each member whose after is the last of the chain so far
    const chain = [m];
    for (let next = living.find((x) => x.after === m.id); next && !chain.includes(next); next = living.find((x) => x.after === chain.at(-1).id)) chain.push(next);
    const along = chain.map((x) => x.along);
    const line = lines.get(m.along);
    const fromM = line?.points_m ? Math.min(round(m.from_m ?? 0), down(lengthOf(line.points_m))) : round(m.from_m ?? 0); // never past the line's end
    const freeM = bed?.at_m && line?.points_m ? leadFreeM(bed.at_m, line.points_m, fromM) : null;
    const same = leads.find((l) => l.along.join() === along.join() && l.fromM === fromM);
    if (same) {
      same.stems += 1;
      same.members.push(...chain.map((x) => x.id));
      same.chains.push(chain.map((x) => x.id));
    } else leads.push({ along, fromM, stems: 1, members: chain.map((x) => x.id), chains: [chain.map((x) => x.id)], freeM });
  }
  return leads;
}

/**
 * A plant's led stems, as the simulator numbers them: lead i in the order the conversion writes `train.leads`, stem k
 * in the order its stems come in that lead, both from 0 (join-sensitivity.ts `foot[].stems`, engine `axis.led`), each
 * with the living members of its chain. The one map both ways between a simulator's stem and our members:
 * `.find((x) => x.members.includes(id))` for a member's stem, `.find((x) => x.lead === i && x.stem === k)` for a stem's
 * members. Empty for a plant the conversion does not lead (one stem on its bed's line).
 */
export function stemsOf(structure, centrelines, plantId) {
  const leads = leadsOf(structure, centrelines, plantId);
  if (leads.length < 2) return [];
  return leads.flatMap((l, i) => l.chains.map((members, k) => ({ lead: i, stem: k, members })));
}

/**
 * A living member's lead, m, as the plants' voice says it: for a stem of a stool led to several lines, the lead the
 * conversion writes for it (`leadsOf`, the simulator's own measure, to its line's centre); for a plant with one stem,
 * which the conversion leads up from where its bed meets its line (`train.along`) and gives no lead figure, straight
 * from the bed to the stem's own first point, as before. Null where the member or its bed has no place.
 * (A plant with one stem on a line its bed does not lead on to is given a lead by the conversion only where the
 * simulator's reading of the building is to hand; the voice, which reads without it, keeps the stem's own measure.)
 */
export function stemLeadM(structure, centrelines, member) {
  const byId = new Map((structure.living_members ?? []).map((m) => [m.id, m]));
  const chain = chainOf(member, byId);
  if (!chain) return null;
  const leads = leadsOf(structure, centrelines, member.plant);
  if (leads.length > 1) return leads.find((l) => l.members.includes(member.id))?.freeM ?? null;
  const plant = (structure.plants ?? []).find((p) => p.id === member.plant);
  const bed = (structure.beds ?? []).find((b) => b.id === plant?.bed);
  const first = chain[0].points_m?.[0];
  return bed?.at_m && first ? Math.hypot(...first.map((c, k) => c - bed.at_m[k])) : null;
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
export async function plantingOf(read, { plantingYear = PLANTING_YEAR_ASSUMED, horti = null, entryLines = null } = {}) {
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
    const sidesNote = sides.length > 1 ? (`${p.id}'s living members lie on different sides of their lines (${onLines.map((m) => `${m.id} ${m.side}`).join(', ')}); the simulator lays every main stem of a plant on one side, so it is grown on the side of ${onLines[0].id}`) : null;
    if (gaps.length > 1) notes.push(`${p.id}'s living members stand different gaps off their faces (${onLines.map((m) => `${m.id} ${round((m.gap_m ?? 0) * 1000, 0)} mm`).join(', ')}); the simulator holds every main stem of a plant the same gap off, so it is grown at the gap of ${onLines[0].id}`);
    const faceToward = faces.find((f) => f.to)?.to ?? null;
    const offFaceM = onLines.length ? (onLines[0].gap_m ?? 0) : 0;
    const length = p.stock?.length_m;
    const diameter = p.stock?.diameter_mm;
    if (diameter && p.stock?.standing?.status !== 'given') notes.push(`${p.id} goes in as stock ${diameter} mm thick, but the structure does not give that as given (its standing is ${p.stock?.standing?.status ?? 'not said'}): the simulator is handed only what the design gives, so it starts the stem as thin as a growing tip`);
    const stockDiameter = diameter && p.stock?.standing?.status === 'given' ? { value: diameter, unit: 'mm', status: 'given', source: p.stock.standing.source ?? 'the structure' } : null;
    if (p.stock?.age_years) notes.push(`${p.id} goes in as stock ${p.stock.age_years} years old: the simulator takes the stock's length and diameter, not its age`);
    if (p.cut && p.cut !== 'not_cut') notes.push(`${p.id} is to be ${p.cut}: the simulator has no such cut yet (Horti-code-ture/docs/LIVING_STRUCTURE_JOINS.md, step 5), so it is grown not cut`);
    // leads: where the stems are on more than one line, or on a line the bed does not lead on to, each stem is led
    // from the bed to where it is first tied (train.leads), as a grower leads a stool's rods across open ground
    const leads = along.length ? leadsOf(structure, centrelines, p.id) : [];
    const entry = entryLines?.get(p.bed) ?? null;
    const useLeads = leads.length > 1 || (leads.length === 1 && entry !== null && !entry.has(leads[0].along[0]));
    if (useLeads) {
      const inLeads = new Set(leads.flatMap((l) => l.members));
      const left = own.filter((m) => !inLeads.has(m.id));
      if (left.length) notes.push(`${left.map((m) => m.id).join(', ')} grow${left.length === 1 ? 's' : ''} on from a member another stem already grows on from: the simulator leads one stem along a chain, so ${left.length === 1 ? 'it is' : 'they are'} not grown`);
      for (const l of leads) notes.push(`${l.members.join(', ')}: ${l.stems > 1 ? `${l.stems} stems are` : 'a stem is'} led ${round(l.freeM ?? 0, 2)} m from ${p.bed} to ${l.fromM} m along ${l.along[0]}, then tied along ${l.along.join(', ')}: the lead is the stem's own, grown free, and nothing is added to the building for it`);
    }
    // with leads, the stems lie on the face that looks most nearly the way of all their faces (the simulator holds
    // every main stem of a plant to one way); a stem whose own face looks less than 45 degrees that way may be laid on another
    let leadFace = faceToward;
    if (useLeads && faces.filter((f) => f.to).length > 1) {
      const sum = faces.filter((f) => f.to).reduce((s, f) => s.map((c, k) => c + f.to[k]), [0, 0, 0]);
      const n = Math.hypot(...sum);
      if (n > 1e-9) {
        leadFace = sum.map((c) => round(c / n));
        for (const { m, to } of faces.filter((f) => f.to)) {
          const dot = to.reduce((s, c, k) => s + c * leadFace[k], 0) / Math.hypot(...to);
          if (dot < Math.SQRT1_2) notes.push(`${m.id}'s face (${m.side} of ${m.along}) looks ${round((Math.acos(Math.min(1, dot)) * 180) / Math.PI, 0)} degrees off the way all ${p.id}'s stems are laid: the simulator may lay it on another face of ${m.along}`);
        }
      }
    }
    if (sidesNote && !useLeads) notes.push(sidesNote);
    const train = useLeads
      ? { leads: leads.map((l) => ({ along: l.along, fromM: l.fromM, ...(l.stems > 1 ? { stems: l.stems } : {}) })), ...(leadFace ? { faceToward: leadFace } : {}), ...(offFaceM > 0 ? { offFaceM } : {}) }
      : { along, ...(faceToward ? { faceToward } : {}), ...(offFaceM > 0 ? { offFaceM } : {}) };
    const route = own.length ? null : climberRoute(structure, centrelines, p, entry, notes);
    return {
      plantId: p.id,
      taxonId: p.taxon,
      stationId: p.bed,
      ...(along.length ? { train } : route ? { train: route } : {}),
      ...(typeof length === 'number' && length > 0 ? { stock: { lengthM: length, ...(stockDiameter ? { diameterMm: stockDiameter } : {}) } } : {}),
    };
  });
  // timber that leaves: the simulator's structure stands whole for the whole run
  const lineDates = structure.lines && typeof structure.lines === 'object' ? structure.lines : {};
  for (const [id, l] of Object.entries(lineDates)) {
    const ph = l?.phases ?? {};
    if (ph.until || ph.from) notes.push(`${id} ${[ph.from ? `comes in at ${ph.from}` : null, ph.until ? `is taken out after ${ph.until}` : null].filter(Boolean).join(' and ')}: the simulator's structure stands whole for the whole run, so ${id} is there from planting to the end, and nothing is grown as if it had gone`);
  }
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
 * A climber's route (`climbs`: cables and lines of the structure, in the order it climbs them) as the simulator leads a
 * plant: along them from where its bed meets the structure (`train.along`) where the bed leads on to the first; else
 * as a lead, its stem grown free from the bed to the end of the first nearer the bed and led on from there
 * (`train.leads`, the library's own measure of the free stretch). Null, with a note, where the route names nothing the
 * structure has. Without it the simulator grows a climber up whatever its bed leads on to, whatever the design gives it.
 */
export function climberRoute(structure, centrelines, p, entry, notes) {
  const climbs = Array.isArray(p.climbs) ? p.climbs : [];
  if (!climbs.length) return null;
  const cables = new Map((structure.cables ?? []).map((c) => [c.id, c]));
  const lines = new Map(centrelines.members.map((m) => [m.id, m]));
  const unknown = climbs.filter((id) => !cables.has(id) && !lines.has(id));
  if (unknown.length) {
    notes.push(`${p.id} is given ${unknown.join(', ')} to climb, which the structure has no cable or line called: the simulator is given no route for it, and grows it up whatever its bed leads on to`);
    return null;
  }
  const along = climbs.map((id) => (cables.has(id) ? `cable.${id}` : id));
  if (typeof p.stop_m === 'number') notes.push(`${p.id}'s route is stopped ${p.stop_m} m along ${climbs.at(-1)} (plant --stop): the simulator takes no stop, and leads the stem on to the far end of ${climbs.at(-1)}, so its grown cover of ${climbs.at(-1)} may run past the stop`);
  if (entry === null || entry.has(climbs[0])) return { along };
  const first = cables.get(climbs[0])?.points_m ?? lines.get(climbs[0]).points_m;
  const bed = (structure.beds ?? []).find((b) => b.id === p.bed)?.at_m;
  const d = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  let len = 0;
  for (let i = 1; i < first.length; i++) len += d(first[i - 1], first[i]);
  const fromEnd = bed && d(bed, first.at(-1)) < d(bed, first[0]);
  // where the stem meets its first support at its last point, the simulator leads it from there back along it: it
  // leads a tied stem towards the end of its chain farthest from the place it is tied (engine.ts leadWay), so it is
  // handed the place and nothing else. (Until 10 Dec 2026 a note here said it was led along none of it; a growth
  // measured its cover and it is led along all of it.)
  notes.push(`${p.id}'s bed ${p.bed} does not lead on to ${climbs[0]}: its stem is grown free from the bed to ${fromEnd ? `the end of ${climbs[0]} (its last point), tied there and led back along ${climbs.join(', ')}` : `the start of ${climbs[0]}, then led along ${climbs.join(', ')}`}`);
  return { leads: [{ along, fromM: fromEnd ? down(len) : 0 }] }; // the far end, never past it (see down)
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
  const bower = bowerOf(read);
  const entryLines = options.description ? entryLinesOf(options.description, bower) : null;
  const { plan, notes } = await plantingOf(read, { ...options, entryLines });
  // where the simulator will not lead a climber on from one support of its chain to the next: a note each, and the
  // figures, by plant, for the growth step to carry into bonds.json's cover
  const slack = joinSlackOf(bower, options.horti);
  const unled = {};
  for (const p of read.structure.plants ?? []) {
    const gaps = chainGaps(read.structure, read.centrelines, p, slack).filter((g) => g.not_led);
    if (!gaps.length) continue;
    unled[p.id] = gaps.map(({ after, onto, gap_m, joins_within_m }) => ({ after, onto, gap_m, joins_within_m }));
    for (const g of gaps) notes.push(`${p.id} is given ${g.onto} after ${g.after}, ${mmOf(g.gap_m)} apart at their nearest: the simulator joins supports only where they touch (${mmOf(g.joins_within_m)} for these two, ${slack.words}), so it leads ${p.id} no further than ${g.after}; a gardener ties across such a gap`);
  }
  return { read, bower, plan, notes: [...sectionNotes(read), ...notes], bonds: bondsOf(read.structure), ...(Object.keys(unled).length ? { unled } : {}) };
}

const mmOf = (m) => `${Math.round(m * 1000)} mm`;
const here = dirname(fileURLToPath(import.meta.url));

/**
 * The slack the simulator adds when it joins two elements of a structure where their bodies touch: the description's
 * own joinToleranceM where the conversion gives one, else the default written in the simulator's own reader
 * (Horti-code-ture packages/core/src/bower/description.ts, `joinToleranceM ?? <m>`), read from that file, not typed
 * here. { value, words }; value null where neither can be read.
 */
export function joinSlackOf(bower, horti = process.env.HORTI_DIR ?? resolve(here, '../../Horti-code-ture')) {
  if (typeof bower?.joinToleranceM === 'number') return { value: bower.joinToleranceM, words: `the ${bower.joinToleranceM} m slack the conversion gives it` };
  try {
    const src = readFileSync(join(horti, 'packages', 'core', 'src', 'bower', 'description.ts'), 'utf8');
    const v = Number(/joinToleranceM\s*\?\?\s*([0-9.]+)/.exec(src)?.[1]);
    if (Number.isFinite(v)) return { value: v, words: `each one's half thickness and the simulator's own slack of ${v} m, bower/description.ts` };
  } catch { /* no library beside this one */ }
  return { value: null, words: "the simulator's slack not read" };
}

/** The nearest two points of segments ab and cd, as their distance (clamped to both segments). Exported for the plants' voice, which strings a span to touch a wire by it. */
export function segGap(a, b, c, d) {
  const sub = (x, y) => x.map((v, k) => v - y[k]);
  const dot = (x, y) => x.reduce((s, v, k) => s + v * y[k], 0);
  const u = sub(b, a);
  const v = sub(d, c);
  const w = sub(a, c);
  const [A, B, C, D, E] = [dot(u, u), dot(u, v), dot(v, v), dot(u, w), dot(v, w)];
  const den = A * C - B * B;
  let s = den > 1e-12 ? Math.min(Math.max((B * E - C * D) / den, 0), 1) : 0;
  let t = C > 1e-12 ? Math.min(Math.max((B * s + E) / C, 0), 1) : 0;
  s = A > 1e-12 ? Math.min(Math.max((B * t - D) / A, 0), 1) : 0;
  const p = a.map((x, k) => x + u[k] * s);
  const q = c.map((x, k) => x + v[k] * t);
  return Math.hypot(...sub(p, q));
}

/**
 * Each step of a climber's chain (`climbs`, in order) from one support to the next: how far apart the two pass at their
 * nearest (centre line to centre line, m), and within what distance the simulator joins them (each one's half thickness,
 * a cable's half diameter or half a line's larger side, and its slack: bower/description.ts). `not_led` where they pass
 * farther apart than that: the simulator's way along a chain goes only through supports it has joined (engine.ts
 * wayAlong), so it leads the plant no further than `after`. [{ after, onto, gap_m, joins_within_m, not_led }].
 */
export function chainGaps(structure, centrelines, plant, slack) {
  const climbs = Array.isArray(plant?.climbs) ? plant.climbs : [];
  const cables = new Map((structure.cables ?? []).map((c) => [c.id, c]));
  const lines = new Map((centrelines?.members ?? []).map((m) => [m.id, m]));
  const shape = (id) => {
    const c = cables.get(id);
    if (c) return Array.isArray(c.points_m) && typeof c.diameter_mm === 'number' ? { points: c.points_m, half: c.diameter_mm / 2000 } : null;
    const l = lines.get(id);
    return l && Array.isArray(l.points_m) && typeof l.width_m === 'number' && typeof l.depth_m === 'number' ? { points: l.points_m, half: Math.max(l.width_m, l.depth_m) / 2 } : null;
  };
  const out = [];
  for (let i = 1; i < climbs.length; i++) {
    const [a, b] = [shape(climbs[i - 1]), shape(climbs[i])];
    if (!a || !b || a.points.length < 2 || b.points.length < 2 || typeof slack?.value !== 'number') continue;
    let gap = Infinity;
    for (let j = 1; j < a.points.length; j++) for (let k = 1; k < b.points.length; k++) gap = Math.min(gap, segGap(a.points[j - 1], a.points[j], b.points[k - 1], b.points[k]));
    const within = a.half + b.half + slack.value;
    out.push({ after: climbs[i - 1], onto: climbs[i], gap_m: round(gap, 3), joins_within_m: round(within, 3), not_led: gap > within + 1e-9 });
  }
  return out;
}

/**
 * For each bed, the lines its station leads on to as the simulator reads the structure (`description`, Horti-code-ture
 * packages/core/src/bower/description.ts: a station is led on to its nearest joint or member end): a cable by its own
 * id. A plant whose one stem is on another line is given a lead.
 */
export function entryLinesOf(description, bowerJson) {
  const { bower } = description.readBower(bowerJson, `${bowerJson.id} (converted, to find where each bed leads)`);
  return new Map(bower.rootStations.map((s) => [s.id, new Set(s.entryNodeIds.flatMap((n) => bower.graph.edgesAt(n).map((e) => e.host.id.replace(/^cable\./, ''))))]));
}

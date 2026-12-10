// Containers: soil hung on the structure above the ground, so plants can be added at height, and taken off once those
// plants have joined the ones below (docs/brief.md). Read here from structure.json's `containers` (and the water
// `routes` that serve them), as the table writes them:
//   "containers": [{"id": "C1", "on": {"line": "P2", "at_m": 3.1, "side": "width+"}, "volume_l": 60, "size_mm": [w, d, h],
//                   "from": "y0", "until": "y5", "until_bond": "BD.2"}]
//   (or "on": {"block": "house", "point": [x, y, z]}; "side" only where one is given)
//   "routes": [{"id": "R1", "what": "water", "serves": ["C1"], ...}]: a route's "serves" is the one place watering is said
// A plant's `bed` may name a container: its route then starts there, at the container's height.
// This file knows nothing of plants' biology: where a container is, when it is there, what waters it, and what a plant in
// it lives on once it is off. The plants' voice (plants.mjs) asks the questions.

const isNum = (x) => typeof x === 'number' && Number.isFinite(x);
const isPoint = (p) => Array.isArray(p) && p.length === 3 && p.every(isNum);
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const r3 = (x) => Math.round(x * 1000) / 1000;

export function containersOf(structure) {
  return (Array.isArray(structure.containers) ? structure.containers : []).filter((c) => c && typeof c.id === 'string');
}

export function waterRoutesOf(structure) {
  return (Array.isArray(structure.routes) ? structure.routes : []).filter((r) => r && typeof r.id === 'string' && r.what === 'water');
}

/** The point `at` metres along a polyline, measured along its points; null past either end. */
export function pointAlong(points, at) {
  if (!Array.isArray(points) || points.length < 2 || !isNum(at) || at < -1e-9) return null;
  let run = 0;
  for (let i = 1; i < points.length; i++) {
    const d = dist(points[i - 1], points[i]);
    if (run + d >= at - 1e-9) {
      const f = d > 0 ? Math.max(0, Math.min(1, (at - run) / d)) : 0;
      return points[i - 1].map((v, k) => r3(v + (points[i][k] - v) * f));
    }
    run += d;
  }
  return null;
}

/**
 * The outward way of a line's face at the point nearest `at` metres along it, from its own depth axes (centrelines.json
 * depth_axes; the width axis is depth x tangent, as the building's section frame has width x depth = tangent).
 * Null where the line gives no depth axes or the side is not one of the four.
 */
export function faceAt(member, at, side) {
  const [way, sign] = { 'depth+': ['depth', 1], 'depth-': ['depth', -1], 'width+': ['width', 1], 'width-': ['width', -1] }[side] ?? [];
  const pts = member?.points_m;
  if (!way || !Array.isArray(pts) || pts.length < 2 || !Array.isArray(member.depth_axes) || !member.depth_axes.length) return null;
  let run = 0;
  let i = 0;
  for (; i < pts.length - 2; i++) {
    const d = dist(pts[i], pts[i + 1]);
    if (run + d >= at) break;
    run += d;
  }
  const d = member.depth_axes[Math.min(i, member.depth_axes.length - 1)];
  const t = pts[i + 1].map((c, k) => c - pts[i][k]);
  const n = Math.hypot(...t) || 1;
  const tu = t.map((c) => c / n);
  const w = [d[1] * tu[2] - d[2] * tu[1], d[2] * tu[0] - d[0] * tu[2], d[0] * tu[1] - d[1] * tu[0]];
  return (way === 'depth' ? d : w).map((c) => sign * c);
}

/**
 * Each container as a bed a plant may be given: { id, at_m, container, on, side, off_m, placed, missing }. On a line,
 * its place is at_m along that line's centre, moved out on the face `side` names by half the line's section that way
 * and half the container's own depth (size_mm, its second figure), where it is given; with no side, the centre line
 * itself, and `placed` says so. On a block, the point given. `missing` says why there is no place.
 */
export function containerBeds(structure, things, centrelines = null) {
  const members = new Map((centrelines?.members ?? []).map((m) => [m.id, m]));
  return containersOf(structure).map((c) => {
    const on = c.on && typeof c.on === 'object' ? c.on : {};
    const side = typeof on.side === 'string' ? on.side : null;
    if (typeof on.block === 'string') {
      const ok = isPoint(on.point);
      return { id: c.id, at_m: ok ? on.point.map(r3) : null, container: c, on: on.block, side: null, off_m: 0, placed: ok ? `at the point given on ${on.block}` : null, missing: ok ? null : `container "${c.id}" hangs on ${on.block} at no point given (on.point)` };
    }
    const what = typeof on.line === 'string' ? on.line : typeof on.cable === 'string' ? on.cable : null;
    const s = what ? things.get(what) : null;
    let missing = null;
    let at = null;
    let off = 0;
    let placed = null;
    if (!what) missing = `container "${c.id}" does not say what it hangs on (on.line)`;
    else if (!s?.points) missing = `container "${c.id}" hangs on "${what}", which is not a line or a cable of the structure with points`;
    else if (!isNum(on.at_m)) missing = `container "${c.id}" does not say how far along ${what} it hangs (on.at_m)`;
    else {
      at = pointAlong(s.points, on.at_m);
      if (!at) missing = `container "${c.id}" hangs ${on.at_m} m along ${what}, which is past its end`;
      else if (!side) placed = `on ${what}'s centre line, ${on.at_m} m along (no side is given)`;
      else {
        const m = members.get(what);
        const face = faceAt(m, on.at_m, side);
        const half = side.startsWith('width') ? m?.width_m : m?.depth_m;
        const deep = Array.isArray(c.size_mm) && isNum(c.size_mm[1]) ? c.size_mm[1] / 1000 : null;
        if (!face || !isNum(half)) placed = `on ${what}'s centre line, ${on.at_m} m along: the line gives no ${face ? 'section' : 'turn of its faces'} to move it out to its ${side} face by`;
        else {
          off = half / 2 + (deep ?? 0) / 2;
          at = at.map((v, k) => r3(v + face[k] * off));
          placed = `on ${what}'s ${side} face, ${on.at_m} m along: ${r3(off)} m out from its centre line, half its section${deep === null ? ' (the depth of the container is not given, so not counted)' : ' and half the depth of the container'}`;
        }
      }
    }
    return { id: c.id, at_m: at, container: c, on: what, side, off_m: r3(off), placed, missing };
  });
}

/** A phase's year, by its id; null where the structure has no such phase. */
export function yearOf(phases, id) {
  const p = phases.find((x) => x.id === id);
  return p ? p.year : null;
}
export function nameOf(phases, id) {
  const p = phases.find((x) => x.id === id);
  return p ? p.name ?? p.id : id;
}

/**
 * When a container comes off: at the phase its bond `until_bond` is tested (that bond's plan step "tested"), or else at
 * `until`. { year, phase, by, bond, problem } or null where nothing says it comes off.
 */
export function offOf(container, structure, phases) {
  const bonds = Array.isArray(structure.bonds) ? structure.bonds : [];
  if (typeof container.until_bond === 'string') {
    const b = bonds.find((x) => x?.id === container.until_bond);
    if (!b) return { year: yearOf(phases, container.until), phase: container.until ?? null, by: 'until', bond: container.until_bond, problem: `it is to come off when ${container.until_bond} is tested, and the structure has no bond ${container.until_bond}` };
    const tested = (Array.isArray(b.plan) ? b.plan : []).find((s) => s?.state === 'tested');
    if (tested && yearOf(phases, tested.by) !== null) return { year: yearOf(phases, tested.by), phase: tested.by, by: 'until_bond', bond: b.id, problem: null };
    if (typeof container.until === 'string') return { year: yearOf(phases, container.until), phase: container.until, by: 'until', bond: b.id, problem: yearOf(phases, container.until) === null ? `"${container.until}" is not a phase of the structure` : null };
    return { year: null, phase: null, by: 'until_bond', bond: b.id, problem: `${b.id}'s plan does not say by which phase it is tested` };
  }
  if (typeof container.until === 'string') return { year: yearOf(phases, container.until), phase: container.until, by: 'until', bond: null, problem: yearOf(phases, container.until) === null ? `"${container.until}" is not a phase of the structure` : null };
  return null;
}

/**
 * What a plant in a container lives on once the container is off: the bonds joining one of its living members to a
 * member of a plant rooted elsewhere that stays (in a bed in the ground, or in a container not off by then).
 */
export function lifeOf(plant, bedsById, structure, phases) {
  const bed = bedsById.get(plant.bed);
  const c = bed?.container ?? null;
  if (!c) return { fromYear: 0, off: null, bonds: [], container: null };
  const fromYear = typeof c.from === 'string' && yearOf(phases, c.from) !== null ? yearOf(phases, c.from) : 0;
  const off = offOf(c, structure, phases);
  const members = Array.isArray(structure.living_members) ? structure.living_members : [];
  const plantOf = new Map(members.map((x) => [x.id, x.plant]));
  const plants = new Map((structure.plants ?? []).map((p) => [p.id, p]));
  const stays = (q) => {
    const qb = bedsById.get(q?.bed);
    if (!qb) return false;
    if (!qb.container) return true;
    const qo = offOf(qb.container, structure, phases);
    return !qo || (isNum(qo.year) && isNum(off?.year) && qo.year > off.year);
  };
  const bonds = (Array.isArray(structure.bonds) ? structure.bonds : []).filter((b) => {
    const joined = (Array.isArray(b?.joins) ? b.joins : []).map((j) => plantOf.get(j?.living));
    return joined.includes(plant.id) && joined.some((q) => q && q !== plant.id && stays(plants.get(q)));
  }).map((b) => b.id);
  return { fromYear, off, bonds, container: c, placed: bed.placed ?? null };
}

/** The stretches of each support a route covers once a stem has got `d` along it: [{ on, a, b }] along each support. */
export function coveredOn(stretches, d) {
  const out = [];
  let at = 0;
  for (const x of stretches) {
    const len = Math.abs(x.to_m - x.from_m);
    if (x.on !== null && d > at) {
      const got = Math.min(len, d - at);
      const dir = x.to_m >= x.from_m ? 1 : -1;
      const ends = [x.from_m, x.from_m + dir * got];
      out.push({ on: x.on, a: Math.min(...ends), b: Math.max(...ends) });
    }
    at += len;
  }
  return out;
}

/** The length of a set of stretches along one support, a stretch two plants share counted once. */
export function unionLength(spans) {
  const s = [...spans].sort((x, y) => x.a - y.a);
  let total = 0;
  let to = -Infinity;
  for (const { a, b } of s) {
    if (b > to) total += b - Math.max(a, to);
    to = Math.max(to, b);
  }
  return total;
}

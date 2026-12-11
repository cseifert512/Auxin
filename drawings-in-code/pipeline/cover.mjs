// How much of each support a grown planting covers: for each cable or line a plant is given to climb
// (structure.json plants[].climbs), at each phase year, the length of it the grown stems are held on, for each plant on
// it and for all of them together.
//
// "Covered" means here what the plants' voice means by it (table/plants.mjs, the cover note and containers.mjs
// coveredOn): a stretch of the support, measured along its own centre line from its first point, that a stem lies on,
// a stretch two stems or two plants share counted once. The plants' voice takes the stem to lie on its route as far as
// the library's pace allows; here the simulator says it. A stem is on a support where the simulator holds it there:
// each stem keeps its own record of the stretches of support it is held on (engine `axis.runs`, each on one edge of the
// support graph, whose host is the member or cable), and a piece of stem between two of its points counts where both
// points are held on the same support. That piece is measured along the support by setting each point square onto the
// support's centre line. No distance is chosen here within which a stem counts as on a support: the simulator's own
// record decides it, so this tool adds no figure of its own.
//
// A run the simulator has let go (status detached, failed or prohibited) holds nothing. A stem cut away or dead, and a
// plant that is dead, cover nothing from then on, so a figure falls only where the simulator cut or killed something;
// `fallsOf` says which.

/** The simulator's states of a run that hold nothing (Horti-code-ture vocab.ts ATTACHMENT_STATUS). */
const LET_GO = new Set(['detached', 'failed', 'prohibited', 'searching']);

const r3 = (x) => Math.round(x * 1000) / 1000;

/** The cumulative length of a polyline at each of its points. */
function cumulative(points) {
  const out = [0];
  for (let i = 1; i < points.length; i++) out.push(out[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1], points[i][2] - points[i - 1][2]));
  return out;
}

/** How far along a polyline (from its first point) the place on it nearest a point is. */
export function alongOf(points, cum, p) {
  let best = Infinity;
  let at = 0;
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1];
    const u = [points[i][0] - a[0], points[i][1] - a[1], points[i][2] - a[2]];
    const L2 = u[0] * u[0] + u[1] * u[1] + u[2] * u[2];
    const t = L2 > 0 ? Math.max(0, Math.min(1, ((p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1] + (p[2] - a[2]) * u[2]) / L2)) : 0;
    const d = Math.hypot(a[0] + t * u[0] - p[0], a[1] + t * u[1] - p[1], a[2] + t * u[2] - p[2]);
    if (d < best - 1e-12) {
      best = d;
      at = cum[i - 1] + t * (cum[i] - cum[i - 1]);
    }
  }
  return at;
}

/** The length of a set of stretches [a, b] along one support, a stretch two share counted once. */
export function unionOf(spans) {
  const s = [...spans].sort((x, y) => x[0] - y[0]);
  let total = 0;
  let to = -Infinity;
  for (const [a, b] of s) {
    if (b > to) total += b - Math.max(a, to);
    to = Math.max(to, b);
  }
  return total;
}

/**
 * The supports plants are given to climb: each cable or line named in a plant's `climbs`, once, with its centre line
 * (the structure's own points: a cable's points_m, a line's centreline points_m), its length and the plants given it,
 * in the order the structure names them. A name the structure has no cable or line for is left out (the conversion
 * says so).
 */
export function supportsOf(structure, centrelines) {
  const cables = new Map((structure.cables ?? []).map((c) => [c.id, c]));
  const lines = new Map((centrelines.members ?? []).map((m) => [m.id, m]));
  const out = new Map();
  for (const p of structure.plants ?? []) {
    for (const id of Array.isArray(p.climbs) ? p.climbs : []) {
      const c = cables.get(id);
      const l = c ? null : lines.get(id);
      const points = c?.points_m ?? l?.points_m;
      if (!Array.isArray(points) || points.length < 2) continue;
      if (!out.has(id)) {
        const cum = cumulative(points);
        out.set(id, { id, kind: c ? 'cable' : 'line', host: c ? `cable.${id}` : id, points, cum, length_m: cum.at(-1), plants: [] });
      }
      if (!out.get(id).plants.includes(p.id)) out.get(id).plants.push(p.id);
    }
  }
  return out;
}

/**
 * What a simulation covers of each support on the day it stands at: support id -> { plants: { plant id -> m },
 * together_m }. Only the plants each support is given are counted on it (a stem of another plant that took hold of it
 * by itself is counted in `others_m`, said apart).
 */
export function coverNow(sim, supports) {
  const edges = sim.scenario.bower.graph.edges;
  const byHost = new Map([...supports.values()].map((s) => [s.host, s]));
  const spans = new Map([...supports.keys()].map((id) => [id, new Map()]));
  for (const plant of sim.plants.values()) {
    if (plant.status !== 'alive') continue;
    for (const id of plant.axisIds) {
      const a = sim.axes.get(id);
      if (!a || a.removedDay !== null || a.alive < 2) continue;
      // each standing point's supports, as the stem's own runs hold it
      const on = new Map();
      for (const run of a.runs) {
        if (LET_GO.has(run.status)) continue;
        const s = byHost.get(edges.get(run.edgeId)?.host.id);
        if (!s) continue;
        for (let i = run.firstPoint; i <= Math.min(run.lastPoint, a.alive - 1); i++) (on.get(i) ?? on.set(i, new Set()).get(i)).add(s.id);
      }
      for (let i = 1; i < a.alive; i++) {
        const here = on.get(i);
        const before = on.get(i - 1);
        if (!here || !before || a.removedDayAt[i] !== null || a.removedDayAt[i - 1] !== null) continue;
        for (const sid of here) {
          if (!before.has(sid)) continue;
          const s = supports.get(sid);
          const p0 = a.contact[i - 1];
          const p1 = a.contact[i];
          const s0 = alongOf(s.points, s.cum, [p0.x, p0.y, p0.z]);
          const s1 = alongOf(s.points, s.cum, [p1.x, p1.y, p1.z]);
          const m = spans.get(sid);
          (m.get(plant.id) ?? m.set(plant.id, []).get(plant.id)).push([Math.min(s0, s1), Math.max(s0, s1)]);
        }
      }
    }
  }
  const out = {};
  for (const [sid, m] of spans) {
    const s = supports.get(sid);
    const given = [...m].filter(([pid]) => s.plants.includes(pid));
    const others = [...m].filter(([pid]) => !s.plants.includes(pid));
    out[sid] = {
      plants: Object.fromEntries(s.plants.map((pid) => [pid, r3(Math.min(s.length_m, unionOf(m.get(pid) ?? [])))])),
      together_m: r3(Math.min(s.length_m, unionOf(given.flatMap(([, x]) => x)))),
      ...(others.length ? { others_m: Object.fromEntries(others.map(([pid, x]) => [pid, r3(unionOf(x))])) } : {}),
    };
  }
  return out;
}

const r2 = (x) => Math.round(x * 100) / 100;

/**
 * The grown stems of a simulation on the day it stands at, for drawing: each stem of a living plant that is standing
 * that day, cut to the points standing then (from its base, up to the first point a cut or a death has taken), as
 * [{ plant, order, points: [[x, y, z], ...] }], metres rounded to 0.01. `order` is the simulator's own (engine
 * axis.order: 0 a stem from the bed, 1 a side shoot off it, and so on). A point is where the stem touches its support,
 * or its centre line where it stands free (engine axis.contact). The simulator's frame is the design's own: the
 * conversion hands it the structure's points as they are (pipeline/structure.mjs bowerOf), so nothing is turned back.
 * No thickness: the radius the simulator keeps is the last day's, not the day read.
 */
export function stemsNow(sim) {
  const out = [];
  for (const plant of sim.plants.values()) {
    if (plant.status !== 'alive') continue;
    for (const id of plant.axisIds) {
      const a = sim.axes.get(id);
      if (!a || a.removedDay !== null) continue;
      const points = [];
      for (let i = 0; i < a.alive; i++) {
        if (a.removedDayAt[i] !== null && a.removedDayAt[i] !== undefined) break;
        const c = a.contact[i];
        points.push([r2(c.x), r2(c.y), r2(c.z)]);
      }
      if (points.length >= 2) out.push({ plant: plant.id, order: a.order, points });
    }
  }
  return out;
}

/**
 * What the simulator said of each plant that bears on how much it covers: its own notes (engine `decisions`, each
 * { day, plantId, axisId, kind, text }) of a stem that found no way on or was not tied on (kind no_route) and of a stem
 * or shoot that stopped (kind stopped), folded by what they say. Each fold keeps the engine's kind, our name for what
 * it says (`what`: full_of_stems, crowded_off, no_way_on, not_tied, stopped), how many notes and how many stems, the
 * first and last year (year 1 is the planting year), the supports at the place named (each node's edges' hosts, a
 * cable's host "cable.<id>" given as its id), and the engine's own words of the first and the last note (the last only
 * where its words differ), so nothing of what it said is lost in the fold. Notes folded alike are those at the same
 * supports whose words are the same once every figure is taken out. A shoot in the air that stops is left out: it
 * covers nothing whether it stops or not. { <plant id>: [fold, ...] } for the plants given, in the order first said.
 */
export function simulatorSaid(sim, plantingYear, plantIds) {
  const graph = sim.scenario?.bower?.graph;
  const hostOf = (h) => (typeof h === 'string' && h.startsWith('cable.') ? h.slice('cable.'.length) : h);
  const atNode = (id) => { try { return [...new Set((graph?.edgesAt(id) ?? []).map((e) => hostOf(e.host?.id)).filter(Boolean))]; } catch { return []; } };
  const atEdge = (id) => { const e = graph?.edges?.get(id); return e ? [hostOf(e.host?.id)] : []; };
  const yearOf = (day) => Number(sim.calendar.dateOf(day).iso.slice(0, 4)) - plantingYear + 1;
  const whatOf = (d) => (/already full of stems/.test(d.text) ? 'full_of_stems'
    : /crowded off|gave up its place/.test(d.text) ? 'crowded_off'
      : d.kind === 'no_route' && /no way on/.test(d.text) ? 'no_way_on'
        : d.kind === 'no_route' ? 'not_tied' : 'stopped');
  const placesOf = (d) => {
    const node = d.text.match(/stopped at (\S+): no way on/)?.[1];
    if (node) return atNode(node);
    const edge = d.text.match(/crowded off (\S+) by/)?.[1] ?? d.text.match(/taken hold of (\S+) from the air/)?.[1];
    if (edge) return atEdge(edge);
    const along = d.text.match(/came to [\d.]+ m along (\S+) with/)?.[1];
    return along ? [hostOf(along)] : [];
  };
  const wanted = new Set(plantIds);
  const out = {};
  const folds = new Map();
  for (const d of sim.decisions ?? []) {
    if (!wanted.has(d.plantId) || (d.kind !== 'no_route' && d.kind !== 'stopped')) continue;
    const what = whatOf(d);
    if (what === 'stopped' && /^a shoot in the air/.test(d.text)) continue; // a shoot standing out in the air that stops covers nothing either way
    const places = placesOf(d);
    const key = `${d.plantId}\u0000${d.kind}\u0000${places.join(',')}\u0000${d.text.replace(/[0-9]+(\.[0-9]+)?/g, '#')}`;
    const year = yearOf(d.day);
    let f = folds.get(key);
    if (!f) {
      f = { kind: d.kind, what, notes: 0, stems: new Set(), first_year: year, last_year: year, supports: places, first_said: d.text, last_said: d.text };
      folds.set(key, f);
      (out[d.plantId] ??= []).push(f);
    }
    f.notes += 1;
    if (d.axisId) f.stems.add(d.axisId);
    f.last_year = year;
    f.last_said = d.text;
  }
  for (const list of Object.values(out)) for (const f of list) {
    f.stems = f.stems.size;
    if (f.last_said === f.first_said) delete f.last_said; // the same words: kept once
  }
  return out;
}

/** What the simulator did to a plant between two days that takes stem away: its events of that kind, and its death. */
export function whatTookIt(sim, plantId, fromDay, toDay) {
  const kinds = [...new Set((sim.events ?? []).filter((e) => e.plantId === plantId && e.day > fromDay && e.day <= toDay).map((e) => e.type))];
  const plant = sim.plants.get(plantId);
  return [...(plant && plant.status !== 'alive' ? [`the plant is ${plant.status}`] : []), ...kinds];
}

/**
 * The cover report's key, from the cover measured in each run at each phase year (`measured[run][phaseId] =
 * { day, cover }`, runs low / as_modelled / high, any of them null). Each figure a band; a run the step did not make is
 * null. `falls` lists every place a plant's cover, or a support's together, is less in one phase than in the one
 * before, in any run, with what the simulator did to that plant then (`why`).
 */
export function coverKey({ supports, phases, measured, from, notGiven, falls, unled = {} }) {
  // the plants the simulator did not lead onto a support (structure.mjs chainGaps, by plant): per support, by plant
  const notLed = (sid) => Object.fromEntries(Object.entries(unled).flatMap(([pid, gaps]) => gaps.filter((g) => g.onto === sid).map((g) => [pid, { after: g.after, gap_m: g.gap_m, joins_within_m: g.joins_within_m }])));
  const runs = ['low', 'as_modelled', 'high'];
  // low and high name the runs, not the ends of the band: a stem's way onto a support turns on how fast it grew, so the
  // run at the slow end of the extension can cover more of one than the run at the fast end. The band is least to most
  const band = (get) => {
    const b = Object.fromEntries(runs.map((r) => [r, measured[r] ? (get(measured[r]) ?? null) : null]));
    const xs = runs.map((r) => b[r]).filter((x) => typeof x === 'number');
    return { ...b, least: xs.length ? Math.min(...xs) : null, most: xs.length ? Math.max(...xs) : null };
  };
  return {
    what: "how much of each support a plant is given to climb (plants[].climbs) the grown stems cover, m, at the end of each phase's year: a stretch of the support, measured along its own centre line from its first point, that a stem of the plant is held on (the simulator's own record of the stretch of support each stem is held on, engine axis.runs, not let go), a stretch two stems or two plants share counted once; each piece of stem set square onto the support's centre line. The same measure of covered as the plants' voice's cover note (its route's stretch along the support, from its first point), so the two can be set side by side. No distance is chosen within which a stem counts as on a support: the simulator's record decides it.",
    from,
    runs: 'low and high: the runs with every plant at that end of the extension its growth models give; as_modelled: as modelled. least and most: the band, the least and the most of the three (the slow run can cover more of a support than the fast one, its stems finding another way onto it)',
    supports: Object.fromEntries([...supports.values()].map((s) => [s.id, {
      kind: s.kind,
      length_m: r3(s.length_m),
      plants: s.plants,
      by_phase: phases.map((p) => ({
        phase: p.id,
        year: p.year,
        together_m: band((m) => m[p.id]?.cover[s.id]?.together_m),
        plants: Object.fromEntries(s.plants.map((pid) => [pid, band((m) => m[p.id]?.cover[s.id]?.plants[pid])])),
        ...(runs.some((r) => measured[r]?.[p.id]?.cover[s.id]?.others_m) ? { others_m: Object.fromEntries(runs.map((r) => [r, measured[r]?.[p.id]?.cover[s.id]?.others_m ?? null])) } : {}),
      })),
      ...(Object.keys(notLed(s.id)).length ? { not_led_onto: notLed(s.id) } : {}),
    }])),
    falls,
    not_given: notGiven,
  };
}

/** Every fall from one phase to the next, in one run: [{ run, support, plant (null for together), from_phase, phase, from_m, to_m }]. */
export function fallsIn(run, phases, byPhase) {
  const out = [];
  for (let k = 1; k < phases.length; k++) {
    const a = byPhase[phases[k - 1].id]?.cover;
    const b = byPhase[phases[k].id]?.cover;
    if (!a || !b) continue;
    for (const sid of Object.keys(b)) {
      for (const [pid, m] of Object.entries(b[sid].plants)) if (m < a[sid].plants[pid] - 0.0005) out.push({ run, support: sid, plant: pid, from_phase: phases[k - 1].id, phase: phases[k].id, from_m: a[sid].plants[pid], to_m: m });
      if (b[sid].together_m < a[sid].together_m - 0.0005) out.push({ run, support: sid, plant: null, from_phase: phases[k - 1].id, phase: phases[k].id, from_m: a[sid].together_m, to_m: b[sid].together_m });
    }
  }
  return out;
}

// --- the canopy over a place: a plan projection ---------------------------------------------------------------------

/** The spacing of the points a place's canopy is read at, m: a counting choice, not a figure about plants. */
export const CANOPY_GRID_M = 0.02;

/**
 * The share of a place with something straight over it: the place's own rectangle (at, size [along, across], turned
 * degrees anticlockwise from +X) in points CANOPY_GRID_M apart, each looking straight up from `fromZ`; a layer is a list
 * of segments [p0, p1, radius m], and a point has it over it where a segment's part above fromZ passes within its radius
 * in plan. The segments are binned on the grid first (each marks only the points within its own plan reach), so the
 * cost is the segments and the points each covers, not segments times points. Gives { points, grid_m, share: {layer},
 * any(layers) }, any being the share with at least one of the layers named over it.
 */
export function canopyOf(place, fromZ, layers, grid = CANOPY_GRID_M) {
  const [w, d] = place.size;
  const nu = Math.max(1, Math.round(w / grid));
  const nv = Math.max(1, Math.round(d / grid));
  const [gu, gv] = [w / nu, d / nv];
  const turn = ((typeof place.turned === 'number' ? place.turned : 0) * Math.PI) / 180;
  const [c, s] = [Math.cos(turn), Math.sin(turn)];
  const local = (p) => { const x = p[0] - place.at[0]; const y = p[1] - place.at[1]; return [c * x + s * y, -s * x + c * y]; };
  const marks = {};
  for (const [name, segs] of Object.entries(layers)) {
    const m = new Uint8Array(nu * nv);
    for (const [a, b, r] of segs) {
      if (Math.max(a[2], b[2]) < fromZ || !(r > 0)) continue;
      // the part of it above the place's eye height
      let [p, q] = [a, b];
      if (Math.min(a[2], b[2]) < fromZ) {
        const t = (fromZ - a[2]) / (b[2] - a[2]);
        const cut = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), fromZ];
        [p, q] = a[2] < fromZ ? [cut, b] : [a, cut];
      }
      const [pu, pv] = local(p);
      const [qu, qv] = local(q);
      const i0 = Math.max(0, Math.floor((Math.min(pu, qu) - r + w / 2) / gu));
      const i1 = Math.min(nu - 1, Math.floor((Math.max(pu, qu) + r + w / 2) / gu));
      const j0 = Math.max(0, Math.floor((Math.min(pv, qv) - r + d / 2) / gv));
      const j1 = Math.min(nv - 1, Math.floor((Math.max(pv, qv) + r + d / 2) / gv));
      const [du, dv] = [qu - pu, qv - pv];
      const L2 = du * du + dv * dv;
      for (let i = i0; i <= i1; i++) {
        const u = -w / 2 + (i + 0.5) * gu;
        for (let j = j0; j <= j1; j++) {
          const v = -d / 2 + (j + 0.5) * gv;
          const t = L2 > 0 ? Math.max(0, Math.min(1, ((u - pu) * du + (v - pv) * dv) / L2)) : 0;
          if (Math.hypot(pu + t * du - u, pv + t * dv - v) <= r) m[i * nv + j] = 1;
        }
      }
    }
    marks[name] = m;
  }
  const points = nu * nv;
  const count = (names) => { let k = 0; for (let x = 0; x < points; x++) if (names.some((n) => marks[n]?.[x])) k++; return k; };
  // whether a point in plan (x, y) has one of the layers named over it, read at the grid point it falls in; false off the place
  const over = (names, p) => {
    const [u, v] = local(p);
    const i = Math.floor((u + w / 2) / gu);
    const j = Math.floor((v + d / 2) / gv);
    return i >= 0 && i < nu && j >= 0 && j < nv && names.some((n) => marks[n]?.[i * nv + j]);
  };
  return { points, grid_m: r3(Math.max(gu, gv)), share: Object.fromEntries(Object.keys(layers).map((n) => [n, r3(count([n]) / points)])), any: (names) => r3(count(names) / points), over };
}

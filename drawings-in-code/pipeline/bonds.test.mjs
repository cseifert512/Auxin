// node --test pipeline/bonds.test.mjs
//
// The design's bonds (Horti-code-ture/docs/LIVING_STRUCTURE_JOINS.md, build order step 4): read from a structure
// folder, grown, and each reported against its plan. Every expected figure is the simulator's own, asked here of its
// own functions (joinTiming, seasonsAtEnd), never a number about plants written in this file.

import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { copyFileSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { after, test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { bondsReport, openSimulator, phaseCalendar, stateOf } from './bonds.mjs';
import { PLANTING_YEAR_ASSUMED, simulatorInputs } from './structure.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const willows = resolve(here, '../../releases/crossed-willows-v1');
// the simulator needs the plant library installed (zod, in Horti-code-ture/node_modules): without it each test that
// grows says so and is skipped, as the table's tests are
const S = await openSimulator().catch(() => null);
const needs = S ? {} : { skip: 'skipped: the plant library is not installed (run npm install in Horti-code-ture)' };
const { Simulation } = S ? await import(pathToFileURL(resolve(S.dir, 'packages/core/src/sim/engine.ts')).href) : {};
const json = (file) => JSON.parse(readFileSync(file, 'utf8'));
const original = json(join(willows, 'structure.json'));
const timing = S ? S.joinModel.joinTiming({ how: 'crossed', heldBy: 'tied', bark: 'left' }, 'salix-alba') : null;

/** How far from each end of a line a stem is not measured against it, m: where it comes up from its bed onto the line, and where the line stops. Geometry of the test, not of a plant. */
const CLEAR_OF_ENDS_M = 0.2;
/**
 * How near a stem's centre must stand to where its face, gap and radius put it, m. The description gives points and
 * depth axes to a tenth of a millimetre (four places of a metre), and the stem's frames are laid every 20 mm along a
 * line drawn as 100 mm chords of its curve, so its centre is measured against the chord nearest it and can stand a
 * fraction of a millimetre off; a millimetre covers both. A section turned a quarter round would put it 70 mm out.
 */
const STEM_OFF_LINE_TOLERANCE_M = 0.001;

const scratch = [];
after(() => scratch.forEach((d) => rmSync(d, { recursive: true, force: true })));
/** A copy of the crossed willows with its structure changed. */
function variant(change) {
  const dir = mkdtempSync(join(tmpdir(), 'bonds-'));
  scratch.push(dir);
  copyFileSync(join(willows, 'centrelines.json'), join(dir, 'centrelines.json'));
  const s = structuredClone(original);
  change(s);
  writeFileSync(join(dir, 'structure.json'), JSON.stringify(s));
  return dir;
}

test('the conversion of crossed-willows-v1 binds at BD.1\'s place with its method, and leads each stem along its member (step 4: "read the bonds from the building\'s snapshot")', needs, async () => {
  const { bower, plan, read } = await simulatorInputs(willows, { horti: S.planting });
  const bond = read.structure.bonds[0];
  // a bind at the middle of the two ends the building side worked out, in its three words, made the day the plants go in
  assert.equal(plan.binds.length, 1);
  const bind = plan.binds[0];
  assert.equal(bind.id, 'BD.1');
  assert.deepEqual(bind.plants, ['PL.A', 'PL.B']);
  bind.at.forEach((c, i) => assert.ok(Math.abs(c - (bond.ends_m[0][i] + bond.ends_m[1][i]) / 2) < 1e-4));
  assert.deepEqual([bind.how, bind.heldBy, bind.bark], [bond.how, bond.held_by, bond.bark]);
  assert.equal(bind.year, PLANTING_YEAR_ASSUMED);
  assert.equal(bind.date, S.planting.PLANTING_DAY);
  // each plant in its bed, trained along the line its living member follows, going in with its stock's length
  for (const m of read.structure.living_members) {
    const p = plan.plants.find((x) => x.plantId === m.plant);
    const given = read.structure.plants.find((x) => x.id === m.plant);
    assert.equal(p.stationId, given.bed);
    assert.deepEqual(p.train.along, [m.along]);
    assert.equal(p.stock.lengthM, given.stock.length_m);
    // its stock's diameter as the design gives it, with its standing; on the side of its line the member names, held its gap off
    assert.deepEqual(p.stock.diameterMm, { value: given.stock.diameter_mm, unit: 'mm', status: 'given', source: given.stock.standing.source });
    assert.deepEqual(p.train.faceToward, [0, -1, 0]);
    assert.equal(p.train.offFaceM, m.gap_m > 0 ? m.gap_m : undefined);
  }
  // the lines as members, the beds as stations
  assert.deepEqual(bower.members.map((m) => m.id), read.centrelines.members.map((m) => m.id));
  assert.deepEqual(bower.stations.map((s) => s.id), read.structure.beds.map((b) => b.id));

  // grown: each stem is laid along its own member and no other, and the bind is made on the planting day
  const design = S.description.readBower(bower, 'converted');
  const library = S.load.loadGrowable(resolve(S.dir, 'species'), { band: null });
  const sim = new Simulation(S.planting.plantingOn(design.bower, S.planting.parsePlantingPlan(plan), { taxa: library, plantingYear: PLANTING_YEAR_ASSUMED, years: 2 })).runUntil(`${PLANTING_YEAR_ASSUMED + 1}-12-31`);
  for (const m of read.structure.living_members) {
    const leader = [...sim.axes.values()].find((a) => a.plantId === m.plant && a.role === 'leader' && a.parent === null);
    const hosts = new Set(leader.runs.map((r) => design.bower.graph.edges.get(r.edgeId).host.id));
    assert.deepEqual([...hosts], [m.along]);
  }
  assert.equal(sim.joins.joins[0].id, 'BD.1');
  assert.equal(sim.calendar.dateOf(sim.joins.joins[0].day).iso, `${PLANTING_YEAR_ASSUMED}-${S.planting.PLANTING_DAY}`);
});

test('the stems at BD.1 go in at the girth of their stock and cross one over the other, bark to bark as the building side worked them out (step 4: "what the simulator was not given")', needs, async () => {
  const { bower, plan, read, notes } = await simulatorInputs(willows, { horti: S.planting });
  const design = S.description.readBower(bower, 'converted');
  const library = S.load.loadGrowable(resolve(S.dir, 'species'), { band: null });
  const sim = new Simulation(S.planting.plantingOn(design.bower, S.planting.parsePlantingPlan(plan), { taxa: library, plantingYear: PLANTING_YEAR_ASSUMED, years: 1 })).runUntil(`${PLANTING_YEAR_ASSUMED}-${S.planting.PLANTING_DAY}`);
  const leaderOf = (plantId) => [...sim.axes.values()].find((a) => a.plantId === plantId && a.role === 'leader' && a.parent === null);
  // each stem at its stock's diameter at the foot on the day it goes in
  for (const p of read.structure.plants) assert.ok(2 * leaderOf(p.id).radiusMm[0] >= p.stock.diameter_mm - 1e-9);
  // bound on the day: the barks do not pass into each other. The building side worked out its gap with the stock as
  // thick at the bond as at its foot; the simulator tapers the stock, so the lower stem is thinner there by
  // (stock - its diameter at the bond), and the gap wider by as much, and by nothing else
  const join = sim.joins.joins[0];
  const bond = read.structure.bonds[0];
  const stock = read.structure.plants[0].stock.diameter_mm;
  const lower = read.structure.living_members.findIndex((m) => !(m.gap_m > 0));
  assert.ok(join.bindGapMm > -0.5, `the stems pass ${-join.bindGapMm} mm into each other at the bind`);
  assert.ok(Math.abs(join.bindGapMm - (bond.gap_mm + stock - join.bindMm[lower])) < 1, `bark to bark ${join.bindGapMm} mm, where the building side's ${bond.gap_mm} mm and the taper give ${bond.gap_mm + stock - join.bindMm[lower]}`);
  // the bind sits between them: halfway across the room between the barks
  const centre = (e) => {
    const a = sim.axes.get(e.axisId);
    const i = e.pointIndex;
    return ['x', 'y', 'z'].map((k) => a.contact[i][k] + a.away[i][k] * a.radiusMm[i] / 1000);
  };
  const [ca, cb] = join.ends.map(centre);
  const span = Math.hypot(...ca.map((c, k) => c - cb[k]));
  const fromA = Math.hypot(...ca.map((c, k) => c - [join.position.x, join.position.y, join.position.z][k]));
  assert.ok(Math.abs(fromA - (join.bindMm[0] / 2000 + join.bindGapMm / 2000)) < 0.002 && fromA < span);
  // and neither is still said to be left out
  assert.ok(!notes.some((n) => /thick: the simulator takes the stock's length and not its thickness|off its face; the simulator lays a stem on the face/.test(n)));
});

test('a converted crossed-willows-v1 rib is turned as the structure turns it, and a stem on its depth- face lies its half depth, its gap and its radius off the line (structure.mjs: "a line: a member, its section the line\'s own, turned as the line\'s own depth axes turn it")', needs, async () => {
  const { Timber } = await import(pathToFileURL(resolve(S.dir, 'packages/core/src/sim/timber.ts')).href);
  const { bower, plan, read, notes } = await simulatorInputs(willows, { horti: S.planting });
  const design = S.description.readBower(bower, 'converted');
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const xyz = (p) => [p.x, p.y, p.z];
  // one of the structure's lines, and the nearest place on it to a point: where, how far along, its direction and the
  // structure's depth axis there (between the two points either side)
  const lineOf = (id) => {
    const m = read.centrelines.members.find((x) => x.id === id);
    const cum = [0];
    for (let i = 1; i < m.points_m.length; i++) cum.push(cum[i - 1] + Math.hypot(...m.points_m[i].map((c, k) => c - m.points_m[i - 1][k])));
    const nearest = (p) => {
      let best = null;
      for (let i = 0; i + 1 < m.points_m.length; i++) {
        const a = m.points_m[i];
        const ab = m.points_m[i + 1].map((c, k) => c - a[k]);
        const l2 = dot(ab, ab);
        const t = l2 > 0 ? Math.min(1, Math.max(0, dot(p.map((c, k) => c - a[k]), ab) / l2)) : 0;
        const q = a.map((c, k) => c + ab[k] * t);
        const d = Math.hypot(...p.map((c, k) => c - q[k]));
        if (!best || d < best.d) {
          const axis = m.depth_axes[i].map((c, k) => c + (m.depth_axes[i + 1][k] - c) * t);
          const n = Math.hypot(...axis);
          best = { d, q, s: cum[i] + t * Math.sqrt(l2), axis: axis.map((c) => c / n), tangent: ab.map((c) => c / Math.sqrt(l2)) };
        }
      }
      return best;
    };
    return { m, nearest, length: cum[cum.length - 1] };
  };

  for (const id of ['R.A', 'R.B']) {
    const line = lineOf(id);
    // the description hands the simulator the line's own depth axes, one at each point, and its 80 x 220 mm section
    const member = bower.members.find((x) => x.id === id);
    assert.deepEqual(member.section, { shape: 'rect', widthMm: line.m.width_m * 1000, depthMm: line.m.depth_m * 1000 });
    assert.equal(member.depthAxes.length, member.points.length);
    member.depthAxes.forEach((a, i) => assert.ok(dot(a, line.m.depth_axes[i]) > 0.9999));
    // the Timber box of every piece of it (what leaves, the press check and a stem's way round see) has its 220 mm along
    // the structure's depth axis and its 80 mm across
    const blocks = new Timber(design.bower).blocks.filter((b) => b.hostId === id);
    assert.equal(blocks.length, line.m.points_m.length - 1);
    for (const b of blocks) {
      const mid = line.nearest(xyz(b.mid));
      assert.ok(dot(xyz(b.u), mid.axis) > 0.9999, `${id}: a Timber piece has its depth along (${xyz(b.u)}), where the structure has (${mid.axis})`);
      assert.ok(Math.abs(b.hu - line.m.depth_m / 2) < 1e-9 && Math.abs(b.hv - line.m.width_m / 2) < 1e-9);
    }
  }
  // and nothing is said to be turned otherwise; what is still not taken still is (the spacing of the ties)
  assert.ok(!notes.some((n) => /turn/.test(n)), notes.join('\n'));
  for (const lm of read.structure.living_members) assert.ok(notes.some((n) => n.startsWith(`${lm.id} is tied every ${lm.tie_every_m} m`)));

  // grown to the day it is planted: each main stem on the depth- face of its line (the face looking along minus its
  // depth axis), its centre half the depth, plus its gap off the face, plus its own radius, off the line. Measured
  // where it lies along its own line, clear of the ends, where it comes up from its bed and where the line stops.
  const library = S.load.loadGrowable(resolve(S.dir, 'species'), { band: null });
  const sim = new Simulation(S.planting.plantingOn(design.bower, S.planting.parsePlantingPlan(plan), { taxa: library, plantingYear: PLANTING_YEAR_ASSUMED, years: 1 })).runUntil(`${PLANTING_YEAR_ASSUMED}-${S.planting.PLANTING_DAY}`);
  for (const lm of read.structure.living_members) {
    assert.equal(lm.side, 'depth-');
    const line = lineOf(lm.along);
    const leader = [...sim.axes.values()].find((a) => a.plantId === lm.plant && a.role === 'leader' && a.parent === null);
    let measured = 0;
    let worst = 0;
    for (const run of leader.runs.filter((r) => design.bower.graph.edges.get(r.edgeId).host.id === lm.along)) {
      for (let i = run.firstPoint; i <= run.lastPoint; i++) {
        const r = leader.radiusMm[i] / 1000;
        const centre = xyz(leader.contact[i]).map((c, k) => c + xyz(leader.away[i])[k] * r);
        const at = line.nearest(centre);
        if (at.s < CLEAR_OF_ENDS_M || at.s > line.length - CLEAR_OF_ENDS_M) continue;
        const off = centre.map((c, k) => c - at.q[k]);
        const outward = -dot(off, at.axis);
        const across = dot(off, cross(at.axis, at.tangent));
        const want = line.m.depth_m / 2 + (lm.gap_m ?? 0) + r;
        worst = Math.max(worst, Math.abs(outward - want), Math.abs(across));
        assert.ok(Math.abs(outward - want) < STEM_OFF_LINE_TOLERANCE_M, `${lm.id} at ${at.s.toFixed(2)} m along ${lm.along}: ${(outward * 1000).toFixed(1)} mm off the line on its depth- side, where ${(line.m.depth_m * 500).toFixed(0)} + ${((lm.gap_m ?? 0) * 1000).toFixed(0)} + ${(r * 1000).toFixed(1)} = ${(want * 1000).toFixed(1)} mm`);
        assert.ok(Math.abs(across) < STEM_OFF_LINE_TOLERANCE_M, `${lm.id} at ${at.s.toFixed(2)} m: ${(across * 1000).toFixed(1)} mm across the face from its middle`);
        measured++;
      }
    }
    assert.ok(measured > 50, `${lm.id}: only ${measured} points measured along ${lm.along}`);
    if (process.env.BONDS_VERBOSE) console.log(`${lm.id}: ${measured} points, worst ${(worst * 1000).toFixed(3)} mm`);
  }
});

test('the report gives a line for each step of BD.1\'s plan, its predicted state as a band against the plan (step 4: "report each bond\'s predicted state as a band against its plan")', needs, async () => {
  const { report, text } = await bondsReport(willows, { sim: S });
  // it says which state of the folder it was grown from, as the table names one: sha256 of structure.json then centrelines.json
  const h = createHash('sha256');
  h.update(readFileSync(join(willows, 'structure.json')));
  h.update(readFileSync(join(willows, 'centrelines.json')));
  assert.equal(report.of, h.digest('hex'));
  assert.equal(stateOf(willows), report.of);
  const bd = report.bonds.find((b) => b.id === 'BD.1');
  const [held, over, tested] = bd.steps;
  // held by y0: bound the day the plants go in
  assert.equal(held.verdict, 'on_time');
  assert.equal(held.reached.as_modelled, 0);
  // grown over by y5: each end of the join's seasons, counted from a bind made before the first season's growth
  assert.equal(over.state, 'grown_over');
  assert.equal(over.year, 5);
  assert.equal(over.reached.low, S.joinModel.seasonsAtEnd(timing, 'low').grown_over);
  assert.equal(over.reached.high, S.joinModel.seasonsAtEnd(timing, 'high').grown_over);
  assert.equal(over.verdict, 'on_time');
  assert.match(over.words, /^planned grown over by year 5 \(y5\); predicted grown over by year \d+ to \d+ \(\d+ as modelled\), so on time in every case where it takes\. Whether it takes at all is a provisional share/);
  // tested by y10: the simulator does not predict tests, and says what it does predict by then
  assert.equal(tested.verdict, 'not_predicted');
  assert.match(tested.words, /^planned tested by year 10 \(y10\): the simulator does not predict tests\. Where it takes, it predicts grown over by year/);
  // it leads with what is provisional and with the assumed planting year
  assert.match(text.split('\n')[2], /^Read this first\. .* provisional design assumptions: nobody has measured them/);
  assert.match(text, new RegExp(`Planted in ${PLANTING_YEAR_ASSUMED}: assumed`));
  // the stems against what the structure counts on, every figure the runs' own
  const a = report.members.find((m) => m.id === 'LM.A');
  const atCount = a.byYear.find((y) => y.year === a.counts.year);
  const foot = report.parting.find((p) => p.about === 'LM.A' && p.where === 'at the foot');
  assert.equal(foot?.verdict ?? 'met', atCount.foot.high < a.counts.mm ? 'short' : atCount.foot.low < a.counts.mm ? 'depends' : 'met');
  assert.match(text, /BD\.1, tested by year 10: the simulator does not predict a test/);
});

test('a bond planned too early is reported as running behind in every case (step 4: "where the plan and the prediction part")', needs, async () => {
  // grown over by y1, held only by y1: bound on the winter visit before the second season, it cannot be grown over until that season ends
  const early = variant((s) => {
    s.phases = [{ id: 'y0', name: 'Planted', year: 0 }, { id: 'y1', name: 'Year 1', year: 1 }, ...s.phases.filter((p) => p.year > 1)];
    s.bonds[0].plan = [{ state: 'held', by: 'y1' }, { state: 'grown_over', by: 'y1' }];
  });
  const { report, text } = await bondsReport(early, { sim: S });
  const over = report.bonds[0].steps.find((s) => s.state === 'grown_over');
  assert.equal(over.verdict, 'behind');
  assert.ok(Object.values(over.reached).every((y) => y > 1));
  assert.match(over.words, /so running behind in every case/);
  assert.match(text, /WHERE THE PLAN AND THE PREDICTION PART\n(.*\n)*  BD\.1, grown over by year 1: running behind in every case/);
  // held from planting, grown over by y1 is on time only at the quick end of the seasons, and the report says so
  const tight = variant((s) => {
    s.phases = [{ id: 'y0', name: 'Planted', year: 0 }, { id: 'y1', name: 'Year 1', year: 1 }, ...s.phases.filter((p) => p.year > 1)];
    s.bonds[0].plan = [{ state: 'held', by: 'y0' }, { state: 'grown_over', by: 'y1' }];
  });
  const t = (await bondsReport(tight, { sim: S })).report.bonds[0].steps.find((s) => s.state === 'grown_over');
  assert.equal(t.verdict, S.joinModel.seasonsAtEnd(timing, 'low').grown_over <= 1 ? 'depends' : 'behind');
});

test('a bond of a stem to timber is reported as not grown yet, and why (LIVING_STRUCTURE_JOINS.md, "The techniques": stem to timber is later)', needs, async () => {
  const timber = variant((s) => {
    s.bonds.push({ id: 'BD.2', joins: [{ living: 'LM.A', at_m: 1.0 }, { line: 'R.B', at_m: 1.0 }], how: 'side_by_side', held_by: 'screwed', bark: 'left', plan: [{ state: 'held', by: 'y0' }, { state: 'grown_over', by: 'y5' }] });
  });
  const { plan } = await simulatorInputs(timber, { horti: S.planting });
  assert.deepEqual(plan.binds.map((b) => b.id), ['BD.1']);
  const { report, text } = await bondsReport(timber, { sim: S });
  const bd2 = report.bonds.find((b) => b.id === 'BD.2');
  assert.equal(bd2.grown, false);
  assert.deepEqual(bd2.steps, []);
  assert.match(bd2.notGrown, /stem held to timber\. The simulator joins stems to stems only: a stem to timber is "later"/);
  assert.match(text, /BD\.2: .*\n.*\n  NOT GROWN YET: one end is the line R\.B/);
  assert.ok(report.parting.some((p) => p.about === 'BD.2' && p.what === 'not grown'));
  // and BD.1 is reported as before
  assert.equal(report.bonds.find((b) => b.id === 'BD.1').steps.find((s) => s.state === 'grown_over').verdict, 'on_time');
});

test('phase year n is read on the planting day n years on, after n growing seasons', () => {
  const cal = phaseCalendar(2030, '03-12');
  assert.equal(cal.dayOf(0), '2030-03-12');
  assert.equal(cal.phaseOf('2030-03-12'), 0);
  assert.equal(cal.phaseOf('2030-10-01'), 1); // a state begun at the end of the first season's growth
  assert.equal(cal.phaseOf('2031-02-01'), 1); // a bind on the winter visit after one season
  assert.equal(cal.phaseOf('2031-10-01'), 2);
});

// ---- the grown cover of each support (pipeline/cover.mjs) -----------------------------------------------------------

/** A climber of the plant library that holds a cable by itself: the one the designers' screens plant most. */
const CLIMBER = 'clematis-armandi';
/** A straight run of points from a to b, n pieces: the shape of a cable in a test, not a figure about plants. */
const straight = (a, b, n = 20) => Array.from({ length: n + 1 }, (_, i) => a.map((c, k) => Number((c + ((b[k] - c) * i) / n).toFixed(4))));
/** A structure folder of cables and beds, with a post for the graph to stand on, three phases, and the plants given. */
function cableFolder({ cables, beds, plants }) {
  const dir = mkdtempSync(join(tmpdir(), 'bonds-cover-'));
  scratch.push(dir);
  const axes = { up: '+Z', north: '+Y' };
  writeFileSync(join(dir, 'centrelines.json'), JSON.stringify({ units: 'm', axes, members: [{ id: 'POST', width_m: 0.1, depth_m: 0.1, points_m: [[-0.5, 0.5, 0], [-0.5, 0.5, 3]] }] }));
  writeFileSync(join(dir, 'structure.json'), JSON.stringify({ schema: 'bower.structure/1', name: 'cover-test', units: 'm', axes, phases: [{ id: 'y1', year: 1 }, { id: 'y2', year: 2 }, { id: 'y3', year: 3 }], cables, beds, plants }));
  return dir;
}
const RUNS = ['low', 'as_modelled', 'high'];

test('the grown cover: two climbers on one cable from its two ends, each figure a band within the cable\'s length that never falls unless the simulator took stem away, and the old keys as they were', needs, async () => {
  const dir = cableFolder({
    cables: [{ id: 'C', diameter_mm: 6, points_m: straight([0, 0, 0.3], [3, 0, 0.6]) }],
    beds: [{ id: 'b1', at_m: [0, 0, 0] }, { id: 'b2', at_m: [3, 0, 0] }],
    plants: [{ id: 'p1', taxon: CLIMBER, bed: 'b1', climbs: ['C'] }, { id: 'p2', taxon: CLIMBER, bed: 'b2', climbs: ['C'] }],
  });
  const { report, text } = await bondsReport(dir, { sim: S });
  assert.equal(report.grownWith, 'plain');
  const c = report.cover?.supports?.C;
  assert.ok(c, 'the report has the cover of C');
  assert.deepEqual(c.plants, ['p1', 'p2']);
  assert.match(report.cover.what, /measured along its own centre line from its first point/);
  assert.ok(c.by_phase.length > 0);
  assert.deepEqual(c.by_phase.map((p) => p.phase), ['y1', 'y2', 'y3']);
  const bands = c.by_phase.flatMap((p) => [p.together_m, ...Object.values(p.plants)]);
  assert.ok(bands.length > 0);
  for (const b of bands) {
    for (const r of RUNS) assert.ok(typeof b[r] === 'number' && b[r] >= 0 && b[r] <= c.length_m + 1e-9, `${r}: ${b[r]} of ${c.length_m} m`);
    // low and high name the runs; the band is least to most of the three (on the real screen the slow run covered
    // more of some supports than the fast one, its stems finding another way on), and as modelled is within it
    assert.equal(b.least, Math.min(b.low, b.as_modelled, b.high));
    assert.equal(b.most, Math.max(b.low, b.as_modelled, b.high));
    assert.ok(b.least <= b.as_modelled && b.as_modelled <= b.most);
  }
  // together is never less than either plant's, nor more than the two summed
  for (const p of c.by_phase) for (const r of RUNS) {
    assert.ok(p.together_m[r] + 1e-9 >= Math.max(p.plants.p1[r], p.plants.p2[r]));
    assert.ok(p.together_m[r] <= p.plants.p1[r] + p.plants.p2[r] + 1e-9);
  }
  // something is grown on it by the last phase, and it is said
  assert.ok(c.by_phase.at(-1).together_m.as_modelled > 0);
  // a figure that falls from one phase to the next is listed, with what the simulator did then; and only those
  for (const r of RUNS) for (const id of ['p1', 'p2', null]) {
    const seq = c.by_phase.map((p) => (id ? p.plants[id][r] : p.together_m[r]));
    for (let k = 1; k < seq.length; k++) {
      if (seq[k] >= seq[k - 1] - 0.0005) continue;
      const f = report.cover.falls.find((x) => x.run === r && x.plant === id && x.phase === c.by_phase[k].phase);
      assert.ok(f && f.why.length > 0, `${id ?? 'together'} falls by ${c.by_phase[k].phase} (${r}) and the report does not say why`);
    }
  }
  assert.match(text, /COVER OF THE SUPPORTS/);
  assert.match(text, /  C, a cable 3\.\d\d m long, climbed by p1, p2: year 1: /);
  // the old keys as they were: measuring the cover reads the run and changes nothing in it, so the feet are those of
  // the same planting grown without it
  const { bower, plan } = await simulatorInputs(dir, { horti: S.planting, description: S.description });
  const design = S.description.readBower(bower, 'converted');
  const library = S.load.loadGrowable(resolve(S.dir, 'species'), { band: null });
  const sim = new Simulation(S.planting.plantingOn(design.bower, S.planting.parsePlantingPlan(plan), { taxa: library, plantingYear: PLANTING_YEAR_ASSUMED, years: 3, seed: 7 }));
  const { feetByYear } = await import('./bonds.mjs');
  const feet = feetByYear(sim, PLANTING_YEAR_ASSUMED, report.until);
  for (const id of ['p1', 'p2']) for (const row of report.feet.plants[id]) assert.equal(row.as_modelled, feet.get(PLANTING_YEAR_ASSUMED + row.year - 1).get(id).plant);
});

test('a climber that meets its cable at the far end is tied there and grown back along it, and the conversion says so (structure.mjs climberRoute, engine leadWay)', needs, async () => {
  // the bed leads on to D, so the stem is led to C; it meets C nearer C's last point than its first
  const dir = cableFolder({
    cables: [{ id: 'C', diameter_mm: 6, points_m: straight([0.3, 0, 2.6], [0.2, 0, 0.5]) }, { id: 'D', diameter_mm: 6, points_m: straight([0, 0, 0.05], [-0.4, 0, 2]) }],
    beds: [{ id: 'b1', at_m: [0, 0, 0] }],
    plants: [{ id: 'p1', taxon: CLIMBER, bed: 'b1', climbs: ['C'] }],
  });
  const { plan, notes } = await simulatorInputs(dir, { horti: S.planting, description: S.description });
  assert.ok(plan.plants[0].train.leads, 'it is given a lead');
  assert.ok(notes.some((n) => /^p1's bed b1 does not lead on to C: its stem is grown free from the bed to the end of C \(its last point\), tied there and led back along C$/.test(n)), notes.join('\n'));
  assert.ok(!notes.some((n) => /led along none of it/.test(n)));
  const { report } = await bondsReport(dir, { sim: S });
  const c = report.cover.supports.C;
  assert.ok(c.by_phase.length > 0);
  // grown along it, not along none of it: something by year 1, and more by the last phase than by the first
  assert.ok(c.by_phase[0].together_m.as_modelled > 0, JSON.stringify(c.by_phase[0]));
  assert.ok(c.by_phase.at(-1).together_m.as_modelled >= c.by_phase[0].together_m.as_modelled);
  // D, which it is not given, is no support of the cover
  assert.equal(report.cover.supports.D, undefined);
});

/**
 * How near the cable's own line a grown point on it must lie, m: the point is where the stem touches the cable, its
 * radius (3 mm) off the line, and stems.json rounds each figure to 0.01 m (up to 9 mm off in three figures). A few
 * centimetres covers both; a frame turned or moved puts the points metres away.
 */
const ON_CABLE_M = 0.03;

test('stems.json: the grown stems at each cover phase, read at the same instant as the cover, in the design\'s own frame (a stem on the cable lies within a few centimetres of its line, the design standing far from the origin)', needs, async () => {
  const at = [10, -5, 0];
  const dir = cableFolder({
    cables: [{ id: 'C', diameter_mm: 6, points_m: straight([at[0], at[1], 0.3], [at[0] + 2, at[1] + 1, 2.4]) }],
    beds: [{ id: 'b1', at_m: [at[0], at[1], 0] }],
    plants: [{ id: 'p1', taxon: CLIMBER, bed: 'b1', climbs: ['C'] }],
  });
  const { report, stems } = await bondsReport(dir, { sim: S });
  const { stemsText } = await import('./bonds.mjs');
  assert.deepEqual(JSON.parse(stemsText(stems)), stems, 'the text is the same JSON');
  assert.equal(stems.of, report.of);
  assert.equal(stems.run, 'as_modelled');
  assert.equal(stems.frame, 'design');
  assert.deepEqual(stems.not_drawn, ['the low and high runs', 'thickness', 'leaves']);
  const c = report.cover.supports.C;
  assert.deepEqual(stems.phases.map((p) => [p.phase, p.year]), c.by_phase.map((p) => [p.phase, p.year]));
  const line = JSON.parse(readFileSync(join(dir, 'structure.json'), 'utf8')).cables[0].points_m;
  const { alongOf } = await import('./cover.mjs');
  const cum = [0];
  for (let i = 1; i < line.length; i++) cum.push(cum[i - 1] + Math.hypot(...line[i].map((v, k) => v - line[i - 1][k])));
  const off = (p) => {
    const s = alongOf(line, cum, p);
    let i = 1;
    while (i < line.length - 1 && cum[i] < s) i++;
    const t = (s - cum[i - 1]) / (cum[i] - cum[i - 1] || 1);
    return { s, d: Math.hypot(...p.map((v, k) => v - (line[i - 1][k] + t * (line[i][k] - line[i - 1][k])))) };
  };
  let days = -Infinity;
  for (const [k, ph] of stems.phases.entries()) {
    assert.ok(ph.day > days, 'each phase later than the one before');
    days = ph.day;
    assert.equal(ph.counts.stems, ph.stems.length);
    assert.equal(ph.counts.points, ph.stems.reduce((n, s) => n + s.points.length, 0));
    for (const s of ph.stems) {
      assert.equal(s.plant, 'p1');
      assert.ok(Number.isInteger(s.order) && s.order >= 0);
      assert.ok(s.points.length >= 2);
      for (const p of s.points) for (const v of p) assert.equal(v, Math.round(v * 100) / 100);
    }
    assert.ok(ph.stems.some((s) => s.order === 0), 'a stem from the bed');
    // the stretch of C the cover says is held: the stems' points lying on C's line span at least as much of it
    const covered = c.by_phase[k].plants.p1.as_modelled;
    const on = ph.stems.flatMap((s) => s.points.map(off)).filter((o) => o.d <= ON_CABLE_M).map((o) => o.s);
    if (covered > 0.1) {
      assert.ok(on.length > 0, `${ph.phase}: ${covered} m of C covered and no point on it`);
      assert.ok(Math.max(...on) - Math.min(...on) >= covered - 0.05, `${ph.phase}: points on C span ${(Math.max(...on) - Math.min(...on)).toFixed(2)} m against ${covered} m covered`);
    }
  }
  assert.ok(c.by_phase.at(-1).plants.p1.as_modelled > 0.1, 'something of C is covered by the last phase: what this test is about');
});

test('what the simulator said is kept: four climbers of one kind on one cable, and the one that covers none of it was told the cable was already full of stems', needs, async () => {
  const beds = [1, 2, 3, 4].map((k) => ({ id: `b${k}`, at_m: [(k - 1) * 0.1, -0.1, 0] }));
  const dir = cableFolder({
    cables: [{ id: 'C', diameter_mm: 6, points_m: straight([0, 0, 0.3], [0.2, 0, 3]) }],
    beds,
    plants: beds.map((b, k) => ({ id: `p${k + 1}`, taxon: CLIMBER, bed: b.id, climbs: ['C'] })),
  });
  const { report, text } = await bondsReport(dir, { sim: S });
  const said = report.simulator_said;
  assert.ok(said, 'the report keeps what the simulator said');
  for (const r of RUNS) assert.ok(said.runs[r], `the ${r} run`);
  const folds = Object.entries(said.runs.as_modelled);
  assert.ok(folds.length > 0);
  for (const [pid, list] of folds) {
    assert.ok(['p1', 'p2', 'p3', 'p4'].includes(pid));
    for (const f of list) {
      assert.ok(['no_route', 'stopped'].includes(f.kind));
      assert.ok(f.notes >= 1 && f.first_year >= 1 && f.first_year <= f.last_year && f.last_year <= 3);
      assert.equal(typeof f.first_said, 'string');
    }
  }
  // the plant that covers none of C in the last phase was told it was full; and the record is small
  const last = report.cover.supports.C.by_phase.at(-1).plants;
  const none = Object.keys(last).filter((pid) => last[pid].as_modelled === 0);
  assert.ok(none.length > 0, 'one of four is crowded off: the setting this test is about');
  for (const pid of none) assert.ok(said.runs.as_modelled[pid].some((f) => f.what === 'full_of_stems' && f.supports.includes('C')), pid);
  assert.ok(JSON.stringify(said).length < 20000);
  assert.match(text, /WHERE A STEM FOUND NO WAY ON/);
  assert.match(text, /already full of stems/);
});

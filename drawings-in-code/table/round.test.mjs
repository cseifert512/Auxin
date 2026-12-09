// Tests for the plant list (taxa.mjs), a plant's cover by year (plants.cover) and sun on a place (sun.place), each on
// a structure made here, so nothing depends on a working folder: node --test drawings-in-code/table/
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

import { COVER, LEAD, REACH, lengthAfter, speak as plantsSpeak } from './plants.mjs';
import { PLACE, SITTING_M, speak as sunSpeak } from './sun.mjs';
import { LIBRARY, heldTaxa, nearestTaxa, taxaLines, voiceLine } from './taxa.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const core = join(LIBRARY, 'packages', 'core', 'src');
const installed = await import(pathToFileURL(join(core, 'light/site.ts')).href).then(() => true, () => false);
const needs = installed ? {} : { skip: 'skipped: the plant library is not installed (run npm install in Horti-code-ture)' };
const json = (file) => JSON.parse(readFileSync(file, 'utf8'));

function folderOf(structure, members = []) {
  const f = mkdtempSync(join(tmpdir(), 'table-round-'));
  writeFileSync(join(f, 'structure.json'), JSON.stringify({ schema: 'bower.structure/1', units: 'm', axes: { up: '+Z', north: '+Y' }, ...structure }));
  writeFileSync(join(f, 'centrelines.json'), JSON.stringify({ sample_spacing_m: 0.1, members }));
  return f;
}

// --- the plant list ----------------------------------------------------------------------------

test('the plant list has one line per plant the library holds, sorted by how it holds on, the trees last', () => {
  const lines = taxaLines();
  assert.equal(lines.length, heldTaxa().length);
  const kinds = lines.map((l) => (/twines its own stem/.test(l) ? 0 : /leaf stalks/.test(l) ? 1 : /tendrils/.test(l) ? 2 : /roots along/.test(l) ? 3 : /scrambles/.test(l) ? 4 : 5));
  assert.deepEqual(kinds, [...kinds].sort((a, b) => a - b));
});

test('a word finds a plant by a common name: "honeysuckle" finds the Lonicera, and "ivy" the Hedera', () => {
  const lines = taxaLines('honeysuckle');
  assert.ok(lines.some((l) => l.startsWith('lonicera-periclymenum-graham-thomas ')));
  assert.ok(lines.every((l) => l.startsWith('lonicera-')));
  assert.ok(taxaLines('IVY').some((l) => l.startsWith('hedera-helix ')));
  assert.ok(taxaLines('etoile').some((l) => l.startsWith('clematis-viticella-etoile-violette ')), 'accents ignored');
});

test('each line gives the grasp with its standing, the stem length band, and whether there is a growth model', () => {
  const [lon] = taxaLines('graham thomas');
  const m = json(join(LIBRARY, 'species', 'lonicera-periclymenum-graham-thomas', 'model.json')).params['attachment.maxGraspDiameterMm'];
  assert.match(lon, new RegExp(`most ${m.value} mm \\(`));
  assert.match(lon, /growth model: yes/);
  const [plane] = taxaLines('london plane');
  assert.match(plane, /^platanus-x-hispanica /);
  assert.match(plane, /growth model: none, so the simulator cannot grow it/);
  assert.match(plane, /a tree: stays in its bed/);
  const [willow] = taxaLines('salix alba');
  assert.match(willow, /a tree: can be led and tied along the structure/);
});

test('the command prints UTF-8: Étoile and × come through', () => {
  const r = spawnSync(process.execPath, [join(here, 'taxa.mjs'), 'clematis'], { encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  assert.match(r.stdout, /Étoile Violette/);
  assert.ok(!r.stdout.includes('�'));
});

test('a name the library does not hold is offered the nearest by its common names as well as its ids', () => {
  const held = heldTaxa();
  assert.ok(nearestTaxa('honeysuckle', held).includes('lonicera-periclymenum-graham-thomas'));
  assert.ok(nearestTaxa('London plane', held).includes('platanus-x-hispanica'));
  assert.ok(nearestTaxa('hedera-helx', held).includes('hedera-helix'), 'a slip of the keys still found');
  assert.deepEqual(nearestTaxa('zzzzzzzz', held), []);
});

test('a voice line escapes every character past ASCII, so any reader decodes it', () => {
  const line = voiceLine({ name: "Clematis 'Étoile Violette'", x: 'Platanus × hispanica' });
  assert.match(line, /^[\x00-\x7f]*$/);
  assert.equal(JSON.parse(line).x, 'Platanus × hispanica');
});

// --- cover by year ---------------------------------------------------------------------------

const climbing = () => ({
  phases: [{ id: 'y0', year: 0 }, { id: 'y2', year: 2 }, { id: 'y5', year: 5 }],
  beds: [{ id: 'E', at_m: [0, 0, 0] }],
  cables: [
    { id: 'c1', diameter_mm: 4, surface: 'smooth', points_m: [[0, 0, 0.5], [0, 0, 1.75], [0, 0, 3]] },
    { id: 'c2', diameter_mm: 4, surface: 'smooth', points_m: [[0, 0.5, 3], [0, 0.5, 4], [0, 0.5, 6]] },
  ],
  plants: [{ id: 'P', taxon: 'lonicera-periclymenum-graham-thomas', bed: 'E', climbs: ['c1', 'c2'] }],
});

test('cover: the route in stretches, the air from the bed and between cables each its own with on null, named in the note', async () => {
  const out = await plantsSpeak(folderOf(climbing()));
  const check = out.checks.find((c) => c.id === COVER);
  assert.equal(check.measure, true);
  const n = out.notes.find((x) => x.check === COVER);
  assert.equal(n.says, 'fine');
  assert.equal(n.measure, true);
  assert.deepEqual(n.figures.route.map((s) => s.on), [null, 'c1', null, 'c2']);
  assert.deepEqual(n.figures.route.map((s) => [s.from_m, s.to_m]), [[0, 0.5], [0, 2.5], [0, 0.5], [0, 3]]);
  assert.equal(n.figures.route_m, 6.5);
  assert.match(n.text, /0\.5 m from the bed to the first thing it climbs and 0\.5 m from one support to the next is through the air/);
  assert.deepEqual(Object.keys(n.figures.by_phase), ['y0', 'y2', 'y5']);
  for (const b of Object.values(n.figures.by_phase)) assert.ok(b.slow_m <= b.fast_m && b.fast_m <= n.figures.route_m);
});

test('cover and reach rest on one sum: the first phase whose fast end gets to the end is the season reach gives', async () => {
  const s = climbing();
  s.phases = Array.from({ length: 11 }, (_, y) => ({ id: `y${y}`, year: y }));
  const out = await plantsSpeak(folderOf(s));
  const cover = out.notes.find((x) => x.check === COVER).figures;
  const reach = out.notes.find((x) => x.check === REACH).figures;
  const first = (end) => s.phases.find((p) => cover.by_phase[p.id][end] >= cover.route_m)?.year ?? null;
  assert.equal(first('fast_m'), reach.seasons.fast_end);
  assert.equal(first('slow_m'), reach.seasons.slow_end);
  const model = json(join(LIBRARY, 'species', 'lonicera-periclymenum-graham-thomas', 'model.json'));
  assert.equal(cover.by_phase.y0.slow_m, Math.round(lengthAfter(model, 0) * 1000) / 1000, 'year 0 is the nursery cane');
});

test('cover is asked only of a climber: a plant that does not climb has no route to cover; the Clematis is measured, its name whole', async () => {
  const s = climbing();
  s.plants[0].taxon = 'sarcococca-confusa'; // does not climb: no cover asked
  s.plants.push({ id: 'Q', taxon: 'clematis-viticella-etoile-violette', bed: 'E', climbs: ['c1'] });
  const out = await plantsSpeak(folderOf(s));
  assert.ok(!out.notes.some((x) => x.check === COVER && x.about.includes('P')), 'a plant that does not climb has no route to cover');
  const q = out.notes.find((x) => x.check === COVER && x.about.includes('Q'));
  assert.equal(q.says, 'fine');
  assert.match(q.text, /Étoile/);
});

// --- sun on a place --------------------------------------------------------------------------

// a 4 m beam, 0.3 m by 0.3 m, 2.5 m up and running east to west 0.6 m south of the seat's middle
const beam = [{ id: 'B', width_m: 0.3, depth_m: 0.3, points_m: Array.from({ length: 41 }, (_, i) => [-2 + i * 0.1, -0.6, 2.5]) }];
const sited = (places) => ({ site: { latitude_deg: 51.5, north_deg: 0, ground: { type: 'flat', level_m: 0 } }, places });

test('sun.place: hours at the middle of each place, the open one getting every hour the day has, the timber alone in the way', needs, async () => {
  const out = await sunSpeak(folderOf(sited([{ id: 'SEAT', at: [0, 0], size: [2, 1], turned: 0, headroom_m: 2.2, note: '' }, { id: 'OPEN', at: [30, 30], size: [1, 1], turned: 0, headroom_m: 2.2, note: '' }]), beam));
  const check = out.checks.find((c) => c.id === PLACE);
  assert.equal(check.measure, true);
  assert.deepEqual(check.places, { fine: 2, costs: 0, no: 0, unknown: 0 });
  const seat = out.notes.find((n) => n.check === PLACE && n.about[0] === 'SEAT');
  const open = out.notes.find((n) => n.check === PLACE && n.about[0] === 'OPEN');
  assert.equal(open.figures.hours_midsummer, open.figures.possible_hours_midsummer);
  assert.equal(open.figures.afternoon_shaded_share, 0);
  assert.ok(seat.figures.hours_midsummer < open.figures.hours_midsummer, 'the beam to the south takes sun from the seat');
  assert.ok(seat.figures.afternoon_shaded_share > 0);
  assert.ok(seat.figures.hours_march <= open.figures.hours_march);
  assert.equal(seat.figures.sit_m, SITTING_M.value);
  assert.ok(seat.rests_on.some((f) => f.id === 'SEAT.sit_m' && f.status === 'guess'));
  assert.match(seat.text, /Leaves are not counted, because the plant library gives no crown, so the shade by year 5 is not known/);
  assert.match(seat.text, /nothing off the structure \(a wall, a neighbour\) is known to it/);
});

test('sun.place: a structure with no places key has no place check; one with no latitude says unknown', needs, async () => {
  const none = await sunSpeak(folderOf({ site: { latitude_deg: 51.5 } }, beam));
  assert.ok(!none.checks.some((c) => c.id === PLACE));
  const nowhere = await sunSpeak(folderOf({ places: [{ id: 'SEAT', at: [0, 0] }] }, beam));
  const n = nowhere.notes.find((x) => x.check === PLACE);
  assert.equal(n.says, 'unknown');
  assert.equal(nowhere.checks.find((c) => c.id === PLACE).places.unknown, 1);
});

test('cover stops a climber at air wider than the library says its shoot stands out unsupported, as the simulator refuses it', async () => {
  const s = climbing();
  s.beds[0].at_m = [0, -1.5, 0.5]; // 1.5 m from the start of c1
  const out = await plantsSpeak(folderOf(s));
  const n = out.notes.find((x) => x.check === COVER);
  const reach = json(join(LIBRARY, 'species', 'lonicera-periclymenum-graham-thomas', 'model.json')).params['mechanics.searcherReachM'];
  assert.ok(n.figures.route[0].to_m > reach.value);
  assert.equal(n.figures.stops_at_m, 0);
  for (const b of Object.values(n.figures.by_phase)) assert.deepEqual(b, { slow_m: 0, fast_m: 0 });
  assert.match(n.text, new RegExp(`The library gives ${reach.value} m .* as the farthest a shoot of it stands out unsupported, and the air from its bed is 1\.5 m`));
  assert.ok(n.rests_on.some((f) => f.id.endsWith('mechanics.searcherReachM')));
});

test('sun.place by phase: only the timber there that year shades the place; with no lines coming and going there is no by_phase', needs, async () => {
  const s = { ...sited([{ id: 'SEAT', at: [0, 0] }]), phases: [{ id: 'y0', year: 0 }, { id: 'y5', year: 5 }, { id: 'y10', year: 10 }], lines: { B: { phases: { from: null, until: 'y5' } } } };
  const out = await sunSpeak(folderOf(s, beam));
  const f = out.notes.find((n) => n.check === PLACE).figures;
  assert.ok(f.by_phase.y0.afternoon_shaded_share > 0, 'the beam is there at planting');
  assert.equal(f.by_phase.y5.afternoon_shaded_share, 0, 'taken away at the start of y5');
  assert.equal(f.by_phase.y10.hours_midsummer, f.possible_hours_midsummer);
  assert.equal(f.afternoon_shaded_share, f.by_phase.y0.afternoon_shaded_share, 'the plain figure counts every line drawn');
  delete s.lines;
  const plain = (await sunSpeak(folderOf(s, beam))).notes.find((n) => n.check === PLACE).figures;
  assert.equal(plain.by_phase, undefined);
});

test('sun.place: a neighbour shades in every year; a 4 m wall due south takes the March noon sun, one due north does not', needs, async () => {
  const wall = (y) => ({ id: 'WALL', at: [0, y], size: [6, 0.3], turned: 0, height_m: 4, base_m: 0, note: '' });
  const at = (blocks) => sunSpeak(folderOf({ ...sited([{ id: 'SEAT', at: [0, 0] }]), blocks }, []));
  const open = (await at([])).notes.find((n) => n.check === PLACE).figures;
  const south = (await at([wall(-0.6)])).notes.find((n) => n.check === PLACE);
  const north = (await at([wall(0.6)])).notes.find((n) => n.check === PLACE).figures;
  assert.ok(south.figures.hours_march < open.hours_march - 1, 'shaded through the middle of a March day');
  assert.equal(north.hours_march, open.hours_march, 'a wall to the north takes no March sun');
  assert.ok(south.figures.afternoon_shaded_by_blocks > 0);
  assert.equal(south.figures.afternoon_shaded_by_timber, 0);
  assert.deepEqual(south.figures.blocks_counted, ['WALL']);
  assert.match(south.text, /the neighbours shade \d+% of a midsummer afternoon \(noon to six by the sun\), the timber 0% more/);
});

// --- a route is one path; the free stem from the bed ---------------------------------------------

const crossing = () => ({
  phases: [{ id: 'y0', year: 0 }, { id: 'y5', year: 5 }],
  beds: [{ id: 'E', at_m: [0, 0, 0.5], radius_m: 0.4 }],
  cables: [
    { id: 'c3', diameter_mm: 4, surface: 'smooth', points_m: [[0, 0, 1], [1, 0, 1], [2, 0, 1], [3, 0, 1]] },
    { id: 'c4', diameter_mm: 4, surface: 'smooth', points_m: [[1, 0.1, 1], [1, 0.1, 2], [1, 0.1, 3]] },
  ],
  plants: [{ id: 'P', taxon: 'lonicera-periclymenum-graham-thomas', bed: 'E', climbs: ['c3', 'c4'] }],
});

test('a route is one path: the note says where a plant leaves each cable, and the length of a cable on nobody\'s route, with the offer', async () => {
  const out = await plantsSpeak(folderOf(crossing()));
  const p = out.notes.find((n) => n.check === COVER && n.about[0] === 'P');
  assert.match(p.text, /It climbs 1\.0 m of c3 \(3\.0 m long, from 0\.0 m to 1\.0 m along it\), leaving it where c4 comes nearest and all of c4 \(2\.0 m long\)\./);
  const c3 = out.notes.find((n) => n.check === COVER && n.about[0] === 'c3');
  assert.equal(c3.figures.on_no_route_m, 2);
  assert.equal(c3.figures.on_routes_m, 1);
  assert.ok(c3.moves.some((mv) => mv.words === 'Another plant on c3 alone would cover it.'));
  assert.ok(!out.notes.some((n) => n.check === COVER && n.about[0] === 'c4'), 'a cable climbed whole has no such note');
  const reach = out.notes.find((n) => n.check === REACH);
  assert.match(reach.text, /leaving it where c4 comes nearest/);
});

test('lead: free stem from the bed past the library\'s unsupported reach is no, with the bed moved as a move; within it fine; no figure unknown', async () => {
  const reach = json(join(LIBRARY, 'species', 'lonicera-periclymenum-graham-thomas', 'model.json')).params['mechanics.searcherReachM'].value;
  const near = (await plantsSpeak(folderOf(crossing()))).notes.find((n) => n.check === LEAD);
  assert.equal(near.says, 'fine');
  const s = crossing();
  s.beds[0].at_m = [-1.2, 0, 0.5]; // 1.3 m from c3's start
  s.plants.push({ id: 'Q', taxon: 'clematis-viticella-etoile-violette', bed: 'E', climbs: ['c4'] });
  const out = await plantsSpeak(folderOf(s));
  const no = out.notes.find((n) => n.check === LEAD && n.about[0] === 'P');
  assert.equal(no.says, 'no');
  assert.ok(no.figures.free_m > reach);
  assert.match(no.text, new RegExp(`the library gives ${reach} m .* as the farthest a shoot of it stands out unsupported`));
  const bed = no.moves.find((mv) => mv.do === 'bed');
  assert.ok(Math.hypot(bed.at[0] - 0, bed.at[1] - 0, 0.5) <= reach + 1e-9, 'the bed moved within reach of where it starts');
  assert.match(bed.command, /^python -m bower\.table bed .* E --at=/);
  assert.ok(no.moves.some((mv) => /A cane or a starter line/.test(mv.words)));
  const q = out.notes.find((n) => n.check === LEAD && n.about[0] === 'Q');
  assert.equal(q.says, 'unknown');
  assert.match(q.text, /mechanics\.searcherReachM/);
  assert.deepEqual(out.checks.find((c) => c.id === LEAD).plants, { fine: 0, costs: 0, no: 1, unknown: 1 });
});

test('thickness by phase: each trained stem\'s foot at every phase in the thickness note, with its standing or the library figure missing', async () => {
  const release = resolve(here, '../../releases/crossed-willows-v1');
  const f = mkdtempSync(join(tmpdir(), 'table-round-'));
  for (const n of ['structure.json', 'centrelines.json']) writeFileSync(join(f, n), readFileSync(join(release, n)));
  const s = json(join(f, 'structure.json'));
  s.phases = [{ id: 'y0', year: 0 }, { id: 'y3', year: 3 }, { id: 'y10', year: 10 }];
  for (const m of s.living_members) if (m.counts) m.counts.by = 'y10';
  writeFileSync(join(f, 'structure.json'), JSON.stringify(s));
  const out = await plantsSpeak(f);
  const n = out.notes.find((x) => x.check === 'living.thick');
  const t = n.figures.thickness_by_phase;
  assert.deepEqual(Object.keys(t), ['y0', 'y3', 'y10']);
  assert.equal(t.y0.from, 'stock');
  assert.equal(t.y0.status, 'given');
  assert.equal(t.y3.status, 'unknown');
  assert.match(t.y3.missing, /^a stem of salix-alba measured at the foot 3 seasons after planting .*species\/salix-alba\/observations\.json$/);
  assert.ok(['guess', 'book', 'measured'].includes(t.y10.status) || t.y10.status === 'unknown');
  assert.deepEqual(out.stems[n.about[0]], t, 'the drawing reads the same rows');
});

// --- what a grown run hides, and the shade of its leaves ----------------------------------------

test('hides: leaves in front of a wall hide it in June; a deciduous leaf not in January, an evergreen still; stems and timber alone are the floor', async () => {
  const { hidesOf } = await import('../pipeline/hides.mjs');
  const structure = {
    site: { latitude_deg: 51.5, ground: { level_m: 0 } },
    phases: [{ id: 'y0', year: 0 }, { id: 'y1', year: 1 }],
    places: [{ id: 'path', at: [0, -0.8] }],
    blocks: [{ id: 'wall', at: [0, 1], size: [7, 0.3], turned: 0, height_m: 3 }],
  };
  const start = Date.parse('2027-03-01T00:00:00Z');
  const dayOf = (iso) => Math.round((Date.parse(`${iso}T00:00:00Z`) - start) / 86_400_000);
  const leaf = (evergreen) => ({ plantId: 'P', stemId: 's', position: [0, 0.3, 1.2], direction: [0, 0, 1], lengthM: 1, firstYear: 2027, lastYear: null, evergreen, bornDay: 10, removedDay: -1 });
  const growth = (evergreen) => ({ start: '2027-03-01', lastDay: dayOf('2027-12-31'), thickening: { tipRadiusMm: 2 }, stems: [], leaves: [leaf(evergreen), { ...leaf(evergreen), position: [0, -0.8, 2.2] }], seasons: [{ plantId: 'P', year: 2027, leafFlush: [dayOf('2027-04-01'), dayOf('2027-04-20')], leafFall: [dayOf('2027-10-20'), dayOf('2027-11-10')] }] });
  const sunUp = [{ direction: { x: 0, y: 0, z: 1 }, hours: 1 }]; // the sun straight overhead, through the leaf over the eye
  const run = (evergreen) => hidesOf({ structure, centrelines: { members: [] }, growth: growth(evergreen), dayOf, yearOfPhase: (n) => 2027 + n - 1, afternoonSun: sunUp, silhouette: (l) => Math.PI * l * l, projection: 1 });
  const dec = run(false);
  const [row] = dec.rows;
  assert.equal(row.block, 'wall');
  assert.equal(row.from, 'path');
  assert.deepEqual(Object.keys(row.hidden_with_leaves_by_year), ['y1'], 'year 0 is the planting day: nothing grown to hide');
  assert.ok(row.hidden_with_leaves_by_year.y1.midsummer > 0.1);
  assert.equal(row.hidden_with_leaves_by_year.y1.midwinter, 0, 'a deciduous leaf has fallen by January');
  assert.equal(row.hidden_share_by_year.y1, 0, 'no stems, no timber: the floor is nothing');
  const ever = run(true).rows[0];
  assert.equal(ever.hidden_with_leaves_by_year.y1.midwinter, ever.hidden_with_leaves_by_year.y1.midsummer);
  const [shade] = dec.shade;
  assert.equal(shade.afternoon_shaded_share_with_leaves_by_year.y1, 1);
  assert.equal(shade.afternoon_shaded_share_without_leaves_by_year.y1, 0);
});

test('hides in the plants\' voice: from a grown run of this very state, the run named; stale or missing, unknown with the command first', async () => {
  const s = { ...sited([{ id: 'path', at: [0, -0.8] }]), phases: [{ id: 'y0', year: 0 }, { id: 'y5', year: 5 }], blocks: [{ id: 'wall', at: [0, 1], size: [7, 0.3], turned: 0, height_m: 3 }], plants: [] };
  const f = folderOf(s);
  const none = await plantsSpeak(f, null, { grown: join(f, 'no-such.json') });
  const n0 = none.notes.find((n) => n.check === 'grown.hides');
  assert.equal(n0.says, 'unknown');
  assert.match(n0.text, /^No grown run for this folder/);
  const offer = n0.moves.find((mv) => mv.do === 'grow');
  assert.equal(offer.command, `python -m bower.table grow ${f}`);
  // the command offered is one the table takes: its usage lists `python -m bower.table grow <working folder>`
  const usage = readFileSync(join(here, '..', '..', 'bower-blender', 'bower', 'table.py'), 'utf8');
  const listed = [...usage.matchAll(/python -m bower\.table (\w+) <working folder>/g)].map((m) => m[1]);
  assert.ok(listed.includes('grow'), 'the table\'s usage lists a grow move');
  assert.equal(offer.command.split(' ').slice(0, 4).join(' '), 'python -m bower.table grow');
  assert.ok(n0.text.includes(offer.command), 'the note says the same command it offers');
  const shown = (await plantsSpeak(f, null, { grown: join(f, 'no-such.json'), shown: 'work/x' })).notes.find((n) => n.check === 'grown.hides');
  assert.equal(shown.moves.find((mv) => mv.do === 'grow').command, 'python -m bower.table grow work/x', 'the folder as the table was given it');
  const { state } = await import('./plants.mjs');
  const report = (of) => ({ schema: 'drawings-in-code.bonds/1', of, seed: 7, simulator: 'abc', members: [], hides: { seed: 7, sample_m: 0.25, leaves_in_run: true, leafProjection: { value: 0.5, status: 'provisional_design_assumption' }, rows: [{ from: 'path', block: 'wall', samples: 100, hidden_share_by_year: { y5: 0.1 }, hidden_with_leaves_by_year: { y5: { midsummer: 0.6, midwinter: 0.35 } }, hidden_by_timber_by_year: { y5: 0.05 } }], shade: [{ place: 'path', afternoon_shaded_share_with_leaves_by_year: { y5: 0.4 }, afternoon_shaded_share_without_leaves_by_year: { y5: 0.1 } }] } });
  const file = join(f, 'bonds.json');
  writeFileSync(file, JSON.stringify(report(state(f))));
  const out = await plantsSpeak(f, null, { grown: file });
  const h = out.notes.find((n) => n.check === 'grown.hides');
  assert.equal(h.says, 'fine');
  assert.equal(h.measure, true);
  assert.match(h.text, /^wall seen from path: by y5 about 60% hidden in June and 35% in January with the leaves, at least 10% by timber and stems alone\./);
  assert.match(h.text, /a guess/);
  assert.match(h.text, /a floor/);
  assert.match(h.text, /seed 7/);
  assert.deepEqual(h.figures.hidden_with_leaves_by_year, { y5: { midsummer: 0.6, midwinter: 0.35 } });
  const sh = out.notes.find((n) => n.check === 'grown.shade');
  assert.deepEqual(sh.figures.afternoon_shaded_share_with_leaves_by_year, { y5: 0.4 });
  writeFileSync(file, JSON.stringify(report('an earlier state')));
  const stale = (await plantsSpeak(f, null, { grown: file })).notes.find((n) => n.check === 'grown.hides');
  assert.equal(stale.says, 'unknown');
  assert.match(stale.text, /^The folder has changed since it was last grown, so that run's figures are stale/);
  assert.equal(stale.figures.hidden_with_leaves_by_year, undefined);
});

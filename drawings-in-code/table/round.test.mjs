// Tests for the plant list (taxa.mjs), a plant's cover by year (plants.cover) and sun on a place (sun.place), each on
// a structure made here, so nothing depends on a working folder: node --test drawings-in-code/table/
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

import { COVER, CROWDING_ON, GCOVER, LEAD, LEADERS, LEAF, NO_STOCK_WORDS, OFF, POT, REACH, STEM_BAND_SHORT, WATER, bedPlace, lengthAfter, limbsOf, openLibrary, plantedModel, renameNewIds, HANDOVER_SHORT, speak as plantsSpeak } from './plants.mjs';
import { PLACE, SITTING_M, speak as sunSpeak } from './sun.mjs';
import { LEAVES, LEAVES_UNSAID, LIBRARY, heldTaxa, nearestTaxa, replantedOf, taxaLines, voiceLine } from './taxa.mjs';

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

test('each line says whether the kind keeps its leaves in winter, from the library, and "evergreen" finds those that do', () => {
  const lines = taxaLines();
  assert.ok(lines.length > 0, 'the library holds kinds');
  const answers = [...Object.values(LEAVES), LEAVES_UNSAID];
  const yearly = new Set(heldTaxa().filter((t) => replantedOf(t.profile).replanted).map((t) => t.id));
  for (const l of lines) assert.equal(answers.filter((a) => l.includes(`leaves: ${a}`)).length, yearly.has(l.split(' ')[0]) ? 0 : 1, l);
  assert.ok(lines.some((l) => l.includes(`leaves: ${LEAVES.evergreen}`)), 'at least one kind keeps its leaves');
  assert.ok(lines.some((l) => l.includes(`leaves: ${LEAVES.deciduous}`)), 'at least one kind is bare in winter');
  for (const t of heldTaxa()) {
    const [line] = taxaLines(t.id).filter((l) => l.startsWith(`${t.id} `));
    const v = t.profile?.leafHabit?.value;
    // a kind put in new each year: that, in place of a leaf habit that never shows through a UK winter outdoors
    if (yearly.has(t.id)) assert.ok(line.includes('an annual here, replanted each May') && !line.includes('leaves: '), line);
    else assert.ok(line.includes(`leaves: ${LEAVES[v] ?? LEAVES_UNSAID}`), t.id);
  }
  const ever = taxaLines('evergreen');
  assert.ok(ever.length > 0);
  assert.ok(ever.every((l) => /\((semi-)?evergreen, /.test(l)), 'only the kinds the library calls evergreen or semi-evergreen');
  assert.ok(!ever.some((l) => yearly.has(l.split(' ')[0])), 'not a kind put in new each year');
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
  const n = out.notes.find((x) => x.check === COVER && x.short !== HANDOVER_SHORT);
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
  const cover = out.notes.find((x) => x.check === COVER && x.short !== HANDOVER_SHORT).figures;
  // Graham Thomas has no length of stem in the library: its reach is told in the one note for that missing figure,
  // each plant's own answer kept whole under figures.notes
  const told = out.notes.find((x) => x.check === REACH);
  assert.equal(told.figures.missing, 'architecture.maxStemLengthM');
  const reach = told.figures.notes.find((x) => x.check === REACH && x.about[0] === 'P').figures;
  const first = (end) => s.phases.find((p) => cover.by_phase[p.id][end] >= cover.route_m)?.year ?? null;
  assert.equal(first('fast_m'), reach.seasons.fast_end);
  assert.equal(first('slow_m'), reach.seasons.slow_end);
  const model = json(join(LIBRARY, 'species', 'lonicera-periclymenum-graham-thomas', 'model.json'));
  assert.equal(cover.by_phase.y0.slow_m, Math.round(lengthAfter(model, 0) * 1000) / 1000, 'year 0 is the nursery cane');
});

test('cover has every year to the last phase, not only the phases: each year a phase has agrees with it, each support\'s share sums to the route\'s, and a support finished between phases is said', async () => {
  const s = climbing(); // phases at years 0, 2 and 5
  const out = await plantsSpeak(folderOf(s));
  const n = out.notes.find((x) => x.check === COVER && x.short !== HANDOVER_SHORT && x.about[0] === 'P');
  const ys = n.figures.by_year;
  assert.ok(ys.length > 0);
  assert.deepEqual(ys.map((r) => r.year), [1, 2, 3, 4, 5], 'years 1 to the last phase\'s');
  for (const p of s.phases.filter((x) => x.year > 0)) {
    const r = ys.find((x) => x.year === p.year);
    assert.equal(r.slow_m, n.figures.by_phase[p.id].slow_m);
    assert.equal(r.fast_m, n.figures.by_phase[p.id].fast_m);
  }
  const air = n.figures.route.filter((x) => x.on === null);
  for (const r of ys) {
    assert.deepEqual(Object.keys(r.on).sort(), ['c1', 'c2']);
    for (const end of ['slow', 'fast']) {
      const onSupports = r.on.c1[`${end}_m`] + r.on.c2[`${end}_m`];
      assert.ok(onSupports <= r[`${end}_m`] + 1e-9, 'never more on the supports than along the route');
      assert.ok(onSupports >= r[`${end}_m`] - air.reduce((a, x) => a + x.to_m, 0) - 1e-9, 'the route less its air at most');
      assert.ok(r.on.c1[`${end}_m`] <= n.figures.way_on.c1.of_m && r.on.c2[`${end}_m`] <= n.figures.way_on.c2.of_m);
    }
  }
  for (let k = 1; k < ys.length; k++) assert.ok(ys[k].fast_m >= ys[k - 1].fast_m && ys[k].slow_m >= ys[k - 1].slow_m, 'never less a year later');
  const phaseYears = new Set(s.phases.map((p) => p.year));
  for (const [sid, w] of Object.entries(n.figures.way_on)) {
    const off = [w.end_year.fast, w.end_year.slow].some((y) => y !== null && !phaseYears.has(y));
    assert.equal(n.text.includes(`its way on ${sid} (`), off, `${sid}: said exactly where its end falls between phases`);
    if (w.end_year.fast !== null) assert.ok(ys.find((r) => r.year === w.end_year.fast).on[sid].fast_m >= w.of_m - 0.001);
  }
});

test('cover by bed: each bed\'s supports and how much is covered by year, least first, a support climbed from two beds counted in each, each bed placed by its end in the structure\'s compass', async () => {
  // a long plan running along x: bed W at the west end, bed E at the east end; cW only from W, cM from both, cE only from E
  const cable = (id, x) => ({ id, diameter_mm: 4, surface: 'smooth', points_m: [[x, 0, 0.3], [x, 0, 1.5], [x, 0, 3]] });
  const s = {
    phases: [{ id: 'y1', year: 1 }, { id: 'y4', year: 4 }],
    beds: [{ id: 'W', at_m: [0.2, 0, 0], radius_m: 0.3 }, { id: 'E', at_m: [9.8, 0, 0], radius_m: 0.3 }],
    cables: [cable('cW', 0), { id: 'cM', diameter_mm: 4, surface: 'smooth', points_m: [[0, 0.1, 3], [5, 0.1, 3], [10, 0.1, 3]] }, cable('cE', 10)],
    plants: [
      { id: 'A', taxon: 'lonicera-periclymenum-graham-thomas', bed: 'W', climbs: ['cW', 'cM'] },
      { id: 'B', taxon: 'lonicera-periclymenum-graham-thomas', bed: 'E', climbs: ['cE'] },
    ],
  };
  const out = await plantsSpeak(folderOf(s));
  const n = out.notes.find((x) => x.check === COVER && x.short !== HANDOVER_SHORT && x.group === 'beds');
  assert.ok(n, 'a cover-by-bed note');
  assert.equal(n.measure, true);
  assert.deepEqual(n.about, ['E', 'W']);
  assert.deepEqual(n.figures.beds.W.supports, ['cM', 'cW']);
  assert.deepEqual(n.figures.beds.E.supports, ['cE']);
  assert.equal(n.figures.beds.W.place.side, 'west');
  assert.equal(n.figures.beds.E.place.side, 'east');
  assert.match(n.text, /W \(west end, at 0\.2, 0\.0\)/);
  assert.match(n.text, /E \(east end, at 9\.8, 0\.0\)/);
  assert.ok(n.figures.by_year.length > 0);
  assert.deepEqual(n.figures.by_year.map((r) => r.year), [1, 2, 3, 4]);
  for (const r of n.figures.by_year) for (const b of ['W', 'E']) {
    const x = r.beds[b];
    assert.ok(x.slow_m <= x.fast_m && x.fast_m <= x.of_m + 1e-9, `${b} by year ${r.year}`);
  }
  // each bed's total is its supports' lengths; least first in the words
  assert.ok(Math.abs(n.figures.by_year[0].beds.E.of_m - 2.7) < 1e-6);
  assert.ok(Math.abs(n.figures.by_year[0].beds.W.of_m - 12.7) < 1e-6);
  const y4 = n.figures.by_year.find((r) => r.year === 4).beds;
  const first = y4.W.slow_m < y4.E.slow_m || (y4.W.slow_m === y4.E.slow_m && y4.W.fast_m < y4.E.fast_m) ? 'W' : 'E';
  assert.ok(n.text.split('By y4 (year 4): ')[1].startsWith(`${first} (`), 'the bed least covered comes first');
  // cM climbed from both beds: B now climbs it too, so it counts at both
  const s2 = structuredClone(s);
  s2.plants[1].climbs = ['cE', 'cM'];
  const n2 = (await plantsSpeak(folderOf(s2))).notes.find((x) => x.check === COVER && x.short !== HANDOVER_SHORT && x.group === 'beds');
  assert.deepEqual(n2.figures.shared, ['cM']);
  assert.ok(n2.figures.beds.E.supports.includes('cM') && n2.figures.beds.W.supports.includes('cM'));
  assert.match(n2.text, /cM is climbed from two beds or more and counted in each/);
});

test('a bed\'s place on a compact plan is its compass side from the plan\'s middle, turned by site.north_deg', () => {
  const plan = { middle: [0, 0], size: [4, 4] };
  assert.equal(bedPlace({ at_m: [0, 1.5, 0] }, plan, 0).side, 'north');
  assert.equal(bedPlace({ at_m: [1.5, 0, 0] }, plan, 0).side, 'east');
  assert.equal(bedPlace({ at_m: [0, 1.5, 0] }, plan, 90).side, 'west', 'true north 90 degrees clockwise from +Y puts +Y to the west');
  assert.equal(bedPlace({ at_m: [0.1, 0, 0], radius_m: 0.3 }, plan, 0).side, 'middle');
  assert.equal(bedPlace({ at_m: [9, 0, 0] }, { middle: [5, 0], size: [10, 1] }, 0).words, 'east end, at 9.0, 0.0');
  assert.equal(bedPlace({ at_m: null }, plan, 0), null);
});

test('a climber\'s stated stock is where year 0 starts: further along by the difference, never past the library\'s pace from there, and said so', async () => {
  const model = json(join(LIBRARY, 'species', 'lonicera-periclymenum-graham-thomas', 'model.json'));
  const cane = lengthAfter(model, 0);
  assert.ok(cane > 0, 'the library gives Graham Thomas a nursery cane');
  const stock = Math.round(cane * 2 * 1000) / 1000; // a design figure made in this test: twice the library's cane
  assert.equal(lengthAfter(plantedModel(model, { stock: { length_m: stock } }), 0), stock);
  assert.equal(plantedModel(model, { stock: { diameter_mm: 8 } }), model, 'no length stated: the library\'s model, untouched');
  const phased = () => ({ ...climbing(), phases: Array.from({ length: 6 }, (_, y) => ({ id: `y${y}`, year: y })) });
  const without = await plantsSpeak(folderOf(phased()));
  const s = phased();
  s.plants[0].stock = { length_m: stock };
  const withStock = await plantsSpeak(folderOf(s));
  const coverOf = (out) => out.notes.find((x) => x.check === COVER && x.short !== HANDOVER_SHORT && x.about[0] === 'P');
  const [a, b] = [coverOf(without), coverOf(withStock)];
  const R = a.figures.route_m;
  const rows = Object.keys(a.figures.by_phase);
  assert.ok(rows.length > 0);
  for (const id of rows) {
    for (const end of ['slow_m', 'fast_m']) {
      const [x, y] = [a.figures.by_phase[id][end], b.figures.by_phase[id][end]];
      assert.ok(y - x >= -1e-9 && y - x <= stock - cane + 1e-3, `${id} ${end}: ${y} against ${x}: never past the pace from the stock`);
      if (y < R) assert.ok(Math.abs(y - x - (stock - cane)) < 2e-3, `${id} ${end}: further along by the difference, ${y - x}`);
    }
  }
  assert.ok(b.figures.by_phase.y1.slow_m < R, 'year 1 is short of the end, so the difference shows there');
  assert.match(b.text, new RegExp(`Year 0 starts from the ${stock} m plant stated \\(plants\\[P\\]\\.stock\\.length_m\\), not the library's nursery cane of ${cane} m`));
  assert.deepEqual(b.figures.start, { from: 'stock', m: stock });
  assert.ok(b.rests_on.some((r) => r.id === 'P.stock.length_m') && !b.rests_on.some((r) => /nurseryCaneM/.test(r.id)), 'it rests on the stock stated, not the cane');
  assert.ok(!/plant stated/.test(a.text) && a.figures.start === undefined && a.rests_on.some((r) => /nurseryCaneM/.test(r.id)), 'with none stated, the cane, as before');
  const seasons = (out) => out.notes.find((x) => x.check === REACH).figures.notes.find((x) => x.about[0] === 'P').figures.seasons;
  const [sa, sb] = [seasons(without), seasons(withStock)];
  assert.ok(sb.slow_end <= sa.slow_end && sb.fast_end <= sa.fast_end, 'the reach note reads the same start');
});

test('cover is asked only of a climber: a plant that does not climb has no route to cover; the Clematis is measured, its name whole', async () => {
  const s = climbing();
  s.plants[0].taxon = 'sarcococca-confusa'; // does not climb: no cover asked
  s.plants.push({ id: 'Q', taxon: 'clematis-viticella-etoile-violette', bed: 'E', climbs: ['c1'] });
  const out = await plantsSpeak(folderOf(s));
  assert.ok(!out.notes.some((x) => x.check === COVER && x.short !== HANDOVER_SHORT && x.about.includes('P')), 'a plant that does not climb has no route to cover');
  const q = out.notes.find((x) => x.check === COVER && x.short !== HANDOVER_SHORT && x.about.includes('Q'));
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
  const n = out.notes.find((x) => x.check === COVER && x.short !== HANDOVER_SHORT);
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
  const p = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'P');
  assert.match(p.text, /It climbs 1\.0 m of c3 \(3\.0 m long, from 0\.0 m to 1\.0 m along it from its start\), leaving it where c4 comes nearest and all of c4 \(2\.0 m long\)\./);
  const c3 = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'c3');
  assert.equal(c3.figures.on_no_route_m, 2);
  assert.equal(c3.figures.on_routes_m, 1);
  // each offer is one the voice has tried on the route it would make: P's route ended on c3 climbs it to its far end
  // it strips c4, which has no want of cover, so it is offered as a trade, said first
  const end = c3.moves.find((mv) => /^Trades c4's cover for c3's: End P's route on c3: /.test(mv.words));
  assert.match(end.command, /^python -m bower\.table plant .* P lonicera-periclymenum-graham-thomas E c3$/);
  assert.match(end.words, /c4, which P climbs now, would then be on no plant's route/, 'says P climbs c4 now: it is not bare today');
  assert.ok(end.onto.cover_m_after.fast > end.onto.cover_m_before.fast, 'offered only where it gives c3 more cover by the year');
  const extra = c3.moves.find((mv) => /^Plant /.test(mv.words));
  assert.match(extra.command, / n1 [a-z-]+ E c3$/);
  assert.match(extra.words, /^Plant an? [a-z' -]+ \([^)]+\) in E to climb c3: /, 'the kind in plain words and by its library name, the bed, the supports');
  assert.match(extra.words, /^Plant [^:]+: [\d.]+( to [\d.]+)? m of c3 covered by year 5 \(the last year drawn\) becomes (all [\d.]+ m of c3|[\d.]+( to [\d.]+)? m), slow to fast pace\./, 'the figure first, slow to fast, by the year');
  assert.match(extra.words, /no length of stem for it/, 'Graham Thomas has none: not called longer than its stems');
  assert.ok(!out.notes.some((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'c4'), 'a cable climbed whole has no such note');
  const reach = out.notes.find((n) => n.check === REACH);
  assert.ok(reach.more.some((x) => /leaving it where c4 comes nearest/.test(x)), 'its own answer kept whole in the missing figure note');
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
  assert.match(no.text, new RegExp(`${reach} m \(.*\) is the farthest a shoot of it stands out unsupported: it needs something to climb that starts nearer its bed, a longer plant as planted, or its bed nearer, to get there`));
  assert.doesNotMatch(no.text, /cane or a starter line/, 'no move of that name');
  assert.match(no.text, /is taken to stand at the middle of E, \(-1\.2, 0, 0\.5\); the nearest point of c3 is 1\.3 m from there, 0\.0 m along it from its start, and its stem is taken to c3 where its route meets it, 1\.3 m away\./);
  const bed = no.moves.find((mv) => mv.do === 'bed');
  assert.ok(Math.hypot(bed.at[0] - 0, bed.at[1] - 0, 0.5) <= reach + 1e-9, 'the bed moved within reach of where it starts');
  assert.match(bed.command, /^python -m bower\.table bed .* E --at=/);
  // a longer plant as planted: the least length that leaves no more than the reach, as a command; tried, it is fine
  const longer = no.moves.find((mv) => mv.stock_m);
  assert.ok(longer, 'a longer plant is offered');
  const least = Math.ceil((no.figures.free_m - reach) * 100 - 1e-9) / 100;
  const cane = json(join(LIBRARY, 'species', 'lonicera-periclymenum-graham-thomas', 'model.json')).params['architecture.nurseryCaneM'].value;
  assert.equal(longer.stock_m, Math.max(least, cane), 'the least that gets it there, never shorter than the plant as bought');
  assert.match(longer.command, new RegExp(`^python -m bower\\.table plant .* P lonicera-periclymenum-graham-thomas E c3,c4 --stock-length=${longer.stock_m}$`));
  s.plants[0].stock = { length_m: longer.stock_m };
  const tried = (await plantsSpeak(folderOf(s))).notes.find((n) => n.check === LEAD && n.about[0] === 'P');
  assert.equal(tried.says, 'fine', 'the offer cures what it hangs on');
  assert.match(tried.text, /plant stated \(plants\[P\]\.stock\.length_m\), leaned from E toward c3 on the cane it comes on \(this tool's reading of a plant as planted\)/);
  s.plants[0].stock = { length_m: least - 0.05 };
  assert.equal((await plantsSpeak(folderOf(s))).notes.find((n) => n.check === LEAD && n.about[0] === 'P').says, 'no', 'shorter than offered is not enough');
  delete s.plants[0].stock;
  const q = out.notes.find((n) => n.check === LEAD && n.about[0] === 'Q');
  // no figure of its own: the library's generic one for a woody climber not measured, said as a guess, not this plant's
  assert.equal(q.figures.reach_from, 'generic');
  assert.match(q.text, /the library's generic figure for a woody climber not measured, not this plant's/);
  assert.equal(q.says, q.figures.free_m > q.figures.reach_m ? 'no' : 'fine');
  if (q.says === 'no') {
    assert.equal(q.waits_on, 'designer');
    assert.equal(q.short, 'a first support out of reach of its bed');
    assert.ok(!q.moves.some((mv) => mv.do === 'cane'), 'no move the table does not have');
  }
});

test('lead: a support that starts nearer the bed is offered on the timber place nearest the plant and its nearest face, tried before it is offered', async () => {
  // a post L up from (0, 0.5, 0), 0.2 wide (x) by 0.1 deep (y), its depth axis +y; the plant stands 0.6 m north of it
  const L = { id: 'L', points_m: [[0, 0.5, 0], [0, 0.5, 1], [0, 0.5, 2], [0, 0.5, 3]], width_m: 0.2, depth_m: 0.1, depth_axes: [[0, 1, 0], [0, 1, 0], [0, 1, 0], [0, 1, 0]] };
  const reach = json(join(LIBRARY, 'species', 'lonicera-periclymenum-graham-thomas', 'model.json')).params['mechanics.searcherReachM'].value;
  const s = {
    phases: [{ id: 'y5', year: 5 }],
    // the post's depth+ face is at y 0.55, and a cable strung on it 0.05 m off (the table's default) at y 0.6
    beds: [{ id: 'E', at_m: [0, 0.6 + reach - 0.05, 0.6] }],
    cables: [{ id: 'c', diameter_mm: 4, surface: 'smooth', points_m: [[-0.3, 0.6, 1.5], [-0.3, 0.6, 2.5], [-0.3, 0.6, 3.5]] }],
    plants: [{ id: 'P', taxon: 'lonicera-periclymenum-graham-thomas', bed: 'E', climbs: ['c'] }],
  };
  const no = (await plantsSpeak(folderOf(s, [L]), null, { shown: 'w' })).notes.find((n) => n.check === LEAD);
  assert.equal(no.says, 'no');
  const str = no.moves.find((mv) => mv.do === 'string');
  assert.ok(str, 'a cable up the post is offered');
  assert.equal(str.commands[0], 'python -m bower.table string w L --side=depth+ --from=0.6');
  assert.equal(str.commands[1], 'python -m bower.table plant w P lonicera-periclymenum-graham-thomas E L.c1,c');
  assert.match(str.words, /^String a cable up L from 0\.60 m along L from its start, on its depth\+ face, the face nearest where P stands/);
  // the plant too far even from the nearest face: nothing of the kind is offered
  s.beds[0].at_m = [0, 0.6 + reach + 0.3, 0.6];
  const far = (await plantsSpeak(folderOf(s, [L]))).notes.find((n) => n.check === LEAD);
  assert.ok(far.moves.length, 'other moves stand');
  assert.ok(!far.moves.some((mv) => mv.do === 'string' || mv.do === 'restring'), 'one that does not cure is not offered');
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

test('grown cover in the plants\' voice: per support, by year, the band from a run of this very state beside the library\'s pace, and one sentence where they part; nothing from a stale run; a run of this state from before the measure says so', async () => {
  const f = folderOf(climbing());
  const { state } = await import('./plants.mjs');
  const file = join(f, 'bonds.json');
  const band = (low, as_modelled, high) => ({ low, as_modelled, high });
  const cover = {
    what: 'made in this test', from: 'the plain runs: as modelled and at each end of the extension its growth models give', runs: '',
    supports: {
      c1: { kind: 'cable', length_m: 2.5, plants: ['P'], by_phase: [{ phase: 'y2', year: 2, together_m: band(0.4, 0.6, 0.9), plants: { P: band(0.4, 0.6, 0.9) } }, { phase: 'y5', year: 5, together_m: band(2.5, 2.5, 2.5), plants: { P: band(2.5, 2.5, 2.5) } }] },
      c2: { kind: 'cable', length_m: 3, plants: ['P'], by_phase: [{ phase: 'y2', year: 2, together_m: band(0, 0, 0), plants: { P: band(0, 0, 0) } }, { phase: 'y5', year: 5, together_m: band(1, 1.2, 1.1), plants: { P: band(1, 1.2, 1.1) } }] },
    },
    falls: [{ run: 'low', support: 'c2', plant: 'P', from_phase: 'y2', phase: 'y5', from_m: 0.5, to_m: 0.3, why: ['trim_to_bounds'] }],
    not_given: ["P's route is stopped 1 m along c2 (plant --stop): made in this test", 'Q is something about another plant'],
  };
  const report = (of, withCover = true) => ({ schema: 'drawings-in-code.bonds/1', of, seed: 7, simulator: 'abc', members: [], ...(withCover ? { cover } : {}) });
  writeFileSync(file, JSON.stringify(report(state(f))));
  const out = await plantsSpeak(f, null, { grown: file });
  const notes = out.notes.filter((n) => n.check === 'grown.cover');
  assert.ok(notes.length > 0);
  assert.deepEqual(notes.map((n) => n.about[0]).sort(), ['c1', 'c2']);
  const check = out.checks.find((c) => c.id === 'grown.cover');
  assert.equal(check.measure, true);
  assert.deepEqual(check.supports, { fine: 2, costs: 0, no: 0, unknown: 0 });
  const c1 = notes.find((n) => n.about[0] === 'c1');
  assert.equal(c1.says, 'fine');
  assert.equal(c1.measure, true);
  assert.equal(c1.waits_on, 'growth');
  assert.deepEqual(c1.about, ['c1', 'P']);
  assert.match(c1.text, /^c1 \(a cable 2\.50 m long\), climbed by P: grown, by y2 0\.40 m to 0\.90 m \(0\.60 m as modelled\); by y5 all 2\.50 m, the least to the most of the runs/);
  // low and high name the runs; least and most are the band, whichever run gives them (c2 by y5: as modelled is the most)
  // the figures by phase, with the library's own estimate beside them (plants.cover's stretch on c1)
  const est = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT).figures.by_phase;
  assert.deepEqual(Object.keys(c1.figures.by_phase), ['y2', 'y5']);
  assert.deepEqual(c1.figures.by_phase.y2, { year: 2, low_m: 0.4, as_modelled_m: 0.6, high_m: 0.9, least_m: 0.4, most_m: 0.9, plants: { P: { low_m: 0.4, as_modelled_m: 0.6, high_m: 0.9, least_m: 0.4, most_m: 0.9 } }, estimate: { slow_m: Math.min(2.5, Math.max(0, est.y2.slow_m - 0.5)), fast_m: Math.min(2.5, Math.max(0, est.y2.fast_m - 0.5)) } });
  // where they part by more than either's spread, one sentence with both figures
  assert.ok(c1.figures.by_phase.y2.estimate.slow_m > 0.9, "this test's grown band is meant to be short of the library's slow end on c1 by y2");
  assert.match(c1.text, /By y2 the library's pace \(plants\.cover\) gives [^:]+ of c1 and the grown run 0\.40 m to 0\.90 m \(0\.60 m as modelled\): the grown stems fall short of the estimate even at its slow end/);
  assert.deepEqual(c1.figures.parts, [{ phase: 'y2', way: 'short' }]);
  assert.match(c1.text, /guesses: Lonicera periclymenum 'Graham Thomas': a year's extension of /);
  assert.match(c1.text, /plants\.cover's measure, so the two can be set side by side/);
  assert.match(c1.text, /seed 7/);
  // what it rests on, the guesses named; a fall, with what the simulator did; what the simulator was not given, of this plant only
  assert.ok(c1.rests_on.some((r) => r.id === 'lonicera-periclymenum-graham-thomas.model.extension.leaderMPerSeason'));
  const c2 = notes.find((n) => n.about[0] === 'c2');
  assert.deepEqual([c2.figures.by_phase.y5.least_m, c2.figures.by_phase.y5.most_m], [1, 1.2]);
  // each fall carries the one sentence the text holds for it: what fell, between which phases, the simulator's reason in plain words
  assert.equal(c2.figures.falls.length, 1);
  const fw = c2.figures.falls[0].words;
  assert.equal(fw, "P's cover of c2 falls from 0.50 m by y2 to 0.30 m by y5 (in the run at the low end of the growth figures): the gardener trimmed it to bounds (free shoots standing out from the structure further than a set distance and holding nothing, cut off where they leave it).");
  assert.ok(c2.text.includes(fw), c2.text);
  assert.doesNotMatch(c2.text, /trim_to_bounds/, 'the code is not what a designer reads');
  assert.deepEqual(c2.figures.falls[0].why, ['trim_to_bounds'], 'the code is kept beside the words');
  assert.match(c2.text, /The simulator was not given: P's route is stopped 1 m along c2/);
  assert.ok(!c2.text.includes('another plant'));
  // a stale run: no grown cover at all
  writeFileSync(file, JSON.stringify(report('an earlier state')));
  assert.equal((await plantsSpeak(f, null, { grown: file })).notes.filter((n) => n.check === 'grown.cover').length, 0);
  // a run of this state made before the cover was measured: one note, unknown, with the grow move
  writeFileSync(file, JSON.stringify(report(state(f), false)));
  const old = (await plantsSpeak(f, null, { grown: file })).notes.filter((n) => n.check === 'grown.cover');
  assert.equal(old.length, 1);
  assert.equal(old[0].says, 'unknown');
  assert.equal(old[0].short, 'the grown run predates the cover measure');
  assert.equal(old[0].moves[0].do, 'grow');
  // no run: nothing, so a design never grown answers as it did
  assert.equal((await plantsSpeak(f, null, { grown: join(f, 'none.json') })).notes.filter((n) => n.check === 'grown.cover').length, 0);
});

test('grown cover says why a plant was given none of a support where the run kept what the simulator said: full of stems, the library\'s limit named with its standing; a run that kept nothing says so', async () => {
  const s = {
    phases: [{ id: 'y1', year: 1 }, { id: 'y3', year: 3 }],
    beds: [{ id: 'A', at_m: [0, 0, 0] }, { id: 'B', at_m: [0.2, 0, 0] }],
    cables: [{ id: 'c1', diameter_mm: 6, surface: 'smooth', points_m: [[0, 0, 0.3], [0, 0, 1.5], [0, 0, 3]] }],
    plants: [{ id: 'P', taxon: 'clematis-armandi', bed: 'A', climbs: ['c1'] }, { id: 'Q', taxon: 'clematis-armandi', bed: 'B', climbs: ['c1'] }],
  };
  const f = folderOf(s);
  const { state } = await import('./plants.mjs');
  const file = join(f, 'bonds.json');
  const band = (x) => ({ low: x, as_modelled: x, high: x });
  const cover = {
    what: 'made in this test', from: 'the plain runs', runs: '',
    supports: { c1: { kind: 'cable', length_m: 2.7, plants: ['P', 'Q'], by_phase: [{ phase: 'y1', year: 1, together_m: band(1.5), plants: { P: band(1.5), Q: band(0) } }, { phase: 'y3', year: 3, together_m: band(2.7), plants: { P: band(2.7), Q: band(0) } }] } },
    falls: [], not_given: [],
  };
  const fold = { kind: 'no_route', what: 'full_of_stems', notes: 2, stems: 2, first_year: 1, last_year: 2, supports: ['c1'], first_said: 'stopped at j2: no way on (1 already full of stems)' };
  const said = { what: 'made in this test', runs: { low: { Q: [fold] }, as_modelled: { Q: [fold] }, high: { Q: [fold] } } };
  writeFileSync(file, JSON.stringify({ schema: 'drawings-in-code.bonds/1', of: state(f), seed: 7, simulator: 'abc', members: [], cover, simulator_said: said }));
  const n = (await plantsSpeak(f, null, { grown: file })).notes.find((x) => x.check === 'grown.cover' && x.about[0] === 'c1');
  const lim = json(join(LIBRARY, 'species', 'clematis-armandi', 'model.json')).params['architecture.maxStemsPerRoute'];
  assert.ok(lim && typeof lim.value === 'number', 'the library gives the limit this test reads');
  assert.match(n.text, /Q was given none of c1: the simulator found it already full of stems \(as modelled, 2 times, year 1 to 2: "stopped at j2: no way on \(1 already full of stems\)"\)/);
  assert.ok(n.text.includes(`the library lets at most ${lim.value} stems of Clematis armandi share a cable (architecture.maxStemsPerRoute, `), n.text);
  assert.match(n.text, /, with P on it\. Another support for Q, or fewer plants on c1, would make room\./);
  assert.equal(n.figures.none_given.Q.why, 'full_of_stems');
  assert.deepEqual(n.figures.none_given.Q.on_it, ['P']);
  assert.equal(n.figures.none_given.Q.limit.value, lim.value);
  assert.equal(n.figures.none_given.P, undefined, 'P covers some of it');
  // what the run said of a plant on it, as a field: one entry for each plant and kind, its words the note's own sentence
  assert.deepEqual(n.figures.simulator_said.map(({ plant, run, kind, years }) => ({ plant, run, kind, years })), [{ plant: 'Q', run: 'as_modelled', kind: 'full_of_stems', years: [1, 2] }]);
  assert.ok(n.text.includes(n.figures.simulator_said[0].words) && n.figures.simulator_said[0].words.startsWith('Q was given none of c1: the simulator found it already full of stems'), n.figures.simulator_said[0].words);
  assert.equal(n.figures.simulator_said[0].in_text, true);
  // a plant that covers some of it and was still told something there: its own sentence, in the field only
  const stop = { kind: 'stopped', what: 'stopped', notes: 1, stems: 1, first_year: 3, last_year: 3, supports: ['c1'], first_said: 'stopped at 2.70 m: the end of its support' };
  writeFileSync(file, JSON.stringify({ schema: 'drawings-in-code.bonds/1', of: state(f), seed: 7, simulator: 'abc', members: [], cover, simulator_said: { ...said, runs: { ...said.runs, low: { Q: [fold], P: [stop] } } } }));
  const n2 = (await plantsSpeak(f, null, { grown: file })).notes.find((x) => x.check === 'grown.cover' && x.about[0] === 'c1');
  const p = n2.figures.simulator_said.find((x) => x.plant === 'P');
  assert.deepEqual({ run: p.run, kind: p.kind, years: p.years }, { run: 'low', kind: 'stopped', years: [3, 3] });
  assert.equal(p.words, 'Of P at c1, the simulator had a stem stop there (the low end run, 1 time, year 3), in its words: "stopped at 2.70 m: the end of its support".');
  // the text holds the simulator's sentence only for a plant given none of the support: in_text says which
  for (const e of n2.figures.simulator_said) assert.equal(n2.text.includes(e.words), e.in_text, `${e.plant} ${e.kind}: in_text ${e.in_text}`);
  assert.equal(p.in_text, false);
  // a run that kept none of what the simulator said: why is not known, and growing again would say
  writeFileSync(file, JSON.stringify({ schema: 'drawings-in-code.bonds/1', of: state(f), seed: 7, simulator: 'abc', members: [], cover }));
  const old = (await plantsSpeak(f, null, { grown: file })).notes.find((x) => x.check === 'grown.cover' && x.about[0] === 'c1');
  assert.match(old.text, /Q was given none of c1 in the grown run, and the run kept none of what the simulator said, so why is not known here/);
  assert.equal(old.figures.none_given.Q.why, null);
  // a plant the simulator did not lead onto it: its entry of not_led_onto carries the one sentence a designer reads, as in the text
  const unled = { ...cover, supports: { c1: { ...cover.supports.c1, not_led_onto: { Q: { after: 'c0', gap_m: 0.086, joins_within_m: 0.026 } } } } };
  writeFileSync(file, JSON.stringify({ schema: 'drawings-in-code.bonds/1', of: state(f), seed: 7, simulator: 'abc', members: [], cover: unled }));
  const led = (await plantsSpeak(f, null, { grown: file })).notes.find((x) => x.check === 'grown.cover' && x.about[0] === 'c1');
  const words = led.figures.not_led_onto.Q.words;
  assert.equal(words, 'The simulator did not lead Q onto c1 from c0: it joins supports only where they touch (26 mm for these two) and c0 passes 86 mm away; a gardener ties across such a gap, so the grown 0.00 m leaves Q out and is not a reading of the design.');
  assert.ok(led.text.includes(words));
  assert.equal(led.figures.not_led_onto.Q.gap_m, 0.086);
  // a plant not led along its chain whose stems the run still holds on some of it (come by a timber, say): never "left out" beside a figure that is not nothing
  const both = { ...cover, supports: { c1: { ...cover.supports.c1, not_led_onto: { Q: { after: 'c0', gap_m: 0.086, joins_within_m: 0.026 }, P: { after: 'c0', gap_m: 0.086, joins_within_m: 0.026 } } } } };
  writeFileSync(file, JSON.stringify({ schema: 'drawings-in-code.bonds/1', of: state(f), seed: 7, simulator: 'abc', members: [], cover: both }));
  const ledP = (await plantsSpeak(f, null, { grown: file })).notes.find((x) => x.check === 'grown.cover' && x.about[0] === 'c1').figures.not_led_onto.P;
  assert.ok(ledP.grown_m > 0, `P is held on c1 in the run: ${ledP.grown_m}`);
  assert.match(ledP.words, /^The simulator did not lead P onto c1 from c0: .*a gardener ties across such a gap\. P's stems are held on [\d.]+ m( to [\d.]+ m)?( \([\d.]+ m as modelled\))? of c1 in the run all the same, come there another way than its chain from c0, so the grown figure is not a reading of P on c1 as designed\.$/);
  assert.doesNotMatch(ledP.words, /leaves P out/);
});

test('the canopy over a place: one timber straight over half of it gives about half; nothing over it gives none; leaf never makes timber-or-leaf less than timber; wires read and not counted', async () => {
  const r = 0.25; // a round bar of girth 2(w + d) has radius (w + d) / pi
  const side = (r * Math.PI) / 2;
  const s = {
    ...sited([{ id: 'seat', at: [0, 0], size: [1, 1], turned: 0 }, { id: 'open', at: [5, 5], size: [1, 1] }]),
    phases: [{ id: 'y0', year: 0 }, { id: 'y3', year: 3 }],
    beds: [{ id: 'E', at_m: [-0.6, -0.39, 0], radius_m: 0.2 }],
    // the wire's centre line runs over a row of the 0.02 m grid's points (at -0.39), so a 5 mm wire is read at all
    cables: [{ id: 'w', diameter_mm: 5, surface: 'smooth', points_m: steps([-0.6, -0.39, 0.05], [-0.6, -0.39, 2.0]).concat(steps([-0.6, -0.39, 2.0], [0.6, -0.39, 2.0]).slice(1)) }],
    plants: [{ id: 'P', taxon: 'clematis-armandi', bed: 'E', climbs: ['w'] }],
  };
  const members = [{ id: 'T', width_m: side, depth_m: side, points_m: steps([-1, 0.25, 2], [1, 0.25, 2]) }];
  const out = await plantsSpeak(folderOf(s, members));
  const seat = out.notes.find((n) => n.check === 'plants.canopy' && n.about[0] === 'seat');
  const y3 = seat.figures.by_phase.y3;
  assert.ok(Math.abs(y3.timber_share - 0.5) <= 0.03, `one timber over half of it: ${y3.timber_share}`);
  for (const b of ['low', 'high']) assert.ok(y3.any_share[b] >= y3.timber_share, 'leaf never makes it less');
  assert.ok(y3.leaf_share.high > 0, 'the clematis along w over the seat by year 3 puts leaf over it');
  assert.ok(seat.figures.wires_share > 0 && !Object.keys(y3).includes('wires_share'), 'the wire is read, and not in the canopy');
  assert.match(seat.text, /The wires are over \d+% of it and not counted: a 5 mm wire shelters nobody\./);
  assert.match(seat.text, new RegExp(`Read at ${seat.figures.points} points 0\\.02 m apart`));
  assert.equal(seat.waits_on, 'library');
  assert.ok(seat.figures_said.timber_share && seat.figures_said.leaf_share && seat.figures_said.any_share);
  const open = out.notes.find((n) => n.check === 'plants.canopy' && n.about[0] === 'open');
  assert.deepEqual(open.figures.by_phase.y3, { timber_share: 0, leaf_share: { low: 0, high: 0 }, any_share: { low: 0, high: 0 } }, 'nothing over it');
});

test('grown shade: its two figures named, counted by the same rays, so leaves never shade less than none; a run saying so is not trusted; supports the run led no stem onto are left out in a field, with the estimate beside', async () => {
  const s = {
    ...sited([{ id: 'seat', at: [0.5, 0], size: [1, 1] }]),
    phases: [{ id: 'y1', year: 1 }, { id: 'y3', year: 3 }],
    beds: [{ id: 'A', at_m: [0, 0, 0] }, { id: 'B', at_m: [0.2, 0, 0] }],
    cables: [{ id: 'c1', diameter_mm: 6, surface: 'smooth', points_m: [[0, 0, 0.3], [0, 0, 1.5], [0, 0, 3]] }],
    plants: [{ id: 'P', taxon: 'clematis-armandi', bed: 'A', climbs: ['c1'] }, { id: 'Q', taxon: 'clematis-armandi', bed: 'B', climbs: ['c1'] }],
  };
  const f = folderOf(s);
  const { state } = await import('./plants.mjs');
  const file = join(f, 'bonds.json');
  const band = (x) => ({ low: x, as_modelled: x, high: x });
  const cover = { what: 'made in this test', from: 'the plain runs', runs: '', falls: [], not_given: [], supports: { c1: { kind: 'cable', length_m: 2.7, plants: ['P', 'Q'], by_phase: [{ phase: 'y1', year: 1, together_m: band(1.5), plants: { P: band(1.5), Q: band(0) } }, { phase: 'y3', year: 3, together_m: band(2.7), plants: { P: band(2.7), Q: band(0) } }] } } };
  const hides = (withL, alone) => ({ seed: 7, sample_m: 0.25, leaves_in_run: true, afternoon_sun: { rays: 180, step_min: 2 }, leafProjection: { value: 0.5, status: 'provisional_design_assumption' }, rows: [], shade: [{ place: 'seat', afternoon_shaded_share_with_leaves_by_year: withL, afternoon_shaded_share_without_leaves_by_year: alone }], canopy: [{ place: 'seat', points: 2500, grid_m: 0.02, by_year: { y1: { timber_share: 0, leaf_share: 0.9, any_share: 0.9 }, y3: { timber_share: 0, leaf_share: 0.95, any_share: 0.95 } } }] });
  const shadeOf = async (c, h) => {
    writeFileSync(file, JSON.stringify({ schema: 'drawings-in-code.bonds/1', of: state(f), seed: 7, simulator: 'abc', members: [], cover: c, hides: h }));
    return (await plantsSpeak(f, null, { grown: file })).notes.find((n) => n.check === 'grown.shade');
  };
  const ok = await shadeOf(cover, hides({ y1: 0.2, y3: 0.4 }, { y1: 0.1, y3: 0.1 }));
  assert.equal(ok.says, 'fine');
  assert.match(ok.text, /^seat: of a midsummer afternoon \(noon to six by the sun\), by y1 20% shaded with the grown stems and leaves, 10% by the timber, the wires and the neighbours alone; by y3 40%/);
  assert.match(ok.text, /both counted by the same 180 rays from the place's middle at sitting height towards the sun, one each 2 minutes of the afternoon/);
  assert.match(ok.text, /sun\.place counts the same timber from the library's sky map/, 'the other figure for the timber is named as another counting');
  assert.equal(ok.figures.without_leaves_is, 'the timber, the wires and the neighbours alone');
  assert.deepEqual(ok.figures.counted_by, { rays: 180, step_min: 2 });
  assert.equal(ok.figures.not_led_onto, undefined, 'every plant led onto what it climbs: nothing left out');
  // the grown canopy from the same run, every stem led on: set beside the estimate's band, and said where it is outside
  const gcan = (await plantsSpeak(f, null, { grown: file })).notes.find((n) => n.check === 'grown.canopy');
  assert.equal(gcan.says, 'fine');
  assert.match(gcan.text, /^seat: looking straight up from its sitting height, by y1 timber or grown leaf is over 90% of it/);
  assert.equal(gcan.figures.within_estimate, false, `a grown 95% is not within the estimate ${JSON.stringify(gcan.figures.estimate_by_phase)}`);
  assert.match(gcan.text, /The grown run and the library's pace \(plants\.canopy, the estimate\) part here: by y1 the grown 90% is above the estimate's \d+% to \d+%/);
  assert.equal(gcan.figures.outside_estimate.y1, 'above');
  // which is which, why they part, and which to lean on
  assert.match(gcan.text, /the estimate lays a band either side of the stretch of each support a plant covers .* the run lays a disc for each leaf where its grown stems put it/);
  assert.match(gcan.text, /lean on the grown run/);
  // leaves shading less than none: the two cannot both be right, and neither is given as a reading
  const bad = await shadeOf(cover, hides({ y1: 0.11, y3: 0.11 }, { y1: 0.18, y3: 0.11 }));
  assert.equal(bad.says, 'unknown');
  assert.match(bad.text, /gives less shade with its stems and leaves added than without them \(by y1 11% against 18%\)/);
  assert.ok(bad.moves.some((mv) => mv.do === 'grow'));
  // a plant the run led onto no support: the grown shade leaves it out, the same field as the grown cover, and the estimate beside
  const unled = { ...cover, supports: { c1: { ...cover.supports.c1, not_led_onto: { Q: { after: 'c0', gap_m: 0.086, joins_within_m: 0.026 } } } } };
  const left = await shadeOf(unled, hides({ y1: 0.2, y3: 0.4 }, { y1: 0.1, y3: 0.1 }));
  const gc = (await plantsSpeak(f, null, { grown: file })).notes.find((n) => n.check === 'grown.cover' && n.about[0] === 'c1');
  assert.deepEqual(left.figures.not_led_onto, { c1: gc.figures.not_led_onto }, 'the same entries, words and all, as the grown cover of c1');
  assert.ok(left.figures.left_out_estimate.c1.y3 && typeof left.figures.left_out_estimate.c1.y3.slow_m === 'number');
  assert.match(left.text, /The grown shade leaves out what the design puts on c1: the simulator led no stem of Q onto c1 along its chain; .* So it is not a reading of the design's shade; beside it, the library's pace \(plants\.cover\) gives .* of c1 covered by y3/);
  assert.ok(left.text.includes(gc.figures.not_led_onto.Q.words));
  const gcanLeft = (await plantsSpeak(f, null, { grown: file })).notes.find((n) => n.check === 'grown.canopy');
  assert.deepEqual(gcanLeft.figures.not_led_onto, left.figures.not_led_onto, 'the grown canopy leaves out the same, in the same field');
  assert.match(gcanLeft.text, /The grown canopy leaves out what the design puts on c1: .* So it is not a reading of the design's canopy; beside it, the library's pace \(plants\.canopy\) gives timber or leaf over/);
});

test('more plants met on one cable than the library lets stems share it is an unknown waiting on the library, counted as the simulator counts; off until switched on', async () => {
  const lim = json(join(LIBRARY, 'species', 'clematis-armandi', 'model.json')).params['architecture.maxStemsPerRoute'];
  assert.ok(lim && Number.isInteger(lim.value) && lim.value >= 1, 'the library gives the limit this test reads');
  const on = (n) => {
    const beds = Array.from({ length: n }, (_, k) => ({ id: `b${k + 1}`, at_m: [k * 0.1, -0.1, 0] }));
    return { phases: [{ id: 'y1', year: 1 }, { id: 'y3', year: 3 }], beds, cables: [{ id: 'C', diameter_mm: 6, surface: 'smooth', points_m: [[0, 0, 0.3], [0.1, 0, 1.5], [0.2, 0, 3]] }], plants: beds.map((b, k) => ({ id: `p${k + 1}`, taxon: 'clematis-armandi', bed: b.id, climbs: ['C'] })) };
  };
  const crowded = (out) => out.notes.filter((x) => x.check === COVER && x.short !== HANDOVER_SHORT && x.short === 'more plants on a cable than the library lets share it');
  const many = lim.value + 1;
  const out = await plantsSpeak(folderOf(on(many)), null, { crowding: true });
  const notes = crowded(out);
  assert.equal(notes.length, 1);
  const n = notes[0];
  assert.equal(n.says, 'unknown');
  assert.equal(n.waits_on, 'library');
  assert.equal(n.figures.cable, 'C');
  assert.equal(n.figures.plants.length, many);
  assert.equal(n.figures.limit, lim.value);
  assert.equal(n.figures.shut_out_at_least, 1);
  assert.ok(n.text.includes(`at most ${lim.value} stems for Clematis armandi (architecture.maxStemsPerRoute, `), n.text);
  assert.match(n.text, /at least 1 of them gets none of C/);
  assert.ok(n.rests_on.some((r) => r.id === 'clematis-armandi.model.architecture.maxStemsPerRoute'));
  assert.equal(n.moves.length, 2);
  // as many plants as the limit: none crowded out; on by default since the hedgescreen's grown run confirmed it; switched off, nothing is said
  assert.equal(crowded(await plantsSpeak(folderOf(on(lim.value)), null, { crowding: true })).length, 0);
  assert.equal(CROWDING_ON, true);
  assert.equal(crowded(await plantsSpeak(folderOf(on(many)))).length, 1);
  assert.equal(crowded(await plantsSpeak(folderOf(on(many)), null, { crowding: false })).length, 0);
});

// --- containers: plants added at height ------------------------------------------------------

const potted = (container = {}) => ({
  phases: [{ id: 'y0', name: 'Year 0', year: 0 }, { id: 'y1', name: 'Year 1', year: 1 }, { id: 'y5', name: 'Year 5', year: 5 }],
  beds: [{ id: 'E', at_m: [0, 0, 0] }],
  cables: [{ id: 'c1', diameter_mm: 4, surface: 'smooth', points_m: [[0, 0, 0], [0, 0, 1], [0, 0, 2], [0, 0, 3]] }],
  containers: [{ id: 'K', on: { line: 'L', at_m: 2, side: 'width+' }, volume_l: 60, from: 'y0', until: 'y5', ...container }],
  plants: [
    { id: 'G', taxon: 'lonicera-henryi', bed: 'E', climbs: ['c1'] },
    { id: 'H', taxon: 'lonicera-henryi', bed: 'K', climbs: ['c1'] },
  ],
});
const lineL = [{ id: 'L', width_m: 0.1, depth_m: 0.1, points_m: [[0, 0.1, 0], [0, 0.1, 3]] }];

test('containers: a point along a line, the stretches a stem covers, and two plants on one stretch counted once', async () => {
  const { pointAlong, coveredOn, unionLength, offOf, lifeOf } = await import('./containers.mjs');
  assert.deepEqual(pointAlong([[0, 0, 0], [0, 0, 3]], 2), [0, 0, 2]);
  assert.equal(pointAlong([[0, 0, 0], [0, 0, 3]], 4), null, 'past the end is no place');
  const route = [{ on: null, from_m: 0, to_m: 0.1 }, { on: 'c1', from_m: 2, to_m: 3 }];
  assert.deepEqual(coveredOn(route, 0.6), [{ on: 'c1', a: 2, b: 2.5 }]);
  assert.equal(unionLength([{ a: 0, b: 2.2 }, { a: 2, b: 3 }]), 3, 'the 0.2 both cover counted once');
  const phases = potted().phases;
  const s = { ...potted({ until_bond: 'B' }), bonds: [{ id: 'B', joins: [{ living: 'LH' }, { living: 'LG' }], plan: [{ state: 'tested', by: 'y1' }] }], living_members: [{ id: 'LH', plant: 'H' }, { id: 'LG', plant: 'G' }] };
  assert.deepEqual(offOf(s.containers[0], s, phases), { year: 1, phase: 'y1', by: 'until_bond', bond: 'B', problem: null }, 'off when its bond is tested');
  const beds = new Map([['E', s.beds[0]], ['K', { id: 'K', container: s.containers[0] }]]);
  assert.deepEqual(lifeOf(s.plants[1], beds, s, phases).bonds, ['B'], 'joined to a plant rooted in the ground');
  assert.deepEqual(lifeOf(s.plants[1], beds, { ...s, bonds: [] }, phases).bonds, []);
});

test('a plant in a container starts its route there; cover shows each plant on a shared cable and the sum once; water, size and coming off are said', needs, async () => {
  const f = folderOf(potted(), lineL);
  const out = await plantsSpeak(f);
  const coverH = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'H');
  assert.equal(coverH.figures.container, 'K');
  assert.equal(coverH.figures.route.find((x) => x.on === 'c1').from_m, 2, 'it meets the cable where it comes nearest, partway up');
  assert.ok(coverH.figures.route[0].to_m < 0.2, 'a short free stem from the container');
  assert.equal(coverH.figures.by_phase.y5.gone, true, 'off at y5 with nothing to live through');
  const lead = out.notes.find((n) => n.check === LEAD && n.about.includes('H'));
  assert.equal(lead.says, 'fine');
  const shared = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'c1');
  assert.ok(shared, 'a cover measure for the cable both climb');
  assert.equal(shared.waits_on, 'growth');
  const y1 = shared.figures.by_phase.y1;
  assert.ok(y1.fast_m <= 3 + 1e-9, 'never more than the cable');
  assert.ok(y1.fast_m <= y1.fast_sum_m + 1e-9 && y1.fast_m >= Math.max(y1.by_plant.G.fast_m, y1.by_plant.H.fast_m) - 1e-9, 'together: at least each one, at most their sum');
  assert.ok(y1.by_plant.H.fast_span_m[0] >= 2 - 1e-9, 'the plant from the container covers the top');
  const water = out.notes.find((n) => n.check === WATER && n.about[0] === 'K');
  assert.equal(water.says, 'no');
  assert.equal(water.waits_on, 'designer');
  assert.equal(water.short, 'a container nothing waters');
  assert.ok(water.moves.every((mv) => !mv.command), 'the move in words only');
  const beds = out.notes.filter((n) => n.check === WATER && n.about.includes('E'));
  assert.equal(beds.length, 1);
  assert.equal(beds[0].says, 'unknown');
  assert.equal(beds[0].waits_on, 'site');
  const pot = out.notes.find((n) => n.check === POT);
  assert.equal(pot.says, 'unknown');
  assert.equal(pot.waits_on, 'library');
  assert.match(pot.text, /60 litres, from Year 0 until Year 5, 5 growing seasons/);
  assert.equal(pot.figures.missing.length, 2);
  const off = out.notes.find((n) => n.check === OFF);
  assert.equal(off.says, 'no');
  assert.equal(off.text.split(':')[0], 'K comes off at Year 5 and nothing joins its plant H to one that stays');
  const watered = await plantsSpeak(folderOf({ ...potted(), routes: [{ id: 'R1', what: 'water', serves: ['K'] }] }, lineL));
  assert.equal(watered.notes.find((n) => n.check === WATER && n.about[0] === 'K').says, 'fine');
  for (const n of [...out.notes, ...watered.notes]) if (['no', 'costs', 'unknown'].includes(n.says)) assert.ok(n.waits_on && n.short, `${n.check} carries waits_on and short`);
});

test('a container is watered exactly when a water route serves it: a name on the container, a route serving another, or a route not of water does not', needs, async () => {
  const saysFor = async (s) => (await plantsSpeak(folderOf(s, lineL))).notes.find((n) => n.check === WATER && n.about[0] === 'K').says;
  assert.equal(await saysFor({ ...potted({ watered_by: 'R1' }), routes: [{ id: 'R1', what: 'water', serves: [] }] }), 'no', 'a name on the container is not read');
  assert.equal(await saysFor({ ...potted(), routes: [{ id: 'R1', what: 'water', serves: ['E'] }] }), 'no', 'a route serving another');
  assert.equal(await saysFor({ ...potted(), routes: [{ id: 'R1', what: 'power', serves: ['K'] }] }), 'no', 'a route not of water');
  assert.equal(await saysFor({ ...potted(), routes: [{ id: 'R1', what: 'water', serves: ['K'] }] }), 'fine');
});

test('a container on a side stands off the line by half its section and half its own depth on that face; with no side it is on the centre line, and says so', async () => {
  const { containerBeds } = await import('./containers.mjs');
  const things = new Map([['L', { points: lineL[0].points_m }]]);
  const turned = { members: [{ ...lineL[0], width_m: 0.2, depth_m: 0.1, depth_axes: [[0, 1, 0], [0, 1, 0]] }] };
  // tangent up (z), depth axis north (y): width = depth x tangent = east (x)
  const sided = containerBeds(potted({ size_mm: [400, 300, 300] }), things, turned)[0];
  assert.deepEqual(sided.at_m, [0.25, 0.1, 2], 'half of 0.2 m and half of 0.3 m, east');
  assert.equal(sided.off_m, 0.25);
  assert.match(sided.placed, /^on L's width\+ face, 2 m along: 0\.25 m out from its centre line/);
  const deep = containerBeds(potted({ on: { line: 'L', at_m: 2, side: 'depth-' }, size_mm: [400, 300, 300] }), things, turned)[0];
  assert.deepEqual(deep.at_m, [0, -0.1, 2], 'half of 0.1 m and half of 0.3 m, south of 0.1');
  const unsized = containerBeds(potted(), things, turned)[0];
  assert.equal(unsized.off_m, 0.1, 'no size: half the section only');
  assert.match(unsized.placed, /depth of the container is not given/);
  const centre = containerBeds(potted({ on: { line: 'L', at_m: 2 } }), things, turned)[0];
  assert.deepEqual(centre.at_m, [0, 0.1, 2]);
  assert.match(centre.placed, /centre line, 2 m along \(no side is given\)/);
  const unturned = containerBeds(potted(), things, { members: lineL })[0];
  assert.deepEqual(unturned.at_m, [0, 0.1, 2]);
  assert.match(unturned.placed, /gives no turn of its faces/);
});

// --- a route that forks; one note a missing figure; a route within the stems' band -------------

const steps = (a, b, n = 8) => Array.from({ length: n + 1 }, (_, i) => a.map((v, k) => Math.round((v + ((b[k] - v) * i) / n) * 1e4) / 1e4));
const forking = (climbs = ['T', 'A', 'B']) => ({
  phases: [{ id: 'y1', name: 'Year 1', year: 1 }, { id: 'y3', name: 'Year 3', year: 3 }, { id: 'y5', name: 'Year 5', year: 5 }],
  beds: [{ id: 'E', at_m: [0, -0.1, 0] }],
  cables: [
    { id: 'T', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0], [0, 0, 4]) },
    { id: 'A', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 2], [1.2, 0, 3.6]) },
    { id: 'B', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 2.5], [-1.2, 0, 4.1]) },
  ],
  plants: [{ id: 'P', taxon: 'lonicera-henryi', bed: 'E', climbs }],
});

test('limbsOf: a list end to end is one limb, as before; two cables leaving the one before split it', () => {
  const s = forking();
  const given = s.cables.map((c) => ({ id: c.id, s: { points: c.points_m } }));
  assert.deepEqual(limbsOf(given).limbs.map((l) => l.map((g) => g.id)), [['T', 'A'], ['T', 'B']]);
  assert.deepEqual(limbsOf(given).parents, [null, 'T', 'T']);
  const chain = climbing().cables.map((c) => ({ id: c.id, s: { points: c.points_m } }));
  assert.deepEqual(limbsOf(chain).limbs.map((l) => l.map((g) => g.id)), [['c1', 'c2']]);
});

test('a forking route: reach and cover along every limb, the season each limb\'s end is reached, and how many leaders it keeps', needs, async () => {
  const out = await plantsSpeak(folderOf(forking()));
  const reach = out.notes.filter((n) => n.check === REACH && n.about[0] === 'P');
  const cover = out.notes.filter((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'P');
  assert.equal(reach.length, 2);
  assert.equal(cover.length, 2);
  assert.deepEqual(cover.map((n) => n.figures.limb_climbs), [['T', 'A'], ['T', 'B']]);
  for (const n of cover) {
    assert.match(n.text, /^Limb [12] of 2 \(T, then [AB]\): /);
    assert.equal(n.figures.route.filter((x) => x.on === null).length, 1, 'no air between the branches: each limb leaves the trunk where its branch does');
    assert.ok(Number.isInteger(n.figures.end_reached.fast_season));
  }
  assert.ok(cover[1].figures.end_reached.fast_season >= cover[0].figures.end_reached.fast_season, 'the longer limb no sooner');
  assert.equal(out.notes.filter((n) => n.check === LEAD).length, 1, 'one lead: the limbs share the trunk');
  const leaders = out.notes.find((n) => n.check === LEADERS);
  assert.equal(leaders.figures.leaders, 2);
  assert.deepEqual(leaders.figures.forks_at, ['T']);
  const starts = json(join(LIBRARY, 'species', 'lonicera-henryi', 'model.json')).params['architecture.trunkStemStartYears'].value;
  assert.equal(leaders.figures.stems_most, starts.length);
  assert.equal(leaders.says, starts.length >= 2 ? 'fine' : 'unknown');
  assert.deepEqual(out.checks.find((c) => c.id === REACH).plants, { fine: 1, costs: 0, no: 0, unknown: 0 }, 'one plant, counted once');
  const chain = await plantsSpeak(folderOf(forking(['T', 'A'])));
  assert.ok(!chain.notes.some((n) => n.check === LEADERS), 'a chain keeps one leader: nothing to say');
  assert.ok(!chain.notes.some((n) => /^Limb /.test(n.text)));
});

test('a figure the library is missing is one note, about every plant it is missing for, naming each kind; their own answers kept', needs, async () => {
  const s = forking(['T']);
  s.plants = [{ id: 'G1', taxon: 'lonicera-periclymenum-graham-thomas', bed: 'E', climbs: ['A'] }, { id: 'G2', taxon: 'lonicera-periclymenum-graham-thomas', bed: 'E', climbs: ['B'] }, { id: 'H', taxon: 'hedera-helix', bed: 'E', climbs: ['T'] }];
  const out = await plantsSpeak(folderOf(s));
  const missing = out.notes.filter((n) => n.figures?.missing === 'architecture.maxStemLengthM');
  assert.equal(missing.length, 1);
  const [n] = missing;
  assert.equal(n.waits_on, 'library');
  assert.equal(n.short, 'no figure for how long its stems get');
  for (const id of ['G1', 'G2', 'H']) assert.ok(n.about.includes(id));
  assert.deepEqual(n.figures.taxa.sort(), ['hedera-helix', 'lonicera-periclymenum-graham-thomas']);
  assert.match(n.text, /^The plant library holds no length of stem \(architecture\.maxStemLengthM\) for /);
  assert.equal(n.figures.notes.length, 3, 'each plant\'s own answer, whole');
  assert.deepEqual(out.checks.find((c) => c.id === REACH).plants.unknown, 3, 'still counted a plant each');
});

test('a route between the shortest and longest stems the library gives is the designer\'s, not a missing figure', needs, async () => {
  const stem = json(join(LIBRARY, 'species', 'lonicera-henryi', 'model.json')).params['architecture.maxStemLengthM'].value;
  const s = forking(['T']);
  const top = (stem[0] + stem[1]) / 2;
  s.cables[0].points_m = steps([0, 0, 0], [0, 0, top]);
  const n = (await plantsSpeak(folderOf(s))).notes.find((x) => x.check === REACH);
  assert.equal(n.says, 'unknown');
  assert.equal(n.waits_on, 'designer');
  assert.equal(n.short, STEM_BAND_SHORT);
});

test('the reach note\'s offer to end the route sooner says, as the planting offers do, how far up its new last support it gets by year', needs, async () => {
  const stem = json(join(LIBRARY, 'species', 'lonicera-henryi', 'model.json')).params['architecture.maxStemLengthM'].value;
  const s = forking(['T', 'U']);
  const top = (stem[0] + stem[1]) / 2;
  s.cables = [
    { id: 'T', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0], [0, 0, stem[0] / 2]) },
    { id: 'U', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, stem[0] / 2], [0, 0, top]) },
  ];
  const n = (await plantsSpeak(folderOf(s))).notes.find((x) => x.check === REACH && x.about[0] === 'P');
  assert.equal(n.short, STEM_BAND_SHORT);
  const end = n.moves.find((mv) => /^End P's route on T: /.test(mv.words));
  assert.ok(end, 'the route ended on T is offered');
  assert.match(end.command, / P lonicera-henryi E T$/);
  assert.match(end.words, /within the [\d.]+ m every stem of it gets to \(it then climbs T to its end, and leaves U with no plant\): (all )?\d+\.\d m of T covered by year \d \(the (first|last) year drawn[^)]*\) at the slow pace\.$/);
});

// --- how broad the cover is, and the leaf it makes ---------------------------------------------

const modelOf = (id) => json(join(LIBRARY, 'species', id, 'model.json')).params;

test('cover has its breadth by phase and pace, from the library\'s side shoots and leaves, thinner toward the tip, its figures named', needs, async () => {
  const p = modelOf('lonicera-henryi');
  const out = await plantsSpeak(folderOf(forking(['T'])));
  const n = out.notes.find((x) => x.check === COVER && x.short !== HANDOVER_SHORT && x.about[0] === 'P');
  const leaf = p['organs.leafLengthM'].value;
  const ss = p['sideShoots.lengthM'].value;
  const age = p['sideShoots.bearingWoodAgeYears'].value;
  const ssLeaf = (p['organs.sideShootLeafLengthM'] ?? p['organs.leafLengthM']).value;
  const angle = p['sideShoots.branchAngleDeg']?.value;
  const sin = (d) => Math.sin((d * Math.PI) / 180);
  const base = [ss[0] * (angle ? sin(angle[0]) : 1) + ssLeaf[0], ss[1] * (angle ? sin(angle[1]) : 1) + ssLeaf[1]];
  assert.equal(n.figures.breadth.same_all_along, false);
  assert.equal(n.figures.breadth.bearing_wood_age_years, age);
  assert.ok(n.figures.breadth.rests_on.includes('lonicera-henryi.model.sideShoots.lengthM'));
  for (const ph of ['y3', 'y5']) {
    const b = n.figures.by_phase[ph];
    assert.deepEqual(b.breadth_m.slow, { base: Math.round(base[0] * 1000) / 1000, tip: leaf[0] });
    assert.deepEqual(b.breadth_m.fast, { base: Math.round(base[1] * 1000) / 1000, tip: leaf[1] });
    assert.deepEqual(b.depth_m, b.breadth_m, 'out from it taken as to the side, and said');
    assert.ok(b.bearing_m.fast <= b.fast_m && b.bearing_m.slow <= b.slow_m, 'wood that bears side shoots is the older part of what is grown');
  }
  assert.match(n.text, /thinner toward the tip/);
  assert.ok(n.rests_on.some((r) => r.id === 'lonicera-henryi.model.sideShoots.lengthM' && r.their_status === p['sideShoots.lengthM'].status), 'its status carried through');
});

test('where the library holds no side shoot length, the leaves alone give the breadth, the same all along, and the missing figure is one note a kind', needs, async () => {
  const p = modelOf('clematis-armandi');
  assert.ok(!Array.isArray(p['sideShoots.lengthM']?.value), 'the test needs a kind with no side shoot length');
  const s = forking(['T']);
  s.plants = [{ id: 'K1', taxon: 'clematis-armandi', bed: 'E', climbs: ['T'] }, { id: 'K2', taxon: 'clematis-armandi', bed: 'E', climbs: ['T', 'B'] }];
  const out = await plantsSpeak(folderOf(s));
  const n = out.notes.find((x) => x.check === COVER && x.short !== HANDOVER_SHORT && x.about[0] === 'K1' && x.measure);
  assert.equal(n.figures.breadth.same_all_along, true);
  assert.deepEqual(n.figures.by_phase.y5.breadth_m.fast, { base: p['organs.leafLengthM'].value[1], tip: p['organs.leafLengthM'].value[1] });
  const missing = out.notes.filter((x) => x.figures?.missing === 'sideShoots.lengthM');
  assert.equal(missing.length, 1);
  assert.deepEqual(missing[0].figures.taxa, ['clematis-armandi']);
  assert.equal(missing[0].waits_on, 'library');
  assert.ok(missing[0].about.includes('K1') && missing[0].about.includes('K2'));
});

test('the leaf the cover makes facing out, one measure by year, a stretch two plants share counted once', needs, async () => {
  const one = await plantsSpeak(folderOf(forking(['T'])));
  const a = one.notes.find((x) => x.check === LEAF);
  assert.equal(a.measure, true);
  assert.equal(a.waits_on, 'growth');
  for (const ph of ['y1', 'y3', 'y5']) assert.ok(a.figures.by_phase[ph].slow_m2 <= a.figures.by_phase[ph].fast_m2);
  assert.ok(a.figures.by_phase.y5.fast_m2 >= a.figures.by_phase.y1.fast_m2);
  const n = one.notes.find((x) => x.check === COVER && x.short !== HANDOVER_SHORT && x.about[0] === 'P');
  const most = 2 * n.figures.by_phase.y5.breadth_m.fast.base * n.figures.by_phase.y5.fast_m;
  assert.ok(a.figures.by_phase.y5.fast_m2 <= most + 0.05, 'never more than the broadest strip as long as the cover');
  const s = forking(['T']);
  s.plants.push({ id: 'Q', taxon: 'lonicera-henryi', bed: 'E', climbs: ['T'] });
  const two = (await plantsSpeak(folderOf(s))).notes.find((x) => x.check === LEAF);
  assert.deepEqual(two.figures.by_phase, a.figures.by_phase, 'a second plant on the same stretch adds no leaf');
});

// --- what a design gives back ------------------------------------------------------------------

test('account geometry: the timber\'s volume, a block\'s faces, and the share of a face behind a band before it', async () => {
  const { timberVolume, facesOf, wallShares } = await import('./account.mjs');
  assert.deepEqual(timberVolume({ members: [{ id: 'a', length_m: 2, width_m: 0.1, depth_m: 0.2 }, { id: 'b', points_m: [[0, 0, 0], [0, 0, 1]] }] }), { volume_m3: 0.04, members: 2, unsized: ['b'] });
  const faces = facesOf({ blocks: [{ id: 'H', at: [2, 2], size: [4, 4], turned: 0, height_m: 3 }] });
  const south = faces.find((f) => f.face === 'south');
  assert.deepEqual(south.origin, [0, 0]);
  assert.deepEqual(south.out, [0, -1]);
  const supports = new Map([['c', [[2, -0.5, 0], [2, -0.5, 3]]]]);
  const route = [{ on: 'c', from_m: 0, to_m: 3 }];
  const by_phase = { y1: { slow_m: 3, fast_m: 3, bearing_m: { slow: 0, fast: 0 }, breadth_m: { slow: { base: 0.5, tip: 0.5 }, fast: { base: 0.5, tip: 0.5 } } } };
  const [w] = wallShares([south], [{ plant: 'P', route, by_phase }], supports, [{ id: 'y1' }]);
  assert.equal(w.face, 'south');
  assert.ok(Math.abs(w.by_phase.y1.fast - 0.25) < 0.04, `a band 1 m broad up the whole of a 4 m face is a quarter of it: ${w.by_phase.y1.fast}`);
  assert.equal(wallShares([faces.find((f) => f.face === 'north')], [{ plant: 'P', route, by_phase }], supports, [{ id: 'y1' }]).length, 0, 'not before the north face');
});

const facade = () => ({
  site: { latitude_deg: 51.5, north_deg: 0, ground: { type: 'flat', level_m: 0 } },
  phases: [{ id: 'y1', name: 'Year 1', year: 1 }, { id: 'y5', name: 'Year 5', year: 5 }],
  blocks: [{ id: 'house', at: [3, 4.5], size: [6, 9], turned: 0, height_m: 6 }],
  places: [{ id: 'walk', at: [3, -2], size: [6, 2], turned: 0, headroom_m: 2.5 }],
  beds: [{ id: 'E', at_m: [3, -0.8, 0] }],
  cables: [{ id: 'c', diameter_mm: 6, surface: 'smooth', points_m: steps([3, -0.6, 0.1], [3, -0.6, 5]) }],
  plants: [{ id: 'P', taxon: 'lonicera-henryi', bed: 'E', climbs: ['c'] }],
});
const lines6 = [{ id: 'R', width_m: 0.1, depth_m: 0.2, length_m: 5, points_m: [[2, -0.6, 0], [2, -0.6, 5]] }];

// A book of standing figures made here: the building's own is not in the public repository, and a test builds what it needs.
const withBook = async (figures, fn) => {
  const was = process.env.BOWER_STANDING_BOOK_DIR;
  const dir = mkdtempSync(join(tmpdir(), 'table-book-'));
  if (figures) writeFileSync(join(dir, 'standing.json'), JSON.stringify({ figures }));
  process.env.BOWER_STANDING_BOOK_DIR = dir;
  try {
    return await fn();
  } finally {
    if (was === undefined) delete process.env.BOWER_STANDING_BOOK_DIR;
    else process.env.BOWER_STANDING_BOOK_DIR = was;
  }
};

test('gives: with no book of standing figures, the timber is a volume and its mass and carbon are unknown, for the maker to give', needs, async () => {
  const { speak: givesSpeak } = await import('./gives.mjs');
  const out = await withBook(null, () => givesSpeak(folderOf(facade(), lines6)));
  const timber = out.notes.filter((n) => n.check === 'gives.carbon').find((n) => n.about.includes('timber'));
  assert.equal(timber.says, 'unknown');
  assert.equal(timber.waits_on, 'maker');
  assert.match(timber.text, /0\.1 m3/);
});

test('gives: an account a client can read, each line a measure with what it rests on, nothing claimed past the figures', needs, async () => {
  const { speak: givesSpeak } = await import('./gives.mjs');
  const out = await withBook({ 'timber.density_kg_per_m3': { value: 400, unit: 'kg/m3, a figure made in this test', status: 'guess' } }, () => givesSpeak(folderOf(facade(), lines6)));
  const by = (c) => out.notes.filter((n) => n.check === c);
  const leaf = by('gives.leaf')[0];
  assert.equal(leaf.measure, true);
  assert.ok(leaf.figures.by_phase.y5.fast_m2 >= leaf.figures.by_phase.y1.fast_m2);
  const shade = by('gives.shade');
  assert.ok(shade.some((n) => n.measure && n.figures.place === 'walk' && n.figures.area_m2 === null), 'the hours at the place; the area not claimed');
  assert.ok(shade.some((n) => n.says === 'unknown' && n.waits_on === 'library' && /organs.leafAreaIndex/.test(n.text)), 'what the cover adds: unknown, the figure named');
  const wall = by('gives.wall')[0];
  assert.equal(wall.figures.face, 'south');
  assert.ok(wall.figures.by_phase.y5.slow <= wall.figures.by_phase.y5.fast);
  assert.match(wall.text, /not leaves/);
  const timber = by('gives.carbon').find((n) => n.about.includes('timber'));
  assert.equal(timber.says, 'fine');
  assert.equal(timber.measure, true);
  assert.equal(timber.figures.volume_m3, 0.1);
  assert.equal(timber.figures.mass_kg, Math.round(0.1 * timber.figures.density_kg_m3));
  assert.deepEqual(timber.figures.carbon_kg, { at_most: Math.round(timber.figures.mass_kg * timber.figures.carbon_share), at_least: null }, 'a ceiling: the moisture that would set the floor is not held');
  const share = timber.rests_on.find((r) => r.id === 'wood.carbon_share_of_dry_mass');
  assert.equal(share.status, 'published');
  assert.match(share.source, /IPCC/);
  assert.doesNotMatch(share.source, /https?:/, 'the source named in words');
  assert.match(timber.text, /moisture|how wet/i);
  assert.match(timber.text, /\(a guess\)/);
  assert.match(timber.text, /stored, not saved/);
  assert.equal(by('gives.water').length, 1);
  assert.equal(by('gives.water')[0].waits_on, 'library');
  assert.equal(by('gives.wildlife').length, 1);
  const account = by('gives.account')[0];
  assert.equal(account.measure, true);
  assert.ok(account.text.split(/\s+/).length <= 120);
  assert.doesNotMatch(account.text, /good|great|rich|lush|green(?!house)|generous|excellent|significant|healthy/i, 'no adjectives of praise');
  for (const n of out.notes) if (['no', 'costs', 'unknown'].includes(n.says)) assert.ok(n.short && n.waits_on, `${n.check} carries short and waits_on`);
});

// --- figures the library's session expects, read the day they land -------------------------------

/** A copy of the plant library's code and of lonicera-henryi, with figures under the names the library's session expects. */
async function libraryWith({ params = {}, taxon = {}, observations = [] } = {}) {
  const { cpSync } = await import('node:fs');
  const dir = mkdtempSync(join(tmpdir(), 'table-library-'));
  cpSync(core, join(dir, 'packages', 'core', 'src'), { recursive: true });
  const sp = join(dir, 'species', 'lonicera-henryi');
  cpSync(join(LIBRARY, 'species', 'lonicera-henryi'), sp, { recursive: true });
  const model = JSON.parse(readFileSync(join(sp, 'model.json'), 'utf8'));
  writeFileSync(join(sp, 'model.json'), JSON.stringify({ ...model, params: { ...model.params, ...params } }));
  const t = JSON.parse(readFileSync(join(sp, 'taxon.json'), 'utf8'));
  writeFileSync(join(sp, 'taxon.json'), JSON.stringify({ ...t, ...taxon }));
  if (observations.length) writeFileSync(join(sp, 'observations.json'), JSON.stringify({ schemaVersion: 1, taxonId: 'lonicera-henryi', observations }));
  const { openLibrary } = await import('./plants.mjs');
  return openLibrary(dir);
}
const sourced = (value, status = 'measured') => ({ value, status, source: 'a figure made in this test' });

test('a figure under the name the library\'s session expects is read, with its status; without it the voice names that name', needs, async () => {
  const { EXPECTS } = await import('./account.mjs');
  const { speak: givesSpeak } = await import('./gives.mjs');
  const { state } = await import('./plants.mjs');
  const bare = await givesSpeak(folderOf(facade(), lines6), { library: await libraryWith() });
  const want = (out, check) => out.notes.filter((n) => n.check === check && n.says === 'unknown').map((n) => JSON.stringify(n.figures?.missing ?? '') + n.text).join(' ');
  assert.match(want(bare, 'gives.shade'), /organs\.leafAreaIndex/);
  assert.match(want(bare, 'gives.water'), /water\.seasonTranspirationL/);
  assert.match(want(bare, 'gives.carbon'), /wood\.basicDensityKgM3/);
  assert.match(want(bare, 'gives.wildlife'), /wildlife in taxon\.json/);
  assert.deepEqual(Object.values(EXPECTS).sort(), ['organs.leafAreaIndex', 'roots.soilVolumeL', 'water.seasonTranspirationL', 'wildlife', 'wood.basicDensityKgM3']);

  const lib = await libraryWith({
    params: { 'organs.leafAreaIndex': sourced([2, 4], 'provisional_design_assumption'), 'water.seasonTranspirationL': sourced([100, 200]), 'wood.basicDensityKgM3': sourced(500, 'peer_reviewed') },
    taxon: { wildlife: sourced('a figure made in this test', 'published_plant_profile') },
  });
  const f = folderOf(facade(), lines6);
  const file = join(f, 'bonds.json');
  writeFileSync(file, JSON.stringify({ schema: 'drawings-in-code.bonds/1', of: state(f), members: [], feet: { from: 'a run made in this test', plants: { P: [{ phase: 'y1', year: 1, low: 4, as_modelled: 5, high: 6 }, { phase: 'y5', year: 5, low: 10, as_modelled: 12, high: 14 }] } } }));
  const out = await givesSpeak(f, { library: lib, grown: file });
  const one = (check, pred = () => true) => out.notes.find((n) => n.check === check && pred(n));
  const shade = one('gives.shade', (n) => n.figures?.leaf_area_index);
  assert.equal(shade.says, 'fine');
  assert.deepEqual(shade.figures.leaf_area_index, { 'lonicera-henryi': [2, 4] });
  assert.equal(shade.rests_on[0].status, 'guess', 'a provisional figure is said to be a guess');
  const water = one('gives.water');
  assert.equal(water.says, 'fine');
  assert.deepEqual([water.figures.litres_low, water.figures.litres_high], [100, 200], 'one plant of the kind');
  assert.equal(water.rests_on[0].their_status, 'measured');
  const carbon = one('gives.carbon', (n) => n.about.includes('P') && n.figures?.by_phase);
  assert.equal(carbon.says, 'fine');
  assert.equal(carbon.figures.thickness_from, 'grown run');
  assert.match(carbon.more[0], /from the grown run \(a run made in this test/);
  const cover = (await plantsSpeak(f, lib)).notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'P').figures.by_phase.y5;
  const rod = (d, L) => 500 * (Math.PI / 4) * (d / 1000) ** 2 * L * 0.5;
  assert.equal(carbon.figures.by_phase.y5.carbon_low_kg, Math.round(rod(10, cover.slow_m) * 10) / 10);
  assert.equal(carbon.figures.by_phase.y5.carbon_high_kg, Math.round(rod(14, cover.fast_m) * 10) / 10);
  assert.equal(one('gives.wildlife').says, 'fine');
  assert.equal(one('gives.wildlife').rests_on[0].their_status, 'published_plant_profile');

  writeFileSync(file, JSON.stringify({ schema: 'drawings-in-code.bonds/1', of: 'an earlier state', members: [], feet: { from: 'x', plants: { P: [] } } }));
  const stale = (await givesSpeak(f, { library: lib, grown: file })).notes.find((n) => n.check === 'gives.carbon' && n.about.includes('P') && n.waits_on === 'growth');
  assert.equal(stale.says, 'unknown', 'a run of another state gives no thickness');
  assert.match(stale.text, /grown run of this state/);
  assert.doesNotMatch(stale.text, /basicDensityKgM3/, 'the density is held, so not asked for');
});

test('a container judged on the soil a plant needs at its age, where the library holds that series (roots.soilVolumeL)', needs, async () => {
  const lib = await libraryWith({ params: { 'water.seasonTranspirationL': sourced(150) }, observations: [{ id: 'test.soil', quantity: 'roots.soilVolumeL', value: [10, 20], unit: 'L', age: { years: [1, 5] }, subject: { name: 'Lonicera henryi', relation: 'this_taxon' }, status: 'measured', source: 'a figure made in this test' }] });
  const pot = async (volume_l) => (await plantsSpeak(folderOf(potted({ volume_l }), lineL), lib)).notes.find((n) => n.check === POT);
  const big = await pot(60);
  assert.equal(big.says, 'fine');
  assert.equal(big.figures.missing, undefined);
  assert.equal(big.figures.water_l_per_season, 150);
  assert.match(big.text, /needs 10 to 20 litres of soil \(measured\), against 60/);
  assert.equal((await pot(15)).says, 'unknown', 'within the band');
  const small = await pot(5);
  assert.equal(small.says, 'no');
  assert.equal(small.waits_on, 'designer');
  assert.match(small.moves[0].words, /20 litres or more/);
  const none = (await plantsSpeak(folderOf(potted(), lineL), await libraryWith())).notes.find((n) => n.check === POT);
  assert.ok(none.figures.missing.some((x) => x.includes('roots.soilVolumeL')) && none.figures.missing.some((x) => x.includes('water.seasonTranspirationL')));
});

test('a grown run of this state with no feet: gives.carbon says plainly there is no foot thickness in this run, and nothing fails', needs, async () => {
  const { speak: givesSpeak } = await import('./gives.mjs');
  const { state } = await import('./plants.mjs');
  const lib = await libraryWith({ params: { 'wood.basicDensityKgM3': sourced(500) } });
  const f = folderOf(facade(), lines6);
  const file = join(f, 'bonds.json');
  writeFileSync(file, JSON.stringify({ schema: 'drawings-in-code.bonds/1', of: state(f), members: [] }));
  const out = await givesSpeak(f, { library: lib, grown: file });
  // the density is held: only a growth run's foot is lacking, so it waits on a growth run, with no library figure missing
  const carbon = out.notes.find((n) => n.check === 'gives.carbon' && n.about.includes('P') && n.waits_on === 'growth');
  assert.equal(carbon.says, 'unknown');
  assert.equal(carbon.missing, undefined);
  assert.match(carbon.text, /a growth run of this state \(python -m bower\.table grow \S+\) gives the thickness at each foot/);
  assert.match(carbon.text, /no foot thickness in this run/);
  assert.ok(out.notes.some((n) => n.check === 'gives.account'), 'the account is still given');
});

test('a growth run is named one way to a designer, the table\'s own command: no note\'s or move\'s words hold "npm run", in the plants\' and the gives\' answers, with a run of this state, of an earlier one, or none', needs, async () => {
  const { speak: givesSpeak } = await import('./gives.mjs');
  const { state, GROW_COMMAND } = await import('./plants.mjs');
  const lib = await libraryWith({ params: { 'wood.basicDensityKgM3': sourced(500) } });
  const f = folderOf(facade(), lines6);
  const file = join(f, 'bonds.json');
  const said = (out) => JSON.stringify([out.notes, out.checks ?? null, out.grown_run ?? null]);
  let grows = 0;
  for (const run of [null, { schema: 'drawings-in-code.bonds/1', of: state(f), members: [] }, { schema: 'drawings-in-code.bonds/1', of: 'an earlier state', members: [], feet: { from: 'x', plants: { P: [] } } }]) {
    if (run) writeFileSync(file, JSON.stringify(run));
    const grown = run ? { grown: file } : {};
    for (const out of [await plantsSpeak(f, lib, grown), await givesSpeak(f, { library: lib, ...grown })]) {
      assert.doesNotMatch(said(out), /npm run/);
      for (const m of out.notes.flatMap((n) => n.moves ?? []).filter((x) => x.do === 'grow')) {
        grows += 1;
        assert.ok(m.command.startsWith(`${GROW_COMMAND} `), m.command);
      }
    }
  }
  const out = await givesSpeak(f, { library: lib, grown: file });
  assert.ok(out.notes.some((n) => n.text.includes(GROW_COMMAND)), 'the gives voice names the command where it sends a designer to a growth run');
  return grows; // grow moves found and checked (none where the folder's notes offer none)
});

test('every note of the plants, sun and gives voices has a kind, and check + kind + about (sorted) is unique in one answer', needs, async () => {
  const { identityOf } = await import('./taxa.mjs');
  const { speak: givesSpeak } = await import('./gives.mjs');
  const unique = (out, where) => {
    const ids = out.notes.map(identityOf);
    for (const n of out.notes) {
      assert.ok(typeof n.kind === 'string' && /^[a-z0-9_]+$/.test(n.kind), `${where}: ${n.check} has a kind`);
      assert.doesNotMatch(n.kind, /\d/, `${where}: ${n.check}'s kind "${n.kind}" carries no figure or year`);
    }
    const dup = ids.filter((id, i) => ids.indexOf(id) !== i);
    assert.deepEqual(dup, [], `${where}: identities told twice`);
  };
  const fork = await plantsSpeak(folderOf(forking()));
  const reachP = fork.notes.filter((n) => n.check === REACH && n.about.includes('P'));
  assert.equal(reachP.length, 2, 'two notes about the same plant from one check');
  unique(fork, 'a forking route');
  for (const [where, s, m] of [['containers', potted(), lineL], ['a facade', facade(), lines6]]) {
    const f = folderOf(s, m);
    unique(await plantsSpeak(f), `${where}, plants`);
    unique(await sunSpeak(f), `${where}, sun`);
    unique(await givesSpeak(f), `${where}, gives`);
  }
  // the same note keeps its identity when only the order of the plants it gathers changes
  assert.equal(identityOf({ check: 'c', kind: 'k', about: ['b', 'a'] }), identityOf({ check: 'c', kind: 'k', about: ['a', 'b'] }));
  const { existsSync } = await import('node:fs');
  for (const w of ['facade-1/facade', 'finish-1/hedgescreen']) {
    const f = resolve(here, '../../bower-blender/work', w);
    if (!existsSync(join(f, 'structure.json'))) continue;
    unique(await plantsSpeak(f), `${w}, plants`);
    unique(await sunSpeak(f), `${w}, sun`);
    unique(await givesSpeak(f), `${w}, gives`);
  }
});

// --- the audit of 9 December: offers that would not do what they say, and notes no designer can answer -----------

test('a cable out of every plant\'s reach is offered nothing, and says so; a last support that runs down from where it is met is climbed for none of it, and ending a route there is not offered', async () => {
  const s = crossing();
  s.cables.push({ id: 'hi', diameter_mm: 4, surface: 'smooth', points_m: [[6, 0, 3], [6, 0, 4]] }); // 3 m up, far from E and from c3 and c4
  s.cables.push({ id: 'dn', diameter_mm: 4, surface: 'smooth', points_m: [[1, 0.2, 3], [1.5, 0.2, 2.5]] }); // runs down from beside c4's top
  s.plants[0].climbs = ['c3', 'c4', 'dn'];
  const out = await plantsSpeak(folderOf(s));
  const hi = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'hi');
  assert.deepEqual(hi.moves, []);
  assert.match(hi.text, /Nothing is offered/);
  const p = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'P');
  assert.match(p.text, /none of dn \(0\.7 m long\): it meets it at its top end and the support runs down from there/);
  const dn = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'dn');
  assert.doesNotMatch(dn.text, /P climbs it from 0\.0 m to 0\.0 m/, 'no climb of no length');
  assert.ok(!dn.moves.some((mv) => /^End P's route on dn/.test(mv.words)), 'dn is already its last');
});

test('a route within its stems\' band offers the longest shorter route its supports allow, as a command; where there is none, it says so and offers nothing it cannot take', async () => {
  const tall = (cables) => ({ phases: [{ id: 'y1', year: 1 }, { id: 'y5', year: 5 }], beds: [{ id: 'E', at_m: [0, -0.1, 0] }], cables, plants: [{ id: 'P', taxon: 'lonicera-henryi', bed: 'E', climbs: cables.map((c) => c.id) }] });
  const one = await plantsSpeak(folderOf(tall([{ id: 'a', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0], [0, 0, 7]) }])));
  const r1 = one.notes.find((n) => n.check === REACH && n.about[0] === 'P');
  assert.equal(r1.says, 'unknown');
  assert.match(r1.moves[0].words, /^No route on these supports is 5 m or less: a alone, climbed to its top, is 7\.1 m/);
  assert.ok(r1.moves.filter((mv) => !/kinds that would reach/.test(mv.words) && !mv.stop).every((mv) => !mv.command), 'no shorter route is offered as if it could be taken');
  const two = await plantsSpeak(folderOf(tall([{ id: 'a', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0], [0, 0, 4]) }, { id: 'b', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0.05, 4], [0, 0.05, 7]) }])));
  const r2 = two.notes.find((n) => n.check === REACH && n.about[0] === 'P');
  assert.match(r2.moves[0].command, /^python -m bower\.table plant .* P lonicera-henryi E a$/);
  assert.match(r2.moves[0].words, /leaves b with no plant/);
});

test('gives: the shade on a block\'s face, which no move answers, is said in the place\'s note and not told as an open note', needs, async () => {
  const { speak: givesSpeak } = await import('./gives.mjs');
  const out = await givesSpeak(folderOf(facade(), lines6));
  assert.ok(!out.notes.some((n) => n.check === 'gives.shade' && n.says === 'unknown' && /block's face/.test(n.text)));
  assert.match(out.notes.find((n) => n.check === 'gives.shade' && n.figures?.place === 'walk').text, /nor the shade on a block's face/);
});

test('a grown run in the folder: one line at the head of the plants\' answer says whether it is of this state, or behind by which moves', async () => {
  const { state } = await import('./plants.mjs');
  const f = folderOf(crossing());
  const file = join(f, 'bonds.json');
  writeFileSync(file, JSON.stringify({ schema: 'drawings-in-code.bonds/1', of: state(f), members: [] }));
  const same = await plantsSpeak(f, null, { grown: file });
  assert.equal(same.grown_run.same, true);
  assert.match(same.grown_run.line, /is of this very state of the folder/);
  writeFileSync(join(f, 'journal.jsonl'), [{ at: '2000-01-01T00:00:00+00:00', did: 'plant', thing: 'OLD' }, { at: '2999-01-01T00:00:00+00:00', did: 'plant', thing: 'Q' }, { at: '2999-01-02T00:00:00+00:00', did: 'string', thing: 'c9' }].map((e) => JSON.stringify(e)).join('\n') + '\n');
  writeFileSync(file, JSON.stringify({ schema: 'drawings-in-code.bonds/1', of: 'an earlier state', members: [] }));
  const behind = await plantsSpeak(f, null, { grown: file });
  assert.equal(behind.grown_run.same, false);
  assert.match(behind.grown_run.line, /of an earlier state of the folder, so it answers nothing here: 2 moves since: plant Q, string c9\./);
  assert.equal((await plantsSpeak(folderOf(crossing()), null, { grown: join(f, 'none.json') })).grown_run, undefined, 'no run, no line');
});

test('a route longer than its kind\'s stems: the kinds that climb the same way and would reach are offered, shortest first, as plant moves keeping bed and route; none, and it says so', needs, async () => {
  const { cpSync } = await import('node:fs');
  const { openLibrary } = await import('./plants.mjs');
  const withKinds = (akebiaStem) => {
    const dir = mkdtempSync(join(tmpdir(), 'table-kinds-'));
    cpSync(core, join(dir, 'packages', 'core', 'src'), { recursive: true });
    for (const id of ['lonicera-henryi', 'akebia-quinata', 'clematis-armandi']) cpSync(join(LIBRARY, 'species', id), join(dir, 'species', id), { recursive: true });
    const file = join(dir, 'species', 'akebia-quinata', 'model.json');
    const model = JSON.parse(readFileSync(file, 'utf8'));
    model.params['architecture.maxStemLengthM'] = { ...model.params['architecture.maxStemLengthM'], value: akebiaStem };
    writeFileSync(file, JSON.stringify(model));
    return openLibrary(dir);
  };
  const s = { phases: [{ id: 'y1', year: 1 }, { id: 'y5', year: 5 }], beds: [{ id: 'E', at_m: [0, -0.1, 0] }], cables: [{ id: 'a', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0], [0, 0, 7]) }], plants: [{ id: 'P', taxon: 'lonicera-henryi', bed: 'E', climbs: ['a'] }] };
  const reach = async (lib) => (await plantsSpeak(folderOf(s), lib)).notes.find((n) => n.check === REACH && n.about[0] === 'P');
  const some = await reach(await withKinds([9, 12]));
  const offer = some.moves.find((mv) => mv.do === 'plant' && / P akebia-quinata E a$/.test(mv.command));
  assert.ok(offer, 'akebia twines as the honeysuckle does and its stems are longer than the route');
  assert.match(offer.words, /stems are given as 9 to 12 m \(.+\), it climbs as Lonicera henryi does \(stem_twining\)/);
  assert.match(offer.words, /^Plant an? [a-z -]+ \(Akebia quinata\) in E in place of Lonicera henryi, to climb a: [\d.]+ m of a covered by year 5 \(the last year drawn\) at the slow pace\./, 'the bed, the kind in plain words and by name, the supports, and how far by the year at the slow pace');
  assert.match(offer.words, /Picking a plant is the designer's choice: these are only the kinds that would reach\./);
  assert.ok(!some.moves.some((mv) => /clematis-armandi/.test(mv.command ?? '')), 'a petiole twiner climbs another way');
  const none = await reach(await withKinds([5, 6]));
  assert.ok(!none.moves.some((mv) => mv.do === 'plant' && / P [a-z-]+ E a$/.test(mv.command ?? '')));
  assert.match(none.moves.at(-1).words, /^The library holds no kind that climbs as Lonicera henryi does \(stem_twining\)/);
});

test('ending a route sooner says before it is taken which supports it leaves with no plant', async () => {
  const tall = { phases: [{ id: 'y1', year: 1 }, { id: 'y5', year: 5 }], beds: [{ id: 'E', at_m: [0, -0.1, 0] }], cables: [{ id: 'a', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0], [0, 0, 4]) }, { id: 'b', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0.05, 4], [0, 0.05, 7]) }], plants: [{ id: 'P', taxon: 'lonicera-henryi', bed: 'E', climbs: ['a', 'b'] }] };
  const r = (await plantsSpeak(folderOf(tall))).notes.find((n) => n.check === REACH && n.about[0] === 'P');
  assert.match(r.moves[0].words, /and leaves b with no plant\)/);
});

test('a grouped note keeps its identity when one more plant is planted, and its about grows by one', needs, async () => {
  const { identityOf } = await import('./taxa.mjs');
  const { speak: givesSpeak } = await import('./gives.mjs');
  const two = facade();
  two.plants.push({ id: 'Q', taxon: 'lonicera-henryi', bed: 'E', climbs: ['c'] });
  const three = facade();
  three.plants.push({ id: 'Q', taxon: 'lonicera-henryi', bed: 'E', climbs: ['c'] }, { id: 'Z', taxon: 'lonicera-henryi', bed: 'E', climbs: ['c'] });
  for (const [voice, speak] of [['plants', (f) => plantsSpeak(f)], ['sun', (f) => sunSpeak(f)], ['gives', (f) => givesSpeak(f)]]) {
    const a = (await speak(folderOf(two, lines6))).notes.filter((n) => n.group);
    const b = new Map((await speak(folderOf(three, lines6))).notes.filter((n) => n.group).map((n) => [identityOf(n), n]));
    if (voice !== 'sun') assert.ok(a.length, `${voice}: some grouped notes`);
    for (const n of a) {
      const m = b.get(identityOf(n));
      assert.ok(m, `${voice}: ${identityOf(n)} is the same note with one more plant`);
      if (n.about.includes('Q')) assert.deepEqual([...m.about].sort(), [...n.about, 'Z'].sort(), `${voice}: ${n.check} gathers Z too`);
    }
  }
});

// --- a route that stops partway (plants[].stop_m) ------------------------------------------------

const stopped = (stop, extra = {}) => ({
  phases: [{ id: 'y1', name: 'Year 1', year: 1 }, { id: 'y5', name: 'Year 5', year: 5 }],
  beds: [{ id: 'E', at_m: [0, -0.1, 0] }],
  cables: [{ id: 'a', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0], [0, 0, 4]) }, { id: 'b', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0.05, 4], [0, 0.05, 7]) }],
  plants: [{ id: 'P', taxon: 'lonicera-henryi', bed: 'E', climbs: ['a', 'b'], ...(stop === null ? {} : { stop_m: stop }) }],
  ...extra,
});

test('a stopped route ends at its stop: reach, cover and the cable left over all measure the shortened route, and say the stop is why', async () => {
  const out = await plantsSpeak(folderOf(stopped(0.8)));
  const c = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'P');
  assert.deepEqual(c.figures.route.at(-1), { on: 'b', from_m: 0, to_m: 0.8 });
  assert.equal(c.figures.route_m, Math.round((0.1 + 4 + 0.05 + 0.8) * 1000) / 1000);
  assert.deepEqual({ on: c.figures.stop.on, at_m: c.figures.stop.at_m, short_m: c.figures.stop.short_m }, { on: 'b', at_m: 0.8, short_m: 2.2 });
  const said = [c.text, ...(c.more ?? [])].join(' ');
  assert.match(said, /Its route is stopped 0\.80 m along b from its start, 2\.20 m short of its end \(plant --stop\)/);
  assert.match(said, /y5 \(year 5\): [^;]*its stop/, 'the rows end at its stop, not at "the end"');
  assert.match(said, /It gets to its stop in its/);
  const r = out.notes.find((n) => n.check === REACH && n.about[0] === 'P');
  assert.equal(r.says, 'fine', 'within the shortest its stems are given once stopped');
  assert.match([r.text, ...(r.more ?? [])].join(' '), /stopped 0\.80 m along b/);
  const b = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'b');
  assert.equal(b.figures.on_no_route_m, 2.2, 'the want of cover on b is still against all of b');
  assert.match(b.text, /P climbs it from 0\.0 m to 0\.8 m along it from its start, where its route is stopped \(plant --stop; without the stop it would climb on to 3\.0 m\)/);
  assert.deepEqual(b.figures.stopped, [{ plant: 'P', at_m: 0.8, short_m: 2.2 }]);
  // the leaf the cover makes counts only the stopped route
  const leaf = (o) => o.notes.find((n) => n.check === LEAF).figures.by_phase.y5.fast_m2;
  assert.ok(leaf(out) < leaf(await plantsSpeak(folderOf(stopped(null)))));
});

test('a stop on a cable run along a line is measured from the cable\'s own start, as the table measures it (bower/table.py _stop_on)', async () => {
  const s = stopped(0.8);
  Object.assign(s.cables[1], { kind: 'along', line: 'L', from_m: 0.5 });
  const out = await plantsSpeak(folderOf(s));
  const c = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'P');
  assert.equal(c.figures.route.at(-1).to_m, 0.8, 'not moved by where the cable starts along its line');
  assert.equal(c.figures.stop.short_m, 2.2);
  assert.ok(!out.notes.some((n) => n.figures?.stop_past), 'within the cable: no fault');
});

test('a stop past the end of its support is a fault said plainly, with the command that takes it off, never "short of its end"', async () => {
  const s = stopped(3.4); // b is 3.0 m long
  const out = await plantsSpeak(folderOf(s), null, { shown: 'work/x' });
  const f = out.notes.find((n) => n.check === REACH && n.figures?.stop_past);
  assert.ok(f, 'the fault is told');
  assert.equal(f.says, 'no');
  assert.equal(f.waits_on, 'designer');
  assert.deepEqual(f.about, ['P', 'b']);
  assert.equal(f.text, "P's route is told to stop 3.40 m along b from its start, which is 3.00 m long: the stop is past its end and does nothing; take it off or set it again.");
  assert.equal(f.moves[0].command, 'python -m bower.table plant work/x P lonicera-henryi E a,b --stop=-');
  const c = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'P');
  const said = [c.text, ...(c.more ?? [])].join(' ');
  assert.doesNotMatch(said, /short of its end/);
  assert.match(said, /It is told to stop 3\.40 m along b from its start, and b is 3\.00 m long: the stop is past its end and does nothing/);
  assert.equal(c.figures.route.at(-1).to_m, 3, 'the route runs on to the end');
  // the same stop on a cable that starts 0.5 m along its line is past the cable's own end, not within the line's
  Object.assign(s.cables[1], { kind: 'along', line: 'L', from_m: 0.5 });
  assert.ok((await plantsSpeak(folderOf(s))).notes.some((n) => n.figures?.stop_past?.of_m === 3));
});

test('a stop offered on a cable run along a line is counted from the cable\'s own start, and the table could take it', async () => {
  const lib = await (await import('./plants.mjs')).openLibrary();
  const t = lib.taxon('lonicera-henryi');
  const low = t.model.params['architecture.maxStemLengthM'].value[0];
  const s = stopped(null);
  Object.assign(s.cables[1], { kind: 'along', line: 'L', from_m: 0.7 });
  const offer = (await plantsSpeak(folderOf(s), lib)).notes.filter((n) => n.about[0] === 'P').flatMap((n) => n.moves ?? []).find((mv) => mv.stop);
  assert.ok(offer, 'a stop is offered');
  const at = Math.floor((low - 0.1 - 4 - 0.05) * 100 + 1e-9) / 100;
  assert.equal(offer.stop.at_m, at, 'not moved by the 0.7 m the cable starts along its line');
  assert.ok(at >= 0 && at <= 3, 'between 0 and the cable\'s own 3.0 m, where table.py takes a stop');
  assert.match(offer.words, new RegExp(`^Stop P's route ${at.toFixed(2).replace('.', '\\.')} m along b, measured from its start \\(b is 3\\.00 m long\\)`));
});

test('a route longer than its stems or its pace is offered a stop on its last support, tried on the route it makes, saying what it leaves', async () => {
  const { openLibrary } = await import('./plants.mjs');
  const lib = await openLibrary();
  const t = lib.taxon('lonicera-henryi');
  const s = stopped(null);
  s.plants[0].stock = { diameter_mm: null, length_m: 1.2, age_years: 2 };
  const out = await plantsSpeak(folderOf(s), lib);
  const r = out.notes.find((n) => n.check === REACH && n.about[0] === 'P');
  const low = t.model.params['architecture.maxStemLengthM'].value[0];
  const offer = r.moves.find((mv) => mv.stop);
  assert.ok(offer, 'a stop is offered where the route is longer than every stem gets');
  const at = Math.floor((low - 0.1 - 4 - 0.05) * 100 + 1e-9) / 100;
  assert.equal(offer.stop.at_m, at);
  assert.match(offer.command, new RegExp(`^python -m bower\.table plant .* P lonicera-henryi E a,b --stop=${at} --stock-length=1\.2 --stock-age=2$`), 'the stock it has is kept');
  assert.match(offer.words, /where every stem of it gets to \(the shortest its stems are given is 5 m\)\. Tried: its route would be 5\.0 m, within the shortest its stems are given/);
  assert.match(offer.words, /it leaves 2\.\d m of b beyond the stop, on no plant's route\. A growth run does not take stops, and shows the stem going on past it\.$/);
  assert.ok(r.moves.indexOf(offer) < r.moves.findIndex((mv) => /kinds that would reach/.test(mv.words)), 'beside the routes ended sooner, before other kinds');
  // taken, it is fine
  s.plants[0].stop_m = at;
  const after = (await plantsSpeak(folderOf(s), lib)).notes.find((n) => n.check === REACH && n.about[0] === 'P');
  assert.equal(after.says, 'fine');
  assert.ok(!after.moves.some((mv) => mv.stop));
  // a want of cover that even the fast end of its pace does not meet by its year: the stop where the slow end gets
  // by then, or, where the slow end is not yet on its last support, the fast end, said to be the most it could do
  const paced = async (by) => {
    const w = stopped(null, { phases: [{ id: 'y1', name: 'Year 1', year: 1 }, { id: 'y3', name: 'Year 3', year: 3 }, { id: 'y5', name: 'Year 5', year: 5 }], wants: [{ id: 'w', what: 'cover', of: 'b', by, least: 0.9, most: null, as: 'share' }] });
    w.cables = [{ id: 'a', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0], [0, 0, 1]) }, { id: 'b', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0.05, 1], [0, 0.05, 7]) }];
    const o = await plantsSpeak(folderOf(w), lib);
    return o.notes.filter((n) => n.about[0] === 'P').flatMap((n) => n.moves ?? []).find((mv) => mv.stop);
  };
  const onB = 0.1 + 1 + 0.05;
  const [slow3, fast1] = [lengthAfter(lib.atBandEnd(t.model, 'low'), 3), lengthAfter(lib.atBandEnd(t.model, 'high'), 1)];
  assert.ok(slow3 > onB && slow3 < low && fast1 < low && lengthAfter(lib.atBandEnd(t.model, 'low'), 1) < onB, 'the figures this test is made for');
  const y3 = await paced('y3');
  assert.equal(y3.stop.by, 'slow');
  assert.equal(y3.stop.at_m, Math.floor((slow3 - onB) * 100 + 1e-9) / 100);
  assert.match(y3.words, /where it gets to by Year 3 \(the year w asks\) at the slow end of the library's pace\. Tried: its route would be/);
  const y1 = await paced('y1');
  assert.equal(y1.stop.by, 'fast');
  assert.equal(y1.stop.at_m, Math.floor((fast1 - onB) * 100 + 1e-9) / 100);
  assert.match(y1.words, /by Year 1 \(the year w asks\) at the fast end of the library's pace: the most it could do by then, not a promise/);
});

test('the sun reads a stopped plant only as far as its stop', needs, async () => {
  const s = { ...stopped(0.8), ...sited([]) };
  const out = await sunSpeak(folderOf(s));
  const n = out.notes.find((x) => x.about[0] === 'P' && x.check === 'sun.light');
  assert.match(n.text, /along a and b as far as its stop/);
  assert.ok(n.more.some((x) => /stopped 0\.80 m along b from its start, 2\.20 m short of its end \(plant --stop\): the light along b is read only as far as that/.test(x)));
});

test('a stop offered that puts a want of cover on its support out of reach says so before it is taken', async () => {
  const s = stopped(null, { wants: [{ id: 'cov-b', what: 'cover', of: 'b', by: 'y5', least: 0.9, most: null, as: 'share' }] });
  const r = (await plantsSpeak(folderOf(s))).notes.find((n) => n.check === REACH && n.about[0] === 'P');
  const offer = r.moves.find((mv) => mv.stop);
  assert.match(offer.words, /then at most \d+% of b \([\d.]+ m\) is on any plant's route, so cov-b \(at least 90% of it by Year 5\) cannot hold\. A growth run does not take stops, and shows the stem going on past it\.$/);
  assert.deepEqual(offer.stop.breaks, ['cov-b']);
});

test('breadth: the side shoots\' high figure is named as the most, and by the first year it bears the cane is all the wood that old', async () => {
  const c = (await plantsSpeak(folderOf(stopped(null)))).notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'P');
  const said = [c.text, ...(c.more ?? [])].join(' ');
  const m = json(join(LIBRARY, 'species', 'lonicera-henryi', 'model.json')).params;
  assert.ok(said.includes(`is the most its side shoots could stand by the library's high figure (sideShoots.lengthM ${m['sideShoots.lengthM'].value[1]} m`), said);
  assert.ok(said.includes(`By Year 1 the only wood that old is the nursery cane it was planted with (architecture.nurseryCaneM, ${m['architecture.nurseryCaneM'].value} m)`), said);
  assert.equal(c.figures.by_phase.y1.bearing_m.fast, m['architecture.nurseryCaneM'].value, 'bearing wood at Year 1 is the cane, at either pace');
});

test('nothing to ask is never said as unknown, and every open note of the plants, the sun and what it gives says who answers it and what kind it is', needs, async () => {
  const { speak: givesSpeak } = await import('./gives.mjs');
  const shrubbed = (site) => ({ ...climbing(), ...site, plants: [...climbing().plants, { id: 'S', taxon: 'sarcococca-confusa', bed: 'E', climbs: [] }, { id: 'X', taxon: 'no-such-plant', bed: 'E', climbs: ['c1'] }] });
  const sited1 = shrubbed(sited([{ id: 'seat', at: [0, 0], size: [1, 1] }]));
  const unsited = shrubbed({ places: [{ id: 'seat', at: [0, 0], size: [1, 1] }] });
  for (const s of [sited1, unsited]) {
    const f = folderOf(s);
    for (const out of [await plantsSpeak(f), await sunSpeak(f), await givesSpeak(f)]) {
      for (const n of out.notes.filter((x) => ['no', 'costs', 'unknown'].includes(x.says))) {
        assert.ok(n.waits_on, `${out.voice} ${n.check}: an open note says who answers it: ${n.text}`);
        assert.ok(n.short, `${out.voice} ${n.check}: an open note says what kind it is: ${n.text}`);
      }
    }
  }
  const f = folderOf(sited1);
  const sun = await sunSpeak(f);
  const shrub = sun.notes.find((n) => n.check === 'sun.light' && n.about[0] === 'S');
  assert.ok(shrub.figures.bed, 'a plant given nothing to grow on is read at its bed');
  assert.ok(shrub.says !== 'unknown' || /sunnier than its profile accepts/.test(shrub.text), 'unknown only for what its bed says, never for having nothing to grow on');
  assert.match(shrub.text, /given nothing to grow on, so its bed alone is read/);
  const nowhere = (await sunSpeak(folderOf(unsited))).notes.find((n) => n.check === 'sun.light');
  assert.equal(nowhere.waits_on, 'site');
  const carbon = (await givesSpeak(f)).notes.find((n) => n.check === 'gives.carbon' && /Nothing is trained/.test(n.text));
  assert.equal(carbon.measure, true, 'nothing trained: nothing asked, so a measure, not open');
  assert.notEqual(carbon.says, 'unknown');
});

// --- a support no plant climbs (designer trial 1, S2): why, and a way on that arrives where a climber can go up it ----

// a run down from beside a's top, its low end beside the top of lo; a plant given a then dn meets dn at its top end
const downhill = (withBed) => ({
  phases: [{ id: 'y1', year: 1 }, { id: 'y5', year: 5 }],
  beds: [{ id: 'E', at_m: [0, 0, 0], radius_m: 0.3 }, ...(withBed ? [{ id: 'F', at_m: [1.5, 0, 0], radius_m: 0.3 }] : [])],
  cables: [
    { id: 'a', diameter_mm: 4, surface: 'smooth', points_m: steps([0, 0.1, 0.1], [0, 0.1, 2]) },
    { id: 'dn', diameter_mm: 4, surface: 'smooth', points_m: steps([0.1, 0.2, 2], [1.5, 0.2, 1.2]) },
    { id: 'lo', diameter_mm: 4, surface: 'smooth', points_m: steps([1.5, 0.1, 0.2], [1.5, 0.1, 1.0]) },
  ],
  plants: [{ id: 'P', taxon: 'lonicera-periclymenum-graham-thomas', bed: 'E', climbs: ['a', 'dn'] }, { id: 'Q', taxon: 'lonicera-periclymenum-graham-thomas', bed: 'E', climbs: ['a'] }],
});
// the table's moves an offer is made of, made on the structure as the table makes them (bed and plant only)
function made(structure, commands) {
  const s = structuredClone(structure);
  for (const c of commands) {
    const w = c.split(/\s+/);
    if (w[3] === 'bed') {
      const [x, y] = w.find((x) => x.startsWith('--at=')).slice(5).split(',').map(Number);
      s.beds.push({ id: w[5], at_m: [x, y, 0], radius_m: Number(w.find((x) => x.startsWith('--radius=')).slice(9)) });
    } else if (w[3] === 'plant') {
      // a stop as bower/table.py plant keeps one: "-" clears it, a figure sets it, left out it stays while the last support does
      const had = s.plants.find((p) => p.id === w[5]);
      const climbs = w[8].split(',');
      const flag = w.find((x) => x.startsWith('--stop='))?.slice(7);
      const stop = flag === undefined ? (had && Number.isFinite(had.stop_m) && had.climbs.at(-1) === climbs.at(-1) ? had.stop_m : null) : flag === '-' ? null : Number(flag);
      s.plants = s.plants.filter((p) => p.id !== w[5]).concat([{ id: w[5], taxon: w[6], bed: w[7], climbs, ...(stop === null ? {} : { stop_m: stop }) }]);
    } else throw new Error(`not a bed or plant move: ${c}`);
  }
  return s;
}

test('a support no plant climbs is a cost that says why: the plant given it meets it at its top end; the way offered arrives at its low end, from a bed already there, and taken leaves nothing of it bare', async () => {
  const s = downhill(true);
  const out = await plantsSpeak(folderOf(s));
  const dn = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'dn');
  assert.equal(dn.says, 'costs', 'a whole support with no plant on it is shown to the designer, not left a measure');
  assert.equal(dn.waits_on, 'designer');
  assert.equal(dn.short, 'a support its plants climb none of', 'the short words say the same fact as the head: P is given it, its route climbs none of it');
  assert.deepEqual(dn.figures.given_to, ['P']);
  assert.match(dn.text, /^dn is bare: the one plant given it arrives at its top, and a climber goes up\. It is 1\.6 m long, none of it on a plant's route\./, 'the why first, short; the figures after');
  assert.match(dn.text, /Why: P is given it, but its route comes onto it at its top end, 2\.00 m up, and it runs down from there to 1\.20 m/);
  const plant = dn.moves.find((mv) => /^Plant .* in F to climb lo then dn: /.test(mv.words));
  assert.ok(plant, `a new plant from F up lo then dn: ${dn.moves.map((mv) => mv.words).join(' | ')}`);
  assert.match(plant.words, /: [\d.]+( to [\d.]+)? m of dn covered by year \d+ \(the last year drawn\), slow to fast pace\./, 'the figure it gives dn by the year, slow to fast');
  assert.ok(dn.figures.work.tries >= 1 && dn.figures.work.searches >= 1, 'the ways are counted');
  const after = await plantsSpeak(folderOf(made(s, plant.commands ?? [plant.command])));
  assert.ok(!after.notes.some((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'dn'), 'taken, the offer leaves none of dn bare');
});

test('every new plant or bed offered in one answer has an id no other offer of it and nothing in the design uses, the same in its commands, words and figures', async () => {
  const madeIds = (out, design) => out.notes.flatMap((n) => (n.moves ?? []).map((mv) => ({ mv, ids: [...new Set([mv.command, ...(mv.commands ?? [])].filter((c) => typeof c === 'string').map((c) => c.match(/bower\.table (?:plant|bed) \S+ (\S+)/)?.[1]).filter((id) => id && !design.has(id)))] }))).filter((x) => x.ids.length);
  const s = downhill(true);
  const out = await plantsSpeak(folderOf(s));
  const design = new Set([...(s.plants ?? []), ...(s.beds ?? []), ...(s.cables ?? [])].map((x) => x.id));
  const offered = madeIds(out, design);
  assert.ok(offered.length >= 2, `more than one new plant offered: ${offered.map((x) => x.mv.words).join(' | ')}`);
  const all = offered.flatMap((x) => x.ids);
  assert.equal(new Set(all).size, all.length, `all new ids differ: ${all.join(' ')}`);
  for (const { mv, ids } of offered) {
    if (mv.onto?.plant) assert.ok(ids.includes(mv.onto.plant), 'the figure names the plant its command makes');
    for (const id of ids) if (/^Plant /.test(mv.words)) assert.ok(!all.filter((x) => x !== id).some((x) => new RegExp(`\\b${x}\\b`).test(mv.words)), 'its words name no other offer\'s id');
  }
  // the renaming alone: two moves that both make n1 and bed1 beside a design that has n1, in the order they stand
  const notes = [{ moves: [{ command: 'python -m bower.table bed f bed1 --at=1,1', commands: ['python -m bower.table bed f bed1 --at=1,1', 'python -m bower.table plant f n1 k bed1 a'], words: 'Plant n1 in bed1', onto: { plant: 'n1' } }] }, { moves: [{ command: 'python -m bower.table bed f bed1 --at=0,0', commands: ['python -m bower.table bed f bed1 --at=0,0', 'python -m bower.table plant f n1 k bed1 a.n1'], words: 'Make bed1 and plant n1; n10 stays', onto: { plant: 'n1' } }] }];
  renameNewIds(notes, new Set(['n2', 'a.n1', 'B']));
  assert.equal(notes[0].moves[0].commands[1], 'python -m bower.table plant f n1 k bed1 a', 'the first offer keeps what it was given');
  assert.deepEqual(notes[1].moves[0].commands, ['python -m bower.table bed f bed2 --at=0,0', 'python -m bower.table plant f n3 k bed2 a.n1'], 'the second takes the next free, a.n1 and n10 left alone');
  assert.equal(notes[1].moves[0].words, 'Make bed2 and plant n3; n10 stays');
  assert.equal(notes[1].moves[0].onto.plant, 'n3');
});

test('where no bed is near, a new bed at the foot of the support is offered with a plant, as one change of two moves; taken, it covers it', async () => {
  const s = downhill(false);
  const out = await plantsSpeak(folderOf(s));
  const dn = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'dn');
  assert.match(dn.text, /no route from any bed reaches it climbing up/, 'why: no way from the beds already there');
  const two = dn.moves.find((mv) => Array.isArray(mv.commands));
  assert.ok(two, `a bed and a plant: ${dn.moves.map((mv) => mv.words).join(' | ')}`);
  assert.equal(two.commands.length, 2);
  assert.match(two.commands[0], /^python -m bower\.table bed .* bed1 --at=[-\d.]+,[-\d.]+ --radius=0\.3$/);
  assert.match(two.commands[1], /^python -m bower\.table plant .* bed1 lo,dn$/);
  assert.equal(two.command, two.commands[0]);
  assert.match(two.words, /^Make a bed, bed1, at .* and plant an? .* in it to climb lo then dn: /);
  // a new bed is never for a kind put in new each year, even where one is already planted on the frame
  const yearly = yearlyKinds();
  assert.ok(!yearly.some((k) => two.commands[1].includes(` ${k} `)), two.commands[1]);
  const withAnnual = { ...s, plants: [...s.plants, { id: 'Y', taxon: yearly[0], bed: s.beds[0].id, climbs: [] }] };
  const dnY = (await plantsSpeak(folderOf(withAnnual))).notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'dn');
  for (const mv of dnY.moves.filter((x) => Array.isArray(x.commands))) assert.ok(!yearly.some((k) => mv.commands.join(' ').includes(` ${k} `)), mv.commands.join(' | '));
  const after = await plantsSpeak(folderOf(made(s, two.commands)));
  assert.ok(!after.notes.some((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'dn'), 'taken, both moves leave none of dn bare');
});

test('a support nothing can get onto says so, and what would have to change', async () => {
  const s = crossing();
  s.cables.push({ id: 'hi', diameter_mm: 4, surface: 'smooth', points_m: [[6, 0, 3], [6, 0, 4]] });
  const hi = (await plantsSpeak(folderOf(s))).notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'hi');
  assert.deepEqual(hi.moves, []);
  assert.match(hi.text, /Nothing is offered/);
  assert.match(hi.text, /its low end is 3\.00 m up/);
  assert.match(hi.text, /What would change that: a support from a bed up to within [\d.]+ m of its low end \(3\.00 m up\)/);
});

// --- a chain of supports that do not touch, as the simulator joins them -------------------------------------------

const chained = (taxon, apart) => ({
  phases: [{ id: 'y5', name: 'Year 5', year: 5 }],
  beds: [{ id: 'E', at_m: [0, -0.1, 0] }],
  cables: [{ id: 'a', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0], [0, 0, 2]) }, { id: 'b', diameter_mm: 6, surface: 'smooth', points_m: steps([0, apart, 2], [0, apart, 4]) }],
  plants: [{ id: 'p1', taxon, bed: 'E', climbs: ['a', 'b'] }],
});

test('two cables 0.09 m apart in a chain: tied across within a shoot\'s reach, with what a grown run does with the gap until the simulator ties across', async () => {
  const reach = json(join(LIBRARY, 'species', 'clematis-armandi', 'model.json')).params['mechanics.searcherReachM'];
  assert.ok(typeof reach.value === 'number' && reach.value > 0.09, 'the figure this test is made for');
  const out = await plantsSpeak(folderOf(chained('clematis-armandi', 0.09)));
  const c = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'p1' && n.measure);
  assert.deepEqual(c.figures.not_led_onto, [{ after: 'a', onto: 'b', gap_m: 0.09, joins_within_m: 0.026, crossed: true }]);
  assert.ok(c.text.includes(`p1 is tied across 0.09 m from a onto b (a shoot of Clematis armandi reaches ${reach.value.toFixed(2)} m, the library's figure, a provisional assumption, so a guess).`), c.text);
  assert.match(c.text, /The simulator joins supports only where they touch \(26 mm for these two\) and a passes 90 mm from b: until it ties across such a gap, a grown run leads p1 no further than a, and grown\.cover leaves p1 out of b\./);
  assert.ok(!out.notes.some((n) => n.figures?.gap), 'no gap note: it is crossed');
  // touching: nothing is said
  const near = await plantsSpeak(folderOf(chained('clematis-armandi', 0.02)));
  assert.ok(!near.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'p1' && n.measure).figures.not_led_onto);
});

test('ahead of a growth run, each handover the simulator does not join is its own open note, waiting on the library, never a no; with the span\'s end put on the cable, tried to meet', async () => {
  const s = chained('clematis-armandi', 0.09);
  s.cables[1] = { ...s.cables[1], kind: 'span', ends: [{ line: 'L1', at_m: 2 }, { line: 'L2', at_m: 2 }], points_m: steps([0, 0.09, 2], [0, 0.09, 4]) };
  const out = await plantsSpeak(folderOf(s), null, { shown: 'w' });
  const h = out.notes.filter((n) => n.check === 'plants.cover' && n.short === HANDOVER_SHORT);
  assert.equal(h.length, 1, 'one note for the one handover');
  const [n] = h;
  assert.equal(n.says, 'unknown');
  assert.equal(n.waits_on, 'library');
  assert.deepEqual(n.about, ['p1', 'a', 'b']);
  assert.match(n.text, /^A growth run will not show p1 on b: the simulator joins two supports only where they touch \(26 mm for these two\) and a and b come no nearer than 90 mm; a gardener ties a stem across such a gap \(a shoot of Clematis armandi reaches that far, by the library's figure\), so what that run gives p1 on b will not be a reading of the design\./);
  assert.equal(n.figures.joins_within_m, 0.026, 'the simulator\'s figure, read from where the pipeline holds it');
  // the move: b's end nearest a put on a, where a comes nearest it, measured along a from its start; tried, it meets
  assert.equal(n.figures.meet.meets, true);
  assert.equal(n.figures.meet.span, 'b');
  assert.equal(n.figures.meet.end, 'from');
  assert.equal(n.figures.meet.at_m, 2);
  assert.equal(n.figures.meet.moved_m, 0.09);
  assert.equal(n.figures.meet.would_command, 'python -m bower.table restring w b --from=a@2');
  assert.match(n.text, /To make them meet: start b on a itself, 2 m along a from its start \(its end moves 90 mm\), so one continuous line carries the stem/);
  // an along cable and a span that touch: no note
  const t = chained('clematis-armandi', 0.02);
  t.cables[1] = { ...t.cables[1], kind: 'span', ends: [{ line: 'L1', at_m: 2 }, { line: 'L2', at_m: 2 }] };
  assert.ok(!(await plantsSpeak(folderOf(t))).notes.some((x) => x.short === 'a handover a growth run will not show'));
});

test('a gap wider than a shoot of its kind reaches is a no on plants.reach, with the route ended before it; no figure for the kind is unknown, waiting on the library', async () => {
  const reach = json(join(LIBRARY, 'species', 'clematis-armandi', 'model.json')).params['mechanics.searcherReachM'].value;
  const wide = (await plantsSpeak(folderOf(chained('clematis-armandi', reach + 0.3)), null, { shown: 'w' })).notes.find((n) => n.figures?.gap);
  assert.equal(wide.says, 'no');
  assert.equal(wide.check, REACH);
  assert.equal(wide.text, `p1 cannot be led from a onto b: they pass ${(reach + 0.3).toFixed(2)} m apart and a shoot of Clematis armandi reaches ${reach.toFixed(2)} m (the library's figure, a provisional assumption, so a guess).`);
  assert.equal(wide.moves[0].command, 'python -m bower.table plant w p1 clematis-armandi E a');
  // a kind the library holds no free reach for, read from its own record today
  const kind = 'clematis-viticella-etoile-violette';
  assert.ok(!json(join(LIBRARY, 'species', kind, 'model.json')).params['mechanics.searcherReachM']?.value, `${kind} holds no searcherReachM today`);
  const none = (await plantsSpeak(folderOf(chained(kind, 0.09)))).notes.find((n) => n.figures?.gap);
  assert.equal(none.says, 'unknown');
  assert.equal(none.waits_on, 'library');
  assert.match(none.text, /^Whether p1 can be led from a onto b is not known: they pass 0\.09 m apart and the library gives no free reach for Clematis viticella '.toile Violette'; the simulator refuses this planting until it does\.$/);
});

// --- a want of cover the library's pace does not meet: the planting moves that raise its figure, each tried ----------

// a want's figure as bower/wants.py reads it from the plants' cover rows: each route's stretch on the support by the
// year, slow and fast, a stretch two plants share counted once
async function wantFigure(notes, sid, phase) {
  const { coveredOn, unionLength } = await import('./containers.mjs');
  const sp = { slow: [], fast: [] };
  for (const n of notes.filter((x) => x.check === COVER && x.short !== HANDOVER_SHORT && x.measure && x.figures?.route && x.figures?.by_phase?.[phase])) {
    for (const e of ['slow', 'fast']) for (const x of coveredOn(n.figures.route, n.figures.by_phase[phase][`${e}_m`])) if (x.on === sid) sp[e].push(x);
  }
  return { slow: Math.round(unionLength(sp.slow) * 1000) / 1000, fast: Math.round(unionLength(sp.fast) * 1000) / 1000 };
}
// a level cable 8 m long, a bed at each end, one Clematis armandi from the west bed
const levelRun = (least) => ({
  phases: [{ id: 'y2', name: 'Year 2', year: 2 }],
  beds: [{ id: 'E', at_m: [0, -0.1, 0.3], radius_m: 0.3 }, { id: 'F', at_m: [8, -0.1, 0.3], radius_m: 0.3 }],
  cables: [{ id: 'S', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0.3], [8, 0, 0.3], 16) }],
  plants: [{ id: 'P', taxon: 'clematis-armandi', bed: 'E', climbs: ['S'] }],
  ...(least ? { wants: [{ id: 'wS', what: 'cover', of: 'S', by: 'y2', least }] } : {}),
});

test('a want of cover not met by the pace: each offer listed is tried, and taking it gives the figure it says; a move that does not move it is not listed', needs, async () => {
  const alone = await wantFigure((await plantsSpeak(folderOf(levelRun(null)))).notes, 'S', 'y2');
  assert.ok(alone.fast > 0 && alone.fast + 0.5 < 8, `the figure this test is made for: ${JSON.stringify(alone)}`);
  const s = levelRun(Math.round((alone.fast + 0.5) * 100) / 100);
  const out = await plantsSpeak(folderOf(s), null, { shown: 'w' });
  const note = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.figures?.want === 'wS');
  assert.ok(note, 'the want not met has its note on the support');
  assert.deepEqual(note.about, ['S']);
  assert.deepEqual(note.figures.cover_m, alone, 'the figure before is the want\'s own, as wants.py reads it');
  const offers = note.moves.filter((mv) => mv.would?.against === 'wS');
  assert.ok(offers.length > 0, 'a planting from the bed at the other end raises it: the list is not empty');
  assert.ok(offers.length <= 3);
  assert.ok(!note.wants_tried, 'tried and moved: no "nothing moved it"');
  assert.ok(note.figures.tried > 0 && note.figures.tried <= note.figures.cap, 'the trials are counted, within the cap');
  for (const mv of offers) {
    assert.deepEqual(mv.would.cover_m_before, alone);
    assert.ok(mv.would.cover_m_after.fast > alone.fast || mv.would.cover_m_after.slow > alone.slow, `${mv.words}: moves it up`);
    assert.ok(['at both ends', 'at the fast end', 'no, nearer'].includes(mv.would.meets));
    assert.match(mv.words, /: [\d.]+( to [\d.]+)? m of S by year 2 becomes (all [\d.]+ m of S|[\d.]+( to [\d.]+)? m), (meeting wS's [\d.]+ m|still short of wS's)/, 'the figure leads');
    // taken: the change made on the structure, the voice asked again, the want's figure read as wants.py reads it
    const took = await plantsSpeak(folderOf(made(s, mv.commands ?? [mv.command])));
    const after = await wantFigure(took.notes, 'S', 'y2');
    assert.deepEqual(after, mv.would.cover_m_after, `taking "${mv.command}" gives the figure it says`);
    // and the offered plant's own route is one plants.reach does not refuse once planted (an 8 m way is longer than the
    // longest stem of a Clematis armandi, so it comes with its stop, said)
    const pid = mv.command.match(/bower\.table plant \S+ (\S+) /)?.[1];
    assert.notEqual(took.notes.find((n) => n.check === REACH && n.about[0] === pid)?.says, 'no', `taking "${mv.command}": plants.reach does not refuse ${pid}`);
    if (/ --stop=/.test(mv.command) && pid !== 'P') assert.match(mv.words, /measured from its start, so every stem of it gets there/);
  }
  assert.ok(offers.some((mv) => / F S( --stop=[\d.]+)?$/.test(mv.command)), `a plant from F, at the other end: ${offers.map((mv) => mv.command).join(' | ')}`);
  assert.ok(!offers.some((mv) => / n\d+ clematis-armandi E S$/.test(mv.command)), 'a second plant on the same route covers the same stretch: not listed');
  assert.ok(note.figures.tried_by.second >= 1, 'it was tried');
  // another kind is never ranked above a move of the same kind that meets the want
  const same = (mv) => / clematis-armandi /.test(mv.command);
  const firstMeeting = offers.findIndex((mv) => same(mv) && mv.would.meets !== 'no, nearer');
  if (firstMeeting >= 0) assert.ok(offers.slice(0, firstMeeting).every(same));
  assert.ok(note.text.includes(NO_STOCK_WORDS), 'no book says what lengths a nursery sells: no longer plant offered');
});

test('a stop that keeps a plant short of a want is offered off, and taken gives its figure', needs, async () => {
  const s = levelRun(null);
  s.plants[0].stop_m = 1;
  const alone = await wantFigure((await plantsSpeak(folderOf(s))).notes, 'S', 'y2');
  s.wants = [{ id: 'wS', what: 'cover', of: 'S', by: 'y2', least: alone.fast + 0.5 }];
  const note = (await plantsSpeak(folderOf(s), null, { shown: 'w' })).notes.find((n) => n.figures?.want === 'wS');
  // the stop taken off would leave a route of 8.1 m, longer than the library's longest stem of it, which plants.reach
  // refuses: so the stop is moved on to where every stem gets there, and it says so
  const off = note.moves.find((mv) => / P clematis-armandi E S --stop=[\d.]+$/.test(mv.command));
  assert.ok(off, `the stop moved on: ${note.moves.map((mv) => mv.command).join(' | ')}`);
  assert.match(off.words, /^Move P's stop on S further along, to [\d.]+ m, with P's stop at [\d.]+ m along S measured from its start, so every stem of it gets there by the library's shortest \(plants\.reach would refuse the route without it; a growth run does not take stops, and shows the stem going on past it\): /);
  assert.ok(!note.moves.some((mv) => / --stop=-$/.test(mv.command)), 'taking the stop off is not offered: plants.reach would refuse the route');
  const taken = await plantsSpeak(folderOf(made(s, [off.command])));
  assert.deepEqual(await wantFigure(taken.notes, 'S', 'y2'), off.would.cover_m_after);
  assert.notEqual(taken.notes.find((n) => n.check === REACH && n.about[0] === 'P')?.says, 'no', 'taken, plants.reach does not refuse it');
  // every move in the answer that sets a stop says where it is measured from and that a growth run does not take it
  const setting = note.moves.concat(...(await plantsSpeak(folderOf(s), null, { shown: 'w' })).notes.map((n) => n.moves ?? [])).filter((mv) => / --stop=(?!-)\S/.test(mv.command ?? ''));
  assert.ok(setting.length > 0);
  for (const mv of setting) {
    assert.ok(mv.words.includes('a growth run does not take stops, and shows the stem going on past it'), mv.words);
    assert.match(mv.words, /m along \S+,? (measured )?from its start/, mv.words);
  }
});

test('where no planting move raises a want of cover, it says what was tried, offers nothing and leaves the year or the figure to the designer', needs, async () => {
  // year 0: every plant is as long as it came from the nursery; the longest nursery length the library gives is planted
  const canes = libraryCanes();
  const longest = canes.reduce((a, b) => (b.m > a.m ? b : a));
  const s = { phases: [{ id: 'y0', year: 0 }], beds: [{ id: 'E', at_m: [0, -0.05, 0] }], cables: [{ id: 'S', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0], [0, 0, 4]) }], plants: [{ id: 'P', taxon: longest.id, bed: 'E', climbs: ['S'] }] };
  const alone = await wantFigure((await plantsSpeak(folderOf(s))).notes, 'S', 'y0');
  assert.ok(alone.fast < 3, `the figure this test is made for: ${JSON.stringify(alone)}`);
  s.wants = [{ id: 'wS', what: 'cover', of: 'S', by: 'y0', least: 3 }];
  const note = (await plantsSpeak(folderOf(s))).notes.find((n) => n.figures?.want === 'wS');
  assert.deepEqual(note.moves.filter((mv) => mv.would), [], 'nothing moves it: nothing offered');
  assert.ok(note.wants_tried?.wS, 'the wants\' check is told it was tried');
  assert.equal(note.wants_tried.wS.tried, note.figures.tried);
  assert.match(note.wants_tried.wS.words, /by the library's figures no planting move reaches 3\.00 m by year 0, so whether the year or the figure gives is the designer's to say\.$/);
  assert.ok(!note.moves.some((mv) => / want /.test(mv.command ?? '')), 'nothing ever offers changing a want');
});

test('a want of few months with nothing in flower: kinds that flower in the bare months, each planted on a copy where it can climb, never in place of a plant; taken, the calendar gives the figure', needs, async () => {
  const { speak: givesSpeak } = await import('./gives.mjs');
  const bareOf = async (s) => (await givesSpeak(folderOf(s))).notes.find((n) => n.check === 'gives.calendar').figures.months_nothing_in_flower;
  const s = levelRun(null);
  s.cables.push({ id: 'U', diameter_mm: 6, surface: 'smooth', points_m: steps([8, 0.05, 0.3], [8, 0.05, 3]) });
  const bare = await bareOf(s);
  assert.ok(bare.length >= 2, `the figure this test is made for: ${bare}`);
  s.wants = [{ id: 'wF', what: 'flowerless-months', of: 'structure', most: bare.length - 2 }];
  const out = await plantsSpeak(folderOf(s), null, { shown: 'w' });
  const note = out.notes.find((n) => n.check === 'plants.flower' && n.figures?.want === 'wF');
  assert.ok(note, 'the want not held has its note');
  assert.deepEqual(note.figures.months_nothing_in_flower, bare, 'the figure before is the calendar\'s');
  const offers = note.moves.filter((mv) => mv.would?.against === 'wF');
  assert.ok(offers.length > 0 || note.wants_tried?.wF, 'offers, or what was tried');
  for (const mv of offers) {
    assert.equal(mv.would.unit, 'months');
    assert.equal(mv.would.before, bare.length);
    assert.ok(mv.would.after < bare.length, `${mv.words}: brings it down`);
    assert.match(mv.command, / n\d+ [a-z-]+ [EF] [A-Za-z.,0-9]+$/, 'a new plant: never one the design has, planted again');
    assert.match(mv.words, new RegExp(`: in flower (from|in) [A-Z][a-z]+.*; ${bare.length} months with nothing in flower becomes ${mv.would.after}, (within|still more than) the ${bare.length - 2} asked\\.`));
    assert.equal((await bareOf(made(s, [mv.command]))).length, mv.would.after, `taking "${mv.command}" gives the figure it says`);
  }
  for (let i = 1; i < offers.length; i++) assert.ok(offers[i].would.after >= offers[i - 1].would.after, 'best first');
});

// each kind's nursery length, as the library gives it
function libraryCanes() {
  const out = [];
  for (const id of readdirSync(join(LIBRARY, 'species'))) {
    try {
      const v = json(join(LIBRARY, 'species', id, 'model.json')).params['architecture.nurseryCaneM']?.value;
      if (typeof v === 'number') out.push({ id, m: v });
    } catch { /* a kind with no growth model */ }
  }
  assert.ok(out.length > 0, 'the library gives nursery lengths');
  return out;
}

test('an offer of a kind the design does not have carries its hardiness rating from the record, with one short clause; the taxa line too', async () => {
  const { hardinessOf, hardinessWords } = await import('./taxa.mjs');
  // a bare cable beside a bed, a Clematis armandi on another: the kinds offered for the bare one are new to the design
  const s = {
    phases: [{ id: 'y1', year: 1 }, { id: 'y5', year: 5 }],
    beds: [{ id: 'E', at_m: [0, -0.05, 0], radius_m: 0.3 }, { id: 'F', at_m: [6, -0.05, 0], radius_m: 0.3 }],
    cables: [{ id: 'T', diameter_mm: 6, surface: 'smooth', points_m: steps([6, 0, 0.1], [6, 0, 2]) }, { id: 'S', diameter_mm: 14, surface: 'smooth', points_m: steps([0, 0, 0.1], [0, 0, 2]) }],
    plants: [{ id: 'P', taxon: 'clematis-armandi', bed: 'F', climbs: ['T'] }],
  };
  const moves = (await plantsSpeak(folderOf(s), null, { shown: 'w' })).notes.flatMap((n) => n.moves ?? []);
  const fresh = moves.filter((mv) => / plant w n\d+ /.test(mv.command ?? '') && !/ clematis-armandi /.test(mv.command));
  assert.ok(fresh.length > 0, 'kinds new to the design are offered');
  for (const mv of fresh) {
    const id = mv.command.split(' ')[6];
    const profile = json(join(LIBRARY, 'species', id, 'taxon.json'));
    assert.deepEqual(mv.hardiness, hardinessOf(profile) ?? { value: null, status: null, source: null }, mv.command);
    assert.ok(mv.words.includes(hardinessWords(profile)), mv.words);
    assert.ok(!/°|degC|frost/.test(mv.words.slice(mv.words.lastIndexOf('hardiness'))), 'no temperature is made up');
  }
  for (const t of heldTaxa()) {
    const [line] = taxaLines(t.id).filter((l) => l.startsWith(`${t.id} `));
    assert.ok(line.includes(hardinessOf(t.profile) ? `hardiness ${t.profile.hardiness.value}` : 'no hardiness rating'), line);
  }
});

test('a note that says the library lacks a figure names it in its missing field, and no note talks of the library\'s session', needs, async () => {
  const { speak: givesSpeak } = await import('./gives.mjs');
  const LACKS = /\b(the (plant )?library|it) (holds|gives|has) no\b|\blibrary holds nothing\b|\bnot held either\b|\blibrary lacks\b/i;
  const s = climbing();
  s.plants.push({ id: 'V', taxon: 'clematis-viticella-etoile-violette', bed: 'E', climbs: ['c1'] });
  const notes = [];
  for (const speak of [plantsSpeak, sunSpeak, givesSpeak]) notes.push(...(await speak(folderOf(s))).notes);
  const lacking = notes.filter((n) => n.says !== 'fine' && LACKS.test(n.text));
  assert.ok(lacking.length > 0, 'notes that say the library lacks a figure');
  for (const n of lacking) {
    assert.ok(Array.isArray(n.missing) && n.missing.length > 0 && n.missing.every((x) => typeof x === 'string' && x), `${n.check}: ${n.text}`);
    assert.equal(n.waits_on, 'library', `${n.check}: ${n.text}`);
  }
  assert.ok(lacking.some((n) => n.check === 'gives.shade' && n.missing.includes('organs.leafAreaIndex')), 'the leaf area index by its name');
  for (const n of notes) assert.ok(!/session/i.test(`${n.text} ${JSON.stringify(n.more ?? [])}`), n.text);
});

test('a kind offered in place of another, rated less hardy by the order of the library\'s own ratings, says so as a fact about two ratings', async () => {
  const { hardinessOf } = await import('./taxa.mjs');
  const order = (await openLibrary()).hardinessOrder;
  assert.ok(order.length > 0, 'the library\'s ratings, in its own order');
  const [was, now] = ['lonicera-henryi', 'trachelospermum-jasminoides'].map((id) => hardinessOf(json(join(LIBRARY, 'species', id, 'taxon.json'))));
  assert.ok(was && now && order.indexOf(now.value) < order.indexOf(was.value), 'the ratings this test is made for');
  // a route longer than every Lonicera henryi stem: the kinds that climb the same way and would reach are offered in its place
  const s = { phases: [{ id: 'y5', year: 5 }], beds: [{ id: 'E', at_m: [0, -0.05, 0] }], cables: [{ id: 'S', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0.1], [0, 0, 9.6], 19) }], plants: [{ id: 'P', taxon: 'lonicera-henryi', bed: 'E', climbs: ['S'] }] };
  const moves = (await plantsSpeak(folderOf(s), null, { shown: 'w' })).notes.flatMap((n) => n.moves ?? []);
  const swap = moves.find((mv) => (mv.command ?? '').startsWith('python -m bower.table plant w P trachelospermum-jasminoides '));
  assert.ok(swap, moves.map((mv) => mv.command).join(' | '));
  assert.deepEqual(swap.hardiness, now);
  assert.ok(swap.words.endsWith(`Trachelospermum jasminoides: hardiness ${now.value} (RHS rating, from the library's record); this site's winter is not stated; rated ${now.value}, where the Lonicera henryi it replaces is rated ${was.value}.`), swap.words);
});

test('on a bare support no kind that stands gets onto by the year drawn, a kind put in new each year is offered, last, its words leading with what it gives', async () => {
  // T from the bed up to 1.5 m, then S above it; year 0 only: a nursery plant of any kind that stands is not on S that
  // day, while one summer of a kind put in new each year gets onto it
  const s = {
    phases: [{ id: 'y0', year: 0 }],
    beds: [{ id: 'E', at_m: [0, -0.05, 0], radius_m: 0.3 }],
    // S short enough that a way up T and S is within the longest stem of the kind put in new each year (thunbergia,
    // 2.5 m): a longer way is one plants.reach would refuse, and is not offered
    cables: [{ id: 'T', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0.1], [0, 0, 1.5]) }, { id: 'S', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0.01, 1.5], [0, 0.01, 2.3]) }],
    plants: [{ id: 'P', taxon: 'clematis-armandi', bed: 'E', climbs: ['T'] }],
  };
  const note = (await plantsSpeak(folderOf(s), null, { shown: 'w' })).notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'S' && n.figures?.cable === 'S');
  const plantings = note.moves.filter((mv) => / plant w n\d+ /.test(mv.command ?? ''));
  assert.ok(plantings.length > 0, 'something is offered');
  const yearly = new Set(yearlyKinds());
  const isYearly = (mv) => yearly.has(mv.command.split(' ')[6]);
  const first = plantings.findIndex(isYearly);
  assert.ok(first >= 0, plantings.map((mv) => mv.command).join(' | '));
  assert.ok(plantings.slice(first).every(isYearly), 'after every kind that stands');
  for (const mv of plantings.filter(isYearly)) {
    assert.match(mv.words, /^Summer cover each year, none in winter: up to [\d.]+( to [\d.]+)? m of S each summer, gone by winter, put in new every year \(replanted every May: an annual in the UK by the library's record/);
    assert.equal(mv.onto.replanted, true);
    assert.deepEqual(mv.onto.cover_m_after, mv.onto.cover_m_before, 'nothing that stands at the year\'s end');
  }
});

// --- a kind the library says is put in new each year (ukCultivation annual_replant) -------------------------------

const REPLANT_WORDS = "an annual in the UK by the library's record";
const yearlyKinds = () => heldTaxa().filter((t) => replantedOf(t.profile).replanted).map((t) => t.id);

test('a kind put in new each year adds nothing at a year\'s end, its one season said beside the rows: year 5 the same as year 1, never seasons added up', async () => {
  const kinds = yearlyKinds();
  assert.ok(kinds.length > 0, 'the library holds a kind it replants each year');
  assert.ok(kinds.includes('thunbergia-alata'), 'the one this test is read against');
  const lib = await openLibrary();
  const t = lib.taxon('thunbergia-alata');
  assert.equal(lengthAfter(t.model, 5), lengthAfter(t.model, 1), 'one season in any year');
  assert.equal(lengthAfter(t.model, 1), t.model.params['architecture.nurseryCaneM'].value + t.model.params['extension.leaderMPerSeason'].value * t.model.params['extension.establishmentFactorByYear'].value[0]);
  const s = { phases: [{ id: 'y1', year: 1 }, { id: 'y5', year: 5 }], beds: [{ id: 'E', at_m: [0, -0.05, 0] }], cables: [{ id: 'S', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0], [0, 0, 6]) }], plants: [{ id: 'Q', taxon: 'thunbergia-alata', bed: 'E', climbs: ['S'] }] };
  const out = await plantsSpeak(folderOf(s));
  const c = out.notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'Q' && n.measure);
  assert.deepEqual(c.figures.by_phase.y5, c.figures.by_phase.y1);
  assert.deepEqual(c.figures.by_phase.y5, { slow_m: 0, fast_m: 0 }, 'what stands at the year\'s end, as a grown run measures it');
  assert.ok(c.figures.by_year.length > 0 && c.figures.by_year.every((r) => r.slow_m === 0 && r.fast_m === 0));
  assert.equal(c.figures.summer.fast_m, Math.round(Math.min(6, lengthAfter(t.model, 1)) * 1000) / 1000);
  assert.ok(c.text.includes(REPLANT_WORDS) && c.text.includes('replanted every May'), c.text);
  assert.match(c.text, /In summer each year it adds up to [\d.]+ m along its route, gone by winter/);
  const r = out.notes.find((n) => n.check === REACH && n.about[0] === 'Q');
  assert.ok(r.text.includes(REPLANT_WORDS), r.text);
});

test('gives: a kind put in new each year is in leaf only from the simulator\'s planting day to its leaf fall (said as a guess), whatever its habit; leaf by year counts what stands and says its summer beside, never added in', async () => {
  const { speak: givesSpeak } = await import('./gives.mjs');
  const lib = await openLibrary();
  assert.match(lib.annualPlantingDay ?? '', /^\d\d-\d\d$/, "the simulator's planting day for an annual, read from sim/planting.ts");
  const [mm, dd] = lib.annualPlantingDay.split('-').map(Number);
  const MONTH = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const t = lib.taxon('thunbergia-alata');
  assert.equal(t.profile.leafHabit.value, 'evergreen', 'the record gives its habit where it stands, which a UK winter never shows: what this test is about');
  const fall = t.model.params['phenology.leafFallDoy'].value;
  const base = { phases: [{ id: 'y1', year: 1 }, { id: 'y5', year: 5 }], beds: [{ id: 'E', at_m: [0, -0.05, 0] }, { id: 'F', at_m: [0.3, -0.05, 0] }], cables: [{ id: 'S', diameter_mm: 6, surface: 'smooth', points_m: steps([0, 0, 0], [0, 0, 6]) }] };
  const Q = { id: 'Q', taxon: 'thunbergia-alata', bed: 'E', climbs: ['S'] };
  const P = { id: 'P', taxon: 'lonicera-henryi', bed: 'F', climbs: ['S'] };
  const alone = await givesSpeak(folderOf({ ...base, plants: [Q] }), { library: lib });
  const cal = alone.notes.find((n) => n.check === 'gives.calendar');
  const leafRow = cal.rows[1].split(/\s+/).slice(1);
  // in leaf from planting to leaf fall; nothing of it in the months it is not there
  const MONTH_START = [1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335];
  const MONTH_END = [31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 365];
  const planted = MONTH_START[mm - 1] + dd - 1;
  leafRow.forEach((c, i) => {
    const want = planted <= MONTH_START[i] && fall[0] >= MONTH_END[i] ? 'L' : planted <= MONTH_END[i] && fall.at(-1) >= MONTH_START[i] ? 'l' : '.';
    assert.equal(c, want, `${MONTH[i]}: ${leafRow.join(' ')}`);
  });
  assert.equal(leafRow[0], '.', 'no leaf in January: it is not there');
  assert.ok(cal.text.includes(`planting on ${dd} ${MONTH[mm - 1]}`) && /provisional guess/.test(cal.text), cal.text);
  assert.doesNotMatch(cal.text, /In leaf all year/);
  // leaf by year: the same figures with it as without it, its summer said beside
  const without = await givesSpeak(folderOf({ ...base, plants: [P] }), { library: lib });
  const both = await givesSpeak(folderOf({ ...base, plants: [Q, P] }), { library: lib });
  const leaf = (out) => out.notes.find((n) => n.check === 'gives.leaf');
  assert.deepEqual(leaf(both).figures.by_phase, leaf(without).figures.by_phase, 'what stands at each year\'s end: the annual adds nothing in');
  const summer = (await plantsSpeak(folderOf({ ...base, plants: [Q, P] }), lib)).notes.find((n) => n.check === COVER && n.short !== HANDOVER_SHORT && n.about[0] === 'Q' && n.figures?.summer).figures.summer;
  assert.deepEqual(leaf(both).figures.summer.Q, summer);
  assert.match(leaf(both).text, /Not in these figures, which are what stands at each year's end: each summer Q \(a black-eyed susan vine \(Thunbergia alata\), put in new every May\) adds up to [\d.]+( to [\d.]+)? m of cover on its route by the season's end, none in winter\./);
  assert.doesNotMatch(leaf(without).text, /each summer/);
});

test('a kind put in new each year is never offered in place of a plant, nor under a want of cover; where it stands in the design the want says its summer beside the figure', needs, async () => {
  const kinds = yearlyKinds();
  assert.ok(kinds.length > 0);
  const names = (mv) => kinds.some((k) => (mv.command ?? '').includes(` ${k} `) || (mv.commands ?? []).some((c) => c.includes(` ${k} `)));
  const alone = await wantFigure((await plantsSpeak(folderOf(levelRun(null)))).notes, 'S', 'y2');
  const s = levelRun(Math.round((alone.fast + 0.5) * 100) / 100);
  const note = (await plantsSpeak(folderOf(s), null, { shown: 'w' })).notes.find((n) => n.figures?.want === 'wS');
  assert.ok(note.figures.tried_by.swap > 0, 'other kinds were tried in place of the Clematis');
  assert.ok(note.moves.length > 0);
  assert.ok(!note.moves.some(names), note.moves.map((mv) => mv.command).join(' | '));
  // one in the design, on the same cable: counted nowhere in the want's figure, said beside it
  const s2 = { ...s, plants: [...s.plants, { id: 'Q', taxon: 'thunbergia-alata', bed: 'F', climbs: ['S'] }] };
  const out2 = await plantsSpeak(folderOf(s2), null, { shown: 'w' });
  assert.deepEqual(await wantFigure(out2.notes, 'S', 'y2'), alone, 'it adds nothing to what stands at the year\'s end');
  const n2 = out2.notes.find((n) => n.figures?.want === 'wS');
  assert.match(n2.text, /in summer each year Q \(a black-eyed susan vine \(Thunbergia alata\), replanted every May: an annual in the UK by the library's record \(ukCultivation annual_replant\)\) adds up to [\d.]+ m of S, gone by winter: not counted in the figure/i);
  assert.ok(!n2.moves.some(names));
  // every offer anywhere that names such a kind says it is put in new each year
  const flowers = levelRun(null);
  flowers.wants = [{ id: 'fm', what: 'flowerless-months', most: 0 }];
  const all = [...out2.notes, ...(await plantsSpeak(folderOf(flowers), null, { shown: 'w' })).notes].flatMap((n) => n.moves ?? []);
  assert.ok(all.length > 0);
  for (const mv of all.filter(names)) assert.ok(mv.words.includes(REPLANT_WORDS), mv.words);
});

// --- under a want of canopy: moves that raise it, each made by the table's own commands and measured -----------------
// A folder the table makes itself (bower-blender's own moves), so every offered command can be taken as printed.
const BOWER = resolve(here, '../../bower-blender');
const tableBuild = (folder, moves) => spawnSync('python', ['-c', `
import sys, shutil
from pathlib import Path
sys.path.insert(0, ${JSON.stringify(BOWER)})
from bower import structure, table as T
from bower.centreline import Anchor, BezierPath
from bower.member import Member
from bower.structure import Structure
def straight(i, a, b, depth):
    t = tuple((y - x) / 3 for x, y in zip(a, b))
    A = Anchor(a, tuple(p - q for p, q in zip(a, t)), tuple(p + q for p, q in zip(a, t)), depth)
    B = Anchor(b, tuple(p - q for p, q in zip(b, t)), tuple(p + q for p, q in zip(b, t)), depth)
    return Member(i, "primary", 0.1, 0.1, BezierPath((A, B)), family="rib")
f = Path(sys.argv[1])
if sys.argv[2] == "new":
    structure.write(Structure(f.name, [straight("P", (0.3, -0.8, 0.0), (0.3, -0.8, 2.5), (0, 1, 0)), straight("A", (0.0, -0.8, 2.5), (2.0, -0.8, 2.5), (0, 0, 1)), straight("B", (0.0, 0.8, 2.5), (2.0, 0.8, 2.5), (0, 0, 1))]), f)
else:  # a copy, its structure named as its folder is
    import json
    shutil.copytree(sys.argv[2], f)
    s = json.loads((f / "structure.json").read_text())
    s["name"] = f.name
    (f / "structure.json").write_text(json.dumps(s))
for c in sys.argv[3:]:
    T._move(T._command_args(f, c, offered=True))  # raises, in words, where the table would refuse it
`, folder, ...moves], { encoding: 'utf8' });

test('a want of canopy the pace does not meet: a new span over the place touching the wire a plant climbs, with the plant led on, as the table\'s own commands; taken, it gives the figure it says; a growth run shows it', needs, async (t) => {
  const tmp = mkdtempSync(join(tmpdir(), 'table-canopy-'));
  const folder = join(tmp, 'canopy-want');
  const made = tableBuild(folder, ['new', ...['string F P --side=depth+ --off=0.05 --from=0.05 --diameter=5 --id=W1', 'site F --latitude=51.5', 'place F seat --at=1,0 --size=1.6x1.0 --headroom=2.1', "phase F y5 5 'after five years'", 'bed F bed1 --at=0.3,-0.62 --radius=0.15', 'plant F p1 clematis-armandi bed1 W1', 'want F leafy canopy seat --by=y5 --least=60%'].map((c) => `python -m bower.table ${c}`)]);
  if (made.error || (made.status !== 0 && /No module named/.test(made.stderr))) return t.skip('no python with the bower package');
  assert.equal(made.status, 0, made.stderr);
  const out = await plantsSpeak(folder, null, { shown: 'w' });
  const seat = out.notes.find((n) => n.check === 'plants.canopy' && n.about[0] === 'seat');
  const under = seat.moves.filter((mv) => mv.would?.against === 'leafy');
  assert.ok(under.length >= 1 && under.length <= 3, `one to three moves under the want: ${under.length}`);
  for (const mv of under) {
    assert.equal(mv.would.unit, 'share');
    assert.ok(mv.would.after.low > mv.would.before.low && mv.would.after.high >= mv.would.before.high, 'each listed move raises the want\'s own figure');
    assert.match(mv.words, /: timber or leaf over seat by year 5 \d+% becomes \d+%( to \d+%)?, still short of leafy's 60%\./, 'the figure before and after, named');
  }
  for (let i = 1; i < under.length; i++) assert.ok(under[i - 1].would.after.low >= under[i].would.after.low, 'best first');
  const [best] = under;
  assert.match(best.words, /^String a new span, S\d, from \w+ [\d.]+ m along it to \w+ [\d.]+ m along it .*touching W1 [\d.]+ m along it from its start, and lead p1 on from W1 onto it/);
  assert.equal(best.shown_by_growth_run, true);
  assert.match(best.words, /A growth run will show it: every step of p1's way, W1 to S\d among them, is one the simulator joins/);
  assert.equal(best.commands.length, 2, 'the span and the plant led onto it, as one change');
  assert.match(best.commands[0], /^python -m bower\.table span w S\d \w+@[\d.]+ \w+@[\d.]+ --diameter=5$/);
  assert.match(seat.text, /leafy asks timber or leaf over 60% of seat by year 5; by the library's pace it is 0%, short of it even at the fast end\..*The most one of these adds is \d+ to \d+ points: seat has 0% by year 5, leafy wants 60%\..*More than these is needed to reach it/);
  assert.equal(seat.figures.wants.leafy.offers, under.length);
  // taken as printed by the table, the copy gives the figure the move said
  const taken = join(tmp, 'canopy-taken');
  const took = tableBuild(taken, [folder, ...best.commands]);
  assert.equal(took.status, 0, took.stderr);
  const after = (await plantsSpeak(taken)).notes.find((n) => n.check === 'plants.canopy' && n.about[0] === 'seat').figures.by_phase.y5.any_share;
  for (const end of ['low', 'high']) assert.ok(Math.abs(after[end] - best.would.after[end]) <= 0.005, `${end}: taken ${after[end]}, offered ${best.would.after[end]}`);
  // no set reaches 60% here: none is offered, and the note says what the best set gives and why it stopped
  const set = seat.figures.wants.leafy.set;
  assert.equal(set.reaches, false);
  assert.ok(!seat.moves.some((mv) => mv.set), 'a set that does not reach the want is not offered');
  assert.ok(set.tried > 0 && set.tried <= set.cap_tries && set.spans <= set.cap_spans);
  assert.match(seat.text, /Spans added one at a time, each with a plant led onto it, each the best next by this reading and kept at least 0\.2 m apart where they cross seat \(a bound of this tool's own: .*\): the best set of \d+ gives \d+% to \d+% by year 5, short of leafy's 60%/);
  assert.match(seat.text, /\(\d+ tries on a copy, [\d.]+ s\.\)/);
});

test('a want of canopy no one move reaches but a set of spans does: the set offered as one change, its commands in order; taken as printed, it gives the figure it says', needs, async (t) => {
  const tmp = mkdtempSync(join(tmpdir(), 'table-canopy-set-'));
  const folder = join(tmp, 'canopy-set');
  const made = tableBuild(folder, ['new', ...['string F P --side=depth+ --off=0.05 --from=0.05 --diameter=5 --id=W1', 'site F --latitude=51.5', 'place F seat --at=1,0 --size=1.6x1.0 --headroom=2.1', "phase F y5 5 'after five years'", 'bed F bed1 --at=0.3,-0.62 --radius=0.15', 'plant F p1 clematis-armandi bed1 W1', 'want F leafy canopy seat --by=y5 --least=25%'].map((c) => `python -m bower.table ${c}`)]);
  if (made.error || (made.status !== 0 && /No module named/.test(made.stderr))) return t.skip('no python with the bower package');
  assert.equal(made.status, 0, made.stderr);
  const seat = (await plantsSpeak(folder, null, { shown: 'w' })).notes.find((n) => n.check === 'plants.canopy' && n.about[0] === 'seat');
  const under = seat.moves.filter((mv) => mv.would?.against === 'leafy');
  assert.ok(under.filter((mv) => !mv.set).every((mv) => mv.would.after.low < 0.25), 'no one move reaches it');
  const setMove = under.find((mv) => mv.set);
  assert.ok(setMove, 'the set is offered');
  const { set } = setMove;
  assert.equal(set.reaches, true);
  assert.ok(set.spans >= 2 && set.spans <= 8);
  assert.equal(setMove.commands.length, 2 * set.spans, 'a span and its plant, each in turn');
  setMove.commands.forEach((c, i) => assert.match(c, i % 2 ? /^python -m bower\.table plant w n\d+ / : /^python -m bower\.table span w S\d+ /));
  assert.ok(setMove.would.after.low >= 0.25);
  assert.match(setMove.words, new RegExp(`^${set.spans} more spans over seat, [\\d.]+ m of wire in all, kept at least 0\\.2 m apart where they cross seat .*, and ${set.spans} more plants \\(Clematis armandi\\).*: timber or leaf over seat by year 5 0% becomes \\d+% to \\d+%, meeting leafy's 25% at both ends\\.`));
  assert.match(seat.text, /A set reaches it: \d+ spans and \d+ plants, offered as one change \(\d+ tries on a copy, [\d.]+ s\)\./);
  const taken = join(tmp, 'canopy-set-taken');
  const took = tableBuild(taken, [folder, ...setMove.commands]);
  assert.equal(took.status, 0, took.stderr);
  const after = (await plantsSpeak(taken)).notes.find((n) => n.check === 'plants.canopy' && n.about[0] === 'seat').figures.by_phase.y5.any_share;
  for (const end of ['low', 'high']) assert.ok(Math.abs(after[end] - setMove.would.after[end]) <= 0.005, `${end}: taken ${after[end]}, offered ${setMove.would.after[end]}`);
});

// node --test drawings-in-code/table/
//
// The sun's voice, run as the table runs it, on copies of releases/crossed-willows-v1 made in a temporary
// folder (the release itself is only read). Each word is checked against the plant library's own rule
// called directly (light/tolerance.ts), never against a number written here.

import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { after, test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

import { STANDING, state } from './plants.mjs';
import { LIGHT, openLight, ruleOf, speak } from './sun.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const voice = join(here, 'sun.mjs');
const release = resolve(here, '../../releases/crossed-willows-v1');
const horti = resolve(process.env.HORTI_DIR ?? resolve(here, '../../Horti-code-ture'));
const core = join(horti, 'packages', 'core', 'src');
const { readLight, sunClassOf } = await import(pathToFileURL(join(core, 'light/tolerance.ts')).href);
const { LIGHT_MODEL } = await import(pathToFileURL(join(core, 'light/model.ts')).href);
const { SUN_CLASS } = await import(pathToFileURL(join(core, 'vocab.ts')).href);

// Whether the library's packages are installed (npm install in Horti-code-ture): its light model needs zod. Point
// HORTI_DIR at a copy with no node_modules to see how a checkout without them runs.
const installed = await import(pathToFileURL(join(core, 'light/site.ts')).href).then(() => true, () => false);
const NOT_INSTALLED = 'skipped: the plant library is not installed (run npm install in Horti-code-ture)';
const needs = installed ? {} : { skip: NOT_INSTALLED };

const json = (file) => JSON.parse(readFileSync(file, 'utf8'));
const taxon = (id) => json(join(horti, 'species', id, 'taxon.json'));
const LATITUDE = 51.5; // a site for the test: southern England
const made = [];
after(() => {
  for (const folder of made) rmSync(folder, { recursive: true, force: true });
});

/** A working folder: the release's two files, changed by `edit(structure, centrelines)`. */
function folderWith(edit = () => {}) {
  const folder = mkdtempSync(join(tmpdir(), 'sun-voice-'));
  made.push(folder);
  const s = json(join(release, 'structure.json'));
  const t = json(join(release, 'centrelines.json'));
  edit(s, t);
  writeFileSync(join(folder, 'structure.json'), `${JSON.stringify(s, null, 1)}\n`);
  writeFileSync(join(folder, 'centrelines.json'), `${JSON.stringify(t, null, 1)}\n`);
  return folder;
}
const placed = (more = () => {}) => folderWith((s, t) => {
  s.site.latitude_deg = LATITUDE;
  more(s, t);
});

function run(folder) {
  const r = spawnSync(process.execPath, [voice, folder], { encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  const out = r.stdout.trim().split('\n');
  assert.equal(out.length, 1, 'one line on stdout');
  return JSON.parse(out[0]);
}

const noteOf = (out, plant) => {
  const found = out.notes.filter((n) => n.check === LIGHT && n.about.includes(plant));
  assert.equal(found.length, 1, `one note about ${plant}`);
  return found[0];
};

/** The library's own rule (sim/light-report.ts): hours at midsummer, in the RHS's classes, against those the profile accepts. */
function ruled(taxonId, hours) {
  const accepted = readLight(taxon(taxonId)).accepts.map((c) => SUN_CLASS.indexOf(c));
  const at = SUN_CLASS.indexOf(sunClassOf(hours));
  return !accepted.length ? 'unknown' : accepted.includes(at) ? 'fine' : at > Math.max(...accepted) ? 'costs' : 'unknown';
}

/** A rib like R.A, moved half a metre south of it: in the way of the willow trained on R.A's south face. */
const ribSouth = (s, t) => {
  const ra = t.members.find((m) => m.id === 'R.A');
  t.members.push({ ...ra, id: 'R.X', nodes: [], points_m: ra.points_m.map(([x, y, z]) => [x, y - 0.5, z]) });
};

/** Timber close round both willows on four sides and over them, `gap` metres apart: 24 lines or more. */
function cage(t, gap) {
  let n = 0;
  const line = (a, b) => t.members.push({ id: `C.${n++}`, role: 'test', width_m: 0.08, depth_m: 0.22, points_m: [a, b] });
  for (let z = 0.1; z < 4.2; z += gap) {
    line([-1, -0.7, z], [2.5, -0.7, z]);
    line([-1, 0.7, z], [2.5, 0.7, z]);
    line([-1, -0.7, z], [-1, 0.7, z]);
    line([2.5, -0.7, z], [2.5, 0.7, z]);
  }
  for (let x = -1; x < 2.5; x += gap) line([x, -0.7, 4.2], [x, 0.7, 4.2]);
  return n;
}

test('sun.light: with no latitude, one unknown note says nothing says where on earth it stands, and how to say it', () => {
  const folder = folderWith();
  const out = run(folder);
  assert.equal(out.schema, 'bower.voice/1');
  assert.equal(out.voice, 'sun');
  assert.equal(out.of, state(folder));
  assert.equal(out.notes.length, 1);
  const [n] = out.notes;
  assert.equal(n.says, 'unknown');
  assert.match(n.text, /nothing says where on earth it stands/i);
  assert.deepEqual(n.about.sort(), ['PL.A', 'PL.B']);
  assert.ok(n.moves.some((m) => /python -m bower\.table site .* --latitude=<degrees>/.test(m.command)), 'the move that sets it');
  assert.deepEqual(out.paint, {}, 'nothing painted: no latitude is assumed');
  assert.deepEqual(out.checks[0].plants, { fine: 0, costs: 0, no: 0, unknown: 2 });
});

test('sun.light: at a latitude each willow gets the library\'s word for its hours, and every assumption it rests on is cited with its standing', needs, () => {
  const out = run(placed());
  for (const [plant, member] of [['PL.A', 'LM.A'], ['PL.B', 'LM.B']]) {
    const n = noteOf(out, plant);
    assert.ok(n.about.includes(member), 'about what it grows on');
    assert.notEqual(n.says, 'unknown');
    assert.equal(n.says, ruled('salix-alba', n.figures.along.hours), 'the word along its member is the library\'s rule');
    assert.equal(n.figures.along.class, sunClassOf(n.figures.along.hours));
    assert.equal(n.figures.bed.class, sunClassOf(n.figures.bed.hours));
    // what counts as shade, where light is read, and the profile's reading: each cited with the library's standing
    const cited = new Map(n.rests_on.map((f) => [f.id, f]));
    for (const [id, s] of [['light.model.fullSunHours', LIGHT_MODEL.fullSunHours], ['light.model.standOffM', LIGHT_MODEL.standOffM], ['light.model.stationHeightM', LIGHT_MODEL.stationHeightM]]) {
      assert.equal(cited.get(id)?.status, STANDING[s.status], id);
      assert.equal(cited.get(id)?.value, s.value, id);
    }
    assert.equal(cited.get('salix-alba.taxon.site.aspect')?.status, STANDING[readLight(taxon('salix-alba')).status]);
    assert.ok(n.rests_on.some((f) => f.status === 'guess'), 'it rests on a guess, as the table will mark it');
    // what is about this plant is told in its note; what every answer rests on, once, in the check's own entry
    const more = n.more.join(' ');
    assert.match(more, /profile/);
    assert.match(more, new RegExp(`along ${member}`, 'i'));
    assert.doesNotMatch(more, /clear day stands for the year|leaves of other plants/, 'nothing said of every plant is repeated under one');
    const once = out.checks[0].more.join(' ');
    for (const word of [/clear day/, /leaves of other plants/, /RHS/, /off it/, /above it/, /share from the sky/, /latitude 51.5/, /Sampled/]) assert.match(once, word);
    assert.doesNotMatch(`${n.text} ${more} ${once}`, /warm|wind|shelter/i, 'light only');
    // a fine here is the light with nothing in leaf, true of the year of planting alone
    assert.match(n.text, /with nothing in leaf/);
    assert.equal(n.phase, json(join(release, 'structure.json')).phases.find((ph) => ph.year === 0).id);
    // painted along its member, one letter at each place light is read
    assert.ok(out.paint[member], `${member} is painted`);
    assert.match(out.paint[member].says, /^[fcnu]+$/);
    assert.ok(out.paint[member].step_m > 0);
  }
  assert.equal(out.checks[0].plants.fine + out.checks[0].plants.costs + out.checks[0].plants.unknown + out.checks[0].plants.no, 2);
});

test('sun.light: a rib put in the way of one willow takes light from it, and timber close round them both makes it cost', needs, async () => {
  const base = await speak(placed());
  const ribbed = await speak(placed((s, t) => ribSouth(s, t)));
  assert.ok(noteOf(ribbed, 'PL.A').figures.along.hours < noteOf(base, 'PL.A').figures.along.hours, 'fewer hours along LM.A behind the new rib');
  assert.ok(noteOf(ribbed, 'PL.A').figures.along.season_share < noteOf(base, 'PL.A').figures.along.season_share);

  let lines = 0;
  const caged = await speak(placed((s, t) => { lines = cage(t, 0.2); }));
  assert.ok(lines >= 24);
  for (const plant of ['PL.A', 'PL.B']) {
    const n = noteOf(caged, plant);
    assert.equal(n.says, ruled('salix-alba', n.figures.along.hours));
    assert.equal(n.says, 'costs', 'shadier than full sun, which is all a white willow\'s profile accepts');
    assert.ok(n.moves.length, 'it says what would change it');
  }
  assert.match(caged.paint['LM.A'].says, /c/);
});

test('sun.light: turning the north turns the sun, and the answer with it', needs, async () => {
  const base = await speak(placed());
  const turned = await speak(placed((s) => { s.site.north_deg = 180; }));
  assert.notEqual(noteOf(turned, 'PL.A').figures.along.hours, noteOf(base, 'PL.A').figures.along.hours);
  assert.equal(noteOf(turned, 'PL.A').figures.bearing_deg, 180);
  assert.match(turned.checks[0].more.join(' '), /bearing 180/);
  // north_deg is where true north lies, clockwise from +Y (bower/structure.py): true north along +X puts +Y to the west
  const quarter = await speak(placed((s) => { s.site.north_deg = 90; }));
  assert.equal(noteOf(quarter, 'PL.A').figures.bearing_deg, 270);
  assert.ok(noteOf(quarter, 'PL.A').rests_on.some((f) => f.id === 'site.north_deg' && f.value === 90), 'the north it rests on is cited');
});

test('sun.light: a plant whose profile accepts only partial shade, in full sun, is unknown: the library does not act on too much sun', needs, async () => {
  const out = await speak(placed((s) => { s.plants.find((p) => p.id === 'PL.A').taxon = 'hydrangea-anomala-subsp-petiolaris'; }));
  const n = noteOf(out, 'PL.A');
  assert.equal(ruled('hydrangea-anomala-subsp-petiolaris', n.figures.along.hours), 'unknown');
  assert.equal(n.says, 'unknown');
  assert.match(n.text, /sunnier than its profile accepts/);
});

test('sun.light: with no phases, the note is marked with none', needs, async () => {
  const out = await speak(placed((s) => { s.phases = []; }));
  assert.equal(noteOf(out, 'PL.A').phase, undefined);
});

test('sun.light: the copy of the library\'s rule agrees with the library\'s own report (sim/light-report.ts) on made-up cases', needs, async () => {
  // lightReport reads a run only through sim.light and sim.plants: a run is stood in for by one that has each plant's
  // midsummer hours made up, so that the report's own rule is asked, not a copy of it
  const { lightReport } = await import(pathToFileURL(join(core, 'sim/light-report.ts')).href);
  const light = await openLight(horti);
  const taxa = ['salix-alba', 'hydrangea-anomala-subsp-petiolaris', 'hedera-helix', 'sarcococca-confusa', 'wisteria-sinensis'];
  const hoursCases = [0.5, 2.5, 4.5, 8, 15];
  const cases = taxa.flatMap((id) => hoursCases.map((h) => ({ id, h })));
  const site = { name: 'made up', latitudeDeg: LATITUDE, longitudeDeg: 0, bearingDeg: 0, obstructions: [], assumed: false, basis: 'made up' };
  const summer = light.midsummerMonth(LATITUDE);
  const plantsMap = new Map(cases.map((c, i) => [`p${i}`, { id: `p${i}`, taxonId: c.id, stationId: 's', status: 'growing' }]));
  const sim = {
    plants: plantsMap,
    light: {
      site,
      acts: true,
      geometry: { points: [], possibleHours: new Array(12).fill(12), light: () => ({ hours: [], share: [] }) },
      canopy: () => undefined,
      reading: (id) => readLight(taxon(id)),
      of: (plant) => {
        const c = cases[Number(plant.id.slice(1))];
        const hours = new Array(12).fill(0);
        hours[summer] = c.h;
        return { hours, share: new Array(12).fill(1), over: 'route', routeM: 1, seasonShare: 1, seasonGrowth: 1, flowering: 1 };
      },
    },
  };
  const report = lightReport(sim, 1).light.plants;
  for (const [i, c] of cases.entries()) {
    const theirs = report.find((p) => p.plantId === `p${i}`).light;
    assert.equal(ruleOf(light, readLight(taxon(c.id)), c.h), theirs, `${c.id} at ${c.h} h`);
  }
  assert.ok(new Set(report.map((p) => p.light)).size >= 3, 'the cases reach more than one verdict');
});

test('sun.light: on 24 timber lines and more, the work is counted, not timed: one geometry for every plant, each place and bed read once however many plants share it', needs, () => {
  const lines = (folder) => json(join(folder, 'centrelines.json')).members.length;
  const once = placed((s, t) => cage(t, 0.2));
  const out = run(once);
  assert.ok(lines(once) >= 24);
  const s = json(join(once, 'structure.json'));
  const placesAlong = Object.values(out.paint).reduce((n, p) => n + p.says.length, 0); // one letter a place read
  const beds = new Set(s.plants.map((p) => p.bed)).size;
  assert.deepEqual({ g: out.work.plant_geometries, r: out.work.plant_readings }, { g: 1, r: placesAlong + beds });
  // the same supports given to twice the plants: not one more geometry, not one more reading
  const twice = placed((st, t) => { cage(t, 0.2); st.plants = [...st.plants, ...st.plants.map((p) => ({ ...p, id: `${p.id}.2` }))]; });
  const out2 = run(twice);
  assert.deepEqual(out2.work, out.work);
});

test('sun.light: its answer is one the table can gather (bower/voices.py)', (t) => {
  const folder = placed();
  const out = run(folder);
  const py = spawnSync('python', ['-c', 'import json,sys; from bower import voices; print(voices._out_of_shape("sun", json.load(sys.stdin)) or "ok")'], { cwd: resolve(here, '../../bower-blender'), input: JSON.stringify(out), encoding: 'utf8' });
  if (py.error) return t.skip('no python');
  assert.equal(py.stdout.trim(), 'ok', py.stderr);
});

test('sun.light: no number about plants is written in the voice; every numeric literal left is a sampling or unit figure', () => {
  const code = readFileSync(voice, 'utf8')
    .split(/\r?\n/)
    .map((line) => line.replace(/\/\/.*$/, ''))
    .join('\n')
    .replace(/\/\*[\s\S]*?\*\//g, ''); // strings are left in: a figure written into a sentence counts too
  const found = new Set(code.match(/(?<![\w.])\d+(?:\.\d+)?(?:e-?\d+)?(?![\w])/g) ?? []);
  // 0, 1, 2, 3: indices, halves and a point's three axes; 10, 100, 1000: rounding and mm to m; 0.1: how far apart light
  // is read (READ_EVERY_M); 1e-3: the short stretch at each reading; 1e-9: rounding slack; 360: degrees in a turn
  // sun.place: 12 and 18, the afternoon asked about (noon to six by the sun); 1.2, a seated adult's head (SITTING_M, a
  // figure about people, cited as a guess); 255, the full scale of the library's sky map (a byte); 5, "year 5" in a
  // sentence saying the leaves' shade is not known; 180, degrees in half a turn (a block's turn to radians)
  const allowed = new Set(['0', '1', '2', '3', '5', '10', '100', '360', '1000', '0.1', '1e-3', '1e-9', '12', '18', '1.2', '255', '180']);
  const stray = [...found].filter((x) => !allowed.has(x));
  assert.deepEqual(stray, [], `numeric literals in sun.mjs: ${[...found].join(', ')}`);
});

test("sun.light: without the library's packages installed, the voice says so in words, about the structure, and exits clean", () => {
  // a copy of the library's own files with no node_modules beside them: what a checkout looks like before npm install
  const copy = mkdtempSync(join(tmpdir(), 'horti-uninstalled-'));
  made.push(copy);
  mkdirSync(join(copy, 'packages', 'core'), { recursive: true });
  cpSync(join(core), join(copy, 'packages', 'core', 'src'), { recursive: true });
  cpSync(join(horti, 'packages', 'core', 'package.json'), join(copy, 'packages', 'core', 'package.json'));
  cpSync(join(horti, 'package.json'), join(copy, 'package.json'));
  cpSync(join(horti, 'species'), join(copy, 'species'), { recursive: true });
  const r = spawnSync(process.execPath, [voice, placed()], { encoding: 'utf8', env: { ...process.env, HORTI_DIR: copy } });
  assert.equal(r.status, 0, r.stderr);
  const out = JSON.parse(r.stdout);
  const n = out.notes.find((x) => x.check === LIGHT);
  assert.equal(n.says, 'unknown');
  assert.equal(n.text, 'The plant library is not installed (run npm install in Horti-code-ture), so nothing is said about light.');
  assert.match(out.checks[0].book, /not installed/);
});

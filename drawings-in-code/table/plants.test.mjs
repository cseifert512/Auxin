// node --test drawings-in-code/table/
//
// The plants' voice, run as the table runs it, on a copy of the grove with cables and plants added.
// Each answer is checked against the plant library's own rule called directly, never against a
// number written here.

import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFileSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const voice = join(here, 'plants.mjs');
const grove = resolve(here, '../../bower-blender/work/grove');
const horti = resolve(process.env.HORTI_DIR ?? resolve(here, '../../Horti-code-ture'));
const core = join(horti, 'packages', 'core', 'src');
const { assessAttachment } = await import(pathToFileURL(join(core, 'attachment.ts')).href);
const { equivalentDiameterMm } = await import(pathToFileURL(join(core, 'bower/types.ts')).href);
const { STANDING } = await import(pathToFileURL(voice).href);

const OURS = { self: 'fine', needs_tie: 'costs', impossible: 'no', unverified: 'unknown' };
const json = (file) => JSON.parse(readFileSync(file, 'utf8'));
const taxon = (id) => json(join(horti, 'species', id, 'taxon.json'));
const model = (id) => json(join(horti, 'species', id, 'model.json'));
const limitOf = (id) => model(id).params['attachment.maxGraspDiameterMm'];
const lines = new Map(json(join(grove, 'centrelines.json')).members.map((m) => [m.id, m]));
const standing = { status: 'guess', source: 'made for this test' };

/** A cable along a line, its points the line's own between two distances along it. */
function along(line, id, fromM, toM, extra = {}) {
  const pts = lines.get(line).points_m;
  const step = json(join(grove, 'centrelines.json')).sample_spacing_m;
  const points = pts.filter((_, i) => i * step >= fromM - 1e-9 && i * step <= toM + 1e-9);
  return { id, kind: 'along', line, from_m: fromM, to_m: toM, side: 'depth+', off_m: 0.05, diameter_mm: 4.0, surface: 'smooth', standing, points_m: points, length_m: toM - fromM, ...extra };
}

const PLANTS = [
  { id: 'A.p1', taxon: 'wisteria-sinensis', bed: 'A.bed', climbs: ['A.E.1.c1'] }, // a twiner on a thin cable
  { id: 'B.p1', taxon: 'wisteria-sinensis', bed: 'B.bed', climbs: ['B.W.1.c1'] }, // its copy in the other module
  { id: 'A.p2', taxon: 'lonicera-henryi', bed: 'A.bed', climbs: ['A.N.1'] }, // a twiner on bare timber
  { id: 'A.p3', taxon: 'sarcococca-confusa', bed: 'A.bed', climbs: ['A.S.1'] }, // a shrub
  { id: 'A.p4', taxon: 'no-such-plant', bed: 'A.bed', climbs: ['A.W.1'] }, // a taxon the library does not hold
  { id: 'A.p5', taxon: 'hedera-helix', bed: 'A.bed', climbs: ['A.NE', 'A.E.2.c1'] }, // timber and a cable, no finish said
  { id: 'B.p2', taxon: 'thunbergia-alata', bed: 'B.bed', climbs: ['B.N.1'] }, // a published stem length
];

function makeFolder(plants, cables) {
  const folder = mkdtempSync(join(tmpdir(), 'plants-voice-'));
  copyFileSync(join(grove, 'centrelines.json'), join(folder, 'centrelines.json'));
  const s = json(join(grove, 'structure.json'));
  s.cables = cables;
  s.plants = plants;
  writeFileSync(join(folder, 'structure.json'), `${JSON.stringify(s, null, 1)}\n`);
  return folder;
}

function run(folder) {
  const r = spawnSync(process.execPath, [voice, folder], { encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  const out = r.stdout.trim().split('\n');
  assert.equal(out.length, 1, 'one line on stdout');
  return JSON.parse(out[0]);
}

const noteFor = (out, check, plant, support) => {
  const found = out.notes.filter((n) => n.check === check && n.about.includes(plant) && (!support || n.about.includes(support)));
  assert.equal(found.length, 1, `one ${check} note about ${plant} ${support ?? ''}`);
  return found[0];
};

/** The rule, asked directly, for a support as the library describes one. */
const rule = (taxonId, kind, gripMm, surface) => {
  const t = taxon(taxonId);
  const limit = (() => {
    try {
      return limitOf(taxonId);
    } catch {
      return t.attachment.maxGraspDiameterMm;
    }
  })();
  return assessAttachment(t.attachment.mechanism, { id: 'x', kind, gripDiameterMm: gripMm, surface, contact: 'permitted' }, limit);
};
const timberMm = (id) => equivalentDiameterMm({ shape: 'rect', widthMm: lines.get(id).width_m * 1000, depthMm: lines.get(id).depth_m * 1000 });
const cableMm = (d) => equivalentDiameterMm({ shape: 'round', diameterMm: d });

let folder;
let empty;
let out;
before(() => {
  const cables = [along('A.E.1', 'A.E.1.c1', 0.3, 5.2), along('B.W.1', 'B.W.1.c1', 0.3, 5.2), along('A.E.2', 'A.E.2.c1', 0.3, 5.2)];
  delete cables[2].surface; // a cable whose surface is not said
  folder = makeFolder(PLANTS, cables);
  empty = makeFolder([], []);
  out = run(folder);
});
after(() => {
  rmSync(folder, { recursive: true, force: true });
  rmSync(empty, { recursive: true, force: true });
});

test('the answer is one object in the agreed shape, about the folder as it stands', () => {
  const h = createHash('sha256');
  h.update(readFileSync(join(folder, 'structure.json')));
  h.update(readFileSync(join(folder, 'centrelines.json')));
  assert.equal(out.of, h.digest('hex'));
  assert.equal(out.schema, 'bower.voice/1');
  assert.equal(out.voice, 'plants');
  assert.equal(typeof out.took_s, 'number');
  assert.deepEqual(out.checks.map((c) => c.id), ['plants.hold', 'plants.reach']);
  for (const c of out.checks) {
    assert.deepEqual(Object.keys(c.plants).sort(), ['costs', 'fine', 'no', 'unknown']);
    assert.equal(Object.values(c.plants).reduce((a, b) => a + b, 0), PLANTS.length, 'every plant counted once');
  }
  const order = ['no', 'costs', 'unknown', 'fine'];
  for (let i = 1; i < out.notes.length; i++) assert.ok(order.indexOf(out.notes[i - 1].says) <= order.indexOf(out.notes[i].says), 'most pressing first');
  for (const n of out.notes) {
    assert.ok(['fine', 'costs', 'no', 'unknown'].includes(n.says));
    assert.ok(n.text.length > 0 && Array.isArray(n.about) && Array.isArray(n.moves) && Array.isArray(n.rests_on));
    for (const f of n.rests_on) assert.ok(['measured', 'book', 'given', 'guess'].includes(f.status), JSON.stringify(f));
    for (const mv of n.moves) assert.equal(typeof mv.words, 'string');
  }
});

test('a twiner on a thin cable gets the rule\'s answer, and says the guess it rests on', () => {
  const direct = rule('wisteria-sinensis', 'cable', cableMm(4), 'smooth');
  const n = noteFor(out, 'plants.hold', 'A.p1', 'A.E.1.c1');
  assert.equal(n.says, OURS[direct.outcome]);
  const limit = limitOf('wisteria-sinensis');
  const cited = n.rests_on.find((f) => f.id.endsWith('attachment.maxGraspDiameterMm'));
  assert.equal(cited.value, limit.value);
  assert.equal(cited.their_status, limit.status);
  assert.equal(cited.status, STANDING[limit.status]);
  if (cited.status === 'guess') assert.match(n.text, new RegExp(`${limit.value} mm \\([^)]*guess`));
});

test('a twiner on bare timber gets the rule\'s answer for the section\'s equivalent round', () => {
  const direct = rule('lonicera-henryi', 'timber', timberMm('A.N.1'), 'smooth');
  const n = noteFor(out, 'plants.hold', 'A.p2', 'A.N.1');
  assert.equal(n.says, OURS[direct.outcome]);
  assert.equal(n.figures.support_mm, Math.round(timberMm('A.N.1') * 10) / 10);
  if (n.says === 'costs') assert.match(n.text, /tie it in/);
});

test('a shrub gets the rule\'s answer', () => {
  const direct = rule('sarcococca-confusa', 'timber', timberMm('A.S.1'), 'smooth');
  assert.equal(noteFor(out, 'plants.hold', 'A.p3', 'A.S.1').says, OURS[direct.outcome]);
});

test('a taxon the library does not hold is unknown, and says why', () => {
  for (const check of ['plants.hold', 'plants.reach']) {
    const n = noteFor(out, check, 'A.p4');
    assert.equal(n.says, 'unknown');
    assert.match(n.text, /no taxon called "no-such-plant"/);
  }
});

test('where no finish is said the rule is run each way: one answer if they agree, unknown if not', () => {
  for (const [support, kind, grip] of [['A.NE', 'timber', timberMm('A.NE')], ['A.E.2.c1', 'cable', cableMm(4)]]) {
    const each = ['smooth', 'textured'].map((surface) => rule('hedera-helix', kind, grip, surface).outcome);
    const n = noteFor(out, 'plants.hold', 'A.p5', support);
    if (each[0] === each[1]) assert.equal(n.says, OURS[each[0]]);
    else {
      assert.equal(n.says, 'unknown');
      assert.match(n.text, /does not say/);
    }
  }
});

test('copies with the same answer in the same words share one note', () => {
  const n = noteFor(out, 'plants.hold', 'A.p1');
  assert.ok(n.about.includes('B.p1') && n.about.includes('B.W.1.c1'), JSON.stringify(n.about));
});

test('a route longer than a published stem length is no; a length is measured along the points', () => {
  const n = noteFor(out, 'plants.reach', 'B.p2');
  const stem = model('thunbergia-alata').params['architecture.maxStemLengthM'];
  const expected = n.figures.route_m <= stem.value[0] ? 'fine' : n.figures.route_m > stem.value[1] ? 'no' : 'unknown';
  assert.equal(n.says, expected);
  assert.ok(n.figures.route_m >= lines.get('B.N.1').length_m - 1e-6, 'the route runs the whole line');
});

test('each painted thing has one letter for each of its points', () => {
  const structure = json(join(folder, 'structure.json'));
  const points = new Map([...lines].map(([id, l]) => [id, l.points_m.length]));
  for (const c of structure.cables) points.set(c.id, c.points_m.length);
  for (const [id, p] of Object.entries(out.paint)) {
    assert.equal(p.says.length, points.get(id), id);
    assert.match(p.says, /^[fcnu]+$/);
  }
});

test('a structure with no plants gives a valid answer with nothing to say', () => {
  const e = run(empty);
  assert.deepEqual(e.notes, []);
  assert.deepEqual(e.paint, {});
  for (const c of e.checks) assert.deepEqual(c.plants, { fine: 0, costs: 0, no: 0, unknown: 0 });
});

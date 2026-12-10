// node --test drawings-in-code/table/
//
// The plants' voice, run as the table runs it. The climbers' two questions are asked of a copy of a structure with
// cables and plants added by the test: always of releases/crossed-willows-v1, which is in git, and also of the grove
// (bower-blender/work/grove), a working folder that is not in git, where this checkout has one. Without it, the
// grove's tests are skipped and say so; nothing reads it at load time. PLANTS_TEST_GROVE names another grove folder
// (point it at a missing one to see how a fresh clone runs).
// Each answer is checked against the plant library's own rule called directly, never against a number written here.

import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFileSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { after, before, describe, test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const voice = join(here, 'plants.mjs');
const grove = resolve(process.env.PLANTS_TEST_GROVE ?? resolve(here, '../../bower-blender/work/grove'));
const haveGrove = existsSync(join(grove, 'structure.json')) && existsSync(join(grove, 'centrelines.json'));
const release = resolve(here, '../../releases/crossed-willows-v1');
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
const standing = { status: 'guess', source: 'made for this test' };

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
const cableMm = (d) => equivalentDiameterMm({ shape: 'round', diameterMm: d });

/**
 * The climbers' tests, on a copy of `base` with cables and plants the test adds. `at` names what of the base each
 * plays: beds a and b, a line for each cable (c1, c2, c3) and a line for each bare timber (bare1, bare2, bare3, long),
 * and the stretch along a line each cable runs (from, to).
 */
function climbers(name, base, at, skip) {
  describe(name, () => {
    const each = (title, fn) => test(title, { skip }, fn); // a skipped test says why, each on its own
    let lines;
    let folder;
    let empty;
    let out;
    let PLANTS;
    const timberMm = (id) => equivalentDiameterMm({ shape: 'rect', widthMm: lines.get(id).width_m * 1000, depthMm: lines.get(id).depth_m * 1000 });

    /** A cable along a line, its points the line's own between two distances along it. */
    function along(line, id, fromM, toM, extra = {}) {
      const pts = lines.get(line).points_m;
      const step = json(join(base, 'centrelines.json')).sample_spacing_m;
      const points = pts.filter((_, i) => i * step >= fromM - 1e-9 && i * step <= toM + 1e-9);
      return { id, kind: 'along', line, from_m: fromM, to_m: toM, side: 'depth+', off_m: 0.05, diameter_mm: 4.0, surface: 'smooth', standing, points_m: points, length_m: toM - fromM, ...extra };
    }

    function makeFolder(plants, cables) {
      const f = mkdtempSync(join(tmpdir(), 'plants-voice-'));
      copyFileSync(join(base, 'centrelines.json'), join(f, 'centrelines.json'));
      const s = json(join(base, 'structure.json'));
      for (const key of ['living_members', 'bonds']) delete s[key]; // climbers only: a trained tree is asked other things
      s.cables = cables;
      s.plants = plants;
      writeFileSync(join(f, 'structure.json'), `${JSON.stringify(s, null, 1)}\n`);
      return f;
    }

    before(() => {
      if (skip) return; // nothing of the base is read when its tests are skipped
      lines = new Map(json(join(base, 'centrelines.json')).members.map((m) => [m.id, m]));
      PLANTS = [
        { id: 'A.p1', taxon: 'wisteria-sinensis', bed: at.a, climbs: ['c1'] }, // a twiner on a thin cable
        { id: 'B.p1', taxon: 'wisteria-sinensis', bed: at.b, climbs: ['c2'] }, // its copy on another
        { id: 'A.p2', taxon: 'lonicera-henryi', bed: at.a, climbs: [at.bare1] }, // a twiner on bare timber
        { id: 'A.p3', taxon: 'sarcococca-confusa', bed: at.a, climbs: [at.bare2] }, // a shrub
        { id: 'A.p4', taxon: 'no-such-plant', bed: at.a, climbs: [at.bare3] }, // a taxon the library does not hold
        { id: 'A.p5', taxon: 'hedera-helix', bed: at.a, climbs: [at.bare3, 'c3'] }, // timber and a cable, no finish said
        { id: 'B.p2', taxon: 'thunbergia-alata', bed: at.b, climbs: [at.long] }, // a published stem length
      ];
      const cables = [along(at.c1, 'c1', at.from, at.to), along(at.c2, 'c2', at.from, at.to), along(at.c3, 'c3', at.from, at.to)];
      delete cables[2].surface; // a cable whose surface is not said
      folder = makeFolder(PLANTS, cables);
      empty = makeFolder([], []);
      out = run(folder);
    });
    after(() => {
      if (skip) return;
      rmSync(folder, { recursive: true, force: true });
      rmSync(empty, { recursive: true, force: true });
    });

    each('the answer is one object in the agreed shape, about the folder as it stands', () => {
      const h = createHash('sha256');
      h.update(readFileSync(join(folder, 'structure.json')));
      h.update(readFileSync(join(folder, 'centrelines.json')));
      assert.equal(out.of, h.digest('hex'));
      assert.equal(out.schema, 'bower.voice/1');
      assert.equal(out.voice, 'plants');
      assert.equal(typeof out.took_s, 'number');
      assert.deepEqual(out.checks.map((c) => c.id).filter((id) => id !== 'plants.leaf_area'), ['plants.taxon', 'plants.hold', 'plants.reach', 'plants.lead', 'plants.cover']); // the leaf measure where there are phases to measure by
      for (const c of out.checks) assert.deepEqual(Object.keys(c.plants).sort(), ['costs', 'fine', 'no', 'unknown']);
      assert.deepEqual(out.checks[0].plants, { fine: 0, costs: 0, no: 1, unknown: 0 }, 'the one name the library does not hold');
      // cover and lead are asked only of a climber whose route can be measured, so the shrub is not in their counts
      for (const c of out.checks.slice(1).filter((x) => x.id !== 'plants.cover' && x.id !== 'plants.lead' && x.id !== 'plants.leaf_area')) assert.equal(Object.values(c.plants).reduce((a, b) => a + b, 0), PLANTS.length - 1, 'every plant the library holds counted once');
      const order = ['no', 'costs', 'unknown', 'fine'];
      for (let i = 1; i < out.notes.length; i++) assert.ok(order.indexOf(out.notes[i - 1].says) <= order.indexOf(out.notes[i].says), 'most pressing first');
      for (const n of out.notes) {
        assert.ok(['fine', 'costs', 'no', 'unknown'].includes(n.says));
        assert.ok(n.text.length > 0 && Array.isArray(n.about) && Array.isArray(n.moves) && Array.isArray(n.rests_on));
        for (const f of n.rests_on) assert.ok(['measured', 'book', 'given', 'guess'].includes(f.status), JSON.stringify(f));
        for (const mv of n.moves) assert.equal(typeof mv.words, 'string');
      }
    });

    each('a twiner on a thin cable gets the rule\'s answer, and says the guess it rests on', () => {
      const direct = rule('wisteria-sinensis', 'cable', cableMm(4), 'smooth');
      const n = noteFor(out, 'plants.hold', 'A.p1', 'c1');
      assert.equal(n.says, OURS[direct.outcome]);
      const limit = limitOf('wisteria-sinensis');
      const cited = n.rests_on.find((f) => f.id.endsWith('attachment.maxGraspDiameterMm'));
      assert.equal(cited.value, limit.value);
      assert.equal(cited.their_status, limit.status);
      assert.equal(cited.status, STANDING[limit.status]);
      if (cited.status === 'guess') assert.match(n.text, new RegExp(`${limit.value} mm \\([^)]*guess`));
    });

    each('a twiner on bare timber gets the rule\'s answer for the section\'s equivalent round', () => {
      const direct = rule('lonicera-henryi', 'timber', timberMm(at.bare1), 'smooth');
      const n = noteFor(out, 'plants.hold', 'A.p2', at.bare1);
      assert.equal(n.says, OURS[direct.outcome]);
      assert.equal(n.figures.support_mm, Math.round(timberMm(at.bare1) * 10) / 10);
      if (n.says === 'costs') assert.match(n.text, /tie it in/);
    });

    each('a shrub gets the rule\'s answer', () => {
      const direct = rule('sarcococca-confusa', 'timber', timberMm(at.bare2), 'smooth');
      assert.equal(noteFor(out, 'plants.hold', 'A.p3', at.bare2).says, OURS[direct.outcome]);
    });

    each('a name the library does not hold is no, about the plant, and nothing else is asked of it', () => {
      const n = noteFor(out, 'plants.taxon', 'A.p4');
      assert.equal(n.says, 'no');
      assert.deepEqual(n.about, ['A.p4']);
      assert.match(n.text, /holds no plant called "no-such-plant"/);
      for (const check of ['plants.hold', 'plants.reach']) assert.ok(!out.notes.some((x) => x.check === check && x.about.includes('A.p4')), check);
    });

    each('where no finish is said the rule is run each way: one answer if they agree, unknown if not', () => {
      for (const [support, kind, grip] of [[at.bare3, 'timber', timberMm(at.bare3)], ['c3', 'cable', cableMm(4)]]) {
        const each = ['smooth', 'textured'].map((surface) => rule('hedera-helix', kind, grip, surface).outcome);
        const n = noteFor(out, 'plants.hold', 'A.p5', support);
        if (each[0] === each[1]) assert.equal(n.says, OURS[each[0]]);
        else {
          assert.equal(n.says, 'unknown');
          assert.match(n.text, /does not say/);
        }
      }
    });

    each('copies with the same answer in the same words share one note', () => {
      const n = noteFor(out, 'plants.hold', 'A.p1');
      assert.ok(n.about.includes('B.p1') && n.about.includes('c2'), JSON.stringify(n.about));
    });

    each('a route longer than a published stem length is no; a length is measured along the points', () => {
      const n = noteFor(out, 'plants.reach', 'B.p2');
      const stem = model('thunbergia-alata').params['architecture.maxStemLengthM'];
      const expected = n.figures.route_m <= stem.value[0] ? 'fine' : n.figures.route_m > stem.value[1] ? 'no' : 'unknown';
      assert.equal(n.says, expected);
      assert.ok(n.figures.route_m >= lines.get(at.long).length_m - 1e-6, 'the route runs the whole line');
    });

    each('each painted thing has one letter for each of its points', () => {
      const structure = json(join(folder, 'structure.json'));
      const points = new Map([...lines].map(([id, l]) => [id, l.points_m.length]));
      for (const c of structure.cables) points.set(c.id, c.points_m.length);
      for (const [id, p] of Object.entries(out.paint)) {
        assert.equal(p.says.length, points.get(id), id);
        assert.match(p.says, /^[fcnu]+$/);
      }
    });

    each('a structure with no plants gives a valid answer with nothing to say', () => {
      const e = run(empty);
      assert.deepEqual(e.notes, []);
      assert.deepEqual(e.paint, {});
      for (const c of e.checks) assert.deepEqual(c.plants, { fine: 0, costs: 0, no: 0, unknown: 0 });
    });
  });
}

// Always: the crossed willows' two ribs and two beds, which are in git, with the willows taken out.
climbers('climbers on a copy of releases/crossed-willows-v1', release, { a: 'bed.A', b: 'bed.B', c1: 'R.A', c2: 'R.B', c3: 'R.B', bare1: 'R.A', bare2: 'R.B', bare3: 'R.A', long: 'R.B', from: 0.3, to: 3.0 }, false);
// Where this checkout has it: the grove, as before.
climbers('climbers on a copy of the grove', grove, { a: 'A.bed', b: 'B.bed', c1: 'A.E.1', c2: 'B.W.1', c3: 'A.E.2', bare1: 'A.N.1', bare2: 'A.S.1', bare3: 'A.NE', long: 'B.N.1', from: 0.3, to: 5.2 }, haveGrove ? false : 'skipped: the grove is not in this checkout');

// --- trees trained along the timber -------------------------------------------------------------
//
// On a copy of releases/crossed-willows-v1 (two white willows, each trained along a rib, one bond where they
// cross), made in a temp folder: a release is never edited. Each word is checked against the library's own
// questions asked directly.

const living = await import(pathToFileURL(join(core, 'living', 'questions.ts')).href);
const { thickFound, thickWord } = await import(pathToFileURL(voice).href);
const observationsOf = (id) => json(join(horti, 'species', id, 'observations.json')).observations;

function copyOfRelease(change = (s) => s) {
  const f = mkdtempSync(join(tmpdir(), 'plants-voice-trees-'));
  copyFileSync(join(release, 'centrelines.json'), join(f, 'centrelines.json'));
  const s = change(json(join(release, 'structure.json')));
  writeFileSync(join(f, 'structure.json'), `${JSON.stringify(s, null, 1)}\n`);
  return f;
}

let willows;
let willowsOut;
const made = [];
before(() => {
  willows = copyOfRelease();
  made.push(willows);
  willowsOut = run(willows);
});
after(() => {
  for (const f of made) rmSync(f, { recursive: true, force: true });
});

/** A note's answer and every sentence of what it rests on. */
const whole = (n) => [n.text, ...(n.more ?? [])].join(' ');

const one = (out, check, about, phase) => {
  const found = out.notes.filter((n) => n.check === check && n.about.includes(about) && (phase === undefined || n.phase === phase));
  assert.equal(found.length, 1, `one ${check} note about ${about}`);
  return found[0];
};

test('a trained willow is not asked a climber\'s questions, and nothing about it reads fine for holding on or reaching', () => {
  for (const n of willowsOut.notes) assert.ok(!['plants.hold', 'plants.reach'].includes(n.check), JSON.stringify(n));
  for (const c of willowsOut.checks.filter((x) => x.plants)) assert.equal(c.plants.fine, 0);
  assert.deepEqual(willowsOut.checks.map((c) => c.id), ['living.held', 'living.reach', 'living.bend', 'living.thick', 'living.carries', 'living.wood', 'bond.join']);
  for (const c of willowsOut.checks.filter((x) => x.id.startsWith('living.'))) assert.equal(Object.values(c.stems).reduce((a, b) => a + b, 0), 2, c.id);
  assert.equal(Object.values(willowsOut.checks.at(-1).bonds).reduce((a, b) => a + b, 0), 1);
});

test('held: each willow is tied in, costs, with its ties counted from the structure', () => {
  const s = json(join(release, 'structure.json'));
  for (const mem of s.living_members) {
    const n = one(willowsOut, 'living.held', mem.id);
    assert.equal(n.says, 'costs');
    assert.equal(n.figures.ties, Math.ceil(mem.length_m / mem.tie_every_m - 1e-9));
    assert.match(n.text, /let out as it thickens/);
    assert.ok(n.rests_on.some((f) => f.id === `${mem.id}.tie_every_m` && f.value === mem.tie_every_m));
  }
});

test('reach: the stock is shorter than the stem to the end of its run, and the library has no leader growth, so unknown', () => {
  const s = json(join(release, 'structure.json'));
  const led = living.howFarLed({ taxonId: 'salix-alba' }, observationsOf('salix-alba'));
  for (const mem of s.living_members) {
    const plant = s.plants.find((p) => p.id === mem.plant);
    const bed = s.beds.find((b) => b.id === plant.bed);
    const toEnd = Math.hypot(...bed.at_m.map((v, i) => v - mem.points_m[0][i])) + mem.length_m;
    const n = one(willowsOut, 'living.reach', mem.id);
    assert.ok(Math.abs(n.figures.to_end_m - toEnd) < 1e-3, `${n.figures.to_end_m} against ${toEnd}`);
    assert.ok(plant.stock.length_m < toEnd);
    assert.equal(led.known, false);
    assert.equal(n.says, 'unknown');
    assert.ok(whole(n).includes(led.why.replace('salix-alba', 'Salix alba')), whole(n));
  }
});

test('bend: the library has no least bend for a willow of the stock\'s thickness, so unknown, with the run\'s tightest bend', () => {
  const a = living.howTightBend({ taxonId: 'salix-alba', stemDiameterMm: 30 }, observationsOf('salix-alba'));
  assert.equal(a.known, false);
  const n = one(willowsOut, 'living.bend', 'LM.A');
  assert.equal(n.says, 'unknown');
  assert.equal(n.figures.tightest_bend_m, 8.5);
});

test('thick: one note for each member, at the phase it must count by; a median at the foot gives neither fine nor no', () => {
  for (const id of ['LM.A', 'LM.B']) {
    const n = one(willowsOut, 'living.thick', id);
    assert.equal(n.phase, 'y10');
    assert.equal(n.says, 'unknown');
    assert.match(whole(n), /median of 17/);
    assert.match(whole(n), /neither fine nor no/);
    assert.match(whole(n), /observed in containers, asked in the ground/);
    const fromLibrary = n.rests_on.filter((f) => f.id.startsWith('salix-alba.'));
    assert.ok(fromLibrary.length > 0 && fromLibrary.every((f) => f.status === 'guess'), 'grown otherwise: taken as guesses');
    assert.equal(n.figures.ends[0].known, true);
    assert.equal(n.figures.ends[1].known, false, 'up the stem nothing answers');
  }
});

test('join: willow has been seen joined to willow, how often a join takes is not known, so unknown, with the building side\'s gap and angle', () => {
  const n = one(willowsOut, 'bond.join', 'BD.1');
  const a = living.haveJoined({ taxonA: 'salix-alba', taxonB: 'salix-alba', method: 'crossed', heldBy: 'tied', bark: 'left' }, observationsOf('salix-alba'));
  assert.equal(a.value.seen, 'yes');
  assert.equal(a.value.shareTaken, null);
  assert.equal(n.says, 'unknown');
  assert.match(whole(n), /0 mm between the barks/);
  assert.match(whole(n), /74 degrees/);
  assert.match(whole(n), /"tested by y10" has no measurement behind it/);
});

test('carries: one unknown note about every living member, with the green wood figures and a relative\'s named as such', () => {
  const n = one(willowsOut, 'living.carries', 'LM.A');
  assert.equal(n.says, 'unknown');
  assert.ok(n.about.includes('LM.B'));
  const w = n.figures.green_wood['salix-alba'];
  assert.ok(w.own.length >= 1 && w.own.every((f) => ['measured', 'book', 'given', 'guess'].includes(f.status) && typeof f.read === 'boolean'));
  assert.ok(w.relatives.length >= 1 && w.relatives.every((f) => typeof f.relative === 'string'));
});

test('paint, paint by phase and stems: each member painted along its points, each bond one letter, the foot at every phase', () => {
  const s = json(join(release, 'structure.json'));
  for (const mem of s.living_members) {
    assert.equal(willowsOut.paint[mem.id].says.length, mem.points_m.length);
    assert.equal(willowsOut.paint_by_phase.y10[mem.id].says.length, mem.points_m.length);
    assert.match(willowsOut.paint[mem.id].says, /^[fcnu]+$/);
    assert.deepEqual(Object.keys(willowsOut.stems[mem.id]), s.phases.map((p) => p.id));
    for (const p of s.phases.filter((x) => x.year > 0)) {
      const a = living.howThick({ taxonId: 'salix-alba', seasonsSincePlanting: p.year, stock: { diameterMm: 30, ageYears: 3 }, grown: { rootedIn: 'ground', support: 'led_and_tied', cut: 'not_cut', joined: 'joined' }, alongM: 0 }, observationsOf('salix-alba'));
      const st = willowsOut.stems[mem.id][p.id];
      assert.equal(st.from, a.known ? 'observed' : null);
      assert.equal(st.low_mm, a.known ? a.value.low.value : null);
    }
  }
  assert.deepEqual(willowsOut.paint['BD.1'], { step_m: 0, says: 'u' });
  // year 0: the stem is its stock
  for (const mem of s.living_members) {
    const plant = s.plants.find((p) => p.id === mem.plant);
    assert.deepEqual(willowsOut.stems[mem.id].y0, { low_mm: plant.stock.diameter_mm, high_mm: plant.stock.diameter_mm, from: 'stock', status: 'given' });
  }
  assert.deepEqual(Object.keys(willowsOut.paint_by_phase), ['y10']);
});

test('the thickness rule: only the ends of a measured range of stems give fine or no', () => {
  const foot = observationsOf('salix-alba').find((o) => o.quantity === 'stem_diameter' && o.at.from === 'ground');
  const ranged = { ...foot, id: 'salix-alba.test.range', statistic: 'range', value: [85, 95], n: 12 };
  const ask = (observations, targetMm) => thickFound({
    questions: living, taxonId: 'salix-alba', name: 'Salix alba', observations,
    stock: { diameterMm: 30, ageYears: 3 }, grown: { rootedIn: 'ground', support: 'led_and_tied', cut: 'not_cut', joined: 'joined' },
    phase: { id: 'y10', year: 10 }, targetMm, ends: [{ where: 'at the foot', alongM: 0.05 }, { where: 'a little up', alongM: 0.2 }],
  });
  assert.equal(ask([ranged], 80).says, 'fine');
  assert.equal(ask([ranged], 100).says, 'no');
  assert.equal(ask([ranged], 90).says, 'unknown');
  assert.equal(ask([foot], 80).says, 'unknown', 'a median above the target');
  assert.equal(ask([foot], 200).says, 'unknown', 'a median below the target');
  assert.equal(thickWord([], 80), 'unknown');
  // one end unknown: never fine
  const upTheStem = thickFound({ questions: living, taxonId: 'salix-alba', observations: [ranged], stock: { diameterMm: 30, ageYears: 3 }, grown: { rootedIn: 'ground', support: 'led_and_tied', cut: 'not_cut', joined: 'joined' }, phase: { id: 'y10', year: 10 }, targetMm: 80, ends: [{ where: 'at the foot', alongM: 0.05 }, { where: 'up', alongM: 3 }] });
  assert.equal(upTheStem.says, 'unknown');
});

test('a plant that does not climb, is given nothing and has nothing trained is a measure: nothing asked, so nothing open, and never a pass', () => {
  const f = copyOfRelease((s) => ({ ...s, living_members: [], bonds: [] }));
  made.push(f);
  const out2 = run(f);
  for (const check of ['plants.hold', 'plants.reach']) {
    const n = noteFor(out2, check, 'PL.A');
    assert.equal(n.says, 'fine');
    assert.equal(n.measure, true, 'a measure, not a pass');
    assert.equal(n.waits_on, undefined, 'nothing open, so it waits on no one');
    assert.match(n.text, /nothing is asked of it/);
  }
  for (const c of out2.checks) if (c.id === 'plants.hold' || c.id === 'plants.reach') assert.deepEqual(c.plants, { fine: 0, costs: 0, no: 0, unknown: 0 }, 'counted in neither question');
  for (const n of out2.notes) assert.ok(!(n.says === 'unknown' && /nothing is asked/.test(n.text)), 'nothing asked is never said as unknown');
});

test('every open note the plants write says who must answer it, in look --stops\' words', async () => {
  const { waitsOn, WAITS_ON, OPEN, shortOf } = await import(pathToFileURL(voice).href);
  // the same words for every note of a kind from a check
  assert.equal(shortOf('plants.lead', { says: 'no', text: 'one', waits_on: 'designer' }), shortOf('plants.lead', { says: 'no', text: 'another', waits_on: 'designer' }));
  assert.equal(shortOf('plants.lead', { says: 'no', text: 'x' }), 'a free stem too long to hold itself');
  assert.equal(shortOf('grown.hides', { says: 'unknown', text: 'No grown run.' }), 'nothing grown yet says what is hidden');
  assert.equal(shortOf('plants.hold', { says: 'fine', text: 'x' }), undefined, 'nothing open, no kind');
  const stops = readFileSync(join(here, '..', '..', 'bower-blender', 'bower', 'table.py'), 'utf8');
  for (const w of WAITS_ON) assert.ok(stops.includes(`("${w}", `), `${w} is one of look --stops' groups`);
  assert.equal(waitsOn('grown.hides', { says: 'unknown', text: 'No grown run.' }), 'growth');
  assert.equal(waitsOn('plants.lead', { says: 'no', text: 'x', moves: [{ do: 'bed', command: 'python -m bower.table bed f B1 --at=1,2' }] }), 'designer', 'a takeable move is the designer\'s');
  assert.equal(waitsOn('plants.reach', { says: 'unknown', text: 'x', rests_on: [{ id: 'a.model.b', their_status: 'provisional_design_assumption' }] }), 'library', 'resting on a provisional figure of the library');
  assert.equal(waitsOn('plants.hold', { says: 'unknown', text: 'x', figures: { missing: ['a.model.attachment.maxGraspDiameterMm'] } }), 'library', 'a figure missing from the library');
  assert.equal(waitsOn('plants.hold', { says: 'unknown', text: 'x', moves: [{ words: 'Give the cable\'s diameter.' }] }), 'designer');
  assert.equal(waitsOn('plants.hold', { says: 'fine', text: 'x' }), undefined, 'nothing open, no stamp');
  assert.equal(waitsOn('plants.cover', { says: 'fine', measure: true, text: 'x', waits_on: 'growth' }), 'growth', 'its own stamp wins');
  const folders = [copyOfRelease((s) => s), copyOfRelease((s) => ({ ...s, living_members: [], bonds: [] }))];
  made.push(...folders);
  const all = folders.map(run);
  const shorts = new Set();
  for (const o of all) {
    for (const n of o.notes) {
      if (n.says === 'no' || n.says === 'unknown') assert.ok(WAITS_ON.includes(n.waits_on), `${n.check} (${n.about.join(', ')}) says who answers it`);
      if (OPEN.includes(n.says)) {
        assert.equal(typeof n.short, 'string', `${n.check} (${n.about.join(', ')}) says its kind of trouble`);
        assert.ok(n.short.split(/\s+/).length <= 8, `at most eight words: ${n.short}`);
        assert.doesNotMatch(n.short, /\d/, 'no figures');
        for (const id of n.about) assert.ok(!n.short.includes(id), `no ids: ${n.short}`);
        shorts.add(`${n.check} ${n.says} ${n.waits_on} ${n.short}`);
      }
      if (n.check === 'plants.cover' && n.measure) {
        assert.equal(n.waits_on, 'growth', 'cover by a year waits on a growth run first');
        assert.ok(n.rests_on.length, 'and keeps its guessed figures named');
        assert.equal(n.short, 'cover not shown without a growth run');
      }
    }
  }
});

test('a climber beside trained trees gets the same answers as without them', () => {
  const climber = { id: 'PL.C', taxon: 'wisteria-sinensis', bed: 'bed.A', climbs: ['R.A'] };
  const withTrees = copyOfRelease((s) => ({ ...s, plants: [...s.plants, climber] }));
  const alone = copyOfRelease((s) => ({ ...s, plants: [climber], living_members: [], bonds: [] }));
  made.push(withTrees, alone);
  const [a, b] = [run(withTrees), run(alone)];
  for (const check of ['plants.hold', 'plants.reach']) {
    const [x, y] = [noteFor(a, check, 'PL.C'), noteFor(b, check, 'PL.C')];
    assert.equal(x.says, y.says);
    assert.equal(x.text, y.text);
  }
  assert.equal(a.paint['R.A'].says, b.paint['R.A'].says);
});

// --- a grown run beside the folder (npm run bonds), read only for the state it was grown from ---------------------
//
// Developed against the committed scenes/crossed-willows-v1/bonds/bonds.json: a copy of it is stamped with the
// temp folder's state, which stands in for a run grown from that folder. Nothing is grown here.

const committedRun = resolve(here, '../scenes/crossed-willows-v1/bonds/bonds.json');
const { speak, state: stateOfFolder, grownWord } = await import(pathToFileURL(voice).href);

function grownBeside(folder, of) {
  const f = join(folder, 'grown-bonds.json');
  const r = json(committedRun);
  if (of === undefined) delete r.of;
  else r.of = of;
  writeFileSync(f, JSON.stringify(r));
  return f;
}

test("a grown foot that is one figure for several stems is said so, and gives no word for this stem's own count", async () => {
  const f = copyOfRelease();
  made.push(f);
  const file = grownBeside(f, stateOfFolder(f));
  const r = json(file);
  for (const m of r.members) {
    m.footIs = 'plant';
    m.footOf = 3;
    for (const p of m.phases) p.bonds = []; // only the foot, so the foot alone would decide
  }
  writeFileSync(file, JSON.stringify(r));
  const out2 = await speak(f, null, { grown: file });
  const n = one(out2, 'living.thick', 'LM.A');
  assert.match(n.text, /one figure for the plant's 3 stems: the thickest, so not this stem's own/);
  assert.ok(!n.rests_on.some((x) => x.id === 'grown.LM.A.y10.foot'), 'the shared foot rests nothing');
  assert.equal(n.figures.grown.says, 'unknown');
});

test('a grown run for this very state adds a second figure, a guess, and gives the word a median could not', async () => {
  const f = copyOfRelease();
  made.push(f);
  const out2 = await speak(f, null, { grown: grownBeside(f, stateOfFolder(f)) });
  const r = json(committedRun);
  for (const id of ['LM.A', 'LM.B']) {
    const n = one(out2, 'living.thick', id);
    const row = r.members.find((x) => x.id === id).phases.find((p) => p.phase === 'y10');
    const g = { foot: { low: row.foot.low, high: row.foot.high }, bonds: row.bonds.map((b) => ({ id: b.id, low: b.low, high: b.high })) };
    assert.equal(n.says, grownWord(g, 80));
    assert.match(whole(n), /As grown by the simulator for this state of the folder/);
    assert.match(whole(n), /rests on a guess/);
    const grownFigures = n.rests_on.filter((x) => x.id.startsWith(`grown.${id}.y10.`));
    assert.equal(grownFigures.length, 1 + g.bonds.length);
    assert.ok(grownFigures.every((x) => x.status === 'guess'));
    for (const p of r.members.find((x) => x.id === id).phases) {
      if (p.foot) assert.deepEqual(out2.stems[id][p.phase], { low_mm: Math.round(p.foot.low * 10) / 10, high_mm: Math.round(p.foot.high * 10) / 10, from: 'grown', status: 'guess' });
    }
  }
  assert.equal(grownWord({ foot: { low: 85, high: 90 }, bonds: [] }, 80), 'fine');
  assert.equal(grownWord({ foot: { low: 85, high: 90 }, bonds: [{ id: 'b', low: 40, high: 45 }] }, 80), 'no');
  assert.equal(grownWord({ foot: { low: 75, high: 85 }, bonds: [] }, 80), 'unknown');
});

test('a grown run for another state, or one that does not say its state, answers nothing and is said to exist', async () => {
  const f = copyOfRelease();
  made.push(f);
  for (const [of, words] of [['0'.repeat(64), /for an earlier state of this folder/], [undefined, /does not say which state/]]) {
    const out2 = await speak(f, null, { grown: grownBeside(f, of) });
    const n = one(out2, 'living.thick', 'LM.A');
    assert.equal(n.says, 'unknown');
    assert.match(whole(n), words);
    assert.ok(!n.rests_on.some((x) => x.id.startsWith('grown.')));
    assert.ok(Object.values(out2.stems['LM.A']).every((st) => st.from !== 'grown'));
  }
});

test('a stem is painted by its reach and its bend only: being tied in is upkeep, not a judgement of the shape', () => {
  for (const id of ['LM.A', 'LM.B']) {
    const [reach, bend] = [one(willowsOut, 'living.reach', id), one(willowsOut, 'living.bend', id)];
    assert.equal(reach.says, 'unknown');
    assert.equal(bend.says, 'unknown');
    assert.match(willowsOut.paint[id].says, /^u+$/, 'no amber from living.held');
  }
  // a stem with no tightest bend and a stock as long as its run reads fine along its whole length
  const f = copyOfRelease((s) => {
    s.living_members = s.living_members.map((mem) => ({ ...mem, tightest_bend_m: null }));
    s.plants = s.plants.map((p) => ({ ...p, stock: { ...p.stock, length_m: 10 } }));
    return s;
  });
  made.push(f);
  const out2 = run(f);
  assert.equal(one(out2, 'living.held', 'LM.A').says, 'costs');
  assert.match(out2.paint['LM.A'].says, /^f+$/);
});

test('a note says its answer in a sentence or two; what it rests on is in more, nothing dropped', () => {
  const ours = willowsOut.notes.filter((n) => n.check.startsWith('living.') || n.check === 'bond.join');
  for (const n of ours) {
    const sentences = n.text.split(/(?<=[.])\s+(?=[A-Z])/).length;
    assert.ok(sentences <= 3 && n.text.length <= 260, `${n.check}: ${n.text}`);
    assert.ok(n.more === undefined || (Array.isArray(n.more) && n.more.every((x) => typeof x === 'string' && x.length)), n.check);
  }
  const thick = one(willowsOut, 'living.thick', 'LM.A');
  assert.match(thick.text, /^By year 10 \(y10\) it must be 80 mm\. Stems of this kind measured 92 to 98 mm at the foot, but those are middle figures from stems grown otherwise \(taken as guesses\), and nothing is known at the far end\.$/);
  for (const words of [/salix-alba\.mylo2023\.diameter-foot-b/, /median of 17/, /observed in containers, asked in the ground/, /Seen and not answering/]) assert.match(thick.more.join(' '), words);
  const bond = one(willowsOut, 'bond.join', 'BD.1');
  assert.match(bond.text, /been seen joined \(17 pairs\), but how often a join takes, and how soon, is not known/);
  for (const words of [/0 mm between the barks/, /74 degrees/, /no measurement behind it/, /taken as guesses/, /shared-ring-sample-18/]) assert.match(bond.more.join(' '), words);
  assert.ok(bond.rests_on.some((f) => f.status === 'guess'), 'still marked as resting on a guess');
});

// --- the record: what was measured and seen on this building -----------------------------------------------------
//
// On a copy of crossed-willows-v1 given a planting date and a record.jsonl made here; today is given, not the clock.

const { recordStemFound, calendarOf } = await import(pathToFileURL(voice).href);
const grow = await import(pathToFileURL(join(here, 'grow.mjs')).href);

function withRecord(lines, plantedOn = '2015-03-01') {
  const f = copyOfRelease((s) => (plantedOn ? { ...s, planted_on: plantedOn } : s));
  made.push(f);
  writeFileSync(join(f, 'record.jsonl'), lines.map((x) => JSON.stringify(x)).join('\n') + '\n');
  return f;
}
const TODAY = '2026-12-09';

test('a planting date turns phase year n into that day n years on, as bonds.mjs does, and counts seasons by anniversaries', () => {
  const cal = calendarOf('2015-03-01');
  assert.equal(cal.dayOf(10), '2025-03-01');
  assert.equal(cal.seasonsAt('2025-02-28'), 9);
  assert.equal(cal.seasonsAt('2025-03-01'), 10);
  assert.equal(calendarOf(undefined), null);
});

test('record.stems: measured at or above its thickness is fine; past its day and short is no; and it is set against the grown run for that season', async () => {
  const f = withRecord([
    { on: '2025-04-02', about: 'LM.A', at_m: 0.0, diameter_mm: 85, by: 'tape' },
    { on: '2024-06-01', about: 'LM.B', at_m: 0.0, diameter_mm: 70, by: 'tape' },
  ]);
  const out2 = await speak(f, null, { grown: grownBeside(f, stateOfFolder(f)), today: TODAY });
  const a = one(out2, 'record.stems', 'LM.A');
  assert.equal(a.says, 'fine');
  assert.ok(a.rests_on.some((x) => x.status === 'measured' && x.value === 85));
  const b = one(out2, 'record.stems', 'LM.B');
  assert.equal(b.says, 'no');
  assert.match(b.text, /10 mm short/);
  const run = json(committedRun).members.find((x) => x.id === 'LM.B').byYear.find((y) => y.year === 9).foot;
  assert.equal(b.figures.grown.low, run.low);
  assert.match(b.text, new RegExp(`${Math.round(run.low - 70)} mm behind the simulator's`));
  assert.match(b.text, /behind the 92 to 98 mm stems of this kind were measured at/);
  assert.deepEqual(out2.checks.find((c) => c.id === 'record.stems').stems, { fine: 1, costs: 0, no: 1, unknown: 0 });
  // living.thick takes the record's measurement: fine, resting on a measured figure, no guess
  const t = one(out2, 'living.thick', 'LM.A');
  assert.equal(t.says, 'fine');
  assert.match(t.text, /The record has it at 85 mm on 2025-04-02/);
  assert.ok(t.rests_on.some((x) => x.status === 'measured') && !t.rests_on.some((x) => x.status === 'guess'));
  assert.notEqual(one(out2, 'living.thick', 'LM.B').says, 'fine');
});

test('record.stems before its day and short is unknown, saying how far it has to go and in how many seasons', () => {
  const found = recordStemFound({
    lines: [{ on: '2020-05-01', about: 'LM.A', at_m: 2, diameter_mm: 40, by: 'tape', n: 1 }], counts: { diameter_mm: 80, by: 'y10' }, phase: { id: 'y10', year: 10 },
    cal: calendarOf('2015-03-01'), today: '2021-01-01', nearM: 0.3, footM: living.FOOT_M, grownFoot: null, observed: null,
  });
  assert.equal(found.says, 'unknown');
  assert.match(found.text, /40 mm to go to 80 mm in 5 seasons, by 2025-03-01/);
});

test('record.bonds: parted is no, behind a step whose day has passed is no, up to every step due is fine', async () => {
  const cases = [
    [[{ on: '2016-04-01', about: 'BD.1', state: 'parted', by: 'seen' }], 'no', /parted/],
    [[{ on: '2018-04-01', about: 'BD.1', state: 'held', by: 'seen' }], 'no', /grown over by 2020-03-01 \(y5\)|tested by 2025-03-01 \(y10\)/],
    [[{ on: '2019-04-01', about: 'BD.1', state: 'grown_over', by: 'seen' }], 'fine', /Next: tested by 2025-03-01/],
  ];
  for (const [lines, word, words] of cases) {
    const f = withRecord(lines);
    const out2 = await speak(f, null, { today: lines[0].state === 'grown_over' ? '2021-01-01' : TODAY });
    const n = one(out2, 'record.bonds', 'BD.1');
    assert.equal(n.says, word, n.text);
    assert.match(n.text, words);
    assert.ok(n.more.some((x) => /Judged as of/.test(x)));
  }
});

test('with a record and no planting date, one unknown note says a day cannot be set against a year, with the move', async () => {
  const f = withRecord([{ on: '2025-04-02', about: 'LM.A', at_m: 0, diameter_mm: 85, by: 'tape' }, { on: '2018-04-01', about: 'BD.1', state: 'held', by: 'seen' }], null);
  const out2 = await speak(f, null, { today: TODAY });
  const notes = out2.notes.filter((n) => n.check.startsWith('record.'));
  assert.equal(notes.length, 1);
  assert.equal(notes[0].says, 'unknown');
  assert.ok(notes[0].moves.some((mv) => /python -m bower\.table planted .* <YYYY-MM-DD>/.test(mv.words)));
  assert.notEqual(one(out2, 'living.thick', 'LM.A').says, 'fine', 'a measurement with no date for its phase decides nothing');
});

test('with no record, neither record check appears', () => {
  assert.ok(!willowsOut.checks.some((c) => c.id.startsWith('record.')));
  assert.ok(!willowsOut.notes.some((n) => n.check.startsWith('record.')));
});

// --- growing a working copy -------------------------------------------------------------------------------------

test('grow.mjs calls npm run bonds\'s own script on the folder, without the drawing unless asked, and knows where it writes', () => {
  const c = grow.bondsCommand(willows, ['--seed=8']);
  assert.match(c.args[0].replaceAll('\\', '/'), /drawings-in-code\/pipeline\/bonds\.mjs$/);
  assert.equal(c.args[1], resolve(willows));
  assert.deepEqual(c.args.slice(2), ['--seed=8', '--no-drawing']);
  assert.ok(!grow.bondsCommand(willows, ['--drawing']).args.includes('--no-drawing'));
  const pkg = json(resolve(here, '../package.json'));
  assert.equal(pkg.scripts.bonds, 'node pipeline/bonds.mjs', 'the same script npm run bonds runs');
  assert.equal(grow.bondsOut(willows).replaceAll('\\', '/').split('/').slice(-3).join('/'), `scenes/${json(join(willows, 'structure.json')).name}/bonds`);
});

test('grow.mjs says in plain sentences what the table now shows, and when it will not use the run', async () => {
  const f = copyOfRelease();
  made.push(f);
  const stamped = grow.growSummary(await speak(f, null, { grown: grownBeside(f, stateOfFolder(f)) }), { seconds: 12 });
  assert.match(stamped, /^Grown from the folder as it stood \(state [0-9a-f]{12}\) in 12 s\./);
  assert.match(stamped, /LM\.A no by y10 \(75 mm at the foot, 41 mm at BD\.1 against 80 mm\)/);
  assert.match(stamped, /guesses/);
  assert.ok(stamped.split(/(?<=\.)\s+(?=[A-Z])/).length <= 3);
  const stale = grow.growSummary(await speak(f, null, { grown: grownBeside(f, '0'.repeat(64)) }));
  assert.match(stale, /does not use the run/);
  // a run of this very state that grew nothing (no stem-to-stem bond) is said so, not taken for a moved folder
  const voice = await speak(f, null, { grown: grownBeside(f, '0'.repeat(64)) });
  const empty = grow.growSummary(voice, { report: { of: voice.of, grown: false, nothingGrown: 'Nothing was grown: the simulator runs a planting here only where it binds stems, and it has no bonds.' } });
  assert.match(empty, /Nothing was grown/);
  assert.doesNotMatch(empty, /changed while it grew/);
});

test('grow.mjs says why npm run bonds stopped, in the simulator\'s own words, not as a stack', () => {
  // what bonds.mjs wrote when the grove's 24 stems would not be led from their beds (9 December 2026)
  const stderr = [
    'file:///C:/dev/BOWER/Auxin/Horti-code-ture/packages/core/src/sim/planting.ts:316',
    '  if (!leads) throw new Error(`${where}: ...`);',
    '                    ^',
    '',
    'Error: planting plan "the plants of grove-trees-1, planted in 2027 (assumed)", plant "A.E1": its station "A.bed" leads on to j15, which is on none of A.E.1, A.E.2, A.NE: a stem is led along them from where it is rooted',
    '    at checkAlong (file:///C:/dev/BOWER/Auxin/Horti-code-ture/packages/core/src/sim/planting.ts:316:21)',
    '',
    'Node.js v24.13.1',
  ].join('\n');
  assert.equal(grow.whyStopped(stderr), 'It stopped because planting plan "the plants of grove-trees-1, planted in 2027 (assumed)", plant "A.E1": its station "A.bed" leads on to j15, which is on none of A.E.1, A.E.2, A.NE: a stem is led along them from where it is rooted.');
  assert.equal(grow.whyStopped('  12 s  join run: as modelled\nout of memory\n'), 'It stopped because out of memory.');
  assert.equal(grow.whyStopped(''), null);
});

// --- green wood, for the building side's standing check ---------------------------------------------------------

const { greenWoodOf } = await import(pathToFileURL(voice).href);

test('green_wood carries what the library says of each kind\'s green wood, a relative\'s figures in more only', () => {
  const w = willowsOut.green_wood['salix-alba'];
  const a = living.whatGreenWood({ taxonId: 'salix-alba' }, observationsOf('salix-alba'));
  assert.deepEqual(Object.keys(willowsOut.green_wood), ['salix-alba']);
  assert.equal(w.stiffness_mpa.low, a.value.stiffness.low.value);
  assert.equal(w.stiffness_mpa.from, a.value.stiffness.low.from);
  assert.equal(w.weight_kg_m3, null);
  assert.equal(w.bending_strength_mpa, null, 'the black willow\'s bending strength is a relative\'s, never this kind\'s');
  assert.ok(w.more.some((x) => /Salix nigra/.test(x)));
  assert.equal(typeof w.why, 'string');
  const n = one(willowsOut, 'living.wood', 'LM.A');
  assert.equal(n.says, 'unknown');
  assert.match(n.text, /weight of the living wood/);
  assert.match(n.text, /branches/);
  assert.ok(n.about.includes('LM.B'));
});

test('living.wood: fine only where stiffness and weight are measured on this kind\'s stems; a kind with nothing is null and says so', () => {
  const base = { quantity: 'green_wood_stiffness', value: 6000, unit: 'MPa', statistic: 'mean', n: 10, says: 'made for this test', subject: { name: 'Testia', relation: 'this_taxon', part: 'stem' }, age: null, at: { from: 'not_said' }, grown: { rootedIn: 'not_said', support: 'not_said', cut: 'not_said', joined: 'not_said' }, status: 'peer_reviewed', source: 'https://example.org/test', read: true };
  const stem = [{ ...base, id: 'testia.a.stiffness' }, { ...base, id: 'testia.a.weight', quantity: 'green_wood_density', value: 900, unit: 'kg/m3' }];
  const ok = greenWoodOf(living, 'testia', 'Testia', stem);
  assert.equal(ok.found.says, 'fine');
  assert.deepEqual(ok.entry.stiffness_mpa, { low: 6000, high: 6000, from: 'testia.a.stiffness' });
  assert.deepEqual(ok.entry.weight_kg_m3, { low: 900, high: 900, from: 'testia.a.weight' });
  assert.equal(ok.entry.standing, 'book');
  const branch = greenWoodOf(living, 'testia', 'Testia', stem.map((o) => ({ ...o, subject: { ...o.subject, part: 'branch' } })));
  assert.equal(branch.found.says, 'unknown');
  assert.match(branch.found.text, /branches, not this kind's stems/);
  const relative = greenWoodOf(living, 'testia', 'Testia', stem.map((o) => ({ ...o, subject: { ...o.subject, relation: 'relative', name: 'Otheria' } })));
  assert.equal(relative.entry.stiffness_mpa, null, 'a relative\'s figure is never this kind\'s');
  assert.ok(relative.entry.more.some((x) => /Otheria/.test(x)));
  const none = greenWoodOf(living, 'testia', 'Testia', []);
  assert.deepEqual([none.entry.stiffness_mpa, none.entry.bending_strength_mpa, none.entry.weight_kg_m3, none.entry.standing], [null, null, null, null]);
  assert.match(none.entry.why, /Nothing of Testia's own green wood has been measured/);
  assert.equal(none.found.says, 'unknown');
  assert.match(none.found.text, /its stiffness and the weight of the living wood/);
});

test('a record later than today is judged as of its last day: nothing can be recorded later than now', async () => {
  // planted 2027-03-12, held recorded 2030-06-12, the clock earlier than both: y0's held is due and met, y5's not yet
  const f = withRecord([{ on: '2030-06-12', about: 'BD.1', state: 'held', by: 'seen' }], '2027-03-12');
  const out2 = await speak(f, null, { today: '2026-12-09' });
  const n = one(out2, 'record.bonds', 'BD.1');
  assert.equal(n.says, 'fine');
  assert.match(n.text, /every step due by 2030-06-12 \(held by y0\)/);
  assert.ok(n.more.some((x) => /Judged as of 2030-06-12, the last day in the record, which is later than the day given \(2026-12-09\)/.test(x)), n.more.join(' | '));
  assert.match(out2.checks.find((c) => c.id === 'record.bonds').book, /as of 2030-06-12, the last day in the record/);
  // and once a later step's day has passed by the record's last day, it is judged against it
  const g = withRecord([{ on: '2032-06-12', about: 'BD.1', state: 'held', by: 'seen' }], '2027-03-12');
  assert.equal(one(await speak(g, null, { today: '2026-12-09' }), 'record.bonds', 'BD.1').says, 'no');
});

// --- one length for one thing, and a name the library does not hold ---------------------------------------------

test('the tie note and the reach note name what each length measures, and agree on the stem\'s own length', () => {
  const s = json(join(release, 'structure.json'));
  const mem = s.living_members.find((x) => x.id === 'LM.A');
  const line = json(join(release, 'centrelines.json')).members.find((l) => l.id === mem.along);
  const held = one(willowsOut, 'living.held', 'LM.A');
  assert.equal(held.figures.ties, Math.ceil(line.length_m / mem.tie_every_m - 1e-9), 'ties counted along what it follows');
  assert.match(held.text, new RegExp(`along the ${line.length_m.toFixed(1)} m of ${mem.along} it is tied to`));
  assert.ok(held.more.some((x) => x.includes(`The stem itself is ${mem.length_m} m long along its own centre`)));
  const reach = one(willowsOut, 'living.reach', 'LM.A');
  const lead = reach.figures.lead_m;
  assert.ok(Math.abs(reach.figures.to_end_m - (lead + mem.length_m)) < 1e-3, 'the reach is the lead and then the stem\'s own length');
  assert.ok(reach.text.includes(`from its bed (${lead.toFixed(1)} m of lead, then ${mem.length_m.toFixed(1)} m tied to ${mem.along})`), reach.text);
});

test('a mistyped name is no, about the plant, with the nearest names the library holds, and nothing else is asked of it', () => {
  const f = copyOfRelease((s) => ({ ...s, plants: s.plants.map((p) => (p.id === 'PL.A' ? { ...p, taxon: 'salix-albaa' } : p)) }));
  made.push(f);
  const out2 = run(f);
  const n = one(out2, 'plants.taxon', 'PL.A');
  assert.equal(n.says, 'no');
  assert.match(n.text, /the plant library holds no plant called "salix-albaa"\. The nearest names it holds: salix-alba/i);
  assert.ok(n.moves.some((mv) => mv.taxon === 'salix-alba'));
  assert.ok(!out2.notes.some((x) => x.check !== 'plants.taxon' && x.about.includes('LM.A') && x.check !== 'bond.join'), 'nothing asked of its stem');
  assert.equal(one(out2, 'bond.join', 'BD.1').says, 'unknown');
  assert.ok(!('LM.A' in out2.stems) && 'LM.B' in out2.stems);
});

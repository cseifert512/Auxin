// node --test drawings-in-code/table/
//
// What the planting gives back, run as the table runs it, on copies of releases/crossed-willows-v1 made in a
// temporary folder (the release is only read). Every expected month and figure is read from the plant library's
// own files here, never written as a number about a plant.

import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { after, test } from 'node:test';
import { fileURLToPath } from 'node:url';

import { CALENDAR, CARBON, WILDLIFE, during, monthRuns } from './gives.mjs';
import { speak as plantsSpeak } from './plants.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const voice = join(here, 'gives.mjs');
const release = resolve(here, '../../releases/crossed-willows-v1');
const horti = resolve(process.env.HORTI_DIR ?? resolve(here, '../../Horti-code-ture'));
const json = (file) => JSON.parse(readFileSync(file, 'utf8'));
const taxon = (id) => json(join(horti, 'species', id, 'taxon.json'));
const observations = (id) => json(join(horti, 'species', id, 'observations.json')).observations;
const made = [];
after(() => {
  for (const f of made) rmSync(f, { recursive: true, force: true });
});

function folderWith(edit = () => {}) {
  const folder = mkdtempSync(join(tmpdir(), 'gives-voice-'));
  made.push(folder);
  const s = json(join(release, 'structure.json'));
  const t = json(join(release, 'centrelines.json'));
  edit(s, t);
  writeFileSync(join(folder, 'structure.json'), `${JSON.stringify(s, null, 1)}\n`);
  writeFileSync(join(folder, 'centrelines.json'), `${JSON.stringify(t, null, 1)}\n`);
  return folder;
}
function run(folder) {
  const r = spawnSync(process.execPath, [voice, folder], { encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  const lines = r.stdout.trim().split('\n');
  assert.equal(lines.length, 1, 'one line on stdout');
  return JSON.parse(lines[0]);
}
const noteOf = (out, check) => out.notes.filter((n) => n.check === check);
// the trained stems' carbon, apart from the timber's and the untrained plants' notes
const stemCarbon = (out) => noteOf(out, CARBON).filter((n) => !n.about.includes('timber') && !/not trained along the timber hold/.test(n.text));
const asTaxon = (id, which = null) => (s) => {
  for (const p of s.plants) if (!which || which.includes(p.id)) p.taxon = id;
};

test('gives: the willows\' calendar is one measure about the whole planting, with the months the library gives, and no word of praise', () => {
  const out = run(folderWith());
  const [n] = noteOf(out, CALENDAR);
  assert.equal(noteOf(out, CALENDAR).length, 1);
  assert.equal(n.says, 'fine');
  assert.equal(n.measure, true);
  assert.deepEqual(n.about, ['PL.A', 'PL.B']);
  const fm = taxon('salix-alba').flowering.monthsUK.value;
  const none = [...Array(12).keys()].map((i) => i + 1).filter((m) => !fm.includes(m));
  assert.deepEqual(n.figures.months_nothing_in_flower, none);
  assert.equal(n.figures.flower, [...Array(12).keys()].map((i) => (fm.includes(i + 1) ? 'F' : '.')).join(''));
  assert.ok(n.text.includes(`Nothing is in flower ${during(none)}.`), n.text);
  assert.match(n.text, /leaf months are guesses/);
  assert.ok(Array.isArray(n.figures.months_nothing_in_leaf), 'no evergreen: the months with nothing in leaf are named');
  assert.deepEqual(n.figures.months_in_flower, fm);
  assert.deepEqual(n.figures.months_flower_not_known, []);
  // which plant flowers when, as a field: each plant its kind's months, sorted; none replanted, none not known
  const sorted = [...fm].sort((a, b) => a - b);
  assert.deepEqual(n.figures.flowering_by_plant, { 'PL.A': sorted, 'PL.B': sorted });
  assert.deepEqual(n.figures.flowering_by_replanted_plant, {});
  assert.deepEqual(n.figures.flowering_not_known, []);
  assert.equal(n.figures.leaf_months_guessed, true);
  assert.deepEqual([...n.figures.months_nothing_in_leaf, ...n.figures.months_leaf_not_known].every((m) => n.figures.leaf[m - 1] !== 'L'), true);
  assert.equal(n.rows.length, 3);
  assert.equal(n.rows[0].trim(), 'J F M A M J J A S O N D');
  assert.ok(n.more.some((m) => /does not change with the years/.test(m)));
  assert.doesNotMatch(n.text, /good|poor|rich|lacks|only|sadly|well|excellent|weak/i);
  const flower = n.rests_on.find((r) => r.id === 'salix-alba.taxon.flowering.monthsUK');
  assert.equal(flower.status, 'book');
  assert.equal(n.rests_on.find((r) => r.id === 'salix-alba.model.phenology.leafFallDoy').status, 'guess');
});

test('gives: a kind whose flowering months the library lacks is named as not known, never counted as not flowering', () => {
  const lacking = 'alnus-glutinosa';
  assert.equal(taxon(lacking).flowering?.monthsUK?.value ?? null, null, 'the test needs a taxon with no flowering months');
  const out = run(folderWith(asTaxon(lacking, ['PL.B'])));
  const [n] = noteOf(out, CALENDAR);
  assert.ok(n.figures.not_known.includes(lacking));
  assert.ok(n.text.includes(`does not know when ${taxon(lacking).names.label} flowers`), n.text);
  // the months salix-alba does not flower in are now '?', not '.': alder might flower then
  assert.deepEqual(n.figures.months_nothing_in_flower, []);
  assert.ok(n.figures.flower.includes('?'));
  // a want reads the months not known apart from the months with nothing: here every month the willow is out of flower
  const fm = taxon('salix-alba').flowering.monthsUK.value;
  assert.deepEqual(n.figures.months_flower_not_known, [...Array(12).keys()].map((i) => i + 1).filter((m) => !fm.includes(m)));
  assert.deepEqual(n.figures.months_in_flower, fm);
});

test('gives: with an evergreen in the planting, every month is in leaf (the RHS) and no month is named as bare', () => {
  const ever = 'hedera-helix';
  assert.equal(taxon(ever).leafHabit.value, 'evergreen');
  const out = run(folderWith(asTaxon(ever, ['PL.B'])));
  const [n] = noteOf(out, CALENDAR);
  assert.equal(n.figures.leaf, 'LLLLLLLLLLLL');
  assert.deepEqual(n.figures.months_nothing_in_leaf, []);
  assert.deepEqual(n.figures.months_leaf_not_known, []);
});

test('gives: wildlife is unknown about the planting, naming what the library lacks, and lifts no loose phrase into an answer', () => {
  const out = run(folderWith(asTaxon('hedera-helix', ['PL.B'])));
  const [n] = noteOf(out, WILDLIFE);
  assert.equal(n.says, 'unknown');
  assert.deepEqual(n.rests_on, []);
  assert.match(n.more[0], /no field for value to wildlife/);
  assert.ok(n.more.some((m) => /a remark with no standing/.test(m) && m.includes(taxon('hedera-helix').palette.role)), 'ivy\'s own words quoted as a remark');
});

test('gives: carbon for the willows is unknown, naming the relative whose density alone the library holds, and the missing carbon share', () => {
  const out = run(folderWith());
  const notes = stemCarbon(out);
  assert.equal(notes.length, 1);
  const [n] = notes;
  assert.equal(n.says, 'unknown');
  const rel = observations('salix-alba').find((o) => o.quantity === 'basic_specific_gravity');
  assert.notEqual(rel.subject.relation, 'this_taxon');
  assert.ok(n.text.includes(rel.subject.name), n.text);
  assert.match(n.text, /share of dry wood that is carbon/);
  assert.equal(n.waits_on, 'library');
  assert.equal(noteOf(out, WILDLIFE)[0].waits_on, 'library');
  assert.equal(noteOf(out, WILDLIFE)[0].short, 'no figure for who else lives on it');
});

test('gives: with nothing trained, carbon is a measure (nothing was asked), never unknown; every open note says who answers it', () => {
  const out = run(folderWith((s) => { s.living_members = []; s.bonds = []; }));
  const [n] = stemCarbon(out);
  assert.equal(stemCarbon(out).length, 1);
  assert.equal(n.says, 'fine');
  assert.equal(n.measure, true);
  assert.equal(n.figures.trained_stems, 0);
  assert.equal(n.waits_on, undefined);
  assert.equal(out.checks.find((c) => c.id === CARBON).plants.unknown, noteOf(out, CARBON).filter((x) => x.says === 'unknown').length, 'the trained stems not counted as unknown: only the notes on the timber and the untrained plants are');
  for (const o of [out, run(folderWith()), run(folderWith(asTaxon('no-such-plant', ['PL.B'])))]) {
    for (const x of o.notes) if (x.says === 'no' || x.says === 'unknown') assert.ok(['growth', 'library', 'designer', 'site', 'engineer', 'maker'].includes(x.waits_on), `${x.check} says who answers it`);
    for (const x of o.notes) if (['no', 'costs', 'unknown'].includes(x.says)) assert.ok(typeof x.short === 'string' && x.short.split(/\s+/).length <= 8 && !/\d/.test(x.short), `${x.check} says its kind in at most eight words`);
  }
});

test('gives: a kind with a density of its own gets the dry mass of its trained stems by year, as a measure, and stops short of carbon', async () => {
  const own = 'salix-nigra';
  const g = observations(own).find((o) => o.quantity === 'basic_specific_gravity' && o.subject.relation === 'this_taxon');
  assert.ok(g, 'the test needs a taxon with its own density');
  const folder = folderWith(asTaxon(own));
  const out = run(folder);
  const notes = stemCarbon(out);
  assert.equal(notes.find((x) => !x.measure).says, 'unknown');
  const m = notes.find((x) => x.measure);
  assert.equal(m.says, 'fine');
  assert.match(m.text, /Not carbon/);
  assert.equal(m.rests_on[0].id, g.id);
  assert.ok(m.figures.dry_mass_by_phase.y0, 'planted: the stock gives the thickness');
  // the same figure worked out here, from the plants' voice's stems and each run's length
  const { stems } = await plantsSpeak(folder);
  const s = json(join(folder, 'structure.json'));
  for (const ph of s.phases) {
    let lo = 0;
    for (const mem of s.living_members) {
      const st = stems[mem.id][ph.id];
      if (st.low_mm === null) { lo = null; break; }
      let L = 0;
      for (let i = 1; i < mem.points_m.length; i++) L += Math.hypot(...mem.points_m[i].map((v, k) => v - mem.points_m[i - 1][k]));
      if (ph.year === 0) L = Math.min(L, s.plants.find((p) => p.id === mem.plant).stock.length_m);
      lo += g.value * 1000 * (Math.PI / 4) * (st.low_mm / 1000) ** 2 * L;
    }
    if (lo === null) {
      assert.equal(m.figures.dry_mass_by_phase[ph.id], null, `${ph.id}: no thickness, no figure`);
      continue;
    }
    assert.ok(Math.abs(m.figures.dry_mass_by_phase[ph.id].low_kg - lo) <= 0.05 + 1e-9, `${ph.id}: ${m.figures.dry_mass_by_phase[ph.id].low_kg} against ${lo}`);
  }
});

test('gives: the plants\' voice is worked out once and the library opened once, a kind with a density of its own and a place in the sun included', () => {
  const out = run(folderWith((s) => {
    asTaxon('salix-nigra')(s);
    s.site = { ...s.site, latitude_deg: 51.5 };
    s.places = [{ id: 'path', at: [0, -0.8], size: [7.5, 1.2], turned: 0, headroom_m: 2.2 }];
  }));
  assert.ok(stemCarbon(out).some((n) => n.measure && n.figures.dry_mass_by_phase), 'the test needs the stems read for carbon as well as for the account');
  assert.ok(noteOf(out, 'gives.shade').length, 'the test needs the sun asked');
  assert.deepEqual(out.work, { plants_speaks: 1, sun_speaks: 1, answers_read: 0, library_opens: 1 });
});

test('gives: the plants\' and the sun\'s answers kept for this very state and code are read, not worked out again, and it says the same either way', async () => {
  const { codeOf } = await import('./taxa.mjs');
  const folder = folderWith((s) => {
    asTaxon('salix-nigra')(s);
    s.site = { ...s.site, latitude_deg: 51.5 };
    s.places = [{ id: 'path', at: [0, -0.8], size: [7.5, 1.2], turned: 0, headroom_m: 2.2 }];
  });
  const same = (out) => JSON.stringify({ ...out, took_s: null, work: null });
  const worked = run(folder);
  // what the table writes beside the folder once a voice has answered (bower/voices.py collect)
  const keep = (id, code = codeOf(join(here, `${id}.mjs`))) => {
    const r = spawnSync(process.execPath, [join(here, `${id}.mjs`), folder], { encoding: 'utf8' });
    assert.equal(r.status, 0, r.stderr);
    const answer = JSON.parse(r.stdout);
    writeFileSync(join(folder, `voice.${id}.json`), `${JSON.stringify(answer, null, 1)}\n`);
    writeFileSync(join(folder, `voice.${id}.code.json`), JSON.stringify({ of: answer.of, code }));
  };
  keep('plants');
  keep('sun');
  const read = run(folder);
  assert.deepEqual(read.work, { plants_speaks: 0, sun_speaks: 0, answers_read: 2, library_opens: 1 });
  assert.equal(same(read), same(worked));
  // an answer asked with other code is not this code's answer: worked out again
  keep('plants', 'not this code');
  const again = run(folder);
  assert.deepEqual(again.work, { plants_speaks: 1, sun_speaks: 0, answers_read: 1, library_opens: 1 });
  assert.equal(same(again), same(worked));
  // nor is an answer of another state (the same structure written out another way is another state)
  const s = json(join(folder, 'structure.json'));
  writeFileSync(join(folder, 'structure.json'), `${JSON.stringify(s)}\n`);
  assert.deepEqual(run(folder).work, { plants_speaks: 1, sun_speaks: 1, answers_read: 0, library_opens: 1 });
});

test('gives: a plant the library does not hold is not known in leaf, flower or carbon', () => {
  const out = run(folderWith(asTaxon('salix-albaa', ['PL.B'])));
  const [cal] = noteOf(out, CALENDAR);
  assert.ok(cal.figures.not_known.includes('salix-albaa'));
  assert.ok(noteOf(out, CARBON).some((n) => n.about.includes('PL.B') && n.says === 'unknown' && /not in the library/.test(n.text)));
});

test('gives: never says costs or no, on any of these plantings', () => {
  for (const edit of [() => {}, asTaxon('salix-nigra'), asTaxon('hedera-helix', ['PL.B']), asTaxon('alnus-glutinosa')]) {
    const out = run(folderWith(edit));
    for (const n of out.notes) assert.ok(['fine', 'unknown'].includes(n.says), `${n.check} said ${n.says}`);
    for (const n of out.notes.filter((x) => x.says === 'fine')) assert.equal(n.measure, true);
  }
});

test('gives: months run over the new year as one stretch', () => {
  assert.equal(monthRuns([11, 12, 1, 2]), 'November to February');
  assert.equal(during([6]), 'in June');
  assert.equal(during([6, 8, 9]), 'in June and August to September');
});

test('gives: its answer is one the table can gather (bower/voices.py)', (t) => {
  const out = run(folderWith(asTaxon('salix-nigra')));
  const py = spawnSync('python', ['-c', 'import json,sys; from bower import voices; print(voices._out_of_shape("gives", json.load(sys.stdin)) or "ok")'], { cwd: resolve(here, '../../bower-blender'), input: JSON.stringify(out), encoding: 'utf8' });
  if (py.error) return t.skip('no python');
  assert.equal(py.stdout.trim(), 'ok', py.stderr);
});

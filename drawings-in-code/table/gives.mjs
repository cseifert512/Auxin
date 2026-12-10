#!/usr/bin/env node
// What the planting gives back, year by year: a voice at the table.
//
//   node drawings-in-code/table/gives.mjs <working folder>
//
// Three questions, each asked of the plant library (Horti-code-ture) and of nothing else:
//
//   gives.calendar   what is in leaf and in flower, month by month?
//   gives.wildlife   who else can live on it?
//   gives.carbon     how much carbon do the trained stems hold, by year?
//
// A giving-back question has no pass mark. Where the library knows, the note's word is `fine` and the note
// carries `"measure": true`: it measures and does not judge, and its text states what is there, never praise
// or warning. Where the library is silent, the word is `unknown`, and the note says which figure is missing.
// It never says costs or no.
//
// What the library holds, and so what is said:
//   - leaf habit (taxon.json leafHabit: evergreen, deciduous, semi_evergreen), the RHS's, published;
//   - months in flower (taxon.json flowering.monthsUK), the RHS's season words read as months, published;
//   - when leaves come and go (model.json phenology.leafFlushDoy, phenology.leafFallDoy), each a provisional
//     assumption of the library's: so every leaf month of a deciduous plant is a guess, and said to be one;
//   - no field on wildlife value of any kind (pollinators, food for larvae, fruit eaten): unknown;
//   - basic specific gravity (dry matter per green volume) of a few taxa's wood (observations.json); no
//     carbon share of dry wood for any taxon: carbon is unknown. Where a kind has a density of its own, the dry
//     mass of its trained stems is given by year, from the thickness the plants' voice gives each living member
//     at each phase (plants.mjs stems) and the length of its run, and nothing past that.
//   The timber's own carbon is the building side's, and is not asked here.
//
// It prints one JSON object on stdout, as bower-blender/bower/notes.py describes, and exits 0.

import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { STANDING, openLibrary, speak as plantsSpeak, state } from './plants.mjs';
import { voiceLine } from './taxa.mjs';

export const SCHEMA = 'bower.voice/1';
export const CALENDAR = 'gives.calendar';
export const WILDLIFE = 'gives.wildlife';
export const CARBON = 'gives.carbon';
export const ASKS = {
  [CALENDAR]: 'What is in leaf and in flower, month by month?',
  [WILDLIFE]: 'Who else can live on it?',
  [CARBON]: 'How much carbon do the trained stems hold, by year?',
};

const here = dirname(fileURLToPath(import.meta.url));
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
export const INITIALS = 'J F M A M J J A S O N D';
// The first and last day of each month in a year of 365 days: the calendar's, not a plant's.
const MONTH_START = [1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335];
const MONTH_END = [31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 365];
// Specific gravity is a weight per volume against water's: water's weight per volume, a unit figure.
const WATER_KG_PER_M3 = 1000;

const isNum = (x) => typeof x === 'number' && Number.isFinite(x);
const list = (xs, last = 'and') => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} ${last} ${xs.at(-1)}`);
const lowOf = (v) => (Array.isArray(v) ? v[0] : v);
const highOf = (v) => (Array.isArray(v) ? v.at(-1) : v);
const r1 = (x) => Math.round(x * 10) / 10;

/** Months as words, runs joined: [11,12,1,2] -> "November to February". */
export function monthRuns(months) {
  const set = new Set(months);
  if (set.size === 12) return 'every month';
  if (!set.size) return 'no month';
  const runs = [];
  let start = [...Array(12).keys()].map((i) => i + 1).find((m) => !set.has(m)); // start after a gap, so a run over the new year stays whole
  for (let k = 1; k <= 12; k++) {
    const m = ((start - 1 + k) % 12) + 1;
    if (!set.has(m)) continue;
    const prev = ((m + 10) % 12) + 1;
    if (set.has(prev) && runs.length) runs.at(-1).push(m);
    else runs.push([m]);
  }
  return list(runs.map((r) => (r.length === 1 ? MONTHS[r[0] - 1] : `${MONTHS[r[0] - 1]} to ${MONTHS[r.at(-1) - 1]}`)));
}

/** "from November to February", "in June", "in any month", "in June and from August to October". */
export function during(months) {
  if (months.length === 12) return 'in any month';
  const words = monthRuns(months);
  return words.includes(',') || words.includes(' and ') ? `in ${words}` : words.includes(' to ') ? `from ${words}` : `in ${words}`;
}

/** A figure the library holds, as a note cites it. */
function cite(id, s, extra = {}) {
  return { id, value: s.value ?? null, unit: s.unit ?? '', status: STANDING[s.status] ?? 'guess', their_status: s.status, read: false, ...(s.source ? { source: s.source } : {}), ...extra };
}

/**
 * One kind's year: for each month, its leaf ('L' in leaf all month, 'l' for part of it, '.' none, '?' not known)
 * and its flower ('F', '.', '?'), with what each rests on.
 */
export function kindYear(profile, model) {
  const habit = profile?.leafHabit?.value ?? null;
  const flush = model?.params?.['phenology.leafFlushDoy'];
  const fall = model?.params?.['phenology.leafFallDoy'];
  const fm = profile?.flowering?.monthsUK;
  const flowerKnown = Array.isArray(fm?.value) && fm.value.length > 0;
  const flower = MONTHS.map((_, i) => (flowerKnown ? (fm.value.includes(i + 1) ? 'F' : '.') : '?'));
  const haveDays = isNum(lowOf(flush?.value)) && isNum(highOf(fall?.value));
  const leaf = MONTHS.map((_, i) => {
    if (habit === 'evergreen') return 'L';
    if (!haveDays) return '?';
    const s = MONTH_START[i];
    const e = MONTH_END[i];
    const full = highOf(flush.value) <= s && lowOf(fall.value) >= e;
    const part = lowOf(flush.value) <= e && highOf(fall.value) >= s;
    if (full) return 'L';
    if (part) return 'l';
    return habit === 'deciduous' ? '.' : '?'; // a semi-evergreen's winter is not known from its days
  });
  const leafFrom = habit === 'evergreen' ? 'habit' : haveDays ? 'days' : 'none';
  return { habit, leaf, flower, flowerKnown, leafFrom, flush, fall, fm };
}

/** The whole planting's row from its kinds' rows: what any kind has; '?' where none is known to and one is not known. */
export function plantingRow(rows, mark) {
  return MONTHS.map((_, i) => {
    const at = rows.map((r) => r[i]);
    if (at.includes(mark)) return mark;
    if (mark === 'L' && at.includes('l')) return 'l';
    if (at.includes('?')) return '?';
    return '.';
  });
}

const rowText = (row) => row.join(' ');

/** Length of a polyline, metres. */
function lengthOf(points) {
  let L = 0;
  for (let i = 1; i < points.length; i++) L += Math.hypot(...points[i].map((v, k) => v - points[i - 1][k]));
  return L;
}

/** What the planting gives back, as one voice. */
export async function speak(folder, { library = null } = {}) {
  const began = performance.now();
  const of = state(folder);
  const structure = JSON.parse(readFileSync(resolve(folder, 'structure.json'), 'utf8'));
  const plants = (Array.isArray(structure.plants) ? structure.plants : []).filter((p) => p && typeof p.id === 'string');
  const members = (Array.isArray(structure.living_members) ? structure.living_members : []).filter((m) => m && typeof m.id === 'string');
  const phases = (Array.isArray(structure.phases) ? structure.phases : []).filter((p) => p && typeof p.id === 'string');
  const notes = [];
  const counts = { [CALENDAR]: zero(), [WILDLIFE]: zero(), [CARBON]: zero() };
  const book = {};
  const done = () => ({
    schema: SCHEMA,
    voice: 'gives',
    of,
    took_s: Math.round(performance.now() - began) / 1000,
    checks: [CALENDAR, WILDLIFE, CARBON].map((id) => ({ id, asks: ASKS[id], book: book[id] ?? 'the plant library (not asked: no plants)', plants: counts[id] })),
    notes,
    paint: {},
  });
  if (!plants.length) return done();

  const lib = library ?? (await openLibrary(process.env.HORTI_DIR ?? resolve(here, '../../Horti-code-ture')));
  const libBook = `the plant library at ${lib.dir}`;

  // the kinds in the planting, each with its plants
  const kinds = new Map();
  for (const p of plants) {
    const id = typeof p.taxon === 'string' ? p.taxon : null;
    const key = id ?? '(no taxon)';
    if (!kinds.has(key)) kinds.set(key, { id, plants: [], t: id ? lib.taxon(id) : { missing: 'The plant gives no taxon.' } });
    kinds.get(key).plants.push(p.id);
  }
  const held = [...kinds.values()].filter((k) => !k.t.missing && !k.t.absent);
  const notHeld = [...kinds.values()].filter((k) => k.t.missing || k.t.absent);
  const nameOf = (k) => k.t.profile?.names?.label ?? k.id ?? 'a plant with no taxon';

  // --- the calendar ---------------------------------------------------------------------
  book[CALENDAR] = `${libBook}: leaf habit and months in flower from each taxon.json (the RHS's), leaf days from each model.json`;
  {
    const years = held.map((k) => ({ k, y: kindYear(k.t.profile, k.t.model) }));
    const leafRow = plantingRow([...years.map(({ y }) => y.leaf), ...notHeld.map(() => Array(12).fill('?'))], 'L');
    const flowerRow = plantingRow([...years.map(({ y }) => y.flower), ...notHeld.map(() => Array(12).fill('?'))], 'F');
    const rows = [`        ${INITIALS}`, `leaf    ${rowText(leafRow)}`, `flower  ${rowText(flowerRow)}`];
    const anyEvergreen = years.some(({ y }) => y.habit === 'evergreen');
    const noFlower = flowerRow.map((c, i) => (c === '.' ? i + 1 : null)).filter(Boolean);
    const inFlower = flowerRow.map((c, i) => (c === 'F' ? i + 1 : null)).filter(Boolean);
    const noLeaf = leafRow.map((c, i) => (c === '.' ? i + 1 : null)).filter(Boolean);
    const flowerUnknown = [...years.filter(({ y }) => !y.flowerKnown).map(({ k }) => k), ...notHeld];
    const leafGuessed = years.filter(({ y }) => y.leafFrom === 'days');
    const leafUnknown = [...years.filter(({ y }) => y.leafFrom === 'none' || (y.habit !== 'evergreen' && y.habit !== 'deciduous')).map(({ k }) => k), ...notHeld];

    const said = [];
    said.push(inFlower.length ? `In flower ${during(inFlower)} (the RHS's months, published).` : 'No month is known to have anything in flower.');
    if (noFlower.length) said.push(`Nothing is in flower ${during(noFlower)}.`);
    if (leafGuessed.length) said.push(`The leaf months are guesses: the library's own provisional assumptions of when the leaves open and fall${anyEvergreen ? '; an evergreen is in leaf all year (the RHS)' : ''}.`);
    else if (anyEvergreen) said.push('In leaf all year: an evergreen is (the RHS).');
    if (!anyEvergreen && noLeaf.length) said.push(`By those guesses nothing is in leaf ${during(noLeaf)}.`);
    if (flowerUnknown.length) said.push(`The library does not know when ${list(flowerUnknown.map(nameOf))} ${flowerUnknown.length > 1 ? 'flower' : 'flowers'}; that is not counted as no flower.`);
    const sameEachYear = phases.length > 1 ? 'The planting does not change with the years as modelled, so this calendar holds for every phase.' : null;

    const more = [
      ...rows,
      'L in leaf all month, l in leaf for part of it, F in flower, . none, ? not known.',
      ...(sameEachYear ? [sameEachYear] : []),
      ...years.map(({ k, y }) => {
        const leafWords = y.habit === 'evergreen' ? 'evergreen (the RHS), in leaf all year' : y.leafFrom === 'days'
          ? `${y.habit === 'deciduous' ? 'deciduous (the RHS)' : `${String(y.habit).replace('_', '-')} (the RHS)`}; leaves taken to open on day ${lowOf(y.flush.value)}${highOf(y.flush.value) !== lowOf(y.flush.value) ? ` to ${highOf(y.flush.value)}` : ''} and fall on day ${lowOf(y.fall.value)}${highOf(y.fall.value) !== lowOf(y.fall.value) ? ` to ${highOf(y.fall.value)}` : ''} of the year, a guess`
            : `${y.habit ?? 'leaf habit not known'}; when its leaves come and go is not in the library`;
        const flowerWords = y.flowerKnown ? `in flower ${during(y.fm.value)} (the RHS, published)` : 'months in flower not known';
        return `${nameOf(k)} (${k.plants.join(', ')}): ${leafWords}; ${flowerWords}.  leaf ${rowText(y.leaf)}  flower ${rowText(y.flower)}`;
      }),
      ...notHeld.map((k) => `${nameOf(k)} (${k.plants.join(', ')}): not in the library, so neither leaf nor flower is known. ${k.t.missing ?? ''}`.trim()),
    ];
    const rests = [];
    for (const { k, y } of years) {
      if (y.habit) rests.push(cite(`${k.id}.taxon.leafHabit`, k.t.profile.leafHabit));
      if (y.flowerKnown) rests.push(cite(`${k.id}.taxon.flowering.monthsUK`, y.fm));
      if (y.leafFrom === 'days') {
        rests.push(cite(`${k.id}.model.phenology.leafFlushDoy`, y.flush));
        rests.push(cite(`${k.id}.model.phenology.leafFallDoy`, y.fall));
      }
    }
    const knowsSomething = years.length > 0 && (inFlower.length || noFlower.length || leafRow.some((c) => c !== '?'));
    const word = knowsSomething ? 'fine' : 'unknown';
    counts[CALENDAR][word] += plants.length;
    notes.push({
      check: CALENDAR,
      about: plants.map((p) => p.id),
      says: word,
      ...(word === 'fine' ? { measure: true } : { waits_on: 'library', short: 'the library knows neither leaf nor flower' }),
      text: knowsSomething ? said.join(' ') : 'The library knows neither leaf nor flower for anything in this planting.',
      more,
      rows,
      // for a want to read: months 1 to 12; a month not known is in neither the "nothing" list nor the "in" list
      figures: {
        leaf: leafRow.join(''),
        flower: flowerRow.join(''),
        months_in_flower: inFlower,
        months_nothing_in_flower: noFlower,
        months_flower_not_known: flowerRow.map((c, i) => (c === '?' ? i + 1 : null)).filter(Boolean),
        months_nothing_in_leaf: anyEvergreen ? [] : noLeaf,
        months_leaf_not_known: leafRow.map((c, i) => (c === '?' ? i + 1 : null)).filter(Boolean),
        leaf_months_guessed: leafGuessed.length > 0,
        not_known: [...new Set([...flowerUnknown, ...leafUnknown].map((k) => k.id))],
      },
      rests_on: rests,
    });
  }

  // --- wildlife ---------------------------------------------------------------------------
  book[WILDLIFE] = `${libBook}: no field on wildlife value in its taxon files`;
  {
    const remarks = [];
    for (const k of held) {
      const p = k.t.profile;
      for (const [where, text] of [['palette.role', p?.palette?.role], ['flowering.display', p?.flowering?.display]]) {
        if (typeof text === 'string' && /nectar|pollinat|berr|fruit|bird|bee\b|larva|caterpillar/i.test(text)) {
          remarks.push(`What the library happens to say of ${nameOf(k)} (${where}), a remark with no standing: "${text}"`);
        }
      }
    }
    counts[WILDLIFE].unknown += plants.length;
    notes.push({
      check: WILDLIFE,
      about: plants.map((p) => p.id),
      says: 'unknown',
      waits_on: 'library',
      short: 'no figure for who else lives on it',
      text: 'The library holds nothing on who else can live on these plants, so nothing is said.',
      more: [
        'Its taxon files have no field for value to wildlife: whether a plant is on a list of plants for pollinators (such as the RHS Plants for Pollinators), which insects feed on it as larvae, or whose food its fruit is. Each would have to be added to the library, sourced, before this can be answered.',
        ...remarks,
      ],
      figures: {},
      rests_on: [],
    });
  }

  // --- carbon -----------------------------------------------------------------------------
  book[CARBON] = `${libBook}: each taxon's own wood density (observations.json basic_specific_gravity); no carbon share of dry wood is held. The timber's own carbon is the building side's`;
  {
    const trainedPlants = new Set(members.map((m) => m.plant));
    const trainedKinds = [...kinds.values()].filter((k) => k.plants.some((id) => trainedPlants.has(id)));
    if (!trainedKinds.length) {
      // nothing was asked, so nothing is open: a measure (tallied apart, by its `measure` key), never unknown
      notes.push({ check: CARBON, about: plants.map((p) => p.id), says: 'fine', measure: true, text: 'Nothing is trained along the timber, so there is no trained stem whose wood to count.', more: [], figures: { trained_stems: 0 }, rests_on: [] });
    }
    let stems = null;
    for (const k of trainedKinds) {
      const theirs = k.plants.filter((id) => trainedPlants.has(id));
      const obs = k.id && !k.t.missing && !k.t.absent ? lib.observations(k.id).list : [];
      const sg = obs.filter((o) => o.quantity === 'basic_specific_gravity' && isNum(lowOf(o.value)));
      const own = sg.filter((o) => o.subject?.relation === 'this_taxon');
      const relatives = sg.filter((o) => o.subject?.relation !== 'this_taxon');
      const lacks = [];
      if (k.t.missing || k.t.absent) lacks.push(`${nameOf(k)} is not in the library`);
      else if (!own.length) lacks.push(relatives.length ? `a density of ${nameOf(k)}'s own wood (it holds only a relative's, of ${list(relatives.map((o) => o.subject.name))}, which is not this plant's)` : `a density of ${nameOf(k)}'s own wood`);
      lacks.push('the share of dry wood that is carbon, which the library holds for no plant');
      counts[CARBON].unknown += theirs.length;
      notes.push({
        check: CARBON,
        about: theirs,
        says: 'unknown',
        waits_on: 'library',
        short: 'no figure for the carbon in its wood',
        text: `How much carbon the trained stems of ${nameOf(k)} hold is not known. The library lacks ${lacks.length > 1 ? `${lacks.length === 2 ? 'two' : lacks.length} things: ` : ''}${lacks.join('; and ')}.`,
        more: relatives.map((o) => `A relative's figure, not used: ${o.subject.name}, basic specific gravity ${o.value} (${o.source ?? 'no source'}).`),
        figures: {},
        rests_on: relatives.map((o) => cite(o.id, o, { relation: o.subject.relation })),
      });
      if (!own.length) continue;

      // a density of its own: the dry mass of each trained stem, by year, and nothing past that
      stems ??= (await plantsSpeak(folder, lib)).stems ?? {};
      const g = own[0];
      const byPhase = {};
      const lines = [];
      for (const ph of phases) {
        let lo = 0;
        let hi = 0;
        let missing = false;
        const froms = new Set();
        for (const m of members.filter((x) => theirs.includes(x.plant))) {
          const s = stems[m.id]?.[ph.id];
          const run = Array.isArray(m.points_m) ? lengthOf(m.points_m) : null;
          // planted, a stem is as long as the stock bought, where that is shorter than its run; after, it is taken to fill its run
          const stock = plants.find((p) => p.id === m.plant)?.stock?.length_m;
          const L = ph.year === 0 && isNum(stock) && isNum(run) ? Math.min(run, stock) : run;
          if (!s || !isNum(s.low_mm) || !isNum(s.high_mm) || !isNum(L)) { missing = true; continue; }
          froms.add(s.from);
          const area = (d) => (Math.PI / 4) * (d / 1000) ** 2;
          lo += lowOf(g.value) * WATER_KG_PER_M3 * area(s.low_mm) * L;
          hi += highOf(g.value) * WATER_KG_PER_M3 * area(s.high_mm) * L;
        }
        byPhase[ph.id] = missing ? null : { low_kg: r1(lo), high_kg: r1(hi), thickness_from: [...froms] };
        lines.push(missing ? `${ph.name ?? ph.id}: not known (a stem's thickness is not known at this phase).` : `${ph.name ?? ph.id}: ${r1(lo) === r1(hi) ? r1(lo) : `${r1(lo)} to ${r1(hi)}`} kg of dry wood.`);
      }
      counts[CARBON].fine += 0; // the measure is tallied apart, by its `measure` key
      notes.push({
        check: CARBON,
        about: theirs,
        says: 'fine',
        measure: true,
        text: `The trained stems of ${nameOf(k)} hold this much dry wood, by year: ${lines.join(' ')} Not carbon: the library holds no carbon share of dry wood.`,
        more: [
          `From the basic specific gravity of ${nameOf(k)}'s own wood, ${g.value} (dry weight per green volume; ${g.source ?? 'no source'}), the thickness the plants' voice gives each living member at its foot at each phase (living.thick, its stems), and the length of each run.`,
          'Each stem is taken as a round rod of its foot\'s thickness all along: a choice of this voice; a stem that tapers holds less. Planted, it is as long as the stock bought (or its run, if shorter); later it is taken to fill its run, which is how far living.reach says it is led, not a figure of growth.',
        ],
        figures: { dry_mass_by_phase: byPhase },
        rests_on: [cite(g.id, g, { read: g.read === true })],
      });
    }
  }
  return done();
}

function zero() {
  return { fine: 0, costs: 0, no: 0, unknown: 0 };
}

// --- run as a command ----------------------------------------------------------------------

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const folder = process.argv[2];
  if (!folder || process.argv.length > 3) {
    process.stderr.write('usage: node drawings-in-code/table/gives.mjs <working folder>\n');
    process.exit(2);
  }
  try {
    const out = await speak(resolve(folder));
    process.stdout.write(voiceLine(out)); // every character past ASCII escaped: any reader decodes it
  } catch (error) {
    process.stderr.write(`gives: ${error.message}\n`);
    process.exit(1);
  }
}

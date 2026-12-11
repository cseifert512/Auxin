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
//   The timber's carbon is said too: its volume, the building book's density, and about half of dry wood's mass
//   (our figure, account.mjs): a ceiling, as the timber's moisture is not held.
//
// It prints one JSON object on stdout, as bower-blender/bower/notes.py describes, and exits 0.

import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { facesOf, timberVolume, wallShares, BEFORE_FACE_M, CARBON_SHARE_OF_DRY_WOOD, EXPECTS, heldParam } from './account.mjs';
import { GROW_COMMAND, OPENED, STANDING, growCommand, grownFileOf, kindName, grownRun, openLibrary, speak as plantsSpeak, state } from './plants.mjs';
import { speak as sunSpeak } from './sun.mjs';
import { keptAnswer, replantedOf, voiceLine, withKinds } from './taxa.mjs';

export const SCHEMA = 'bower.voice/1';
export const CALENDAR = 'gives.calendar';
export const WILDLIFE = 'gives.wildlife';
export const CARBON = 'gives.carbon';
export const LEAF = 'gives.leaf';
export const SHADE = 'gives.shade';
export const WALL = 'gives.wall';
export const WATER = 'gives.water';
export const ACCOUNT = 'gives.account';
export const ASKS = {
  [CALENDAR]: 'What is in leaf and in flower, month by month?',
  [WILDLIFE]: 'Who else can live on it?',
  [CARBON]: 'How much carbon do the timber and the plants hold, by year?',
  [LEAF]: 'How much leaf does the cover make, facing out, by year?',
  [SHADE]: 'How much shade does the timber cast on each place, and what does the cover add?',
  [WALL]: 'How much of each wall a planting stands before does the cover stand in front of, by year?',
  [WATER]: 'How much water do the leaves move?',
  [ACCOUNT]: 'What does the design give back, year by year?',
};
const ALL = [ACCOUNT, LEAF, SHADE, WALL, CARBON, WATER, CALENDAR, WILDLIFE];
// The building's book of standing figures. It is not in the public repository, so where it is absent the timber's
// mass is said to be unknown. BOWER_STANDING_BOOK_DIR names another folder for it, as bower/standing.py reads it
// (tests point it at a book of their own); read when asked, not when loaded.
const BOOK_DIR_VARIABLE = 'BOWER_STANDING_BOOK_DIR';
const bookPath = () => resolve(process.env[BOOK_DIR_VARIABLE] || resolve(dirname(fileURLToPath(import.meta.url)), '../../bower-blender/book'), 'standing.json');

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
export function kindYear(profile, model, { annualPlantingDay = null } = {}) {
  const fm = profile?.flowering?.monthsUK;
  const flowerKnown = Array.isArray(fm?.value) && fm.value.length > 0;
  const flower = MONTHS.map((_, i) => (flowerKnown ? (fm.value.includes(i + 1) ? 'F' : '.') : '?'));
  const fall = model?.params?.['phenology.leafFallDoy'];
  // a kind put in new each year (taxa.mjs replantedOf) is in leaf only from the day the simulator plants it to its leaf
  // fall, whatever its habit where it stands (a habit that never shows through a UK winter outdoors)
  const stands = replantedOf(profile);
  if (stands.replanted === true) {
    const m = /^(\d\d)-(\d\d)$/.exec(annualPlantingDay ?? '');
    const plantedDoy = m ? MONTH_START[Number(m[1]) - 1] + Number(m[2]) - 1 : null;
    const haveFall = isNum(lowOf(fall?.value)) && isNum(highOf(fall?.value));
    const leaf = MONTHS.map((_, i) => {
      if (plantedDoy === null || !haveFall) return '?';
      const s = MONTH_START[i];
      const e = MONTH_END[i];
      if (plantedDoy <= s && lowOf(fall.value) >= e) return 'L';
      if (plantedDoy <= e && highOf(fall.value) >= s) return 'l';
      return '.';
    });
    return { habit: 'replanted', replanted: stands, plantedDay: annualPlantingDay, plantedDoy, leaf, flower, flowerKnown, leafFrom: plantedDoy !== null && haveFall ? 'planted' : 'none', flush: null, fall, fm };
  }
  const habit = profile?.leafHabit?.value ?? null;
  const flush = model?.params?.['phenology.leafFlushDoy'];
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
export async function speak(folder, { library = null, grown = null } = {}) {
  const began = performance.now();
  const of = state(folder);
  const structure = JSON.parse(readFileSync(resolve(folder, 'structure.json'), 'utf8'));
  const plants = (Array.isArray(structure.plants) ? structure.plants : []).filter((p) => p && typeof p.id === 'string');
  const members = (Array.isArray(structure.living_members) ? structure.living_members : []).filter((m) => m && typeof m.id === 'string');
  const phases = (Array.isArray(structure.phases) ? structure.phases : []).filter((p) => p && typeof p.id === 'string');
  const notes = [];
  const counts = Object.fromEntries(ALL.map((id) => [id, zero()]));
  const book = {};
  // the work the answer took, counted: the plants' and the sun's voices worked out here, their kept answers read
  // instead (keptAnswer), and the library opened by this answer
  const opensBefore = OPENED.libraries;
  const work = { plants_speaks: 0, sun_speaks: 0, answers_read: 0, library_opens: 0 };
  const done = () => ({
    schema: SCHEMA,
    voice: 'gives',
    of,
    took_s: Math.round(performance.now() - began) / 1000,
    checks: (plants.length ? ALL : [CALENDAR, WILDLIFE, CARBON]).map((id) => ({ id, asks: ASKS[id], book: book[id] ?? 'the plant library (not asked: no plants)', plants: counts[id] })),
    notes: withKinds(notes),
    paint: {},
    work: { ...work, library_opens: OPENED.libraries - opensBefore },
  });
  if (!plants.length) return done();

  const lib = library ?? (await openLibrary(process.env.HORTI_DIR ?? resolve(here, '../../Horti-code-ture')));
  const libBook = `the plant library at ${lib.dir}`;
  // what the plants' and the sun's voices say of this very state: the answer the table keeps beside the folder, where
  // it is of this state and of the code there now, else worked out here, once, on the library already open
  let plantsSaid = null;
  const plantsAnswer = () => (plantsSaid ??= (() => {
    const kept = keptAnswer(folder, 'plants', of, lib.dir);
    if (kept) {
      work.answers_read += 1;
      return Promise.resolve(kept);
    }
    work.plants_speaks += 1;
    return plantsSpeak(folder, lib);
  })());
  const sunAnswer = () => {
    const kept = keptAnswer(folder, 'sun', of, lib.dir);
    if (kept) {
      work.answers_read += 1;
      return Promise.resolve(kept);
    }
    work.sun_speaks += 1;
    return sunSpeak(folder, { library: lib });
  };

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
    const years = held.map((k) => ({ k, y: kindYear(k.t.profile, k.t.model, { annualPlantingDay: lib?.annualPlantingDay ?? null }) }));
    const leafRow = plantingRow([...years.map(({ y }) => y.leaf), ...notHeld.map(() => Array(12).fill('?'))], 'L');
    const flowerRow = plantingRow([...years.map(({ y }) => y.flower), ...notHeld.map(() => Array(12).fill('?'))], 'F');
    const rows = [`        ${INITIALS}`, `leaf    ${rowText(leafRow)}`, `flower  ${rowText(flowerRow)}`];
    const anyEvergreen = years.some(({ y }) => y.habit === 'evergreen');
    const noFlower = flowerRow.map((c, i) => (c === '.' ? i + 1 : null)).filter(Boolean);
    const inFlower = flowerRow.map((c, i) => (c === 'F' ? i + 1 : null)).filter(Boolean);
    const noLeaf = leafRow.map((c, i) => (c === '.' ? i + 1 : null)).filter(Boolean);
    const flowerUnknown = [...years.filter(({ y }) => !y.flowerKnown).map(({ k }) => k), ...notHeld];
    const leafGuessed = years.filter(({ y }) => y.leafFrom === 'days');
    const leafUnknown = [...years.filter(({ y }) => y.leafFrom === 'none' || (y.habit !== 'evergreen' && y.habit !== 'deciduous' && y.habit !== 'replanted')).map(({ k }) => k), ...notHeld];
    // a kind put in new each year: in leaf from the simulator's planting day to its leaf fall, a provisional guess
    const dayWords = (d) => { const m = /^(\d\d)-(\d\d)$/.exec(d ?? ''); return m ? `${Number(m[2])} ${MONTHS[Number(m[1]) - 1]}` : 'a day not said'; };
    const fallWords = (f) => `day ${lowOf(f.value)}${highOf(f.value) !== lowOf(f.value) ? ` to ${highOf(f.value)}` : ''} of the year (phenology.leafFallDoy, ${f.status === 'provisional_design_assumption' ? "the library's provisional guess" : STANDING[f.status] ?? 'its standing not said'})`;
    const annualWords = ({ k, y }) => (y.leafFrom === 'planted'
      ? `${nameOf(k)} (${k.plants.join(', ')}) is put in new each year, so it is in leaf only from its planting on ${dayWords(y.plantedDay)} (the simulator's planting day for a kind replanted each year) to its leaf fall, ${fallWords(y.fall)}, in each year it is put in, and none of it is there in winter`
      : `${nameOf(k)} (${k.plants.join(', ')}) is put in new each year, and ${y.plantedDoy === null ? "the simulator's planting day for it could not be read" : 'the library gives no leaf-fall day for it'}, so its leaf months are not known`);

    const said = [];
    said.push(inFlower.length ? `In flower ${during(inFlower)} (the RHS's months, published).` : 'No month is known to have anything in flower.');
    if (noFlower.length) said.push(`Nothing is in flower ${during(noFlower)}.`);
    if (leafGuessed.length) said.push(`The leaf months are guesses: the library's own provisional assumptions of when the leaves open and fall${anyEvergreen ? '; an evergreen is in leaf all year (the RHS)' : ''}.`);
    else if (anyEvergreen) said.push('In leaf all year: an evergreen is (the RHS).');
    for (const x of years.filter(({ y }) => y.habit === 'replanted')) said.push(`${annualWords(x)}.`);
    if (!anyEvergreen && noLeaf.length) said.push(`By those guesses nothing is in leaf ${during(noLeaf)}.`);
    if (flowerUnknown.length) said.push(`The library does not know when ${list(flowerUnknown.map(nameOf))} ${flowerUnknown.length > 1 ? 'flower' : 'flowers'}; that is not counted as no flower.`);
    const sameEachYear = phases.length > 1 ? 'The planting does not change with the years as modelled, so this calendar holds for every phase.' : null;

    const more = [
      ...rows,
      'L in leaf all month, l in leaf for part of it, F in flower, . none, ? not known.',
      ...(sameEachYear ? [sameEachYear] : []),
      ...years.map(({ k, y }) => {
        if (y.habit === 'replanted') return `${annualWords({ k, y })}; ${y.flowerKnown ? `in flower ${during(y.fm.value)} (the RHS, published)` : 'months in flower not known'}.  leaf ${rowText(y.leaf)}  flower ${rowText(y.flower)}`;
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
      if (y.habit && y.habit !== 'replanted') rests.push(cite(`${k.id}.taxon.leafHabit`, k.t.profile.leafHabit));
      if (y.flowerKnown) rests.push(cite(`${k.id}.taxon.flowering.monthsUK`, y.fm));
      if (y.leafFrom === 'planted') rests.push(cite(`${k.id}.model.phenology.leafFallDoy`, y.fall));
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
      about: plants.map((p) => p.id), group: 'planting',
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
        // the fact a want of named months reads, plant by plant (months 1 to 12, the RHS's): what stands; a kind put in
        // new each year under its own key, flowering in each year it is put in; a plant whose kind's record gives no months
        flowering_by_plant: Object.fromEntries(years.filter(({ y }) => y.flowerKnown && y.habit !== 'replanted').flatMap(({ k, y }) => k.plants.map((pid) => [pid, [...y.fm.value].sort((a, b) => a - b)]))),
        flowering_by_replanted_plant: Object.fromEntries(years.filter(({ y }) => y.flowerKnown && y.habit === 'replanted').flatMap(({ k, y }) => k.plants.map((pid) => [pid, [...y.fm.value].sort((a, b) => a - b)]))),
        flowering_not_known: [...years.filter(({ y }) => !y.flowerKnown).flatMap(({ k }) => k.plants), ...notHeld.flatMap((k) => k.plants)],
      },
      rests_on: rests,
    });
  }

  // --- wildlife ---------------------------------------------------------------------------
  book[WILDLIFE] = `${libBook}: each taxon.json's ${EXPECTS.wildlife}, beside palette.role (its value to wildlife)`;
  const wildOf = (k) => k.t.profile?.[EXPECTS.wildlife] ?? k.t.profile?.palette?.[EXPECTS.wildlife] ?? null;
  if (held.length && !notHeld.length && held.every((k) => wildOf(k) !== null)) {
    const shown = (w) => (w && typeof w === 'object' && 'value' in w ? `${typeof w.value === 'string' ? w.value : JSON.stringify(w.value)} (${STANDING[w.status] ?? 'its standing not said'})` : typeof w === 'string' ? `${w} (its standing not said)` : `${JSON.stringify(w)} (its standing not said)`);
    notes.push({ check: WILDLIFE, about: plants.map((p) => p.id), group: 'planting', says: 'fine', measure: true, text: `What the library holds on who else can live on these plants: ${held.map((k) => `${nameOf(k)}, ${shown(wildOf(k))}`).join('; ')}.`, more: [], figures: { [EXPECTS.wildlife]: Object.fromEntries(held.map((k) => [k.id, wildOf(k)])) }, rests_on: held.filter((k) => wildOf(k)?.status).map((k) => cite(`${k.id}.taxon.${EXPECTS.wildlife}`, wildOf(k))) });
  } else {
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
      about: plants.map((p) => p.id), group: 'planting',
      says: 'unknown',
      waits_on: 'library',
      short: 'no figure for who else lives on it',
      missing: [EXPECTS.wildlife],
      text: `The library holds nothing on who else can live on ${held.some((k) => wildOf(k) !== null) ? list(held.filter((k) => wildOf(k) === null).map(nameOf)) : 'these plants'}, so nothing is said (${EXPECTS.wildlife} in taxon.json, beside palette.role: its value to wildlife).`,
      more: [
        `Its taxon files have no field for value to wildlife: whether a plant is on a list of plants for pollinators (such as the RHS Plants for Pollinators), which insects feed on it as larvae, or whose food its fruit is (${EXPECTS.wildlife} in taxon.json, beside palette.role).`,
        ...remarks,
      ],
      figures: {},
      rests_on: [],
    });
  }

  // --- carbon -----------------------------------------------------------------------------
  book[CARBON] = `${libBook}: each taxon's own wood density (model.json ${EXPECTS.density}: kg of dry wood for each m3 green; or observations.json basic_specific_gravity); a grown run's foot by year (${GROW_COMMAND}, feet); about half of dry wood's mass carbon (ours, account.mjs); the timber's volume and the building book's density`;
  {
    const trainedPlants = new Set(members.map((m) => m.plant));
    const trainedKinds = [...kinds.values()].filter((k) => k.plants.some((id) => trainedPlants.has(id)));
    if (!trainedKinds.length) {
      // nothing was asked, so nothing is open: a measure (tallied apart, by its `measure` key), never unknown
      notes.push({ check: CARBON, about: plants.map((p) => p.id), group: 'planting', says: 'fine', measure: true, text: 'Nothing is trained along the timber, so there is no trained stem whose wood to count.', more: [], figures: { trained_stems: 0 }, rests_on: [] });
    }
    let stems = null;
    for (const k of trainedKinds) {
      const theirs = k.plants.filter((id) => trainedPlants.has(id));
      const obs = k.id && !k.t.missing && !k.t.absent ? lib.observations(k.id).list : [];
      const sg = obs.filter((o) => o.quantity === 'basic_specific_gravity' && isNum(lowOf(o.value)));
      const own = sg.filter((o) => o.subject?.relation === 'this_taxon');
      const relatives = sg.filter((o) => o.subject?.relation !== 'this_taxon');
      const param = k.t.missing || k.t.absent ? null : heldParam(k.t, EXPECTS.density);
      const lacks = [];
      if (k.t.missing || k.t.absent) lacks.push(`${nameOf(k)} is not in the library`);
      else if (!own.length && !param) lacks.push(relatives.length ? `a density of ${nameOf(k)}'s own wood (it holds only a relative's, of ${list(relatives.map((o) => o.subject.name))}, which is not this plant's)` : `a density of ${nameOf(k)}'s own wood (${EXPECTS.density}: kg of dry wood for each m3 green)`);
      lacks.push('the share of dry wood that is carbon, which the library holds for no plant');
      const lacksNames = [...(!k.t.missing && !k.t.absent && !own.length && !param ? [EXPECTS.density] : []), CARBON_SHARE_OF_DRY_WOOD.id];
      counts[CARBON].unknown += theirs.length;
      notes.push({
        check: CARBON,
        about: theirs,
        group: `kind:${k.id}`,
        says: 'unknown',
        waits_on: 'library',
        missing: lacksNames,
        short: 'no figure for the carbon in its wood',
        text: `How much carbon the trained stems of ${nameOf(k)} hold is not known. The library lacks ${lacks.length > 1 ? `${lacks.length === 2 ? 'two' : lacks.length} things: ` : ''}${lacks.join('; and ')}.`,
        more: relatives.map((o) => `A relative's figure, not used: ${o.subject.name}, basic specific gravity ${o.value} (${o.source ?? 'no source'}).`),
        figures: {},
        rests_on: relatives.map((o) => cite(o.id, o, { relation: o.subject.relation })),
      });
      if (!own.length && !param) continue;

      // a density of its own: the dry mass of each trained stem, by year, and nothing past that
      stems ??= (await plantsAnswer()).stems ?? {};
      const g = own[0];
      // kg of dry wood for each m3 green: the library's own figure under its expected name, else the specific gravity times water
      const dLow = param ? lowOf(param.value) : lowOf(g.value) * WATER_KG_PER_M3;
      const dHigh = param ? highOf(param.value) : highOf(g.value) * WATER_KG_PER_M3;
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
          lo += dLow * area(s.low_mm) * L;
          hi += dHigh * area(s.high_mm) * L;
        }
        byPhase[ph.id] = missing ? null : { low_kg: r1(lo), high_kg: r1(hi), thickness_from: [...froms] };
        lines.push(missing ? `${ph.name ?? ph.id}: not known (a stem's thickness is not known at this phase).` : `${ph.name ?? ph.id}: ${r1(lo) === r1(hi) ? r1(lo) : `${r1(lo)} to ${r1(hi)}`} kg of dry wood.`);
      }
      counts[CARBON].fine += 0; // the measure is tallied apart, by its `measure` key
      notes.push({
        check: CARBON,
        about: theirs,
        group: `kind:${k.id}`,
        says: 'fine',
        measure: true,
        text: `The trained stems of ${nameOf(k)} hold this much dry wood, by year: ${lines.join(' ')} Not carbon: the library holds no carbon share of dry wood.`,
        more: [
          `From ${param ? `the basic density of ${nameOf(k)}'s own wood, ${param.value} kg/m3 (${EXPECTS.density}; ${param.source ?? 'no source'})` : `the basic specific gravity of ${nameOf(k)}'s own wood, ${g.value} (dry weight per green volume; ${g.source ?? 'no source'})`}, the thickness the plants' voice gives each living member at its foot at each phase (living.thick, its stems), and the length of each run.`,
          'Each stem is taken as a round rod of its foot\'s thickness all along: a choice of this voice; a stem that tapers holds less. Planted, it is as long as the stock bought (or its run, if shorter); later it is taken to fill its run, which is how far living.reach says it is led, not a figure of growth.',
        ],
        figures: { dry_mass_by_phase: byPhase },
        rests_on: [param ? cite(`${k.id}.model.${EXPECTS.density}`, param) : cite(g.id, g, { read: g.read === true })],
      });
    }
  }
  await account();
  return done();

  /** The rest of the account: leaf, shade, a wall covered, the timber's carbon, water, and the whole in a few lines. */
  async function account() {
    const pv = await plantsAnswer();
    const lines = []; // [phrase for the account]
    const say = (check, about, found) => {
      notes.push({ check, about, ...found });
      counts[check][found.measure ? 'fine' : found.says] += found.measure ? 0 : 1;
    };
    const band = (a, b, unit) => (a === b ? `${a} ${unit}` : `${a} to ${b} ${unit}`);
    const last = phases.at(-1);
    // a kind put in new each year stands at no year's end, so the figures by year (what stands, as cover reads it) count
    // it 0; its one season is said BESIDE them, never added in (plants.cover figures.summer: m of its route, at the
    // season's end). No note here reads the cover at midsummer (the timber's midsummer shade counts no plant), so none
    // needs "little of it by midsummer".
    const summerOf = new Map();
    for (const n of pv.notes.filter((x) => x.check === 'plants.cover' && x.figures?.replanted && x.figures?.summer)) if (!summerOf.has(n.about[0])) summerOf.set(n.about[0], n.figures.summer);
    const kindOfPlant = new Map(held.flatMap((k) => k.plants.map((id) => [id, k])));
    const summerBeside = (ids) => {
      const each = [...summerOf].filter(([id]) => !ids || ids.includes(id)).map(([id, s]) => {
        const k = kindOfPlant.get(id);
        const st = replantedOf(k?.t?.profile);
        const when = st.months?.length ? `every ${st.months.map((x) => MONTHS[x - 1]).join(' or ')}` : 'every year';
        return `each summer ${id} (${k?.t?.profile ? kindName(k.t) : 'a kind'}, put in new ${when}) adds up to ${band(s.slow_m, s.fast_m, 'm')} of cover on its route by the season's end, none in winter`;
      });
      return each.length ? ` Not in these figures, which are what stands at each year's end: ${list(each)}.` : '';
    };

    // LEAF: the plants' own measure
    book[LEAF] = "the plants' voice (plants.leaf_area), from plants.cover";
    const leaf = pv.notes.find((n) => n.check === 'plants.leaf_area');
    const restById = new Map(pv.notes.filter((n) => n.check === 'plants.cover').flatMap((n) => n.rests_on ?? []).map((r) => [r.id, r]));
    if (leaf) {
      const leafRests = leaf.figures.rests_on.map((id) => restById.get(id) ?? { id, status: 'guess', read: false });
      const guesses = leafRests.filter((r) => r.status === 'guess').length;
      const rows = phases.map((ph) => `${ph.id} ${band(leaf.figures.by_phase[ph.id].slow_m2, leaf.figures.by_phase[ph.id].fast_m2, 'm2')}`);
      say(LEAF, leaf.about, { group: 'planting', says: 'fine', measure: true, waits_on: 'growth', short: 'leaf facing out, by year', text: `Leaf facing out, slow to fast growth: ${rows.join('; ')}. From plants.leaf_area: the furthest the library's growth figures allow, as broad as its side shoot and leaf figures, ${guesses} of the ${leafRests.length} of them guesses.${leaf.figures.not_counted.length ? ` ${leaf.figures.not_counted.join(', ')} not counted.` : ''}${summerBeside(null)}`, more: [leaf.text], figures: { by_phase: leaf.figures.by_phase, not_counted: leaf.figures.not_counted, ...(summerOf.size ? { summer: Object.fromEntries(summerOf) } : {}) }, rests_on: leafRests, moves: [] });
      if (last) lines.push(`Leaf facing out by ${last.name ?? last.id}: ${band(leaf.figures.by_phase[last.id].slow_m2, leaf.figures.by_phase[last.id].fast_m2, 'm2')} (a guess on the library's figures).`);
    }

    // SHADE: the timber's, from the sun voice; the cover's addition only as far as the library allows
    book[SHADE] = "the sun voice (sun.place), the library's light model";
    const sv = structure.site?.latitude_deg !== undefined && structure.site?.latitude_deg !== null ? await sunAnswer().catch(() => null) : null;
    const places = (sv?.notes ?? []).filter((n) => n.check === 'sun.place' && n.measure);
    for (const n of places) {
      const f = n.figures;
      const without = Math.round((f.possible_hours_midsummer - f.hours_midsummer) * 10) / 10;
      const byTimber = f.afternoon_shaded_by_timber ?? f.afternoon_shaded_share;
      say(SHADE, n.about, { says: 'fine', measure: true, short: 'shade the timber casts on a place', text: `${n.about[0]}: ${without} h of the ${f.possible_hours_midsummer} h of a clear midsummer day without direct sun at its middle, ${f.sit_m} m up; the timber shades ${Math.round(byTimber * 100)}% of the afternoon (noon to six) there.${f.by_phase ? '' : ' The timber does not change from year to year, so neither does this.'} The area shaded is not worked out here, only the middle of the place, nor the shade on a block's face: the sun voice reads places, not faces. From the sun voice (sun.place).`, figures: { place: n.about[0], hours_without_sun_midsummer: without, possible_hours_midsummer: f.possible_hours_midsummer, afternoon_shaded_by_timber: byTimber, area_m2: null, by_phase: f.by_phase ?? null }, rests_on: n.rests_on ?? [], moves: [] });
      lines.push(`${n.about[0]}: the timber shades ${Math.round(byTimber * 100)}% of a midsummer afternoon at its middle, every year.`);
    }
    // the shade on a block's face is not worked out (the sun voice reads places, not faces): said in each place's
    // note, not told as an open note, since no move of a designer's answers it
    if (leaf) {
      const under = held.filter((k) => k.plants.some((id) => leaf.about.includes(id))).map((k) => ({ k, f: heldParam(k.t, EXPECTS.leafAreaIndex) }));
      const without = under.filter((x) => !x.f);
      if (without.length || !under.length) {
        say(SHADE, leaf.about, { group: 'planting', says: 'unknown', waits_on: 'library', missing: [EXPECTS.leafAreaIndex], short: 'no figure for how much light leaf stops', text: `What the cover adds to the shade is not known: the plant library holds no leaf area index (${EXPECTS.leafAreaIndex}: m2 of leaf for each m2 of cover) for ${list(without.map((x) => nameOf(x.k)))}, so the band plants.cover draws cannot be read as leaf. A grown run's grown.shade gives the shade where there are places and a run.`, figures: { missing: EXPECTS.leafAreaIndex, taxa: without.map((x) => x.k.id) }, rests_on: [], moves: [{ words: `A leaf area index by kind in the plant library (${EXPECTS.leafAreaIndex}) would answer this.` }] });
      } else {
        const lo = Math.min(...under.map((x) => lowOf(x.f.value)));
        const hi = Math.max(...under.map((x) => highOf(x.f.value)));
        const byPhase = Object.fromEntries(phases.map((ph) => [ph.id, { leaf_low_m2: r1(leaf.figures.by_phase[ph.id].slow_m2 * lo), leaf_high_m2: r1(leaf.figures.by_phase[ph.id].fast_m2 * hi) }]));
        say(SHADE, leaf.about, { group: 'planting', says: 'fine', measure: true, waits_on: 'growth', short: 'leaf in the cover, by year', text: `Leaf in the cover, slow to fast growth: ${phases.map((ph) => `${ph.id} ${band(byPhase[ph.id].leaf_low_m2, byPhase[ph.id].leaf_high_m2, 'm2')}`).join('; ')}: the cover facing out times the library's leaf area index (${EXPECTS.leafAreaIndex}, ${under.map((x) => `${nameOf(x.k)} ${STANDING[x.f.status] ?? 'its standing not said'}`).join(', ')}), the lowest of them with slow growth and the highest with fast. How much light that stops is not worked out here: a grown run's grown.shade gives it where there are places.${summerBeside(null)}`, figures: { by_phase: byPhase, leaf_area_index: Object.fromEntries(under.map((x) => [x.k.id, x.f.value])), ...(summerOf.size ? { summer: Object.fromEntries(summerOf) } : {}) }, rests_on: under.map((x) => cite(`${x.k.id}.model.${EXPECTS.leafAreaIndex}`, x.f)), moves: [] });
      }
    }

    // A WALL COVERED: the share of each face behind the cover's outline, straight on
    book[WALL] = "plants.cover's lengths and breadths, against the faces of the blocks drawn";
    const centrelines = JSON.parse(readFileSync(resolve(folder, 'centrelines.json'), 'utf8'));
    const supports = new Map([...(centrelines.members ?? []).map((m) => [m.id, m.points_m]), ...(structure.cables ?? []).map((c) => [c.id, c.points_m])].filter(([, pts]) => Array.isArray(pts) && pts.length > 1));
    const covers = pv.notes.filter((n) => n.check === 'plants.cover' && n.measure && n.figures?.route && n.figures?.breadth).map((n) => ({ plant: n.about[0], route: n.figures.route, by_phase: n.figures.by_phase }));
    for (const w of wallShares(facesOf(structure), covers, supports, phases)) {
      const pct = (x) => `${Math.round(x * 100)}%`;
      const rows = phases.map((ph) => `${ph.id} ${w.by_phase[ph.id].slow === w.by_phase[ph.id].fast ? pct(w.by_phase[ph.id].slow) : `${pct(w.by_phase[ph.id].slow)} to ${pct(w.by_phase[ph.id].fast)}`}`);
      say(WALL, [w.block, ...w.plants], { group: `face:${w.block}:${w.face}`, says: 'fine', measure: true, waits_on: 'growth', short: 'share of a wall behind the cover', text: `The ${w.face} face of ${w.block} (${w.area_m2} m2): the share behind the cover's outline, seen straight on, slow to fast growth: ${rows.join('; ')}. An outline as broad as plants.cover gives, not leaves: how much light the leaves inside it let through is not held. A cover counts where its support is within ${BEFORE_FACE_M} m in front of the face (a choice here).${summerBeside(w.plants)}`, figures: { block: w.block, face: w.face, area_m2: w.area_m2, by_phase: w.by_phase, before_face_m: BEFORE_FACE_M, ...(w.plants.some((id) => summerOf.has(id)) ? { summer: Object.fromEntries([...summerOf].filter(([id]) => w.plants.includes(id))) } : {}) }, rests_on: [], moves: [] });
      if (last) lines.push(`The ${w.face} face of ${w.block}: ${pct(w.by_phase[last.id].slow)} to ${pct(w.by_phase[last.id].fast)} behind the cover's outline by ${last.name ?? last.id} (a guess).`);
    }

    // CARBON in the timber: volume times the book's density, half of it carbon if that density were dry wood: a ceiling
    const tv = timberVolume(centrelines);
    let density = null;
    try {
      density = JSON.parse(readFileSync(bookPath(), 'utf8')).figures?.['timber.density_kg_per_m3'] ?? null;
    } catch {
      density = null;
    }
    const kg = density && isNum(density.value) ? Math.round(tv.volume_m3 * density.value) : null;
    const share = CARBON_SHARE_OF_DRY_WOOD;
    const atMost = kg !== null ? Math.round(kg * share.value) : null;
    const timberRests = [...(density ? [{ id: 'timber.density_kg_per_m3', value: density.value, unit: 'kg/m3', status: density.status, read: !!density.read }] : []), share];
    if (atMost === null) {
      say(CARBON, ['timber'], { says: 'unknown', waits_on: 'maker', short: 'no density of the timber in the book', text: `The timber is ${tv.volume_m3} m3 (${tv.members} members, each its length along its centre times its section). The book holds no density for it, so its mass and its carbon are not known.${tv.unsized.length ? ` ${tv.unsized.join(', ')} have no section and are not counted.` : ''}`, figures: { volume_m3: tv.volume_m3, density_kg_m3: null, mass_kg: null, carbon_kg: null, missing: 'timber.density_kg_per_m3' }, rests_on: [share], moves: [{ words: "A density of the timber, sourced, in the building's book would answer this." }] });
      lines.push(`Timber: ${tv.volume_m3} m3; its mass and carbon not known (no density in the book).`);
    } else {
      say(CARBON, ['timber'], { says: 'fine', measure: true, waits_on: 'maker', short: 'carbon stored in the timber, at most', text: `The timber is ${tv.volume_m3} m3 (${tv.members} members, each its length along its centre times its section). At the book's ${density.value} kg/m3 (${density.status}: ${density.source}) it weighs ${kg} kg. Dry wood is about half carbon by mass (${share.status}: ${share.source}). How wet the timber is when that density is taken is not held, so the book's density is taken as dry wood as it stands (a guess): that makes ${atMost} kg of carbon the most it holds, and less by whatever share of that density is water, which is not held. Carbon in timber is stored, not saved: making and transport are not counted here.${tv.unsized.length ? ` ${tv.unsized.join(', ')} have no section and are not counted.` : ''}`, figures: { volume_m3: tv.volume_m3, density_kg_m3: density.value, density_status: density.status, mass_kg: kg, carbon_share: share.value, carbon_kg: { at_most: atMost, at_least: null }, dry_mass_from: 'the book density taken as dry wood (a guess)', missing: 'the moisture of the timber at the density the book gives' }, rests_on: timberRests, moves: [{ words: "The timber's moisture at the density the book gives, sourced, in the building's book would close the range." }] });
      lines.push(`Timber: ${tv.volume_m3} m3, ${kg} kg at the book's density (${density.status}); at most ${atMost} kg of carbon stored, not saved (its moisture is not held).`);
    }
    // CARBON in the climbers: a density of the kind's own wood (its expected name) and each plant's foot by year from a
    // grown run of this very state of the folder (bower.table grow, feet), along as far as plants.cover says it has got
    const run = grownRun(grown ?? grownFileOf(folder, structure), of);
    const feet = run.run?.feet ?? null;
    const coverOf = new Map(pv.notes.filter((n) => n.check === 'plants.cover' && n.measure && n.figures?.by_phase && n.figures?.route).map((n) => [n.about[0], n.figures.by_phase]));
    const climbing = held.filter((k) => k.plants.some((id) => !members.some((m) => m.plant === id)));
    const lacking = [];
    const area = (d) => (Math.PI / 4) * (d / 1000) ** 2;
    for (const k of climbing) {
      const theirs = k.plants.filter((id) => !members.some((m) => m.plant === id));
      const density = heldParam(k.t, EXPECTS.density);
      const footed = feet && theirs.every((id) => Array.isArray(feet.plants?.[id]));
      const lacks = [
        ...(density ? [] : [`a density of its own wood (${EXPECTS.density}: kg of dry wood for each m3 green)`]),
        ...(footed ? [] : [run.run && !feet ? `a stem thickness at the foot by year: there is a grown run of this state, but no foot thickness in this run (it was grown before a growth run kept the foot of each plant; grown again with ${growCommand(folder)}, it gives one)` : feet ? `a stem thickness at the foot by year: the grown run of this state gives no foot for ${list(theirs.filter((id) => !Array.isArray(feet.plants?.[id])))}` : `a stem thickness at the foot by year: from a grown run of this state of the folder (${growCommand(folder)}), or an observation of its foot diameter at a known age (observations.json stem_diameter)`]),
      ];
      if (lacks.length) {
        lacking.push({ k, theirs, lacks });
        continue;
      }
      const byPhase = {};
      const rows = [];
      for (const ph of phases.filter((x) => x.year > 0)) {
        let lo = 0;
        let hi = 0;
        let gap = null;
        for (const id of theirs) {
          const f = feet.plants[id].find((x) => x.phase === ph.id);
          const c = coverOf.get(id)?.[ph.id];
          const dLo = isNum(f?.low) ? f.low : f?.as_modelled;
          const dHi = isNum(f?.high) ? f.high : f?.as_modelled;
          if (!isNum(dLo) || !isNum(dHi)) gap = `the run gives ${id} no foot then`;
          else if (!c || !isNum(c.slow_m) || !isNum(c.fast_m)) gap = `plants.cover gives ${id} no length then`;
          if (gap) break;
          lo += lowOf(density.value) * area(dLo) * c.slow_m;
          hi += highOf(density.value) * area(dHi) * c.fast_m;
        }
        byPhase[ph.id] = gap ? null : { dry_low_kg: r1(lo), dry_high_kg: r1(hi), carbon_low_kg: r1(lo * CARBON_SHARE_OF_DRY_WOOD.value), carbon_high_kg: r1(hi * CARBON_SHARE_OF_DRY_WOOD.value) };
        rows.push(gap ? `${ph.name ?? ph.id}: not known (${gap})` : `${ph.name ?? ph.id}: ${band(r1(lo * CARBON_SHARE_OF_DRY_WOOD.value), r1(hi * CARBON_SHARE_OF_DRY_WOOD.value), 'kg')}`);
      }
      say(CARBON, theirs, {
        group: `kind:${k.id}`,
        says: 'fine', measure: true, waits_on: 'growth', short: 'carbon in the stems, by year',
        text: `Carbon in the stems of ${nameOf(k)}, by year, slow to fast growth: ${rows.join('; ')}. Stored, not saved.`,
        more: [
          `The thickness at each plant's foot is from the grown run (${feet.from}${feet.plants[theirs[0]]?.some((x) => isNum(x.low)) ? '' : ': one run, so the same thickness at both ends'}); the density is the library's (${EXPECTS.density}, ${density.value} kg/m3, ${STANDING[density.status] ?? 'its standing not said'}); the length is how far plants.cover says it has got at each end of its growth; about half the dry mass is carbon (${CARBON_SHARE_OF_DRY_WOOD.status}: ${CARBON_SHARE_OF_DRY_WOOD.source}).`,
          "Each plant is taken as one stem as thick as its thickest at the foot, all along: a choice of this voice. A stem tapers, so this is more than one stem holds; a plant of several stems holds more than one. Leaves and roots are not counted.",
        ],
        figures: { by_phase: byPhase, thickness_from: 'grown run', grown_run: run.file ?? null },
        rests_on: [cite(`${k.id}.model.${EXPECTS.density}`, density), CARBON_SHARE_OF_DRY_WOOD],
        moves: [],
      });
    }
    if (lacking.length) {
      const words = lacking.map(({ k, lacks }) => `${nameOf(k)}: ${lacks.join('; and ')}`);
      // where every kind's density is held and only the grown feet are lacking, it waits on a growth run, not the library
      const noDensity = lacking.some(({ k }) => !heldParam(k.t, EXPECTS.density));
      say(CARBON, lacking.flatMap((x) => x.theirs), { group: 'climbers', says: 'unknown', ...(noDensity ? { waits_on: 'library', missing: [EXPECTS.density], short: 'no figure for the dry wood in them' } : { waits_on: 'growth', short: 'no grown thickness for the dry wood in them' }), text: `How much carbon the plants not trained along the timber hold is not known. For each kind, wanted: ${words.join('. ')}.${run.other ? ` ${run.other}` : ''}${noDensity ? '' : ` The library holds the density of their wood; a growth run of this state (${growCommand(folder)}) gives the thickness at each foot, and with it the carbon.`}`, figures: { missing: words, taxa: lacking.map(({ k }) => k.id) }, rests_on: [], moves: [{ words: noDensity ? `A density of each kind's own wood in the plant library (${EXPECTS.density}), and a grown run of this state (${growCommand(folder)}), would answer this.` : `A growth run of this state (${growCommand(folder)}) would answer this.` }] });
      lines.push(`Carbon in the plants: not known (${lacking.some(({ lacks }) => lacks.length > 1 || lacks[0].startsWith('a density')) ? 'no density of their wood held' : 'no grown run of this state'}).`);
    }

    // WATER: no figure in the library gives water moved by leaf area
    if (plants.length) {
      const uses = held.map((k) => ({ k, f: heldParam(k.t, EXPECTS.transpiration) }));
      const none = [...uses.filter((x) => !x.f).map((x) => nameOf(x.k)), ...notHeld.map(nameOf)];
      if (none.length) {
        say(WATER, plants.map((p) => p.id), { group: 'planting', says: 'unknown', waits_on: 'library', missing: [EXPECTS.transpiration], short: 'no figure for water moved by leaf', text: `How much water the plants move is not known: the plant library holds no season's water use of one plant (${EXPECTS.transpiration}: litres of water one plant uses in a growing season) for ${list(none)}.`, figures: { missing: EXPECTS.transpiration, taxa: uses.filter((x) => !x.f).map((x) => x.k.id) }, rests_on: [], moves: [{ words: `A season's water use for one plant, by kind, in the plant library (${EXPECTS.transpiration}) would answer this.` }] });
        lines.push('Water moved: not known (the library holds no figure).');
      } else {
        const lo = uses.reduce((a, x) => a + lowOf(x.f.value) * x.k.plants.length, 0);
        const hi = uses.reduce((a, x) => a + highOf(x.f.value) * x.k.plants.length, 0);
        say(WATER, plants.map((p) => p.id), { group: 'planting', says: 'fine', measure: true, short: 'water the plants move in a season', text: `The plants move ${band(r1(lo), r1(hi), 'litres')} of water in a growing season: each plant's season by its kind (${EXPECTS.transpiration}; ${uses.map((x) => `${nameOf(x.k)} ${STANDING[x.f.status] ?? 'its standing not said'}`).join(', ')}), times the plants of that kind. The library's figure is for one plant, at no age given here, so it is not changed by year.`, figures: { litres_low: r1(lo), litres_high: r1(hi), by_kind: Object.fromEntries(uses.map((x) => [x.k.id, { value: x.f.value, plants: x.k.plants.length }])) }, rests_on: uses.map((x) => cite(`${x.k.id}.model.${EXPECTS.transpiration}`, x.f)), moves: [] });
        lines.push(`Water moved: ${band(r1(lo), r1(hi), 'litres')} a growing season (the library's figures).`);
      }
    }
    if (notes.some((n) => n.check === WILDLIFE)) lines.push('Who else lives on it: not known (the library holds nothing).');

    // the whole, for the report page
    let text = lines.join(' ');
    const words = text.split(/\s+/);
    if (words.length > 120) text = `${words.slice(0, 118).join(' ')} (more in the notes).`;
    say(ACCOUNT, plants.map((p) => p.id), { group: 'planting', says: 'fine', measure: true, short: 'what the design gives back', text, figures: { lines, by: last?.id ?? null }, rests_on: [], moves: [] });
  }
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

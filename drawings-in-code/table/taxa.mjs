#!/usr/bin/env node
// The plants the library holds, one line each, for a designer at the table.
//
//   node drawings-in-code/table/taxa.mjs [<word>]
//
// Sorted by how each holds on (the library's own mechanisms, vocab.ts ATTACHMENT_MECHANISM, in its order): its id, its
// names, how it climbs in plain words, the thickness it can grasp or twine with the standing of each figure, whether it
// is a tree that can be trained (and has been seen joined), its stem length band, and whether the simulator has a growth
// model for it. `<word>` keeps the plants whose id or any name (botanical, common, synonym) holds it, case and accents
// ignored: "honeysuckle" finds the Lonicera. Every figure is the library's (taxon.json, model.json, observations.json);
// nothing about a plant is written here. It prints UTF-8.
//
// It also holds how a voice's note is known across answers (kindOf, identityOf). Every note of the plants, sun and
// gives voices has a `kind`. Where a note has a `group` (what it gathers by: a missing figure's name, a kind of plant,
// a support, a face, "planting"; never the plants themselves), its identity is check + kind + group, and `about` is who
// it gathers today: so planting one more plant grows its `about` and leaves it the same note. Where it has none, its
// identity is check + kind + its `about` sorted.

import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { realpathSync, statSync } from 'node:fs';
import { enableCompileCache } from 'node:module';

// Node's compile cache (node:module enableCompileCache, Node 22.1 on): what it has compiled, and the plant library's
// .ts with its types stripped, kept in the user's own temp folder (os.tmpdir()/node-compile-cache, or
// NODE_COMPILE_CACHE where set) and used again by the next voice's process. Keyed on each file's contents, so a
// changed file is compiled afresh; it changes nothing a voice says. Evaluated before any voice opens the library.
enableCompileCache?.();

const here = dirname(fileURLToPath(import.meta.url));
export const LIBRARY = process.env.HORTI_DIR ?? resolve(here, '../../Horti-code-ture');

// how each of the library's mechanisms holds on, in plain words, in the library's order (vocab.ts)
const HOW = {
  stem_twining: 'twines its own stem round what it climbs',
  petiole_twining: 'clasps with its leaf stalks',
  tendril: 'grips with tendrils',
  aerial_root: 'clings with roots along its stem',
  scramble_and_tie: 'scrambles: holds on nowhere by itself, tied in by hand',
  none: 'does not climb',
};
const ORDER = Object.keys(HOW);
// the library's evidence statuses in short words (vocab.ts EVIDENCE_STATUS)
const STATUS = { measured: 'measured', calibrated: 'fitted to measurements', peer_reviewed: 'peer-reviewed', published_plant_profile: 'published', provisional_design_assumption: 'a guess', design_target: 'a design target', site_dependent: 'per site', unknown: 'not known' };

/**
 * A voice's answer as the one line it prints: JSON with every character past ASCII escaped (É for É), so the
 * table reads it right whatever code page its side decodes with.
 */
export function voiceLine(out) {
  return `${JSON.stringify(out).replace(/[\u007f-￿]/g, (c) => `\\u${c.charCodeAt(0).toString(16).padStart(4, '0')}`)}\n`;
}

/**
 * The short hash of all the code a voice runs, exactly as bower/voices.py code_of gives it for an entry file in
 * JavaScript run as `node <entry>`: the part's name (none here), a nul and how it is run (the entry's path as the
 * table gives it), then the entry and every file it brings in by a relative import (followed as _brought_in follows
 * them), each file's name, a nul and its bytes. Should the table come to hash otherwise, the two never agree and
 * keptAnswer reads nothing: the voice is worked out again, never taken from an answer of other code.
 */
export function codeOf(entry) {
  const IMPORTED = /(?:\bfrom\s*|\bimport\s*\(?\s*)['"](\.{1,2}\/[^'"]+)['"]/g;
  const isFile = (f) => { try { return statSync(f).isFile(); } catch { return false; } };
  const real = (f) => { try { return realpathSync.native(f); } catch { return resolve(f); } };
  const seen = [];
  const todo = [real(entry)];
  while (todo.length) {
    const f = todo.pop();
    if (seen.includes(f) || !isFile(f)) continue;
    seen.push(f);
    for (const [, rel] of readFileSync(f, 'utf8').matchAll(IMPORTED)) todo.push(real(join(dirname(f), rel)));
  }
  const h = createHash('sha256');
  h.update(`\0${entry}`);
  for (const f of seen) h.update(Buffer.concat([Buffer.from(`${f.split(/[\\/]/).pop()}\0`), readFileSync(f)]));
  return h.digest('hex').slice(0, 12);
}

/**
 * A voice's answer as the table keeps it in the folder (voice.<id>.json), where it is an answer of this very state
 * (`of`) asked with the code that is there now (voice.<id>.code.json, as voices.py keeps it beside the answer), and
 * read from the library at `dir`; else null, and the caller works it out itself.
 */
export function keptAnswer(folder, voice, of, dir) {
  try {
    const answer = read(join(folder, `voice.${voice}.json`));
    const code = read(join(folder, `voice.${voice}.code.json`));
    if (!answer || answer.failed || answer.voice !== voice || answer.of !== of || !code || code.of !== of) return null;
    if (!Array.isArray(answer.checks) || !answer.checks.some((c) => typeof c?.book === 'string' && c.book.includes(dir))) return null;
    return code.code === codeOf(join(here, `${voice}.mjs`)) ? answer : null;
  } catch {
    return null;
  }
}

/** A word folded for matching: lower case, accents taken off, quotes and dots dropped. */
export const fold = (s) => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[''"".×]/g, ' ').replace(/\s+/g, ' ').trim().toLowerCase();

const read = (file) => (existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : null);

/** Every name a taxon goes by, in its own spelling: label, the RHS's, Kew's, common names, synonyms. */
export function namesOf(profile) {
  const n = profile?.names ?? {};
  return [...new Set([n.label, n.rhs?.name, n.kew, ...(n.common ?? []), ...(n.synonyms ?? [])].filter((x) => typeof x === 'string' && x.trim()))];
}

/** The taxa the library holds (species folders with a taxon file): id, profile, model (or null), observations. */
export function heldTaxa(dir = LIBRARY) {
  const species = join(dir, 'species');
  if (!existsSync(species)) return [];
  return readdirSync(species)
    .filter((id) => existsSync(join(species, id, 'taxon.json')))
    .map((id) => ({ id, profile: read(join(species, id, 'taxon.json')), model: read(join(species, id, 'model.json')), observations: read(join(species, id, 'observations.json'))?.observations ?? [] }));
}

/** Edit distance between two strings. */
function far(a, b) {
  const row = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    let diag = row[0];
    row[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const up = row[j];
      row[j] = Math.min(row[j] + 1, row[j - 1] + 1, diag + (a[i - 1] === b[j - 1] ? 0 : 1));
      diag = up;
    }
  }
  return row[b.length];
}

/** Whether a word is in a taxon's id or any of its names (folded). */
export function holdsWord(t, word) {
  const w = fold(word);
  return [t.id.replace(/-/g, ' '), t.id, ...namesOf(t.profile)].some((n) => fold(n).includes(w));
}

/**
 * The ids nearest a name the library does not hold, nearest first, at most three: a name that holds it or is held in
 * it first (a common name typed for an id), then a slip of the keys, within a third of the name's letters of the id or
 * any name (a reading aid, not a figure about plants).
 */
export function nearestTaxa(name, taxa) {
  const w = fold(name.replace(/-/g, ' '));
  if (!w) return [];
  const scored = taxa.map((t) => {
    const names = [t.id.replace(/-/g, ' '), ...namesOf(t.profile)].map(fold);
    const hit = names.some((n) => n.includes(w) || (w.length >= 4 && w.includes(n)));
    const d = Math.min(...names.map((n) => far(w, n)));
    return [t.id, hit ? -1 : d];
  });
  return scored.filter(([, d]) => d <= Math.max(2, Math.ceil(w.length / 3))).sort((a, b) => a[1] - b[1] || (a[0] < b[0] ? -1 : 1)).slice(0, 3).map(([id]) => id);
}

// whether it keeps its leaves in winter, in a designer's words, for each of the library's leaf habits (vocab.ts
// LEAF_HABIT, read in taxon.json leafHabit); the library's own word follows in brackets so a search for it finds it
export const LEAVES = {
  evergreen: 'keeps its leaves in winter',
  semi_evergreen: 'keeps some of its leaves in a mild winter, few or none in a cold one',
  deciduous: 'bare in winter',
};
export const LEAVES_UNSAID = 'the library does not say whether it keeps its leaves in winter';

/** Whether a kind keeps its leaves in winter, as words: the library's leafHabit, its word and standing, and its own note where it gives one. */
export function leavesOf(profile) {
  const h = profile?.leafHabit;
  const v = h?.value;
  if (!v || !LEAVES[v]) return `leaves: ${LEAVES_UNSAID}${v ? ` (it gives "${v}", a word this list does not know)` : ''}`;
  return `leaves: ${LEAVES[v]} (${v.replace(/_/g, '-')}, ${STATUS[h.status] ?? h.status ?? 'standing not given'}${h.basis ? `; the library's note: ${h.basis}` : ''})`;
}

/**
 * Whether a kind stands through the years outdoors in the UK or is put in new each year, as the library's record says:
 * ukCultivation ('perennial' | 'annual_replant', vocab.ts UK_CULTIVATION, the one field the simulator acts on), read
 * with palette.standing and the management calendar's annual_replant event. { replanted: true | false | null, months,
 * words }: null where the record's fields do not settle it (no ukCultivation, or the fields disagree), and the words
 * then say the library does not say. `months` is when its calendar puts it in (the record's months, else []).
 */
export function replantedOf(profile) {
  const uk = profile?.ukCultivation;
  const event = (profile?.management?.calendar ?? []).find((e) => e?.event === 'annual_replant') ?? null;
  const months = Array.isArray(event?.months) ? event.months.filter((x) => Number.isInteger(x) && x >= 1 && x <= 12) : [];
  const paletteAnnual = profile?.palette?.standing === 'annual';
  const when = months.length ? `every ${months.map((x) => MONTHS[x - 1]).join(' or ')}` : 'every year';
  if (uk === 'annual_replant') return { replanted: true, months, words: `replanted ${when}: an annual in the UK by the library's record (ukCultivation annual_replant)`, short: `an annual here, replanted ${months.length ? `each ${months.map((x) => MONTHS[x - 1]).join(' or ')}` : 'each year'}` };
  if (uk === 'perennial' && !event && !paletteAnnual) return { replanted: false, months: [], words: 'stands from year to year (ukCultivation perennial)', short: null };
  const why = uk === 'perennial' ? 'its record says perennial (ukCultivation) but also has it replanted each year' : 'its record gives no ukCultivation';
  return { replanted: null, months, words: `the library does not say whether it stands through the winter or is replanted each year: ${why}`, short: 'the library does not say whether it stands through the winter' };
}
/** A kind's hardiness rating straight from its record (taxon.json hardiness): { value, status, source }, or null where it gives none. */
export function hardinessOf(profile) {
  const h = profile?.hardiness;
  return h && typeof h.value === 'string' && h.value ? { value: h.value, status: h.status ?? null, source: h.source ?? null } : null;
}
/** The one short clause an offer of a kind carries: its rating as the record gives it, and that the site's winter is not stated. */
export const hardinessWords = (profile) => { const h = hardinessOf(profile); return h ? `hardiness ${h.value} (RHS rating, from the library's record); this site's winter is not stated` : "no hardiness rating in the library's record"; };
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

/**
 * The leaves clause of a kind's line: for a kind put in new each year, that in place of its leaf habit (a habit that
 * never shows through a UK winter outdoors); where the record does not settle whether it stands, that, then its leaves.
 */
export function leavesClause(profile) {
  const stands = replantedOf(profile);
  if (stands.replanted) return `${stands.short} (ukCultivation annual_replant${profile?.palette?.standing === 'annual' ? ', palette.standing annual' : ''}), so its leaves are not there in winter whatever its habit`;
  return stands.replanted === null ? `${leavesOf(profile)}; ${stands.words}` : leavesOf(profile);
}

const figure = (p, unit) => {
  if (!p || p.value === null || p.value === undefined) return null;
  const v = Array.isArray(p.value) ? (p.value[0] === p.value[1] ? `${p.value[0]}` : `${p.value[0]} to ${p.value[1]}`) : `${p.value}`;
  return `${v} ${unit} (${STATUS[p.status] ?? p.status})`;
};

/** One taxon in a line. */
export function lineOf(t) {
  const mech = t.profile?.attachment?.mechanism ?? 'none';
  const names = namesOf(t.profile);
  const label = t.profile?.names?.label ?? t.id;
  const others = names.filter((n) => n !== label);
  const model = t.model?.params ?? null;
  const parts = [];
  parts.push(HOW[mech] ?? mech);
  if (mech !== 'none') {
    const most = figure(model?.['attachment.maxGraspDiameterMm'], 'mm') ?? figure(t.profile?.attachment?.maxGraspDiameterMm, 'mm');
    parts.push(`grasps: least not in the library, most ${most ?? 'not known'}`);
  }
  const tree = t.profile?.lifeForm === 'tree';
  if (tree) {
    const seen = t.observations.filter((o) => o.quantity === 'join_seen' && o.subject?.relation === 'this_taxon').length;
    parts.push(`a tree: ${model ? 'can be led and tied along the structure' : 'stays in its bed (no growth model)'}; ${seen ? `seen joined (${seen} observation${seen === 1 ? '' : 's'})` : 'never seen joined in what the library holds'}`);
  }
  parts.push(`stem length ${figure(model?.['architecture.maxStemLengthM'], 'm') ?? 'not known'}`);
  parts.push(leavesClause(t.profile));
  const hard = hardinessOf(t.profile);
  parts.push(hard ? `hardiness ${hard.value}` : 'no hardiness rating');
  parts.push(model ? 'growth model: yes' : 'growth model: none, so the simulator cannot grow it');
  return `${t.id}  ${label}${others.length ? ` (${others.join(', ')})` : ''}: ${parts.join('; ')}.`;
}

/** The lines, sorted by how each holds on and then by id, kept to those holding `word` where one is given. */
export function taxaLines(word = null, dir = LIBRARY) {
  // a word is looked for in the names, and in the leaf words too, so `taxa evergreen` lists the kinds the library calls so
  const taxa = heldTaxa(dir).filter((t) => !word || holdsWord(t, word) || fold(leavesClause(t.profile).split(';')[0].split(' (')[0]).includes(fold(word)) || (!replantedOf(t.profile).replanted && fold(leavesOf(t.profile).split(';')[0]).includes(fold(word))));
  taxa.sort((a, b) => ORDER.indexOf(a.profile?.attachment?.mechanism ?? 'none') - ORDER.indexOf(b.profile?.attachment?.mechanism ?? 'none') || (a.id < b.id ? -1 : 1));
  return taxa.map(lineOf);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const word = process.argv.slice(2).join(' ').trim() || null;
  const lines = taxaLines(word);
  const all = heldTaxa();
  const out = lines.length ? lines : [`The plant library holds no plant whose id or name holds "${word}".${(() => { const n = nearestTaxa(word, all); return n.length ? ` The nearest: ${n.join(', ')}.` : ''; })()}`];
  process.stdout.write(Buffer.from(`${out.join('\n')}\n`, 'utf8'));
}

/**
 * A note's kind: a short fixed word for what it says, never a figure or a year. Where the note gives none of its own, it
 * is made from its `short` (the same words for every note of one kind from one check, with no ids or figures), else
 * from whether it is a measure, else from its word. A note is known across answers by check + kind + about, the about
 * list sorted: so a note told once for many plants is one note whatever order they come in, and a note whose figures or
 * wording alone change keeps its identity (bower-blender's table matches kept and fresh answers so).
 */
export function kindOf(note) {
  if (typeof note.kind === 'string' && note.kind) return note.kind;
  const base = typeof note.short === 'string' && note.short ? note.short : note.measure ? 'measure' : String(note.says ?? 'note');
  return base.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
}
/** Every note given its kind, in place; the notes back. */
export function withKinds(notes) {
  for (const n of notes) n.kind = kindOf(n);
  return notes;
}
/** A note's identity within an answer and across answers: check, kind, and what it is about, sorted. */
export const identityOf = (note) => (typeof note.group === 'string' && note.group ? `${note.check}|${kindOf(note)}|group:${note.group}` : `${note.check}|${kindOf(note)}|${[...(note.about ?? [])].map(String).sort().join(',')}`);

/**
 * Where two notes of one answer would share check + kind + group, each group is made apart by what else it is about
 * than plants (the supports, sorted): never by the plants. The notes back, changed in place.
 */
export function apartGroups(notes, plantIds = new Set()) {
  const seen = new Map();
  for (const n of notes) if (n.group) (seen.get(identityOf(n)) ?? seen.set(identityOf(n), []).get(identityOf(n))).push(n);
  for (const same of seen.values()) {
    if (same.length < 2) continue;
    for (const n of same) n.group = `${n.group}|on:${(n.about ?? []).filter((id) => !plantIds.has(id)).map(String).sort().join(',')}`;
  }
  return notes;
}

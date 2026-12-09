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

import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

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
  parts.push(model ? 'growth model: yes' : 'growth model: none, so the simulator cannot grow it');
  return `${t.id}  ${label}${others.length ? ` (${others.join(', ')})` : ''}: ${parts.join('; ')}.`;
}

/** The lines, sorted by how each holds on and then by id, kept to those holding `word` where one is given. */
export function taxaLines(word = null, dir = LIBRARY) {
  const taxa = heldTaxa(dir).filter((t) => !word || holdsWord(t, word));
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

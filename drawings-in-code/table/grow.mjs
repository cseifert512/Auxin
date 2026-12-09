#!/usr/bin/env node
// Grow a working copy at the table, so the plants' voice has a grown answer for the folder as it now stands.
//
//   node drawings-in-code/table/grow.mjs <working folder> [--drawing] [--planting-year=2027] [--seed=7]
//
// It runs `npm run bonds -- <working folder>` (pipeline/bonds.mjs, called as it is, not copied), which grows the
// folder's trained stems in the plant simulator and writes scenes/<the structure's name>/bonds/bonds.json, stamped
// with the state of the folder it was grown from. It is run with --no-drawing unless --drawing is given: the table
// reads only bonds.json, and the drawing starts a headless viewer for its stills. Then it asks the plants' voice
// (table/plants.mjs) and says in two or three plain sentences what the table will now show.
//
// A heavy job: minutes, on a 16 GB laptop. Run one at a time, and not while Blender is rendering.

import { spawn } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { speak } from './plants.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '..');

/** The command `npm run bonds -- <folder>` runs (package.json "bonds"), with the options given, and --no-drawing unless --drawing is. */
export function bondsCommand(folder, options = []) {
  const drawing = options.includes('--drawing');
  const rest = options.filter((o) => o !== '--drawing' && o !== '--no-drawing');
  return { command: process.execPath, args: [join(root, 'pipeline', 'bonds.mjs'), resolve(folder), ...rest, ...(drawing ? [] : ['--no-drawing'])], cwd: root };
}

/** Where bonds.mjs writes for a folder: scenes/<the structure's name>/bonds, unless --out= says otherwise. */
export function bondsOut(folder, options = []) {
  const out = options.find((o) => o.startsWith('--out='));
  if (out) return resolve(root, out.slice('--out='.length));
  const name = JSON.parse(readFileSync(join(folder, 'structure.json'), 'utf8')).name ?? basename(resolve(folder));
  return join(root, 'scenes', basename(String(name)), 'bonds');
}

/**
 * Why npm run bonds stopped, in one sentence, from what it wrote on stderr: the simulator's own reason (the last
 * "Error: " line), or the last line it wrote that is not a stack frame. Null when it wrote nothing.
 */
export function whyStopped(stderr) {
  const lines = String(stderr ?? '').split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  const error = lines.filter((l) => /^\w*Error:\s/.test(l)).at(-1);
  const said = error ? error.replace(/^\w*Error:\s*/, '') : lines.filter((l) => !/^at\s|^Node\.js v|^\^+$|^grow:/.test(l)).at(-1);
  return said ? `It stopped because ${said.charAt(0).toLowerCase()}${said.slice(1)}${/[.!?]$/.test(said) ? '' : '.'}` : null;
}

const words = { fine: 'fine', costs: 'costs', no: 'no', unknown: 'unknown' };

/** What the table will now show, from the voice's answer after growing: two or three plain sentences. */
export function growSummary(voice, { seconds = null, out = null, report = null } = {}) {
  const said = [];
  const took = seconds === null ? '' : ` in ${Math.round(seconds)} s`;
  said.push(`Grown from the folder as it stood (state ${voice.of.slice(0, 12)})${took}${out ? `, written to ${out}` : ''}.`);
  const thick = voice.notes.filter((n) => n.check === 'living.thick');
  const grown = thick.filter((n) => n.figures?.grown);
  if (report?.grown === false && report.of === voice.of) {
    // the run is this state's and grew nothing: say why, not that the folder moved
    said.push(`${report.nothingGrown ?? 'Nothing was grown.'} The table shows nothing new.`);
  } else if (!thick.length) {
    said.push('Nothing in it is trained to a thickness, so the table shows nothing new.');
  } else if (!grown.length) {
    const why = thick.flatMap((n) => n.more ?? []).find((x) => /grown run/.test(x));
    said.push(`The table does not use the run${why ? `: ${why.charAt(0).toLowerCase()}${why.slice(1)}` : ', because it was not grown from the folder as it now stands (it changed while it grew?); grow it again.'}`);
  } else {
    const each = grown.map((n) => {
      const g = n.figures.grown;
      const at = [...(g.foot ? [`${Math.round(g.foot.low)}${Math.round(g.foot.high) === Math.round(g.foot.low) ? '' : ` to ${Math.round(g.foot.high)}`} mm at the foot`] : []), ...g.bonds.map((b) => `${Math.round(b.low)}${Math.round(b.high) === Math.round(b.low) ? '' : ` to ${Math.round(b.high)}`} mm at ${b.id}`)];
      return `${n.about.join(' and ')} ${words[n.says]} by ${n.phase} (${at.join(', ')} against ${n.figures.target_mm} mm)`;
    });
    said.push(`On thickness the table now shows ${each.join('; ')}.`);
    said.push("Those grown figures are guesses, since the simulator's thickening is a provisional assumption, and a measured range of stems or the building's own record outranks them.");
  }
  return said.join(' ');
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [given, ...options] = process.argv.slice(2);
  if (!given || given.startsWith('--')) {
    process.stderr.write('usage: node drawings-in-code/table/grow.mjs <working folder> [--drawing] [--planting-year=2027] [--seed=7]\n');
    process.exit(2);
  }
  const folder = resolve(given);
  if (!existsSync(join(folder, 'structure.json'))) {
    process.stderr.write(`grow: ${folder} has no structure.json: name a working folder\n`);
    process.exit(2);
  }
  const { command, args, cwd } = bondsCommand(folder, options);
  const began = performance.now();
  // bonds.mjs says what it grew on stdout and how it is going on stderr: both go to stderr here, so stdout is ours.
  // Its stderr is kept as well as passed on, so that a stop can be said in words.
  const r = await new Promise((done) => {
    const child = spawn(command, args, { cwd, stdio: ['ignore', process.stderr, 'pipe'] });
    let kept = '';
    child.stderr.on('data', (chunk) => {
      process.stderr.write(chunk);
      kept = (kept + chunk).slice(-64 * 1024); // the end is where the reason is
    });
    child.on('close', (status, signal) => done({ status, signal, stderr: kept }));
  });
  const seconds = (performance.now() - began) / 1000;
  if (r.status !== 0) {
    process.stderr.write(`grow: npm run bonds stopped (exit ${r.status ?? r.signal}); nothing new for the table\n`);
    // the reason, on stdout, where what grow says is read
    process.stdout.write(`Not grown: nothing new for the table. ${whyStopped(r.stderr) ?? 'It wrote no reason.'}\n`);
    process.exit(1);
  }
  const voice = await speak(folder);
  const out = bondsOut(folder, options);
  const report = existsSync(join(out, 'bonds.json')) ? JSON.parse(readFileSync(join(out, 'bonds.json'), 'utf8')) : null;
  process.stdout.write(`${growSummary(voice, { seconds, out, report })}\n`);
}

#!/usr/bin/env node
// Grow a working copy at the table, so the plants' voice has a grown answer for the folder as it now stands.
//
//   node drawings-in-code/table/grow.mjs <working folder> [--check] [--drawing] [--planting-year=2027] [--seed=7]
//
// First it hands the folder's planting plan to the simulator's own check, growing nothing (a few seconds): where the
// simulator refuses the plan, it says why in one or two plain sentences and stops, before anything heavy starts.
// --check does only that (exit 0 accepted, 1 refused, 3 not checked): run it before waiting for the laptop.
//
// Then it runs `npm run bonds -- <working folder>` (pipeline/bonds.mjs, called as it is, not copied), which grows the
// folder's trained stems in the plant simulator and writes scenes/<the structure's name>/bonds/bonds.json, stamped
// with the state of the folder it was grown from, and stems.json beside it (the grown stems of the run as modelled at
// each phase its cover is read at, in the design's own frame, for the table's page to draw). It is run with --no-drawing unless --drawing is given: the table
// reads only bonds.json, and the drawing starts a headless viewer for its stills. Then it asks the plants' voice
// (table/plants.mjs) and says in two or three plain sentences what the table will now show.
//
// A heavy job: minutes, on a 16 GB laptop. Run one at a time, and not while Blender is rendering.

import { spawn } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gapSentence, gapWords, speak } from './plants.mjs';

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

// --- the dry run ------------------------------------------------------------------------------
//
// Before anything is grown, the plan is handed to the simulator's own check: the folder is converted as npm run bonds
// converts it (pipeline/structure.mjs simulatorInputs), read as the simulator reads it, and set out as a scenario
// (planting.plantingOn), which is where the simulator refuses a plan it cannot grow. Nothing is grown: a few seconds.

const NOT_INSTALLED = 'the plant library is not installed (run npm install in Horti-code-ture)';

/** The options npm run bonds reads that the dry run must read the same way: the planting year and the seed. */
export function runOptions(options = []) {
  const value = (name) => options.find((o) => o.startsWith(`--${name}=`))?.slice(name.length + 3);
  return { plantingYear: value('planting-year') ? Number(value('planting-year')) : null, seed: value('seed') ? Number(value('seed')) : 7 };
}

/**
 * The years npm run bonds grows a structure for: to its last phase asked of a bond, a living member or a phase, at
 * least one. The same sum as pipeline/bonds.mjs bondsReport's lastPhase, so the check sets out the run it guards.
 */
export function yearsToGrow(structure, bonds, phaseYears) {
  const years = phaseYears(structure);
  const asked = [...bonds.flatMap((b) => (b.bond.plan ?? []).map((s) => years.get(s.by))), ...(structure.living_members ?? []).map((m) => years.get(m.counts?.by)).filter((y) => y !== undefined), ...(structure.phases ?? []).map((p) => p.year)];
  return Math.max(1, ...asked);
}

const lineName = (id) => String(id).replace(/^cable\./, '');

/**
 * A refusal of the simulator's (planting.plantingOn, or reading the plan) in the designer's terms: which plant, which
 * support, what is wrong, and what to do. A refusal it does not know is given in the simulator's own words.
 */
export function refusalWords(message, horti = process.env.HORTI_DIR ?? resolve(here, '../../Horti-code-ture')) {
  const raw = String(message ?? '').trim();
  // a gap in a plant's chain of supports wider than a shoot of its kind reaches, or a kind with no such figure: said in
  // the very sentence plants.reach says ahead of it (gapWords), with the design's own names (no "cable." prefix)
  let g;
  if ((g = /plant "([^"]+)" \(([^)]+)\): (?:cable\.)?(\S+) and (?:cable\.)?(\S+) of its (?:train\.along|lead \d+) are ([\d.]+) m apart at their nearest, (?:beyond its mechanics\.searcherReachM of ([\d.]+) m|and \S+ has no mechanics\.searcherReachM)/.exec(raw))) {
    let label = g[2];
    let status = null;
    try { label = JSON.parse(readFileSync(join(horti, 'species', g[2], 'taxon.json'), 'utf8')).names?.label ?? g[2]; } catch { /* the id, where the library cannot be read */ }
    try { status = JSON.parse(readFileSync(join(horti, 'species', g[2], 'model.json'), 'utf8')).params?.['mechanics.searcherReachM']?.status ?? null; } catch { /* not said */ }
    return gapSentence(gapWords({ plant: g[1], after: g[3], onto: g[4], gap_m: Number(g[5]), label, reach: g[6] ? { value: Number(g[6]), status } : null }).words);
  }
  const m = /^planting plan ".*?"(?:, plant "([^"]+)")?:\s*([\s\S]*)$/.exec(raw);
  const plant = m?.[1] ?? null;
  const said = (m ? m[2] : raw).replace(/\bcable\.([^\s,:]+?)(?=[\s,:]|\.?$|\.\s)/g, '$1');
  const who = plant ?? 'a plant';
  let r;
  if ((r = /^its lead (\d+) is tied ([\d.]+) m along (\S+), which is ([\d.]+) m long: the place is off the member/.exec(said))) {
    return `${who}'s stem (its lead ${r[1]}) is tied ${r[2]} m along ${r[3]}, which is only ${r[4]} m long, so the tie is past the end of ${r[3]}. Bring where ${who} is tied on ${r[3]} back to within its ${r[4]} m; if the table put it there by itself, that is the tool's fault, not the design's: report it.`;
  }
  if ((r = /^its lead (\d+) has ([\d.]+) m of free stem from the bed to where it is tied on (\S+), and the library gives ([\d.]+) m as the farthest a shoot of (.+?) stands out unsupported \(mechanics\.searcherReachM, ([^)]+)\)/.exec(said))) {
    return `${who}'s stem (its lead ${r[1]}) would stand ${r[2]} m free from its bed before it is tied on ${r[3]}, and the plant library says a shoot of ${r[5]} stands out at most ${r[4]} m unsupported (its standing in the library: ${r[6].replace(/_/g, ' ')}). Move ${who}'s bed nearer ${r[3]}, or give it a support to lean on within ${r[4]} m of the bed.`;
  }
  if ((r = /^its (lead \d+) is led along (.+?), which .+ has no member or cable called/.exec(said)) || (r = /^it (is trained) along (.+?), which .+ has no member or cable called/.exec(said))) {
    return `${who} is led along ${r[2]}, which the building does not have. Route ${who} on supports that are drawn, or draw ${r[2]}.`;
  }
  if ((r = /^its station "([^"]+)" leads on to (.*?), which is on none of (.+?): /.exec(said))) {
    return `${who}'s bed ${r[1]} does not meet ${r[3].split(', ').map(lineName).join(', ')}, so its stem cannot be led along them from where it is rooted. Start ${who}'s route on a support that comes down to bed ${r[1]}, or move the bed.`;
  }
  if ((r = /^it gives both along and leads/.exec(said))) {
    return `${who} is given two routes at once (along and leads), and the simulator takes one. That is the conversion's fault, not the design's: report it.`;
  }
  if ((r = /^"([^"]+)" cannot be grown/.exec(said))) {
    return `${r[1]} has no growth model in the plant library, so the simulator cannot grow it. Plant one that has (node drawings-in-code/table/taxa.mjs lists them: "growth model: yes").`;
  }
  if ((r = /has no root station "([^"]+)"/.exec(said))) {
    return `the building has no bed ${r[1]} for a plant to be rooted in. Draw bed ${r[1]}, or plant in a bed that is drawn.`;
  }
  if ((r = /^the plant id "([^"]+)" is used twice/.exec(said))) {
    return `two plants are both called ${r[1]}. Rename one.`;
  }
  return `in the simulator's own words, ${plant ? `plant ${plant}: ` : ''}${said.replace(/\s+/g, ' ').replace(/[.:]?$/, '.')}`;
}

/**
 * Hand a converted plan to the simulator's own check, growing nothing. `S` is pipeline/bonds.mjs openSimulator's;
 * `inputs` is simulatorInputs'. Gives { accepted, reason } (reason: the simulator's own words, where it refuses).
 */
export function checkPlan(S, inputs, { plantingYear, years, seed = 7, library = null } = {}) {
  const name = inputs.read?.structure?.name ?? 'the folder';
  try {
    const design = S.description.readBower(inputs.bower, `${name} (converted)`);
    const plan = S.planting.parsePlantingPlan(inputs.plan, `${name} planting (converted)`);
    const taxa = library ?? S.load.loadGrowable(resolve(S.dir, 'species'), { band: null });
    S.planting.plantingOn(design.bower, plan, { taxa, plantingYear, years, seed });
    return { accepted: true, reason: null };
  } catch (e) {
    return { accepted: false, reason: String(e?.message ?? e) };
  }
}

/**
 * The dry run of a folder: converted, then checked by the simulator, nothing grown. `alter(plan)` changes the
 * converted plan before it is checked (for a test). Gives { accepted (true, false, or null where it could not be
 * checked), said (one or two plain sentences), reason, plants, years, plantingYear }.
 */
export async function dryRun(folder, options = [], { horti = undefined, alter = null } = {}) {
  const { PLANTING_YEAR_ASSUMED, phaseYears, simulatorInputs } = await import('../pipeline/structure.mjs');
  const { openSimulator } = await import('../pipeline/bonds.mjs');
  const S = await openSimulator(...(horti === undefined ? [] : [horti])).catch(() => null);
  if (!S) return { accepted: null, said: `The plan was not checked: ${NOT_INSTALLED}.`, reason: NOT_INSTALLED };
  const given = runOptions(options);
  const plantingYear = given.plantingYear ?? PLANTING_YEAR_ASSUMED;
  let inputs;
  try {
    inputs = await simulatorInputs(folder, { plantingYear, horti: S.planting, description: S.description });
  } catch (e) {
    const reason = String(e?.message ?? e);
    return { accepted: false, said: `The simulator refuses the folder, so nothing is grown: ${refusalWords(reason)}`, reason };
  }
  if (alter) alter(inputs.plan);
  const { structure } = inputs.read;
  const years = yearsToGrow(structure, inputs.bonds, phaseYears);
  const plants = inputs.plan.plants.length;
  const { accepted, reason } = checkPlan(S, inputs, { plantingYear, years, seed: given.seed });
  const said = accepted
    ? `The simulator accepts the plan of ${structure.name}: ${plants === 1 ? 'its one plant' : `its ${plants} plants`} can be grown as planted, from ${plantingYear} for ${years} ${years === 1 ? 'year' : 'years'}. Nothing was grown (a dry run).`
    : `The simulator refuses the plan of ${structure.name}, so nothing is grown: ${refusalWords(reason)}`;
  return { accepted, said, reason, plants, years, plantingYear };
}

/** Run npm run bonds as bondsCommand gives it: its stdout and stderr passed on to stderr, its stderr's end kept. */
export function runBonds(folder, options = []) {
  const { command, args, cwd } = bondsCommand(folder, options);
  // bonds.mjs says what it grew on stdout and how it is going on stderr: both go to stderr here, so stdout is ours.
  // Its stderr is kept as well as passed on, so that a stop can be said in words.
  return new Promise((done) => {
    const child = spawn(command, args, { cwd, stdio: ['ignore', process.stderr, 'pipe'] });
    let kept = '';
    child.stderr.on('data', (chunk) => {
      process.stderr.write(chunk);
      kept = (kept + chunk).slice(-64 * 1024); // the end is where the reason is
    });
    child.on('close', (status, signal) => done({ status, signal, stderr: kept }));
  });
}

/**
 * Grow a folder, or with --check only check it. The dry run comes first: where the simulator refuses the plan, or it
 * cannot be checked, it stops there and npm run bonds is never started. Gives { status, said }: what to print on
 * stdout and the exit code (0 accepted or grown; 1 refused, or the grow stopped; 3 not checked).
 */
export async function grow(folder, options = [], { run = runBonds, horti = undefined, alter = null, progress = (s) => process.stderr.write(`${s}\n`) } = {}) {
  const checking = options.includes('--check');
  const rest = options.filter((o) => o !== '--check');
  const check = await dryRun(folder, rest, { horti, alter });
  if (checking || check.accepted !== true) return { status: check.accepted === true ? 0 : check.accepted === false ? 1 : 3, said: check.said, check };
  progress(`grow: ${check.said}`);
  const began = performance.now();
  const r = await run(folder, rest);
  const seconds = (performance.now() - began) / 1000;
  if (r.status !== 0) {
    progress(`grow: the growth run stopped (exit ${r.status ?? r.signal}); nothing new for the table`);
    // the reason, on stdout, where what grow says is read
    return { status: 1, said: `Not grown: nothing new for the table. ${whyStopped(r.stderr) ?? 'It wrote no reason.'}`, check };
  }
  const voice = await speak(folder);
  const out = bondsOut(folder, rest);
  const report = existsSync(join(out, 'bonds.json')) ? JSON.parse(readFileSync(join(out, 'bonds.json'), 'utf8')) : null;
  return { status: 0, said: growSummary(voice, { seconds, out, report }), check };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [given, ...options] = process.argv.slice(2);
  if (!given || given.startsWith('--')) {
    process.stderr.write('usage: node drawings-in-code/table/grow.mjs <working folder> [--check] [--drawing] [--planting-year=2027] [--seed=7]\n');
    process.exit(2);
  }
  const folder = resolve(given);
  if (!existsSync(join(folder, 'structure.json'))) {
    process.stderr.write(`grow: ${folder} has no structure.json: name a working folder\n`);
    process.exit(2);
  }
  const { status, said } = await grow(folder, options);
  process.stdout.write(`${said}\n`);
  process.exit(status);
}

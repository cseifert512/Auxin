import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { readBower } from '../src/bower/description.ts';
import { loadGrowable } from '../src/node/load-taxa.ts';
import { Simulation } from '../src/sim/engine.ts';
import { cutBands } from '../src/sim/join-report.ts';
import { JOIN_CONDUCTS_FROM, joinTiming, seasonsAtEnd } from '../src/sim/join-model.ts';
import { JOIN_SETTINGS, formatJoinSensitivity, joinSensitivity } from '../src/sim/join-sensitivity.ts';
import { type PlantingPlan, parsePlantingPlan, plantingOn } from '../src/sim/planting.ts';
import { toRenderData } from '../src/sim/render-data.ts';
import { designReport, formatDesignReport } from '../src/sim/report.ts';
import type { Growable } from '../src/sim/scenarios.ts';

// CLAUDE.md, "report what hangs on an assumption as a band, not as one date"; docs/LIVING_STRUCTURE_JOINS.md, the
// table "The assumptions this rests on" ("each gets a sensitivity run": seasons from bind to each state, share of
// joins that take, state from which a join conducts) and "Whether a join takes, and how soon" ("if joins grow over
// in two seasons, the cut can come in year 4; if in six, year 8"). Added 8 December 2026.

const here = (p: string) => fileURLToPath(new URL(p, import.meta.url));
const json = (p: string): unknown => JSON.parse(readFileSync(here(p), 'utf8'));
const library = loadGrowable(here('../../../species'));
const rods = readBower(json('../../../examples/crossed-rods.bower.json'), 'crossed-rods.bower.json');
const example = parsePlantingPlan(json('../../../examples/crossed-rods.planting.json'), 'crossed-rods.planting.json');
const END = '2034-12-31';
const UPPER = 'rod.b/leader1~upper';
const make = (plan: PlantingPlan) => (taxa: Growable) => plantingOn(rods.bower, plan, { taxa, years: 8, seed: 7 });

describe('a planned cut below a join is reported as a band of earliest safe dates, on the join assumptions (docs/LIVING_STRUCTURE_JOINS.md, "The assumptions this rests on")', () => {
  const s = joinSensitivity(make(example), library, END);
  const run = (id: string) => s.runs.find((r) => r.id === id)!;
  const cut = (id: string) => run(id).cuts.find((c) => c.cutId === 'free-b')!;
  const safe = (id: string) => cut(id).joins[0]!.safe;

  it('runs as modelled and at each setting of the three assumptions, one run each', () => {
    expect(s.runs.map((r) => r.id)).toEqual(JOIN_SETTINGS.map((x) => x.id));
    expect(new Set(s.runs.map((r) => r.assumption))).toEqual(new Set(['as modelled', 'seasons from bind to each state', 'share of joins that take', 'state from which a join conducts']));
  });

  it('report what hangs on an assumption as a band: the low timings give an earlier safe date than the high ones, in the sensitivity run and in the design report', () => {
    const lo = safe('seasons_low')!;
    const mid = safe('as_modelled')!;
    const hi = safe('seasons_high')!;
    expect(lo.date < mid.date).toBe(true);
    expect(mid.date < hi.date).toBe(true);
    expect(lo.year).toBeLessThan(hi.year);
    // at the low end every state comes at the bottom of its range
    const timing = joinTiming({ how: 'crossed', heldBy: 'tied', bark: 'left' }, 'salix-alba');
    expect(run('seasons_low').joins[0]!.seasons).toEqual(seasonsAtEnd(timing, 'low'));
    expect(run('seasons_high').joins[0]!.seasons).toEqual(seasonsAtEnd(timing, 'high'));
    // the design report gives the same band, from the drawn ranges and the bind day, with no extra run
    const sim = new Simulation(make(example)(library)).runUntil(END);
    const [band] = cutBands(sim);
    expect(band!.safe!.low.date).toBe(lo.date);
    expect(band!.safe!.high.date).toBe(hi.date);
    expect(band!.safe!.drawn!.date).toBe(mid.date);
    const text = formatDesignReport(designReport(sim));
    expect(text).toContain(`cut "free-b" on 2031-01-20 (rod.b, below join "crossing"): earliest safe from ${lo.date} (year ${lo.year})`);
    expect(text).toContain(`to ${hi.date} (year ${hi.year})`);
    expect(text).toContain('rests on provisional seasons');
    // and the plain sentence the note asks for
    const said = formatJoinSensitivity(s);
    expect(said).toContain(`the cut can come on ${lo.date}, year ${lo.year}`);
    expect(said).toContain(`it can come on ${hi.date}, year ${hi.year}`);
  });

  it('the share of joins that take: forced parting makes a planned cut kill what is above, and the report says so', () => {
    expect(cut('as_modelled').outcome).toBe('lives_on');
    expect(cut('parts').outcome).toBe('dies');
    expect(safe('parts')).toBeNull();
    expect(cut('takes').outcome).toBe('lives_on');
    const sim = new Simulation({ ...make(example)(library), joinSetting: { takes: false } }).runUntil(END);
    expect(sim.axes.has(UPPER)).toBe(false);
    expect(sim.joins.joins[0]!.takes).toBe(false);
    const alert = designReport(sim).alerts.find((a) => a.kind === 'cut_before_join_conducts')!;
    expect(alert.text).toContain('took join "crossing"');
    expect(alert.text).toContain('it does not take');
    expect(formatJoinSensitivity(s)).toMatch(/every join parts\s+-\s+no\s+-\s+-\s+dies/);
  });

  it('the state from which a join conducts: moving it later moves the safe date later, and earlier, earlier', () => {
    expect(JOIN_CONDUCTS_FROM.range).toEqual(['grown_over', 'shared_ring']);
    const mid = safe('as_modelled')!.date;
    expect(safe('conducts_later')!.date > mid).toBe(true);
    expect(safe('conducts_earlier')!.date < mid).toBe(true);
    // the planned cut, safe as modelled, comes too early when a join conducts only from a shared ring
    expect(cut('conducts_later').outcome).toBe('dies');
    // and the design report's band moves with it
    const late = new Simulation({ ...make(example)(library), joinConductsFrom: 'shared_ring' }).runUntil(END);
    const asModelled = new Simulation(make(example)(library)).runUntil(END);
    expect(cutBands(late)[0]!.safe!.low.date > cutBands(asModelled)[0]!.safe!.low.date).toBe(true);
  });

  // docs/LIVING_STRUCTURE_JOINS.md, "What it is for": "How thick is each stem on either side of it?", year by year, so
  // that a design's thickness by a phase can be read against it (build order step 4, "The design's bonds").
  it('how thick each stem is, year by year: at the join from the year it was made, and at the foot at every year of the run', () => {
    const j = run('as_modelled').joins[0]!;
    expect(j.madeMm).not.toBeNull();
    expect(j.girth.map((g) => g.year)).toEqual(j.girth.map((_, i) => j.girth[0]!.year + i));
    expect(j.girth.at(-1)).toEqual(j.atJoin);
    expect(j.footByYear.map((y) => y.year)).toEqual([2027, 2028, 2029, 2030, 2031, 2032, 2033, 2034]);
    // the last year's end is the end of the run: the same feet as `foot`
    expect(j.footByYear.at(-1)!.foot).toEqual(j.foot);
    // a stem standing on its roots thickens from year to year
    const a = j.footByYear.map((y) => y.foot.find((f) => f.plantId === 'rod.a')!.mm!);
    for (let i = 1; i < a.length; i++) expect(a[i]!).toBeGreaterThan(a[i - 1]!);
  });
});

describe('a run without binds prints no join band and is unchanged (CLAUDE.md: report what hangs on an assumption as a band)', () => {
  const { binds: _b, cuts: _c, ...bare } = example;
  const plain = new Simulation(make(bare)(library)).runUntil(END);

  it('prints no join band and no joins in its design report', () => {
    const r = designReport(plain);
    expect(r.joins).toBeUndefined();
    const text = formatDesignReport(r);
    expect(text).not.toContain('earliest safe');
    expect(text).not.toContain('JOINS');
  });

  it('is unchanged by a join setting, which only a join sensitivity run sets', () => {
    const set = new Simulation({ ...make(bare)(library), joinSetting: { seasonsAt: 'high', takes: false }, joinConductsFrom: 'shared_ring' }).runUntil(END);
    expect(toRenderData(set)).toEqual(toRenderData(plain));
    expect(set.summaries).toEqual(plain.summaries);
    expect(formatDesignReport(designReport(set))).toBe(formatDesignReport(designReport(plain)));
  });

  it('gives no runs in a join sensitivity run, and says there is nothing to band', () => {
    const s = joinSensitivity(make(bare), library, END);
    expect(s.runs).toEqual([]);
    expect(formatJoinSensitivity(s)).toContain('binds no stems');
  });
});

import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { readBower } from '../src/bower/description.ts';
import { type Vec3, addScaled, v3 } from '../src/math/vec3.ts';
import { loadGrowable } from '../src/node/load-taxa.ts';
import { Simulation } from '../src/sim/engine.ts';
import { param } from '../src/sim/model.ts';
import { plantingOn } from '../src/sim/planting.ts';
import { type PressStem, drawnRadiusMm, findPresses, pressesOf } from '../src/sim/presses.ts';
import { designReport, formatDesignReport, pressAlert } from '../src/sim/report.ts';
import { Timber, blockDistance } from '../src/sim/timber.ts';

// CLAUDE.md, "The timber is the growing surface": visible steel is a cost to be reported and minimised. A stem goes on
// thickening where it was laid, and a stem pressed against a member or a cable cannot grow through it: it grows round
// it, is pinched by it, or takes it in, and steel taken into a living stem is a cost to the building and to the plant.
// So every place where a thickening stem would go into timber or a cable is reported (src/sim/presses.ts), with when
// its surface first reaches it and how deep it would go, and a cable it would take in is named as engulfed. Added 8
// December 2026, after stems were measured going up to 14 mm into the post of the specimen frame at end-of-run
// thickness, mostly where a stem lies at a junction: the foot of a cable at the post, a rail's end against it.

const speciesDir = fileURLToPath(new URL('../../../species', import.meta.url));
const frameFile = fileURLToPath(new URL('../../../examples/specimen-frame.bower.json', import.meta.url));
const library = loadGrowable(speciesDir);
const frame = readBower(JSON.parse(readFileSync(frameFile, 'utf8')), 'examples/specimen-frame.bower.json');
const timber = new Timber(frame.bower);
const PLANTED = 2027;
const LAST_DAY = 3650;
/** The tip radius of white willow, the radius a point of its stem is laid with. */
const TIP_MM = Math.sqrt(param(library.get('salix-alba')!.model, 'thickening.tipRadiusSquaredMm2'));

/**
 * A stem laid by hand up the east face of the post (x = 0.075), on the line y = `y`, from `z0` to `z1`, a point a
 * centimetre, thickening from the tip radius on day 0 to `finalMm` on the last day. `away` may be given point by point.
 */
function stemUpThePost(id: string, y: number, z0: number, z1: number, finalMm: number, away: (z: number) => Vec3 = () => v3(1, 0, 0)): PressStem {
  const contact: Vec3[] = [];
  for (let z = z0; z <= z1 + 1e-9; z += 0.01) contact.push(v3(0.075, y, Math.round(z * 1000) / 1000));
  const n = contact.length;
  return {
    plantId: 'by hand',
    tipRadiusMm: TIP_MM,
    axis: { id, alive: n, contact, away: contact.map((c) => away(c.z)), bornDayAt: contact.map(() => 0), removedDayAt: contact.map(() => null), radiusMm: contact.map(() => finalMm) },
  };
}

/** The first day the surface of point i of a hand-laid stem goes into a host, found by trying every day. */
function dayItReaches(stem: PressStem, i: number, hostId: string): number | null {
  const blocks = timber.blocks.filter((b) => b.hostId === hostId);
  const a = stem.axis;
  const w = timber.thickeningAway(a.contact[i]!, a.away[i]!, a.radiusMm[i]! / 1000);
  for (let day = 0; day <= LAST_DAY; day++) {
    const r = drawnRadiusMm(a.radiusMm[i]!, stem.tipRadiusMm, a.bornDayAt[i]!, LAST_DAY, day) / 1000;
    const centre = addScaled(a.contact[i]!, w, r);
    if (blocks.some((b) => blockDistance(b, centre) < r)) return day;
  }
  return null;
}

describe('every place where a thickening stem presses into the structure is reported', () => {
  it('reports a stem on the post that thickens into the rail crossing beside it, against that rail, from the day its surface reaches it', () => {
    // rail.0 abuts the east face of the post at 0.2 m, its north face 20 mm south of the line the stem lies on
    const stem = stemUpThePost('up the post', 0, 0.1, 0.3, 30);
    const presses = pressesOf(timber, [stem], LAST_DAY);
    expect(presses.map((p) => p.hostId)).toEqual(['rail.0']);
    const p = presses[0]!;
    expect(p.kind).toBe('timber');
    expect(p.held).toBe(true);
    expect(p.outcome).toBe('pressed');
    // 30 mm of stem, 20 mm of room
    expect(p.depthMm).toBeCloseTo(10, 6);
    expect(stem.axis.contact[p.deepestPoint]!.z).toBeGreaterThanOrEqual(0.18);
    expect(stem.axis.contact[p.deepestPoint]!.z).toBeLessThanOrEqual(0.22);
    // no later than the first day the surface of any of its points goes into the rail
    const reach = Math.min(...Array.from({ length: p.toPoint - p.fromPoint + 1 }, (_, k) => dayItReaches(stem, p.fromPoint + k, 'rail.0') ?? Infinity));
    expect(reach).toBeLessThan(LAST_DAY);
    expect(p.firstDay).toBeLessThanOrEqual(reach);
    expect(p.firstDay).toBeGreaterThanOrEqual(reach - 1);
  });

  it('does not report a stem lying on a face against that face, even where it was laid with a way out along the face', () => {
    // a first point that keeps the way out of the stretch before it (along the face of the post, not out of it) would,
    // drawn as laid, thicken into the post by its whole radius: it is drawn thickening out of the face instead
    const along = v3(0, -1, 0);
    const stem = stemUpThePost('on the face', 0, 1.1, 1.3, 30, (z) => (Math.abs(z - 1.2) < 1e-6 ? along : v3(1, 0, 0)));
    const i = stem.axis.contact.findIndex((c) => Math.abs(c.z - 1.2) < 1e-6);
    const post = timber.blocks.filter((b) => b.hostId === 'post');
    const asLaid = addScaled(stem.axis.contact[i]!, along, 0.03);
    expect(Math.min(...post.map((b) => blockDistance(b, asLaid)))).toBeLessThan(1e-9);
    const drawn = timber.thickeningAway(stem.axis.contact[i]!, along, 0.03);
    expect(drawn.x).toBeCloseTo(1, 6);
    expect(pressesOf(timber, [stem], LAST_DAY)).toEqual([]);
  });

  it('names a cable that a stem would go deeper into than the cable is thick as engulfed, and when', () => {
    // the top cable leaves the east face of the post at 2.85 m: a stem up that face thickens round it
    const stem = stemUpThePost('past the top cable', 0, 2.75, 2.95, 30);
    const presses = pressesOf(timber, [stem], LAST_DAY);
    const cable = presses.find((p) => p.hostId === 'cable.top')!;
    expect(cable.kind).toBe('cable');
    expect(cable.hostDiameterMm).toBeCloseTo(5, 6);
    expect(cable.depthMm).toBeGreaterThan(cable.hostDiameterMm!);
    expect(cable.outcome).toBe('engulfed');
    expect(cable.engulfedDay).not.toBeNull();
    expect(cable.engulfedDay!).toBeGreaterThanOrEqual(cable.firstDay);
    expect(cable.engulfedDay!).toBeLessThanOrEqual(LAST_DAY);
    expect(presses.some((p) => p.hostId === 'post')).toBe(false);
    // and the report says so in words: the cable, and the year
    const text = pressAlert(presses, (day) => PLANTED + Math.floor(day / 365))!.text;
    expect(text).toContain('engulfs a cable (cable.top)');
    expect(text).toContain(`the first from ${PLANTED + Math.floor(cable.engulfedDay! / 365)}`);
    expect(text).toContain('steel inside a living stem');
  });
});

describe('reporting presses leaves the run as it was', () => {
  const grow = () => {
    const taxonId = 'salix-alba';
    const plan = { schemaVersion: 1 as const, name: 'a white willow on the specimen frame', plants: [{ plantId: 'specimen', taxonId, stationId: 'foot' }] };
    return new Simulation(plantingOn(frame.bower, plan, { taxa: new Map([[taxonId, library.get(taxonId)!]]), care: 'trained', years: 6, seed: 7, plantingYear: PLANTED }));
  };
  const state = (sim: Simulation) => JSON.stringify([...sim.axes.values()].map((a) => [a.id, a.alive, a.radiusMm, a.contact, a.away, a.bornDayAt, a.removedDayAt]));

  it('changes no stem of the run, and the run grows on to the same framework as one never asked', () => {
    const asked = grow().runUntil(`${PLANTED + 3}-12-31`);
    const before = state(asked);
    const presses = findPresses(asked);
    expect(presses.length).toBeGreaterThan(0);
    expect(state(asked)).toBe(before);
    asked.runUntil(`${PLANTED + 5}-12-31`);
    const left = grow().runUntil(`${PLANTED + 5}-12-31`);
    expect(asked.summarise(asked.plants.get('specimen')!, PLANTED + 5).frameworkM).toBe(left.summarise(left.plants.get('specimen')!, PLANTED + 5).frameworkM);
    expect(state(asked)).toBe(state(left));
  });

  it('puts the presses in the design report, with a sentence for the plant and a line in the text', () => {
    const r = designReport(grow().runUntil(`${PLANTED + 5}-12-31`));
    expect(r.presses.length).toBeGreaterThan(0);
    const alert = r.alerts.find((a) => a.kind === 'presses_structure' && a.plantId === 'specimen')!;
    expect(alert.count).toBe(r.presses.length);
    expect(alert.text).toMatch(/would press into the structure in \d+ places/);
    expect(formatDesignReport(r)).toContain('STEMS AGAINST THE STRUCTURE');
  });
});

import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { readBower } from '../src/bower/description.ts';
import { distance, length } from '../src/math/vec3.ts';
import { loadGrowable } from '../src/node/load-taxa.ts';
import { Simulation } from '../src/sim/engine.ts';
import { plantingOn } from '../src/sim/planting.ts';
import { chooseFace, liePath } from '../src/sim/stem-path.ts';
import { Timber } from '../src/sim/timber.ts';
import type { Axis } from '../src/sim/types.ts';

// CLAUDE.md, "The timber is the growing surface", and the render contract (src/render/contract.ts, RenderStem): a
// supported stem is stored where it touches its support, and its centre stands one radius out from there, so that it
// rests on the timber and thickens outwards from it, never into it. That holds only if the line it touches along is
// on the outside of the wood. Added 7 December 2026, when a stem was found running up the centre line of the post of
// the specimen frame from the joint at its foot, through the post wherever a rail met it, and along the face of a
// rail that lies against every upright it crosses.

const speciesDir = fileURLToPath(new URL('../../../species', import.meta.url));
const frameFile = fileURLToPath(new URL('../../../examples/specimen-frame.bower.json', import.meta.url));
const library = loadGrowable(speciesDir);
const frame = readBower(JSON.parse(readFileSync(frameFile, 'utf8')), 'examples/specimen-frame.bower.json');
const timber = new Timber(frame.bower);

/** One climber of each way of climbing, and a tree. */
const BY_MECHANISM = {
  stem_twining: 'wisteria-sinensis',
  petiole_twining: 'clematis-viticella-etoile-violette',
  aerial_root: 'hedera-helix',
  scramble_and_tie: 'rosa-the-generous-gardener',
  tendril: 'vitis-coignetiae',
  tree: 'salix-alba',
} as const;
const PLANTED = 2027;

function grow(taxonId: string, care: 'trained' | 'untended', years: number): Simulation {
  const plan = { schemaVersion: 1 as const, name: `a specimen of ${taxonId}`, plants: [{ plantId: 'specimen', taxonId, stationId: 'foot' }] };
  const scenario = plantingOn(frame.bower, plan, { taxa: new Map([[taxonId, library.get(taxonId)!]]), care, years, seed: 7, plantingYear: PLANTED });
  return new Simulation(scenario);
}
const axesOf = (sim: Simulation): Axis[] => sim.plants.get('specimen')!.axisIds.map((id) => sim.axes.get(id)!);
const held = (a: Axis, i: number) => length(a.away[i]!) > 0.5;

describe('a stem held on the timber lies on the outside of it', () => {
  it('lays a stem tied along a rail of the two-layer lattice on its open face, not between the rail and the uprights', () => {
    // the rails are fixed to the south of the uprights and touch them: the face that looks north lies against every upright
    const rail = [...frame.bower.graph.edges.values()].find((e) => e.host.id === 'rail.3' && e.axis.length > 0.3)!;
    const path = liePath(rail, { face: chooseFace(rail, timber.wood) });
    for (const a of path.away) expect(a.y).toBeLessThan(-0.99);
    // and an upright, which the rails cross on its south face, on its north face
    const upright = [...frame.bower.graph.edges.values()].find((e) => e.host.id === 'upright.3' && e.axis.length > 0.3)!;
    for (const a of liePath(upright, { face: chooseFace(upright, timber.wood) }).away) expect(a.y).toBeGreaterThan(0.99);
  });

  for (const [mechanism, taxonId] of Object.entries(BY_MECHANISM)) {
    // left untended, a rose that must be tied and a tree that is trained as a rod hold almost nothing: only trained
    const cares = mechanism === 'scramble_and_tie' || mechanism === 'tree' ? (['trained'] as const) : (['trained', 'untended'] as const);
    for (const care of cares) {
      it(`keeps every point a stem of ${taxonId} (${mechanism}, ${care}) touches its support at out of the wood`, () => {
        const sim = grow(taxonId, care, 6).runUntil(`${PLANTED + 5}-12-31`);
        let points = 0;
        for (const a of axesOf(sim)) {
          for (let i = 0; i < a.alive; i++) {
            if (!held(a, i) || a.removedDayAt[i] !== null) continue;
            points++;
            // half a millimetre: a point on a face, give or take rounding
            expect(timber.depth(a.contact[i]!), `${a.id} point ${i} at ${JSON.stringify(a.contact[i])}`).toBeLessThan(5e-4);
          }
        }
        expect(points, taxonId).toBeGreaterThan(50);
        expect(sim.timber.count.failed, taxonId).toBe(0);
      });
    }
  }
});

// The same section of the contract: a flowering side shoot stands free of the support from its first point. That point
// is where it leaves the stem that bears it, so it is on that stem's surface, not on the timber behind the stem.
describe('a side shoot sets out from the surface of the stem that bears it', () => {
  for (const taxonId of ['rosa-the-generous-gardener', 'hydrangea-anomala-subsp-petiolaris', 'salix-alba']) {
    it(`starts every side shoot of ${taxonId} on the surface of its bearer, out of the wood`, () => {
      // in midsummer, when the year's shoots have broken and their bearers have not yet thickened (that is done at the year's end)
      const year = PLANTED + 4;
      const sim = grow(taxonId, 'trained', 5).runUntil(`${year}-07-31`);
      const first = sim.calendar.dayOf(`${year}-01-01`);
      const sides = axesOf(sim).filter((a) => a.role === 'side_shoot' && a.bornDay >= first && a.alive > 0);
      expect(sides.length, taxonId).toBeGreaterThan(5);
      for (const s of sides) {
        const bearer = sim.axes.get(s.parent!.axisId)!;
        const at = s.parent!.pointIndex;
        const r = bearer.radiusMm[at]! / 1000;
        const centre = { x: bearer.contact[at]!.x + bearer.away[at]!.x * r, y: bearer.contact[at]!.y + bearer.away[at]!.y * r, z: bearer.contact[at]!.z + bearer.away[at]!.z * r };
        expect(Math.abs(distance(s.contact[0]!, centre) - r), s.id).toBeLessThan(1e-6);
        expect(timber.depth(s.contact[0]!), s.id).toBe(0);
      }
    });
  }
});

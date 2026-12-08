import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import * as THREE from 'three';
import { describe, expect, it } from 'vitest';
import { EVIDENCE_STATUS, RENDER_CONTRACT, type RenderData, type RenderLeaf, type RenderStem, Timber, parseMorphology, readBower, toRenderData } from '@horti/core';
import { growPlanting } from '../src/plant/grow.ts';
import { LEAF_CLEARANCE, STALK_CLEAR, leafVariation } from '../src/plant/leaf-pose.ts';
import { DEFAULT_LEAF_POSE, type LeafAsset, type LeafPose, leafPoseFrom } from '../src/plant/look.ts';
import type { LodRecord } from '../src/plant/lod.ts';
import { TAXON_IDS, loadLooks, lookFault, lookFor } from '../src/plant/registry.ts';
import { growable } from '../src/plant/scenario.ts';
import { PlantView } from '../src/plant/view.ts';
import { specimenPlan } from '../src/specimen/specimen.ts';
import { camera as makeCamera, materials } from './helpers.ts';

await loadLooks();
const camera = makeCamera();
const V3 = THREE.Vector3;
const DEG = Math.PI / 180;
/** A summer day of the second year of the runs below, when every leaf is fully out. */
const SUMMER = 560;

/** Core frame to three.js: (x, z, -y). */
const three = (x: number, y: number, z: number) => new V3(x, z, -y);

/** A run of one plant of a taxon, its stems and leaves given, every leaf out from day 50 for good. */
function run(taxonId: string, stems: RenderStem[], leaves: Omit<RenderLeaf, 'plantId' | 'firstYear' | 'lastYear' | 'evergreen' | 'bornDay' | 'removedDay'>[]): RenderData {
  return {
    contract: RENDER_CONTRACT,
    scenario: 'leaf pose test',
    start: '2030-01-01',
    lastDay: 729,
    frame: 'right-handed, metres, x east, y north, z up',
    plants: [{ id: 'p', taxonId, label: `A ${taxonId}`, stationId: 's', plantedDay: 0, leafHabit: 'evergreen', flowerDisplay: '' }],
    stems,
    leaves: leaves.map((l) => ({ plantId: 'p', firstYear: 2030, lastYear: null, evergreen: true, bornDay: 50, removedDay: -1, ...l })),
    flowers: [],
    fruits: [],
    appendages: [],
    seasons: [
      { plantId: 'p', year: 2030, budburstDay: 90, growthEndDay: 270, leafFlush: [100, 140], autumnColour: [280, 310], leafFall: [310, 340] },
      { plantId: 'p', year: 2031, budburstDay: 455, growthEndDay: 635, leafFlush: [465, 505], autumnColour: [645, 675], leafFall: [675, 705] },
    ],
    events: [],
    thickening: { tipRadiusMm: 2, exponent: 1 },
    statement: 'test',
    assumptions: Object.fromEntries(EVIDENCE_STATUS.map((status) => [status, 0])) as RenderData['assumptions'],
  };
}

/** A stem of five points from `from` along `run` (core frame), lying on a support whose way out is `away` (zero: on nothing). */
function stem(id: string, from: readonly [number, number, number], step: readonly [number, number, number], away: readonly [number, number, number], radiusMm = [24, 20, 16, 12, 8]): RenderStem {
  const contact: number[] = [];
  const out: number[] = [];
  for (let i = 0; i < 5; i++) {
    contact.push(from[0] + step[0] * i, from[1] + step[1] * i, from[2] + step[2] * i);
    out.push(...away);
  }
  return { id, plantId: 'p', parentId: null, role: 'leader', order: 0, contact, away: out, bornDay: [0, 5, 10, 15, 20], removedDay: [-1, -1, -1, -1, -1], radiusMm };
}

/** Directions a stalk might be given by the data, in the core frame: every way round, into the support and out of it. */
const DIRECTIONS: [number, number, number][] = [];
for (const x of [-1, 0, 1]) for (const y of [-1, 0, 1]) for (const z of [-1, 0, 1]) if (x || y || z) DIRECTIONS.push([x, y, z]);

/** Every leaf instance a view draws, as the leaf program places it on the day shown, before the wind. */
interface Drawn {
  m: THREE.Matrix4;
  blade: THREE.Quaternion;
  /** aState.w + 1 */
  breadth: number;
  seat: THREE.Vector3;
  geometry: THREE.BufferGeometry;
}
function drawnLeaves(view: PlantView): Drawn[] {
  const out: Drawn[] = [];
  view.group.traverse((o) => {
    if (!(o instanceof THREE.InstancedMesh) || o.count === 0 || !o.geometry.getAttribute('aBlade')) return;
    const g = o.geometry;
    const b = g.getAttribute('aBlade');
    const st = g.getAttribute('aState');
    const se = g.getAttribute('aSeat');
    for (let i = 0; i < o.count; i++) {
      const m = new THREE.Matrix4();
      o.getMatrixAt(i, m);
      out.push({ m, blade: new THREE.Quaternion(b.getX(i), b.getY(i), b.getZ(i), b.getW(i)), breadth: 1 + st.getW(i), seat: new V3(se.getX(i), se.getY(i), se.getZ(i)), geometry: g });
    }
  });
  return out;
}

/** Where vertex `k` of a drawn leaf is: the leaf program in shaders.ts for a fully grown leaf, with its seat and without the wind. */
function vertex(d: Drawn, k: number): THREE.Vector3 {
  const position = d.geometry.getAttribute('position');
  const part = d.geometry.getAttribute('aPart');
  const pivot = new V3(part.getX(k), part.getY(k), part.getZ(k));
  const rel = new V3().fromBufferAttribute(position, k).sub(pivot);
  if (part.getW(k) >= 0) {
    rel.x *= d.breadth;
    rel.applyQuaternion(d.blade);
  }
  return rel.add(pivot).applyMatrix4(d.m).add(d.seat);
}

// render/contract.ts, RenderStem: a stem drawn at any time is "contact + away * radius(t)", and RenderLeaf.stemPoint
// says which point a leaf stands on, "so that it can be seated on the stem's surface as the stem thickens".
describe('the seat of a leaf', () => {
  it('puts the foot of its stalk on the surface of the stem point it stands on, at that stem\'s drawn radius, square to the stem, on whatever day it is shown', () => {
    // one stem up the south face of a post, one along the top of a beam, one out in the air
    const stems = [stem('p/up', [0, 0, 0], [0, 0, 0.2], [0, -1, 0]), stem('p/top', [1, 0, 1], [0.15, 0.1, 0], [0, 0, 1]), stem('p/air', [-1, 0, 1], [0.1, -0.1, 0.12], [0, 0, 0])];
    const leaves: Parameters<typeof run>[2] = [];
    stems.forEach((s, k) =>
      [1, 2, 3].forEach((i) =>
        DIRECTIONS.filter((_, j) => j % 3 === (i + k) % 3).forEach((direction) => {
          // the position the data gives is near the point, not on it: the point the data names is the one stood on
          const position: [number, number, number] = [s.contact[3 * i]! + 0.004, s.contact[3 * i + 1]! - 0.003, s.contact[3 * i + 2]! + 0.002];
          leaves.push({ stemId: s.id, position, direction, lengthM: 0.1, stemPoint: i });
        }),
      ),
    );
    const data = run('wisteria-sinensis', stems, leaves);
    const view = new PlantView(data, materials());
    for (const day of [150, 300, SUMMER, 729]) {
      view.update(camera, day, 1);
      const drawn = drawnLeaves(view);
      expect(drawn.length).toBe(leaves.length);
      for (const d of drawn) {
        const foot = new V3().setFromMatrixPosition(d.m);
        // the instance stands on a point of a stem's contact line: find it
        let found: { s: RenderStem; i: number } | null = null;
        for (const s of stems) for (let i = 0; i < 5; i++) if (three(s.contact[3 * i]!, s.contact[3 * i + 1]!, s.contact[3 * i + 2]!).distanceTo(foot) < 1e-6) found = { s, i };
        expect(found, 'the foot is on a point of a stem').not.toBeNull();
        const { s, i } = found!;
        const r = view.timeline.stemRadiusM(s, i, day);
        const centre = foot.clone().addScaledVector(three(s.away[3 * i]!, s.away[3 * i + 1]!, s.away[3 * i + 2]!), r);
        const base = foot.clone().add(d.seat);
        const tangent = three(s.contact[3]! - s.contact[0]!, s.contact[4]! - s.contact[1]!, s.contact[5]! - s.contact[2]!).normalize();
        expect(base.distanceTo(centre), `${s.id} point ${i} day ${day}`).toBeCloseTo(r, 6);
        expect(Math.abs(base.clone().sub(centre).dot(tangent))).toBeLessThan(1e-6);
        // on the side the stalk leaves on
        const stalk = new V3(0, 0, 1).transformDirection(d.m);
        expect(base.clone().sub(centre).dot(stalk)).toBeGreaterThanOrEqual(-1e-9);
      }
    }
    view.dispose();
  });
});

/** The ranges a pose allows, in the units leafVariation gives them. */
function bounds(pose: LeafPose) {
  return {
    insertion: pose.insertionDeg.value! * DEG,
    droop: [pose.droopDeg.value![0] * DEG, pose.droopDeg.value![1] * DEG] as const,
    twist: pose.twistDeg.value! * DEG,
    breadth: pose.breadth.value!,
  };
}

// look.ts, LeafPose: "Each leaf draws its own from where it stands ... never from a random stream of the plant, so a
// frame of a film is the same leaf as the last and nothing in the simulation moves"; CLAUDE.md, no bare numbers about plants.
describe('the variation of a leaf', () => {
  it('is drawn from where it stands: the same place gives the same leaf, and every leaf is within the ranges of its pose', () => {
    const b = bounds(DEFAULT_LEAF_POSE);
    const seen = { insertion: [Infinity, -Infinity], twist: [Infinity, -Infinity] };
    for (let stemIndex = 0; stemIndex < 40; stemIndex++) {
      for (let point = 0; point < 40; point++) {
        for (const ordinal of [0, 1]) {
          const v = leafVariation(stemIndex, point, ordinal, DEFAULT_LEAF_POSE);
          expect(leafVariation(stemIndex, point, ordinal, DEFAULT_LEAF_POSE)).toEqual(v);
          expect(Math.abs(v.insertion)).toBeLessThanOrEqual(b.insertion);
          expect(v.droop).toBeGreaterThanOrEqual(b.droop[0]);
          expect(v.droop).toBeLessThanOrEqual(b.droop[1]);
          expect(Math.abs(v.twist)).toBeLessThanOrEqual(b.twist);
          expect(v.breadth).toBeGreaterThanOrEqual(b.breadth[0]);
          expect(v.breadth).toBeLessThanOrEqual(b.breadth[1]);
          for (const r of v.r) expect(r >= 0 && r < 1).toBe(true);
          seen.insertion = [Math.min(seen.insertion[0]!, v.insertion), Math.max(seen.insertion[1]!, v.insertion)];
          seen.twist = [Math.min(seen.twist[0]!, v.twist), Math.max(seen.twist[1]!, v.twist)];
        }
      }
    }
    // and the leaves do differ: across 3200 places they fill most of each range, both ways
    expect(seen.insertion[0]!).toBeLessThan(-0.9 * b.insertion);
    expect(seen.insertion[1]!).toBeGreaterThan(0.9 * b.insertion);
    expect(seen.twist[0]!).toBeLessThan(-0.9 * b.twist);
    expect(seen.twist[1]!).toBeGreaterThan(0.9 * b.twist);
    // the two leaves of a pair are not one leaf drawn twice
    expect(leafVariation(3, 7, 0, DEFAULT_LEAF_POSE)).not.toEqual(leafVariation(3, 7, 1, DEFAULT_LEAF_POSE));
  });

  it('draws the same plant the same way every time, and a leaf added elsewhere moves no other leaf', () => {
    const s = stem('p/up', [0, 0, 0], [0, 0, 0.2], [0, -1, 0]);
    const leaf = (i: number, direction: [number, number, number]) => ({ stemId: s.id, position: [s.contact[3 * i]!, s.contact[3 * i + 1]!, s.contact[3 * i + 2]!] as [number, number, number], direction, lengthM: 0.1, stemPoint: i });
    const some = [leaf(1, [1, 0, 0.3]), leaf(3, [-1, 0, 0.3])];
    const matrices = (data: RenderData) => {
      const view = new PlantView(data, materials());
      view.update(camera, SUMMER, 1);
      const out = drawnLeaves(view).map((d) => [...d.m.elements, ...d.blade.toArray(), d.breadth].map((x) => x.toFixed(9)).join(','));
      view.dispose();
      return out.sort();
    };
    const first = matrices(run('hedera-helix', [s], some));
    expect(matrices(run('hedera-helix', [s], some))).toEqual(first);
    // a third leaf, listed first, at another point: the two leaves are drawn as they were
    const more = matrices(run('hedera-helix', [s], [leaf(2, [0, 1, 0]), ...some]));
    for (const m of first) expect(more).toContain(m);
  });

  it('has a pose for every taxon, each number with its evidence status, read from the morphology file where the taxon gives one', () => {
    for (const taxonId of TAXON_IDS) {
      if (lookFault(taxonId)) continue;
      for (const asset of Object.values(lookFor(taxonId).leaves)) {
        const pose = asset.pose ?? DEFAULT_LEAF_POSE;
        for (const [key, s] of Object.entries(pose)) {
          expect(EVIDENCE_STATUS, `${taxonId} ${key}`).toContain(s.status);
          expect(s.value, `${taxonId} ${key}`).not.toBeNull();
          if (s.status === 'provisional_design_assumption') expect(s.basis, `${taxonId} ${key}`).toBeTruthy();
        }
      }
    }
    const morphology = parseMorphology(
      {
        schemaVersion: 1,
        taxonId: 'test-taxon',
        characters: { 'leaf.pose.twistDeg': { value: 5, unit: 'degrees', status: 'provisional_design_assumption', basis: 'a test' } },
      },
      'test',
    );
    const pose = leafPoseFrom(morphology);
    expect(pose.twistDeg.value).toBe(5);
    expect(pose.twistDeg.basis).toBe('a test');
    expect(pose.insertionDeg).toBe(DEFAULT_LEAF_POSE.insertionDeg);
  });
});

// leaf-pose.ts, support: "on a stretch the stem holds (`away` not zero), no part of the leaf goes behind the face of
// the support at its foot". CLAUDE.md: the timber is the growing surface; a leaf stands on it, not in it.
describe('a leaf on a stretch its stem holds', () => {
  // up a south face, along the top of a beam, along its underside, and up a face at a slant
  const supports: { name: string; step: [number, number, number]; away: [number, number, number] }[] = [
    { name: 'up a face', step: [0, 0, 0.2], away: [0, -1, 0] },
    { name: 'on top', step: [0.2, 0, 0], away: [0, 0, 1] },
    { name: 'underneath', step: [0, 0.2, 0], away: [0, 0, -1] },
    { name: 'up a slanting face', step: [0.1, 0, 0.17], away: [0.7071, -0.7071, 0] },
  ];

  it('never reaches behind the face of the support it stands on, whichever way the data points it, for every taxon', () => {
    const behind: string[] = [];
    for (const taxonId of TAXON_IDS) {
      if (lookFault(taxonId)) continue;
      const look = lookFor(taxonId);
      for (const form of Object.keys(look.leaves)) {
        for (const { name, step, away } of supports) {
          const s = stem('p/s', [0, 0, 0], step, away);
          const leaves = DIRECTIONS.map((direction, j) => {
            const i = 1 + (j % 3);
            return { stemId: s.id, position: [s.contact[3 * i]!, s.contact[3 * i + 1]!, s.contact[3 * i + 2]!] as [number, number, number], direction, lengthM: 0.12, stemPoint: i, ...(form === 'default' ? {} : { form }) };
          });
          const view = new PlantView(run(taxonId, [s], leaves), materials());
          view.update(camera, SUMMER, 1);
          const out = three(...away).normalize();
          const drawn = drawnLeaves(view);
          expect(drawn.length).toBe(leaves.length);
          for (const d of drawn) {
            const foot = new V3().setFromMatrixPosition(d.m);
            // the stalk leaves the stem outwards
            expect(new V3(0, 0, 1).transformDirection(d.m).dot(out), `${taxonId} ${form} ${name}`).toBeGreaterThanOrEqual(STALK_CLEAR - 1e-6);
            let least = Infinity;
            for (let k = 0; k < d.geometry.getAttribute('position').count; k++) least = Math.min(least, vertex(d, k).sub(foot).dot(out) / 0.12);
            // no vertex behind the face by more than a fiftieth of the leaf's length (the points the viewer checks are
            // each part's furthest along 98 directions, not every vertex)
            if (least < -0.02) behind.push(`${taxonId} ${form} ${name}: ${least.toFixed(3)} of its length`);
          }
          view.dispose();
        }
      }
    }
    expect(behind).toEqual([]);
  });
});

// CLAUDE.md, "The timber is the growing surface": plants twine, lie along and cling to the glulam itself, so a leaf is
// drawn on the outside of it. leaf-pose.ts, clearance: where the timber and cables are given, no drawn blade or stalk
// comes within LEAF_CLEARANCE of a member or cable; a leaf is swung clear about its foot, and one that nothing clears
// within a right angle is not drawn. The render data's leaf directions are not touched.
describe('a leaf of a grown plant drawn on the timber', () => {
  const frame = readBower(JSON.parse(readFileSync(fileURLToPath(new URL('../../../examples/specimen-frame.bower.json', import.meta.url)), 'utf8')), 'specimen-frame.bower.json');
  const timber = new Timber(frame.bower);
  /** How far the foot of a stalk may be inside a member: it sits on the stem, which lies on the member, and the viewer
   * does not check it (FOOT_SHARE in leaf-pose.ts), so it is held to no more than the clearance. A blade gets none. */
  const STALK_FOOT_M = LEAF_CLEARANCE.value!;
  // a climber that twines, one that clings, one that twines and scrambles, and a tree trained as a climber
  const specimens: [string, number][] = [['wisteria-sinensis', 5], ['hedera-helix', 5], ['lonicera-henryi', 5], ['salix-alba', 5]];

  for (const [taxonId, years] of specimens) {
    it(`enters no member or cable: ${taxonId} after ${years} years on the specimen frame, in summer`, { timeout: 300_000 }, () => {
      const { sim } = growPlanting({ bower: frame.bower, plan: specimenPlan(taxonId), viewpoints: frame.viewpoints }, growable(), 'trained', years);
      const data = toRenderData(sim);
      const directions = data.leaves.map((l) => [...l.direction]);
      const view = new PlantView(data, materials(), { timber });
      // the leaf directions of the render data are the core's, and stay as it gave them
      expect(data.leaves.map((l) => [...l.direction])).toEqual(directions);
      const season = data.seasons.filter((s) => s.plantId === data.plants[0]!.id).at(-1)!;
      view.update(camera, Math.round((season.leafFlush[1] + season.autumnColour[0]) / 2), 1);
      const drawn = drawnLeaves(view);
      expect(drawn.length).toBeGreaterThan(0);
      const inside: string[] = [];
      for (const d of drawn) {
        const part = d.geometry.getAttribute('aPart');
        let blade = Infinity;
        let stalk = Infinity;
        for (let k = 0; k < part.count; k++) {
          const v = vertex(d, k);
          const at = timber.distance({ x: v.x, y: -v.z, z: v.y });
          if (part.getW(k) >= 0) blade = Math.min(blade, at);
          else stalk = Math.min(stalk, at);
        }
        if (blade < 0) inside.push(`blade ${(blade * 1000).toFixed(1)} mm in`);
        if (stalk < -STALK_FOOT_M) inside.push(`stalk ${(stalk * 1000).toFixed(1)} mm in`);
      }
      expect(inside, `${taxonId}: leaves drawn inside a member`).toEqual([]);
      // and hiding is the exception: nearly every leaf is swung clear rather than left out
      expect(view.leavesHidden).toBeLessThan(drawn.length / 50);
      view.dispose();
    });
  }
});

// The same clause, where the timber is close set, as on the six-bay radial Bower in drawings-in-code: two deep ribs
// 170 mm apart, a cable down the slot between them and laths across their tops every 300 mm. A thick stem lies along
// the inner face of one rib, and a leaf stands at each of its points every way round, of three climbers whose leaves
// are long (wisteria), broad (vine) and small (ivy). Every level of detail of every drawn blade is checked, at the
// stem's girth on the day shown: whichever level the camera draws, none of it is in a member or the cable.
describe('a leaf in close-set timber', () => {
  const rect = (widthMm: number, depthMm: number) => ({ shape: 'rect', widthMm, depthMm });
  const laths = [0.3, 0.6, 0.9, 1.2].map((x, i) => ({ id: `lath.${i}`, tier: 'sub_lattice', role: 'lath', section: rect(80, 80), material: 'glulam', points: [[x, -0.15, 1.15], [x, 0.4, 1.15]] }));
  const described = {
    schemaVersion: 1,
    id: 'close-set',
    name: 'close-set ribs',
    frame: 'x east, y north, z up, metres',
    members: [
      { id: 'post', tier: 'primary', role: 'post', section: rect(150, 150), material: 'glulam', points: [[0, 0.125, 0], [0, 0.125, 0.89]] },
      { id: 'end.0', tier: 'primary', role: 'rail', section: rect(80, 220), material: 'glulam', points: [[0, -0.04, 1], [0, 0.29, 1]] },
      { id: 'end.1', tier: 'primary', role: 'rail', section: rect(80, 220), material: 'glulam', points: [[1.5, -0.04, 1], [1.5, 0.29, 1]] },
      { id: 'rib.0', tier: 'primary', role: 'rib', section: rect(80, 220), material: 'glulam', points: [[0, 0, 1], [1.5, 0, 1]] },
      { id: 'rib.1', tier: 'primary', role: 'rib', section: rect(80, 220), material: 'glulam', points: [[0, 0.25, 1], [1.5, 0.25, 1]] },
      ...laths,
    ],
    cables: [{ id: 'slot', diameterMm: 4, points: [[0, 0.125, 1], [1.5, 0.125, 1]] }],
    stations: [{ id: 'foot', position: [0.1, 0.125, 0], note: 'at the foot of the post' }],
    viewpoints: [{ id: 'front', label: 'from the south', eye: [0.75, -3, 1.2], target: [0.75, 0.125, 1], fovDeg: 40 }],
  };
  const read = readBower(described, 'close-set');
  const timber = new Timber(read.bower);
  /** The stem: on the inner face of the first rib (y = 40 mm), half way up it, from one end to the other, 18 mm thick at its base. */
  const points = 13;
  const contact: number[] = [];
  const away: number[] = [];
  for (let i = 0; i < points; i++) {
    contact.push(0.15 + 0.1 * i, 0.04, 1);
    away.push(0, 1, 0);
  }
  const radiusMm = Array.from({ length: points }, (_, i) => 18 - i);
  const s: RenderStem = { id: 'p/s', plantId: 'p', parentId: null, role: 'leader', order: 0, contact, away, bornDay: Array.from({ length: points }, (_, i) => 2 * i), removedDay: Array<number>(points).fill(-1), radiusMm };

  for (const [taxonId, lengthM] of [['wisteria-sinensis', 0.24], ['vitis-coignetiae', 0.2], ['hedera-helix', 0.08]] as const) {
    it(`keeps every level of detail of every blade out of the ribs, laths and cable: ${taxonId}, ${lengthM * 1000} mm leaves every way round`, () => {
      const leaves = Array.from({ length: points }, (_, i) => DIRECTIONS.map((direction) => ({ stemId: s.id, position: [contact[3 * i]!, contact[3 * i + 1]!, contact[3 * i + 2]!] as [number, number, number], direction, lengthM, stemPoint: i }))).flat();
      const view = new PlantView(run(taxonId, [s], leaves), materials(), { timber });
      view.update(camera, SUMMER, 1);
      const pools = (view as unknown as { leafPools: { asset: LeafAsset; pool: { records: (LodRecord & { a: Float32Array; leaf: RenderLeaf })[] } }[] }).leafPools;
      const inside: string[] = [];
      let drawn = 0;
      const models = new Map<string, THREE.BufferGeometry>();
      const model = (asset: LeafAsset, variant: number, lod: number) => {
        const key = `${asset.key}/${variant}/${lod}`;
        let g = models.get(key);
        if (!g) models.set(key, (g = asset.make(variant, lod)));
        return g;
      };
      for (const { asset, pool } of pools) {
        for (const r of pool.records) {
          if (!view.timeline.leafDraw(r.leaf, SUMMER).visible) continue;
          drawn++;
          const m = new THREE.Matrix4().fromArray(r.m);
          const d: Drawn = { m, blade: new THREE.Quaternion(r.a[16], r.a[17], r.a[18], r.a[19]), breadth: 1 + r.a[3]!, seat: new V3(r.a[12], r.a[13], r.a[14]), geometry: model(asset, r.variant, 0) };
          for (let lod = 0; lod < asset.lods; lod++) {
            d.geometry = model(asset, r.variant, lod);
            const part = d.geometry.getAttribute('aPart');
            for (let k = 0; k < part.count; k++) {
              if (part.getW(k) < 0) continue;
              const v = vertex(d, k);
              const at = timber.distance({ x: v.x, y: -v.z, z: v.y });
              if (at < 0) inside.push(`point ${r.leaf.stemPoint} level ${lod}: ${(at * 1000).toFixed(1)} mm in`);
            }
          }
        }
      }
      expect(drawn + view.leavesHidden).toBe(leaves.length);
      expect(inside, `${taxonId}: blades inside the timber`).toEqual([]);
      // nearly every leaf is turned clear rather than left out, even given every way round, into the rib, in a slot
      // narrower than a vine leaf is long: the few left out are wedged there, with no way out that clears them
      expect(view.leavesHidden, `${taxonId}: ${view.leavesHidden} of ${leaves.length} not drawn`).toBeLessThan(leaves.length / 25);
      view.dispose();
    });
  }
});

import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import * as THREE from 'three';
import { beforeAll, describe, expect, it } from 'vitest';
import { Timber, blockDistance, parsePlantingPlan, readBower, toRenderData, type Block, type RenderData, type RenderJoin } from '@horti/core';
import { RenderTimeline } from '../src/plant/adapter.ts';
import { growPlanting } from '../src/plant/grow.ts';
import { JOIN_DRAWING, JoinRig } from '../src/plant/joins.ts';
import { loadLooks } from '../src/plant/registry.ts';
import { growable } from '../src/plant/scenario.ts';
import { PlantView } from '../src/plant/view.ts';
import { buildWoodGeometry } from '../src/plant/wood.ts';
import { camera as makeCamera, materials } from './helpers.ts';

// docs/LIVING_STRUCTURE_JOINS.md, "Drawing it": the viewer draws a tie while a join is held, the bark closing over as
// it grows over, and a split if it parts; and (Build order) every run without joins is left as it was.

const here = (p: string) => fileURLToPath(new URL(p, import.meta.url));
const read = (name: string) => JSON.parse(readFileSync(here(`../../../examples/${name}`), 'utf8'));

let run: RenderData;
let join: RenderJoin;
let blocks: readonly Block[];

beforeAll(async () => {
  await loadLooks();
  const frame = readBower(read('crossed-rods.bower.json'), 'crossed-rods.bower.json');
  const plan = parsePlantingPlan(read('crossed-rods.planting.json'), 'crossed-rods.planting.json');
  run = toRenderData(growPlanting({ bower: frame.bower, plan, viewpoints: [] }, growable(), 'trained', 6).sim);
  blocks = new Timber(frame.bower).blocks;
  const tied = (run.joins ?? []).find((j) => j.tie && j.tie.offDay >= 0 && j.states.some((s) => s.state === 'grown_over'));
  if (!tied) throw new Error('the crossed-rods run should have a tied join whose tie comes off and which grows over');
  join = tied;
}, 180_000);

const rigOf = (data: RenderData, frame: readonly Block[] = []) => new JoinRig(data, { tie: new THREE.MeshBasicMaterial(), screw: new THREE.MeshBasicMaterial(), depth: new THREE.MeshBasicMaterial() }, () => [365, 730], frame);
/** The tie's vertices as last built, in the three.js frame. */
const tieOf = (rig: JoinRig): THREE.Vector3[] => {
  const p = (rig.group.getObjectByName('joins:ties') as THREE.Mesh).geometry.getAttribute('position');
  return Array.from({ length: p?.count ?? 0 }, (_, i) => new THREE.Vector3().fromBufferAttribute(p, i));
};
/** How far a point (three.js frame) is outside the nearest timber, m: less than zero inside it. */
const intoTimber = (v: THREE.Vector3) => Math.min(...blocks.filter((b) => b.timber).map((b) => blockDistance(b, { x: v.x, y: -v.z, z: v.y })));
const dayOf = (j: RenderJoin, state: string) => j.states.find((s) => s.state === state)!.day;
/** The run with only `j` among its joins, so that the rig's one slot is it. */
const only = (j: RenderJoin): RenderData => ({ ...run, joins: [j] });

describe('LIVING_STRUCTURE_JOINS.md, Drawing it: a tie is drawn while a join is held', () => {
  it('draws no tie before onDay or from offDay, and one in between', () => {
    const data = only(join);
    const t = new RenderTimeline(data);
    const rig = rigOf(data);
    const { onDay, offDay } = join.tie!;
    const shown = (day: number) => {
      rig.update(t, day);
      return rig.tieVertices;
    };
    expect(t.joinDraw(join, onDay - 1).tieHoldsM).toBeNull();
    expect(shown(onDay - 1)).toBe(0);
    expect(t.joinDraw(join, onDay).tieHoldsM).toBeGreaterThan(0);
    expect(shown(onDay + 1)).toBeGreaterThan(0);
    expect(shown(Math.floor((onDay + offDay) / 2))).toBeGreaterThan(0);
    expect(t.joinDraw(join, offDay).tieHoldsM).toBeNull();
    expect(shown(offDay)).toBe(0);
    expect(shown(offDay + 200)).toBe(0);
    // a tied join is not screwed
    expect(rig.screwVertices).toBe(0);
    rig.dispose();
  });
});

describe('LIVING_STRUCTURE_JOINS.md, Drawing it: the tie goes round the stems and the member they lie on, and never into timber', () => {
  const at = (j: RenderJoin) => new THREE.Vector3(j.position[0], j.position[2], -j.position[1]);
  it('draws a tie that holds stems far thicker than the rods loose round them and the lath, its band its own width, and none of it in the wood', () => {
    expect(join.tie!.holds[0]!.holdsMm).toBe(22);
    const data = only(join);
    const t = new RenderTimeline(data);
    const rig = rigOf(data, blocks);
    for (const day of [join.tie!.onDay + 1, join.tie!.onDay + 200, join.tie!.offDay - 1]) {
      rig.update(t, day);
      const tie = tieOf(rig);
      expect(tie.length).toBeGreaterThan(0);
      expect(Math.min(...tie.map(intoTimber))).toBeGreaterThan(0);
      // round the lath too: it reaches behind the lath's back face, 40 mm behind the rods
      expect(Math.min(...tie.map((v) => v.z))).toBeLessThan(at(join).z - 0.04);
      // the band is its drawn width (two turns, a little apart), not the loop's 22 mm, and it hangs near the crossing
      const ys = tie.map((v) => v.y);
      const band = JOIN_DRAWING.tieBandMm.value! / 1000;
      expect(Math.max(...ys) - Math.min(...ys)).toBeLessThan(1.5 * band);
      expect(Math.max(...tie.map((v) => v.distanceTo(at(join))))).toBeLessThan(0.1);
    }
    rig.dispose();
  });

  it('draws the faces of the band outwards, whichever of the two stems is the lower: its outside is seen, not its inside', () => {
    // three.js draws a triangle whose corners run anticlockwise as seen: the side its winding faces is the side drawn.
    // Each face of the band is wound to face the way its normals say, with the join's ends in either order.
    const reversed: RenderJoin = { ...join, ends: [join.ends[1]!, join.ends[0]!] };
    for (const j of [join, reversed]) {
      const data = only(j);
      const rig = rigOf(data, blocks);
      rig.update(new RenderTimeline(data), j.tie!.onDay + 200);
      const g = (rig.group.getObjectByName('joins:ties') as THREE.Mesh).geometry;
      const pos = g.getAttribute('position');
      const nor = g.getAttribute('normal');
      const idx = g.getIndex()!;
      let against = 0;
      let counted = 0;
      for (let k = 0; k < idx.count; k += 3) {
        const [a, b, c] = [0, 1, 2].map((m) => idx.getX(k + m));
        const p = [a, b, c].map((i) => new THREE.Vector3().fromBufferAttribute(pos, i!));
        const wound = new THREE.Vector3().crossVectors(p[1]!.clone().sub(p[0]!), p[2]!.clone().sub(p[0]!));
        if (wound.length() < 1e-12) continue;
        const n = [a, b, c].reduce((sum, i) => sum.add(new THREE.Vector3().fromBufferAttribute(nor, i!)), new THREE.Vector3());
        counted++;
        if (wound.normalize().dot(n.normalize()) < 0) against++;
      }
      expect(counted).toBeGreaterThan(100);
      expect(against).toBe(0);
      rig.dispose();
    }
  });

  it('draws a tie the stems have outgrown sunk into their bark, and still not into the lath', () => {
    const tight: RenderJoin = { ...join, tie: { ...join.tie!, holds: [{ day: join.tie!.onDay, holdsMm: 1 }] } };
    const data = only(tight);
    const t = new RenderTimeline(data);
    const loose = rigOf(only(join), blocks);
    const rig = rigOf(data, blocks);
    const day = join.tie!.offDay - 1;
    rig.update(t, day);
    loose.update(new RenderTimeline(only(join)), day);
    const tie = tieOf(rig);
    expect(Math.min(...tie.map(intoTimber))).toBeGreaterThan(0);
    // the tight one stands out from the lath's face less far than the loose one: it is sunk into the rods
    const out = (vs: THREE.Vector3[]) => Math.max(...vs.map((v) => v.z));
    expect(out(tie)).toBeLessThan(out(tieOf(loose)));
    rig.dispose();
    loose.dispose();
  });
});

describe('LIVING_STRUCTURE_JOINS.md, Drawing it: the tie goes round wide slanted members where they cross, and round a stem held off one', () => {
  it('draws the band round both ribs and both stems across its whole width, not as a fin off the stems', async () => {
    // two ribs 220 mm wide leaning in to cross in their plane, flush in one layer, crossing in the middle of a straight
    // piece of each (27 of them), and a willow led up each; the second
    // held 30 mm off its rib's face to lie over the first (TrainingPlan.offFaceM), as a design leaves room for it
    const rib = (id: string, x0: number, x1: number) => ({ id, tier: 'primary', role: 'rib', section: { shape: 'rect', widthMm: 80, depthMm: 220 }, points: Array.from({ length: 28 }, (_, k) => [x0 + ((x1 - x0) * k) / 27, 0, (2.4 * k) / 27]) });
    const frame = readBower({ schemaVersion: 1, id: 'x', name: 'two ribs crossed', frame: 'x east, y north, z up, metres', members: [rib('A', 0, 1.6), rib('B', 1.6, 0)], stations: [{ id: 'a', position: [0.1, -0.3, 0] }, { id: 'b', position: [1.5, -0.3, 0] }] }, 'two ribs');
    const plan = parsePlantingPlan({
      schemaVersion: 1,
      name: 'two willows crossed',
      plants: [
        { plantId: 'A', taxonId: 'salix-alba', stationId: 'a', train: { along: ['A'], faceToward: [0, -1, 0] }, stock: { lengthM: 2.4 } },
        { plantId: 'B', taxonId: 'salix-alba', stationId: 'b', train: { along: ['B'], faceToward: [0, -1, 0], offFaceM: 0.03 }, stock: { lengthM: 2.4 } },
      ],
      binds: [{ id: 'X', plants: ['A', 'B'], at: [0.8, -0.05, 1.2], how: 'crossed', heldBy: 'tied', bark: 'left', year: 2027, date: '03-12' }],
    });
    const data = toRenderData(growPlanting({ bower: frame.bower, plan, viewpoints: [] }, growable(), 'trained', 2).sim);
    const x = data.joins![0]!;
    const rig = rigOf(data, new Timber(frame.bower).blocks);
    rig.update(new RenderTimeline(data), x.day + 100);
    const tie = tieOf(rig);
    // the ribs lean in alike, so the band's width runs up the crossing: its lowest and highest strips each go round the
    // two ribs, from over the stems in front to behind the ribs' back face (the section is turned with its 80 mm
    // through the plane, so that face is 40 mm behind the line), the same depth front to back and the same width across
    const ys = tie.map((v) => v.y);
    const [lo, hi] = [Math.min(...ys), Math.max(...ys)];
    const strip = (from: number, to: number) => tie.filter((v) => v.y >= lo + from * (hi - lo) && v.y <= lo + to * (hi - lo));
    const depth = (vs: THREE.Vector3[]) => Math.max(...vs.map((v) => v.z)) - Math.min(...vs.map((v) => v.z));
    const across = (vs: THREE.Vector3[]) => Math.max(...vs.map((v) => v.x)) - Math.min(...vs.map((v) => v.x));
    const [bottom, top] = [strip(0, 0.2), strip(0.8, 1)];
    expect(Math.min(...bottom.map((v) => v.z))).toBeLessThan(-0.035);
    expect(Math.min(...top.map((v) => v.z))).toBeLessThan(-0.035);
    expect(Math.abs(depth(top) - depth(bottom))).toBeLessThan(0.01);
    expect(Math.abs(across(top) - across(bottom))).toBeLessThan(0.02);
    expect(across(top)).toBeGreaterThan(0.2);
    rig.dispose();
  }, 60_000);
});

describe('LIVING_STRUCTURE_JOINS.md, Drawing it: the bark closing over as it grows over', () => {
  it('draws no closing before grown_over, and a closing after it that is full by shared_ring', () => {
    const data = only(join);
    const t = new RenderTimeline(data);
    const rig = rigOf(data);
    const grown = dayOf(join, 'grown_over');
    rig.update(t, join.day + 1);
    expect(rig.dayOf(0).closing).toBe(0);
    rig.update(t, grown - 1);
    expect(rig.dayOf(0).closing).toBe(0);
    expect(t.joinDraw(join, grown - 1).closed).toBe(0);
    rig.update(t, grown + 30);
    expect(rig.dayOf(0).closing).toBeGreaterThan(0);
    expect(t.joinDraw(join, grown + 30).closed).toBeGreaterThan(0);
    const ring = join.states.find((s) => s.state === 'shared_ring');
    if (ring) expect(t.joinDraw(join, ring.day).closed).toBe(1);
    // held, never split
    expect(rig.dayOf(0).split).toBe(0);
    rig.dispose();
  });
});

describe('LIVING_STRUCTURE_JOINS.md, Drawing it: a split if it parts', () => {
  it('draws a parted join apart, with no closing and no tie', () => {
    const partedDay = join.tie!.onDay + 40;
    const parted: RenderJoin = { ...join, states: [...join.states.filter((s) => s.day < partedDay), { state: 'parted', day: partedDay }], partedBy: 'did_not_take' };
    const data = only(parted);
    const t = new RenderTimeline(data);
    const rig = rigOf(data);
    for (const day of [partedDay, partedDay + 400, dayOf(join, 'grown_over') + 30]) {
      const draw = t.joinDraw(parted, day);
      expect(draw.parted).toBe(true);
      expect(draw.closed).toBe(0);
      expect(draw.tieHoldsM).toBeNull();
      rig.update(t, day);
      expect(rig.dayOf(0).closing).toBe(0);
      expect(rig.dayOf(0).split).toBeGreaterThan(0);
      expect(rig.tieVertices).toBe(0);
    }
    rig.dispose();
  });
});

describe('LIVING_STRUCTURE_JOINS.md, Build order: every run without joins is left as it was', () => {
  it('draws the wood of a run without joins as buildWoodGeometry does with no joins, with no join attribute set and no joins group', () => {
    const data: RenderData = { ...run, joins: [] };
    const view = new PlantView(data, materials());
    view.update(makeCamera(), data.lastDay, 1);
    expect(view.joins).toBeNull();
    expect(view.group.getObjectByName('joins')).toBeUndefined();
    let vertices = 0;
    let indices = 0;
    view.group.traverse((o) => {
      if (!(o instanceof THREE.Mesh) || !o.geometry.getAttribute('aJoin')) return;
      vertices += o.geometry.getAttribute('position').count;
      indices += o.geometry.index!.count;
      expect((o.geometry.getAttribute('aJoin').array as Float32Array).every((v) => v === 0)).toBe(true);
    });
    const plain = buildWoodGeometry(data.stems, (at) => at).geometry;
    const empty = buildWoodGeometry(data.stems, (at) => at, new Map()).geometry;
    expect(vertices).toBe(plain.getAttribute('position').count);
    expect(indices).toBe(plain.index!.count);
    expect(empty.getAttribute('position').count).toBe(plain.getAttribute('position').count);
    expect(empty.index!.count).toBe(plain.index!.count);
    expect(Array.from(empty.getAttribute('position').array as Float32Array)).toEqual(Array.from(plain.getAttribute('position').array as Float32Array));
    view.dispose();
  });

  it('refines and marks only the stems at a join', () => {
    const rig = rigOf(only(join));
    const plain = buildWoodGeometry(run.stems, (at) => at).geometry;
    const joined = buildWoodGeometry(run.stems, (at) => at, rig.zones).geometry;
    expect(joined.getAttribute('position').count).toBeGreaterThan(plain.getAttribute('position').count);
    const marks = joined.getAttribute('aJoin').array as Float32Array;
    expect(marks.some((v) => v > 0)).toBe(true);
    expect(marks.some((v) => v === 0)).toBe(true);
    rig.dispose();
  });
});

import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { type RenderData, type RenderStem, readBower, toRenderData } from '@horti/core';
import { growPlanting } from '../src/plant/grow.ts';
import { growable } from '../src/plant/scenario.ts';
import { BRANCH_COLLAR, buildWoodGeometry, ring, ringCut, ringScale } from '../src/plant/wood.ts';
import { specimenPlan } from '../src/specimen/specimen.ts';

// PROJECT_CONTEXT.md section 3.2: a Bower in winter "can be beautiful because of visible timber, woody branching";
// CLAUDE.md, "Visuals are proof". Where a stem joins the one that bears it the two are drawn as one piece of wood, with
// no gap and no seam: the stem starts inside its bearer on every day both are there, and swells into a collar where it
// leaves the bearer's surface (branch-collar anatomy, Shigo 1985; the numbers are BRANCH_COLLAR's, provisional). A tube
// is shut at both ends, and where a cut took the rest of a stem ("Pruning removes lineage") its end is a flat cut face.

const TIP = 0.002;
const EXP = 1.35;

/** The render data's thickening, for a run of `lastDay` days. */
const clockOf = (lastDay: number) => ({ tip: TIP, exp: EXP, lastDay });
type Clock = ReturnType<typeof clockOf>;

/**
 * Where the wood program (shaders.ts) puts vertex `v` on `day`, without its furrows (which only ever cut inwards) or
 * the wind: the contract's  centre = contact + away * radius(t), then out along the ring's normal by its skin.
 */
function drawn(g: THREE.BufferGeometry, v: number, day: number, c: Clock): { p: THREE.Vector3; skin: number; centre: THREE.Vector3; alive: number; w: number } {
  const pos = g.getAttribute('position');
  const nor = g.getAttribute('normal');
  const life = g.getAttribute('aLife');
  const sup = g.getAttribute('aSup');
  const born = life.getX(v);
  const alive = born <= day && day <= life.getY(v) - 0.001 ? 1 : 0;
  const age = Math.min(1, Math.max(0, (day - born) / Math.max(c.lastDay - born, 1)));
  const r = (c.tip + Math.max(life.getZ(v) - c.tip, 0) * age ** c.exp) * Math.min(1, Math.max(0, day - born));
  const centre = new THREE.Vector3(pos.getX(v), pos.getY(v), pos.getZ(v)).addScaledVector(new THREE.Vector3(sup.getX(v), sup.getY(v), sup.getZ(v)), r);
  const skin = r * ringScale(sup.getW(v));
  const p = centre.clone().addScaledVector(new THREE.Vector3(nor.getX(v), nor.getY(v), nor.getZ(v)), skin * alive);
  return { p, skin, centre, alive, w: sup.getW(v) };
}

/** The rings of a geometry, stem by stem: each a run of vertices with the same place, days and drawing. */
function ringsOf(g: THREE.BufferGeometry): { stem: number; first: number; count: number }[][] {
  const pos = g.getAttribute('position');
  const life = g.getAttribute('aLife');
  const sup = g.getAttribute('aSup');
  const anc = g.getAttribute('aAnchor');
  const key = (v: number) => [pos.getX(v), pos.getY(v), pos.getZ(v), life.getX(v), life.getY(v), sup.getW(v)].join();
  const stems: { stem: number; first: number; count: number }[][] = [];
  let phase = NaN;
  for (let v = 0; v < pos.count; v++) {
    if (anc.getW(v) !== phase) {
      phase = anc.getW(v);
      stems.push([]);
    }
    const rings = stems.at(-1)!;
    const last = rings.at(-1);
    if (last && key(last.first) === key(v)) last.count++;
    else rings.push({ stem: stems.length - 1, first: v, count: 1 });
  }
  return stems;
}

const core = (x: number, y: number, z: number) => [x, y, z];

/** A leader on a post, 1 m up its east face, laid down over its first 50 days and 30 mm thick at the end of a two-year run. */
function leader(): RenderStem {
  const contact: number[] = [];
  const away: number[] = [];
  for (let i = 0; i <= 5; i++) {
    contact.push(...core(0, 0, 0.2 * i));
    away.push(...core(1, 0, 0));
  }
  return { id: 'L', plantId: 'p', parentId: null, role: 'leader', order: 0, contact, away, bornDay: [0, 10, 20, 30, 40, 50], removedDay: [-1, -1, -1, -1, -1, -1], radiusMm: [30, 28, 26, 24, 22, 20] };
}

/**
 * A shoot that point 3 of the leader bears from day 200, leaving it at 60 degrees: `onSurface` starts it on the
 * leader's surface as it then was (as the engine starts a flowering side shoot), otherwise where the leader touches
 * its post (as it starts a whip), from where it passes out through the leader.
 */
function shoot(onSurface: boolean, id = onSurface ? 'S' : 'W'): RenderStem {
  const R = 0.012;
  const dir = [Math.sin(Math.PI / 3), 0, Math.cos(Math.PI / 3)];
  const start = onSurface ? [2 * R, 0, 0.6] : [0, 0, 0.6];
  const contact: number[] = [];
  const away: number[] = [];
  for (let i = 0; i < 5; i++) {
    contact.push(start[0]! + dir[0]! * 0.1 * i, 0, start[2]! + dir[2]! * 0.1 * i);
    away.push(...(i === 0 && !onSurface ? core(1, 0, 0) : core(0, 0, 0)));
  }
  return { id, plantId: 'p', parentId: 'L', role: onSurface ? 'side_shoot' : 'whip', order: 1, contact, away, bornDay: [200, 201, 202, 203, 204], removedDay: [-1, -1, -1, -1, -1], radiusMm: [4.5, 4, 3.5, 3, 2.5] };
}

/** Distance from `p` to the drawn centre line of the leader on `day`, and its drawn radius there. */
function fromLeader(L: RenderStem, p: THREE.Vector3, day: number, c: Clock): { d: number; R: number } {
  // three.js (x, z, -y) of core (x, y, z): the leader stands along three.js y, its centre one radius out along x
  const i = Math.min(5, Math.max(0, Math.round(p.y / 0.2)));
  const born = L.bornDay[i]!;
  const age = Math.min(1, Math.max(0, (day - born) / Math.max(c.lastDay - born, 1)));
  const R = c.tip + (L.radiusMm[i]! / 1000 - c.tip) * age ** c.exp;
  return { d: Math.hypot(p.x - R, p.z), R };
}

describe('a stem joins the stem that bears it as one piece of wood', () => {
  const c = clockOf(729);
  const L = leader();

  for (const onSurface of [true, false]) {
    it(`starts inside its bearer on every day both are there, with no gap, ${onSurface ? 'from the bearer’s surface' : 'from where the bearer touches its support'}`, () => {
      const S = shoot(onSurface);
      const g = buildWoodGeometry([L, S]).geometry;
      const [, child] = ringsOf(g);
      // shut, then a ring inside the bearer, then its own points
      const [shut, inner] = child!;
      expect(g.getAttribute('aSup').getW(shut!.first)).toBe(0);
      for (const day of [201, 230, 400, 600, 729]) {
        const at = (v: number) => drawn(g, v, day, c);
        // the first ring is drawn shut to one point
        for (let v = shut!.first; v < shut!.first + shut!.count; v++) expect(at(v).p.distanceTo(at(shut!.first).p)).toBeLessThan(1e-9);
        // and it and the next are inside the bearer as it is drawn on that day
        for (const r of [shut!, inner!]) {
          for (let v = r.first; v < r.first + r.count; v++) {
            const { d, R } = fromLeader(L, at(v).p, day, c);
            expect(d).toBeLessThan(R);
          }
        }
      }
      g.dispose();
    });
  }

  it('swells into a collar where it leaves its bearer, which fades to its own radius and grows with it', () => {
    const S = shoot(true);
    const g = buildWoodGeometry([L, S]).geometry;
    const [, child] = ringsOf(g);
    const flare = BRANCH_COLLAR.flare.value!;
    expect(BRANCH_COLLAR.flare.status).toBe('provisional_design_assumption');
    expect(BRANCH_COLLAR.lengthDiameters.status).toBe('provisional_design_assumption');
    const scales = child!.map((r) => g.getAttribute('aSup').getW(r.first));
    // its widest ring is the collar's full flare (the leader is far thicker than the shoot, so the flare is not held back)
    expect(Math.max(...scales)).toBeCloseTo(flare, 6);
    // and the collar fades: from its widest ring to the stem's own radius, never widening again
    const widest = scales.lastIndexOf(Math.max(...scales));
    const after = scales.slice(widest, -1);
    for (let k = 1; k < after.length; k++) expect(after[k]!).toBeLessThanOrEqual(after[k - 1]! + 1e-9);
    expect(after.at(-1)).toBe(1);
    // its widest ring stands where the shoot's centre line leaves the bearer's surface, as both are at the end of the run
    expect(Math.abs(fromLeader(L, drawn(g, child![widest]!.first, 729, c).centre, 729, c).d - fromLeader(L, drawn(g, child![widest]!.first, 729, c).centre, 729, c).R)).toBeLessThan(1e-3);
    // and it is back to the stem's own radius its stated length on, in the shoot's diameters at its foot
    const pos = g.getAttribute('position');
    const at = (r: { first: number }) => new THREE.Vector3(pos.getX(r.first), pos.getY(r.first), pos.getZ(r.first));
    const back = child!.findIndex((r, k) => k > widest && scales[k] === 1);
    expect(at(child![back]!).distanceTo(at(child![widest]!))).toBeCloseTo(BRANCH_COLLAR.lengthDiameters.value! * 2 * 0.0045, 6);
    // the collar is the flare times the stem's radius on the day shown, by the contract's thickening: it grows as the stem does
    const life = g.getAttribute('aLife');
    let before = 0;
    for (const day of [230, 500, 729]) {
      const v = child![widest]!.first;
      const born = life.getX(v);
      const own = TIP + (life.getZ(v) - TIP) * Math.min(1, (day - born) / (729 - born)) ** EXP;
      const collar = drawn(g, v, day, c).skin;
      expect(collar).toBeCloseTo(flare * own, 9);
      expect(collar).toBeGreaterThan(before);
      before = collar;
    }
    g.dispose();
  });

  it('has no collar where it is as thick as its bearer: none is drawn wider than the stem that bears it', () => {
    const S = { ...shoot(true), radiusMm: [30, 28, 26, 24, 22] };
    const g = buildWoodGeometry([L, S]).geometry;
    const [, child] = ringsOf(g);
    const scales = child!.map((r) => g.getAttribute('aSup').getW(r.first));
    expect(Math.max(...scales)).toBe(1);
    g.dispose();
  });
});

describe('a tube is shut at both ends, and a cut shows a cut face', () => {
  const c = clockOf(729);

  it('draws the first and last ring of a stem shut, on every day the stem is there', () => {
    const g = buildWoodGeometry([leader()]).geometry;
    const [rings] = ringsOf(g);
    for (const r of [rings![0]!, rings!.at(-1)!]) {
      for (const day of [60, 400, 729]) {
        const p0 = drawn(g, r.first, day, c).p;
        for (let v = r.first; v < r.first + r.count; v++) expect(drawn(g, v, day, c).p.distanceTo(p0)).toBeLessThan(1e-9);
      }
    }
    g.dispose();
  });

  it('shows a flat face where a cut took the rest of a stem, from the day of the cut and not before', () => {
    const L = { ...leader(), removedDay: [-1, -1, -1, -1, 300, 300] };
    const g = buildWoodGeometry([L]).geometry;
    const [rings] = ringsOf(g);
    const w = (r: { first: number }) => g.getAttribute('aSup').getW(r.first);
    const rim = rings!.findIndex((r) => w(r) === ring.cutRim);
    expect(rim).toBeGreaterThan(0);
    const kept = rings![rim - 1]!;
    const face = rings![rim + 1]!;
    expect(w(face)).toBe(ring.cutFace);
    const count = kept.count;
    for (const day of [299, 301, 729]) {
      const at = (r: { first: number }, j: number) => drawn(g, r.first + j, day, c);
      for (let j = 0; j < count; j++) {
        // the rim is the edge of the last point that is kept
        expect(at(rings![rim]!, j).p.distanceTo(at(kept, j).p)).toBeLessThan(1e-9);
        if (day < 300) {
          // before the cut the face stands with the rim: nothing shows, and the stem runs on
          expect(at(face, j).p.distanceTo(at(kept, j).p)).toBeLessThan(1e-9);
          expect(ringCut(w(face), at(face, j).alive)).toBe(0);
        } else {
          // from the cut the face closes on to the centre of the kept point, in its plane: a flat disc, drawn as a cut face
          expect(at(face, j).p.distanceTo(at(kept, j).centre)).toBeLessThan(1e-9);
          expect(ringCut(w(face), at(face, j).alive)).toBe(1);
          expect(ringCut(w(rings![rim]!), at(rings![rim]!, j).alive)).toBe(1);
        }
      }
    }
    g.dispose();
  });

  // docs/LIVING_STRUCTURE_JOINS.md, "Cutting across a join": a cut removes whatever is left with no way down to roots; a
  // way down may pass through a join once it conducts. What is above such a cut lives on, as a stem of its own whose
  // base is the cut (`baseCutDay`), and both sides of the cut show a face from the day of the cut.
  it('draws the part above a cut that lives on through a join running on from the stub, and with a cut face at its base from the day of the cut', () => {
    // the stub keeps points 0 to 3; point 4 went with the cut on day 300, and what was above lives on from it
    const stub: RenderStem = { ...leader(), contact: leader().contact.slice(0, 15), away: leader().away.slice(0, 15), bornDay: [0, 10, 20, 30, 40], removedDay: [-1, -1, -1, -1, 300], radiusMm: [30, 28, 26, 24, 22] };
    const upper: RenderStem = { ...leader(), id: 'L~upper', parentId: 'L', contact: leader().contact.slice(12), away: leader().away.slice(12), bornDay: [40, 50], removedDay: [-1, -1], radiusMm: [22, 20], baseCutDay: 300 };
    const g = buildWoodGeometry([stub, upper]).geometry;
    const [low, high] = ringsOf(g);
    const w = (r: { first: number }) => g.getAttribute('aSup').getW(r.first);
    // no collar and no shut end at its foot: a face, a rim, then its own points
    expect(high!.map(w)).toEqual([ring.cutFace, ring.cutRim, 1, 1, 0]);
    // the stub ends in its own cut face at its last kept point
    const rim = low!.findIndex((r) => w(r) === ring.cutRim);
    expect(w(low![rim + 1]!)).toBe(ring.cutFace);
    const [face, edge, first] = high!;
    const count = first!.count;
    for (const day of [299, 300, 729]) {
      const at = (r: { first: number }, j: number) => drawn(g, r.first + j, day, c);
      for (let j = 0; j < count; j++) {
        expect(at(edge!, j).p.distanceTo(at(first!, j).p)).toBeLessThan(1e-9);
        if (day < 300) {
          // before the cut the face stands open with the rim, and nothing shows: the stem runs on from the stub
          expect(at(face!, j).p.distanceTo(at(first!, j).p)).toBeLessThan(1e-9);
          expect(ringCut(w(face!), at(face!, j).alive)).toBe(0);
        } else {
          // from the cut it closes on to the centre of its first point: a flat disc, drawn as a cut face
          expect(at(face!, j).p.distanceTo(at(first!, j).centre)).toBeLessThan(1e-9);
          expect(ringCut(w(face!), at(face!, j).alive)).toBe(1);
        }
      }
    }
    // before the cut, the stub's tube runs to the very point the part above starts from: one piece of wood, no gap
    const pos = g.getAttribute('position');
    const p = (v: number) => new THREE.Vector3(pos.getX(v), pos.getY(v), pos.getZ(v));
    expect(p(low!.at(-1)!.first).distanceTo(p(first!.first))).toBeLessThan(1e-9);
    g.dispose();
  });

  it('leaves a piece a cut took off drawn as it was: its own points and a shut end, from the cut end', () => {
    const piece: RenderStem = { ...leader(), id: 'L~cut0', parentId: 'L', removedDay: [300, 300, 300, 300, 300, 300] };
    const g = buildWoodGeometry([leader(), piece]).geometry;
    const [, rings] = ringsOf(g);
    expect(rings!.map((r) => g.getAttribute('aSup').getW(r.first))).toEqual([1, 1, 1, 1, 1, 1, 0]);
    expect(g.getAttribute('aLife').getY(rings![0]!.first)).toBe(300);
    g.dispose();
  });
});

const FRAME = fileURLToPath(new URL('../../../examples/specimen-frame.bower.json', import.meta.url));

/** Every stem a bearer carries in a grown run starts inside its bearer as drawn, on the days given. */
function startsInside(data: RenderData, days: readonly number[]): number {
  const g = buildWoodGeometry(data.stems).geometry;
  const c = clockOf(data.lastDay);
  c.tip = data.thickening.tipRadiusMm / 1000;
  c.exp = data.thickening.exponent;
  const stems = ringsOf(g);
  const drawnStems = data.stems.filter((s) => s.bornDay.length >= 2);
  const byId = new Map(data.stems.map((s) => [s.id, s]));
  let checked = 0;
  drawnStems.forEach((stem, k) => {
    const bearer = stem.parentId ? byId.get(stem.parentId) : undefined;
    if (!bearer || stem.id.includes('~cut')) return;
    const [shut, inner] = stems[k]!;
    for (const day of days) {
      if (day < stem.bornDay[0]! || (stem.removedDay[0]! >= 0 && day >= stem.removedDay[0]!)) continue;
      // the bearer as drawn that day: its centre line and radius by point, of the points there
      const centres: THREE.Vector3[] = [];
      const radii: number[] = [];
      for (let i = 0; i < bearer.bornDay.length; i++) {
        // only the points drawn that day
        if (bearer.bornDay[i]! > day || (bearer.removedDay[i]! >= 0 && day >= bearer.removedDay[i]!)) continue;
        const age = Math.min(1, Math.max(0, (day - bearer.bornDay[i]!) / Math.max(c.lastDay - bearer.bornDay[i]!, 1)));
        const R = (c.tip + Math.max(bearer.radiusMm[i]! / 1000 - c.tip, 0) * age ** c.exp) * Math.min(1, Math.max(0, day - bearer.bornDay[i]!));
        const ct = [0, 1, 2].map((a) => bearer.contact[3 * i + a]! + bearer.away[3 * i + a]! * R);
        centres.push(new THREE.Vector3(ct[0]!, ct[2]!, -ct[1]!));
        radii.push(R);
      }
      for (const r of [shut!, inner!]) {
        for (let v = r.first; v < r.first + r.count; v++) {
          const p = drawn(g, v, day, c).p;
          // nearest point of the bearer's drawn centre line, and its radius there
          let best = { d: Infinity, R: 0 };
          for (let i = 0; i + 1 < centres.length; i++) {
            const seg = centres[i + 1]!.clone().sub(centres[i]!);
            const f = Math.min(1, Math.max(0, p.clone().sub(centres[i]!).dot(seg) / Math.max(seg.lengthSq(), 1e-18)));
            const d = centres[i]!.clone().addScaledVector(seg, f).distanceTo(p);
            if (d < best.d) best = { d, R: radii[i]! + (radii[i + 1]! - radii[i]!) * f };
          }
          expect(best.d).toBeLessThanOrEqual(best.R + 1e-6);
        }
      }
      checked++;
    }
  });
  g.dispose();
  return checked;
}

describe('the joins of grown plants', () => {
  it('starts every shoot of a trained white willow inside the rod that bears it, as drawn, through the seasons', () => {
    const frame = readBower(JSON.parse(readFileSync(FRAME, 'utf8')), 'examples/specimen-frame.bower.json');
    const { sim } = growPlanting({ bower: frame.bower, plan: specimenPlan('salix-alba'), viewpoints: frame.viewpoints }, growable(), 'trained', 4);
    const data = toRenderData(sim);
    expect(startsInside(data, [200, 560, 920, 1100, data.lastDay])).toBeGreaterThan(50);
  });

  it('starts every lateral, spur and whip of a trained wisteria inside the stem that bears it, as drawn', () => {
    const frame = readBower(JSON.parse(readFileSync(FRAME, 'utf8')), 'examples/specimen-frame.bower.json');
    const { sim } = growPlanting({ bower: frame.bower, plan: specimenPlan('wisteria-floribunda-macrobotrys'), viewpoints: frame.viewpoints }, growable(), 'trained', 4);
    const data = toRenderData(sim);
    expect(new Set(data.stems.filter((s) => s.parentId && !s.id.includes('~cut')).map((s) => s.role))).toEqual(new Set(['lateral', 'spur', 'whip']));
    expect(startsInside(data, [560, 920, 1100, data.lastDay])).toBeGreaterThan(50);
  });
});

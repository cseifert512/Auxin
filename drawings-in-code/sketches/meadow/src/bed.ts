// Lays the plants out: one specimen of each in a front row, and behind them a bed planted the Oudolf way, grass in
// loose groups, coneflowers in drifts threading between, Culver's root in clusters towards the back.
import * as THREE from 'three';
import { BASE, Batch, groupMaterials, groupMesh, STRAND_PROGRAM, type GroupMaterials, type GroupState, type Species, type V3 } from './strand.ts';
import { HAZE_PROGRAM, hazeBase } from './haze.ts';
import { calamagrostis } from './species/calamagrostis.ts';
import { echinacea } from './species/echinacea.ts';
import { veronicastrum } from './species/veronicastrum.ts';

/** The ground's gentle undulation (m), the same for the ground mesh and every plant's root. */
export function groundY(x: number, z: number): number {
  return 0.055 * Math.sin(0.45 * x + 0.3) * Math.cos(0.38 * z) + 0.035 * Math.sin(0.9 * x - 0.7 * z + 1.2) + 0.018 * Math.sin(1.7 * x + 2.1 * z);
}

export const SPECIES = { calamagrostis, echinacea, veronicastrum } as const;
export type SpeciesKey = keyof typeof SPECIES;

export interface Placement {
  species: SpeciesKey;
  x: number;
  z: number;
  seed: number;
  specimen: boolean;
}

/** Where everything goes. The bed is about 10 x 5 m, from z = 0.4 back to z = -4.6; the specimens stand at z = 2.6. */
export function layout(withBed = true): Placement[] {
  let s = 11;
  const rnd = (): number => {
    s = (s * 16807) % 2147483647;
    return s / 2147483647;
  };
  const out: Placement[] = [
    { species: 'calamagrostis', x: -1.7, z: 2.5, seed: 101, specimen: true },
    { species: 'echinacea', x: 0, z: 2.75, seed: 202, specimen: true },
    { species: 'veronicastrum', x: 1.7, z: 2.5, seed: 303, specimen: true },
  ];
  if (!withBed) return out;
  const spacing: Record<SpeciesKey, number> = { calamagrostis: 0.27, echinacea: 0.15, veronicastrum: 0.22 };
  const inBed = (x: number, z: number): boolean => Math.abs(x) < 5 && z < 0.4 && z > -4.6;
  const free = (sp: SpeciesKey, x: number, z: number): boolean =>
    inBed(x, z) && out.every((p) => p.specimen || Math.hypot(p.x - x, p.z - z) > spacing[sp] + spacing[p.species]);
  const place = (sp: SpeciesKey, x: number, z: number): boolean => {
    if (!free(sp, x, z)) return false;
    out.push({ species: sp, x, z, seed: Math.floor(rnd() * 1e6), specimen: false });
    return true;
  };
  const cluster = (sp: SpeciesKey, cx: number, cz: number, n: number, radius: number): void => {
    let made = 0;
    for (let tries = 0; made < n && tries < 600; tries++) {
      const a = rnd() * Math.PI * 2;
      const d = radius * Math.sqrt(rnd());
      if (place(sp, cx + Math.cos(a) * d * 1.3, cz + Math.sin(a) * d * 0.8)) made++;
    }
  };
  const drift = (sp: SpeciesKey, pts: readonly [number, number][], n: number, width: number): void => {
    let made = 0;
    for (let tries = 0; made < n && tries < 1500; tries++) {
      const t = rnd() * (pts.length - 1);
      const i = Math.min(pts.length - 2, Math.floor(t));
      const f = t - i;
      const [x0, z0] = pts[i]!;
      const [x1, z1] = pts[i + 1]!;
      const dx = x1 - x0, dz = z1 - z0;
      const l = Math.hypot(dx, dz) || 1;
      const o = (rnd() - 0.5) * 2 * width * (0.4 + 0.6 * Math.sin(Math.PI * (t / (pts.length - 1))));
      if (place(sp, x0 + dx * f - (dz / l) * o, z0 + dz * f + (dx / l) * o)) made++;
    }
  };
  // Culver's root in clusters towards the back
  cluster('veronicastrum', -1.1, -4.0, 8, 0.75);
  cluster('veronicastrum', 2.3, -3.8, 7, 0.7);
  cluster('veronicastrum', -4.2, -3.3, 5, 0.6);
  cluster('veronicastrum', 4.3, -2.7, 5, 0.6);
  // the grass in loose groups
  cluster('calamagrostis', -3.4, -1.3, 8, 0.95);
  cluster('calamagrostis', -0.6, -2.3, 9, 1.0);
  cluster('calamagrostis', 1.9, -1.4, 7, 0.9);
  cluster('calamagrostis', 4.0, -0.9, 5, 0.8);
  cluster('calamagrostis', -1.9, -3.6, 6, 0.6);
  // the coneflowers in drifts threading between
  drift('echinacea', [[-4.8, -0.1], [-3.0, 0.1], [-1.4, -0.6], [0.3, -0.4], [1.6, -0.2]], 26, 0.55);
  drift('echinacea', [[-1.4, -1.5], [0.4, -1.3], [2.2, -2.6], [3.4, -1.9], [4.8, -1.7]], 22, 0.45);
  drift('echinacea', [[-4.4, -2.4], [-3.0, -2.8], [-2.6, -2.1], [-0.2, -3.4]], 12, 0.4);
  return out;
}

export interface Group {
  species: SpeciesKey;
  name: string;
  mesh: THREE.Mesh;
  mats: GroupMaterials;
  count: number;
}

export interface Bed {
  root: THREE.Group;
  groups: Group[];
  plants: Placement[];
  counts: Record<SpeciesKey, number>;
  instances: number;
  /** flower heads of the specimens, for the close view */
  specimenHeads: Record<SpeciesKey, V3[]>;
  setSeason(month: number): void;
}

/** A specimen should be a typical good plant: of a dozen seeds, the one three quarters of the way up by size. */
function fullSeed(sp: Species, from: number): number {
  const sized: [number, number][] = [];
  for (let k = 0; k < 12; k++) {
    let n = 0;
    sp.grow(from + k, [0, 0, 0], () => n++);
    sized.push([n, from + k]);
  }
  sized.sort((a, b) => a[0] - b[0]);
  return sized[8]![1];
}

export function plantBed(placements: Placement[] = layout()): Bed {
  const batches = new Map<string, Batch>();
  const counts: Record<SpeciesKey, number> = { calamagrostis: 0, echinacea: 0, veronicastrum: 0 };
  const specimenHeads: Record<SpeciesKey, V3[]> = { calamagrostis: [], echinacea: [], veronicastrum: [] };
  for (const p of placements) {
    const sp: Species = SPECIES[p.species];
    if (p.specimen) p.seed = fullSeed(sp, p.seed);
    const root: V3 = [p.x, groundY(p.x, p.z), p.z];
    const grown = sp.grow(p.seed, root, (group, inst) => {
      const key = `${p.species}/${group}`;
      let b = batches.get(key);
      if (!b) batches.set(key, (b = new Batch()));
      b.push(inst);
    });
    counts[p.species]++;
    if (p.specimen) specimenHeads[p.species] = grown.heads;
  }

  const bases = {
    ribbon: BASE.ribbon(20),
    tube: BASE.tube(18, 6),
    spire: BASE.tube(16, 6),
    dome: BASE.tube(14, 18),
    haze: hazeBase(),
  };
  const root = new THREE.Group();
  const groups: Group[] = [];
  let instances = 0;
  for (const [key, batch] of batches) {
    const [spKey, name] = key.split('/') as [SpeciesKey, string];
    const def = SPECIES[spKey].groups[name]!;
    const prog = def.shape === 'haze' ? HAZE_PROGRAM : STRAND_PROGRAM(def.shape === 'ribbon' ? 'ribbon' : 'tube');
    const mats = groupMaterials(prog, def.look);
    const mesh = groupMesh(batch, bases[def.shape], mats, def.look.castShadow);
    mesh.name = key;
    root.add(mesh);
    groups.push({ species: spKey, name, mesh, mats, count: batch.count });
    instances += batch.count;
  }
  return {
    root,
    groups,
    plants: placements,
    counts,
    instances,
    specimenHeads,
    setSeason(month: number) {
      const states = new Map<SpeciesKey, Record<string, GroupState>>();
      for (const k of Object.keys(SPECIES) as SpeciesKey[]) states.set(k, SPECIES[k].season(month));
      for (const g of groups) {
        const st = states.get(g.species)![g.name];
        if (!st) continue;
        g.mats.state.uStage.value = st.stage;
        g.mats.state.uDrop.value = st.drop;
      }
    },
  };
}

/** The sky just above the horizon, blurred, for the far ground to fade into (set once the HDRI has loaded). */
export const horizon = {
  uHorizon: { value: null as THREE.Texture | null },
  uHorizonRot: { value: 0 },
  uHorizonK: { value: 0 },
};

/** The ground: soil and fine gravel over a patch about 14 x 10 m, fading out under the haze. */
export function makeGround(): THREE.Mesh {
  const geo = new THREE.PlaneGeometry(60, 60, 240, 240);
  geo.rotateX(-Math.PI / 2);
  const pos = geo.getAttribute('position') as THREE.BufferAttribute;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), z = pos.getZ(i);
    const fade = Math.max(0, 1 - Math.max(0, Math.hypot(x / 9, z / 7) - 1) * 0.6);
    pos.setY(i, groundY(x, z) * fade);
  }
  geo.computeVertexNormals();
  const mat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.95, metalness: 0, fog: false });
  mat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vGw;')
      .replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\nvGw = ( modelMatrix * vec4( transformed, 1.0 ) ).xyz;');
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
        varying vec3 vGw;
        float gH( vec2 p ) { return fract( sin( dot( p, vec2( 127.1, 311.7 ) ) ) * 43758.5453 ); }
        float gN( vec2 p ) { vec2 i = floor( p ), f = fract( p ); vec2 u = f * f * ( 3.0 - 2.0 * f );
          return mix( mix( gH( i ), gH( i + vec2( 1, 0 ) ), u.x ), mix( gH( i + vec2( 0, 1 ) ), gH( i + vec2( 1, 1 ) ), u.x ), u.y ); }`,
      )
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
        {
          vec2 p = vGw.xz;
          float big = gN( p * 0.35 ) * 0.6 + gN( p * 1.3 ) * 0.4;
          float grit = gN( p * 38.0 ) * 0.5 + gN( p * 91.0 ) * 0.5;
          float stones = smoothstep( 0.8, 0.9, gN( p * 60.0 + 3.1 ) ) * ( 0.5 + 0.5 * gN( p * 3.0 ) );
          // soil in the bed, paler fine gravel round it
          float bed = smoothstep( 0.2, -0.3, max( abs( p.x ) - 5.3, max( p.y - 0.7, -4.9 - p.y ) ) );
          vec3 soil = mix( vec3( 0.032, 0.024, 0.017 ), vec3( 0.062, 0.047, 0.034 ), big );
          vec3 gravel = mix( vec3( 0.11, 0.095, 0.075 ), vec3( 0.17, 0.15, 0.12 ), big );
          vec3 c = mix( gravel, soil, bed * 0.85 );
          c *= 0.8 + 0.35 * grit;
          c = mix( c, c * 1.4 + 0.015, stones * ( 1.0 - bed * 0.7 ) );
          diffuseColor.rgb = c;
        }`,
      )
      // soil does not mirror the sky at a grazing angle
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\nmaterial.specularF90 = 0.0; material.specularColor *= 0.25; material.specularColorBlended *= 0.25;')
      // far off, the ground fades into the colour of the sky just above the horizon in that direction (a blurred copy
      // of the HDRI), so there is no hard line where the ground plane meets the background
      .replace('#include <common>', '#include <common>\nuniform sampler2D uHorizon;\nuniform float uHorizonRot, uHorizonK;')
      .replace(
        '#include <tonemapping_fragment>',
        `if ( uHorizonK > 0.0 ) {
          vec3 d = vGw - cameraPosition;
          float az = atan( d.z, d.x ) + uHorizonRot;
          vec3 hz = texture2D( uHorizon, vec2( az * RECIPROCAL_PI2 + 0.5, 0.5 + 1.2 / 180.0 ) ).rgb * uHorizonK;
          float far = smoothstep( 14.0, 70.0, length( d.xz ) );
          gl_FragColor.rgb = mix( gl_FragColor.rgb, hz, far );
        }
        #include <tonemapping_fragment>`,
      );
    Object.assign(shader.uniforms, horizon);
  };
  const mesh = new THREE.Mesh(geo, mat);
  mesh.receiveShadow = true;
  // beyond, flat ground out to where the haze takes it
  const far = new THREE.Mesh(new THREE.PlaneGeometry(900, 900, 4, 4).rotateX(-Math.PI / 2), mat);
  far.position.y = -0.04;
  far.receiveShadow = true;
  mesh.add(far);
  return mesh;
}

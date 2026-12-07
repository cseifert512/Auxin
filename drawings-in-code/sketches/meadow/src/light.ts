// Thin-tissue light, spliced into three.js's standard material.
//
// Written for this sketch on the model of the plant kit's (Horti-code-ture/packages/viewer/src/plant/shaders.ts),
// hung on the same two lines of three.js's own shaders. The kit's `patch` cannot be imported for this: it is bound to
// its own organ programs and attributes. What is the same:
//   thin tissue   lit on whichever face the sun is on; the other face shows the sun through it, tinted by the tissue.
//                 Both are the sun's light and take its shadow; the shadow is looked up on the sun's side of the
//                 surface, decided at each pixel, so a blade never shadows itself.
//   held light    tissue shaded by more of its own kind close by still passes a share of the sun, in its own colour
//   soft shade    a wrapped terminator: a blade turned a little from the sun is not black beside one turned towards it
// Added here:
//   forward scatter  looking towards the sun through blades, petals and panicles they glow: a lobe around the sun
//                 direction seen through the tissue, shadowed like the rest
//   restrained gloss a soft sheen where a group asks for it (grass blades), none on petals or florets
import * as THREE from 'three';

export const sun = {
  /** Unit vector towards the sun, world frame. */
  uSunDirWorld: { value: new THREE.Vector3(0, 1, 0) },
};

export interface TissueLight {
  /** how far light wraps past the terminator, 0..0.6 */
  wrap: number;
  /** how much of the sun comes through the far face (0: opaque) */
  through: number;
  /** colour the tissue lends what comes through (multiplies its own colour) */
  throughTint: readonly [number, number, number];
  /** strength of the glow looking towards the sun through it */
  scatter: number;
  /** narrowness of that glow */
  scatterPow: number;
  /** share of the sun held when shaded by its own kind, 0..0.85 */
  held: number;
  /** surface roughness */
  roughness: number;
  /** specular at grazing angles, 0..1 (0: no gloss) */
  gloss: number;
}

const DIRECT_LIGHT = THREE.ShaderChunk.lights_physical_pars_fragment;
const DIRECT_IRRADIANCE = 'vec3 irradiance = dotNL * directLight.color;';
const LIGHTS_BEGIN = THREE.ShaderChunk.lights_fragment_begin;
const SUN_SHADOW = /directLight\.color \*= \( directLight\.visible && receiveShadow \) \? getShadow\( directionalShadowMap\[ i \], ([^;]*?), vDirectionalShadowCoord\[ i \] \) : 1\.0;/.exec(LIGHTS_BEGIN);
/** Whether this three.js has the lines the light is hung on; if not, stock lighting is used and the page says so. */
export const TISSUE_HOOKS = { direct: DIRECT_LIGHT.split(DIRECT_IRRADIANCE).length === 2, shadow: SUN_SHADOW !== null };

const VARYINGS = /* glsl */ `
varying vec3 vMwNormalW;
varying vec4 vMwShadowBack;
varying vec4 vMwShadowFar;
`;

const VERTEX_AFTER_SHADOW = /* glsl */ `
#if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 0
  vMwNormalW = shadowWorldNormal;
  vMwShadowBack = directionalShadowMatrix[ 0 ] * ( worldPosition - vec4( shadowWorldNormal * directionalLightShadows[ 0 ].shadowNormalBias, 0 ) );
  vMwShadowFar = directionalShadowMatrix[ 0 ] * ( worldPosition + vec4( uSunDirWorld * uMwReach, 0 ) );
#endif
`;

const THIN_SHADOW = (how: string) => /* glsl */ `
    if ( directLight.visible && receiveShadow ) {
      vec4 mwNear = dot( vMwNormalW, uSunDirWorld ) < 0.0 ? vMwShadowBack : vDirectionalShadowCoord[ i ];
      float mwLit = getShadow( directionalShadowMap[ i ], ${how}, mwNear );
      vec3 mwLight = vec3( mwLit );
      if ( uMwHeld > 0.0 && mwLit < 0.98 ) {
        float mwReached = getShadow( directionalShadowMap[ i ], ${how}, vMwShadowFar );
        vec3 mwTint = diffuseColor.rgb / max( max( diffuseColor.r, max( diffuseColor.g, diffuseColor.b ) ), 0.001 );
        mwLight = max( mwLight, uMwHeld * mwReached * mix( vec3( 1.0 ), mwTint, 0.7 ) );
      }
      directLight.color *= mwLight;
    }
`;

const DIRECT_TERMS = /* glsl */ `
  float mwNL = dot( geometryNormal, directLight.direction );
  float mwFront = saturate( ( mwNL + uMwWrap ) / ( 1.0 + uMwWrap ) );
  float mwBack = saturate( ( uMwWrap - mwNL ) / ( 1.0 + uMwWrap ) );
  float mwScatter = pow( saturate( dot( -geometryViewDir, directLight.direction ) ), uMwScatterPow );
  reflectedLight.directDiffuse += ( vec3( mwFront - dotNL ) + uMwThrough * ( mwBack + uMwScatter * mwScatter * ( 0.35 + mwBack ) ) )
    * directLight.color * BRDF_Lambert( material.diffuseContribution );
`;

/** Uniforms one material owns for its tissue light. */
export function tissueUniforms(t: TissueLight): Record<string, THREE.IUniform> {
  return {
    uMwWrap: { value: t.wrap },
    uMwThrough: { value: new THREE.Vector3(...t.throughTint).multiplyScalar(t.through) },
    uMwScatter: { value: t.scatter },
    uMwScatterPow: { value: t.scatterPow },
    uMwHeld: { value: Math.min(0.85, t.held) },
    uMwReach: { value: 0.06 },
    uMwGloss: { value: t.gloss },
  };
}

/** Splice the tissue light into a standard material's vertex shader (after its own program has gone in). */
export function tissueVertex(vs: string): string {
  if (!TISSUE_HOOKS.shadow) return vs;
  return vs
    .replace('#include <common>', '#include <common>\n' + VARYINGS + '\nuniform float uMwReach;\nuniform vec3 uSunDirWorld;')
    .replace('#include <shadowmap_vertex>', '#include <shadowmap_vertex>\n' + VERTEX_AFTER_SHADOW);
}

/** And into its fragment shader. */
export function tissueFragment(fs: string): string {
  let head = '\nuniform float uMwWrap, uMwScatter, uMwScatterPow, uMwHeld, uMwGloss;\nuniform vec3 uMwThrough;\n';
  if (TISSUE_HOOKS.shadow) {
    head += VARYINGS + '\nuniform vec3 uSunDirWorld;\n';
    fs = fs.replace('#include <lights_fragment_begin>', LIGHTS_BEGIN.replace(SUN_SHADOW![0], THIN_SHADOW(SUN_SHADOW![1]!)));
  }
  if (TISSUE_HOOKS.direct) {
    fs = fs.replace('#include <lights_physical_pars_fragment>', DIRECT_LIGHT.replace(DIRECT_IRRADIANCE, DIRECT_IRRADIANCE + DIRECT_TERMS));
  }
  // restrained gloss: no mirror for the sky at a grazing angle, none at all where the group says so
  fs = fs.replace(
    '#include <lights_physical_fragment>',
    `#include <lights_physical_fragment>
    material.specularF90 = mix( 0.0, 0.6, uMwGloss );
    material.specularColor *= mix( 0.15, 1.0, uMwGloss );
    material.specularColorBlended *= mix( 0.15, 1.0, uMwGloss );`,
  );
  return fs.replace('#include <common>', '#include <common>\n' + head);
}

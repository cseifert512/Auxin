// Portable core: nothing here touches the file system or a renderer.
// Node-only helpers (for example reading species/ from disk) live under ./node/.
export * from './vocab.ts';
export * from './provenance.ts';
export * from './taxon.ts';
export * from './morphology.ts';
export * from './calendar.ts';
export * from './attachment.ts';
export type * from './living/types.ts';
export * from './living/schema.ts';
export * from './living/questions.ts';
export * as vec from './math/vec3.ts';
export type { Vec3 } from './math/vec3.ts';
export { Polyline } from './math/polyline.ts';
export * from './bower/types.ts';
export * from './bower/support-graph.ts';
export * from './bower/reach.ts';
export * from './bower/hemisphere.ts';
export * from './bower/vault.ts';
export * from './bower/description.ts';
export * from './targets.ts';
export * from './light/site.ts';
export * from './light/sun.ts';
export * from './light/model.ts';
export * from './light/tolerance.ts';
export * from './light/exposure.ts';
export * from './light/canopy.ts';
export * from './sim/light.ts';
export * from './sim/light-report.ts';
export * from './render/contract.ts';
export * from './sim/model.ts';
export * from './sim/types.ts';
export * from './sim/stem-path.ts';
export { Simulation } from './sim/engine.ts';
export { toRenderData } from './sim/render-data.ts';
// the timber and cables as solids: what a stem rests on the outside of, and what the viewer keeps leaves out of
export { Timber, type Block, blockDistance } from './sim/timber.ts';
export * from './sim/presses.ts';
// joins between stems, and the provisional figures they run on (docs/LIVING_STRUCTURE_JOINS.md, step 2)
export * from './sim/joins.ts';
export * from './sim/join-model.ts';
export * from './sim/scenarios.ts';
export * from './sim/planting.ts';
export * from './sim/view.ts';
export * from './sim/report.ts';
export * from './sim/sensitivity.ts';
export * from './sim/growth-sensitivity.ts';
export * from './render/presence.ts';
export { Rng, placeRng } from './sim/rng.ts';

/**
 * The five questions a caller asks of a taxon's observations, as it asks `assessAttachment` of its climbing
 * mechanism. docs/LIVING_STRUCTURE_OBSERVATIONS.md.
 *
 * Pure functions: hand in the observations (`parseObservations` in `./schema.ts`, or `loadObservations` in
 * `../node/load-taxa.ts`), get an answer. No engine, no growth run. This file and everything it imports load in
 * Node without this package's dependencies installed.
 */
export { FOOT_M } from './answer.ts';
export { type ThicknessAsk, howThick } from './thickness.ts';
export { type BendAsk, type LeaderAsk, howFarLed, howTightBend } from './leader.ts';
export { type JoinAsk, type JoinValue, haveJoined } from './join.ts';
export { type WoodAsk, type WoodValue, whatGreenWood } from './wood.ts';

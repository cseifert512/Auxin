/**
 * A planting plan: which taxon goes in at which root station of a Bower.
 * With a Bower description (`bower/description.ts`) it makes a scenario for
 * any structure a designer draws, not only the two reference shells.
 */
import { z } from 'zod';
import type { Bower } from '../bower/types.ts';
import type { Site } from '../light/site.ts';
import type { GrowthModel } from './model.ts';
import {
  type Growable,
  akebiaRoutine,
  annualRoutine,
  clematisArmandiRoutine,
  clematisCirrhosaRoutine,
  climbingRoseRoutine,
  groupThreeRoutine,
  honeysuckleGrahamThomasRoutine,
  ivyRoutine,
  starJasmineRoutine,
  trumpetVineRoutine,
  vineRoutine,
  wisteriaRoutine,
} from './scenarios.ts';
import { v3 } from '../math/vec3.ts';
import { CUT_STUB, DESIGN_STANDING, JOIN_BARK, JOIN_HELD_BY, JOIN_METHOD, STEMS_LED_UP, TIE_RELEASE } from '../vocab.ts';
import { refuseAcrossTaxa } from './joins.ts';
import { param } from './model.ts';
import type { BindPlan, CutPlan, GardenerEvent, Planting, Scenario, TrainingPlan } from './types.ts';
import { inWindow } from './windows.ts';
import type { Viewpoint } from './view.ts';

export const plantingPlanSchema = z.strictObject({
  schemaVersion: z.literal(1),
  name: z.string().min(1),
  plants: z
    .array(
      z.strictObject({
        /** A name for this plant in the log and the report. */
        plantId: z.string().min(1),
        /** A folder name under `species/`. */
        taxonId: z.string().min(1),
        /** A station id from the Bower description. */
        stationId: z.string().min(1),
        /**
         * How far and in what form this plant's framework is taken, where the plan says: a decision about this plant
         * on this building (`TrainingPlan`). Left out: to the top of the support, the first main stem led up.
         */
        train: z
          .strictObject({
            extent: z.union([z.strictObject({ to: z.literal('top_of_support') }), z.strictObject({ to: z.literal('height'), heightM: z.number().positive() })]).optional(),
            stemsLedUp: z.enum(STEMS_LED_UP).optional(),
            /**
             * Members and cables of the Bower, by id, that the main stems set to make height are led along, and no
             * others: from the plant's station to their far end (`TrainingPlan.along`). The station must lead on to one.
             */
            along: z.array(z.string().min(1)).min(1).optional(),
            /**
             * How far off the face of those members the stems are held, m: a gap the design leaves, as for a stem led
             * over another where the two cross (`TrainingPlan.offFaceM`). Left out: on the face.
             */
            offFaceM: z.number().min(0).max(1).optional(),
            /** Which side of those members the stems lie on: the face that looks most nearly this way (`TrainingPlan.faceToward`). */
            faceToward: z.tuple([z.number(), z.number(), z.number()]).optional(),
          })
          .optional(),
        /**
         * What goes in the ground, where the plan says: the length of stem the plant is bought with, m, and where the
         * design gives it, its diameter at the foot, mm, with its standing (`DESIGN_STANDING`) and where it was given.
         * Buying decisions, not figures about the plant's kind.
         */
        stock: z
          .strictObject({
            lengthM: z.number().positive(),
            diameterMm: z.strictObject({ value: z.number().positive(), unit: z.literal('mm'), status: z.enum(DESIGN_STANDING), source: z.string().min(1) }).optional(),
          })
          .optional(),
      }),
    )
    .min(1),
  /**
   * Binds the gardener is to make between stems, so that they grow into one piece of wood (docs/LIVING_STRUCTURE_JOINS.md).
   * Each names two plants of one taxon, or one plant twice for two of its own stems, and a place. The gardener comes on
   * `date` (a day of the year in the taxon's dormant season, default `BIND_VISIT`) of `year`, binds the stem of each
   * that comes nearest the place where both are within `reachM` of it, and comes back on the same day each year until
   * they are. How the stems are brought together is the plant library's three words, by default crossed, tied, the
   * bark left: what the Munich test field made and measured.
   */
  binds: z
    .array(
      z.strictObject({
        id: z.string().min(1),
        plants: z.tuple([z.string().min(1), z.string().min(1)]),
        /** Where, in the Bower's frame: x east, y north, z up, metres. */
        at: z.tuple([z.number(), z.number(), z.number()]),
        how: z.enum(JOIN_METHOD).optional(),
        heldBy: z.enum(JOIN_HELD_BY).optional(),
        bark: z.enum(JOIN_BARK).optional(),
        /** The calendar year of the first visit. */
        year: z.number().int(),
        /** The day of the visit, MM-DD. */
        date: z.string().regex(/^\d{2}-\d{2}$/, 'a day of the year is MM-DD: 02-01').optional(),
        /** How far from the place a stem may be and still be drawn to it, m. Default `BIND_REACH_M`. */
        reachM: z.number().positive().max(1).optional(),
        /** For a tied join: the size of stem the tie is put on to hold, and when it is loosened or taken off. */
        tie: z
          .strictObject({
            /** The diameter of stem it holds without pressing, mm. Left out: snug over the thicker stem on the day. */
            holdsMm: z.number().positive().optional(),
            /** Loosened, it is put back to hold stems up to `holdsMm`; left out, with the room it was first given. */
            loosen: z.strictObject({ afterSeasons: z.number().int().positive(), release: z.enum(TIE_RELEASE), holdsMm: z.number().positive().optional() }).optional(),
          })
          .optional(),
      }),
    )
    .optional(),
  /**
   * Cuts the gardener is to make at named places (`cut_at`; docs/LIVING_STRUCTURE_JOINS.md, "The gardener's acts", cut at
   * a place): one stem of `plant` cut through on `date` (MM-DD, default `CUT_VISIT`) of `year`. The stem is the plant's
   * stem at the join `stemAt` names (a bind of this plan), or else its stem nearest `at`, or else its first main stem.
   * The cut is at the first point of that stem, from its foot, at `heightM` above the plant's root station, or at its
   * point nearest `at`: one of the two. What it removes is what is left with no way down to roots; a way down may pass
   * through a join once it conducts. The stub below is `left` to shoot again (the default) or `taken_out` with its roots.
   */
  cuts: z
    .array(
      z.strictObject({
        id: z.string().min(1),
        plant: z.string().min(1),
        year: z.number().int(),
        date: z.string().regex(/^\d{2}-\d{2}$/, 'a day of the year is MM-DD: 01-20').optional(),
        stemAt: z.string().min(1).optional(),
        heightM: z.number().min(0).optional(),
        at: z.tuple([z.number(), z.number(), z.number()]).optional(),
        /** With `at`: how far from the place the stem may be, m. Default `BIND_REACH_M`. */
        reachM: z.number().positive().max(1).optional(),
        stub: z.enum(CUT_STUB).optional(),
      }),
    )
    .optional(),
});
export type PlantingPlan = z.infer<typeof plantingPlanSchema>;

export function parsePlantingPlan(input: unknown, source = 'planting plan'): PlantingPlan {
  const parsed = plantingPlanSchema.safeParse(input);
  if (!parsed.success) {
    const issues = parsed.error.issues.map((i) => `  ${i.path.join('.') || '(root)'}: ${i.message}`).join('\n');
    throw new Error(`${source} is not a valid planting plan:\n${issues}`);
  }
  return parsed.data;
}

/**
 * The pruning routines the model acts on, by taxon. A list and not a rule:
 * what suits one plant is not inferred for another that resembles it.
 */
export type ModelledRoutine =
  | 'wisteria_two_prunes'
  | 'cut_down_each_february'
  | 'climbing_rose_group_17'
  | 'vine_spur_and_summer'
  | 'ivy_in_bounds'
  | 'group_1_in_bounds_after_flowering'
  | 'group_1_first_spring_cut_then_in_bounds'
  | 'woodbine_spring_tidy_and_late_summer'
  | 'jasmine_spring_tidy'
  | 'akebia_after_flowering_and_late_summer'
  | 'campsis_late_winter_spurs';
export const MODELLED_ROUTINE: Readonly<Record<string, ModelledRoutine>> = {
  'wisteria-sinensis': 'wisteria_two_prunes',
  'wisteria-floribunda-macrobotrys': 'wisteria_two_prunes',
  'clematis-viticella-etoile-violette': 'cut_down_each_february',
  'clematis-princess-diana': 'cut_down_each_february',
  'rosa-the-generous-gardener': 'climbing_rose_group_17',
  'vitis-coignetiae': 'vine_spur_and_summer',
  'hedera-helix': 'ivy_in_bounds',
  'clematis-armandi': 'group_1_in_bounds_after_flowering',
  'clematis-cirrhosa-freckles': 'group_1_first_spring_cut_then_in_bounds',
  'lonicera-periclymenum-graham-thomas': 'woodbine_spring_tidy_and_late_summer',
  'trachelospermum-jasminoides': 'jasmine_spring_tidy',
  'akebia-quinata': 'akebia_after_flowering_and_late_summer',
  'campsis-x-tagliabueana-madame-galen': 'campsis_late_winter_spurs',
};

/** The dated visits of a modelled routine, for one plant. */
export function routineEvents(routine: ModelledRoutine, plantId: string, plantingYear: number, years: number, model?: GrowthModel): GardenerEvent[] {
  switch (routine) {
    case 'wisteria_two_prunes':
      return wisteriaRoutine(plantId, plantingYear, years);
    case 'cut_down_each_february':
      return groupThreeRoutine(plantId, plantingYear, years);
    case 'climbing_rose_group_17':
      return climbingRoseRoutine(plantId, plantingYear, years);
    case 'vine_spur_and_summer':
      return vineRoutine(plantId, plantingYear, years, model);
    case 'ivy_in_bounds':
      return ivyRoutine(plantId, plantingYear, years);
    case 'group_1_in_bounds_after_flowering':
      return clematisArmandiRoutine(plantId, plantingYear, years);
    case 'group_1_first_spring_cut_then_in_bounds':
      return clematisCirrhosaRoutine(plantId, plantingYear, years);
    case 'woodbine_spring_tidy_and_late_summer':
      return honeysuckleGrahamThomasRoutine(plantId, plantingYear, years, model);
    case 'jasmine_spring_tidy':
      return starJasmineRoutine(plantId, plantingYear, years);
    case 'akebia_after_flowering_and_late_summer':
      return akebiaRoutine(plantId, plantingYear, years);
    case 'campsis_late_winter_spurs':
      return trumpetVineRoutine(plantId, plantingYear, years);
  }
}

/**
 * The day a planned bind is made on where the plan does not say: the first of February, in the middle of the dormant
 * season of a tree that leafs in spring. A gardener's choice of a winter visit, not a figure about plants; it is
 * checked against the taxon's own dates (`phenology.leafFallDoy` and `phenology.budburstDoy`) and refused where it
 * falls while the plant is in leaf.
 */
export const BIND_VISIT = '02-01';
/**
 * How far from a planned bind's place a stem may stand and still be drawn to it and tied, where the plan does not say:
 * a tenth of a metre, a short pull by hand on a young rod. A decision about the job, not a figure about plants.
 */
export const BIND_REACH_M = 0.1;

/** A planned bind as the engine takes it, checked against the plants of the plan. */
function bindOf(plan: PlantingPlan, b: NonNullable<PlantingPlan['binds']>[number], taxa: Growable, plantingYear: number): GardenerEvent {
  const where = `planting plan "${plan.name}", bind "${b.id}"`;
  const plants = b.plants.map((id) => {
    const p = plan.plants.find((q) => q.plantId === id);
    if (!p) throw new Error(`${where}: there is no plant "${id}" in the plan`);
    return p;
  });
  refuseAcrossTaxa(b.id, plants[0]!, plants[1]!);
  const heldBy = b.heldBy ?? 'tied';
  if (heldBy !== 'tied' && b.tie) throw new Error(`${where}: a ${heldBy} join has no tie to fit or loosen`);
  if (b.year < plantingYear) throw new Error(`${where}: ${b.year} is before the plants go in, in ${plantingYear}`);
  const date = `${b.year}-${b.date ?? BIND_VISIT}`;
  const { model } = taxa.get(plants[0]!.taxonId)!;
  const doy = Math.round((Date.parse(`${date}T00:00:00Z`) - Date.parse(`${b.year}-01-01T00:00:00Z`)) / 86400000) + 1;
  const fallEnd = param(model, 'phenology.leafFallDoy')[1];
  const budburst = param(model, 'phenology.budburstDoy');
  if (!Number.isFinite(doy) || !inWindow([fallEnd + 1, budburst - 1], doy)) {
    throw new Error(`${where}: ${date} is not in the dormant season of ${plants[0]!.taxonId}, which runs from the end of its leaf fall (day ${fallEnd} of the year) to its budburst (day ${budburst}). Bind in winter`);
  }
  const bind: BindPlan = {
    id: b.id,
    plants: [b.plants[0], b.plants[1]],
    at: v3(...b.at),
    way: { how: b.how ?? 'crossed', heldBy, bark: b.bark ?? 'left' },
    reachM: b.reachM ?? BIND_REACH_M,
    ...(b.tie?.holdsMm !== undefined ? { tieHoldsMm: b.tie.holdsMm } : {}),
    ...(b.tie?.loosen ? { loosen: { afterSeasons: b.tie.loosen.afterSeasons, release: b.tie.loosen.release, ...(b.tie.loosen.holdsMm !== undefined ? { holdsMm: b.tie.loosen.holdsMm } : {}) } } : {}),
  };
  return { id: `bind:${b.id}`, date, type: 'bind', plantId: b.plants[0], bind };
}

/**
 * The day a planned cut is made on where the plan does not say: the first of February, in the dormant season, as for a
 * bind. A gardener's choice of a winter visit, not a figure about plants.
 */
export const CUT_VISIT = BIND_VISIT;

/** A planned cut as the engine takes it, checked against the plants and binds of the plan. */
function cutOf(plan: PlantingPlan, c: NonNullable<PlantingPlan['cuts']>[number], plantingYear: number): GardenerEvent {
  const where = `planting plan "${plan.name}", cut "${c.id}"`;
  if (!plan.plants.some((p) => p.plantId === c.plant)) throw new Error(`${where}: there is no plant "${c.plant}" in the plan`);
  if ((c.heightM === undefined) === (c.at === undefined)) throw new Error(`${where}: say where on the stem with one of heightM (a height above the plant's foot) or at (a place)`);
  if (c.stemAt !== undefined) {
    const bind = plan.binds?.find((b) => b.id === c.stemAt);
    if (!bind) throw new Error(`${where}: stemAt names "${c.stemAt}", which is not a bind of the plan`);
    if (!bind.plants.includes(c.plant)) throw new Error(`${where}: the bind "${c.stemAt}" does not bind a stem of ${c.plant}`);
  }
  if (c.year < plantingYear) throw new Error(`${where}: ${c.year} is before the plants go in, in ${plantingYear}`);
  const cut: CutPlan = {
    id: c.id,
    ...(c.stemAt !== undefined ? { stemAt: c.stemAt } : {}),
    ...(c.heightM !== undefined ? { heightM: c.heightM } : {}),
    ...(c.at ? { at: v3(...c.at) } : {}),
    reachM: c.reachM ?? BIND_REACH_M,
    stub: c.stub ?? 'left',
  };
  return { id: `cut:${c.id}`, date: `${c.year}-${c.date ?? CUT_VISIT}`, type: 'cut_at', plantId: c.plant, cut };
}

export interface PlantingOptions {
  taxa: Growable;
  plantingYear?: number;
  years?: number;
  seed?: number;
  /** `trained`: growth is tied in, and each plant gets the routine the model can act on. `untended`: planted and left. */
  care?: 'trained' | 'untended';
  viewpoints?: readonly Viewpoint[];
  /** Where the Bower stands, if not where its own description says. */
  site?: Site;
}

/** The day of the year perennials go in, MM-DD: a gardener's choice of a spring planting, not a figure about plants. */
export const PLANTING_DAY = '03-12';
/** The day of the year annuals go in, MM-DD, after the frosts: a gardener's choice. */
export const ANNUAL_PLANTING_DAY = '05-20';

/**
 * Refuse a plant trained along members and cables the Bower does not have, or that its station does not lead on to:
 * a stem is led from where it is rooted.
 */
function checkAlong(bower: Bower, plan: PlantingPlan, p: PlantingPlan['plants'][number]): void {
  const along = p.train?.along;
  if (!along) return;
  const where = `planting plan "${plan.name}", plant "${p.plantId}"`;
  const hosts = new Set([...bower.graph.edges.values()].map((e) => e.host.id));
  const missing = along.filter((id) => !hosts.has(id));
  if (missing.length) throw new Error(`${where}: it is trained along ${missing.join(', ')}, which ${bower.name} has no member or cable called`);
  const station = bower.rootStations.find((s) => s.id === p.stationId)!;
  const leads = station.entryNodeIds.some((n) => bower.graph.edgesAt(n).some((e) => along.includes(e.host.id)));
  if (!leads) throw new Error(`${where}: its station "${p.stationId}" leads on to ${station.entryNodeIds.join(', ') || 'nothing'}, which is on none of ${along.join(', ')}: a stem is led along them from where it is rooted`);
}

/** A scenario from a Bower and a planting plan. Perennials go in on `PLANTING_DAY`, annuals on `ANNUAL_PLANTING_DAY`. */
export function plantingOn(bower: Bower, plan: PlantingPlan, options: PlantingOptions): Scenario {
  const { taxa, plantingYear = 2027, years = 12, seed = 7, care = 'trained', viewpoints = [], site } = options;
  const seen = new Set<string>();
  const plantings: Planting[] = [];
  const events: GardenerEvent[] = [];
  for (const p of plan.plants) {
    if (seen.has(p.plantId)) throw new Error(`planting plan "${plan.name}": the plant id "${p.plantId}" is used twice`);
    seen.add(p.plantId);
    const taxon = taxa.get(p.taxonId);
    if (!taxon) throw new Error(`planting plan "${plan.name}": "${p.taxonId}" cannot be grown. Taxa with a growth model: ${[...taxa.keys()].sort().join(', ')}`);
    if (!bower.rootStations.some((s) => s.id === p.stationId)) {
      throw new Error(`planting plan "${plan.name}": ${bower.name} has no root station "${p.stationId}". It has: ${bower.rootStations.map((s) => s.id).join(', ')}`);
    }
    const annual = taxon.profile.ukCultivation === 'annual_replant';
    checkAlong(bower, plan, p);
    const train: Partial<TrainingPlan> = { ...(p.train?.extent ? { extent: p.train.extent } : {}), ...(p.train?.stemsLedUp ? { stemsLedUp: p.train.stemsLedUp } : {}), ...(p.train?.along ? { along: p.train.along } : {}), ...(p.train?.offFaceM ? { offFaceM: p.train.offFaceM } : {}), ...(p.train?.faceToward ? { faceToward: v3(...p.train.faceToward) } : {}) };
    plantings.push({ plantId: p.plantId, taxonId: p.taxonId, stationId: p.stationId, date: `${plantingYear}-${annual ? ANNUAL_PLANTING_DAY : PLANTING_DAY}`, tieToTimber: care === 'trained', ...(p.train ? { train } : {}), ...(p.stock ? { stockLengthM: p.stock.lengthM } : {}), ...(p.stock?.diameterMm ? { stockDiameterMm: p.stock.diameterMm.value } : {}) });
    if (care !== 'trained') continue;
    const routine = MODELLED_ROUTINE[p.taxonId];
    if (routine) events.push(...routineEvents(routine, p.plantId, plantingYear, years, taxon.model));
    if (annual) events.push(...annualRoutine(p.plantId, plantingYear, years));
  }
  // a bind the plan names is made whatever the care: it is the plan's, not a routine's
  const bindIds = new Set<string>();
  for (const b of plan.binds ?? []) {
    if (bindIds.has(b.id)) throw new Error(`planting plan "${plan.name}": the bind id "${b.id}" is used twice`);
    bindIds.add(b.id);
    events.push(bindOf(plan, b, taxa, plantingYear));
  }
  // and so is a cut it names
  const cutIds = new Set<string>();
  for (const c of plan.cuts ?? []) {
    if (cutIds.has(c.id)) throw new Error(`planting plan "${plan.name}": the cut id "${c.id}" is used twice`);
    cutIds.add(c.id);
    events.push(cutOf(plan, c, plantingYear));
  }
  return { name: `${plan.name} on ${bower.name}, ${care}`, start: `${plantingYear}-03-01`, seed, bower, taxa, plantings, events, viewpoints: [...viewpoints], ...(site ? { site } : {}) };
}

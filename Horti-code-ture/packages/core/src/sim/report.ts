/**
 * The design report: what a run means for someone deciding about a Bower.
 * SIMULATION_KEY.md section 8 lists the outputs; PROJECT_CONTEXT.md section 2
 * lists the questions. Each part of the report answers one of them.
 *
 * Everything here is computed from the record of a run. Nothing is estimated
 * that the run did not produce: gardening hours and plant mass are left
 * unstated because no basis for them exists yet.
 */
import { type MaterialSummary, materialSummary, zoneContains } from '../bower/types.ts';
import { v3 } from '../math/vec3.ts';
import { type ProvenanceEntry, type Sourced, summariseProvenance } from '../provenance.ts';
import { flowerState, fruitState, leafState, seasonsOf } from '../render/presence.ts';
import { WINTER_EVERGREEN_COVER, WINTER_MONTH } from '../targets.ts';
import type { EvidenceStatus, GardenerEventType } from '../vocab.ts';
import type { Simulation } from './engine.ts';
import { type CutBand, type JoinAccount, type UnmadeBind, formatJoins, joinReport } from './join-report.ts';
import { conductsFromState } from './join-model.ts';
import { joinProvenance } from './joins.ts';
import { type LightReport, formatLight, lightReport } from './light-report.ts';
import { modelProvenance } from './model.ts';
import { type Press, findPresses } from './presses.ts';
import { toRenderData } from './render-data.ts';
import type { Plant } from './types.ts';
import { type ViewCoverage, type Viewpoint, viewCoverage } from './view.ts';

export interface PlantAccount {
  plantId: string;
  label: string;
  taxonId: string;
  /** Permanent stems, and shoots of the year not yet cut or shed. */
  frameworkM: number;
  annualShootsM: number;
  spurs: number;
  /** Flowering side shoots: short free-standing shoots thrown by established stems. */
  sideShoots: number;
  /** Highest point of the permanent stems; shoots of the year standing above them are not counted. */
  highestM: number;
  /** Length of route this plant holds, and its share of all route in the Bower. */
  routeHeldM: number;
  routeShare: number;
  /** Stretches of route held by the plant itself, and those a gardener tied. */
  heldUnaided: number;
  tiedIn: number;
  /** Volume of living stem: a proxy only, see `DesignReport.proxyNote`. */
  stemVolumeM3: number;
}

export interface MonthAccount {
  month: number;
  /** ISO date sampled: the 15th. */
  date: string;
  views: ViewCoverage[];
  /** Leaves out, and flowers open, by plant. */
  leaves: Record<string, number>;
  flowers: Record<string, number>;
  /** Fruit on the plant, at any stage from just set to ripe, by plant. */
  fruits: Record<string, number>;
}

export const HEIGHT_ZONES = ['within reach, under 2 m', '2 to 3 m', 'above 3 m'] as const;
export type HeightZone = (typeof HEIGHT_ZONES)[number];

export interface GardeningYear {
  year: number;
  actions: Partial<Record<GardenerEventType, number>>;
  stemRemovedM: number;
  /** Stretches of stem tied in during the year. */
  tieIns: number;
  floralBudsRemoved: number;
}

/**
 * `caveat`: something the taxon's profile says about how it holds on that the attachment rule does not act on.
 * `not_modelled`: the plant has no flowers in the run, because which of its wood flowers is not known.
 * `part_not_modelled`: some other part of it (fruit, tendrils, coiled leaf stalks, clinging rootlets, prickles)
 * is left out, because its growth model leaves the numbers unknown.
 */
export type AlertKind =
  | 'no_hold'
  | 'headroom'
  | 'thickening_watch'
  // its stems, thickening where they lie, would go into timber or a cable: where it will grow round, be pinched or take it in (presses.ts)
  | 'presses_structure'
  | 'joints_reached'
  // a tie on a join is narrower than a stem it holds, and is not loosened in time (join-report.ts)
  | 'tie_girdles'
  // a bind the planting plan names was never made: the stems did not both reach its place
  | 'bind_not_made'
  // a cut took a join with what it took, before the join conducts: what is above would have lived on through it later (join-report.ts)
  | 'cut_before_join_conducts'
  | 'crown_not_reached'
  | 'not_modelled'
  | 'part_not_modelled'
  | 'assumed'
  // its unsupported shoots are drawn with the generic shoot of a woody climber, for want of its own numbers
  | 'generic_shoot'
  | 'caveat'
  | 'not_replanted'
  | 'recorded_only'
  // a plant placed against what its profile says of light and aspect: see light-report.ts
  | 'less_sun_than_profile'
  | 'more_sun_than_profile'
  | 'aspect_against_profile'
  | 'light_unread'
  | 'shelter_not_modelled';

/**
 * Winter evergreen cover, read against the design target.
 *
 * The target asks for a share of "visually prominent areas with retained
 * winter evergreen coverage", with timber meant to show elsewhere. It does not
 * say what the share is of, so the run is read two ways and both are given.
 *
 * As laid out: the share of all route that plants which keep their leaves
 * hold. This is where winter green is, however thin.
 *
 * As seen: from each viewpoint, evergreen leaf as a share of the structure's
 * extent in the view, open bays between members included; and beside it, how
 * much of the timber seen on the bare structure that leaf hides. A plant on
 * the outer face of a member hides none of it from a visitor inside.
 *
 * A planting can be laid out to the target and still read as bare timber:
 * the gap between the two readings is leaf density, and bays with nothing
 * across them for foliage to fill.
 */
export interface WinterCheck {
  target: Sourced<[number, number]>;
  /** ISO date the cover was read on. */
  date: string;
  /** As laid out: share of all route held on that date by plants that keep their leaves. */
  routeHeldByEvergreens: number;
  layoutAgainst: 'below' | 'within' | 'above';
  views: {
    viewpointId: string;
    /** As seen: evergreen leaf as a share of the structure's extent in the view. */
    evergreen: number;
    against: 'below' | 'within' | 'above';
    /** Of the timber seen from here on the bare structure, the share hidden behind evergreen leaf. */
    timberHidden: number;
  }[];
}

export interface Alert {
  kind: AlertKind;
  plantId: string | null;
  count: number;
  text: string;
}

export interface DesignReport {
  scenario: string;
  /** The calendar year the monthly figures describe. */
  year: number;
  structure: MaterialSummary & { routeM: number; crownHeightM: number };
  plants: PlantAccount[];
  /** How each plant stood at the end of its 1st, 3rd, 5th, 10th and 20th years, as far as the run goes, and at its end. */
  milestones: { plantId: string; yearsAfterPlanting: number; year: number; frameworkM: number; routeShare: number; highestM: number; flowersOpened: number }[];
  /** Parameters this scenario varied from the taxon's growth model, each with its stated reason. */
  variations: { taxonId: string; parameter: string; value: unknown; basis: string }[];
  /** Route held by any plant, and route nothing has reached. */
  routes: { heldM: number; freeM: number; heldShare: number };
  /** Joints between timber members that a plant holding by aerial roots has reached with nobody tying it: where to inspect. */
  jointsReached: { plantId: string; nodeIds: string[]; highestM: number }[];
  viewpoints: Viewpoint[];
  months: MonthAccount[];
  /** Months of the year, of those sampled, in which no plant had a flower open on the 15th. */
  flowerlessMonths: number[];
  /** Null where the run has no viewpoints or does not reach the winter of the year reported. */
  winter: WinterCheck | null;
  /** The light on the structure and on each plant in the year reported, and each plant's place against its profile. */
  light: LightReport;
  /** Flowers that opened in the year, by plant and by height above the ground. */
  flowersByHeight: { plantId: string; zone: HeightZone; count: number }[];
  gardening: GardeningYear[];
  /** Left unstated: no basis exists for hours per task. */
  gardeningHours: null;
  alerts: Alert[];
  /**
   * Every place where a stem, thickening where it lies, would go into timber or a cable by the end of the run
   * (presses.ts): host, first day, depth, and whether a cable is engulfed. For a viewer to show; not drawn yet.
   */
  presses: Press[];
  /**
   * Joins a gardener bound between stems, with their states by year on provisional timings, and planned binds never
   * made, and each planned cut below a join with its band of earliest safe dates (join-report.ts). Absent where the
   * run planned no bind.
   */
  joins?: { made: JoinAccount[]; unmade: UnmadeBind[]; cuts: CutBand[] };
  /**
   * Each stem led from a stool to a line (`TrainingPlan.leads`): its free stretch from the bed, where it is tied from,
   * and when. Absent where no plant's stems are led so.
   */
  leads?: LeadAccount[];
  assumptions: Record<string, Record<EvidenceStatus, number>>;
  proxyNote: string;
  statement: string;
}

/** One stem led from a plant's stool to a line (`TrainingPlan.leads`), as the design report gives it. */
export interface LeadAccount {
  plantId: string;
  /** Which lead of the plant, and which of its stems, counted from 1. */
  lead: number;
  stem: number;
  of: number;
  along: readonly string[];
  /** Where on the first member of `along` it is tied from, m along it from its first point: the design's, standing given. */
  fromM: number;
  /** The free stretch, straight from the bed to the place it is tied, m: stem with no support and no route. */
  freeM: number;
  /** The place it is tied, in the Bower's frame. */
  tieAt: [number, number, number];
  /** The day it was tied there, or null where it has not come to it or could not be tied. */
  tied: string | null;
  /**
   * The farthest a shoot of the plant stands out unsupported, where its own library gives it (`mechanics.searcherReachM`,
   * not the generic climber's), m; null where it gives none, and the free length is for the reader to judge.
   */
  standsOutM: number | null;
  /** The length of stock the plant was planted with, where the planting gives it, m: stock at least `freeM` long spans the free stretch and is tied there on planting day. */
  stockM: number | null;
}

/** The stems led from stools in a run, one line each; null where there are none. */
function leadAccounts(sim: Simulation): LeadAccount[] | null {
  const out: LeadAccount[] = [];
  const r = (x: number) => Math.round(x * 1000) / 1000;
  for (const plant of sim.plants.values()) {
    const leads = plant.training.leads;
    if (!leads) continue;
    const { model } = sim.scenario.taxa.get(plant.taxonId)!;
    const own = model.params['mechanics.searcherReachM'].value;
    for (const id of plant.axisIds) {
      const a = sim.axes.get(id)!;
      if (!a.led || a.parent !== null || a.bornYear < plant.plantedYear) continue;
      const lead = leads[a.led.lead]!;
      out.push({
        plantId: plant.id,
        lead: a.led.lead + 1,
        stem: a.led.stem + 1,
        of: lead.stems,
        along: lead.along,
        fromM: lead.fromM,
        freeM: r(a.led.freeM),
        tieAt: [r(a.led.tieAt.x), r(a.led.tieAt.y), r(a.led.tieAt.z)],
        tied: a.led.tiedDay === null ? null : sim.calendar.dateOf(a.led.tiedDay).iso,
        standsOutM: typeof own === 'number' ? own : null,
        stockM: sim.scenario.plantings.find((p) => p.plantId === plant.id)?.stockLengthM ?? null,
      });
    }
  }
  return out.length ? out : null;
}

/**
 * Why a plant's framework stands below the top of the structure at the end of a run, in the order the reasons bind:
 * the gardener's plan; a length given for its stems; the support; and otherwise time, since a main stem with support
 * ahead of it and nothing to stop it is still on its way. A reader is not to take one for another: a plant that is
 * held, one that has come to the length of its stems and one that is slow call for different decisions.
 */
function whyBelowTheTop(sim: Simulation, plant: Plant): string {
  const extent = plant.training.extent;
  if (extent.to === 'height') return `the gardener's plan holds its framework below ${extent.heightM.toFixed(1)} m, and it could be taken higher`;
  const mains = plant.axisIds.map((id) => sim.axes.get(id)!).filter((a) => a.role === 'leader' && a.removedDay === null);
  const growing = mains.filter((a) => a.tip.state !== 'stopped');
  if (growing.length) return 'its main stems were still extending when the run ended, with support ahead of them: time, not a length, is what it lacked. How soon it arrives hangs on how fast it grows, which is a range';
  const length = sim.scenario.taxa.get(plant.taxonId)!.model.params['architecture.maxStemLengthM'];
  if (length.value && mains.some((a) => a.tip.state === 'stopped' && a.tip.reason.includes('length given for a stem'))) {
    return `its main stems came to the length given for a stem of this plant, ${length.value[0] === length.value[1] ? length.value[0] : `${length.value[0]} to ${length.value[1]}`} m: length of stem, not height, is what ran out`;
  }
  return 'its main stems found no way on: route, not height, is what ran out';
}

/**
 * One plant's presses into the structure, as a sentence: how many places, the deepest, and the cables it engulfs and
 * from which year. Null where there are none.
 */
export function pressAlert(presses: readonly Press[], yearOf: (day: number) => number): { count: number; text: string } | null {
  if (!presses.length) return null;
  const cables = presses.filter((p) => p.kind === 'cable').length;
  const deepest = presses.reduce((a, b) => (b.depthMm > a.depthMm ? b : a));
  const held = presses.filter((p) => p.held).length;
  const where = `${presses.length - cables} on timber, ${cables} on cable${held < presses.length ? `; ${presses.length - held} from shoots standing free` : ''}`;
  let text = `as its stems thicken they would press into the structure in ${presses.length} place${presses.length === 1 ? '' : 's'} (${where}), the deepest ${Math.round(deepest.depthMm)} mm into ${deepest.hostId} (${deepest.axisId}, from ${yearOf(deepest.firstDay)})`;
  const engulfed = presses.filter((p) => p.outcome === 'engulfed').sort((a, b) => a.engulfedDay! - b.engulfedDay!);
  if (engulfed.length) {
    const hosts = [...new Set(engulfed.map((p) => p.hostId))];
    text += `; ${engulfed.length} engulf${engulfed.length === 1 ? 's' : ''} a cable (${hosts.join(', ')}), the first from ${yearOf(engulfed[0]!.engulfedDay!)}: steel inside a living stem is a cost to the building and to the plant`;
  }
  text += '. A plant grows round, is pinched by or takes in what it presses on, so these are the places to train it round, join it on purpose, or move the fixing';
  return { count: presses.length, text };
}

const zoneOf = (z: number): HeightZone => (z < 2 ? HEIGHT_ZONES[0] : z < 3 ? HEIGHT_ZONES[1] : HEIGHT_ZONES[2]);
const pad = (n: number) => String(n).padStart(2, '0');

export interface ReportOptions {
  /** Calendar year for the monthly figures; default the last full year simulated. */
  year?: number;
  viewpoints?: readonly Viewpoint[];
  /** Stem diameter, wound round timber, above which a stretch is listed for watching. */
  watchDiameterMm?: number;
}

export function designReport(sim: Simulation, options: ReportOptions = {}): DesignReport {
  const cal = sim.calendar;
  const last = cal.dateOf(Math.max(0, sim.day));
  const year = options.year ?? (last.month === 12 && last.dayOfMonth === 31 ? last.year : last.year - 1);
  const viewpoints = [...(options.viewpoints ?? sim.scenario.viewpoints ?? [])];
  const watchMm = options.watchDiameterMm ?? 30;
  const { bower } = sim.scenario;
  const { graph } = bower;
  const data = toRenderData(sim);
  // after the render data, which brings every stem's radius up to the last day
  const presses = findPresses(sim);
  const routeM = graph.totalLength;
  let crown = 0;
  for (const n of graph.nodes.values()) crown = Math.max(crown, n.position.z);

  // ---- plants and routes ------------------------------------------------------
  const heldAll = new Set<string>();
  const alerts: Alert[] = [];
  // a joint is a node where two or more different timber members meet
  const joints = new Set<string>();
  for (const n of graph.nodes.keys()) {
    const members = new Set<string>();
    for (const e of graph.edges.values()) if ((e.from === n || e.to === n) && e.kind === 'timber' && e.host.type === 'member') members.add(e.host.id);
    if (members.size >= 2) joints.add(n);
  }
  const jointsReached: DesignReport['jointsReached'] = [];
  const plants: PlantAccount[] = [];
  for (const plant of sim.plants.values()) {
    const { profile } = sim.scenario.taxa.get(plant.taxonId)!;
    const acc: PlantAccount = { plantId: plant.id, label: profile.names.label, taxonId: plant.taxonId, frameworkM: 0, annualShootsM: 0, spurs: 0, sideShoots: 0, highestM: 0, routeHeldM: 0, routeShare: 0, heldUnaided: 0, tiedIn: 0, stemVolumeM3: 0 };
    const held = new Set<string>();
    const clung = new Set<string>();
    let watch = 0;
    let thickest = 0;
    for (const id of plant.axisIds) {
      const a = sim.axes.get(id)!;
      if (a.removedDay !== null || a.alive === 0) continue;
      const len = a.lengthAt[a.alive - 1]!;
      if (a.role === 'leader' || a.role === 'lateral') acc.frameworkM += len;
      else if (a.role === 'whip') acc.annualShootsM += len;
      else if (a.role === 'side_shoot') acc.sideShoots++;
      else acc.spurs++;
      const permanent = a.role === 'leader' || a.role === 'lateral';
      for (let i = 0; i < a.alive; i++) {
        if (permanent) acc.highestM = Math.max(acc.highestM, a.contact[i]!.z);
        if (i) acc.stemVolumeM3 += Math.PI * (a.radiusMm[i]! / 1000) ** 2 * (a.lengthAt[i]! - a.lengthAt[i - 1]!);
      }
      for (const r of a.runs) {
        if (r.status === 'detached') continue;
        held.add(r.edgeId);
        if (r.by === 'plant') acc.heldUnaided++;
        else acc.tiedIn++;
        // a stretch clung to from end to end has brought the plant to the joint at its far end
        if (profile.attachment.mechanism === 'aerial_root' && r.by === 'plant' && joints.has(r.toNode) && a.nodesPassed.some((n) => n.nodeId === r.toNode && n.pointIndex < a.alive)) clung.add(r.toNode);
        // a stem wound round timber goes on thickening where it is: CONSTRAINTS section 2, "Ageing/thickening risk"
        if (r.mode === 'twine' && graph.edges.get(r.edgeId)!.kind === 'timber') {
          let d = 0;
          for (let i = r.firstPoint; i <= Math.min(r.lastPoint, a.alive - 1); i++) d = Math.max(d, 2 * a.radiusMm[i]!);
          if (d >= watchMm) {
            watch++;
            thickest = Math.max(thickest, d);
          }
        }
      }
    }
    for (const e of held) {
      acc.routeHeldM += graph.edges.get(e)!.curve.length;
      heldAll.add(e);
    }
    acc.routeShare = routeM ? acc.routeHeldM / routeM : 0;
    plants.push(acc);

    if (clung.size) {
      const nodeIds = [...clung].sort();
      const top = nodeIds.reduce((best, id) => (graph.nodes.get(id)!.position.z > graph.nodes.get(best)!.position.z ? id : best), nodeIds[0]!);
      const highestM = graph.nodes.get(top)!.position.z;
      jointsReached.push({ plantId: plant.id, nodeIds, highestM });
      alerts.push({ kind: 'joints_reached', plantId: plant.id, count: nodeIds.length, text: `has clung its way unaided to ${nodeIds.length} joint${nodeIds.length === 1 ? '' : 's'} between timber members, the highest ${highestM.toFixed(1)} m up (${top}): stems can enter gaps there and thicken, so these are the joints to inspect` });
    }
    const pressed = pressAlert(
      presses.filter((p) => p.plantId === plant.id),
      (day) => cal.dateOf(day).year,
    );
    if (pressed) alerts.push({ kind: 'presses_structure', plantId: plant.id, count: pressed.count, text: pressed.text });
    if (watch) alerts.push({ kind: 'thickening_watch', plantId: plant.id, count: watch, text: `${watch} stretch${watch === 1 ? '' : 'es'} where a stem of ${watchMm} mm or more is wound round a timber member (thickest ${Math.round(thickest)} mm): it will go on thickening there, so keep these in view` });
    const stalled = sim.decisions.filter((d) => d.plantId === plant.id && d.kind === 'no_route' && d.text.includes('nobody ties it in'));
    if (stalled.length) alerts.push({ kind: 'no_hold', plantId: plant.id, count: stalled.length, text: `${stalled.length} shoot${stalled.length === 1 ? '' : 's'} stopped for want of a hold, and nobody tied the shoot in. First: ${stalled[0]!.text}` });
    if (acc.frameworkM > 0 && acc.highestM < crown * 0.97) alerts.push({ kind: 'crown_not_reached', plantId: plant.id, count: 1, text: `reached ${acc.highestM.toFixed(1)} m on a structure whose routes go to ${crown.toFixed(1)} m: ${whyBelowTheTop(sim, plant)}` });
    for (const d of sim.decisions) if (d.plantId === plant.id && (d.kind === 'not_modelled' || d.kind === 'part_not_modelled' || d.kind === 'assumed' || d.kind === 'generic_shoot')) alerts.push({ kind: d.kind, plantId: plant.id, count: 1, text: d.text });
    if (profile.ukCultivation === 'annual_replant' && !sim.events.some((e) => e.plantId === plant.id && (e.type === 'plant' || e.type === 'annual_replant') && e.modelled && cal.dateOf(e.day).year === year)) {
      alerts.push({ kind: 'not_replanted', plantId: plant.id, count: 1, text: `an annual, and nobody planted it in ${year}: nothing grew at ${plant.stationId} that year` });
    }
    if (profile.attachment.caveat) alerts.push({ kind: 'caveat', plantId: plant.id, count: 1, text: `the profile says of how it holds on, and the model does not act on it: ${profile.attachment.caveat}` });
  }
  const heldM = [...heldAll].reduce((s, e) => s + graph.edges.get(e)!.curve.length, 0);

  // ---- month by month -----------------------------------------------------------
  const days = Array.from({ length: 12 }, (_, m) => cal.dayOf(`${year}-${pad(m + 1)}-15`)).filter((d) => d >= 0 && d <= sim.day);
  const yearOfDay = (d: number) => cal.dateOf(d).year;
  const views = viewpoints.map((vp) => viewCoverage(bower, data, vp, days, yearOfDay));
  const seasons = seasonsOf(data, year);
  const months: MonthAccount[] = days.map((day, k) => {
    const leaves: Record<string, number> = {};
    const flowers: Record<string, number> = {};
    for (const lf of data.leaves) if (leafState(lf, seasons.get(lf.plantId), day).present) leaves[lf.plantId] = (leaves[lf.plantId] ?? 0) + 1;
    for (const fl of data.flowers) if (flowerState(fl, day).phase === 'open') flowers[fl.plantId] = (flowers[fl.plantId] ?? 0) + 1;
    const fruits: Record<string, number> = {};
    for (const fr of data.fruits) if (fruitState(fr, day).phase !== 'absent') fruits[fr.plantId] = (fruits[fr.plantId] ?? 0) + 1;
    const date = cal.dateOf(day);
    return { month: date.month, date: date.iso, views: views.map((v) => v[k]!), leaves, flowers, fruits };
  });
  const flowerlessMonths = months.filter((m) => !Object.values(m.flowers).some((n) => n > 0)).map((m) => m.month);
  const [lo, hi] = WINTER_EVERGREEN_COVER.value!;
  const against = (x: number): 'below' | 'within' | 'above' => (x < lo ? 'below' : x > hi ? 'above' : 'within');
  const january = months.find((m) => m.month === WINTER_MONTH);
  let winter: WinterCheck | null = null;
  if (january && january.views.length) {
    // every stretch that a plant which keeps its leaves held on that day, on stems that are still there
    const janDay = cal.dayOf(january.date);
    const heldGreen = new Set<string>();
    for (const plant of sim.plants.values()) {
      if (sim.scenario.taxa.get(plant.taxonId)!.profile.leafHabit.value !== 'evergreen') continue;
      for (const id of plant.axisIds) {
        const a = sim.axes.get(id)!;
        if (a.removedDay !== null && a.removedDay <= janDay) continue;
        for (const r of a.runs) if (r.status !== 'detached' && r.day <= janDay) heldGreen.add(r.edgeId);
      }
    }
    const routeM = graph.totalLength;
    const routeHeldByEvergreens = routeM ? Math.min(1, [...heldGreen].reduce((s, e) => s + graph.edges.get(e)!.curve.length, 0) / routeM) : 0;
    winter = {
      target: WINTER_EVERGREEN_COVER,
      date: january.date,
      routeHeldByEvergreens,
      layoutAgainst: against(routeHeldByEvergreens),
      views: january.views.map((v) => ({ viewpointId: v.viewpointId, evergreen: v.evergreenFoliage, against: against(v.evergreenFoliage), timberHidden: v.timberBehindEvergreen })),
    };
  }

  // ---- flowers by height, and anything hanging into headroom ---------------------
  const byHeight = new Map<string, number>();
  const low = new Map<string, number>();
  const headroom = bower.zones.filter((z) => z.kind === 'headroom');
  for (const fl of data.flowers) {
    // the flowers that opened in the calendar year the report describes, as the plants' yearly counts (`flowersOpened`)
    // take them: a display that runs through the new year is counted in the year each flower opened, not the year its
    // season began, or its January flowers would be in no year's count
    if (cal.dateOf(fl.openDay).year !== year) continue;
    const key = `${fl.plantId}|${zoneOf(fl.position[2])}`;
    byHeight.set(key, (byHeight.get(key) ?? 0) + 1);
    // a long inflorescence reaches its own length from where it is attached: straight down where it hangs, along its direction where it is held
    const reach = fl.lengthM > 0.15 ? fl.lengthM : 0;
    const [dx, dy, dz] = fl.direction ?? [0, 0, -1];
    const tip = v3(fl.position[0] + dx * reach, fl.position[1] + dy * reach, fl.position[2] + dz * reach);
    if (headroom.some((z) => zoneContains(z, tip))) low.set(fl.plantId, (low.get(fl.plantId) ?? 0) + 1);
  }
  for (const [plantId, n] of low) alerts.push({ kind: 'headroom', plantId, count: n, text: `${n} flower${n === 1 ? '' : 's'} in ${year} hung into a headroom zone` });
  // flowering side shoots stand clear of the structure, so they are checked as stems: any that reaches into headroom
  for (const plant of sim.plants.values()) {
    let standing = 0;
    for (const id of plant.axisIds) {
      const a = sim.axes.get(id)!;
      if (a.role !== 'side_shoot' || a.removedDay !== null) continue;
      if (a.contact.slice(1, a.alive).some((p) => headroom.some((z) => zoneContains(z, p)))) standing++;
    }
    if (standing) alerts.push({ kind: 'headroom', plantId: plant.id, count: standing, text: `${standing} flowering side shoot${standing === 1 ? ' stands' : 's stand'} out into a headroom zone at the end of the run` });
  }
  const flowersByHeight = [...byHeight].map(([key, count]) => {
    const [plantId, zone] = key.split('|') as [string, HeightZone];
    return { plantId, zone, count };
  });

  // ---- the gardener's year --------------------------------------------------------
  const gardening = new Map<number, GardeningYear>();
  const gy = (y: number) => {
    let g = gardening.get(y);
    if (!g) gardening.set(y, (g = { year: y, actions: {}, stemRemovedM: 0, tieIns: 0, floralBudsRemoved: 0 }));
    return g;
  };
  let recordedOnly = 0;
  for (const e of sim.events) {
    const g = gy(cal.dateOf(e.day).year);
    g.actions[e.type] = (g.actions[e.type] ?? 0) + 1;
    g.stemRemovedM += e.effects.stemRemovedM;
    g.floralBudsRemoved += e.effects.floralBudsRemoved;
    if (!e.modelled) recordedOnly++;
  }
  for (const a of sim.axes.values()) for (const r of a.runs) if (r.by !== 'plant') gy(cal.dateOf(r.day).year).tieIns++;
  if (recordedOnly) alerts.push({ kind: 'recorded_only', plantId: null, count: recordedOnly, text: `${recordedOnly} gardener action${recordedOnly === 1 ? ' was' : 's were'} recorded but had no effect, because the model does not act on that kind yet` });

  // ---- over the years -------------------------------------------------------------
  const milestones: DesignReport['milestones'] = [];
  for (const plant of sim.plants.values()) {
    const mine = sim.summaries.filter((s) => s.plantId === plant.id);
    const lastYear = mine[mine.length - 1]?.year;
    for (const s of mine) {
      const n = s.year - plant.plantedYear + 1;
      if ([1, 3, 5, 10, 20].includes(n) || s.year === lastYear) milestones.push({ plantId: plant.id, yearsAfterPlanting: n, year: s.year, frameworkM: s.frameworkM, routeShare: s.routeShare, highestM: s.highestM, flowersOpened: s.flowersOpened });
    }
  }

  // ---- joins between stems, where the plan binds any ---------------------------------
  const joined = joinReport(sim);
  if (joined) alerts.push(...joined.alerts);
  const led = leadAccounts(sim);

  // ---- light, and each plant's place against its profile ---------------------------
  const lit = lightReport(sim, year);
  alerts.push(...lit.alerts);

  // ---- what it all rests on -------------------------------------------------------
  const assumptions: Record<string, Record<EvidenceStatus, number>> = {};
  const variations: DesignReport['variations'] = [];
  for (const taxonId of new Set([...sim.plants.values()].map((p) => p.taxonId))) {
    const entries: ProvenanceEntry[] = modelProvenance(sim.scenario.taxa.get(taxonId)!.model);
    assumptions[taxonId] = summariseProvenance(entries);
    for (const e of entries) if (e.basis?.startsWith('Varied for this scenario')) variations.push({ taxonId, parameter: e.path, value: e.value, basis: e.basis });
  }
  assumptions['light model'] = lit.light.assumptions;
  if (sim.joins.joins.length) assumptions['joins between stems'] = summariseProvenance(joinProvenance(sim.joins.joins, { lastDay: Math.max(0, sim.day), from: conductsFromState(sim.scenario) }));

  return {
    scenario: sim.scenario.name,
    year,
    structure: { ...materialSummary(bower), routeM, crownHeightM: crown },
    plants,
    milestones,
    variations,
    // summed in a different order from the total, so guard the last decimal place
    routes: { heldM: Math.min(heldM, routeM), freeM: Math.max(0, routeM - heldM), heldShare: routeM ? Math.min(1, heldM / routeM) : 0 },
    jointsReached,
    viewpoints,
    months,
    flowerlessMonths,
    winter,
    light: lit.light,
    flowersByHeight,
    gardening: [...gardening.values()].sort((a, b) => a.year - b.year),
    gardeningHours: null,
    alerts,
    presses,
    ...(joined ? { joins: { made: joined.joins, unmade: joined.unmade, cuts: joined.cuts } } : {}),
    ...(led ? { leads: led } : {}),
    assumptions,
    proxyNote: 'Stem volume is a bookkeeping proxy from modelled stem lengths and radii. It is not a mass, a load or an engineering quantity, and must not be used to size anything.',
    statement: data.statement,
  };
}

const pct = (x: number) => `${Math.round(100 * x)}%`;

/** The report as plain text, for a terminal or a file. */
export function formatDesignReport(r: DesignReport): string {
  const out: string[] = [];
  const line = (s = '') => out.push(s);
  const names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  // wide enough for the longest plant id in the run
  const idW = Math.max(12, ...r.plants.map((p) => p.plantId.length + 2));
  line(r.scenario);
  line(r.statement);
  line();
  line('STRUCTURE');
  line(`  glulam ${r.structure.primaryTimberM.toFixed(0)} m, timber sub-lattice ${r.structure.subLatticeTimberM.toFixed(0)} m, steel cable ${r.structure.steelCableM.toFixed(0)} m`);
  line(`  plant route ${r.structure.routeM.toFixed(0)} m, of which ${pct(r.structure.steelShareOfRoute)} is steel; highest point of any route ${r.structure.crownHeightM.toFixed(2)} m`);
  line();
  line('PLANTS at the end of the run');
  for (const p of r.plants) {
    line(`  ${p.plantId} (${p.label})`);
    line(`    framework ${p.frameworkM.toFixed(1)} m, shoots of the year ${p.annualShootsM.toFixed(1)} m, ${p.spurs} spurs, ${p.sideShoots ? `${p.sideShoots} flowering side shoots, ` : ''}framework reaches ${p.highestM.toFixed(2)} m`);
    line(`    holds ${p.routeHeldM.toFixed(0)} m of route (${pct(p.routeShare)}): ${p.heldUnaided} stretches by itself, ${p.tiedIn} tied in by the gardener`);
  }
  line(`  route held by any plant ${pct(r.routes.heldShare)}; ${r.routes.freeM.toFixed(0)} m carries nothing`);
  line();
  if (r.milestones.length) {
    line('OVER THE YEARS (at the end of each plant’s 1st, 3rd, 5th and 10th years, and of the run)');
    line(`  ${'plant'.padEnd(idW)}${'year'.padStart(5)}${'framework'.padStart(11)}${'route held'.padStart(12)}${'highest'.padStart(9)}${'flowers'.padStart(9)}`);
    for (const m of r.milestones) {
      line(`  ${m.plantId.padEnd(idW)}${String(m.yearsAfterPlanting).padStart(5)}${`${m.frameworkM.toFixed(1)} m`.padStart(11)}${pct(m.routeShare).padStart(12)}${`${m.highestM.toFixed(1)} m`.padStart(9)}${String(m.flowersOpened).padStart(9)}`);
    }
    line();
  }
  if (r.months.length) {
    line(`THROUGH ${r.year}, on the 15th of each month`);
    line('  timber seen: of the timber seen on the bare structure. The rest: of the rectangle the structure fills in the view, open space included');
    for (const vp of r.viewpoints) {
      line(`  ${vp.label}`);
      line(`    ${'month'.padEnd(6)}${'timber seen'.padStart(12)}${'in leaf'.padStart(9)}${'evergreen'.padStart(11)}${'in flower'.padStart(11)}`);
      for (const m of r.months) {
        const v = m.views.find((x) => x.viewpointId === vp.id)!;
        line(`    ${names[m.month - 1]!.padEnd(6)}${pct(v.timberVisible).padStart(12)}${pct(v.foliage).padStart(9)}${pct(v.evergreenFoliage).padStart(11)}${pct(v.flowers).padStart(11)}`);
      }
    }
    line('  flowers open, by plant');
    line(`    ${''.padEnd(idW)}${r.months.map((m) => names[m.month - 1]!.padStart(5)).join('')}`);
    for (const p of r.plants) {
      const row = r.months.map((m) => String(m.flowers[p.plantId] || '.').padStart(5)).join('');
      if (r.months.some((m) => m.flowers[p.plantId])) line(`    ${p.plantId.padEnd(idW)}${row}`);
    }
    line(r.flowerlessMonths.length ? `  nothing in flower in mid ${r.flowerlessMonths.map((m) => names[m - 1]).join(', ')}` : '  something in flower in the middle of every month');
    if (r.months.some((m) => Object.values(m.fruits).some((n) => n > 0))) {
      line('  fruit on the plant, from just set to ripe, by plant');
      line(`    ${''.padEnd(idW)}${r.months.map((m) => names[m.month - 1]!.padStart(5)).join('')}`);
      for (const p of r.plants) {
        const row = r.months.map((m) => String(m.fruits[p.plantId] || '.').padStart(5)).join('');
        if (r.months.some((m) => m.fruits[p.plantId])) line(`    ${p.plantId.padEnd(idW)}${row}`);
      }
    }
    line();
  }
  if (r.winter) {
    const [lo, hi] = r.winter.target.value!;
    const verdict = (a: 'below' | 'within' | 'above') => (a === 'within' ? 'within the target' : `${a} the target`);
    const fine = (x: number) => `${(100 * x).toFixed(x < 0.1 ? 1 : 0)}%`;
    line(`WINTER EVERGREEN COVER on ${r.winter.date}, against the design target of ${pct(lo)} to ${pct(hi)} (a target to test, not a fact about plants)`);
    line(`  as laid out: plants that keep their leaves hold ${pct(r.winter.routeHeldByEvergreens)} of the route  ${verdict(r.winter.layoutAgainst)}`);
    line("  as seen: evergreen leaf as a share of the structure's extent in each view, open bays included, and the timber it hides");
    for (const v of r.winter.views) {
      line(`    ${(r.viewpoints.find((x) => x.id === v.viewpointId)?.label ?? v.viewpointId).padEnd(44)}${fine(v.evergreen).padStart(6)}  ${verdict(v.against).padEnd(18)}  hides ${fine(v.timberHidden)} of the timber seen`);
    }
    if (r.winter.layoutAgainst !== 'below' && r.winter.views.some((v) => v.against === 'below')) {
      line('  The evergreens hold enough of the structure and do not yet read as cover: the difference is how dense their leaf is,');
      line('  which has not been measured, and whether the bays between members have anything across them for foliage to fill.');
    }
    line();
  }
  for (const l of formatLight(r.light, r.year, idW)) line(l);
  line();
  if (r.flowersByHeight.length) {
    line(`FLOWERS that opened in ${r.year}, by height`);
    for (const p of r.plants) {
      const cells = HEIGHT_ZONES.map((z) => `${z}: ${r.flowersByHeight.find((f) => f.plantId === p.plantId && f.zone === z)?.count ?? 0}`);
      if (r.flowersByHeight.some((f) => f.plantId === p.plantId)) line(`  ${p.plantId.padEnd(idW)} ${cells.join('; ')}`);
    }
    line();
  }
  line('GARDENING, by year (hours are not estimated: there is no basis for them yet)');
  for (const g of r.gardening) {
    const acts = Object.entries(g.actions).map(([k, v]) => `${v} ${k}`);
    line(`  ${g.year}: ${acts.join(', ') || 'no visits'}; ${g.tieIns} tie-ins; ${g.stemRemovedM.toFixed(0)} m of stem cut${g.floralBudsRemoved ? `; ${g.floralBudsRemoved} flower buds lost to cuts` : ''}`);
  }
  line();
  const engulfed = r.presses.filter((p) => p.outcome === 'engulfed').length;
  line('STEMS AGAINST THE STRUCTURE by the end of the run');
  line(
    r.presses.length
      ? `  ${r.presses.length} place${r.presses.length === 1 ? '' : 's'} where a thickening stem would press into timber or a cable, the deepest ${Math.round(Math.max(...r.presses.map((p) => p.depthMm)))} mm; ${engulfed ? `${engulfed} engulf${engulfed === 1 ? 's' : ''} a cable` : 'no cable engulfed'} (by plant under TO KEEP IN VIEW)`
      : '  no stem presses into timber or a cable',
  );
  line();
  if (r.leads) {
    line('STEMS LED FROM THE STOOL (each stem free from the bed to where it is tied, then led along its line; where it is tied is the design\'s)');
    for (const l of r.leads) {
      const judged =
        l.stockM !== null && l.stockM >= l.freeM
          ? `the ${l.stockM} m of stock planted spans it: tied on planting day`
          : l.standsOutM === null
            ? 'no figure in the library for how far it stands unsupported: judge it'
            : `within the ${l.standsOutM} m the library gives for a shoot standing out unsupported`;
      line(`  ${l.plantId}, lead ${l.lead}, stem ${l.stem} of ${l.of}: ${l.freeM.toFixed(2)} m free from the bed (${judged}); tied from ${l.fromM.toFixed(2)} m along ${l.along[0]} at (${l.tieAt.map((x) => x.toFixed(2)).join(', ')}), then along ${l.along.join(', ')}; ${l.tied ? `tied on ${l.tied}` : 'not tied'}`);
    }
    line();
  }
  if (r.joins) {
    for (const l of formatJoins({ joins: r.joins.made, unmade: r.joins.unmade, cuts: r.joins.cuts })) line(l);
    line();
  }
  line('TO KEEP IN VIEW');
  if (!r.alerts.length) line('  nothing flagged');
  for (const a of r.alerts) line(`  ${a.plantId ?? 'all plants'}: ${a.text}`);
  line();
  line('WHAT THIS RESTS ON');
  for (const [taxonId, c] of Object.entries(r.assumptions)) line(`  ${taxonId}: ${c.provisional_design_assumption} provisional assumptions, ${c.published_plant_profile + c.peer_reviewed} published values, ${c.measured + c.calibrated} measured${c.unknown ? `, ${c.unknown} left unknown (the parts they describe are not in the run)` : ''}`);
  for (const v of r.variations) line(`  varied: ${v.taxonId} ${v.parameter} = ${JSON.stringify(v.value)}. ${v.basis}`);
  line(`  ${r.proxyNote}`);
  return out.join('\n');
}

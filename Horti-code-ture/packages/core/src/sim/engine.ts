/**
 * The growth engine: a plant that persists, on a daily clock, and can be
 * changed by what a gardener does to it.
 *
 * SIMULATION_KEY.md section 6 asks for three passes; each day runs them in
 * this order:
 *   management    gardener events dated today change the living graph
 *   seasonal      buds break, flower buds form, flowers open and fall
 *   architecture  shoots extend along the timber and cables, choosing routes
 *
 * Nothing is reset between years. Every stem, bud and leaf carries the day
 * it appeared and the day it went, so the whole history stays viewable.
 *
 * What makes a flower here (wisteria, old-wood flowering): a spur, or a shoot
 * cut back in summer, forms a flower bud in late summer; the bud has to
 * survive on its own wood through winter and any pruning; it opens the
 * following spring. No calendar date makes a flower without that chain.
 *
 * Every rate, chance and date comes from the taxon's GrowthModel, where each
 * is labelled with its evidence status. Almost all are provisional.
 *
 * Four things a taxon may or may not have are switched on by its model alone,
 * and are left out where the model leaves their numbers unknown:
 *   fruit                  a flower that went over on the plant may set
 *   appendages             tendrils, coiled leaf stalks, clinging rootlets, prickles
 *   forms and hold         which leaf, flower or fruit form; how an inflorescence is held
 *   flowering side shoots  short free-standing shoots from established stems
 * None of them draws from a plant's three random streams: each is decided from
 * the place it happens (`placeRng`), so that switching one on, or cutting one
 * off, moves nothing else on the plant.
 *
 * Four things a taxon may or may not do are switched on in the same way, and
 * decided in the same way:
 *   keep leaves through winter   a share of them (`winterFate`)
 *   shed old evergreen leaves    in a window of the year, not on 1 January (`evergreenFall`)
 *   flower again                 where a flower has gone over, in flushes (`flowerAgain`, `deadhead`)
 *   grow its side shoots on      a little more each year, up to a length (`sideShootSeason`)
 * A spur's leaf and a side shoot's leaf may have a size, spacing and lifespan
 * of their own. Day-of-year windows may run through the new year (`windows.ts`).
 */
import { type RouteHold, assessAttachment, routeHold } from '../attachment.ts';
import type { SupportEdge } from '../bower/types.ts';
import { Calendar, type CalendarDate } from '../calendar.ts';
import { type Vec3, UP, ZERO, add, addScaled, anyPerpendicular, cross, distance, dot, length, lerp, normalize, scale, smoothstep, sub, v3 } from '../math/vec3.ts';
import type { AppendageKind, GardenerEventType, MemberTier, OrganHeld } from '../vocab.ts';
import { FEEL_EVERY_M, type FreeShoot, GRAVITY, LIGHT_EVERY_M, PLUMB_RAD, ROD_SEGMENT_M, SOLVE_EVERY_M, type Rod, Surroundings, directionAt, inclineOf, modulusPa, replane, secondMomentM4, seekDirection, solveRod, startFreeShoot, steer } from './free-shoot.ts';
import { type LightFrom, openSkyLight } from './light-from.ts';
import { LightField } from './light.ts';
import { conductsFromState, PIPE_SPLIT_POWER } from './join-model.ts';
import { JoinBook, conductsFromDay, liesOnMember, nearestPoint, stateOn, visitAfterSeasons } from './joins.ts';
import { type Conduit, pipeLoads, wayDown, withNoWayDown } from './network.ts';
import { type GrowthModel, type OptionalParamKey, genericLeafKeys, genericShootKeys, genericSideShootKeys, known, leafParam, listAt, param, shootParam, sideShootParam } from './model.ts';
import { Rng, placeRng } from './rng.ts';
import { chooseFace, faceToward, freePath, liePath, pathAt, pathLength, twinePath } from './stem-path.ts';
import { type Bridge, type BridgeEnd, bridgeNode, chainBridges, chainReach } from './chain.ts';
import { Timber } from './timber.ts';
import { nextWindow, unrolled, windowFrom, windowTo } from './windows.ts';
import { DEFAULT_TRAINING } from './types.ts';
import type { AppendageSite, Axis, AxisRole, Decision, DecisionKind, EventRecord, FloralBud, FruitSite, GardenerEvent, Intent, LeadTie, LeafSite, OnCutPiece, Plant, Planting, Run, Scenario, Spacing, Tip, TrainingPlan, YearSummary } from './types.ts';
import { leafSilhouetteAreaM2 } from './view.ts';

/** Metres of stem between stored points. */
const STEP = 0.04;
/** Sideways spacing of stems tied along the same member. */
const LANE_M = 0.022;

const mid = (r: readonly [number, number]) => (r[0] + r[1]) / 2;

/** What tells one decision made at a place from another made at the same place. */
const SALT = { fruit: 101, tendril: 211, leafStalk: 307, rootlets: 401, prickle: 503, sideShoot: 601, sideShootGrowth: 701, sideShootLeaf: 809, sideShootBud: 907, held: 1009, shorten: 1409, sideShootStart: 1511, lean: 1613, whipStart: 1709 } as const;
/**
 * The least a side shoot's place round its stem leans out from the face of the support, as the cosine of its angle
 * from straight out: a bud pressed against the timber grows round to the open side, and one at the flank sets out a
 * little clear of the surface rather than grazing it. Geometry, not a plant number.
 */
const CLEAR_OF_SUPPORT = 0.15;
/** Everything fruit needs before any can set. */
const FRUIT_KEYS = ['fruit.setShare', 'fruit.lengthM', 'fruit.swellDays', 'fruit.ripenDoy', 'fruit.fallDoy'] as const satisfies readonly OptionalParamKey[];
const newSpacing = (): Spacing => ({ sinceM: 0, nextM: null, count: 0 });
/**
 * The same as `SALT`, for what a taxon may or may not do: keep a leaf through winter, flower again where a flower
 * has gone over, grow a side shoot on in a later year.
 */
const SALT_DOES = { winterLeaf: 1103, repeat: 1201, sideShootGrowsOn: 1301, evergreenFall: 1811 } as const;
/**
 * Length of a spur's leaf as a share of a shoot's, where a model gives no spur leaf length of its own
 * (`organs.spurLeafLengthM`). The Wisteria prototype's figure, and not a measurement of any plant.
 */
const SPUR_LEAF_OF_SHOOT_LEAF = 0.9;
/** Everything a place needs before it can flower again, and a side shoot before it can grow on. */
const REPEAT_KEYS = ['flowering.repeatMaxPerSeason', 'flowering.repeatIntervalDays', 'flowering.repeatShare'] as const satisfies readonly OptionalParamKey[];
const GROWS_ON_KEYS = ['sideShoots.extensionMPerYear', 'sideShoots.maxLengthM'] as const satisfies readonly OptionalParamKey[];

export class Simulation {
  readonly scenario: Scenario;
  readonly calendar: Calendar;
  /** The last day simulated; -1 before the first step. */
  day = -1;
  readonly plants = new Map<string, Plant>();
  readonly axes = new Map<string, Axis>();
  readonly leaves: LeafSite[] = [];
  readonly buds: FloralBud[] = [];
  readonly fruits: FruitSite[] = [];
  readonly appendages: AppendageSite[] = [];
  readonly events: EventRecord[] = [];
  readonly decisions: Decision[] = [];
  readonly summaries: YearSummary[] = [];
  /**
   * Joins a gardener has bound between stems, and planned binds not made yet (`joins.ts`). Beside the plants, never
   * inside them: a join changes no lineage. From the state it conducts from (merged wood, provisional) it is a way down
   * to roots for a cut, and the pipes above it go down two ways (`network.ts`).
   */
  readonly joins = new JoinBook();
  /** Each cut whose upper part lived on through a join that conducts, as it happened: what the report says of it. */
  readonly livedOn: LivedOn[] = [];
  /** The light each plant gets on this site, and what its profile makes of it: see `light.ts`. */
  readonly light: LightField;

  /**
   * How often a shoot in the air asked which way the light is, by who answered: the scenario's own `lightFrom`, the
   * light model, or the open sky of the site where neither could say.
   */
  readonly lightAsked = { scenario: 0, lightModel: 0, openSky: 0 };

  /** Axis ids on each edge, in the order they arrived. */
  private readonly occupancy = new Map<string, string[]>();
  private readonly eventsByDay = new Map<number, GardenerEvent[]>();
  private readonly plantingsByDay = new Map<number, Planting[]>();
  private readonly tierOf = new Map<string, MemberTier>();
  private readonly budsByAxis = new Map<string, FloralBud[]>();
  private readonly leavesByAxis = new Map<string, LeafSite[]>();
  private readonly fruitsByAxis = new Map<string, FruitSite[]>();
  private readonly appendagesByAxis = new Map<string, AppendageSite[]>();
  /** Fruit still on each plant, waiting for its day to fall. */
  private readonly hanging = new Map<string, FruitSite[]>();
  /** Leaves kept through a winter, or evergreen leaves at the end of their lives, by the day on which each is to be shed. */
  private readonly leafShedByDay = new Map<number, LeafSite[]>();
  private readonly topZ: number;
  private readonly routeTotalM: number;
  /** Route length from every node to the top of the support, for each way of holding on: see `wayToTop`. */
  private readonly waysToTop = new Map<string, Map<string, number>>();
  /** For each lead of a plant whose stems are led from the stool (`leadWay`), keyed plant|lead. */
  private readonly leadWays = new Map<string, { edge: SupportEdge; at: Vec3; reverse: boolean; way: Map<string, number> }>();
  /** The bridges of each chain a stem is trained along, by plant and chain (`chain.ts`). */
  private readonly bridgesKept = new Map<string, Bridge[]>();
  private serial = 0;
  /** The timber and cables as a shoot in the air meets them; made when the first such shoot grows. */
  private around: Surroundings | null = null;
  /** The timber and cables as solids a stem's contact line keeps outside of; made when first asked for. */
  private solids: Timber | null = null;
  private openSky: LightFrom | null = null;
  /** Shoots that have taken hold of a support and not yet laid a coil's length along it. */
  private readonly newHolds = new Set<string>();
  /**
   * Shoots that took hold of a support from the air, and the stretches of route they hold, in the order they came.
   * Kept apart from `occupancy`, which is the framework's: see `stemsOn`.
   */
  private readonly tookHold = new Set<string>();
  private readonly holds = new Map<string, string[]>();
  private yearStats = new Map<string, { initiated: number; opened: number; lost: number; fruits: number }>();
  /** Axes whose upper part a cut left alive through a join, and which became axes of their own (`Axis.cutFrom`). */
  private readonly cutFree: string[] = [];
  /** How many cuts and removals of stem the run has made: an event that makes one may leave stems with no way down. */
  private removals = 0;
  /**
   * The cross-section the pipes are shared by, below a place where the wood goes down more than one way, as it stood
   * at the last year's end (r, mm, by `axis:point`): so that bringing thickness up to another day, as the render data
   * does, can be repeated and give the same stems.
   */
  private readonly splitBasis = new Map<string, number>();

  constructor(scenario: Scenario) {
    this.scenario = scenario;
    this.calendar = new Calendar(scenario.start);
    for (const p of scenario.plantings) this.push(this.plantingsByDay, this.calendar.dayOf(p.date), p);
    for (const e of scenario.events) this.push(this.eventsByDay, this.calendar.dayOf(e.date), e);
    for (const m of scenario.bower.members) this.tierOf.set(m.id, m.tier);
    let top = 0;
    for (const n of scenario.bower.graph.nodes.values()) top = Math.max(top, n.position.z);
    this.topZ = top;
    this.routeTotalM = scenario.bower.graph.totalLength;
    this.light = new LightField(this);
  }

  private push<T>(map: Map<number, T[]>, day: number, item: T): void {
    if (day < 0) throw new Error(`"${this.calendar.dateOf(day).iso}" is before the scenario starts on ${this.scenario.start}`);
    const list = map.get(day);
    if (list) list.push(item);
    else map.set(day, [item]);
  }

  // =========================================================================
  // Clock
  // =========================================================================
  step(): void {
    const day = ++this.day;
    const date = this.calendar.dateOf(day);
    for (const p of this.plantingsByDay.get(day) ?? []) this.plant(p, date);
    for (const e of this.eventsByDay.get(day) ?? []) this.applyEvent(e, date);
    // leaves that were kept through the winter and whose day to be shed has come; a cut or a death may have taken them already
    for (const leaf of this.leafShedByDay.get(day) ?? []) if (leaf.removedDay === null) leaf.removedDay = day;
    for (const plant of this.plants.values()) if (plant.status === 'alive') this.dayForPlant(plant, date);
    if (date.month === 12 && date.dayOfMonth === 31) this.closeYear(date);
  }

  /** Run to the end of the given ISO date. */
  runUntil(iso: string): this {
    const last = this.calendar.dayOf(iso);
    while (this.day < last) this.step();
    return this;
  }

  get date(): CalendarDate {
    return this.calendar.dateOf(Math.max(0, this.day));
  }

  private taxon(plant: Plant) {
    const t = this.scenario.taxa.get(plant.taxonId);
    if (!t) throw new Error(`the scenario has no taxon "${plant.taxonId}"`);
    return t;
  }

  private note(kind: DecisionKind, plant: Plant, axis: Axis | null, text: string): void {
    this.decisions.push({ day: this.day, plantId: plant.id, axisId: axis?.id ?? null, kind, text });
  }

  // =========================================================================
  // Planting
  // =========================================================================
  private plant(p: Planting, date: CalendarDate): void {
    if (this.plants.has(p.plantId)) throw new Error(`plant "${p.plantId}" is planted twice`);
    const station = this.scenario.bower.rootStations.find((s) => s.id === p.stationId);
    if (!station) throw new Error(`plant "${p.plantId}": unknown root station "${p.stationId}"`);
    const plant: Plant = {
      id: p.plantId,
      taxonId: p.taxonId,
      stationId: p.stationId,
      plantedDay: this.day,
      plantedYear: date.year,
      firstPlantedYear: date.year,
      status: 'alive',
      rng: {
        arch: new Rng(this.scenario.seed * 7919 + this.plants.size * 104729 + 13),
        organ: new Rng(this.scenario.seed * 7919 + this.plants.size * 104729 + 1013),
        flower: new Rng(this.scenario.seed * 7919 + this.plants.size * 104729 + 2013),
      },
      placeSeed: this.scenario.seed * 7919 + this.plants.size * 104729 + 3013,
      axisIds: [],
      leafNodes: [],
      pendingLaterals: [],
      pendingWhips: [],
      pendingRegrowth: [],
      training: { tieToTimber: p.tieToTimber ?? false, by: p.tieToTimber ? 'planting' : null, extent: p.train?.extent ?? DEFAULT_TRAINING.extent, stemsLedUp: p.train?.stemsLedUp ?? DEFAULT_TRAINING.stemsLedUp, ...(p.train?.along ? { along: p.train.along } : {}), ...(p.train?.offFaceM ? { offFaceM: p.train.offFaceM } : {}), ...(p.train?.faceToward ? { faceToward: p.train.faceToward } : {}), ...(p.train?.leads ? { leads: p.train.leads } : {}) },
      summerPrunedYear: null,
      seasonStarted: null,
      budding: null,
    };
    this.plants.set(plant.id, plant);
    this.yearStats.set(plant.id, { initiated: 0, opened: 0, lost: 0, fruits: 0 });
    const { profile, model } = this.taxon(plant);
    this.events.push(this.record({ id: `plant:${plant.id}`, date: date.iso, type: 'plant', plantId: plant.id }, date, `planted ${profile.names.label} at ${station.id}`, true));
    // a shrub stays in its bed; a tree is led and tied along the structure from here on, as a rose is (`holdOf`)
    if (this.holdOf(plant) === null) {
      this.note('stopped', plant, null, `${profile.names.label} is a shrub: it stays in its bed and is not routed on to the structure`);
      return;
    }
    if (profile.attachment.mechanism === 'stem_twining' && (profile.attachment.handedness?.value ?? null) === null) {
      this.note('assumed', plant, null, `which way ${profile.names.label} twines is not known: it is drawn right-handed so that it can be drawn at all, and that direction is not a finding`);
    }
    this.noteMissingParts(plant);
    this.noteGenericShoot(plant);
    this.noteGenericSideShoot(plant);
    this.noteGenericLeaf(plant);
    // stems led from the stool to several lines go in each as its own piece of stock (`setOutLeads`)
    if (plant.training.leads) {
      this.setOutLeads(plant, p.stockLengthM ?? param(model, 'architecture.nurseryCaneM'), p.stockDiameterMm);
      return;
    }
    // the plant arrives as a cane already some way up: the stock the planting names, or the cane its model assumes;
    // stock of a given girth goes in with it (`stockRadiusMm`)
    const cane = this.newTrunkStem(plant, 0);
    if (cane) {
      const lengthM = p.stockLengthM ?? param(model, 'architecture.nurseryCaneM');
      if (p.stockDiameterMm) {
        cane.stock = { radiusMm: p.stockDiameterMm / 2, lengthM, fromM: 0 };
        // the foot laid before the stock was known goes in with it too
        cane.radiusMm[0] = Math.max(cane.radiusMm[0]!, this.stockRadiusMm(plant, cane, 0));
      }
      this.advance(plant, cane, lengthM);
    }
  }

  /**
   * Say once, on planting day, which parts of this plant the run leaves out
   * because its growth model gives no numbers for them. Fruit is said of every
   * plant; an appendage only of a plant whose way of climbing has it.
   */
  private noteMissingParts(plant: Plant): void {
    const { profile, model } = this.taxon(plant);
    const missing = (keys: readonly OptionalParamKey[]) => keys.filter((k) => known(model, k) === null);
    const say = (part: string, keys: readonly OptionalParamKey[]) => {
      const gaps = missing(keys);
      if (gaps.length) this.note('part_not_modelled', plant, null, `no ${part} modelled for ${profile.names.label}: its growth model leaves ${gaps.join(', ')} unknown`);
    };
    // a model that says outright that nothing sets has said enough
    if (known(model, 'fruit.setShare') !== 0) say('fruit is', FRUIT_KEYS);
    // the parts a plant climbs with belong to its own way of climbing: a tree led and tied has none, and none is missed
    const mechanism = profile.attachment.mechanism;
    if (mechanism === 'tendril') say('tendrils are', ['appendages.tendrilNodePattern', 'appendages.tendrilLengthM']);
    if (mechanism === 'petiole_twining') say('coiled leaf stalks are', ['appendages.leafStalkCoilShare', 'appendages.leafStalkLengthM']);
    if (mechanism === 'aerial_root') say('clinging rootlets are', ['appendages.aerialRootPatchSpacingM', 'appendages.aerialRootLengthM']);
    if (mechanism === 'scramble_and_tie') say('prickles are', ['appendages.prickleSpacingM', 'appendages.prickleLengthM']);
    // what a plant may or may not do is said only of a model that has begun to give its numbers and not finished:
    // most climbers do neither, and a line for each would say nothing
    const begun = (keys: readonly OptionalParamKey[]) => keys.some((k) => known(model, k) !== null);
    if (begun(REPEAT_KEYS) && known(model, 'flowering.repeatMaxPerSeason') !== 0 && known(model, 'flowering.repeatShare') !== 0) say('flowering again in the same season is', REPEAT_KEYS);
    if (begun(GROWS_ON_KEYS) && (known(model, 'sideShoots.extensionMPerYear')?.[1] ?? 1) > 0) say('growing on of flowering side shoots is', GROWS_ON_KEYS);
    // a profile that says semi-evergreen has said the plant keeps some of its leaves: how many is the model's to give
    if (profile.leafHabit.value === 'semi_evergreen' && known(model, 'organs.winterLeafShare') === null) {
      this.note('part_not_modelled', plant, null, `no leaf is kept through winter by ${profile.names.label}, which its profile calls semi-evergreen: its growth model leaves organs.winterLeafShare unknown, so it is drawn bare in winter, as a deciduous plant`);
    }
  }

  /**
   * What this plant holds the structure by, for every decision that turns on it (`routeHold` in attachment.ts): a
   * climber's own mechanism, or `led_and_tied` for a tree. Everything the engine does for a plant that a gardener ties
   * in on every stretch (a scrambling rose), it does for a tree, and a tree never takes hold by itself
   * (docs/LIVING_STRUCTURE_JOINS.md, "What has to come first"). Null for a shrub, which stays in its bed. Every plant in
   * a scenario has a growth model.
   */
  private holdOf(plant: Plant): RouteHold | null {
    const { profile } = this.taxon(plant);
    return routeHold(profile.lifeForm, profile.attachment.mechanism, true);
  }

  /** A random stream that belongs to one decision at one place on this plant, and to nothing else. */
  private at(plant: Plant, p: Vec3, salt: number): Rng {
    return placeRng(plant.placeSeed, p.x, p.y, p.z, salt);
  }

  private newTrunkStem(plant: Plant, index: number): Axis | null {
    const station = this.scenario.bower.rootStations.find((s) => s.id === plant.stationId)!;
    const entry = station.entryNodeIds[0];
    if (!entry) return null;
    const { model } = this.taxon(plant);
    const node = this.scenario.bower.graph.nodes.get(entry)!;
    const axis = this.newAxis(plant, 'leader', 0, null, this.stemLimit(plant, model), param(model, 'extension.leaderMPerSeason'));
    // the first stem makes for the crown; the others run level and form the lowest tier, unless the gardener leads every one up
    axis.intent = index === 0 || plant.training.stemsLedUp === 'all' ? 'riser' : 'tier';
    axis.tip = { state: 'at_node', nodeId: entry, came: null };
    const start = this.footOf(node.position, station.position);
    this.appendPoint(plant, axis, start.p, start.away);
    return axis;
  }

  /**
   * Set out the stems of a plant led from its stool (`TrainingPlan.leads`): every stem of every lead on the day it goes
   * in, each its own piece of stock `lengthM` long, of `diameterMm` at its foot where the design gives one. They are
   * separate main stems of the one plant, rooted in the one bed, as the trunk stems of any plant with more than one
   * are; the pipe model thickens each from its own load, and the plant's roots and its account are theirs together.
   */
  private setOutLeads(plant: Plant, lengthM: number, diameterMm?: number): void {
    plant.training.leads!.forEach((lead, i) => {
      for (let k = 0; k < lead.stems; k++) {
        const stem = this.newLeadStem(plant, i, k);
        if (diameterMm) {
          stem.stock = { radiusMm: diameterMm / 2, lengthM, fromM: 0 };
          stem.radiusMm[0] = Math.max(stem.radiusMm[0]!, this.stockRadiusMm(plant, stem, 0));
        }
        this.advance(plant, stem, lengthM);
      }
    });
  }

  /** The `k`th stem of lead `i` of a plant led from its stool: it stands in the bed, and its free stretch lies ahead of it. */
  private newLeadStem(plant: Plant, i: number, k: number): Axis {
    const station = this.scenario.bower.rootStations.find((s) => s.id === plant.stationId)!;
    const { model } = this.taxon(plant);
    const axis = this.newAxis(plant, 'leader', 0, null, this.stemLimit(plant, model), param(model, 'extension.leaderMPerSeason'));
    // every stem the plan leads goes to its line and up it: the plan has said where each one goes
    axis.intent = 'riser';
    axis.led = { lead: i, stem: k, freeM: 0, tieAt: station.position, tiedDay: null };
    this.appendPoint(plant, axis, station.position, ZERO);
    axis.tip = this.leadLeg(plant, axis, station.position);
    axis.led.freeM = distance(station.position, axis.led.tieAt);
    return axis;
  }

  /**
   * For a lead of a plant led from its stool (`TrainingPlan.leads`): the stretch of route on the lead's first member
   * or cable where its stems are tied, the place on that member's centre line (`fromM` along it), which way along the
   * stretch they are led from there, and how much route lies between each node of the lead's chain and its far end.
   * The far end is the node of the chain farthest from that place by the chain alone, as `wayAlong` has it from a bed.
   */
  private leadWay(plant: Plant, i: number): { edge: SupportEdge; at: Vec3; reverse: boolean; way: Map<string, number> } {
    const key = `${plant.id}|${i}`;
    const kept = this.leadWays.get(key);
    if (kept) return kept;
    const lead = plant.training.leads![i]!;
    const { bower } = this.scenario;
    const { graph } = bower;
    const { model } = this.taxon(plant);
    const mechanism = this.holdOf(plant)!;
    const limit = model.params['attachment.maxGraspDiameterMm'];
    const allow = (edge: SupportEdge) => lead.along.includes(edge.host.id) && assessAttachment(mechanism, edge, limit).outcome !== 'impossible';
    const host = lead.along[0]!;
    // `plantingOn` has checked that the member is there and the place is on it
    const at = (bower.members.find((m) => m.id === host)?.curve ?? bower.supports.find((s) => s.id === host)!.curve).pointAt(lead.fromM);
    let edge: SupportEdge | null = null;
    let s = 0;
    let best = Infinity;
    for (const e of graph.edges.values()) {
      if (e.host.id !== host) continue;
      const n = nearestAlong(e.axis.points, e.axis.cumulative, at);
      if (n.m < best - 1e-9) {
        best = n.m;
        edge = e;
        s = n.s;
      }
    }
    if (!edge) throw new Error(`plant "${plant.id}": ${host} carries no route to tie its lead ${i + 1} to`);
    const on = edge;
    const t = on.axis.length > 0 ? s / on.axis.length : 0;
    const bridges = this.bridgesOf(plant, lead.along);
    const fromR = chainReach(bower, allow, bridges, new Map([[on.from, 0]]));
    const toR = chainReach(bower, allow, bridges, new Map([[on.to, 0]]));
    const viaFrom = (n: string) => (fromR.get(n) ?? Infinity) + t * on.curve.length;
    const viaTo = (n: string) => (toR.get(n) ?? Infinity) + (1 - t) * on.curve.length;
    const reached = [...new Set([...fromR.keys(), ...toR.keys()])].filter((n) => graph.nodes.has(n));
    // the far end is on the last member of the lead's chain (`wayAlong`)
    const onLast = this.nodesOn(lead.along.at(-1)!);
    const nodes = reached.some((n) => onLast.has(n)) ? reached.filter((n) => onLast.has(n)) : reached;
    const far = Math.max(...nodes.map((n) => Math.min(viaFrom(n), viaTo(n))));
    const ends = nodes.filter((n) => Math.min(viaFrom(n), viaTo(n)) > far - 1e-6);
    // towards the far end: led towards the stretch's `from` end is led against its direction
    const reverse = viaFrom(ends[0]!) < viaTo(ends[0]!) - 1e-9;
    const way = chainReach(bower, allow, bridges, new Map(ends.map((n) => [n, 0])));
    const out = { edge: on, at, reverse, way };
    this.leadWays.set(key, out);
    return out;
  }

  /**
   * The free stretch of a stem led from its stool, from where it stands (`from`: the bed, or the cut end of one cut in
   * its free stretch) straight to the place on its lead's first member where it is tied, and how it is tied on there:
   * the face, lane and hold `chooseNext` would give a main stem led along that member, arriving from the bed. A stem
   * that cannot be tied there (nobody ties it in, the member is full, an exclusion) still grows its free stretch, and
   * stops at the end of it.
   */
  private leadLeg(plant: Plant, axis: Axis, from: Vec3): Tip {
    const { edge, at, reverse } = this.leadWay(plant, axis.led!.lead);
    const { onto, why, tieAt } = this.tieOn(plant, axis, edge, at, reverse, from);
    axis.led!.tieAt = tieAt;
    return { state: 'led', path: freePath([from, tieAt]), d: 0, emitted: 0, onto, why };
  }

  /**
   * How a stem coming free through the air from `from` is tied on at the place `at` on a stretch of route, to be led
   * along it (`reverse`: against its direction): the face, lane and hold `chooseNext` would give a main stem led along
   * that member, or, with `onto` null, why it cannot be (nobody ties it in, the member is full, an exclusion).
   */
  private tieOn(plant: Plant, axis: Axis, edge: SupportEdge, at: Vec3, reverse: boolean, from: Vec3): { onto: LeadTie | null; why: string; tieAt: Vec3 } {
    const { profile, model } = this.taxon(plant);
    const by = this.holdOf(plant)!;
    const verdict = assessAttachment(by, edge, model.params['attachment.maxGraspDiameterMm']);
    const subLattice = edge.host.type === 'member' && this.tierOf.get(edge.host.id) === 'sub_lattice';
    let mode: 'twine' | 'along' = 'along';
    let tied = false;
    let why = '';
    if (verdict.outcome === 'self') {
      tied = by === 'stem_twining' && plant.training.tieToTimber && subLattice;
      mode = tied || by !== 'stem_twining' ? 'along' : 'twine';
    } else if ((verdict.outcome === 'needs_tie' || verdict.outcome === 'unverified') && plant.training.tieToTimber) {
      tied = true;
    } else {
      why = verdict.outcome === 'impossible' ? 'a declared exclusion' : verdict.outcome === 'unverified' ? 'it cannot be shown to grasp it, and nobody ties it in' : `${verdict.reason.split(';')[0]}, and nobody ties it in`;
    }
    // stems of this plant still on their free stretch to the same member have their lanes kept for them
    const coming = plant.axisIds.filter((id) => {
      const a = this.axes.get(id)!;
      return a !== axis && a.removedDay === null && a.tip.state === 'led' && a.tip.onto?.edgeId === edge.id;
    }).length;
    const n = this.stemsOn(edge.id, axis) + coming;
    if (!why && n >= this.capacity(edge, model)) why = `${edge.host.id} is already full of stems`;
    const lane = this.laneOn(edge, axis, model, n);
    // on the side the plan gives, or else the face with room, and where faces tie the one that looks towards the bed
    const towardBed = normalize(v3(from.x - at.x, from.y - at.y, 0));
    const side = mode === 'along' ? this.sideOf(plant, axis, edge) : null;
    const face = side ? faceToward(edge, side, reverse) : mode === 'twine' && length(towardBed) > 0.5 ? faceToward(edge, towardBed, reverse) : chooseFace(edge, this.timber.wood, towardBed);
    const laid =
      mode === 'twine'
        ? twinePath(edge, { reverse, handedness: profile.attachment.handedness?.value ?? 'right_handed', minPitchM: param(model, 'attachment.minPitchM'), pitchPerCircumference: param(model, 'attachment.pitchPerCircumference'), bulge: lane * 0.9, face })
        : liePath(edge, { reverse, face, sideOffsetM: lane === 0 ? 0 : lane % 2 ? LANE_M * Math.ceil(lane / 2) : -LANE_M * Math.ceil(lane / 2), offFaceM: this.offFaceOf(plant, axis, edge) });
    const path = this.timber.wrap(laid);
    const d0 = nearestAlong(path.points, path.cumulative, at).s;
    const tieAt = pathAt(path, d0).p;
    const fromNode = reverse ? edge.to : edge.from;
    const toNode = reverse ? edge.from : edge.to;
    return { onto: why ? null : { edgeId: edge.id, fromNode, toNode, path, d0, mode, tied }, why, tieAt };
  }

  /**
   * A stem led from its stool comes to the end of its free stretch: it is tied on to its line there and led along it
   * from that place, as `chooseNext` puts a stem on a stretch of route, or it stops where it cannot be.
   */
  private tieLead(plant: Plant, axis: Axis, tip: Extract<Tip, { state: 'led' }>): void {
    const end = pathAt(tip.path, pathLength(tip.path));
    const lead = plant.training.leads![axis.led!.lead]!;
    const o = tip.onto;
    this.appendPoint(plant, axis, end.p, o ? pathAt(o.path, o.d0).away : ZERO);
    const place = `${lead.fromM.toFixed(2)} m along ${lead.along[0]}`;
    const free = `${axis.led!.freeM.toFixed(2)} m of stem free from the bed`;
    if (!o) {
      axis.tip = { state: 'stopped', reason: `not tied at ${place}: ${tip.why}` };
      this.note('no_route', plant, axis, `stem ${axis.led!.stem + 1} of lead ${axis.led!.lead + 1} came to ${place} with ${free}, and was not tied on there: ${tip.why}`);
      return;
    }
    this.takeOn(plant, axis, o);
    axis.led!.tiedDay = this.day;
    // arrived already, where the place it is tied is on the last stretch of its chain
    if (axis.intent === 'riser' && this.leadWay(plant, axis.led!.lead).way.get(o.toNode) === 0) axis.intent = 'tier';
    const how = o.tied ? 'tied on by the gardener' : o.mode === 'twine' ? 'twining it unaided' : 'holding it unaided';
    this.note(o.tied ? 'tied' : 'route_chosen', plant, axis, `stem ${axis.led!.stem + 1} of lead ${axis.led!.lead + 1}: ${free} to ${place}, ${how} there on ${o.edgeId}, and led along ${lead.along.join(', ')}`);
  }

  /** Put a stem that has come free through the air on to the stretch of route it is tied on at (`tieOn`). */
  private takeOn(plant: Plant, axis: Axis, o: LeadTie): void {
    axis.runs.push({ edgeId: o.edgeId, fromNode: o.fromNode, toNode: o.toNode, mode: o.mode, status: o.tied ? 'trained_by_human' : 'grasped', by: o.tied ? (plant.training.by ?? 'gardener') : 'plant', day: this.day, firstPoint: axis.contact.length - 1, lastPoint: axis.contact.length - 1 });
    axis.used.add(o.edgeId);
    this.enter(o.edgeId, axis);
    axis.tip = { state: 'on_route', edgeId: o.edgeId, toNode: o.toNode, path: o.path, d: o.d0, emitted: o.d0, run: axis.runs.length - 1 };
  }

  /**
   * A stem led along a chain comes to a gap in it (`chain.ts`, a bridge): from the place on one member nearest the next,
   * it is led straight across to the next, and tied on there to be led on along the chain (`tieAcross`).
   */
  private acrossLeg(plant: Plant, axis: Axis, exit: { from: BridgeEnd; to: BridgeEnd; gapM: number }, from: Vec3): Tip {
    const edge = this.scenario.bower.graph.edges.get(exit.to.edgeId)!;
    const way = this.wayToTop(plant, axis);
    const len = edge.curve.length;
    // towards the far end of the chain, by the end of the stretch or a bridge that leaves it, on either side of where it
    // is tied: led towards the stretch's `from` end is led against its direction. A way that runs back past the place
    // is never shorter than the way straight on, and is equal only where the place is at the stretch's very end: there
    // the stem is led on along the stretch, not back off it
    const t0 = exit.to.t;
    let ahead = (1 - t0) * len + (way.get(edge.to) ?? Infinity);
    let behind = t0 * len + (way.get(edge.from) ?? Infinity);
    this.bridgesOf(plant, this.alongOf(plant, axis)!).forEach((br, k) => {
      for (const [x, xe] of [[br.a, 'a'], [br.b, 'b']] as const) {
        const v = x.edgeId === edge.id ? way.get(bridgeNode(k, xe)) : undefined;
        if (v === undefined) continue;
        if (x.t > t0 + 1e-9) ahead = Math.min(ahead, (x.t - t0) * len + v);
        else if (x.t < t0 - 1e-9) behind = Math.min(behind, (t0 - x.t) * len + v);
      }
    });
    const reverse = behind < ahead - 1e-6;
    const { onto, why, tieAt } = this.tieOn(plant, axis, edge, exit.to.p, reverse, from);
    return { state: 'led', path: freePath([from, tieAt]), d: 0, emitted: 0, onto, why, across: { from: exit.from.host, to: exit.to.host, gapM: exit.gapM } };
  }

  /** A stem led across a gap in its chain comes to the other side: tied on there and led on, or stopped. */
  private tieAcross(plant: Plant, axis: Axis, tip: Extract<Tip, { state: 'led' }>): void {
    const end = pathAt(tip.path, pathLength(tip.path));
    const o = tip.onto;
    const x = tip.across!;
    this.appendPoint(plant, axis, end.p, o ? pathAt(o.path, o.d0).away : ZERO);
    const gap = `the ${x.gapM.toFixed(2)} m from ${x.from} to ${x.to}`;
    if (!o) {
      axis.tip = { state: 'stopped', reason: `not tied on across ${gap}: ${tip.why}` };
      this.note('no_route', plant, axis, `led across ${gap}, and not tied on there: ${tip.why}`);
      return;
    }
    this.takeOn(plant, axis, o);
    if (axis.intent === 'riser' && this.wayToTop(plant, axis).get(o.toNode) === 0) axis.intent = 'tier';
    const how = o.tied ? 'tied on by the gardener' : o.mode === 'twine' ? 'twining it unaided' : 'holding it unaided';
    this.note(o.tied ? 'tied' : 'route_chosen', plant, axis, `led across ${gap}, ${how} there on ${o.edgeId}, and on along ${this.alongOf(plant, axis)!.join(', ')}`);
  }

  /**
   * The bridge a stem led along a chain takes off the stretch it is on, where one leaves it ahead and the shortest way
   * from there to the chain's far end is across it; null where there is none.
   */
  private bridgeAhead(plant: Plant, axis: Axis, tip: Extract<Tip, { state: 'on_route' }>): { d: number; from: BridgeEnd; to: BridgeEnd; gapM: number } | null {
    if (!this.ledUp(plant, axis)) return null;
    const along = this.alongOf(plant, axis);
    if (!along || along.length < 2) return null;
    const bridges = this.bridgesOf(plant, along);
    if (!bridges.length) return null;
    const way = this.wayToTop(plant, axis);
    const edge = this.scenario.bower.graph.edges.get(tip.edgeId)!;
    let best: { d: number; from: BridgeEnd; to: BridgeEnd; gapM: number } | null = null;
    bridges.forEach((br, k) => {
      for (const [x, y, xe, ye] of [[br.a, br.b, 'a', 'b'], [br.b, br.a, 'b', 'a']] as const) {
        if (x.edgeId !== edge.id) continue;
        // taken where the shortest way on from that place is across it: not back across the bridge it came by
        const across = way.get(bridgeNode(k, ye));
        const here = way.get(bridgeNode(k, xe));
        if (across === undefined || here === undefined || across + br.gapM > here + 1e-6) continue;
        const d = nearestAlong(tip.path.points, tip.path.cumulative, x.p).s;
        if (d < tip.d - 1e-6) continue;
        if (!best || d < best.d) best = { d: Math.max(d, tip.d), from: x, to: y, gapM: br.gapM };
      }
    });
    return best;
  }

  /** The nodes of the support graph on the member or cable `host`. */
  private nodesOn(host: string): Set<string> {
    return new Set([...this.scenario.bower.graph.edges.values()].filter((e) => e.host.id === host).flatMap((e) => [e.from, e.to]));
  }

  /** The bridges of a chain this plant's stems are trained along (`chain.ts`), kept once worked out. */
  private bridgesOf(plant: Plant, along: readonly string[]): Bridge[] {
    const mechanism = this.holdOf(plant)!;
    const key = `${mechanism}|${along.join(',')}`;
    let kept = this.bridgesKept.get(key);
    if (!kept) {
      const limit = this.taxon(plant).model.params['attachment.maxGraspDiameterMm'];
      kept = chainBridges(this.scenario.bower, along, (edge) => assessAttachment(mechanism, edge, limit).outcome !== 'impossible');
      this.bridgesKept.set(key, kept);
    }
    return kept;
  }

  /**
   * Where a stem from a root station first meets the structure at its entry joint. A joint can sit inside the wood (on
   * the centre line of the stoutest member that meets there), or on the end of a member that stands on the ground,
   * where a stem would run underneath it: the stem meets the member on its side, the side its root station is on, a
   * centimetre up from the joint to find that side and then at the joint's own level where that is out of the wood.
   */
  private footOf(at: Vec3, station: Vec3): { p: Vec3; away: Vec3 } {
    if (this.timber.distance(at) > 1e-3) return { p: at, away: UP };
    const level = { x: station.x - at.x, y: station.y - at.y, z: 0 };
    const up = addScaled(at, UP, 0.01);
    const side = this.timber.depth(up) > 0 ? this.timber.outside(up, length(level) > 1e-6 ? level : undefined) : { p: up, away: this.timber.normal(up, true) };
    const down = { x: side.p.x, y: side.p.y, z: at.z };
    return this.timber.depth(down) > 0 ? side : { p: down, away: side.away };
  }

  /**
   * The length at which a main stem of this plant stops: drawn from the length published for a stem of its taxon
   * where there is one (`architecture.maxStemLengthM`), and otherwise none. Nothing else ends a main stem but the
   * support running out and the gardener's plan (`heldAt`).
   *
   * A number is drawn from the plant's stream either way, as it was when every main stem had a planned length, so
   * that giving a taxon a published length, or taking an assumed one away, moves nothing else the plant decides: a
   * run differs from one made with a cap only from the day a stem passes the length it would have stopped at.
   */
  private stemLimit(plant: Plant, model: GrowthModel): number {
    const published = known(model, 'architecture.maxStemLengthM');
    const draw = plant.rng.arch.next();
    return published ? published[0] + (published[1] - published[0]) * draw : Infinity;
  }

  /**
   * The height in the world above which nothing of this plant's framework is led, where its training plan holds it
   * below one; null where the plan takes it to the top of the support.
   */
  private heldAt(plant: Plant): number | null {
    const extent = plant.training.extent;
    if (extent.to !== 'height') return null;
    return this.scenario.bower.rootStations.find((s) => s.id === plant.stationId)!.position.z + extent.heightM;
  }

  /** Why a stem that has come to the length it stops at went no further; of a main stem it is also said in the decisions. */
  private lengthReached(plant: Plant, axis: Axis): string {
    if (axis.role !== 'leader') return 'reached its planned length';
    const { profile, model } = this.taxon(plant);
    const p = model.params['architecture.maxStemLengthM'];
    const given = p.value ? `stems of this plant are given as ${p.value[0] === p.value[1] ? p.value[0] : `${p.value[0]} to ${p.value[1]}`} m long${p.source ? ` (${p.source})` : ''}` : 'that is the length it was to make';
    this.note('stopped', plant, axis, `a main stem of ${profile.names.label} stopped ${this.lengthOf(axis).toFixed(1)} m long: ${given}. Whether there was support ahead of it did not decide this`);
    return 'reached the length given for a stem of its kind';
  }

  /**
   * `leaves` gives the new axis its first leaf spacing and side outright; left
   * out, they are drawn from the plant's organ stream as they always were.
   */
  private newAxis(plant: Plant, role: AxisRole, order: number, parent: Axis['parent'], targetLengthM: number, ratePerSeasonM: number, leaves?: { nextLeafM: number; leafSide: 1 | -1 }): Axis {
    const axis: Axis = {
      id: `${plant.id}/${role}${this.serial++}`,
      plantId: plant.id,
      role,
      order,
      parent,
      children: [],
      bornDay: this.day,
      bornYear: this.calendar.dateOf(this.day).year,
      contact: [],
      away: [],
      bornDayAt: [],
      removedDayAt: [],
      lengthAt: [],
      radiusMm: [],
      alive: 0,
      removedDay: null,
      targetLengthM,
      ratePerSeasonM,
      intent: 'free',
      tip: { state: 'stopped', reason: 'not started' },
      runs: [],
      used: new Set(),
      avoid: new Set(),
      nodesPassed: [],
      sinceLeafM: 0,
      nextLeafM: leaves ? leaves.nextLeafM : plant.rng.organ.range(0.03, 0.1),
      leafSide: leaves ? leaves.leafSide : plant.rng.organ.sign(),
      summerPrunedYear: null,
      leafNodeCount: 0,
      prickles: newSpacing(),
      rootlets: newSpacing(),
      lastYear: null,
      owedM: 0,
    };
    this.axes.set(axis.id, axis);
    plant.axisIds.push(axis.id);
    if (parent) this.axes.get(parent.axisId)!.children.push(axis.id);
    return axis;
  }

  // =========================================================================
  // One day in the life of a plant
  // =========================================================================
  private dayForPlant(plant: Plant, date: CalendarDate): void {
    const { profile, model } = this.taxon(plant);
    const doy = date.dayOfYear;
    // an annual outdoors: the cold kills it, and nothing comes back from the root
    if (profile.ukCultivation === 'annual_replant' && doy === param(model, 'phenology.leafFallDoy')[1]) {
      this.die(plant, `cold:${date.year}`, 'was killed by the cold: outdoors in the UK it lives one summer, and nothing grows here until it is replanted');
      return;
    }
    const burst = param(model, 'phenology.budburstDoy');
    const end = param(model, 'phenology.growthEndDoy');

    if (plant.seasonStarted !== date.year && doy >= burst && doy < end) this.startSeason(plant, date);
    if (doy === param(model, 'phenology.floralInitiationDoy')[1]) this.initiateFloralBuds(plant, date);
    if (doy === param(model, 'phenology.leafFallDoy')[1]) for (const b of this.liveBuds(plant)) if (b.stage === 'initiated') b.stage = 'dormant';
    this.flowerDay(plant, date);
    this.fruitDay(plant);

    // whips whose day has come
    if (plant.pendingWhips.length) {
      const due = plant.pendingWhips.filter((w) => w.startDay <= this.day);
      if (due.length) {
        plant.pendingWhips = plant.pendingWhips.filter((w) => w.startDay > this.day);
        for (const w of due) this.startWhip(plant, w.hostId, w.pointIndex, w.planM);
      }
    }

    // extension: the season's growth is spread over it as a hump, slow at each end
    const share = smoothstep(burst, end, doy + 1) - smoothstep(burst, end, doy);
    if (share <= 0) return;
    const est = date.year - plant.plantedYear < param(model, 'extension.establishmentFactorByYear').length ? listAt(model, 'extension.establishmentFactorByYear', date.year - plant.plantedYear) : 1;
    // light: 1 where the plant has as much as its profile asks for, less where it is shaded below that
    const lit = this.light.growthFactor(plant, date);
    for (const id of [...plant.axisIds]) {
      const axis = this.axes.get(id)!;
      if (axis.removedDay !== null || axis.tip.state === 'stopped') continue;
      // a side shoot's bud breaks on its own day
      if (axis.breaksDay !== undefined && this.day < axis.breaksDay) continue;
      // a whip grows at its own pace: it is the plant's vigour looking for somewhere to go.
      // So does a flowering side shoot, which only an established stem throws.
      let delta = axis.ratePerSeasonM * share * (axis.role === 'whip' || axis.role === 'side_shoot' ? 1 : est) * lit;
      if (axis.role === 'side_shoot') {
        // it lengthens by millimetres a day: lay the stem down a step at a time, not a point a day
        axis.owedM += delta;
        // (less a nanometre: a shoot that has all but a rounding error of its length owed lays it today, not tomorrow)
        if (axis.owedM < STEP && axis.owedM < axis.targetLengthM - this.lengthOf(axis) - 1e-9) continue;
        delta = axis.owedM;
        axis.owedM = 0;
      }
      this.advance(plant, axis, delta);
    }
  }

  /** The whole plant dies: every stem goes, with its leaves, buds, flowers and holds. */
  private die(plant: Plant, causeId: string, why: string): void {
    const fx: EventRecord['effects'] = { axesCut: 0, axesRemoved: 0, stemRemovedM: 0, floralBudsRemoved: 0, leafSitesRemoved: 0 };
    const stats = this.yearStats.get(plant.id)!;
    const lostToPruning = stats.lost;
    for (const id of [...plant.axisIds]) {
      const a = this.axes.get(id)!;
      if (a.parent === null) this.removeAxis(a, causeId, fx);
    }
    // what dies with the plant was not pruned off
    stats.lost = lostToPruning;
    for (const b of this.buds) if (b.plantId === plant.id && b.endedBy === causeId) b.end = 'aborted';
    plant.status = 'dead';
    plant.budding = null;
    plant.pendingLaterals = [];
    plant.pendingWhips = [];
    plant.pendingRegrowth = [];
    this.note('died', plant, null, `${this.taxon(plant).profile.names.label} ${why}. ${fx.stemRemovedM.toFixed(1)} m of stem went with it; the dead growth is not drawn`);
  }

  /** A new plant of the same kind at the same station: this year's annual, or a replacement for one that died. */
  private replant(plant: Plant, e: GardenerEvent, date: CalendarDate): void {
    const { profile, model } = this.taxon(plant);
    const annual = profile.ukCultivation === 'annual_replant';
    if (plant.status === 'removed' || (e.type === 'annual_replant' && !annual)) {
      this.events.push(this.record(e, date, `nothing done: ${profile.names.label} is not grown as an annual at ${plant.stationId}`, true));
      return;
    }
    if (plant.status === 'alive') {
      if (!annual) {
        this.events.push(this.record(e, date, `nothing done: ${profile.names.label} is alive and needs no replacing`, true));
        return;
      }
      this.die(plant, e.id, 'was pulled out to make way for this year\'s plant');
    }
    plant.status = 'alive';
    plant.plantedYear = date.year;
    plant.seasonStarted = null;
    plant.summerPrunedYear = null;
    plant.leafNodes = [];
    if (plant.training.leads) this.setOutLeads(plant, param(model, 'architecture.nurseryCaneM'));
    else {
      const cane = this.newTrunkStem(plant, 0);
      if (cane) this.advance(plant, cane, param(model, 'architecture.nurseryCaneM'));
    }
    this.events.push(this.record(e, date, `${annual ? 'this year\'s plant set out' : 'the dead plant replaced'}: ${profile.names.label} at ${plant.stationId}`, true));
    this.note('replanted', plant, null, `a new ${profile.names.label} was planted at ${plant.stationId}`);
  }

  private liveBuds(plant: Plant): FloralBud[] {
    return this.buds.filter((b) => b.plantId === plant.id && b.end === null && b.stage !== 'spent');
  }

  // =========================================================================
  // Architecture: extension, routes, attachment
  // =========================================================================
  private advance(plant: Plant, axis: Axis, delta: number): void {
    if (this.newHolds.has(axis.id)) this.settleHold(plant, axis);
    let left = delta;
    let guard = 0;
    // the gardener's hold on the framework's height, where the training plan sets one
    const hold = axis.role === 'leader' || axis.role === 'lateral' ? this.heldAt(plant) : null;
    while (left > 1e-9 && guard++ < 10_000) {
      const tip = axis.tip;
      if (tip.state === 'stopped') return;
      const room = axis.targetLengthM - this.lengthOf(axis);
      if (room <= 1e-9) {
        axis.tip = { state: 'stopped', reason: this.lengthReached(plant, axis) };
        return;
      }
      if (tip.state === 'at_node') {
        if (!this.chooseNext(plant, axis, tip.nodeId, tip.came)) return;
        continue;
      }
      if (tip.state === 'on_route') {
        const total = pathLength(tip.path);
        // a stem led along a chain leaves the stretch where a bridge across a gap in the chain takes off (`chain.ts`)
        const exit = this.bridgeAhead(plant, axis, tip);
        const end = exit ? exit.d : total;
        const go = Math.max(0, Math.min(left, room, end - tip.d));
        tip.d += go;
        left -= go;
        // A stem on a rising member is stopped under the height its plant is held below. Only on a rising one: a coil
        // round a level member lifts the stem by the member's own thickness, which is not making height.
        const nodes = this.scenario.bower.graph.nodes;
        const run = axis.runs[tip.run]!;
        const rising = hold !== null && nodes.get(run.toNode)!.position.z - nodes.get(run.fromNode)!.position.z > 0.02;
        let held = false;
        while (tip.emitted + STEP <= tip.d + 1e-9 && tip.emitted + STEP < end - 1e-6) {
          const q = pathAt(tip.path, tip.emitted + STEP);
          if (rising && q.p.z > hold!) {
            held = true;
            break;
          }
          tip.emitted += STEP;
          this.appendPoint(plant, axis, q.p, q.away);
        }
        if (!held && rising && tip.d >= total - 1e-9) held = pathAt(tip.path, total).p.z > hold!;
        if (held) {
          axis.runs[tip.run]!.lastPoint = axis.contact.length - 1;
          // what it had grown towards the next point and not laid is given up: it stands where its last point is
          tip.d = tip.emitted;
          this.holdBelow(plant, axis, hold!, tip);
          return;
        }
        if (exit && tip.d >= end - 1e-9) {
          const q = pathAt(tip.path, end);
          this.appendPoint(plant, axis, q.p, q.away);
          axis.runs[tip.run]!.lastPoint = axis.contact.length - 1;
          axis.tip = this.acrossLeg(plant, axis, exit, q.p);
        } else if (tip.d >= total - 1e-9) {
          const q = pathAt(tip.path, total);
          this.appendPoint(plant, axis, q.p, q.away);
          axis.runs[tip.run]!.lastPoint = axis.contact.length - 1;
          axis.nodesPassed.push({ nodeId: tip.toNode, pointIndex: axis.contact.length - 1 });
          axis.tip = { state: 'at_node', nodeId: tip.toNode, came: tip.edgeId };
        } else {
          axis.runs[tip.run]!.lastPoint = axis.contact.length - 1;
        }
        continue;
      }
      if (tip.state === 'led') {
        // the free stretch of a stem led from its stool: straight from the bed to where it is tied, on nothing
        const total = pathLength(tip.path);
        const go = Math.min(left, room, total - tip.d);
        tip.d += go;
        left -= go;
        while (tip.emitted + STEP <= tip.d + 1e-9 && tip.emitted + STEP < total - 1e-6) {
          tip.emitted += STEP;
          this.appendPoint(plant, axis, pathAt(tip.path, tip.emitted).p, ZERO);
        }
        if (tip.d >= total - 1e-9) {
          if (tip.across) this.tieAcross(plant, axis, tip);
          else this.tieLead(plant, axis, tip);
        }
        continue;
      }
      // unsupported: a rod under its own weight, which turns to the light and may take hold again (growFree)
      const go = Math.min(left, room, tip.planM - tip.grownM, STEP);
      if (go <= 1e-9) {
        axis.tip = { state: 'stopped', reason: room <= 1e-9 ? this.lengthReached(plant, axis) : 'reached its planned length' };
        return;
      }
      // less than a micrometre left of today's growth is not laid (growFree lays nothing so short): it is let go
      if (go < 1e-6) {
        if (tip.planM - tip.grownM < 1e-6 || room < 1e-6) axis.tip = { state: 'stopped', reason: room < 1e-6 ? this.lengthReached(plant, axis) : 'reached its planned length' };
        return;
      }
      const laid = this.growFree(plant, axis, tip, go);
      // nothing laid and still in the air cannot happen; were it to, the shoot stops and does not spin
      if (laid <= 0 && axis.tip === tip) axis.tip = { state: 'stopped', reason: 'could not grow on' };
      left -= laid;
    }
  }

  private lengthOf(axis: Axis): number {
    return axis.alive > 0 ? axis.lengthAt[axis.alive - 1]! : 0;
  }

  /** Stop a stem of the framework under the height its plant is held below, and say so. */
  private holdBelow(plant: Plant, axis: Axis, holdZ: number, at: Extract<Tip, { state: 'on_route' }>): void {
    const extent = plant.training.extent;
    const heightM = extent.to === 'height' ? extent.heightM : holdZ;
    axis.tip = { state: 'stopped', reason: `held below ${heightM.toFixed(1)} m by the gardener`, held: at };
    this.note('stopped', plant, axis, `stopped at ${axis.contact[axis.contact.length - 1]!.z.toFixed(2)} m: the gardener holds this plant's framework below ${heightM.toFixed(1)} m above its foot. There was support ahead of it`);
  }

  private appendPoint(plant: Plant, axis: Axis, p: Vec3, away: Vec3): void {
    // A cut stem keeps the record of what went beyond the cut until it grows on from the cut end, when `setAsideCut`
    // moves it aside. Laying a point after that record would bring what was cut back to life.
    if (axis.alive !== axis.contact.length) throw new Error(`${axis.id} was cut on day ${axis.removedDayAt[axis.alive]} and cannot grow on until what the cut took is set aside (setAsideCut)`);
    const { model } = this.taxon(plant);
    const n = axis.contact.length;
    const seg = n > 0 ? distance(axis.contact[n - 1]!, p) : 0;
    axis.contact.push(p);
    axis.away.push(away);
    axis.bornDayAt.push(this.day);
    axis.removedDayAt.push(null);
    axis.lengthAt.push(n > 0 ? axis.lengthAt[n - 1]! + seg : 0);
    const tipMm = axis.role === 'side_shoot' && axis.plannedM !== undefined ? this.sideShootRadiusMm(model, axis.plannedM - axis.lengthAt[n]!) : Math.sqrt(param(model, 'thickening.tipRadiusSquaredMm2'));
    // a point of stock goes in with the stock's girth there
    axis.radiusMm.push(axis.stock ? Math.max(tipMm, this.stockRadiusMm(plant, axis, n)) : tipMm);
    axis.alive = n + 1;
    if (n === 0) return;
    this.alongStem(plant, axis, n, seg);
    if (axis.role === 'spur') return;
    if (axis.role === 'side_shoot') {
      this.sideShootLeaves(plant, axis, n, seg);
      return;
    }
    axis.sinceLeafM += seg;
    if (axis.sinceLeafM >= axis.nextLeafM) {
      axis.sinceLeafM = 0;
      axis.nextLeafM = plant.rng.organ.range(...param(model, 'organs.leafSpacingM'));
      axis.leafSide = axis.leafSide === 1 ? -1 : 1;
      this.addLeafNode(plant, axis, n);
    }
  }

  /** Direction of travel at a point of an axis. */
  private tangent(axis: Axis, i: number): Vec3 {
    const a = axis.contact[Math.max(0, i - 1)]!;
    const b = axis.contact[Math.min(axis.contact.length - 1, i + 1)]!;
    const t = normalize(sub(b, a));
    return length(t) > 0 ? t : UP;
  }

  private addLeafNode(plant: Plant, axis: Axis, i: number): void {
    const { model } = this.taxon(plant);
    const year = this.calendar.dateOf(this.day).year;
    const t = this.tangent(axis, i);
    const up = length(axis.away[i]!) > 0.5 ? axis.away[i]! : UP;
    let side = cross(t, up);
    side = length(side) > 1e-6 ? scale(normalize(side), axis.leafSide) : v3(1, 0, 0);
    plant.leafNodes.push({ axisId: axis.id, pointIndex: i, year, side: axis.leafSide, taken: false, sideShootId: null, ordinal: axis.leafNodeCount });
    this.lateBud(plant, axis, i);
    // a deciduous leaf lasts its one season; an evergreen one stays for as many as the model gives it
    const seasons = Math.max(1, Math.round(param(model, 'organs.leafLifespanYears')));
    const form = model.names.leafForm;
    this.addLeaf(plant, axis, i, this.turnLeaf(plant, axis, i, normalize(add(add(scale(side, 0.75), scale(up, 0.6)), scale(t, 0.3))), side), plant.rng.organ.range(...param(model, 'organs.leafLengthM')), year, year + seasons - 1, form);
    // where leaves stand in opposite pairs, the second faces the other way
    if (param(model, 'organs.leavesPerNode') >= 2) {
      this.addLeaf(plant, axis, i, this.turnLeaf(plant, axis, i, normalize(add(add(scale(side, -0.75), scale(up, 0.6)), scale(t, 0.3))), side), plant.rng.organ.range(...param(model, 'organs.leafLengthM')), year, year + seasons - 1, form);
    }
    this.atLeafNode(plant, axis, i, t, side);
  }

  /**
   * A leaf's stalk turns its blade away from the support and towards the open sky and the light, whichever way the
   * stem runs. `base` is the direction the node gives the leaf (to its side of the stem, a little up and forward); it
   * is turned by `organs.leafTurnToOpenShare` of the way towards the open: straight out of the support the stem lies on,
   * and the way the light comes from (the same answer a shoot in the air is given, `lightFor`), together. Where the
   * leaves of a stem stand in ranks or pairs, `ranks` is the line across the stem they stand along, and the turn is
   * made square to it, so that each leaf stays on its own side: two ranks stay two ranks and pairs stay pairs.
   * The turn is made round the stem, never along it: the stalk swings the leaf about the stem it stands on and keeps
   * the angle the node gave it from that stem. Turned along it, every leaf of a shoot growing up into the light was
   * folded flat against its stem, because up and the light lie the way the shoot runs.
   * Nothing is drawn from a random stream.
   */
  private turnLeaf(plant: Plant, axis: Axis, i: number, base: Vec3, ranks: Vec3 | null): Vec3 {
    const k = leafParam(this.taxon(plant).model, 'organs.leafTurnToOpenShare');
    if (k <= 0) return base;
    const away = axis.away[i]!;
    const at = axis.contact[i]!;
    let open = add(length(away) > 0.5 ? away : ZERO, this.lightFor(plant, at));
    const t = this.tangent(axis, i);
    open = addScaled(open, t, -dot(open, t));
    if (ranks && length(ranks) > 1e-9) {
      const r = normalize(ranks);
      open = addScaled(open, r, -dot(open, r));
    }
    if (length(open) < 1e-6) return base;
    const turned = normalize(add(scale(base, 1 - k), scale(normalize(open), k)));
    return length(turned) > 0.5 ? turned : base;
  }

  private addLeaf(plant: Plant, axis: Axis, i: number, direction: Vec3, lengthM: number, firstYear: number, lastYear: number | null, form?: string): void {
    const evergreen = this.taxon(plant).profile.leafHabit.value === 'evergreen';
    const leaf: LeafSite = { plantId: plant.id, axisId: axis.id, pointIndex: i, position: axis.contact[i]!, direction, lengthM, firstYear, lastYear, evergreen, bornDay: this.day, removedDay: null };
    if (form !== undefined) leaf.form = form;
    this.winterFate(plant, axis, leaf);
    this.evergreenFall(plant, axis, leaf);
    this.leaves.push(leaf);
    const list = this.leavesByAxis.get(axis.id);
    if (list) list.push(leaf);
    else this.leavesByAxis.set(axis.id, [leaf]);
  }

  /**
   * Whether a new leaf stays on through winter, for a taxon whose model gives
   * the share that do (`organs.winterLeafShare`): a semi-evergreen plant, or
   * an evergreen one that loses part of its foliage where it stands exposed.
   * Decided once, where the leaf stands, and from none of the plant's streams.
   *
   * On a plant whose profile says evergreen, a leaf that is not kept becomes a
   * deciduous one: it falls in the leaf fall of its first year. On any other
   * plant, a leaf that is kept is marked as one that stays on in winter and is
   * given one more year: it comes through the winter after its last season
   * and is shed on a day of the next spring's leaf flush, as the new leaves
   * open. A leaf position that is renewed every year (a spur's, a side
   * shoot's) is, where it is kept, never bare.
   */
  private winterFate(plant: Plant, axis: Axis, leaf: LeafSite): void {
    const { model } = this.taxon(plant);
    const share = known(model, 'organs.winterLeafShare');
    if (share === null) return;
    // leaves that stand together at one point of a stem are told apart by how many the stem carries already
    const rng = this.at(plant, leaf.position, SALT_DOES.winterLeaf + 7919 * (this.leavesByAxis.get(axis.id)?.length ?? 0));
    const kept = rng.chance(share);
    if (leaf.evergreen) {
      if (kept) return;
      leaf.evergreen = false;
      if (leaf.lastYear !== null) leaf.lastYear = leaf.firstYear;
      return;
    }
    if (!kept) return;
    leaf.evergreen = true;
    if (leaf.lastYear === null) return;
    leaf.lastYear += 1;
    const [first, last] = windowTo(this.calendar, param(model, 'phenology.leafFlushDoy'), leaf.lastYear);
    leaf.shedPlannedDay = Math.max(this.day + 1, first + rng.int(0, Math.max(0, last - first)));
    const due = this.leafShedByDay.get(leaf.shedPlannedDay);
    if (due) due.push(leaf);
    else this.leafShedByDay.set(leaf.shedPlannedDay, [leaf]);
  }

  /**
   * When an evergreen leaf at the end of its life falls, for a taxon whose
   * model gives the days of the year between which its old leaves are shed
   * (`phenology.evergreenLeafFallDoy`). Without it such a leaf is there to the
   * last day of its last year and gone on 1 January, every one of them on that
   * day. With it the leaf stays on into the following year and falls on a day
   * of its own inside the window, drawn where the leaf stands and from none of
   * the plant's streams; a cut, or the death of the plant, may take it first.
   * Not for a leaf position that is renewed every year, nor for a leaf that
   * `winterFate` has made deciduous.
   */
  private evergreenFall(plant: Plant, axis: Axis, leaf: LeafSite): void {
    if (!leaf.evergreen || leaf.lastYear === null || leaf.shedPlannedDay !== undefined) return;
    const fall = known(this.taxon(plant).model, 'phenology.evergreenLeafFallDoy');
    if (fall === null) return;
    // the window that ends in the year after its last season; one that runs through the new year began in that season
    const [first, last] = windowTo(this.calendar, fall, leaf.lastYear + 1);
    const rng = this.at(plant, leaf.position, SALT_DOES.evergreenFall + 7919 * (this.leavesByAxis.get(axis.id)?.length ?? 0));
    leaf.shedPlannedDay = Math.max(this.day + 1, first + rng.int(0, Math.max(0, last - first)));
    leaf.lastYear = this.calendar.dateOf(leaf.shedPlannedDay).year;
    const due = this.leafShedByDay.get(leaf.shedPlannedDay);
    if (due) due.push(leaf);
    else this.leafShedByDay.set(leaf.shedPlannedDay, [leaf]);
  }

  // =========================================================================
  // Appendages: what the plant holds on with, or defends itself with
  // =========================================================================
  /** True while the shoot is laying stem on a stretch it took hold of by itself. */
  private holdsItself(axis: Axis): boolean {
    return axis.tip.state === 'on_route' && axis.runs[axis.tip.run]!.by === 'plant';
  }

  private addAppendage(plant: Plant, axis: Axis, i: number, kind: AppendageKind, position: Vec3, direction: Vec3, lengthM: number, holding: boolean): void {
    // what it has hold of is the stretch its shoot is on
    const held = holding && axis.tip.state === 'on_route' ? (this.scenario.bower.graph.edges.get(axis.tip.edgeId)?.gripDiameterMm ?? null) : null;
    const site: AppendageSite = { plantId: plant.id, axisId: axis.id, pointIndex: i, kind, position, direction, lengthM, holding, heldDiameterMm: held, bornDay: this.day, removedDay: null };
    this.appendages.push(site);
    const list = this.appendagesByAxis.get(axis.id);
    if (list) list.push(site);
    else this.appendagesByAxis.set(axis.id, [site]);
  }

  /**
   * What stands at a leaf node besides the leaf: a tendril, opposite the leaf,
   * on the nodes the taxon's pattern gives one to; or the leaf's own stalk,
   * coiled round the support where the shoot holds it by itself. `side` is the
   * side of the stem the leaf stands on.
   */
  private atLeafNode(plant: Plant, axis: Axis, i: number, t: Vec3, side: Vec3): void {
    const { model } = this.taxon(plant);
    const nth = axis.leafNodeCount++;
    const at = axis.contact[i]!;
    const away = axis.away[i]!;
    const supported = length(away) > 0.5;
    const holds = supported && this.holdsItself(axis);

    const pattern = known(model, 'appendages.tendrilNodePattern');
    const tendrilM = known(model, 'appendages.tendrilLengthM');
    if (pattern && tendrilM && pattern[nth % pattern.length] === 1 && tendrilM[1] > 0) {
      const rng = this.at(plant, at, SALT.tendril);
      // one that holds has gone round the support; one that does not reaches out and forward from the far side of the stem
      const reach = holds ? add(add(scale(away, -1), scale(t, 0.45)), scale(side, -0.25)) : add(add(scale(side, -0.8), scale(t, 0.55)), scale(supported ? away : UP, 0.3));
      this.addAppendage(plant, axis, i, 'tendril', at, normalize(reach), rng.range(...tendrilM), holds);
    }

    const coilShare = known(model, 'appendages.leafStalkCoilShare');
    const stalkM = known(model, 'appendages.leafStalkLengthM');
    if (coilShare && stalkM && holds && stalkM[1] > 0) {
      const rng = this.at(plant, at, SALT.leafStalk);
      if (rng.chance(coilShare)) this.addAppendage(plant, axis, i, 'leaf_stalk_coil', at, normalize(add(scale(away, -1), scale(side, 0.35))), rng.range(...stalkM), true);
    }
  }

  /**
   * How many of something set at intervals fall on the stretch of stem that
   * ends at point `i`, as distances back from that point.
   */
  private spaced(plant: Plant, axis: Axis, salt: number, state: Spacing, spacing: readonly [number, number], seg: number): number[] {
    state.sinceM += seg;
    const out: number[] = [];
    while (out.length < 64) {
      // each interval is drawn once, from where the axis starts and how many have gone before
      if (state.nextM === null) state.nextM = Math.max(0.002, this.at(plant, axis.contact[0]!, salt + 7919 * state.count).range(spacing[0], spacing[1]));
      if (state.sinceM < state.nextM) break;
      state.sinceM -= state.nextM;
      state.nextM = null;
      state.count++;
      out.push(Math.min(seg, state.sinceM));
    }
    return out;
  }

  /**
   * What stands along a stem whatever its leaves do: prickles on every stem
   * of a plant that has them, and patches of clinging rootlets where the shoot
   * holds a stretch by itself, on the side that touches the timber.
   */
  private alongStem(plant: Plant, axis: Axis, i: number, seg: number): void {
    const { model } = this.taxon(plant);
    const a = axis.contact[i - 1]!;
    const b = axis.contact[i]!;
    const away = axis.away[i]!;
    const supported = length(away) > 0.5;

    const prickleEvery = known(model, 'appendages.prickleSpacingM');
    const prickleM = known(model, 'appendages.prickleLengthM');
    if (prickleEvery && prickleM && prickleEvery[1] > 0 && prickleM[1] > 0) {
      const t = this.tangent(axis, i);
      for (const back of this.spaced(plant, axis, SALT.prickle, axis.prickles, prickleEvery, seg)) {
        const p = seg > 0 ? lerp(b, a, back / seg) : b;
        const rng = this.at(plant, p, SALT.prickle);
        // outwards, on any side but the one against the support, and hooked back a little towards the base
        const out = supported ? away : anyPerpendicular(t);
        const across = normalize(cross(t, out));
        const turn = rng.range(-1, 1) * (supported ? 0.45 : 1) * Math.PI;
        // hooked back along the support's surface: where a stem goes round the outside of a corner it is not square to
        // the direction away from the support there, and a hook along the stem itself could turn the prickle into it
        const level = supported ? sub(t, scale(away, dot(t, away))) : t;
        const hook = length(level) > 1e-6 ? normalize(level) : t;
        const dir = normalize(add(add(scale(out, Math.cos(turn)), scale(across, Math.sin(turn))), scale(hook, -0.3)));
        this.addAppendage(plant, axis, i, 'prickle', p, dir, rng.range(...prickleM), false);
      }
    }

    const rootEvery = known(model, 'appendages.aerialRootPatchSpacingM');
    const rootM = known(model, 'appendages.aerialRootLengthM');
    if (rootEvery && rootM && rootEvery[1] > 0 && rootM[1] > 0) {
      if (!supported || !this.holdsItself(axis)) {
        // rootlets form against a surface; a shoot in the air, or one a gardener tied, starts again when it next clings
        axis.rootlets.sinceM = 0;
        return;
      }
      for (const back of this.spaced(plant, axis, SALT.rootlets, axis.rootlets, rootEvery, seg)) {
        const p = seg > 0 ? lerp(b, a, back / seg) : b;
        this.addAppendage(plant, axis, i, 'aerial_roots', p, scale(away, -1), this.at(plant, p, SALT.rootlets).range(...rootM), true);
      }
    }
  }

  /** How many stems an edge will carry before the next looks elsewhere. */
  private capacity(edge: SupportEdge, model: GrowthModel): number {
    const primary = edge.host.type === 'member' && this.tierOf.get(edge.host.id) === 'primary';
    return param(model, primary ? 'architecture.maxStemsPerPrimaryMember' : 'architecture.maxStemsPerRoute');
  }

  /**
   * At a node, pick the member or cable to follow next and take hold of it.
   * Returns false when the shoot stops here; the reason is logged either way.
   */
  private chooseNext(plant: Plant, axis: Axis, nodeId: string, came: string | null): boolean {
    const { profile, model } = this.taxon(plant);
    const { graph } = this.scenario.bower;
    const here = graph.nodes.get(nodeId)!.position;
    const arriving = came && axis.contact.length > 1 ? this.tangent(axis, axis.contact.length - 1) : null;
    const limit = model.params['attachment.maxGraspDiameterMm'];
    const refused: Record<string, number> = {};
    // a climber by its own mechanism, a tree as led and tied: never null here, a shrub is never routed
    const by = this.holdOf(plant)!;

    const refuse = (why: string) => {
      refused[why] = (refused[why] ?? 0) + 1;
    };
    const hold = axis.role === 'leader' || axis.role === 'lateral' ? this.heldAt(plant) : null;

    // A main stem the gardener is leading up is taken the shortest way to the top that has room. Where no way leads
    // from here to the top (a part of the structure that stands by itself), there is nowhere to lead it, and it
    // finds its own way as any other shoot does.
    const way = this.ledUp(plant, axis) ? this.wayToTop(plant, axis) : null;
    const led = way && way.has(nodeId) ? way : null;

    let best: { edge: SupportEdge; mode: 'twine' | 'along'; tied: boolean; cost: number; dy: number; n: number; toGoM: number | null } | null = null;
    for (const edge of graph.edgesAt(nodeId)) {
      if (edge.id === came) continue;
      if (axis.used.has(edge.id)) {
        refuse('already travelled');
        continue;
      }
      if (axis.avoid.has(edge.id)) {
        refuse('taken by the shoot that bears this one');
        continue;
      }
      const n = this.stemsOn(edge.id, axis);
      if (n >= this.capacity(edge, model)) {
        refuse('already full of stems');
        continue;
      }
      const verdict = assessAttachment(by, edge, limit);
      const subLattice = edge.host.type === 'member' && this.tierOf.get(edge.host.id) === 'sub_lattice';
      let mode: 'twine' | 'along';
      let tied = false;
      if (verdict.outcome === 'self') {
        // a gardener who is training a twiner lays its framework flat along the lattice instead of letting it coil;
        // a plant that clings or clasps by itself is left to
        tied = by === 'stem_twining' && plant.training.tieToTimber && subLattice && axis.role !== 'whip';
        mode = tied || by !== 'stem_twining' ? 'along' : 'twine';
      } else if ((verdict.outcome === 'needs_tie' || verdict.outcome === 'unverified') && plant.training.tieToTimber && axis.role !== 'whip') {
        tied = true;
        mode = 'along';
      } else {
        // give the reason in the plant's own terms: a twiner's is not a rose's
        refuse(verdict.outcome === 'impossible' ? 'a declared exclusion' : verdict.outcome === 'unverified' ? 'cannot be shown to grasp it, and nobody ties it in' : `${verdict.reason.split(';')[0]}, and nobody ties it in`);
        continue;
      }
      const other = graph.nodes.get(graph.otherEnd(edge, nodeId))!.position;
      const dy = other.z - here.z;
      // a stem already at the height its plant is held below is not started up a rising member
      if (hold !== null && dy > 0.02 && here.z + STEP > hold) {
        refuse('rises above the height the gardener holds it below');
        continue;
      }
      // shoots make height readily, run level willingly, and go downhill hardly at all
      let cost = n * param(model, 'routing.occupancyCost') + (dy < 0 ? -dy * param(model, 'routing.downhillCostPerM') : -dy * param(model, 'routing.uphillBonusPerM')) + (axis.role === 'whip' ? this.at(plant, other, HOLD_SALT.route) : plant.rng.arch).range(0, param(model, 'routing.noise'));
      if (arriving && dot(arriving, normalize(sub(other, here))) > 0.9) cost -= param(model, 'routing.straightOnBonus');
      if (axis.intent === 'tier' && Math.abs(dy) < 0.06) cost -= param(model, 'routing.tierBonus');
      if (axis.intent === 'riser' && dy > 0.02) cost -= param(model, 'routing.riserBonus');
      if (led) {
        // a stem trained along named members and cables is led along them and nothing else
        const along = this.alongOf(plant, axis);
        if (along && !along.includes(edge.host.id)) {
          refuse('off the members it is trained along');
          continue;
        }
        // The route still to go decides, and the plant's own leanings only between ways of the same length. A way that
        // dips is taken if it is the shortest: the gardener is leading the stem, it is not finding its own way.
        const onward = led.get(graph.otherEnd(edge, nodeId));
        let toGoM = onward === undefined ? Infinity : edge.curve.length + onward;
        // or off the stretch part way along it, across a gap in the chain to the next member (`chain.ts`)
        if (along) {
          this.bridgesOf(plant, along).forEach((br, k) => {
            for (const [x, xe] of [[br.a, 'a'], [br.b, 'b']] as const) {
              const v = x.edgeId === edge.id ? led.get(bridgeNode(k, xe)) : undefined;
              if (v !== undefined) toGoM = Math.min(toGoM, (nodeId === edge.from ? x.t : 1 - x.t) * edge.curve.length + v);
            }
          });
        }
        if (toGoM === Infinity) {
          refuse('leads to no way up');
          continue;
        }
        if (!best || toGoM < best.toGoM! - 1e-6 || (toGoM < best.toGoM! + 1e-6 && cost < best.cost)) best = { edge, mode, tied, cost, dy, n, toGoM };
        continue;
      }
      if (cost < param(model, 'routing.giveUpCost') && (!best || cost < best.cost)) best = { edge, mode, tied, cost, dy, n, toGoM: null };
      else if (cost >= param(model, 'routing.giveUpCost')) refuse('leads too far downhill');
    }

    this.scheduleLateral(plant, axis, nodeId, came, best?.edge.id ?? null, best?.dy ?? 0);
    axis.avoid.clear();

    if (!best) {
      const why = Object.entries(refused).map(([k, v]) => `${v} ${k}`);
      axis.tip = { state: 'stopped', reason: `no way on from ${nodeId}`, retry: { nodeId, came } };
      this.note('no_route', plant, axis, `stopped at ${nodeId}: no way on${why.length ? ` (${why.join('; ')})` : ' (the structure ends here)'}`);
      return false;
    }

    const { edge, mode, tied } = best;
    const reverse = edge.from !== nodeId;
    const lane = this.laneOn(edge, axis, model, best.n);
    // the face of the member it lies on: the one with room, and where faces tie the one it arrives on. A coil goes
    // round every face, and starts on the one it arrives at, so that it begins where the stem is whichever way it winds
    const arrive = axis.away[axis.away.length - 1];
    // A main stem led along members the plan names lies on the side of them the plan gives, where it gives one.
    const side = mode === 'along' ? this.sideOf(plant, axis, edge) : null;
    const face = side ? faceToward(edge, side, reverse) : mode === 'twine' && arrive && length(arrive) > 0.5 ? faceToward(edge, arrive, reverse) : chooseFace(edge, this.timber.wood, arrive);
    const laid =
      mode === 'twine'
        ? twinePath(edge, {
            reverse,
            // where a taxon's handedness is not known the model has to pick one to draw at all
            handedness: profile.attachment.handedness?.value ?? 'right_handed',
            minPitchM: param(model, 'attachment.minPitchM'),
            pitchPerCircumference: param(model, 'attachment.pitchPerCircumference'),
            // stems rising together from the ground start at different places round the leg;
            // one joining a support that is already coiled runs ahead of the first in mid-span
            ...(came === null && axis.parent === null ? { startAdvance: (lane * 2 * Math.PI) / 3 } : { bulge: lane * 0.9 }),
            face,
          })
        : liePath(edge, { reverse, face, sideOffsetM: lane === 0 ? 0 : lane % 2 ? LANE_M * Math.ceil(lane / 2) : -LANE_M * Math.ceil(lane / 2), offFaceM: this.offFaceOf(plant, axis, edge) });
    // from where the stem is, round the outside of the wood on to that face, and along it
    const path = this.timber.wrap(laid, this.lastOf(axis));
    const toNode = graph.otherEnd(edge, nodeId);
    axis.runs.push({ edgeId: edge.id, fromNode: nodeId, toNode, mode, status: tied ? 'trained_by_human' : 'grasped', by: tied ? (plant.training.by ?? 'gardener') : 'plant', day: this.day, firstPoint: axis.contact.length - 1, lastPoint: axis.contact.length - 1 });
    axis.used.add(edge.id);
    this.enter(edge.id, axis);
    axis.tip = { state: 'on_route', edgeId: edge.id, toNode, path, d: 0, emitted: 0, run: axis.runs.length - 1 };

    const what = edge.kind === 'cable' ? 'cable' : this.tierOf.get(edge.host.id) === 'primary' ? 'glulam' : 'timber lattice';
    const how = tied ? 'tied along it by the gardener' : mode === 'twine' ? 'twining it unaided' : 'holding it unaided';
    const slope = Math.abs(best.dy) < 0.06 ? 'level' : best.dy > 0 ? `rising ${best.dy.toFixed(2)} m` : `falling ${(-best.dy).toFixed(2)} m`;
    const lead = best.toGoM === null ? '' : `; led by the gardener the shortest way up that has room, ${best.toGoM.toFixed(1)} m of route from the top`;
    this.note(tied ? 'tied' : 'route_chosen', plant, axis, `at ${nodeId} took ${edge.id} (${what}, ${slope}, ${best.n} stem${best.n === 1 ? '' : 's'} already on it), ${how}${lead}`);

    // arrived: at the top of the support, or for a stem trained along named members, at their far end
    if (axis.intent === 'riser' && (this.alongOf(plant, axis) ? led?.get(toNode) === 0 : graph.nodes.get(toNode)!.position.z > this.topZ * 0.985)) axis.intent = 'tier';
    // A shoot drops its preference by chance at each node: a plant finding its own way. A main stem that a gardener is
    // leading up is kept on its way until it has arrived. (The chance is drawn all the same, so that being led moves
    // nothing else the plant decides.)
    else if (axis.intent !== 'free' && plant.rng.arch.chance(param(model, 'routing.roleDropChance')) && !this.ledUp(plant, axis)) axis.intent = 'free';
    return true;
  }

  /**
   * How far off the face of `edge`'s member this stem is laid, m: the training plan's `offFaceM`, for a main stem led
   * along the members the plan names; 0 for every other stem and member.
   */
  private offFaceOf(plant: Plant, axis: Axis, edge: SupportEdge): number {
    const off = plant.training.offFaceM ?? 0;
    return off > 0 && this.ledAlong(plant, axis, edge) ? off : 0;
  }

  /** The way the face this stem lies on along `edge`'s member looks, where the training plan gives one (`faceToward`); otherwise null. */
  private sideOf(plant: Plant, axis: Axis, edge: SupportEdge): Vec3 | null {
    const to = plant.training.faceToward;
    return to && length(to) > 1e-9 && this.ledAlong(plant, axis, edge) ? to : null;
  }

  /** Whether this is a main stem on a member the training plan leads its main stems along. */
  private ledAlong(plant: Plant, axis: Axis, edge: SupportEdge): boolean {
    return axis.parent === null && axis.role === 'leader' && (this.alongOf(plant, axis)?.includes(edge.host.id) ?? false);
  }

  /**
   * The members and cables this stem is led along, where its plan names any: its lead's, for a stem led from the stool
   * (`TrainingPlan.leads`), and otherwise the plant's `along`.
   */
  private alongOf(plant: Plant, axis: Axis): readonly string[] | undefined {
    return axis.led ? plant.training.leads![axis.led.lead]!.along : plant.training.along;
  }

  /**
   * Whether this is a main stem that a gardener is leading up: one of those the training plan sets to make height
   * (`TrainingPlan.stemsLedUp`), on a plant whose framework is tied in as it grows. It stays set on making height
   * until it comes to the top of the support, or to the height the plan holds the plant below.
   */
  private ledUp(plant: Plant, axis: Axis): boolean {
    return plant.training.tieToTimber && axis.role === 'leader' && axis.intent === 'riser';
  }

  /**
   * How much route lies between each node and the top of the support, by the shortest way a plant that holds on as
   * this one does may be put on: the way a gardener leads a main stem up. The top is where a stem set on making
   * height has arrived (the same mark as in `chooseNext`). Every member and cable counts but a declared exclusion:
   * the gardener ties the stem to what it cannot hold by itself. A node with no way up is absent.
   *
   * Reach is route length on the support graph, not height (CLAUDE.md, "Height is not route length").
   */
  private wayToTop(plant: Plant, axis: Axis): Map<string, number> {
    const { model } = this.taxon(plant);
    // keyed by what the plant holds by: a tree's way up is every stretch a gardener can tie it to, as a rose's is
    const mechanism = this.holdOf(plant)!;
    if (axis.led) return this.leadWay(plant, axis.led.lead).way;
    if (plant.training.along) return this.wayAlong(plant, mechanism, model);
    let way = this.waysToTop.get(mechanism);
    if (!way) {
      const { graph } = this.scenario.bower;
      const limit = model.params['attachment.maxGraspDiameterMm'];
      const tops = [...graph.nodes.values()].filter((n) => n.position.z > this.topZ * 0.985).map((n) => n.id);
      const reached = graph.reach(tops, { allow: (edge) => assessAttachment(mechanism, edge, limit).outcome !== 'impossible' });
      way = new Map([...reached].map(([id, r]) => [id, r.distance]));
      this.waysToTop.set(mechanism, way);
    }
    return way;
  }

  /**
   * For a plant whose stems are trained along named members and cables (`TrainingPlan.along`): how much route lies
   * between each node on them and their far end, along them alone and across the gaps between them (`chain.ts`). The
   * far end is the node on the last of them farthest from the plant's root station by that route, so a stem trained
   * along a rib from its foot is led to the rib's other end, one trained along an arch over the crown and down, and one
   * trained up a post and on to a cable that leaves it low down is led onto the cable, not up the post past it. `plantingOn` has checked that the station leads on to them.
   */
  private wayAlong(plant: Plant, mechanism: RouteHold, model: GrowthModel): Map<string, number> {
    const along = plant.training.along!;
    const key = `${plant.id}|${along.join(',')}`;
    let way = this.waysToTop.get(key);
    if (!way) {
      const { graph } = this.scenario.bower;
      const limit = model.params['attachment.maxGraspDiameterMm'];
      const allow = (edge: SupportEdge) => along.includes(edge.host.id) && assessAttachment(mechanism, edge, limit).outcome !== 'impossible';
      const { bower } = this.scenario;
      // across the gaps in the chain the planting has let be bridged (`chain.ts`)
      const bridges = this.bridgesOf(plant, along);
      const station = bower.rootStations.find((s) => s.id === plant.stationId)!;
      // the far end is on the last member of the chain, as far along the chain from the bed as that member goes
      const reached = [...chainReach(bower, allow, bridges, new Map(station.entryNodeIds.map((n) => [n, 0])))].filter(([id]) => graph.nodes.has(id));
      const onLast = this.nodesOn(along.at(-1)!);
      const fromBed = reached.some(([id]) => onLast.has(id)) ? reached.filter(([id]) => onLast.has(id)) : reached;
      const far = Math.max(...fromBed.map(([, d]) => d));
      const ends = fromBed.filter(([, d]) => d > far - 1e-6).map(([id]) => id);
      way = chainReach(bower, allow, bridges, new Map(ends.map((n) => [n, 0])));
      this.waysToTop.set(key, way);
    }
    return way;
  }

  /** A bud at a node the shoot has just passed may break in a later spring and take a member its parent did not. */
  private scheduleLateral(plant: Plant, axis: Axis, nodeId: string, came: string | null, leaving: string | null, leavingDy: number): void {
    const { model } = this.taxon(plant);
    if (axis.role === 'whip' || axis.role === 'spur') return;
    if (axis.order >= param(model, 'architecture.maxBranchOrder')) return;
    const pointIndex = axis.contact.length - 1;
    if (pointIndex < 3) return;
    if (!plant.rng.arch.chance(listAt(model, 'architecture.lateralChanceByParentOrder', axis.order))) return;
    const year = this.calendar.dateOf(this.day).year;
    let breakYear = year + 1;
    if (plant.rng.arch.chance(param(model, 'architecture.budExtraDormancyChance'))) breakYear += plant.rng.arch.int(...param(model, 'architecture.budExtraDormancyYears'));
    const intent: Intent = leaving && leavingDy > 0.06 ? 'tier' : 'riser';
    plant.pendingLaterals.push({ parentId: axis.id, pointIndex, nodeId, breakYear, order: axis.order + 1, avoid: [came, leaving].filter((x): x is string => !!x), intent });
  }

  // =========================================================================
  // A shoot in the air: its own weight, the light, and a support within reach
  // (the mechanics, and what they simplify, are in free-shoot.ts)
  // =========================================================================
  private get surroundings(): Surroundings {
    return (this.around ??= new Surroundings(this.scenario.bower, this.timber));
  }

  /** The timber and cables as solids (timber.ts): what a stem rests on the outside of. */
  get timber(): Timber {
    return (this.solids ??= new Timber(this.scenario.bower));
  }

  /** Where an axis is now, as the start a path is joined on to (`Timber.wrap`). */
  private lastOf(axis: Axis): { p: Vec3; away: Vec3 } {
    const n = axis.contact.length - 1;
    return { p: axis.contact[n]!, away: axis.away[n]! };
  }

  /** Say once, on planting day, which numbers of its unsupported shoots this plant is drawn with for want of its own. */
  private noteGenericShoot(plant: Plant): void {
    const { profile, model } = this.taxon(plant);
    const generic = genericShootKeys(model);
    if (!generic.length) return;
    this.note('generic_shoot', plant, null, `the shoots of ${profile.names.label} that stand clear of the structure are drawn with the generic shoot of a woody climber, not its own: its growth model gives no value for ${generic.join(', ')}. How far they stand out, where they droop and what they reach are not findings about this plant`);
  }

  /** Say once, on planting day, that this plant's leaves are turned to the open by the generic leaf's share, for want of its own. */
  private noteGenericLeaf(plant: Plant): void {
    const { profile, model } = this.taxon(plant);
    const generic = genericLeafKeys(model);
    if (!generic.length) return;
    this.note('generic_shoot', plant, null, `the leaves of ${profile.names.label} turn away from the support and towards the open and the light as the generic leaf does, not as its own: its growth model gives no value for ${generic.join(', ')}. How far each blade faces out is not a finding about this plant`);
  }

  /** Say once, on planting day, which numbers of how its side shoots set out this plant is drawn with for want of its own. */
  private noteGenericSideShoot(plant: Plant): void {
    const { profile, model } = this.taxon(plant);
    const sides = !!this.sideShootRule(model);
    const whips = param(model, 'organs.whipShareOfNodes') > 0 && param(model, 'organs.whipsPerYearMax') > 0;
    if (!sides && !whips) return;
    // a whip leaves its stem as a side shoot does, so it uses the angles; when buds break, and the first turn to the light, are the side shoots' alone
    const generic = genericSideShootKeys(model).filter((k) => sides || (k !== 'sideShoots.breakSpreadDays' && k !== 'sideShoots.startTowardsLight'));
    if (!generic.length) return;
    const what = sides && whips ? 'flowering side shoots and long shoots' : sides ? 'flowering side shoots' : 'long shoots';
    this.note('generic_shoot', plant, null, `the ${what} of ${profile.names.label} set out from their stems as the generic side shoot does, not as its own: its growth model gives no value for ${generic.join(', ')}. The angles they leave at${sides ? ' and the days they break on' : ''} are not findings about this plant`);
  }

  /**
   * Which way the light is from a place, for a shoot of this plant: the
   * scenario's answer where it gives one, then the light model's, then the
   * open sky of the site (light-from.ts).
   */
  private lightFor(plant: Plant, at: Vec3): Vec3 {
    const date = this.calendar.dateOf(this.day);
    const given = this.scenario.lightFrom;
    if (given) {
      this.lightAsked.scenario++;
      return given(at, date.dayOfYear);
    }
    const read = this.light.from(plant, at, date);
    if (read) {
      this.lightAsked.lightModel++;
      return read;
    }
    this.lightAsked.openSky++;
    return (this.openSky ??= openSkyLight(this.light.site))(at, date.dayOfYear);
  }

  /**
   * The rod the mechanics solve for a shoot in the air, with the length about
   * to be laid as its last segment: how stiff each joint is today, and what
   * hangs at the far end of each segment. `into[k]` is the segment of the rod
   * that laid length k is part of.
   */
  private rodOf(plant: Plant, axis: Axis, shoot: FreeShoot): { rod: Rod; into: number[] } {
    const { model } = this.taxon(plant);
    const m = shoot.lengthM.length;
    const green = shootParam(model, 'mechanics.greenShootModulusMPa');
    const wood = shootParam(model, 'mechanics.woodModulusMPa');
    const setDays = shootParam(model, 'mechanics.woodSetDays');
    const density = shootParam(model, 'mechanics.stemFreshDensityKgM3');
    // A slow shoot lays a few millimetres a day. The lengths laid are gathered, base to tip, into segments of
    // ROD_SEGMENT_M or more: `into[k]` is the segment of the rod that laid length k is part of.
    const into = new Array<number>(m);
    const lengthM: number[] = [];
    const turn: number[] = [];
    const compliance: number[] = [];
    const load: number[] = [];
    let open = false;
    for (let k = 0; k < m; k++) {
      if (!open) {
        lengthM.push(0);
        turn.push(0);
        compliance.push(0);
        load.push(0);
      }
      const at = lengthM.length - 1;
      into[k] = at;
      // the joint at the near end of laid length k is point basePoint + k of the axis
      const i = shoot.basePoint + k;
      const r = axis.radiusMm[i]! / 1000;
      lengthM[at]! += shoot.lengthM[k]!;
      turn[at]! += shoot.turn[k]!;
      compliance[at]! += shoot.lengthM[k]! / (modulusPa(this.day - axis.bornDayAt[i]!, green, wood, setDays) * secondMomentM4(r));
      // the stem's own weight, half of each length to each of its ends; the half at the base rests on the support
      const half = (density * GRAVITY * Math.PI * r * r * shoot.lengthM[k]!) / 2;
      load[at]! += half;
      if (k > 0) load[into[k - 1]!]! += half;
      open = lengthM[at]! < ROD_SEGMENT_M && k < m - 1;
    }
    // what stands at point p of the axis hangs at the far end of laid length p - basePoint - 1
    const hang = (pointIndex: number, kg: number) => {
      const k = pointIndex - shoot.basePoint - 1;
      if (k >= 0 && k < m) load[into[k]!]! += kg * GRAVITY;
    };
    const leafKgM2 = shootParam(model, 'mechanics.leafFreshMassPerAreaKgM2');
    // a leaf hangs its weight off the stem, on the side it is turned to: a moment at the joint it stands at
    const couple = new Array<number>(lengthM.length).fill(0);
    const offset = shootParam(model, 'mechanics.leafWeightOffsetShare');
    for (const leaf of this.leavesByAxis.get(axis.id) ?? []) {
      if (leaf.removedDay !== null) continue;
      const kg = leafSilhouetteAreaM2(leaf.lengthM) * leafKgM2;
      hang(leaf.pointIndex, kg);
      const k = leaf.pointIndex - shoot.basePoint - 1;
      if (offset > 0 && k >= 0 && k < m) couple[into[k]!]! += kg * GRAVITY * offset * leaf.lengthM * dot(leaf.direction, shoot.plane);
    }
    const flowerKg = shootParam(model, 'mechanics.inflorescenceFreshMassKg');
    for (const bud of this.budsByAxis.get(axis.id) ?? []) {
      if (bud.end !== null || bud.stage === 'spent') continue;
      // an inflorescence weighs from the day it begins to lengthen
      if (bud.stage === 'open' || (bud.stage === 'developing' && bud.developDay >= 0 && this.day >= bud.developDay)) hang(bud.pointIndex ?? axis.alive - 1, flowerKg);
    }
    const fruitKg = shootParam(model, 'mechanics.fruitFreshMassKg');
    for (const fruit of this.fruitsByAxis.get(axis.id) ?? []) {
      if (fruit.removedDay !== null) continue;
      hang(fruit.pointIndex, fruitKg * Math.min(1, Math.max(0, (this.day - fruit.swell[0]) / Math.max(1, fruit.swell[1] - fruit.swell[0]))));
    }
    return { rod: { baseIncline: shoot.baseIncline, lengthM, turn, compliance, load, couple }, into };
  }

  /**
   * Lay the free length of a shoot again, along the shape its rod balances in today (`shape`, the angle from plumb of
   * each segment of the rod). The foot of a shoot bends as the load on it grows, as well as its tip; what stood on the
   * shoot goes with it: each leaf, tendril, prickle, flower and fruit is carried to where its point of the stem now is,
   * and turned as that length of stem turned. The length about to be laid, the last of the rod, has no point yet.
   *
   * Nothing is moved, and false is returned, where the shape would pass through timber or cable or below the ground:
   * the shoot rests there (free-shoot.ts, "it rests"). Each point's own path from where it was to where it would be,
   * and each length of stem as it would lie, is asked of the structure; a cable that passes between two points of the
   * stem without touching either path is not seen. The first length is not asked: it leaves the face of what bears the
   * shoot, as in `growFree`.
   */
  private relay(axis: Axis, shoot: FreeShoot, shape: readonly number[], into: readonly number[]): boolean {
    const m = shoot.lengthM.length - 1;
    if (m < 1 || !shoot.origin) return true;
    const base = shoot.basePoint;
    // a shoot that already bears another on this stretch is no longer moved: nothing here would carry the shoot it bears
    for (const id of axis.children) {
      const c = this.axes.get(id)!;
      if (c.removedDay === null && c.parent!.pointIndex > base) return false;
    }
    const next = new Array<Vec3>(m);
    let at = shoot.origin;
    for (let k = 0; k < m; k++) next[k] = at = addScaled(at, directionAt(shape[into[k]!]!, shoot.planes[k]!), shoot.lengthM[k]!);
    for (let k = 0; k < m; k++) {
      const r = axis.radiusMm[base + k + 1]! / 1000;
      if (next[k]!.z < r) return false;
      if (k === 0) continue;
      const was = axis.contact[base + k + 1]!;
      if (distance(was, next[k]!) > 1e-6 && this.surroundings.enters(was, next[k]!, r)) return false;
      if (this.surroundings.enters(next[k - 1]!, next[k]!, r)) return false;
    }
    // what stands on each point goes with it
    const moved = new Map<Vec3, number>();
    for (let k = 0; k < m; k++) moved.set(axis.contact[base + k + 1]!, k);
    const carry = (position: Vec3, pointIndex: number | null): number => (moved.get(position) ?? (pointIndex !== null && pointIndex > base && pointIndex <= base + m ? pointIndex - base - 1 : -1));
    const place = (position: Vec3, k: number): Vec3 => (moved.has(position) ? next[k]! : add(position, sub(next[k]!, axis.contact[base + k + 1]!)));
    /** `d` turned as laid length k turned: about the level line square to the plane the length lies in. */
    const turn = (d: Vec3, k: number): Vec3 => {
      const by = shape[into[k]!]! - shoot.laid[k]!;
      if (Math.abs(by) < 1e-9) return d;
      const about = cross(UP, shoot.planes[k]!);
      const c = Math.cos(by);
      return add(add(scale(d, c), scale(cross(about, d), Math.sin(by))), scale(about, dot(about, d) * (1 - c)));
    };
    for (const leaf of this.leavesByAxis.get(axis.id) ?? []) {
      const k = carry(leaf.position, leaf.pointIndex);
      if (k < 0) continue;
      leaf.position = place(leaf.position, k);
      leaf.direction = turn(leaf.direction, k);
    }
    for (const a of this.appendagesByAxis.get(axis.id) ?? []) {
      const k = carry(a.position, a.pointIndex);
      if (k < 0) continue;
      a.position = place(a.position, k);
      a.direction = turn(a.direction, k);
    }
    for (const b of this.budsByAxis.get(axis.id) ?? []) {
      if (!b.position) continue;
      const k = carry(b.position, b.pointIndex);
      if (k < 0) continue;
      b.position = place(b.position, k);
      if (b.direction) b.direction = turn(b.direction, k);
    }
    for (const f of this.fruitsByAxis.get(axis.id) ?? []) {
      const k = carry(f.position, f.pointIndex);
      if (k < 0) continue;
      f.position = place(f.position, k);
      if (f.direction) f.direction = turn(f.direction, k);
    }
    for (let k = 0; k < m; k++) {
      axis.contact[base + k + 1] = next[k]!;
      shoot.laid[k] = shape[into[k]!]!;
    }
    return true;
  }

  /**
   * Lay the next length of a shoot that is not on a support, in the direction
   * its mechanics give its tip today. Returns the length laid: nothing where
   * the shoot stopped, or took hold of a support (its tip is then on that
   * route, and `advance` carries on along it).
   *
   * Each time the rod is solved, the whole free length is laid again along the
   * shape it balances in (`relay`), unless the shoot rests on the structure.
   * See free-shoot.ts for what that leaves out.
   */
  /**
   * The radius, m, a shoot in the air will have where its tip is now, once it has grown the rest of its planned
   * length: the thickening rule (`thicken`) for the length still to come beyond this point, or the side shoot rule
   * where that is the stouter. It leaves out what the shoot will one day bear, and the yearly growth of a tree that
   * keeps its old pipes: a stem that later outgrows its clearance is counted in the run, not moved.
   */
  private radiusToComeM(plant: Plant, axis: Axis, tip: Extract<Tip, { state: 'free' }>): number {
    const { model } = this.taxon(plant);
    const beyond = Math.max(0, tip.planM - tip.grownM);
    const pipe = Math.sqrt(param(model, 'thickening.tipRadiusSquaredMm2') + param(model, 'thickening.radiusSquaredPerMetreMm2') * beyond);
    const side = axis.role === 'side_shoot' && axis.plannedM !== undefined ? this.sideShootRadiusMm(model, beyond) : 0;
    return Math.max(pipe, side) / 1000;
  }

  private growFree(plant: Plant, axis: Axis, tip: Extract<Tip, { state: 'free' }>, go: number): number {
    const { model } = this.taxon(plant);
    const n = axis.contact.length;
    let last = axis.contact[n - 1]!;
    if (!tip.rod) {
      // no shoot sets out exactly plumb: one that would leans a little, to a side drawn from where it stands
      const lean = (shootParam(model, 'mechanics.leanDeg') * Math.PI) / 180;
      const azimuth = this.at(plant, last, SALT.lean).range(0, 2 * Math.PI);
      tip.rod = startFreeShoot(n - 1, tip.dir, lean, v3(Math.cos(azimuth), Math.sin(azimuth), 0));
      if (Math.abs(tip.rod.baseIncline - inclineOf(normalize(tip.dir), tip.rod.plane)) > 1e-12) tip.dir = directionAt(tip.rod.baseIncline, tip.rod.plane);
    }
    const shoot = tip.rod;
    const radiusM = axis.radiusMm[n - 1]! / 1000;
    // a flowering side shoot stands free by nature; every other shoot in the air is looking for a support
    const searcher = axis.role !== 'side_shoot';
    if (searcher && tip.grownM - shoot.feltAtM >= FEEL_EVERY_M) {
      shoot.feltAtM = tip.grownM;
      if (this.takeHold(plant, axis, shoot, last, tip.dir)) return 0;
    }

    // its small wanderings: three numbers from the plant's organ stream for each length laid, as there always were;
    // a side shoot's come from where it is, and draw on no stream
    const w = searcher ? plant.rng.organ : this.at(plant, last, SALT.sideShootGrowth);
    const wander = v3(w.range(-0.03, 0.03), w.range(-0.03, 0.03), (w.range(0.6, 1.4) - 1) * 0.075);

    let dir: Vec3;
    if (shoot.posture === 'plumb') dir = normalize(v3(wander.x, wander.y, -1));
    else {
      // while it holds itself up, and has not come as far as its kind hold themselves out, its growing end steers
      // towards up and the light
      let heading = tip.dir;
      if (shoot.posture === 'self_supporting' && !shoot.pastReach) {
        if (!shoot.light || tip.grownM - shoot.lightAskedAtM >= LIGHT_EVERY_M) {
          shoot.light = this.lightFor(plant, last);
          shoot.lightAskedAtM = tip.grownM;
        }
        heading = steer(heading, seekDirection(shoot.light, shootParam(model, 'tropism.lightShare')), shootParam(model, 'tropism.turnPerM'), go);
      }
      // past its reach a searcher that has found nothing no longer lifts its growing end: it grows on along the line
      // its tip has, and its weight, which now bends the whole of it, brings it over (Hattermann et al. 2022 measured
      // reach as the longest searcher that still held itself between upright and level)
      const turned = replane(normalize(add(heading, wander)), shoot.plane);
      shoot.plane = turned.plane;
      shoot.origin ??= n === 1 ? addScaled(last, axis.away[0]!, axis.radiusMm[0]! / 1000) : last;
      shoot.lengthM.push(go);
      shoot.turn.push(turned.incline - shoot.incline);
      shoot.planes.push(turned.plane);
      // then its weight has its say: the rod, with this length on it, lies where the mechanics put it, foot to tip.
      // A shoot that lays only millimetres in a day keeps the sag it had until it has grown SOLVE_EVERY_M.
      let incline = turned.incline;
      if (tip.grownM + go - shoot.solvedAtM >= SOLVE_EVERY_M) {
        shoot.solvedAtM = tip.grownM + go;
        const { rod, into } = this.rodOf(plant, axis, shoot);
        const shape: number[] = [];
        const solved = solveRod(rod, shoot.baseMoment, shoot.resting ? undefined : shape);
        shoot.baseMoment = solved.baseMoment;
        // the whole of what is laid moves to that shape; where it cannot, the shoot rests on what is in its way
        if (solved.found && !shoot.resting) {
          if (this.relay(axis, shoot, shape, into)) last = axis.contact[n - 1]!;
          else shoot.resting = true;
        }
        incline = solved.found ? solved.tipIncline : Math.PI;
        const side = incline < 0 ? -1 : 1;
        const sag = side * (incline - solved.unloadedIncline);
        if (!solved.found || Math.abs(incline) >= PLUMB_RAD) shoot.posture = 'plumb';
        // below the level, and above it but for its weight: it can no longer hold itself out
        else if (shoot.posture === 'self_supporting' && Math.abs(incline) > Math.PI / 2 && Math.abs(incline) - sag <= Math.PI / 2) shoot.posture = 'pendulous';
      }
      shoot.incline = incline;
      shoot.laid.push(incline);
      dir = directionAt(incline, shoot.plane);
    }

    const from = n === 1 ? addScaled(last, axis.away[0]!, axis.radiusMm[0]! / 1000) : last;
    let to = addScaled(from, dir, go);
    let laid = go;
    let stop: string | null = null;

    // not through the timber: it turns aside along the member or cable, and stops where it cannot. Asked of every
    // length, the first of a side shoot too: that sets out from the surface of the stem that bears it (`onSurfaceOf`),
    // and the members are the boxes they are (timber.ts), so its foot is not held inside the next member. It is asked
    // with the radius the shoot will have (`radiusToComeM`), so that a shoot does not pass so near a face that its
    // thickening later takes it into the wood.
    const clearM = Math.max(radiusM, this.radiusToComeM(plant, axis, tip));
    const hit = this.surroundings.enters(from, to, clearM);
    if (hit) {
      const aside = addScaled(dir, hit.out, -dot(dir, hit.out));
      // a shoot that holds itself up can turn away from what it meets; one that hangs can only slide along it
      const ways = shoot.posture === 'self_supporting' ? [aside, add(aside, hit.out), hit.out] : [aside];
      const way = ways.map(normalize).find((d) => length(d) > 0.5 && !this.surroundings.enters(from, addScaled(from, d, go), clearM));
      if (way) {
        dir = way;
        to = addScaled(from, dir, go);
        if (shoot.posture !== 'plumb') {
          // the timber has turned it: the rod is where it was let go
          const turned = replane(dir, shoot.plane);
          shoot.turn[shoot.turn.length - 1]! += turned.incline - shoot.incline;
          shoot.incline = turned.incline;
          shoot.plane = turned.plane;
          shoot.planes[shoot.planes.length - 1] = turned.plane;
          shoot.laid[shoot.laid.length - 1] = turned.incline;
        }
      } else {
        laid = 0;
        stop = shoot.posture === 'self_supporting' ? `came up against ${hit.hostId} and could not pass it` : `came to rest on ${hit.hostId}`;
      }
    }
    // not below the ground: it stops where it touches down
    if (!stop && to.z < radiusM) {
      laid = dir.z < 0 ? Math.min(go, Math.max(0, (from.z - radiusM) / -dir.z)) : 0;
      to = addScaled(from, dir, laid);
      stop = 'reached the ground';
    }
    if (laid > 1e-6) {
      tip.dir = dir;
      tip.grownM += laid;
      this.appendPoint(plant, axis, to, ZERO);
    } else laid = 0;

    // held out as far as shoots of its kind are known to hold themselves (Hattermann et al. 2022): it no longer steers
    // upwards, and grows on as its weight and stiffness let it
    if (!stop && !shoot.pastReach && shoot.posture === 'self_supporting' && distance(to, axis.contact[shoot.basePoint]!) >= shootParam(model, 'mechanics.searcherReachM')) shoot.pastReach = true;
    if (stop) {
      axis.tip = { state: 'stopped', reason: stop };
      this.note('stopped', plant, axis, `a shoot in the air ${stop}, ${this.lengthOf(axis).toFixed(2)} m long`);
    }
    return laid;
  }

  /**
   * A searching shoot whose tip has come within reach of a stretch of route
   * it can grasp by itself takes hold there and grows on as supported growth.
   * This is how a climber crosses a gap, so a support that was already within
   * reach where the shoot set out does not count: whether a bud at a node
   * takes a member beside it is the framework's decision (`chooseNext`), not
   * this one. A shoot in the air is never tied in; what it cannot grasp
   * unaided it passes, and a member that is full (`stemsOn`) it passes too.
   * Nothing here is drawn from a random stream.
   */
  private takeHold(plant: Plant, axis: Axis, shoot: FreeShoot, tipAt: Vec3, heading: Vec3): boolean {
    const { profile, model } = this.taxon(plant);
    const reach = shootParam(model, 'attachment.graspReachM');
    if (reach <= 0 || axis.contact.length - 1 === shoot.basePoint) return false;
    // a tree led and tied takes hold of nothing by itself: its verdict is never 'self', as a rose's is not
    const mechanism = this.holdOf(plant)!;
    const limit = model.params['attachment.maxGraspDiameterMm'];
    const near = this.surroundings.routesNear(tipAt, reach);
    if (!near.length) return false;
    const behind = (shoot.leftBehind ??= new Set(this.surroundings.routesNear(axis.contact[shoot.basePoint]!, reach).map((r) => r.edge.id)));
    for (const { edge, along } of near) {
      if (axis.used.has(edge.id) || behind.has(edge.id)) continue;
      const already = (this.occupancy.get(edge.id)?.length ?? 0) + (this.holds.get(edge.id)?.length ?? 0);
      if (already >= this.capacity(edge, model)) continue;
      if (assessAttachment(mechanism, edge, limit).outcome !== 'self') continue;
      this.tookHold.add(axis.id);
      const lane = this.laneOn(edge, axis, model, already);

      // which way along it: the way the shoot is heading, and upwards where that does not decide
      const reverse = dot(heading, along) * 0.5 + along.z < 0;
      const mode = mechanism === 'stem_twining' ? 'twine' : 'along';
      const face = chooseFace(edge, this.timber.wood);
      const path = this.timber.wrap(
        mode === 'twine'
          ? twinePath(edge, { reverse, handedness: profile.attachment.handedness?.value ?? 'right_handed', minPitchM: param(model, 'attachment.minPitchM'), pitchPerCircumference: param(model, 'attachment.pitchPerCircumference'), bulge: lane * 0.9, face })
          : liePath(edge, { reverse, face, sideOffsetM: lane === 0 ? 0 : lane % 2 ? LANE_M * Math.ceil(lane / 2) : -LANE_M * Math.ceil(lane / 2) }),
      );
      let nearest = 0;
      let least = Infinity;
      for (let j = 0; j < path.points.length; j++) {
        const d = distance(path.points[j]!, tipAt);
        if (d < least) {
          least = d;
          nearest = j;
        }
      }
      const d0 = path.cumulative[nearest]!;
      const toNode = reverse ? edge.from : edge.to;
      // the tip swings in and touches
      this.appendPoint(plant, axis, path.points[nearest]!, path.away[nearest]!);
      const at = axis.contact.length - 1;
      axis.runs.push({ edgeId: edge.id, fromNode: reverse ? edge.to : edge.from, toNode, mode, status: 'contacted', by: 'plant', day: this.day, firstPoint: at, lastPoint: at });
      axis.used.add(edge.id);
      this.enter(edge.id, axis);
      axis.tip = { state: 'on_route', edgeId: edge.id, toNode, path, d: d0, emitted: d0, run: axis.runs.length - 1 };
      this.newHolds.add(axis.id);
      const what = edge.kind === 'cable' ? 'cable' : this.tierOf.get(edge.host.id) === 'primary' ? 'glulam' : 'timber lattice';
      this.note('attached', plant, axis, `a shoot in the air, ${this.lengthOf(axis).toFixed(2)} m long, came within ${reach.toFixed(2)} m of ${edge.id} (${what}, ${already} stem${already === 1 ? '' : 's'} already on it) and took hold, ${mode === 'twine' ? 'twining it' : 'holding it'} unaided`);
      return true;
    }
    return false;
  }

  /**
   * How many stems a shoot finds on a stretch of route when it comes to it.
   *
   * The framework counts the framework: leaders and laterals, which came on
   * to their supports from nodes. A shoot that took hold from the air counts
   * everything, itself and its like included, so it never takes a member that
   * is full. The two are kept apart on purpose. A shoot of the year is not
   * framework: were its holds to use up the framework's room, more or longer
   * shoots of the year would reroute the framework, and two runs could no
   * longer be compared for what a cut or a change of leaf did. Where
   * framework then comes to a member such shoots have filled, the last of
   * them gives up its place (`enter`), so the capacity is never exceeded.
   */
  private stemsOn(edgeId: string, axis: Axis): number {
    const framework = this.occupancy.get(edgeId)?.length ?? 0;
    return this.tookHold.has(axis.id) ? framework + (this.holds.get(edgeId)?.length ?? 0) : framework;
  }

  /** The lane a stem takes on a stretch of route: the framework's lanes first, shoots from the air beyond them, so that no two share one. */
  private laneOn(edge: SupportEdge, axis: Axis, model: GrowthModel, counted: number): number {
    return this.tookHold.has(axis.id) ? this.capacity(edge, model) + (this.holds.get(edge.id)?.length ?? 0) : counted;
  }

  /**
   * Enter a stem on a stretch of route it has just taken. Where framework
   * comes to a member that a shoot from the air has filled, the last such
   * shoot to arrive gives up its place: the member never carries more stems
   * than it is given to carry. The shoot is left lying where it is, grows no
   * further, and is counted as holding nothing there.
   */
  private enter(edgeId: string, axis: Axis): void {
    const fromAir = this.tookHold.has(axis.id);
    const map = fromAir ? this.holds : this.occupancy;
    const on = map.get(edgeId);
    if (on) on.push(axis.id);
    else map.set(edgeId, [axis.id]);
    if (fromAir) return;
    const held = this.holds.get(edgeId);
    if (!held || !held.length) return;
    const plant = this.plants.get(axis.plantId)!;
    const room = this.capacity(this.scenario.bower.graph.edges.get(edgeId)!, this.taxon(plant).model);
    while (held.length && map.get(edgeId)!.length + held.length > room) {
      const shoot = this.axes.get(held[held.length - 1]!)!;
      const run = shoot.runs.find((r) => r.edgeId === edgeId && r.status !== 'detached');
      if (!run) {
        held.pop();
        continue;
      }
      this.release(shoot, run);
      if (shoot.tip.state !== 'stopped') shoot.tip = { state: 'stopped', reason: `crowded off ${edgeId} by the framework` };
      this.note('stopped', this.plants.get(shoot.plantId)!, shoot, `a shoot of the year that had taken hold of ${edgeId} from the air gave up its place there to ${axis.id}: the member carries no more than ${room} stems`);
    }
  }

  /**
   * Whether a cut has left a hold that a shoot took from the air with less
   * than a coil of stem on the support: such a stub holds nothing, and gives
   * the member's room back. A stem that grew on to the support from a node,
   * as all framework does, keeps its place however short it is cut.
   */
  private barelyHeld(axis: Axis, run: Run): boolean {
    if (run.firstPoint === 0 || length(axis.away[run.firstPoint - 1]!) > 0.5) return false;
    const coil = param(this.taxon(this.plants.get(axis.plantId)!).model, 'attachment.minPitchM');
    return axis.lengthAt[run.lastPoint]! - axis.lengthAt[run.firstPoint]! < coil;
  }

  /**
   * A support just touched (`contacted`) is grasped once a coil's length of
   * stem lies along it, or the shoot has gone on from it to another.
   */
  private settleHold(plant: Plant, axis: Axis): void {
    const coil = param(this.taxon(plant).model, 'attachment.minPitchM');
    let waiting = false;
    axis.runs.forEach((run, k) => {
      if (run.status !== 'contacted') return;
      if (k < axis.runs.length - 1 || axis.lengthAt[Math.min(run.lastPoint, axis.alive - 1)]! - axis.lengthAt[Math.min(run.firstPoint, axis.alive - 1)]! >= coil) run.status = 'grasped';
      else waiting = true;
    });
    if (!waiting) this.newHolds.delete(axis.id);
  }

  // =========================================================================
  // Seasonal: what the start of a growing season sets going
  // =========================================================================
  private startSeason(plant: Plant, date: CalendarDate): void {
    plant.seasonStarted = date.year;
    const { model } = this.taxon(plant);
    const year = date.year;
    const season = year - plant.plantedYear;

    // last year's flower buds wake, each with its own day to open and to drop. Either window may run through the new
    // year; a petal fall whose first day is earlier in the year than the opening's is next year's, as for flowers along the shoots.
    const opening = param(model, 'phenology.flowerOpenDoy');
    const falling = param(model, 'phenology.petalFallDoy');
    const fallYear = falling[0] >= opening[0] ? year : year + 1;
    for (const b of this.liveBuds(plant)) {
      // a bud is dormant from the last day of leaf fall, which a leaf fall that runs through the new year may put after bud break
      if ((b.stage === 'dormant' || b.stage === 'initiated') && b.floweringYear === year) {
        b.stage = 'developing';
        b.developDay = this.day;
        b.openPlannedDay = this.calendar.dayOfYearDay(year, plant.rng.flower.int(...unrolled(this.calendar, opening, year)));
        b.spentPlannedDay = this.calendar.dayOfYearDay(fallYear, plant.rng.flower.int(...unrolled(this.calendar, falling, fallYear)));
      }
    }

    // further trunk stems start in the seasons the model gives them
    const starts = param(model, 'architecture.trunkStemStartYears');
    // stems of a plant that has since died and been replaced do not count
    const leaders = plant.axisIds.filter((id) => this.axes.get(id)!.role === 'leader' && this.axes.get(id)!.bornYear >= plant.plantedYear).length;
    // a plant whose stems are led from the stool has the stems its plan gives, and no others
    if (leaders > 0 && !plant.training.leads) {
      starts.forEach((s, i) => {
        if (i >= leaders && s === season) this.newTrunkStem(plant, i);
      });
    }

    // stubs left by a hard prune shoot again from just below the cut
    const stubs = plant.pendingRegrowth;
    plant.pendingRegrowth = [];
    for (const id of stubs) this.regrow(plant, this.axes.get(id)!);

    // buds left at nodes in earlier years break
    const due = plant.pendingLaterals.filter((b) => b.breakYear <= year);
    plant.pendingLaterals = plant.pendingLaterals.filter((b) => b.breakYear > year);
    for (const b of due) {
      const parent = this.axes.get(b.parentId)!;
      if (parent.removedDay !== null || b.pointIndex >= parent.alive) continue;
      const lat = this.newAxis(
        plant,
        'lateral',
        b.order,
        { axisId: parent.id, pointIndex: b.pointIndex },
        listAt(model, 'architecture.lateralLengthMByOrder', b.order - 1) * (1 + plant.rng.arch.range(-1, 1) * param(model, 'architecture.lateralLengthSpread')),
        listAt(model, 'extension.lateralMPerSeasonByOrder', b.order - 1),
      );
      lat.intent = b.intent;
      for (const e of b.avoid) lat.avoid.add(e);
      lat.tip = { state: 'at_node', nodeId: b.nodeId, came: null };
      this.appendPoint(plant, lat, parent.contact[b.pointIndex]!, parent.away[b.pointIndex]!);
      this.note('lateral_broke', plant, lat, `a bud at ${b.nodeId} on ${parent.id} broke into a lateral of order ${b.order}`);
    }

    const clear = param(model, 'organs.clearStemHeightM');
    const framework = (n: (typeof plant.leafNodes)[number]) => {
      const host = this.axes.get(n.axisId)!;
      if (host.removedDay !== null || n.pointIndex >= host.alive) return null;
      if (host.role !== 'leader' && host.role !== 'lateral') return null;
      return host.contact[n.pointIndex]!.z >= clear ? host : null;
    };

    // last year's leaf nodes may carry a spur from now on
    for (const n of plant.leafNodes) {
      if (n.year !== year - 1) continue;
      const host = n.taken ? null : framework(n);
      if (!host || !plant.rng.organ.chance(param(model, 'organs.spurChance'))) continue;
      n.taken = true;
      this.newSpur(plant, host, n.pointIndex, n.side);
    }

    // a share of older nodes, with or without a spur, throw a long whip this year
    const hosts = plant.leafNodes.filter((n) => n.year < year && framework(n));
    const count = Math.min(param(model, 'organs.whipsPerYearMax'), Math.round(hosts.length * param(model, 'organs.whipShareOfNodes')));
    const seasonDays = param(model, 'phenology.growthEndDoy') - param(model, 'phenology.budburstDoy');
    const thisYear = new Set<(typeof hosts)[number]>();
    for (let k = 0; k < count && hosts.length; k++) {
      const n = plant.rng.organ.pick(hosts);
      if (thisYear.has(n)) continue;
      thisYear.add(n);
      plant.pendingWhips.push({ hostId: n.axisId, pointIndex: n.pointIndex, startDay: this.day + Math.round(plant.rng.organ.range(0.06, 0.4) * seasonDays), planM: plant.rng.organ.range(...param(model, 'organs.whipLengthM')) });
    }

    // last, and drawing nothing from the plant's streams: side shoots that have had their time go, and new ones start
    this.sideShootSeason(plant, date);
  }

  // =========================================================================
  // Flowering side shoots
  // =========================================================================
  /** The numbers a taxon's flowering side shoots need, or null where its model gives none or says it makes none. */
  private sideShootRule(model: GrowthModel): { ageYears: number; perNode: number; lengthM: [number, number]; seasons: number; terminalShare: number } | null {
    const ageYears = known(model, 'sideShoots.bearingWoodAgeYears');
    const perM = known(model, 'sideShoots.perMetrePerYear');
    const lengthM = known(model, 'sideShoots.lengthM');
    const seasons = known(model, 'sideShoots.lifespanYears');
    const terminalShare = known(model, 'sideShoots.terminalFlowerShare');
    if (ageYears === null || perM === null || lengthM === null || seasons === null || terminalShare === null) return null;
    if (perM <= 0 || lengthM[1] <= 0) return null;
    // side shoots break from leaf nodes, so a rate for each metre of stem is a chance at each node
    return { ageYears, perNode: Math.min(1, perM * mid(param(model, 'organs.leafSpacingM'))), lengthM, seasons: Math.max(1, seasons), terminalShare };
  }

  /**
   * The leaf of a flowering side shoot: its own numbers where the model gives
   * them, the plant's ordinary leaf's where it does not. `seasons` null: the
   * shoot is in leaf along its whole length every year it lives.
   */
  private sideShootLeaf(model: GrowthModel): { spacingM: [number, number]; lengthM: [number, number]; perNode: number; seasons: number | null } {
    return {
      spacingM: known(model, 'organs.sideShootLeafSpacingM') ?? param(model, 'organs.leafSpacingM'),
      lengthM: known(model, 'organs.sideShootLeafLengthM') ?? param(model, 'organs.leafLengthM'),
      perNode: known(model, 'organs.sideShootLeavesPerNode') ?? param(model, 'organs.leavesPerNode'),
      seasons: known(model, 'organs.sideShootLeafLifespanYears'),
    };
  }

  /** How a side shoot that is already there grows on in a later year, or null where the model does not say that it does. */
  private sideShootGrowsOn(model: GrowthModel): { extensionM: [number, number]; maxLengthM: number } | null {
    const extensionM = known(model, 'sideShoots.extensionMPerYear');
    const maxLengthM = known(model, 'sideShoots.maxLengthM');
    if (extensionM === null || maxLengthM === null || extensionM[1] <= 0) return null;
    return { extensionM, maxLengthM };
  }

  /**
   * Once a stretch of framework stem is old enough it throws short shoots that
   * stand clear of the support, carry leaves and end in the inflorescence.
   * Each lives the seasons its model gives it and is then shed; while it lives,
   * the node that bears it bears no other.
   */
  private sideShootSeason(plant: Plant, date: CalendarDate): void {
    const { profile, model } = this.taxon(plant);
    const year = date.year;

    const rule = this.sideShootRule(model);
    // A side shoot a gardener shortened this past winter is not shed: it stands as a stub of the plant's own wood, and
    // this season's side shoot from that node breaks from the top of it (below). It lives, with the stubs it stands on,
    // as long as the shoot it bears.
    const kept = new Set<string>();
    if (rule) {
      for (const id of plant.axisIds) {
        const a = this.axes.get(id)!;
        if (a.role !== 'side_shoot' || a.removedDay !== null || a.shortenedYear !== year || a.alive < 1) continue;
        for (let s: Axis | undefined = a; s && s.role === 'side_shoot'; s = s.parent ? this.axes.get(s.parent.axisId) : undefined) {
          kept.add(s.id);
          s.lastYear = Math.max(s.lastYear ?? year, year + rule.seasons - 1);
        }
      }
    }
    // those whose last year is behind them are shed before growth starts, with their leaves and whatever fruit still hangs on them
    const old = plant.axisIds.map((id) => this.axes.get(id)!).filter((a) => a.role === 'side_shoot' && a.removedDay === null && !kept.has(a.id) && a.lastYear !== null && a.lastYear < year);
    if (old.length) {
      const fx: EventRecord['effects'] = { axesCut: 0, axesRemoved: 0, stemRemovedM: 0, floralBudsRemoved: 0, leafSitesRemoved: 0 };
      const cause = `shed:${year}`;
      const stats = this.yearStats.get(plant.id)!;
      const lostToPruning = stats.lost;
      for (const a of old) this.removeAxis(a, cause, fx);
      // what the plant sheds was not pruned off
      stats.lost = lostToPruning;
      for (const b of this.buds) if (b.plantId === plant.id && b.endedBy === cause) b.end = 'aborted';
      this.note('shed', plant, null, `${old.length} flowering side shoot${old.length === 1 ? '' : 's'} of ${profile.names.label} had lived out ${old.length === 1 ? 'its' : 'their'} time and ${old.length === 1 ? 'was' : 'were'} shed`);
    }

    if (!rule) return;
    const clear = param(model, 'organs.clearStemHeightM');
    const burst = param(model, 'phenology.budburstDoy');
    const end = param(model, 'phenology.growthEndDoy');
    const open0 = param(model, 'phenology.flowerOpenDoy')[0];
    // a shoot that is to flower this season has made its length by the time the first flowers open
    const share = open0 > burst && open0 <= end ? Math.max(0.05, smoothstep(burst, end, open0)) : 1;

    // those already there grow on, where the model says they do: so much in each later season, up to a length,
    // along the line they ended on and by the same day of the year as a new shoot makes its length
    const on = this.sideShootGrowsOn(model);
    if (on) {
      let grew = 0;
      for (const id of plant.axisIds) {
        const a = this.axes.get(id)!;
        if (a.role !== 'side_shoot' || a.removedDay !== null || a.alive < 2 || a.bornYear >= year || kept.has(a.id)) continue;
        const have = this.lengthOf(a);
        const more = Math.min(on.maxLengthM - have, this.at(plant, a.contact[0]!, SALT_DOES.sideShootGrowsOn + year).range(...on.extensionM));
        if (more <= 1e-6) continue;
        a.targetLengthM = have + more;
        a.plannedM = have + more;
        a.ratePerSeasonM = more / share;
        a.owedM = 0;
        // one that was shortened grows on from the bud below the cut, and what the cut took stays gone
        this.setAsideCut(plant, a, a.alive);
        a.tip = { state: 'free', dir: a.tip.state === 'free' ? a.tip.dir : this.tangent(a, a.alive - 1), grownM: 0, planM: more };
        grew++;
      }
      if (grew) this.note('side_shoots_grew_on', plant, null, `${grew} flowering side shoot${grew === 1 ? '' : 's'} of ${profile.names.label} from earlier years ${grew === 1 ? 'is' : 'are'} growing on, up to ${on.maxLengthM.toFixed(2)} m long`);
    }

    const spread = sideShootParam(model, 'sideShoots.breakSpreadDays');
    const doy = date.dayOfYear;
    let made = 0;
    let fromStubs = 0;
    for (const n of plant.leafNodes) {
      if (n.taken || year - n.year < rule.ageYears) continue;
      const host = this.axes.get(n.axisId)!;
      if (host.removedDay !== null || n.pointIndex >= host.alive) continue;
      if (host.role !== 'leader' && host.role !== 'lateral') continue;
      if (host.contact[n.pointIndex]!.z < clear) continue;
      // the shoot from this node breaks at the node, or from the top of the stub a gardener left of last year's
      let bearer = host;
      let at = n.pointIndex;
      if (n.sideShootId !== null) {
        const last = this.axes.get(n.sideShootId)!;
        // a stub of an earlier winter that bore nothing last season, on a plant whose stubs outlive a season, can bear again
        const bare = last.shortenedYear !== undefined && last.shortenedYear < year && !last.children.some((c) => this.axes.get(c)!.removedDay === null);
        if (last.removedDay === null && !kept.has(last.id) && !bare) continue;
        if (last.removedDay === null) {
          bearer = last;
          at = last.alive - 1;
        } else n.sideShootId = null;
      }
      const base = bearer.contact[at]!;
      const rng = this.at(plant, base, SALT.sideShoot + year);
      if (!rng.chance(rule.perNode)) continue;
      const planM = rng.range(...rule.lengthM);
      if (planM <= 0) continue;

      // its bud breaks on a day of its own, and it has made its length by the time the first flowers open
      const breaks = Math.round(rng.range(spread[0], spread[1]));
      const left = open0 > burst && open0 <= end ? Math.max(0.05, smoothstep(burst, end, open0) - smoothstep(burst, end, doy + breaks)) : share;
      const shoot = this.newAxis(plant, 'side_shoot', bearer.order + 1, { axisId: bearer.id, pointIndex: at }, planM, planM / left, { nextLeafM: rng.range(...this.sideShootLeaf(model).spacingM), leafSide: n.side });
      shoot.lastYear = year + rule.seasons - 1;
      shoot.breaksDay = this.day + breaks;
      shoot.plannedM = planM;
      n.sideShootId = shoot.id;
      // the stubs it stands on live as long as it does
      for (let s: Axis | undefined = bearer; s && s.role === 'side_shoot'; s = s.parent ? this.axes.get(s.parent.axisId) : undefined) s.lastYear = Math.max(s.lastYear ?? year, shoot.lastYear);
      const dir = this.sideShootHeading(plant, bearer, at, n, this.at(plant, base, SALT.sideShootStart + year));
      // It stands free of the support from its first point: no direction away from anything. That point is on the
      // surface of the stem that bears it, on the side it sets out to, not on the timber behind that stem (`base`,
      // where the bearer touches its support, is kept for the draws made from the place, so that they do not move).
      this.appendPoint(plant, shoot, this.onSurfaceOf(bearer, at, dir), ZERO);
      shoot.tip = { state: 'free', dir, grownM: 0, planM };
      made++;
      if (bearer !== host) fromStubs++;
    }
    if (made) this.note('side_shoots_broke', plant, null, `${made} flowering side shoot${made === 1 ? '' : 's'} broke from stems of ${profile.names.label} ${rule.ageYears} year${rule.ageYears === 1 ? '' : 's'} old or more${fromStubs ? `, ${fromStubs} of them from the tops of side shoots the gardener shortened last winter` : ''}`);
  }

  /**
   * Where a shoot setting out in `dir` from point `at` of a stem leaves it: on that stem's surface as it is now, round
   * from its centre towards `dir`. A stem's centre is one radius out from where it touches its support.
   */
  private onSurfaceOf(bearer: Axis, at: number, dir: Vec3): Vec3 {
    const r = bearer.radiusMm[at]! / 1000;
    const centre = addScaled(bearer.contact[at]!, bearer.away[at]!, r);
    const t = bearer.alive > 1 ? this.tangent(bearer, at) : UP;
    let out = addScaled(dir, t, -dot(dir, t));
    out = length(out) > 1e-6 ? normalize(out) : length(bearer.away[at]!) > 0.5 ? bearer.away[at]! : anyPerpendicular(t);
    // not below the ground, where a stem lies along it: round to the level of its centre instead
    if (centre.z + out.z * r < 0 && Math.hypot(out.x, out.y) > 1e-6) out = normalize({ x: out.x, y: out.y, z: 0 });
    // nor where that side of the stem lies against the wood (it heads into its support, or into a member beside it):
    // round towards the side away from the support until it is out
    const away = bearer.away[at]!;
    if (length(away) > 0.5) {
      for (const side of [out, add(out, away), add(scale(out, 0.3), away), away]) {
        const p = addScaled(centre, normalize(side), r);
        if (length(side) > 1e-6 && this.timber.depth(p) <= 5e-4) return p;
      }
    }
    return addScaled(centre, out, r);
  }

  /**
   * The direction a side shoot sets out in from point `at` of the stem that
   * bears it. Where round the stem it stands follows the turn of the leaves
   * from node to node: each pair a right angle from the last where leaves are
   * opposite, the taxon's divergence (or the generic one) where they stand
   * singly, and the two flanks of the stem in turn where that divergence is
   * half a turn (two ranks). A place on the side pressed against the support is folded round
   * to the open side: no shoot sets out into the timber. It leans forward
   * along the bearing stem at an angle the model gives as a range, and is
   * turned part of the way towards the direction a shoot of the plant seeks,
   * up and to the light. Everything is drawn from `rng`, a stream of the
   * place, so that nothing else on the plant moves.
   */
  private sideShootHeading(plant: Plant, bearer: Axis, at: number, n: Plant['leafNodes'][number], rng: Rng, towardsLight = true): Vec3 {
    const { model } = this.taxon(plant);
    const t = bearer.alive > 1 ? this.tangent(bearer, at) : UP;
    const away = bearer.away[at]!;
    const supported = length(away) > 0.5;
    // straight out from the stem: away from the support, or towards the sky off a stem in the air
    const toward = supported ? away : UP;
    let out = sub(toward, scale(t, dot(toward, t)));
    out = length(out) > 1e-6 ? normalize(out) : anyPerpendicular(t);
    const across = normalize(cross(t, out));
    // a stub's top bud is the next node up from the last: one more in the turn
    const ordinal = (n.ordinal ?? 0) + (bearer.role === 'side_shoot' ? 1 : 0);
    const deg = Math.PI / 180;
    // the leaf arrangement of the stem it stands on
    const opposite = (bearer.role === 'side_shoot' ? (known(model, 'organs.sideShootLeavesPerNode') ?? param(model, 'organs.leavesPerNode')) : param(model, 'organs.leavesPerNode')) >= 2;
    const divergence = sideShootParam(model, 'organs.alternateDivergenceDeg');
    // Leaves that stand singly and half a turn apart stand in two ranks, and the ranks are the two flanks of the stem as
    // it lies on its support: that is where the engine sets the leaves (`addLeafNode`), and a shoot breaks from the axil
    // of its leaf. Counted from straight out of the support, as a spiral is, half a turn put one rank on the open side
    // and the other against the timber, which was then folded round on to the first: every shoot of a two-ranked plant
    // set out in one plane, and off the top of a level member that plane is upright.
    const twoRanked = !opposite && Math.abs(divergence - 180) < 1e-9;
    const flank = (n.side === 1 ? 1 : -1) * (bearer.role === 'side_shoot' ? -1 : 1);
    const phi = opposite ? (ordinal % 2) * (Math.PI / 2) + (n.side === 1 ? Math.PI / 2 : -Math.PI / 2) : twoRanked ? flank * (Math.PI / 2) : ordinal * divergence * deg;
    let c = Math.cos(phi);
    const s = Math.sin(phi);
    // the side against the support is folded round to the open side
    if (supported) c = Math.max(Math.abs(c), CLEAR_OF_SUPPORT);
    const radial = normalize(add(scale(out, c), scale(across, s)));
    const [lo, hi] = sideShootParam(model, 'sideShoots.branchAngleDeg');
    const theta = rng.range(lo, hi) * deg;
    let dir = normalize(add(scale(t, Math.cos(theta)), scale(radial, Math.sin(theta))));
    // part of the way towards up and the light
    const k = sideShootParam(model, 'sideShoots.startTowardsLight');
    if (towardsLight && k > 0) dir = normalize(add(scale(dir, 1 - k), scale(seekDirection(this.lightFor(plant, bearer.contact[at]!), shootParam(model, 'tropism.lightShare')), k)));
    // and never into the timber
    if (supported && dot(dir, away) < CLEAR_OF_SUPPORT) dir = normalize(addScaled(dir, away, CLEAR_OF_SUPPORT - dot(dir, away)));
    return dir;
  }

  /**
   * Radius, mm, of a side shoot where `beyondM` more of it is still to grow:
   * as thick as the length it is to carry, so sturdier at the base than at
   * the tip. From the model's base diameter where it gives one (for a shoot
   * of the longest length it makes), and otherwise from the plant's own pipe
   * model. Never thinner than the tip of any of its shoots.
   */
  private sideShootRadiusMm(model: GrowthModel, beyondM: number): number {
    const tip = param(model, 'thickening.tipRadiusSquaredMm2');
    const base = known(model, 'sideShoots.baseDiameterMm');
    const longest = known(model, 'sideShoots.lengthM')?.[1] ?? 0;
    const perM = base !== null && longest > 0 ? Math.max(0, (base * base) / 4 - tip) / longest : param(model, 'thickening.radiusSquaredPerMetreMm2');
    return Math.sqrt(tip + perM * Math.max(0, beyondM));
  }

  /**
   * Leaves along a side shoot. They are renewed every year the shoot lives,
   * as a spur's are, unless the model gives a side shoot's leaf a lifespan;
   * they are of the form the model names for side shoots, and of that form's
   * own size and spacing where the model gives them.
   * No bud, spur or shoot of the plant's ordinary kinds forms at them.
   */
  private sideShootLeaves(plant: Plant, axis: Axis, i: number, seg: number): void {
    axis.sinceLeafM += seg;
    if (axis.sinceLeafM < axis.nextLeafM) return;
    const { model } = this.taxon(plant);
    const leaf = this.sideShootLeaf(model);
    const at = axis.contact[i]!;
    const rng = this.at(plant, at, SALT.sideShootLeaf);
    axis.sinceLeafM = 0;
    axis.nextLeafM = rng.range(...leaf.spacingM);
    axis.leafSide = axis.leafSide === 1 ? -1 : 1;
    const year = this.calendar.dateOf(this.day).year;
    const lastYear = leaf.seasons === null ? null : year + leaf.seasons - 1;
    const t = this.tangent(axis, i);
    let side = cross(t, UP);
    side = length(side) > 1e-6 ? scale(normalize(side), axis.leafSide) : v3(axis.leafSide, 0, 0);
    const form = model.names.sideShootLeafForm ?? model.names.leafForm;
    this.addLeaf(plant, axis, i, this.turnLeaf(plant, axis, i, normalize(add(add(scale(side, 0.75), scale(UP, 0.6)), scale(t, 0.3))), side), rng.range(...leaf.lengthM), year, lastYear, form);
    if (leaf.perNode >= 2) {
      this.addLeaf(plant, axis, i, this.turnLeaf(plant, axis, i, normalize(add(add(scale(side, -0.75), scale(UP, 0.6)), scale(t, 0.3))), side), rng.range(...leaf.lengthM), year, lastYear, form);
    }
  }

  /**
   * Flower buds at the ends of side shoots, formed on the day the plant's
   * other flower buds form and opening in its next flowering window. A bud is
   * the plant's own: it goes with its shoot, and with the stem that bears the
   * shoot, if either is cut before it opens. The chance that one forms is
   * scaled by the light the plant has (`light.floweringFactor`), as every
   * other flower's is.
   */
  private budsOnSideShoots(plant: Plant, date: CalendarDate): void {
    const { model } = this.taxon(plant);
    const rule = this.sideShootRule(model);
    if (!rule || rule.terminalShare <= 0) return;
    const year = date.year;
    const opening = param(model, 'phenology.flowerOpenDoy');
    const falling = param(model, 'phenology.petalFallDoy');
    const lasts = param(model, 'phenology.flowerLastsDays');
    // an opening date earlier in the year than today means next year, as for flowers along the shoots
    const openYear = opening[0] >= date.dayOfYear ? year : year + 1;
    const fallYear = falling[0] >= opening[0] ? openYear : openYear + 1;
    // a window that runs through the new year is counted on past the end of the year it begins in
    const [open0, open1] = unrolled(this.calendar, opening, openYear);
    const [fall0, fall1] = unrolled(this.calendar, falling, fallYear);
    const ramp = openYear - plant.plantedYear - param(model, 'flowering.competenceYears');
    if (ramp < 0) return;
    // light: 1 where the plant has as much as its profile asks for, less where it is shaded below that, as for the
    // flowers along the shoots and on spurs
    const chance = Math.min(1, rule.terminalShare * listAt(model, 'flowering.maturityRamp', ramp)) * this.light.floweringFactor(plant, date);
    const form = model.names.sideShootFlowerForm ?? model.names.flowerForm;
    // a plant that flowers in flushes opens its first flowers in the days of the first flush; any other, over the whole window
    const flush = known(model, 'flowering.firstFlushDays');
    const first0 = flush ? Math.min(open1, open0 + flush[0]) : open0;
    const first1 = flush ? Math.min(open1, open0 + flush[1]) : open1;
    let shoots = 0;
    let made = 0;
    for (const id of plant.axisIds) {
      const a = this.axes.get(id)!;
      // only a shoot that will still be there when its flower opens
      // (a stub a gardener left is the wood a shoot breaks from, and has no end to flower at)
      if (a.role !== 'side_shoot' || a.removedDay !== null || a.alive < 2 || (a.lastYear ?? year) < openYear || a.shortenedYear !== undefined) continue;
      shoots++;
      const rng = this.at(plant, a.contact[0]!, SALT.sideShootBud + year);
      if (!rng.chance(chance)) continue;
      const opens = this.calendar.dayOfYearDay(openYear, rng.int(first0, first1));
      const drops = lasts[1] > 0 ? opens + rng.int(lasts[0], lasts[1]) : this.calendar.dayOfYearDay(fallYear, rng.int(fall0, fall1));
      this.newBud(plant, a, null, 'developing', openYear, Math.max(this.day, opens - 30), opens, Math.max(opens + 1, drops), { lengthM: rng.range(...param(model, 'organs.racemeLengthM')), form });
      made++;
    }
    if (!shoots) return;
    this.yearStats.get(plant.id)!.initiated += made;
    this.note('floral_initiated', plant, null, `${made} flower bud${made === 1 ? '' : 's'} formed at the ends of ${shoots} flowering side shoot${shoots === 1 ? '' : 's'}, to open from ${this.calendar.dateOf(this.calendar.dayOfYearDay(openYear, open0)).iso}`);
  }

  private newSpur(plant: Plant, host: Axis, i: number, side: 1 | -1): Axis {
    const { model } = this.taxon(plant);
    const len = plant.rng.organ.range(...param(model, 'organs.spurLengthM'));
    const t = this.tangent(host, i);
    const up = length(host.away[i]!) > 0.5 ? host.away[i]! : UP;
    let out = cross(t, up);
    out = length(out) > 1e-6 ? scale(normalize(out), side) : v3(side, 0, 0);
    const base = host.contact[i]!;
    // off the side of the member, then down, so that what it bears hangs clear
    const elbow = add(base, add(scale(out, len * 0.75), scale(up, 0.03)));
    const end = add(elbow, add(scale(out, len * 0.15), scale(UP, -len * 0.45)));
    const spur = this.newAxis(plant, 'spur', host.order + 1, { axisId: host.id, pointIndex: i }, len, 0);
    this.appendPoint(plant, spur, base, host.away[i]!);
    for (const f of [1 / 3, 2 / 3, 1]) {
      const a = (1 - f) * (1 - f);
      const b = 2 * f * (1 - f);
      const c = f * f;
      this.appendPoint(plant, spur, add(add(scale(base, a), scale(elbow, b)), scale(end, c)), ZERO);
    }
    spur.tip = { state: 'stopped', reason: 'a spur stays short' };
    this.spurLeaves(plant, spur, this.calendar.dateOf(this.day).year);
    return spur;
  }

  /** A spur carries a few leaves every year from now on. */
  private spurLeaves(plant: Plant, spur: Axis, fromYear: number): void {
    const { model } = this.taxon(plant);
    const n = plant.rng.organ.int(...param(model, 'organs.spurLeafCount'));
    const form = model.names.spurLeafForm ?? model.names.leafForm;
    // a spur's leaf has a length of its own where the model gives one; either way it is one draw from the organ stream
    const own = known(model, 'organs.spurLeafLengthM');
    for (let k = 0; k < n; k++) {
      // a spur's leaves stand in a tuft at its end, in no ranks: each is turned to the open and the light from where it is drawn
      const dir = this.turnLeaf(plant, spur, 0, normalize(v3(plant.rng.organ.range(-0.8, 0.8), plant.rng.organ.range(-0.8, 0.8), plant.rng.organ.range(0.45, 1))), null);
      this.addLeaf(plant, spur, 0, dir, own ? plant.rng.organ.range(...own) : plant.rng.organ.range(...param(model, 'organs.leafLengthM')) * SPUR_LEAF_OF_SHOOT_LEAF, fromYear, null, form);
    }
  }

  private startWhip(plant: Plant, hostId: string, i: number, planM: number): void {
    const host = this.axes.get(hostId)!;
    if (host.removedDay !== null || i >= host.alive) return;
    const { model } = this.taxon(plant);
    const whip = this.newAxis(plant, 'whip', host.order + 1, { axisId: host.id, pointIndex: i }, planM, param(model, 'extension.whipMPerSeason'));
    // Three draws from the organ stream, as there always were, so that the rest of the plant's organs stay as they
    // were. They no longer set the heading: that was out from the support with an extra pull upwards, which off the top
    // of a level member pointed every whip nearly straight up. A whip now leaves its stem from the axil of the leaf at
    // its node, as a side shoot does (sideShootHeading), drawn from where it stands.
    const r = plant.rng.organ;
    r.range(0.6, 1);
    r.range(-0.6, 0.6);
    r.range(-0.6, 0.6);
    const base = host.contact[i]!;
    const node = plant.leafNodes.find((ln) => ln.axisId === host.id && ln.pointIndex === i) ?? { axisId: host.id, pointIndex: i, year: 0, side: 1 as const, taken: true, sideShootId: null, ordinal: 0 };
    // (not turned towards up and the light at the start, as a flowering side shoot is: a searcher's own tropism does that as it grows)
    const dir = this.sideShootHeading(plant, host, i, node, this.at(plant, base, SALT.whipStart + this.calendar.dateOf(this.day).year), false);
    this.appendPoint(plant, whip, host.contact[i]!, host.away[i]!);
    whip.tip = { state: 'free', dir, grownM: 0, planM };
  }

  // =========================================================================
  // Seasonal: flower buds
  // =========================================================================
  /**
   * Which of the plant's own wood flowers decides everything that follows, so
   * each class has its own rule and none borrows another's.
   */
  private initiateFloralBuds(plant: Plant, date: CalendarDate): void {
    const { profile, model } = this.taxon(plant);
    const wood = profile.flowering.wood.value;
    // old-wood flowering comes in two kinds: on spurs, or along last summer's shoots once they have ripened
    if (wood === 'previous_season') {
      if (param(model, 'organs.spurChance') > 0) this.budsOnOldWood(plant, date);
      else this.budsAlongShoots(plant, date, true);
    } else if (wood === 'current_season') this.budsAlongShoots(plant, date, false);
    // a first flush from last year's stems, carried on by the growth of the year
    else if (wood === 'both') this.budsAlongShoots(plant, date, false, true);
    else if (date.year === plant.plantedYear) {
      this.note('not_modelled', plant, null, `no flowers are modelled for ${profile.names.label}: which of its wood flowers is not established`);
    }
    // a plant whose flowering wood is not known flowers nowhere, its side shoots included
    if (wood !== null) this.budsOnSideShoots(plant, date);
  }

  /**
   * Flowers that form along the shoots made this year.
   *
   * Current-season flowering opens them the same season, so a hard prune in
   * late winter costs nothing and a cut in early summer takes the flowers with
   * the shoots. Old-wood flowering without spurs (`ripened`) forms them in the
   * same way but opens them only after the growing season, in winter or the
   * following spring, by which time the wood that bears them is last year's:
   * a cut between forming and opening removes the whole display.
   *
   * A plant that flowers on both (`firstFlush`) also flowers from the nodes of
   * last year's stems that are still there, and those open first: a winter cut
   * costs it the early flowers and leaves the later ones.
   */
  private budsAlongShoots(plant: Plant, date: CalendarDate, ripened: boolean, firstFlush = false): void {
    const { model } = this.taxon(plant);
    const year = date.year;
    const opening = param(model, 'phenology.flowerOpenDoy');
    const falling = param(model, 'phenology.petalFallDoy');
    // an opening date earlier in the year than today means next year; a fall date earlier than the opening means the year after it
    const openYear = opening[0] >= date.dayOfYear ? year : year + 1;
    const fallYear = falling[0] >= opening[0] ? openYear : openYear + 1;
    // a window that runs through the new year is counted on past the end of the year it begins in
    const [open0, open1] = unrolled(this.calendar, opening, openYear);
    const [fall0, fall1] = unrolled(this.calendar, falling, fallYear);
    const lasts = param(model, 'phenology.flowerLastsDays');
    const ramp = year - plant.plantedYear - param(model, 'flowering.competenceYears');
    if (ramp < 0) return;
    const chance = Math.min(1, param(model, 'flowering.currentSeasonFlowersPerM') * listAt(model, 'flowering.maturityRamp', ramp) * mid(param(model, 'organs.leafSpacingM'))) * this.light.floweringFactor(plant, date);
    const minShoot = param(model, 'flowering.currentSeasonMinShootM');
    const jan1 = this.calendar.dayOfYearDay(year, 1);
    // how much of each axis was laid down this year
    const grown = new Map<string, number>();
    for (const id of plant.axisIds) {
      const a = this.axes.get(id)!;
      if (a.removedDay !== null || a.role === 'spur' || a.role === 'side_shoot' || a.alive < 2) continue;
      let first = a.alive;
      while (first > 0 && a.bornDayAt[first - 1]! >= jan1) first--;
      if (first < a.alive) grown.set(a.id, a.lengthAt[a.alive - 1]! - a.lengthAt[Math.max(0, first - 1)]!);
    }
    let made = 0;
    let early = 0;
    // where both kinds of wood flower, the old wood has the first third of the season and the new growth the rest
    const split = firstFlush ? open0 + Math.round((open1 - open0) / 3) : open0;
    for (const n of plant.leafNodes) {
      const old = firstFlush && n.year === year - 1;
      if (n.year !== year && !old) continue;
      const a = this.axes.get(n.axisId)!;
      const flowers = plant.rng.flower.chance(chance);
      if (!flowers || a.removedDay !== null || a.role === 'spur' || n.pointIndex >= a.alive) continue;
      if (!old && (grown.get(a.id) ?? 0) < minShoot) continue;
      if (old) early++;
      const opens = this.calendar.dayOfYearDay(openYear, old ? plant.rng.flower.int(open0, split) : plant.rng.flower.int(split, open1));
      // either each flower lasts its own few weeks, or the whole display falls together
      const drops = lasts[1] > 0 ? opens + plant.rng.flower.int(lasts[0], lasts[1]) : this.calendar.dayOfYearDay(fallYear, plant.rng.flower.int(fall0, fall1));
      // buds show for about a month before they open, or from now if that is sooner
      this.newBud(plant, a, n.pointIndex, 'developing', openYear, Math.max(this.day, opens - 30), opens, Math.max(opens + 1, drops), { form: old ? (model.names.firstFlushFlowerForm ?? model.names.flowerForm) : model.names.flowerForm });
      made++;
    }
    this.yearStats.get(plant.id)!.initiated += made;
    // growth made from now on forms buds as well
    const sameYear = openYear === year;
    const leadDays = sameYear ? Math.max(0, open0 - date.dayOfYear) : 0;
    plant.budding = {
      untilDay: sameYear ? this.calendar.dayOfYearDay(year, open1) - leadDays : this.calendar.dayOf(`${year}-12-31`),
      jan1Day: jan1,
      chance,
      minShootM: minShoot,
      openYear,
      fallYear,
      firstOpenDoy: split,
      lastOpenDoy: open1,
      leadDays,
      sameYear,
    };
    const where = firstFlush ? `${early} on last year's stems for the first flush and ${made - early} on this year's growth` : `on this year's growth`;
    this.note('floral_initiated', plant, null, `${made} flower bud${made === 1 ? '' : 's'} formed ${where} (${[...grown.values()].filter((g) => g >= minShoot).length} shoots long enough to flower); growth made from now on will form more${ripened ? `, to open from ${this.calendar.dateOf(this.calendar.dayOfYearDay(openYear, open0)).iso}: any cut before then takes them` : ''}`);
  }

  /**
   * A node made after the year's buds formed. It may carry a flower too, which
   * opens no sooner after the node appears than the first flowers of the year
   * opened after the first buds formed.
   */
  private lateBud(plant: Plant, axis: Axis, pointIndex: number): void {
    const f = plant.budding;
    if (!f || this.day > f.untilDay || axis.role === 'spur') return;
    if (!plant.rng.flower.chance(f.chance)) return;
    let first = axis.alive;
    while (first > 0 && axis.bornDayAt[first - 1]! >= f.jan1Day) first--;
    if (first >= axis.alive || axis.lengthAt[axis.alive - 1]! - axis.lengthAt[Math.max(0, first - 1)]! < f.minShootM) return;
    // today as a day of the year the buds formed in, counted on past its end where the opening window runs through the new year
    const from = f.sameYear ? Math.max(f.firstOpenDoy, this.day - f.jan1Day + 1 + f.leadDays) : f.firstOpenDoy;
    if (from > f.lastOpenDoy) return;
    const { model } = this.taxon(plant);
    const lasts = param(model, 'phenology.flowerLastsDays');
    const [fall0, fall1] = unrolled(this.calendar, param(model, 'phenology.petalFallDoy'), f.fallYear);
    const opens = this.calendar.dayOfYearDay(f.openYear, plant.rng.flower.int(from, f.lastOpenDoy));
    const drops = lasts[1] > 0 ? opens + plant.rng.flower.int(lasts[0], lasts[1]) : this.calendar.dayOfYearDay(f.fallYear, plant.rng.flower.int(fall0, fall1));
    this.newBud(plant, axis, pointIndex, 'developing', f.openYear, Math.max(this.day, opens - 30), opens, Math.max(opens + 1, drops), { form: model.names.flowerForm });
    this.yearStats.get(plant.id)!.initiated++;
  }

  /**
   * `given.lengthM` fixes the length of the inflorescence; left out, it is
   * drawn from the plant's flower stream as it always was. `given.id` names
   * the bud; left out, it takes the next number, which stems share. A flower
   * that follows another is named after it, so that flowering again changes
   * no other name in the run.
   */
  private newBud(plant: Plant, bearer: Axis, pointIndex: number | null, stage: FloralBud['stage'], floweringYear: number, developDay: number, openPlannedDay: number, spentPlannedDay: number, given: { lengthM?: number; form?: string | undefined; id?: string; flush?: number } = {}): FloralBud {
    const { model } = this.taxon(plant);
    const bud: FloralBud = {
      id: given.id ?? `${plant.id}/bud${this.serial++}`,
      plantId: plant.id,
      axisId: bearer.id,
      pointIndex,
      fate: 'floral',
      stage,
      end: null,
      initiatedDay: this.day,
      floweringYear,
      openDay: null,
      spentDay: null,
      endedDay: null,
      endedBy: null,
      position: null,
      direction: null,
      lengthM: given.lengthM ?? plant.rng.flower.range(...param(model, 'organs.racemeLengthM')),
      developDay,
      openPlannedDay,
      spentPlannedDay,
    };
    if (given.form !== undefined) bud.form = given.form;
    if (given.flush !== undefined) bud.flush = given.flush;
    this.buds.push(bud);
    const list = this.budsByAxis.get(bearer.id);
    if (list) list.push(bud);
    else this.budsByAxis.set(bearer.id, [bud]);
    return bud;
  }

  /**
   * Old-wood flowering on spurs (wisteria): a flower bud forms in late summer
   * on short wood, and must survive on it until spring.
   */
  private budsOnOldWood(plant: Plant, date: CalendarDate): void {
    const { model } = this.taxon(plant);
    const year = date.year;
    const ramp = year + 1 - plant.plantedYear - param(model, 'flowering.competenceYears');
    if (ramp < 0) return;
    const pruned = plant.summerPrunedYear === year;
    const chance = listAt(model, 'flowering.maturityRamp', ramp) * param(model, 'flowering.spurFloralChance') * (pruned ? 1 : param(model, 'flowering.unprunedFactor')) * this.light.floweringFactor(plant, date);
    let made = 0;
    let sites = 0;
    for (const id of plant.axisIds) {
      const a = this.axes.get(id)!;
      if (a.removedDay !== null) continue;
      // a flower bud needs short wood to sit on: a spur, or a shoot cut back this summer
      if (!(a.role === 'spur' || (a.role === 'whip' && a.summerPrunedYear === year))) continue;
      sites++;
      if (!plant.rng.flower.chance(chance)) continue;
      this.newBud(plant, a, null, 'initiated', year + 1, -1, -1, -1, { form: model.names.flowerForm });
      made++;
    }
    this.yearStats.get(plant.id)!.initiated += made;
    this.note('floral_initiated', plant, null, `${made} flower bud${made === 1 ? '' : 's'} formed on ${sites} spur${sites === 1 ? '' : 's'} and cut-back shoots for ${year + 1}${pruned ? '' : '; no summer pruning this year, so fewer than there could have been'}`);
  }

  private flowerDay(plant: Plant, date: CalendarDate): void {
    let opened = 0;
    for (const b of this.buds) {
      if (b.plantId !== plant.id || b.end !== null || b.stage === 'spent' || b.openPlannedDay < 0) continue;
      if (b.stage === 'developing' && this.day >= b.openPlannedDay) {
        const bearer = this.axes.get(b.axisId)!;
        b.stage = 'open';
        b.openDay = this.day;
        // a spur's raceme hangs from the end of the spur, wherever pruning has left that end;
        // a flower on the year's growth stands at its own node
        b.position = bearer.contact[b.pointIndex === null ? bearer.alive - 1 : b.pointIndex]!;
        b.openedAt = b.position;
        b.direction = this.heldDirection(plant, this.taxon(plant).model.names.flowerHeld, bearer, b.pointIndex);
        opened++;
      } else if (b.stage === 'open' && this.day >= b.spentPlannedDay) {
        b.stage = 'spent';
        b.spentDay = this.day;
        this.setFruit(plant, b, date);
        const again = this.repeatRule(this.taxon(plant).model);
        if (again) this.flowerAgain(plant, b, again, this.day, again.waitDays);
      }
    }
    if (opened) this.yearStats.get(plant.id)!.opened += opened;
  }

  // =========================================================================
  // Seasonal: flowering again
  // =========================================================================
  /** The numbers flowering again needs, or null where the model leaves any of them unknown or says the plant flowers once. */
  private repeatRule(model: GrowthModel): { max: number; share: number; waitDays: [number, number]; deadheadedDays: [number, number] | null } | null {
    const max = known(model, 'flowering.repeatMaxPerSeason');
    const share = known(model, 'flowering.repeatShare');
    const waitDays = known(model, 'flowering.repeatIntervalDays');
    if (!max || !share || !waitDays) return null;
    return { max, share, waitDays, deadheadedDays: known(model, 'flowering.repeatIntervalDeadheadedDays') };
  }

  /**
   * A flower that has gone over may be followed by another at the same place:
   * at its node on a shoot, or at the end of its flowering side shoot. A
   * spur's flower is not followed, nor one on short wood left by pruning.
   *
   * The next one opens `waitDays` after `fromDay`: the day the flower went
   * over or, with the shorter wait a model may give for it, the day a
   * gardener took the spent head off. It is a flower like the first: a bud of
   * the plant's own, on its own wood, lost if that wood is cut before it
   * opens. It opens only inside the flowering window of the season its
   * predecessor belonged to, and a place flowers again no more often in a
   * season than the model allows.
   *
   * Decided from the place and from none of the plant's streams, and with
   * the same numbers whoever asks: deadheading brings a flower forward, or
   * lets one in that would have come too late, and never rolls the dice again.
   * True where a flower was set going or brought forward.
   */
  private flowerAgain(plant: Plant, spent: FloralBud, rule: { max: number; share: number }, fromDay: number, waitDays: readonly [number, number]): boolean {
    if (spent.openDay === null || spent.spentDay === null || !spent.position) return false;
    const bearer = this.axes.get(spent.axisId)!;
    if (bearer.role === 'spur' || (spent.pointIndex === null && bearer.role !== 'side_shoot')) return false;
    if (bearer.removedDay !== null || spent.cutOff || (spent.pointIndex !== null && spent.pointIndex >= bearer.alive)) return false;
    const nth = (spent.flush ?? 0) + 1;
    if (nth > rule.max) return false;
    const { model } = this.taxon(plant);
    const rng = this.at(plant, spent.openedAt ?? spent.position, SALT_DOES.repeat + spent.floweringYear + 7919 * nth);
    if (!rng.chance(rule.share)) return false;
    const opens = fromDay + rng.int(waitDays[0], waitDays[1]);
    if (opens > windowFrom(this.calendar, param(model, 'phenology.flowerOpenDoy'), spent.floweringYear)[1]) return false;

    const next = spent.followedBy === undefined ? undefined : this.budsByAxis.get(spent.axisId)?.find((b) => b.id === spent.followedBy);
    if (next) {
      // already on its way: it can only be brought forward, and only while it has not opened
      if (next.end !== null || next.stage !== 'developing' || opens >= next.openPlannedDay) return false;
      next.spentPlannedDay -= next.openPlannedDay - opens;
      next.openPlannedDay = opens;
      next.developDay = Math.min(next.developDay, Math.max(this.day, opens - 30));
      return true;
    }
    // it lasts as long as a flower of this plant lasts or, where the model has the whole display fall together, as long as the one before it did
    const lasts = param(model, 'phenology.flowerLastsDays');
    const days = lasts[1] > 0 ? rng.int(lasts[0], lasts[1]) : spent.spentDay - spent.openDay;
    const made = this.newBud(plant, bearer, spent.pointIndex, 'developing', spent.floweringYear, Math.max(this.day, opens - 30), opens, opens + Math.max(1, days), { lengthM: rng.range(...param(model, 'organs.racemeLengthM')), form: spent.form, id: `${spent.id}+`, flush: nth });
    spent.followedBy = made.id;
    this.yearStats.get(plant.id)!.initiated++;
    return true;
  }

  /**
   * Deadheading. The spent flowers come off, each with the fruit that had
   * begun to form behind it, and the places that can flower again do so
   * sooner. A spent flower is there to take off while its fruit is still
   * unripe, or while the season it flowered in lasts.
   *
   * Acted on only for a plant whose model says how soon it flowers again
   * after it (`flowering.repeatIntervalDeadheadedDays`). Null for any other:
   * the event is then recorded without effect, as it always was.
   */
  private deadhead(plant: Plant, e: GardenerEvent): string | null {
    const { model } = this.taxon(plant);
    const rule = this.repeatRule(model);
    if (!rule || !rule.deadheadedDays) return null;
    const opening = param(model, 'phenology.flowerOpenDoy');
    let heads = 0;
    let fruit = 0;
    let sooner = 0;
    for (const b of [...this.buds]) {
      if (b.plantId !== plant.id || b.stage !== 'spent' || b.end !== null || b.deadheadedBy !== undefined) continue;
      const young = b.fruitId === undefined ? undefined : this.fruitsByAxis.get(b.axisId)?.find((f) => f.id === b.fruitId && f.removedDay === null && this.day < f.ripen[0]);
      if (!young && this.day > windowFrom(this.calendar, opening, b.floweringYear)[1]) continue;
      b.deadheadedBy = e.id;
      heads++;
      if (young) {
        young.removedDay = this.day;
        young.removedBy = e.id;
        fruit++;
      }
      if (this.flowerAgain(plant, b, rule, this.day, rule.deadheadedDays)) sooner++;
    }
    if (!heads) return 'nothing to take off: no spent flowers on the plant';
    return `deadheaded: ${heads} spent flower${heads === 1 ? '' : 's'} taken off${fruit ? `, ${fruit} of them with unripe fruit behind` : ''}; ${sooner} place${sooner === 1 ? '' : 's'} will flower again sooner for it`;
  }

  /**
   * The direction an inflorescence or a fruit is held in from its place on a
   * stem: `pointIndex` null means the end of the stem. Null where it hangs, or
   * where the model does not say how it is held.
   */
  private heldDirection(plant: Plant, held: OrganHeld | undefined, bearer: Axis, pointIndex: number | null): Vec3 | null {
    if (held === undefined || held === 'hanging') return null;
    const i = pointIndex === null ? bearer.alive - 1 : pointIndex;
    const t = this.tangent(bearer, i);
    const away = bearer.away[i]!;
    const supported = length(away) > 0.5;
    if (held === 'upright') return normalize(add(UP, scale(supported ? away : ZERO, 0.25)));
    // facing out: at the end of a shoot it carries on the shoot's own line
    if (pointIndex === null) return t;
    // at a node, away from the support; on a shoot in the air, square off it to one side or the other, level, so that a
    // shoot that arches over does not turn its flowers to the ground
    const level = cross(t, UP);
    const square = length(level) > 1e-6 ? normalize(level) : anyPerpendicular(t);
    // (which side is drawn from the foot of the stem and the point's number, not from where the point is: a shoot in
    // the air moves as it grows, and a flower and the fruit that follows it must face the same way)
    // On the underside of a member the way away from it is down: a flower there turns out level, to the side it faces,
    // and does not hang (a stem that passes under a member on its way round it is held there).
    const flat = { x: away.x, y: away.y, z: 0 };
    const outward = away.z < 0 ? (length(flat) > 1e-6 ? normalize(flat) : square) : away;
    const out = supported ? outward : scale(square, this.at(plant, bearer.contact[0]!, SALT.held + 7919 * i).sign());
    return normalize(add(out, scale(UP, 0.35)));
  }

  // =========================================================================
  // Seasonal: fruit
  // =========================================================================
  /** The numbers fruit needs, or null where the model leaves any of them unknown or says that nothing sets. */
  private fruitRule(model: GrowthModel): { setShare: number; lengthM: [number, number]; swellDays: [number, number]; ripenDoy: [number, number]; fallDoy: [number, number] } | null {
    const setShare = known(model, 'fruit.setShare');
    const lengthM = known(model, 'fruit.lengthM');
    const swellDays = known(model, 'fruit.swellDays');
    const ripenDoy = known(model, 'fruit.ripenDoy');
    const fallDoy = known(model, 'fruit.fallDoy');
    if (!setShare || !lengthM || !swellDays || !ripenDoy || !fallDoy) return null;
    return { setShare, lengthM, swellDays, ripenDoy, fallDoy };
  }

  /**
   * A flower that has gone over on the plant may set. Fruit never comes from
   * the calendar: it needs a flower that formed, opened and was still on its
   * wood when its petals fell. What sets then swells, ripens in the taxon's
   * ripening window and falls in its fall window, unless its stem is cut first.
   */
  private setFruit(plant: Plant, bud: FloralBud, date: CalendarDate): void {
    const { model } = this.taxon(plant);
    const rule = this.fruitRule(model);
    if (!rule || !bud.position) return;
    const rng = this.at(plant, bud.position, SALT.fruit + bud.floweringYear);
    if (!rng.chance(rule.setShare)) return;
    const bearer = this.axes.get(bud.axisId)!;
    const cal = this.calendar;
    const full = this.day + Math.max(1, rng.int(...rule.swellDays));
    // ripening: the first window that is still open once the fruit is full grown. It may run through the new year.
    const [r0, r1] = nextWindow(cal, rule.ripenDoy, full);
    const w0 = Math.max(full, r0);
    const w1 = Math.max(w0 + 1, r1);
    const ripens = rng.int(w0, w1 - 1);
    const ripe = rng.int(ripens + 1, w1);
    // falling: a day in the first window after that
    const [f0, f1] = nextWindow(cal, rule.fallDoy, ripe);
    const falls = rng.int(Math.max(ripe + 1, f0), Math.max(ripe + 1, f1));
    const fruit: FruitSite = {
      // numbered apart from stems and buds, so that fruit setting changes no other name in the run
      id: `${plant.id}/fruit${this.fruits.length}`,
      plantId: plant.id,
      axisId: bearer.id,
      pointIndex: bud.pointIndex === null ? bearer.alive - 1 : bud.pointIndex,
      position: bud.position,
      direction: this.heldDirection(plant, model.names.fruitHeld, bearer, bud.pointIndex),
      lengthM: rng.range(...rule.lengthM),
      year: date.year,
      swell: [this.day, full],
      ripen: [ripens, ripe],
      fallPlannedDay: falls,
      removedDay: null,
      removedBy: null,
    };
    if (model.names.fruitForm !== undefined) fruit.form = model.names.fruitForm;
    bud.fruitId = fruit.id;
    this.fruits.push(fruit);
    const onAxis = this.fruitsByAxis.get(bearer.id);
    if (onAxis) onAxis.push(fruit);
    else this.fruitsByAxis.set(bearer.id, [fruit]);
    const onPlant = this.hanging.get(plant.id);
    if (onPlant) onPlant.push(fruit);
    else this.hanging.set(plant.id, [fruit]);
    this.yearStats.get(plant.id)!.fruits++;
  }

  /** Fruit whose day has come falls; what a cut has already taken is forgotten. */
  private fruitDay(plant: Plant): void {
    const list = this.hanging.get(plant.id);
    if (!list || !list.length) return;
    let gone = false;
    for (const f of list) {
      if (f.removedDay === null && this.day >= f.fallPlannedDay) {
        f.removedDay = this.day;
        f.removedBy = 'fell';
      }
      if (f.removedDay !== null) gone = true;
    }
    if (gone) this.hanging.set(plant.id, list.filter((f) => f.removedDay === null));
  }

  // =========================================================================
  // Management: gardener events
  // =========================================================================
  private record(e: { id: string; date: string; type: GardenerEventType; plantId: string; author?: string; reason?: string }, date: CalendarDate, outcome: string, modelled: boolean, effects?: EventRecord['effects']): EventRecord {
    return {
      eventId: e.id,
      day: this.day,
      date: date.iso,
      type: e.type,
      plantId: e.plantId,
      author: e.author ?? null,
      reason: e.reason ?? null,
      outcome,
      effects: effects ?? { axesCut: 0, axesRemoved: 0, stemRemovedM: 0, floralBudsRemoved: 0, leafSitesRemoved: 0 },
      modelled,
    };
  }

  /**
   * A gardener's event; then, where the run has joins and the event cut or removed stem, whatever that left with no
   * way down to roots goes too (`sweep`): a stem that lived on through a join whose partner has since gone.
   */
  private applyEvent(e: GardenerEvent, date: CalendarDate): void {
    const before = this.removals;
    this.applyGardenerEvent(e, date);
    if (this.removals === before || !this.joins.joins.length) return;
    const fx: EventRecord['effects'] = { axesCut: 0, axesRemoved: 0, stemRemovedM: 0, floralBudsRemoved: 0, leafSitesRemoved: 0 };
    const gone = this.sweep(e.id, fx);
    const plant = this.plants.get(e.plantId);
    if (gone.length && plant) this.note('stopped', plant, null, `${gone.length} stem${gone.length === 1 ? '' : 's'} left with no way down to roots by ${e.id} went with it: ${gone.join(', ')} (${fx.stemRemovedM.toFixed(1)} m)`);
  }

  private applyGardenerEvent(e: GardenerEvent, date: CalendarDate): void {
    if (e.type === 'bind' || e.type === 'loosen_tie') {
      this.joinEvent(e, date);
      return;
    }
    const plant = this.plants.get(e.plantId);
    if (plant && (e.type === 'annual_replant' || e.type === 'replace_failed_perennial')) {
      this.replant(plant, e, date);
      return;
    }
    if (!plant || plant.status !== 'alive') {
      this.events.push(this.record(e, date, `nothing done: there is no living plant "${e.plantId}" on this date`, true));
      return;
    }
    const { model } = this.taxon(plant);
    const fx: EventRecord['effects'] = { axesCut: 0, axesRemoved: 0, stemRemovedM: 0, floralBudsRemoved: 0, leafSitesRemoved: 0 };
    const spacing = mid(param(model, 'organs.leafSpacingM'));

    // deadheading acts on a plant whose model says what follows it; for any other it falls through and is recorded only
    if (e.type === 'deadhead_or_select_flowers') {
      const outcome = this.deadhead(plant, e);
      if (outcome !== null) {
        this.events.push(this.record(e, date, outcome, true, fx));
        return;
      }
    }

    switch (e.type) {
      case 'train_leader': {
        const along = e.train?.along ?? plant.training.along;
        const offFaceM = e.train?.offFaceM ?? plant.training.offFaceM;
        const faceTo = e.train?.faceToward ?? plant.training.faceToward;
        const plan: TrainingPlan = { extent: e.train?.extent ?? plant.training.extent, stemsLedUp: e.train?.stemsLedUp ?? plant.training.stemsLedUp, ...(along ? { along } : {}), ...(offFaceM ? { offFaceM } : {}), ...(faceTo ? { faceToward: faceTo } : {}), ...(plant.training.leads ? { leads: plant.training.leads } : {}) };
        plant.training = { tieToTimber: e.tieToTimber, by: e.tieToTimber ? e.id : null, ...plan };
        let resumed = 0;
        if (e.tieToTimber) {
          // shoots that had stopped for want of a hold can be led on now
          for (const id of plant.axisIds) {
            const a = this.axes.get(id)!;
            // one that has been cut since it stopped is not where it was, and grows on only as new shoots
            if (a.removedDay === null && a.tip.state === 'stopped' && a.tip.retry && a.alive === a.contact.length) {
              a.tip = { state: 'at_node', nodeId: a.tip.retry.nodeId, came: a.tip.retry.came };
              resumed++;
            }
          }
        }
        // stems stopped under a height that the plan no longer holds the plant below go on from where they stand
        let released = 0;
        if (e.train?.extent) {
          const hold = this.heldAt(plant);
          for (const id of plant.axisIds) {
            const a = this.axes.get(id)!;
            // one that has been cut since it was stopped is not where it was
            if (a.removedDay !== null || a.tip.state !== 'stopped' || !a.tip.held || a.alive !== a.contact.length) continue;
            if (hold !== null && a.contact[a.alive - 1]!.z + STEP >= hold) continue;
            a.tip = a.tip.held;
            released++;
          }
        }
        const how = e.tieToTimber ? `from now on, framework growth is tied in along the timber as it extends${resumed ? `; ${resumed} stalled shoot${resumed === 1 ? '' : 's'} led on` : ''}` : 'tying-in stopped: the plant is left to find its own hold';
        const far = e.train?.extent ? `; ${plan.extent.to === 'height' ? `its framework is held below ${plan.extent.heightM.toFixed(1)} m above its foot` : 'its framework is taken as far as the support goes'}${released ? `, and ${released} stem${released === 1 ? '' : 's'} that had been stopped lower ${released === 1 ? 'goes' : 'go'} on` : ''}` : '';
        const form = e.train?.stemsLedUp ? `; ${plan.stemsLedUp === 'all' ? 'every main stem that starts from now on is led up' : 'of the main stems that start from now on, the first is led up and the others run level'}` : '';
        this.events.push(this.record(e, date, `${how}${far}${form}`, true));
        return;
      }
      case 'spur_prune': {
        let shoots = 0;
        if (e.season === 'summer') {
          // this year's whippy growth, back to five or six leaves
          for (const id of plant.axisIds) {
            const a = this.axes.get(id)!;
            if (a.role !== 'whip' || a.removedDay !== null || a.bornYear !== date.year) continue;
            const keep = plant.rng.flower.int(...param(model, 'pruning.summerLeavesKept')) * spacing;
            this.cutAt(a, keep, e.id, fx);
            a.summerPrunedYear = date.year;
            a.tip = { state: 'stopped', reason: 'cut back in summer' };
            shoots++;
          }
          plant.pendingWhips = [];
          plant.summerPrunedYear = date.year;
          this.events.push(this.record(e, date, `summer pruning: ${shoots} whippy shoot${shoots === 1 ? '' : 's'} cut back to five or six leaves, ${fx.stemRemovedM.toFixed(1)} m removed`, true, fx));
        } else {
          // the same shoots, back to two or three buds: they are spurs from now on
          for (const id of plant.axisIds) {
            const a = this.axes.get(id)!;
            if (a.role !== 'whip' || a.removedDay !== null) continue;
            const keep = plant.rng.flower.int(...param(model, 'pruning.winterBudsKept')) * spacing;
            this.cutAt(a, keep, e.id, fx);
            a.role = 'spur';
            a.tip = { state: 'stopped', reason: 'cut back to a spur' };
            this.spurLeaves(plant, a, date.year);
            shoots++;
          }
          this.events.push(this.record(e, date, `winter pruning: ${shoots} shoot${shoots === 1 ? '' : 's'} cut back to two or three buds, ${fx.stemRemovedM.toFixed(1)} m removed`, true, fx));
        }
        return;
      }
      case 'hard_prune': {
        const leaders = plant.axisIds.map((id) => this.axes.get(id)!).filter((a) => a.role === 'leader');
        const t = e.target;
        if ('allSpursOn' in t) {
          const root = leaders[t.allSpursOn.leader];
          if (!root) break;
          const spurs = this.descendants(root).filter((a) => a.role === 'spur' && a.removedDay === null);
          for (const s of spurs) this.removeAxis(s, e.id, fx);
          this.events.push(this.record(e, date, `removed all ${spurs.length} spurs carried by ${root.id}; ${fx.floralBudsRemoved} flower bud${fx.floralBudsRemoved === 1 ? '' : 's'} went with them`, true, fx));
          return;
        }
        if ('allStems' in t) {
          // measured from the ground along each stem's own line of descent, as a gardener measures it
          for (const a of leaders) {
            if (a.removedDay !== null) continue;
            const below = this.lineageLength(a);
            // a shoot that starts at or just under the cut height goes entirely: it is this year's growth, not a stub.
            // So does a shoot from a stub that came to nothing, or it would stand as a stub of no length and shoot again.
            if (below >= e.keepM - STEP || (a.parent !== null && this.lengthOf(a) < STEP)) this.removeAxis(a, e.id, fx);
            else if (this.lengthOf(a) > e.keepM - below + 1e-9) {
              this.cutAt(a, e.keepM - below, e.id, fx);
              a.tip = { state: 'stopped', reason: 'hard pruned' };
            }
          }
          // every stub left standing shoots again. A short stub carrying a younger one is the lower part
          // of one stem: only the top of each stem shoots.
          const standing = (a: Axis) => a.removedDay === null;
          const stubs = leaders.filter((a) => standing(a) && !a.children.some((id) => this.axes.get(id)!.role === 'leader' && standing(this.axes.get(id)!)));
          for (const a of stubs) if (!plant.pendingRegrowth.includes(a.id)) plant.pendingRegrowth.push(a.id);
          this.events.push(this.record(e, date, `all stems cut back to ${e.keepM.toFixed(2)} m above the ground: ${fx.stemRemovedM.toFixed(1)} m of stem and ${fx.floralBudsRemoved} flower bud${fx.floralBudsRemoved === 1 ? '' : 's'} removed, ${stubs.length} stub${stubs.length === 1 ? '' : 's'} left to shoot again`, true, fx));
          return;
        }
        const axis = 'axisId' in t ? this.axes.get(t.axisId) : leaders[t.leader];
        if (!axis || axis.plantId !== plant.id || axis.removedDay !== null) break;
        this.cutAt(axis, e.keepM, e.id, fx);
        axis.tip = { state: 'stopped', reason: 'hard pruned' };
        if (!plant.pendingRegrowth.includes(axis.id)) plant.pendingRegrowth.push(axis.id);
        this.events.push(this.record(e, date, `hard pruned ${axis.id} to ${e.keepM.toFixed(1)} m: ${fx.stemRemovedM.toFixed(1)} m of stem, ${fx.axesRemoved} dependent shoot${fx.axesRemoved === 1 ? '' : 's'} and ${fx.floralBudsRemoved} flower bud${fx.floralBudsRemoved === 1 ? '' : 's'} removed`, true, fx));
        return;
      }
      case 'shorten_side_shoots': {
        this.events.push(this.record(e, date, this.shortenSideShoots(plant, e, date, fx), true, fx));
        return;
      }
      case 'trim_to_bounds': {
        this.events.push(this.record(e, date, this.trimToBounds(plant, e, fx), true, fx));
        return;
      }
      case 'cut_at': {
        this.events.push(this.record(e, date, this.cutAtPlace(plant, e, fx), true, fx));
        return;
      }
      case 'monitor': {
        const alive = plant.axisIds.map((id) => this.axes.get(id)!).filter((a) => a.removedDay === null);
        const fw = alive.filter((a) => a.role === 'leader' || a.role === 'lateral').reduce((s, a) => s + this.lengthOf(a), 0);
        this.events.push(this.record(e, date, `observed: ${fw.toFixed(1)} m of framework, ${alive.filter((a) => a.role === 'spur').length} spurs, ${alive.filter((a) => a.role === 'whip').length} long shoots, ${this.liveBuds(plant).length} live flower buds`, true));
        return;
      }
      default: {
        this.events.push(this.record(e, date, `recorded${'note' in e && e.note ? `: ${e.note}` : ''}; the model does not yet act on this kind of event`, false));
        return;
      }
    }
    this.events.push(this.record(e, date, 'nothing done: the target does not exist or has already gone', true));
  }

  /**
   * A bind, or a tie loosened (`joins.ts`). A bind whose stems do not both reach its place yet is tried again on the
   * same day next year; once made, the loosening it plans is set for the first visit after its seasons. Neither draws
   * from a plant's streams, nor changes a stem.
   */
  private joinEvent(e: Extract<GardenerEvent, { type: 'bind' | 'loosen_tie' }>, date: CalendarDate): void {
    if (e.type === 'loosen_tie') {
      this.events.push(this.record(e, date, this.joins.loosen(this, e.joinId, e.release, e.holdsMm), true));
      return;
    }
    const plan = e.bind;
    const join = this.joins.attempt(this, plan, e.id);
    if (!join) {
      const w = this.joins.waiting.get(plan.id)!;
      const near = (id: string, m: number | null) => (m === null ? `${id} has no stem standing` : `${id}'s nearest stem is ${m.toFixed(2)} m away`);
      const plant = this.plants.get(e.plantId);
      if (plant) this.note('not_yet_bound', plant, null, `bind "${plan.id}" not made: ${near(plan.plants[0], w.nearestM[0])}, ${near(plan.plants[1], w.nearestM[1])}, and the reach is ${plan.reachM.toFixed(2)} m. Tried again in a year`);
      const next = this.calendar.dayOf(`${String(date.year + 1).padStart(4, '0')}${date.iso.slice(4)}`);
      this.push(this.eventsByDay, next, e);
      return;
    }
    const { model, profile } = this.scenario.taxa.get(join.taxonId)!;
    // the tie goes round the support behind the stems too, where they lie on one: wording only
    const framed = liesOnMember(this, join) ? `, round the stems and the member they lie on, so that it also holds the ${join.way.how === 'crossed' ? 'crossing' : 'pair'} to the frame` : '';
    const tie = join.tie ? `, tied with a tie that holds stems up to ${join.tie.holds[0]!.holdsMm.toFixed(0)} mm${framed}` : '';
    const [a, b] = join.ends;
    this.events.push(this.record(e, date, `bound ${a.axisId} to ${b.axisId} (${profile.names.label}), ${join.way.how.replace('_', ' ')}, ${join.way.heldBy}, bark ${join.way.bark}, over stems of ${join.bindMm.map((d) => d.toFixed(0)).join(' and ')} mm${tie}`, true));
    if (plan.loosen && join.tie) {
      const day = visitAfterSeasons(this.calendar, model, this.day, plan.loosen.afterSeasons);
      const loosen: GardenerEvent = { id: `${e.id}:loosen`, date: this.calendar.dateOf(day).iso, type: 'loosen_tie', plantId: e.plantId, joinId: plan.id, release: plan.loosen.release, ...(plan.loosen.holdsMm !== undefined ? { holdsMm: plan.loosen.holdsMm } : {}) };
      this.push(this.eventsByDay, day, loosen);
    }
  }

  /**
   * A climbing rose's winter pruning (RHS pruning group 17), for any plant
   * with flowering side shoots. Each side shoot that has flowered is cut so
   * that a share of its length is kept, drawn for that shoot from its place;
   * everything beyond the cut goes with it (leaves, flowers, hips, prickles,
   * and any shoot it bore), as any cut takes lineage. The stub stays, and next
   * season's side shoot from that node breaks from the top of it. A side shoot
   * that has not flowered is left. With `renewCanes`, where more canes rise
   * from the base than the gardener keeps, the oldest beyond that number are
   * cut down low and shoot again. Returns what the log says of the visit.
   */
  private shortenSideShoots(plant: Plant, e: Extract<GardenerEvent, { type: 'shorten_side_shoots' }>, date: CalendarDate, fx: EventRecord['effects']): string {
    const rose = e.keepShare && !e.keepNodes && e.withinM === undefined && (e.which ?? 'flowered') === 'flowered' && !e.freeShoots && (e.remains ?? 'stub') === 'stub' && !e.keepEndFlower;
    const said = rose ? this.shortenFlowered(plant, { ...e, keepShare: e.keepShare! }, date, fx) : this.shortenShootsOfYear(plant, e, date, fx);
    return said + this.renewCanes(plant, e, fx);
  }

  /**
   * The nodes of a shoot, base first, as the point indices of the leaves it bore (fallen or not): where its buds are.
   */
  private nodesOf(axis: Axis): number[] {
    return [...new Set((this.leavesByAxis.get(axis.id) ?? []).filter((l) => !l.cutOff).map((l) => l.pointIndex))].filter((i) => i > 0 && i < axis.alive).sort((x, y) => x - y);
  }

  /**
   * Every other use of `shorten_side_shoots`: a vine's winter cut to one or two buds and its summer shortening, and
   * ivy's adult growth kept within a distance of its stem. Which shoots: side shoots that have flowered, or all of
   * them, and the free shoots of the year as well where `freeShoots` says so. How much stays: a count of nodes from
   * the shoot's own base, or what stands within `withinM` of where its line leaves the framework, or a share of its
   * length. A winter cut (`remains` 'stub') leaves a stub that bears next season's side shoot from its top; where
   * the shoot already stands on such a stub, the cut is made back at the stub, so a spur stays one stub long. A summer
   * shortening (`remains` 'shoot') leaves the shoot itself, stopped. Whatever stood beyond a cut goes with it,
   * flowers at the shoot's end included; with `keepEndFlower` what the shoot carries at its end (a flower, or the
   * fruit that followed it) stays on the plant and is carried to the cut end, for a plant whose model draws at the
   * end of the shoot what stands lower down on it. Each count or share is drawn for the shoot from its place.
   */
  private shortenShootsOfYear(plant: Plant, e: Extract<GardenerEvent, { type: 'shorten_side_shoots' }>, date: CalendarDate, fx: EventRecord['effects']): string {
    const stub = (e.remains ?? 'stub') === 'stub';
    const all = (e.which ?? 'flowered') === 'all';
    const season = date.month >= 7 ? date.year + 1 : date.year;
    const fruitBefore = this.fruits.filter((f) => f.plantId === plant.id && f.removedBy === e.id).length;
    let sides = 0;
    let free = 0;
    let unflowered = 0;
    let carried = 0;
    let backToStub = 0;
    let asStub = 0;
    /** Length of `a` to keep, by the rule of the event, or null where nothing is to be cut. */
    const keepOf = (a: Axis, base: Vec3): number | null => {
      const rng = this.at(plant, a.contact[0]!, SALT.shorten + date.year);
      if (e.keepNodes) {
        const nodes = this.nodesOf(a);
        const k = rng.int(e.keepNodes[0], e.keepNodes[1]);
        if (nodes.length <= k) return null;
        return k <= 0 ? 0 : a.lengthAt[nodes[k - 1]!]!;
      }
      if (e.withinM !== undefined) {
        let j = 0;
        while (j + 1 < a.alive && distance(a.contact[j + 1]!, base) <= e.withinM) j++;
        return j >= a.alive - 1 ? null : a.lengthAt[j]!;
      }
      if (e.keepShare) return rng.range(...e.keepShare) * this.lengthOf(a);
      return null;
    };
    for (const id of [...plant.axisIds]) {
      const a = this.axes.get(id)!;
      if (a.removedDay !== null || a.alive < 2) continue;
      const isSide = a.role === 'side_shoot';
      const isFree = a.role === 'whip' && !!e.freeShoots;
      if (!isSide && !isFree) continue;
      // a stub cut in an earlier winter is not cut again: the gardener shortens the shoot it bore
      if (isSide && a.shortenedYear !== undefined) continue;
      if (isSide && !all && !(this.budsByAxis.get(a.id) ?? []).some((b) => b.openDay !== null)) {
        unflowered++;
        continue;
      }
      // the stubs of earlier winters it stands on, and the foot of the line on the framework
      let first: Axis = a;
      for (let s = a.parent ? this.axes.get(a.parent.axisId) : undefined; s && s.role === 'side_shoot'; s = s.parent ? this.axes.get(s.parent.axisId) : undefined) first = s;
      if (isSide && stub && first !== a && e.keepNodes) {
        // a spur is cut back to the buds at its own base: the shoot from the stub goes, the stub bears again
        for (const c of [...first.children]) this.removeAxis(this.axes.get(c)!, e.id, fx);
        first.shortenedYear = season;
        for (const n of plant.leafNodes) if (n.sideShootId === a.id) n.sideShootId = first.id;
        backToStub++;
        sides++;
        continue;
      }
      const keep = keepOf(a, first.contact[0]!);
      if (keep === null) {
        // a side shoot no longer than the buds a winter cut keeps is already the stub the cut would leave: it stands as
        // one, and next season's shoot breaks from its top. Left a shoot, it lived on, neither cut nor bearing a new
        // shoot, and flowered again at its old end, which a plant that flowers on the growth of the year never does.
        if (isSide && stub && e.keepNodes) {
          a.shortenedYear = season;
          if (a.tip.state !== 'stopped') a.tip = { state: 'stopped', reason: 'within the buds the gardener keeps: left as a stub' };
          this.stubLeavesDone(a, season);
          asStub++;
        }
        continue;
      }
      if (e.keepEndFlower) {
        // what the end carries is carried to the cut end: the flower where one has opened, and the fruit that followed it
        const end = this.keptPoints(a, keep) - 1;
        if (end < a.alive - 1) {
          const ends = (this.budsByAxis.get(a.id) ?? []).filter((b) => b.pointIndex === null && b.end === null);
          let bears = false;
          for (const b of ends) {
            if (b.stage !== 'spent') bears = true;
            if (b.position) b.position = a.contact[end]!;
            const fruit = b.fruitId === undefined ? undefined : (this.fruitsByAxis.get(a.id) ?? []).find((f) => f.id === b.fruitId && f.removedDay === null);
            if (fruit) {
              fruit.pointIndex = end;
              fruit.position = a.contact[end]!;
              bears = true;
            }
          }
          if (bears) carried++;
        }
      }
      this.cutAt(a, keep, e.id, fx);
      // a flower at the end of a shoot goes with the end, unless the gardener keeps it
      if (!e.keepEndFlower) for (const b of this.budsByAxis.get(a.id) ?? []) if (b.pointIndex === null) this.loseBud(plant, b, e.id, fx);
      if (isSide && stub) {
        a.shortenedYear = season;
        this.stubLeavesDone(a, season);
      }
      if (a.tip.state !== 'stopped') a.tip = { state: 'stopped', reason: stub ? 'cut back by the gardener' : 'shortened by the gardener in summer' };
      if (isSide) sides++;
      else free++;
    }
    const fruit = this.fruits.filter((f) => f.plantId === plant.id && f.removedBy === e.id).length - fruitBefore;
    const rule = e.keepNodes ? `to ${e.keepNodes[0] === e.keepNodes[1] ? e.keepNodes[0] : `${e.keepNodes[0]} or ${e.keepNodes[1]}`} node${e.keepNodes[1] === 1 ? '' : 's'} from its base` : e.withinM !== undefined ? `back to within ${e.withinM.toFixed(2)} m of where it leaves its stem` : `keeping ${Math.round((e.keepShare?.[0] ?? 0) * 100)}% to ${Math.round((e.keepShare?.[1] ?? 0) * 100)}% of its length`;
    let said = `${stub ? 'cut back to stubs' : 'shortened'}: ${sides} ${all ? '' : 'flowered '}side shoot${sides === 1 ? '' : 's'}${e.freeShoots ? ` and ${free} free shoot${free === 1 ? '' : 's'} of the year` : ''} cut back, each ${rule}; ${fx.stemRemovedM.toFixed(1)} m of shoot, ${fx.leafSitesRemoved} lea${fx.leafSitesRemoved === 1 ? 'f' : 'ves'}, ${fx.floralBudsRemoved} flower bud${fx.floralBudsRemoved === 1 ? '' : 's'} and ${fruit} fruit went with the cuts`;
    if (backToStub) said += ` (${backToStub} of them standing on the stub of an earlier winter, cut back to that stub, which bears again)`;
    if (asStub) said += `; ${asStub} side shoot${asStub === 1 ? '' : 's'} already no longer than that left as ${asStub === 1 ? 'a stub' : 'stubs'}`;
    if (carried) said += `; ${carried} of them carried a flower or fruit, which was kept and hangs from the cut end`;
    if (unflowered) said += `; ${unflowered} side shoot${unflowered === 1 ? '' : 's'} that had not flowered left as ${unflowered === 1 ? 'it was' : 'they were'}`;
    if (stub && e.freeShoots) said += '; the stubs of free shoots stay as they are';
    return said;
  }

  /**
   * The leaves of a side shoot cut to a stub in winter are those of the season before the cut, and do not come again:
   * the buds at the stub's nodes break as next season's shoot, which carries the leaves. Without this a stub came into
   * leaf at its own nodes every spring, on the first day of the flush, ahead of the shoots it bears. A leaf kept
   * through the winter keeps its own day to fall.
   */
  private stubLeavesDone(stub: Axis, season: number): void {
    for (const l of this.leavesByAxis.get(stub.id) ?? []) {
      if (l.removedDay !== null || l.evergreen) continue;
      if (l.lastYear === null || l.lastYear > season - 1) l.lastYear = Math.max(l.firstYear, season - 1);
    }
  }

  /**
   * `trim_to_bounds`: every free shoot of the year that holds nothing and whose tip stands further than the distance
   * from where it left its support is cut off there, with all it carried. The model has no declared envelope: this is
   * what "out of bounds" can mean in it. Shoots that took hold of a support from the air, and the framework, are left.
   */
  private trimToBounds(plant: Plant, e: Extract<GardenerEvent, { type: 'trim_to_bounds' }>, fx: EventRecord['effects']): string {
    let cut = 0;
    let within = 0;
    for (const id of [...plant.axisIds]) {
      const a = this.axes.get(id)!;
      if (a.role !== 'whip' || a.removedDay !== null || a.alive < 2) continue;
      if (a.runs.some((r) => r.status !== 'detached')) continue;
      const base = a.contact[0]!;
      let reach = 0;
      for (let i = 1; i < a.alive; i++) reach = Math.max(reach, distance(a.contact[i]!, base));
      if (reach <= e.freeBeyondM) {
        within++;
        continue;
      }
      this.removeAxis(a, e.id, fx);
      cut++;
    }
    return `trimmed to bounds: ${cut} free shoot${cut === 1 ? '' : 's'} standing out more than ${e.freeBeyondM.toFixed(2)} m from the timber cut off where ${cut === 1 ? 'it leaves' : 'they leave'} it, ${fx.stemRemovedM.toFixed(1)} m of shoot and ${fx.leafSitesRemoved} lea${fx.leafSitesRemoved === 1 ? 'f' : 'ves'} with them; ${within} within bounds left`;
  }

  /** The rose's winter cut, as it was first written: flowered side shoots to a share of their length. */
  private shortenFlowered(plant: Plant, e: Extract<GardenerEvent, { type: 'shorten_side_shoots' }> & { keepShare: [number, number] }, date: CalendarDate, fx: EventRecord['effects']): string {
    let cut = 0;
    let unflowered = 0;
    let backToFirst = 0;
    const longest = known(this.taxon(plant).model, 'sideShoots.lengthM')?.[1] ?? Infinity;
    for (const id of [...plant.axisIds]) {
      const a = this.axes.get(id)!;
      // a stub cut in an earlier winter is not cut again: the gardener shortens the shoot it bore
      if (a.role !== 'side_shoot' || a.removedDay !== null || a.alive < 2 || a.shortenedYear !== undefined) continue;
      if (!(this.budsByAxis.get(a.id) ?? []).some((b) => b.openDay !== null)) {
        unflowered++;
        continue;
      }
      const keep = this.at(plant, a.contact[0]!, SALT.shorten + date.year).range(...e.keepShare) * this.lengthOf(a);
      // the season the cut prepares for: a cut in December is for the next year's growth
      const season = date.month >= 7 ? date.year + 1 : date.year;
      // a shoot that stands on the stubs of earlier winters: where what would be left reaches further from the stem
      // than the longest side shoot the plant makes, it is cut back to the first stub instead, which bears again
      let first: Axis = a;
      let chainM = keep;
      for (let s = a.parent ? this.axes.get(a.parent.axisId) : undefined; s && s.role === 'side_shoot'; s = s.parent ? this.axes.get(s.parent.axisId) : undefined) {
        chainM += this.lengthOf(s);
        first = s;
      }
      if (first !== a && chainM > longest) {
        for (const c of [...first.children]) this.removeAxis(this.axes.get(c)!, e.id, fx);
        first.shortenedYear = season;
        for (const n of plant.leafNodes) if (n.sideShootId === a.id) n.sideShootId = first.id;
        backToFirst++;
        cut++;
        continue;
      }
      this.cutAt(a, keep, e.id, fx);
      a.shortenedYear = season;
      if (a.tip.state !== 'stopped') a.tip = { state: 'stopped', reason: 'shortened by the gardener' };
      cut++;
    }
    const hips = this.fruits.filter((f) => f.plantId === plant.id && f.removedBy === e.id).length;
    const share = (x: number) => `${Math.round(x * 100)}%`;
    let said = cut
      ? `winter pruning: ${cut} flowered side shoot${cut === 1 ? '' : 's'} cut back, each keeping ${share(e.keepShare[0])} to ${share(e.keepShare[1])} of its length; ${fx.stemRemovedM.toFixed(1)} m of shoot and ${hips} hip${hips === 1 ? '' : 's'} went with the cuts`
      : 'winter pruning: no flowered side shoots to cut back';
    if (backToFirst) said += ` (${backToFirst} of them, standing on the stubs of earlier winters further out than a side shoot grows, cut back to the first stub)`;
    if (unflowered) said += `; ${unflowered} side shoot${unflowered === 1 ? '' : 's'} that had not flowered left as ${unflowered === 1 ? 'it was' : 'they were'}`;
    return said;
  }

  /** With `renewCanes`: where more canes rise from the base than the gardener keeps, the oldest beyond that number are cut down low to shoot again. */
  private renewCanes(plant: Plant, e: Extract<GardenerEvent, { type: 'shorten_side_shoots' }>, fx: EventRecord['effects']): string {
    let said = '';
    if (e.renewCanes) {
      const { keep, stubM } = e.renewCanes;
      const standing = (a: Axis) => a.removedDay === null && a.alive > 0;
      // a cane rises from the base: a stem of the plant's framework whose foot is at the ground, the top of its line
      // where a low stub carries the shoot that replaced it
      const canes = plant.axisIds
        .map((id) => this.axes.get(id)!)
        .filter((a) => a.role === 'leader' && standing(a) && this.lineageLength(a) <= stubM + STEP && !a.children.some((c) => this.axes.get(c)!.role === 'leader' && standing(this.axes.get(c)!) && this.lineageLength(this.axes.get(c)!) <= stubM + STEP));
      if (canes.length <= keep) said += `; ${canes.length} cane${canes.length === 1 ? '' : 's'} from the base, no more than the ${keep} kept: none taken out`;
      else {
        const oldest = [...canes].sort((x, y) => x.bornDay - y.bornDay || (x.id < y.id ? -1 : 1)).slice(0, canes.length - keep);
        for (const a of oldest) {
          this.cutAt(a, Math.max(0, stubM - this.lineageLength(a)), e.id, fx);
          a.tip = { state: 'stopped', reason: 'cut out low as an old cane' };
          if (!plant.pendingRegrowth.includes(a.id)) plant.pendingRegrowth.push(a.id);
        }
        said += `; ${canes.length} canes from the base, more than the ${keep} kept: the ${oldest.length} oldest cut down to ${stubM.toFixed(2)} m to shoot again`;
      }
    }
    return said;
  }

  /** Length of stem between the ground and the base of an axis, along its line of descent. */
  private lineageLength(axis: Axis): number {
    let total = 0;
    let a = axis;
    while (a.parent) {
      const p = this.axes.get(a.parent.axisId)!;
      total += p.lengthAt[a.parent.pointIndex] ?? 0;
      a = p;
    }
    return total;
  }

  /**
   * A stub left by a hard prune breaks from the buds just below the cut. The
   * new shoots are new axes: the cut wood stays cut, and what grows is a
   * replacement, not a restoration.
   */
  private regrow(plant: Plant, stub: Axis): void {
    if (stub.removedDay !== null || stub.alive === 0) return;
    const { profile, model } = this.taxon(plant);
    const { graph } = this.scenario.bower;
    const at = stub.alive - 1;
    const count = plant.rng.arch.int(...param(model, 'regrowth.shootsPerCut'));
    const planned = stub.role === 'leader' ? this.stemLimit(plant, model) : stub.targetLengthM;
    const below = this.lineageLength(stub) + this.lengthOf(stub);
    const run = [...stub.runs].reverse().find((r) => r.status !== 'detached' && r.firstPoint <= at);
    const node = at === 0 ? (stub.runs[0]?.fromNode ?? this.scenario.bower.rootStations.find((s) => s.id === plant.stationId)!.entryNodeIds[0]!) : stub.nodesPassed.find((n) => n.pointIndex === at)?.nodeId;
    for (let k = 0; k < count; k++) {
      const shoot = this.newAxis(plant, stub.role, stub.order, { axisId: stub.id, pointIndex: at }, Math.max(0.5, planned - below), stub.ratePerSeasonM);
      shoot.intent = stub.intent;
      this.appendPoint(plant, shoot, stub.contact[at]!, stub.away[at]!);
      // a shoot from a stem led from the stool is led on as that stem was; cut in its free stretch, it grows the rest of it
      if (stub.led) {
        shoot.led = { ...stub.led };
        if (!stub.runs.length || at < stub.runs[0]!.firstPoint) {
          shoot.led.tiedDay = null;
          shoot.tip = this.leadLeg(plant, shoot, stub.contact[at]!);
          this.note('regrew', plant, shoot, `a new shoot broke from the stub of ${stub.id}, ${below.toFixed(2)} m from the ground, in the free stretch of its lead`);
          continue;
        }
      }
      if (node !== undefined || !run) {
        shoot.tip = { state: 'at_node', nodeId: node ?? stub.runs[0]!.fromNode, came: at === 0 ? null : (run?.edgeId ?? null) };
      } else {
        // cut part-way along a member: carry on along it from where the stub ends
        const edge = graph.edges.get(run.edgeId)!;
        const reverse = edge.from !== run.fromNode;
        // on the face the stub lies on
        const face = chooseFace(edge, this.timber.wood, stub.away[at]);
        const path = this.timber.wrap(
          run.mode === 'twine'
            ? twinePath(edge, { reverse, handedness: profile.attachment.handedness?.value ?? 'right_handed', minPitchM: param(model, 'attachment.minPitchM'), pitchPerCircumference: param(model, 'attachment.pitchPerCircumference'), bulge: k * 0.9, face })
            : liePath(edge, { reverse, face, sideOffsetM: k * LANE_M }),
        );
        let nearest = 0;
        let best = Infinity;
        for (let j = 0; j < path.points.length; j++) {
          const d = distance(path.points[j]!, stub.contact[at]!);
          if (d < best) {
            best = d;
            nearest = j;
          }
        }
        const d0 = path.cumulative[nearest]!;
        shoot.runs.push({ edgeId: edge.id, fromNode: run.fromNode, toNode: run.toNode, mode: run.mode, status: run.status === 'trained_by_human' ? 'trained_by_human' : 'grasped', by: run.by, day: this.day, firstPoint: 0, lastPoint: 0 });
        shoot.used.add(edge.id);
        const occ = this.occupancy.get(edge.id);
        if (occ) occ.push(shoot.id);
        else this.occupancy.set(edge.id, [shoot.id]);
        shoot.tip = { state: 'on_route', edgeId: edge.id, toNode: run.toNode, path, d: d0, emitted: d0, run: 0 };
      }
      this.note('regrew', plant, shoot, `a new shoot broke from the stub of ${stub.id}, ${below.toFixed(2)} m from the ground`);
    }
  }

  private descendants(axis: Axis): Axis[] {
    const out: Axis[] = [];
    const walk = (a: Axis) => {
      for (const id of a.children) {
        const c = this.axes.get(id)!;
        out.push(c);
        walk(c);
      }
    };
    walk(axis);
    return out;
  }

  /**
   * Cut an axis so that `keepM` of it remains. Everything beyond the cut goes
   * with it: the stem, the shoots it bore, their leaves, their flower buds and
   * their hold on the structure. This is what makes pruning consequential.
   */
  private cutAt(axis: Axis, keepM: number, eventId: string, fx: EventRecord['effects']): void {
    if (axis.removedDay !== null) return;
    const keep = this.keptPoints(axis, keepM);
    if (keep >= axis.alive) return;
    // a cut removes what is left with no way down to roots; a way down may pass through a join once it conducts. With
    // no join conducting, nothing above a cut has one, and the cut is as it always was
    const conduits = this.conduits();
    if (conduits.length) {
      const through = wayDown(this.livingAxes(), conduits, { axisId: axis.id, keep });
      if (through) {
        this.splitAt(axis, keep, eventId, fx, through);
        return;
      }
    }
    this.removals++;
    fx.axesCut++;
    fx.stemRemovedM += axis.lengthAt[axis.alive - 1]! - axis.lengthAt[keep - 1]!;
    for (let i = keep; i < axis.alive; i++) axis.removedDayAt[i] = this.day;
    axis.alive = keep;
    // what was above had no way down: a join whose point on this stem went is parted, and goes with it
    this.joins.part(axis.id, keep, this.day, eventId);
    // let go of every stretch of route beyond the cut
    for (const run of axis.runs) {
      if (run.status === 'detached') continue;
      if (run.firstPoint >= keep - 1) this.release(axis, run);
      else if (run.lastPoint >= keep) {
        run.lastPoint = keep - 1;
        if (this.barelyHeld(axis, run)) this.release(axis, run);
      }
    }
    for (const id of axis.children) {
      const c = this.axes.get(id)!;
      // a stem cut free of this one earlier stands on its own wood: whether it has a way down is asked after the event
      if (c.removedDay === null && c.parent!.pointIndex >= keep && !c.cutFrom) this.removeAxis(c, eventId, fx);
    }
    for (const leaf of this.leavesByAxis.get(axis.id) ?? []) {
      if (leaf.removedDay === null && leaf.pointIndex >= keep) {
        leaf.removedDay = this.day;
        fx.leafSitesRemoved++;
      }
    }
    this.loseParts(axis, keep, eventId);
    const plant = this.plants.get(axis.plantId)!;
    for (const bud of this.budsByAxis.get(axis.id) ?? []) {
      if (bud.pointIndex !== null && bud.pointIndex >= keep) this.loseBud(plant, bud, eventId, fx);
    }
    plant.pendingLaterals = plant.pendingLaterals.filter((b) => !(b.parentId === axis.id && b.pointIndex >= keep));
    plant.pendingWhips = plant.pendingWhips.filter((w) => !(w.hostId === axis.id && w.pointIndex >= keep));
  }

  /**
   * Before a cut stem grows on from its cut end (the bud below the cut breaking), moves the record of what the cut
   * took off out of its lists, into `cutOff`, so that it grows on from the cut and nothing beyond it comes back
   * (pruning removes lineage). Everything that named a point past the cut, and so went with it, is pointed at the cut
   * end instead, where the stem's later growth cannot reach it, and keeps where it stood on the piece for the drawing.
   */
  private setAsideCut(plant: Plant, axis: Axis, keep: number): void {
    const from = keep - 1;
    if (axis.contact.length <= keep) return;
    const piece = (axis.cutOff ??= []).length;
    // what stood past the cut goes on the piece; what an earlier cut already took stays on its own piece, and names
    // this cut end too, so that no later growth reaches it
    const onPiece = (o: { pointIndex: number; cutOff?: { piece: number; pointIndex: number } }) => {
      if (o.pointIndex < keep) return;
      if (!o.cutOff) o.cutOff = { piece, pointIndex: o.pointIndex - from };
      o.pointIndex = from;
    };
    for (const leaf of this.leavesByAxis.get(axis.id) ?? []) onPiece(leaf);
    for (const f of this.fruitsByAxis.get(axis.id) ?? []) onPiece(f);
    for (const a of this.appendagesByAxis.get(axis.id) ?? []) onPiece(a);
    for (const bud of this.budsByAxis.get(axis.id) ?? []) {
      if (bud.pointIndex !== null) {
        onPiece(bud as { pointIndex: number; cutOff?: { piece: number; pointIndex: number } });
        continue;
      }
      // a flower at the end of the shoot stood at its end as it then was: on the piece, where that was past the cut
      if (bud.cutOff || !bud.position) continue;
      const at = bud.position;
      const i = axis.contact.findIndex((p, j) => j >= keep && distance(p, at) < 1e-6);
      if (i >= 0) bud.cutOff = { piece, pointIndex: i - from };
    }
    const take = <T>(list: T[], end: T): T[] => [end, ...list.splice(keep)];
    axis.cutOff.push({
      contact: take(axis.contact, axis.contact[from]!),
      away: take(axis.away, axis.away[from]!),
      bornDayAt: take(axis.bornDayAt, axis.bornDayAt[from]!),
      // the cut end stays on the stem; on the piece it goes with the rest, the day of the cut
      removedDayAt: take(axis.removedDayAt, axis.removedDayAt[keep] ?? this.day),
      radiusMm: take(axis.radiusMm, axis.radiusMm[from]!),
    });
    axis.lengthAt.length = keep;
    axis.alive = Math.min(axis.alive, keep);
    for (const id of axis.children) {
      const c = this.axes.get(id)!;
      if (c.parent!.pointIndex >= keep) c.parent = { axisId: axis.id, pointIndex: from };
    }
    for (const run of axis.runs) {
      run.firstPoint = Math.min(run.firstPoint, from);
      run.lastPoint = Math.min(run.lastPoint, from);
    }
    axis.nodesPassed = axis.nodesPassed.filter((n) => n.pointIndex < keep);
    plant.leafNodes = plant.leafNodes.filter((n) => n.axisId !== axis.id || n.pointIndex < keep);
    // a tip that stood beyond the cut is not where it was: growth sets out afresh from the cut end
    if (axis.tip.state === 'free') delete axis.tip.rod;
    else if (axis.tip.state === 'stopped' && (axis.tip.held || axis.tip.retry)) axis.tip = { state: 'stopped', reason: axis.tip.reason };
  }

  /** How many points of an axis, counted from its base, a cut that keeps `keepM` of it leaves. */
  private keptPoints(axis: Axis, keepM: number): number {
    let keep = 1;
    while (keep < axis.alive && axis.lengthAt[keep]! <= keepM + 1e-9) keep++;
    return keep;
  }

  /** Fruit and appendages from point `keep` of an axis onwards go with the stem that carried them. */
  private loseParts(axis: Axis, keep: number, causeId: string): void {
    for (const f of this.fruitsByAxis.get(axis.id) ?? []) {
      if (f.removedDay === null && f.pointIndex >= keep) {
        f.removedDay = this.day;
        f.removedBy = causeId;
      }
    }
    for (const a of this.appendagesByAxis.get(axis.id) ?? []) {
      if (a.removedDay === null && a.pointIndex >= keep) a.removedDay = this.day;
    }
  }

  /** A bud cannot outlive the wood it sits on. */
  private loseBud(plant: Plant, bud: FloralBud, eventId: string, fx: EventRecord['effects']): void {
    if (bud.end !== null || bud.stage === 'spent') return;
    bud.end = 'removed_by_pruning';
    bud.endedDay = this.day;
    bud.endedBy = eventId;
    fx.floralBudsRemoved++;
    this.yearStats.get(plant.id)!.lost++;
  }

  /** A stretch of stem that has been cut away no longer holds, or occupies, its route. */
  private release(axis: Axis, run: Run): void {
    run.status = 'detached';
    const occ = (this.tookHold.has(axis.id) ? this.holds : this.occupancy).get(run.edgeId);
    const at = occ ? occ.indexOf(axis.id) : -1;
    if (occ && at >= 0) occ.splice(at, 1);
  }

  private removeAxis(axis: Axis, eventId: string, fx: EventRecord['effects']): void {
    if (axis.removedDay !== null) return;
    this.removals++;
    fx.axesRemoved++;
    fx.stemRemovedM += this.lengthOf(axis);
    for (let i = 0; i < axis.alive; i++) axis.removedDayAt[i] = this.day;
    axis.alive = 0;
    axis.removedDay = this.day;
    this.joins.part(axis.id, 0, this.day, eventId);
    axis.tip = { state: 'stopped', reason: 'removed' };
    for (const run of axis.runs) if (run.status !== 'detached') this.release(axis, run);
    for (const id of axis.children) {
      const c = this.axes.get(id)!;
      // a stem cut free of this one stands on its own wood: it goes only if it has no way down (`sweep`)
      if (!c.cutFrom) this.removeAxis(c, eventId, fx);
    }
    for (const leaf of this.leavesByAxis.get(axis.id) ?? []) {
      if (leaf.removedDay === null) {
        leaf.removedDay = this.day;
        fx.leafSitesRemoved++;
      }
    }
    this.loseParts(axis, 0, eventId);
    const plant = this.plants.get(axis.plantId)!;
    for (const bud of this.budsByAxis.get(axis.id) ?? []) this.loseBud(plant, bud, eventId, fx);
    plant.pendingLaterals = plant.pendingLaterals.filter((b) => b.parentId !== axis.id);
    plant.pendingWhips = plant.pendingWhips.filter((w) => w.hostId !== axis.id);
  }

  // =========================================================================
  // The wood as a network: cuts across a join (docs/LIVING_STRUCTURE_JOINS.md, step 3)
  // =========================================================================
  /** The joins that conduct today, as ways through for `network.ts`. */
  private conduits(): Conduit[] {
    if (!this.joins.joins.length) return [];
    return this.joins.conducting(this.day, conductsFromState(this.scenario)).map((j) => ({ id: j.id, ends: j.ends }));
  }

  /** Every standing axis of every plant. */
  private livingAxes(): Axis[] {
    const out: Axis[] = [];
    for (const a of this.axes.values()) if (a.removedDay === null && a.alive > 0) out.push(a);
    return out;
  }

  /** Whatever is left with no way down to roots goes, as a cut stem goes. Returns the axes that went. */
  private sweep(eventId: string, fx: EventRecord['effects']): string[] {
    const gone = withNoWayDown(this.livingAxes(), this.conduits());
    for (const id of gone) this.removeAxis(this.axes.get(id)!, eventId, fx);
    return gone;
  }

  /**
   * A cut at point `keep` of an axis, where what is above it still has a way down through a join that conducts
   * (`through`). The axis keeps what is below the cut, its stub, and stops; what is above becomes an axis of its own,
   * from the next point up, with everything that stood on it: its leaves, buds, side shoots, the shoots it bore, its
   * holds on the structure, its growing tip and its joins. Its `parent` stays the stem it grew from, at the cut end,
   * with `cutFrom` set: no wood joins them from today. The stretch between the stub's cut end and the first point of
   * what lives on goes with the cut, so that both cut faces show.
   *
   * Nothing is drawn from a plant's streams: the part that lives on keeps the leaf spacing, side and counters it had.
   */
  private splitAt(axis: Axis, keep: number, eventId: string, fx: EventRecord['effects'], through: string[]): void {
    const plant = this.plants.get(axis.plantId)!;
    const base = axis.lengthAt[keep]!;
    let id = `${axis.id}~upper`;
    for (let k = 2; this.axes.has(id); k++) id = `${axis.id}~upper${k}`;
    const upper: Axis = {
      id,
      plantId: axis.plantId,
      role: axis.role,
      order: axis.order,
      parent: { axisId: axis.id, pointIndex: keep - 1 },
      children: [],
      bornDay: axis.bornDay,
      bornYear: axis.bornYear,
      contact: axis.contact.slice(keep),
      away: axis.away.slice(keep),
      bornDayAt: axis.bornDayAt.slice(keep),
      removedDayAt: axis.removedDayAt.slice(keep),
      lengthAt: axis.lengthAt.slice(keep).map((l) => l - base),
      radiusMm: axis.radiusMm.slice(keep),
      ...(axis.stock ? { stock: { ...axis.stock, fromM: axis.stock.fromM + base } } : {}),
      ...(axis.led ? { led: { ...axis.led } } : {}),
      alive: axis.alive - keep,
      removedDay: null,
      targetLengthM: axis.targetLengthM - base,
      ratePerSeasonM: axis.ratePerSeasonM,
      intent: axis.intent,
      tip: axis.tip,
      runs: [],
      used: new Set(axis.used),
      avoid: new Set(axis.avoid),
      nodesPassed: axis.nodesPassed.filter((n) => n.pointIndex >= keep).map((n) => ({ nodeId: n.nodeId, pointIndex: n.pointIndex - keep })),
      sinceLeafM: axis.sinceLeafM,
      nextLeafM: axis.nextLeafM,
      leafSide: axis.leafSide,
      summerPrunedYear: axis.summerPrunedYear,
      leafNodeCount: axis.leafNodeCount,
      prickles: { ...axis.prickles },
      rootlets: { ...axis.rootlets },
      lastYear: axis.lastYear,
      owedM: axis.owedM,
      cutFrom: { day: this.day, by: eventId },
    };
    if (axis.breaksDay !== undefined) upper.breaksDay = axis.breaksDay;
    if (axis.plannedM !== undefined) upper.plannedM = axis.plannedM - base;
    if (axis.shortenedYear !== undefined) upper.shortenedYear = axis.shortenedYear;
    fx.axesCut++;
    fx.stemRemovedM += base - axis.lengthAt[keep - 1]!;
    // the stub: its own points, and the first point above the cut, which goes today with the stretch to it
    axis.removedDayAt[keep] = this.day;
    for (const list of [axis.contact, axis.away, axis.bornDayAt, axis.removedDayAt, axis.lengthAt, axis.radiusMm] as unknown[][]) list.length = keep + 1;
    axis.alive = keep;
    axis.nodesPassed = axis.nodesPassed.filter((n) => n.pointIndex < keep);
    // the stretches of route each holds; one the cut goes through is held by both
    const fromAir = this.tookHold.has(axis.id);
    const runIndex = new Map<number, number>();
    const stay: Run[] = [];
    axis.runs.forEach((run, k) => {
      if (run.firstPoint >= keep) {
        runIndex.set(k, upper.runs.length);
        upper.runs.push({ ...run, firstPoint: run.firstPoint - keep, lastPoint: run.lastPoint - keep });
        return;
      }
      if (run.lastPoint >= keep) {
        runIndex.set(k, upper.runs.length);
        upper.runs.push({ ...run, firstPoint: 0, lastPoint: run.lastPoint - keep });
        run.lastPoint = keep - 1;
      }
      stay.push(run);
    });
    axis.runs = stay;
    for (const run of stay) if (run.status !== 'detached' && run.lastPoint === keep - 1 && this.barelyHeld(axis, run)) this.release(axis, run);
    const held = fromAir ? this.holds : this.occupancy;
    for (const edgeId of new Set(upper.runs.filter((r) => r.status !== 'detached').map((r) => r.edgeId))) {
      const on = held.get(edgeId) ?? held.set(edgeId, []).get(edgeId)!;
      const at = on.indexOf(axis.id);
      const still = axis.runs.some((r) => r.edgeId === edgeId && r.status !== 'detached');
      if (at < 0) on.push(upper.id);
      else if (still) on.splice(at + 1, 0, upper.id);
      else on[at] = upper.id;
    }
    if (fromAir) this.tookHold.add(upper.id);
    if (this.newHolds.delete(axis.id)) this.newHolds.add(upper.id);
    // the growing tip goes with what lives on; a shoot in the air sets out afresh from where it stands, as after any cut
    const tip = axis.tip;
    if (tip.state === 'on_route') upper.tip = { ...tip, run: runIndex.get(tip.run) ?? 0 };
    else if (tip.state === 'led') upper.tip = tip;
    else if (tip.state === 'free') {
      const { rod: _rod, ...rest } = tip;
      upper.tip = rest;
    } else if (tip.state === 'stopped' && tip.held) upper.tip = { ...tip, held: { ...tip.held, run: runIndex.get(tip.held.run) ?? 0 } };
    axis.tip = { state: 'stopped', reason: `cut through: what was above lives on as ${upper.id}` };
    // the shoots it bore above the cut, and everything that stood on it there
    const stayKids: string[] = [];
    for (const cid of axis.children) {
      const c = this.axes.get(cid)!;
      if (c.parent!.pointIndex >= keep) {
        c.parent = { axisId: upper.id, pointIndex: c.parent!.pointIndex - keep };
        upper.children.push(cid);
      } else stayKids.push(cid);
    }
    axis.children = [...stayKids, upper.id];
    const move = <T extends { axisId: string; pointIndex: number | null; cutOff?: OnCutPiece }>(byAxis: Map<string, T[]>) => {
      const list = byAxis.get(axis.id);
      if (!list) return;
      const keepHere: T[] = [];
      const goes: T[] = [];
      for (const o of list) {
        // what an earlier cut took off stays on its own piece, drawn from this stem
        if (!o.cutOff && (o.pointIndex === null || o.pointIndex >= keep)) {
          o.axisId = upper.id;
          if (o.pointIndex !== null) o.pointIndex -= keep;
          goes.push(o);
        } else keepHere.push(o);
      }
      byAxis.set(axis.id, keepHere);
      if (goes.length) byAxis.set(upper.id, goes);
    };
    move(this.leavesByAxis);
    move(this.fruitsByAxis);
    move(this.appendagesByAxis);
    move(this.budsByAxis);
    for (const n of plant.leafNodes) {
      if (n.axisId === axis.id && n.pointIndex >= keep) {
        n.axisId = upper.id;
        n.pointIndex -= keep;
      }
    }
    for (const b of plant.pendingLaterals) {
      if (b.parentId === axis.id && b.pointIndex >= keep) {
        b.parentId = upper.id;
        b.pointIndex -= keep;
      }
    }
    for (const w of plant.pendingWhips) {
      if (w.hostId === axis.id && w.pointIndex >= keep) {
        w.hostId = upper.id;
        w.pointIndex -= keep;
      }
    }
    this.joins.moveEnds(axis.id, upper.id, keep);
    // it stands where the stem stood in the plant's order, so that the plant's day goes as it did
    this.axes.set(upper.id, upper);
    plant.axisIds.splice(plant.axisIds.indexOf(axis.id) + 1, 0, upper.id);
    this.cutFree.push(upper.id);
    this.livedOn.push({ eventId, day: this.day, plantId: plant.id, stubId: axis.id, upperId: upper.id, through, lengthM: this.lengthOf(upper) });
  }

  /**
   * The plants whose wood is on the network today: those with an end of a join that conducts, and those with a stem a
   * cut left living through one. Null where there are none, which is every run with no join conducting.
   */
  private networkPlants(): Set<string> | null {
    const conduits = this.conduits();
    if (!conduits.length && !this.cutFree.length) return null;
    const out = new Set<string>();
    for (const c of conduits) for (const e of c.ends) out.add(this.axes.get(e.axisId)!.plantId);
    for (const id of this.cutFree) {
      const a = this.axes.get(id)!;
      if (a.removedDay === null) out.add(a.plantId);
    }
    return out.size ? out : null;
  }

  /**
   * The pipe model on the network (`pipeLoads` in network.ts): each point is as thick as what passes through it on
   * its own stem, pipes running towards the nearest roots along the wood and, where it goes down more than one way,
   * shared by the cross-section of each way just below (`PIPE_SPLIT_POWER`). That cross-section is taken as it stood at
   * the last year's end, so that bringing thickness up to another day can be repeated. The kept share of a tree's
   * pipes is added at the year's end only, as in `thicken`.
   */
  private thickenNetwork(ids: ReadonlySet<string>, yearEnd: boolean): void {
    const axes: Axis[] = [];
    for (const id of ids) {
      const plant = this.plants.get(id)!;
      if (plant.status !== 'alive') continue;
      for (const aid of plant.axisIds) {
        const a = this.axes.get(aid)!;
        if (a.removedDay === null && a.alive > 0) axes.push(a);
      }
    }
    const rules = new Map<string, { tipMm2: number; perMetreMm2: number; branchShare: number; kept: number }>();
    const ruleOf = (a: Axis) => {
      const taxonId = this.plants.get(a.plantId)!.taxonId;
      let r = rules.get(taxonId);
      if (!r) {
        const { model } = this.scenario.taxa.get(taxonId)!;
        r = { tipMm2: param(model, 'thickening.tipRadiusSquaredMm2'), perMetreMm2: param(model, 'thickening.radiusSquaredPerMetreMm2'), branchShare: param(model, 'thickening.branchShare'), kept: yearEnd ? (known(model, 'thickening.pipesKeptShare') ?? 0) : 0 };
        rules.set(taxonId, r);
      }
      return r;
    };
    const power = PIPE_SPLIT_POWER.value!;
    const weight = (a: Axis, i: number) => {
      const key = `${a.id}:${i}`;
      let r = this.splitBasis.get(key);
      if (yearEnd || r === undefined) {
        r = a.radiusMm[i]!;
        this.splitBasis.set(key, r);
      }
      return (r * r) ** power;
    };
    const loads = pipeLoads(axes, this.conduits(), ruleOf, weight);
    for (const a of axes) {
      const kept = ruleOf(a).kept;
      const r2s = loads.get(a.id)!;
      for (let i = 0; i < a.alive; i++) {
        const was = a.radiusMm[i]!;
        const r2 = r2s[i]!;
        a.radiusMm[i] = a.stock ? withStock(was, r2, kept, this.stockRadiusMm(this.plants.get(a.plantId)!, a, i)) : kept > 0 ? Math.sqrt(Math.max(was * was, r2 + kept * was * was)) : Math.max(was, Math.sqrt(r2));
      }
    }
  }

  /**
   * A cut at a named place (`cut_at`): the stem the plan names, cut through at the point it names. What it removes is
   * what is left with no way down to roots: as any cut where no join conducts above it, and where one does, only the
   * stretch the cut goes through (`splitAt`). The stub is left to shoot again from below the cut, or taken out with
   * its roots. Returns what the log says of it.
   */
  private cutAtPlace(plant: Plant, e: Extract<GardenerEvent, { type: 'cut_at' }>, fx: EventRecord['effects']): string {
    const c = e.cut;
    const standing = (a: Axis | undefined): a is Axis => !!a && a.removedDay === null && a.alive > 1;
    let axis: Axis | undefined;
    if (c.stemAt !== undefined) {
      const join = this.joins.joins.find((j) => j.id === c.stemAt);
      if (!join) return `nothing done: the join "${c.stemAt}" has not been made`;
      axis = this.axes.get(join.ends.find((x) => x.plantId === plant.id)?.axisId ?? '');
      if (!standing(axis)) return `nothing done: ${plant.id} has no standing stem at the join "${c.stemAt}"`;
    } else if (c.at) {
      const at = c.at;
      const near = plant.axisIds
        .map((id) => this.axes.get(id)!)
        .filter((a) => standing(a) && (a.role === 'leader' || a.role === 'lateral'))
        .map((a) => ({ a, ...nearestPoint(a, at) }))
        .sort((x, y) => x.m - y.m)[0];
      if (!near || near.m > c.reachM) return `nothing done: no stem of ${plant.id} comes within ${c.reachM.toFixed(2)} m of the place`;
      axis = near.a;
    } else {
      axis = plant.axisIds.map((id) => this.axes.get(id)).find((a) => standing(a) && a!.parent === null);
      if (!standing(axis)) return `nothing done: ${plant.id} has no standing main stem`;
    }
    const foot = this.scenario.bower.rootStations.find((s) => s.id === plant.stationId)!.position.z;
    let k: number;
    if (c.heightM !== undefined) {
      k = -1;
      for (let i = 0; i < axis.alive; i++) {
        if (axis.contact[i]!.z - foot >= c.heightM - 1e-9) {
          k = i;
          break;
        }
      }
      if (k < 0) return `nothing done: ${axis.id} does not reach ${c.heightM.toFixed(2)} m above the foot of ${plant.id}`;
    } else k = nearestPoint(axis, c.at!).i;
    if (k >= axis.alive - 1) return `nothing done: the place is at the tip of ${axis.id}, and there is nothing above it to cut`;
    const where = `${(axis.contact[k]!.z - foot).toFixed(2)} m above the foot of ${plant.id}, ${axis.lengthAt[k]!.toFixed(2)} m along it`;
    const standingJoins = new Set(this.joins.joins.filter((j) => j.partedDay === null));
    const lived = this.livedOn.length;
    this.cutAt(axis, axis.lengthAt[k]!, e.id, fx);
    const across = this.livedOn.length > lived ? this.livedOn[this.livedOn.length - 1]! : null;
    let said = across
      ? `cut ${axis.id} through at ${where}: what was above, ${across.lengthM.toFixed(2)} m of stem with everything on it, lives on as ${across.upperId}, through join${across.through.length === 1 ? '' : 's'} ${across.through.map((j) => `"${j}"`).join(', ')}, which ${across.through.length === 1 ? 'conducts' : 'conduct'}`
      : `cut ${axis.id} through at ${where}: ${fx.stemRemovedM.toFixed(2)} m of stem above the cut had no way down to roots and went, with ${fx.axesRemoved} shoot${fx.axesRemoved === 1 ? '' : 's'} it bore`;
    const from = conductsFromState(this.scenario);
    for (const j of this.joins.joins) {
      if (!standingJoins.has(j) || j.partedDay !== this.day) continue;
      const when = conductsFromDay(j, from);
      said += `; join "${j.id}" went with it, ${when === null ? 'which on its draw does not take' : `which is ${stateOn(j, this.day)!.replace('_', ' ')} and would conduct only from ${this.calendar.dateOf(when).iso}`}`;
    }
    if (c.stub === 'taken_out') {
      this.removeAxis(axis, e.id, fx);
      said += `; the stub was taken out with its roots`;
    } else if (c.stub === 'kept_bare') {
      axis.tip = { state: 'stopped', reason: 'cut at a place, and kept bare of shoots' };
      // no bud of it is let break: no side shoot, spur, lateral or long shoot starts on it again
      plant.leafNodes = plant.leafNodes.filter((n) => n.axisId !== axis.id);
      plant.pendingLaterals = plant.pendingLaterals.filter((l) => l.parentId !== axis.id);
      plant.pendingWhips = plant.pendingWhips.filter((w) => w.hostId !== axis.id);
      said += '; the stub is kept on its roots and bare of shoots';
    } else {
      axis.tip = { state: 'stopped', reason: 'cut at a place' };
      if (!plant.pendingRegrowth.includes(axis.id)) plant.pendingRegrowth.push(axis.id);
      said += '; the stub is left to shoot again';
    }
    const gone = this.sweep(e.id, fx);
    if (gone.length) said += `; ${gone.length} more stem${gone.length === 1 ? '' : 's'} left with no way down went too`;
    if (!plant.axisIds.some((id) => standing(this.axes.get(id)))) this.die(plant, e.id, 'was cut, and nothing of it lives on');
    return said;
  }

  // =========================================================================
  // Year end: thickening and the yearly account
  // =========================================================================
  private closeYear(date: CalendarDate): void {
    // the plants whose wood is joined by joins that conduct thicken together, once
    const net = this.networkPlants();
    if (net) this.thickenNetwork(net, true);
    for (const plant of this.plants.values()) {
      if (plant.status === 'removed') continue;
      // a plant that died during the year still has that year to account for
      if (plant.status === 'alive' && !net?.has(plant.id)) this.thicken(plant, true);
      this.summaries.push(this.summarise(plant, date.year));
      this.yearStats.set(plant.id, { initiated: 0, opened: 0, lost: 0, fruits: 0 });
    }
    // how thick the stems are at each join, now that they have thickened: what the tie and the report read
    this.joins.yearEnd(this, date.year);
  }

  /**
   * Each point of a stem is as thick as the length of stem it carries: the pipe model, never shrinking. Where the model
   * says a share of last year's pipes is kept in the wood (`thickening.pipesKeptShare`, a tree's), that share of what
   * the point was is added to what it carries now, so it goes on thickening while what it carries stays the same.
   * That share is a year's growth and is added only at the year's end (`yearEnd`); brought up to another day, as the
   * render data does, a stem is only made as thick as what it carries, which is safe to repeat. Until 8 December 2026
   * every call added the share again, so each render data or design report grew a tree's stems by another year's.
   */
  thicken(plant: Plant, yearEnd = false): void {
    // a plant whose wood a conducting join joins to another's, or that a cut left living through one, thickens on the
    // network (`thickenNetwork`); every other, as it always has
    const net = this.networkPlants();
    if (net?.has(plant.id)) {
      this.thickenNetwork(net, yearEnd);
      return;
    }
    const { model } = this.taxon(plant);
    const tip = param(model, 'thickening.tipRadiusSquaredMm2');
    const perM = param(model, 'thickening.radiusSquaredPerMetreMm2');
    const share = param(model, 'thickening.branchShare');
    // unknown or 0 for every climber: their stems are exactly as they were before this was added
    const kept = yearEnd ? (known(model, 'thickening.pipesKeptShare') ?? 0) : 0;
    const carried = new Map<string, Map<number, number>>();
    for (let k = plant.axisIds.length - 1; k >= 0; k--) {
      const axis = this.axes.get(plant.axisIds[k]!)!;
      if (axis.removedDay !== null || axis.alive === 0) continue;
      const from = carried.get(axis.id);
      let r2 = tip;
      for (let i = axis.alive - 1; i >= 0; i--) {
        if (i < axis.alive - 1) r2 += perM * (axis.lengthAt[i + 1]! - axis.lengthAt[i]!);
        r2 += from?.get(i) ?? 0;
        const was = axis.radiusMm[i]!;
        axis.radiusMm[i] = axis.stock ? withStock(was, r2, kept, this.stockRadiusMm(plant, axis, i)) : kept > 0 ? Math.sqrt(Math.max(was * was, r2 + kept * was * was)) : Math.max(was, Math.sqrt(r2));
      }
      // only the permanent framework thickens what bears it: spurs and the year's shoots are too slight to count
      if (axis.parent && (axis.role === 'leader' || axis.role === 'lateral')) {
        let m = carried.get(axis.parent.axisId);
        if (!m) carried.set(axis.parent.axisId, (m = new Map()));
        m.set(axis.parent.pointIndex, (m.get(axis.parent.pointIndex) ?? 0) + share * r2);
      }
    }
  }

  /**
   * The radius of the stock a stem went in with at its point `i`, mm (`Planting.stockDiameterMm`): 0 for a stem with
   * none, and beyond the stock's length. A stock is a stem grown before planting; the design gives its diameter at the
   * foot and its length, not its shape, so it is given the taper the pipe model gives a stem of its length that bears
   * nothing above it (`thicken`): its cross-section at a point, as a share of that at its foot, is the share of the
   * stock's tip and length that stands beyond the point, (tip + perMetre x length beyond) / (tip + perMetre x length).
   * This is the growth model's own shape of a stem, and so is as provisional as its thickening numbers; only the foot
   * figure is the design's.
   */
  private stockRadiusMm(plant: Plant, axis: Axis, i: number): number {
    const stock = axis.stock;
    if (!stock) return 0;
    const at = stock.fromM + axis.lengthAt[i]!;
    if (at > stock.lengthM + 1e-9) return 0;
    const { model } = this.taxon(plant);
    const tip = param(model, 'thickening.tipRadiusSquaredMm2');
    const perM = param(model, 'thickening.radiusSquaredPerMetreMm2');
    return stock.radiusMm * Math.sqrt((tip + perM * Math.max(0, stock.lengthM - at)) / (tip + perM * stock.lengthM));
  }

  summarise(plant: Plant, year: number): YearSummary {
    const stats = this.yearStats.get(plant.id) ?? { initiated: 0, opened: 0, lost: 0, fruits: 0 };
    let frameworkM = 0;
    let whipM = 0;
    let spurs = 0;
    let sideShoots = 0;
    let runsSelf = 0;
    let runsTied = 0;
    let runsFromAir = 0;
    let highestM = 0;
    const held = new Set<string>();
    for (const id of plant.axisIds) {
      const a = this.axes.get(id)!;
      if (a.removedDay !== null) continue;
      if (a.role === 'leader' || a.role === 'lateral') {
        frameworkM += this.lengthOf(a);
        // shoots of the year wave about above the framework and are not what has been reached
        for (let i = 0; i < a.alive; i++) highestM = Math.max(highestM, a.contact[i]!.z);
      } else if (a.role === 'whip') whipM += this.lengthOf(a);
      else if (a.role === 'side_shoot') sideShoots++;
      else spurs++;
      for (const run of a.runs) {
        if (run.status === 'detached') continue;
        held.add(run.edgeId);
        if (run.by === 'plant') runsSelf++;
        else runsTied++;
        if (this.tookHold.has(a.id)) runsFromAir++;
      }
    }
    let heldM = 0;
    for (const id of held) heldM += this.scenario.bower.graph.edges.get(id)!.curve.length;
    return { year, plantId: plant.id, frameworkM, whipM, spurs, sideShoots, floralBudsInitiated: stats.initiated, flowersOpened: stats.opened, fruitsSet: stats.fruits, floralBudsLostToPruning: stats.lost, runsSelf, runsTied, runsFromAir, routeShare: this.routeTotalM > 0 ? heldM / this.routeTotalM : 0, highestM };
  }
}

/**
 * A point of a stem planted as stock, thickened (`thicken`, `thickenNetwork`): `was` its radius, `r2` the radius
 * squared the pipe model gives it for what it carries, `kept` the share of last year's pipes kept (0 except at a
 * tree's year end), `stockMm` the stock's radius there (`stockRadiusMm`), all mm.
 *
 * How the pipe model treats wood that was there before it: the stock is wood laid down before planting, and its
 * cross-section stays in the stem. The model's pipes are laid over it, as a stem's later rings are laid over its
 * earlier ones, so the two cross-sections add: the stem's girth at any point is never less than what it was planted
 * with, plus what the model adds, and the model runs on its own part exactly as it would on a stem planted bare. Kept
 * pipes are a share of the model's own part, never of the stock: the stock is not a year's pipes, and is kept whole.
 * Nothing about the model's figures changes; a stem planted with no stock diameter never comes here.
 */
function withStock(was: number, r2: number, kept: number, stockMm: number): number {
  const stock2 = stockMm * stockMm;
  const own2 = Math.max(0, was * was - stock2);
  return Math.sqrt(Math.max(was * was, stock2 + r2 + kept * own2));
}

/** What tells the decisions of a shoot that took hold from the air from every other decided at the same place. */
const HOLD_SALT = { route: 1103 } as const;

/** The place on a line (its points, and the distance along it to each) nearest `p`: how far along it, and how far off. */
function nearestAlong(points: readonly Vec3[], cumulative: ArrayLike<number>, p: Vec3): { s: number; m: number } {
  let best = { s: 0, m: points.length ? distance(points[0]!, p) : Infinity };
  for (let i = 0; i + 1 < points.length; i++) {
    const a = points[i]!;
    const ab = sub(points[i + 1]!, a);
    const l2 = dot(ab, ab);
    const t = l2 > 0 ? Math.min(1, Math.max(0, dot(sub(p, a), ab) / l2)) : 0;
    const m = distance(addScaled(a, ab, t), p);
    if (m < best.m - 1e-12) best = { s: cumulative[i]! + t * (cumulative[i + 1]! - cumulative[i]!), m };
  }
  return best;
}

/** A cut whose upper part lived on through a join that conducts: the stub, what lives on and the joins it went through. */
export interface LivedOn {
  eventId: string;
  day: number;
  plantId: string;
  stubId: string;
  upperId: string;
  /** The joins crossed on the way down found, from the cut. */
  through: string[];
  /** Length of stem that lived on, m. */
  lengthM: number;
}

/**
 * Joins between living stems: step 2 of docs/LIVING_STRUCTURE_JOINS.md, "The join as a thing".
 *
 * A gardener binds two stems of one taxon at a place (`bind`, a `BindPlan`); the join it makes is held here, beside
 * the plants and never inside them. The plant's own graph is not touched: every stem keeps exactly one parent, and
 * a join is a second relation, "what it is joined to", that names a point on each of two stems.
 *
 * **It conducts from `merged_wood`** (step 3, "The network": `JOIN_CONDUCTS_FROM` in join-model.ts, provisional).
 * Before then a join changes no growth, no thickening and no lineage: a cut below it kills what is above it on that
 * stem, and the join is parted that day. From then on it is a way down to roots for a cut (`network.ts`), and the
 * pipes above it go down two ways. It never changes what a stem grew from.
 *
 * What happens to a join is fixed on the day it is made, from the place it stands (`placeRng`), as fruit is: whether
 * it takes, and how many growing seasons it takes to each state, from the provisional figures for its method
 * (`join-model.ts`). Its state on any day is then worked out from those days, and the engine does no daily work for
 * it. Adding or moving a join moves nothing else in a run: it draws from none of a plant's streams.
 */
import type { Calendar } from '../calendar.ts';
import { type Vec3, add, addScaled, distance, dot, scale, sub } from '../math/vec3.ts';
import { type ProvenanceEntry, collectProvenance } from '../provenance.ts';
import type { JoinState, TieRelease } from '../vocab.ts';
import { JOIN_CONDUCTS_FROM, JOIN_STATES_AHEAD, PIPE_SPLIT_POWER, type JoinSetting, type JoinStateAhead, type JoinWay, joinTiming, joinWayKey, seasonsAtEnd } from './join-model.ts';
import type { GrowthModel } from './model.ts';
import { param } from './model.ts';
import { placeRng } from './rng.ts';
import type { Axis, BindPlan, Plant } from './types.ts';

/** What tells a join's draws from every other decision made at the same place. */
const JOIN_SALT = 2003;

/**
 * One end of a join: a point on a framework stem. A cut that takes the point marks it removed where it stands, and
 * the stem grows on, if at all, as new shoots from the stub: so the point stays where it is named.
 */
export interface JoinEnd {
  plantId: string;
  axisId: string;
  pointIndex: number;
}

/** The tie of a tied join, while there is one. */
export interface Tie {
  onDay: number;
  /**
   * The size of its loop, as put on and at each change: the diameter of stem it holds without pressing, mm, from each
   * day. Not the width of the band.
   */
  holds: { day: number; holdsMm: number }[];
  /** The day it was taken off; null while it is on. */
  offDay: number | null;
}

export interface Join {
  /** The bind it was made by: `BindPlan.id`. */
  id: string;
  /** The gardener's event that made it. */
  eventId: string;
  taxonId: string;
  ends: [JoinEnd, JoinEnd];
  /**
   * Where the two stems meet where they were bound, on the day: on the line where their centre lines come nearest,
   * halfway across the room between their barks (`bindGapMm`), so on the barks where they touch.
   */
  position: Vec3;
  /** The place the bind was planned at: what its draws were made from. */
  plannedAt: Vec3;
  day: number;
  way: JoinWay;
  /** Drawn on the day it was made. */
  takes: boolean;
  /** Growing seasons from the bind to each state, as drawn; one that does not take parts after `grown_over`'s. */
  seasons: Record<JoinStateAhead, number>;
  /** The day each state would begin, from those seasons; for one that does not take, the day it parts. */
  stateDays: Record<JoinStateAhead, number>;
  /** Set where a cut, or a plant's death, took either stem at the join. */
  partedDay: number | null;
  partedBy: string | null;
  tie: Tie | null;
  /** Diameter of each stem at the join on the day it was made, mm. */
  bindMm: [number, number];
  /**
   * How far apart the two stems' barks stood where they were bound, on the day, mm: the nearest their centre lines come
   * near the join, less the two radii there. 0 where they touch; less than 0 where one passes into the other, which
   * the simulator does not prevent (it lays each stem along its own support).
   */
  bindGapMm: number;
  /**
   * Diameter of each stem at the join at each year's end while it stands, mm: what the tie and the report read; and how
   * far apart their barks stand there then (`gapMm`, as `bindGapMm`: less than 0 where the model has one pass into the
   * other, as it does once they thicken into each other, which is when a real pair would press).
   */
  girth: { year: number; mm: [number, number]; gapMm: number }[];
  /** Diameter of each stem one point below the join on its own stem, at the same year ends, mm; null where there is none. */
  below: { year: number; mm: [number | null, number | null] }[];
}

/** A planned bind not made yet: when it was first tried, and how near each stem came on the last visit. */
export interface WaitingBind {
  plan: BindPlan;
  firstDay: number;
  visits: number;
  lastDay: number;
  /** Distance from the place to the nearest point of each plant's stems on the last visit, m; null where it had none. */
  nearestM: [number | null, number | null];
}

/** A state and the day it begins. */
export interface StateFrom {
  state: JoinState;
  day: number;
}

/** What the simulation shows the join book: its plants, stems and clock. */
export interface JoinWorld {
  readonly day: number;
  readonly calendar: Calendar;
  readonly plants: ReadonlyMap<string, Plant>;
  readonly axes: ReadonlyMap<string, Axis>;
  readonly scenario: { readonly seed: number; readonly taxa: ReadonlyMap<string, { model: GrowthModel }>; readonly joinSetting?: JoinSetting | undefined };
}

const FRAMEWORK = new Set(['leader', 'lateral']);

/** Where a stem point's centre line is: on its contact, out along `away` by its radius. */
const centreOf = (axis: Axis, i: number): Vec3 => addScaled(axis.contact[i]!, axis.away[i]!, axis.radiusMm[i]! / 1000);

/** The nearest points of segments p0-p1 and q0-q1 to each other. */
function nearestOnSegments(p0: Vec3, p1: Vec3, q0: Vec3, q1: Vec3): [Vec3, Vec3] {
  const d1 = sub(p1, p0);
  const d2 = sub(q1, q0);
  const r = sub(p0, q0);
  const a = dot(d1, d1);
  const e = dot(d2, d2);
  const f = dot(d2, r);
  const clamp = (x: number) => Math.min(1, Math.max(0, x));
  let s = 0;
  let t = 0;
  if (a <= 1e-18 && e <= 1e-18) return [p0, q0];
  if (a <= 1e-18) t = clamp(f / e);
  else {
    const c = dot(d1, r);
    if (e <= 1e-18) s = clamp(-c / a);
    else {
      const b = dot(d1, d2);
      const den = a * e - b * b;
      s = den > 1e-18 ? clamp((b * f - c * e) / den) : 0;
      t = (b * s + f) / e;
      if (t < 0) {
        t = 0;
        s = clamp(-c / a);
      } else if (t > 1) {
        t = 1;
        s = clamp((b - c) / a);
      }
    }
  }
  return [addScaled(p0, d1, s), addScaled(q0, d2, t)];
}

/** Points either side of a join's end its stems are looked at over, for where they come nearest. */
const MEET_SPAN = 3;

/**
 * Where two stems meet near points `i` of `a` and `j` of `b`: the nearest their centre lines come over a few points
 * either side, the room between their barks there (mm; less than 0 where they pass into each other), and the place
 * halfway across that room, on the line between the two nearest points of the centre lines.
 */
export function meetingOf(a: Axis, i: number, b: Axis, j: number): { gapMm: number; at: Vec3 } {
  let best: { m: number; p: Vec3; q: Vec3; ra: number; rb: number } | null = null;
  const lo = (k: number) => Math.max(0, k - MEET_SPAN);
  const hi = (x: Axis, k: number) => Math.min(x.alive - 1, k + MEET_SPAN);
  for (let u = lo(i); u <= Math.max(lo(i), hi(a, i) - 1); u++) {
    for (let v = lo(j); v <= Math.max(lo(j), hi(b, j) - 1); v++) {
      const u1 = Math.min(u + 1, a.alive - 1);
      const v1 = Math.min(v + 1, b.alive - 1);
      const [p, q] = nearestOnSegments(centreOf(a, u), centreOf(a, u1), centreOf(b, v), centreOf(b, v1));
      const m = distance(p, q);
      if (!best || m < best.m) best = { m, p, q, ra: a.radiusMm[distance(p, centreOf(a, u)) <= distance(p, centreOf(a, u1)) ? u : u1]!, rb: b.radiusMm[distance(q, centreOf(b, v)) <= distance(q, centreOf(b, v1)) ? v : v1]! };
    }
  }
  const { m, p, q, ra, rb } = best!;
  const gapMm = m * 1000 - ra - rb;
  // across the room between the barks, halfway; where the centre lines meet, the middle of the two
  const at = m > 1e-9 ? add(p, scale(sub(q, p), (ra / 1000 + gapMm / 2000) / m)) : p;
  return { gapMm, at };
}

/** The nearest standing point of a stem to a place. */
export function nearestPoint(axis: Axis, at: Vec3): { i: number; m: number } {
  let best = { i: -1, m: Infinity };
  for (let i = 0; i < axis.alive; i++) {
    const m = distance(centreOf(axis, i), at);
    if (m < best.m) best = { i, m };
  }
  return best;
}

/**
 * The day a state reached `n` growing seasons after a bind on `day` begins: the end of that season's growth. A bind
 * made before the year's budburst counts that year's season as its first; one made after it, the next year's.
 */
export function seasonEndDay(cal: Calendar, model: GrowthModel, day: number, n: number): number {
  const d = cal.dateOf(day);
  const first = d.dayOfYear < param(model, 'phenology.budburstDoy') ? d.year : d.year + 1;
  return cal.dayOfYearDay(first + n - 1, param(model, 'phenology.growthEndDoy'));
}

/** The first day with this day of the year that comes after the end of the `n`th growing season from a bind on `day`. */
export function visitAfterSeasons(cal: Calendar, model: GrowthModel, day: number, n: number): number {
  const end = seasonEndDay(cal, model, day, n);
  const at = cal.dateOf(day);
  const year = cal.dateOf(end).year;
  const iso = (y: number) => `${String(y).padStart(4, '0')}-${String(at.month).padStart(2, '0')}-${String(at.dayOfMonth).padStart(2, '0')}`;
  const same = cal.dayOf(iso(year));
  return same > end ? same : cal.dayOf(iso(year + 1));
}

/** Refused at first: whether two species knit is a question the library holds no figure for. */
export function refuseAcrossTaxa(bindId: string, a: { plantId: string; taxonId: string }, b: { plantId: string; taxonId: string }): void {
  if (a.taxonId === b.taxonId) return;
  throw new Error(
    `bind "${bindId}": ${a.plantId} (${a.taxonId}) and ${b.plantId} (${b.taxonId}) are different taxa, and a join between two taxa is refused. Whether two species will knit is a question of how closely related they are, and the plant library holds no figure for it (docs/LIVING_STRUCTURE_JOINS.md, "Whether a join takes, and how soon"). Bind stems of one taxon.`,
  );
}

export class JoinBook {
  readonly joins: Join[] = [];
  readonly waiting = new Map<string, WaitingBind>();
  private readonly endsByAxis = new Map<string, JoinEnd[]>();

  get size(): number {
    return this.joins.length + this.waiting.size;
  }

  /**
   * A visit to make a planned bind. Where each plant has a stem within reach of the place, the join is made and
   * returned; otherwise the bind is left waiting, with how near each came, and null is returned.
   */
  attempt(world: JoinWorld, plan: BindPlan, eventId: string): Join | null {
    if (this.joins.some((j) => j.id === plan.id)) throw new Error(`bind "${plan.id}" is made twice`);
    const [pa, pb] = plan.plants.map((id) => world.plants.get(id));
    if (pa && pb) refuseAcrossTaxa(plan.id, { plantId: pa.id, taxonId: pa.taxonId }, { plantId: pb.id, taxonId: pb.taxonId });
    const stems = (p: Plant | undefined) =>
      p && p.status === 'alive'
        ? p.axisIds
            .map((id) => world.axes.get(id)!)
            .filter((a) => a.removedDay === null && a.alive > 0 && FRAMEWORK.has(a.role))
            .map((a) => ({ axis: a, ...nearestPoint(a, plan.at) }))
            .sort((x, y) => x.m - y.m)
        : [];
    const sa = stems(pa);
    const sb = pa === pb ? sa : stems(pb);
    // two different stems; of one plant, not a stem and the branch it bears where that branch leaves it near the place
    const meetAnyway = (x: Axis, y: Axis) => y.parent?.axisId === x.id && distance(centreOf(x, y.parent.pointIndex), plan.at) <= plan.reachM;
    let pair: [(typeof sa)[number], (typeof sa)[number]] | null = null;
    for (const a of sa) {
      if (a.m > plan.reachM) break;
      const b = sb.find((c) => c.axis !== a.axis && c.m <= plan.reachM && !meetAnyway(a.axis, c.axis) && !meetAnyway(c.axis, a.axis));
      if (b) {
        pair = [a, b];
        break;
      }
    }
    if (!pair) {
      const w = this.waiting.get(plan.id) ?? { plan, firstDay: world.day, visits: 0, lastDay: world.day, nearestM: [null, null] };
      w.visits++;
      w.lastDay = world.day;
      const nearB = pa === pb ? sa[1] : sb[0];
      w.nearestM = [sa[0]?.m ?? null, nearB?.m ?? null];
      this.waiting.set(plan.id, w);
      return null;
    }
    this.waiting.delete(plan.id);
    const [a, b] = pair;
    const taxonId = pa!.taxonId;
    const { model } = world.scenario.taxa.get(taxonId)!;
    const timing = joinTiming(plan.way, taxonId);
    // drawn in a fixed order from the planned place, whether it takes or not, so that the same bind always gives the same join
    const rng = placeRng(world.scenario.seed, plan.at.x, plan.at.y, plan.at.z, JOIN_SALT);
    const drawnTakes = rng.chance(timing.shareTaken.value!);
    const drawn = {} as Record<JoinStateAhead, number>;
    let last = 0;
    for (const s of JOIN_STATES_AHEAD) {
      const [lo, hi] = timing.seasonsTo[s].value!;
      // each state after the one before it, so that a join passes through every state in order
      last = Math.max(last + 1, rng.int(lo, hi));
      drawn[s] = last;
    }
    // a join sensitivity run sets these aside; the draws above are made all the same
    const setting = world.scenario.joinSetting;
    const takes = setting?.takes ?? drawnTakes;
    const seasons = setting?.seasonsAt ? seasonsAtEnd(timing, setting.seasonsAt) : drawn;
    const stateDays = {} as Record<JoinStateAhead, number>;
    for (const s of JOIN_STATES_AHEAD) stateDays[s] = seasonEndDay(world.calendar, model, world.day, seasons[s]);
    const diameterAt = (x: typeof a) => 2 * x.axis.radiusMm[x.i]!;
    const meeting = meetingOf(a.axis, a.i, b.axis, b.i);
    const tie: Tie | null =
      plan.way.heldBy === 'tied' ? { onDay: world.day, holds: [{ day: world.day, holdsMm: plan.tieHoldsMm ?? Math.max(diameterAt(a), diameterAt(b)) }], offDay: null } : null;
    const join: Join = {
      id: plan.id,
      eventId,
      taxonId,
      ends: [
        { plantId: a.axis.plantId, axisId: a.axis.id, pointIndex: a.i },
        { plantId: b.axis.plantId, axisId: b.axis.id, pointIndex: b.i },
      ],
      position: meeting.at,
      plannedAt: plan.at,
      day: world.day,
      way: plan.way,
      takes,
      seasons,
      stateDays,
      partedDay: null,
      partedBy: null,
      tie,
      bindMm: [diameterAt(a), diameterAt(b)],
      bindGapMm: meeting.gapMm,
      girth: [],
      below: [],
    };
    this.joins.push(join);
    for (const end of join.ends) {
      const list = this.endsByAxis.get(end.axisId);
      if (list) list.push(end);
      else this.endsByAxis.set(end.axisId, [end]);
    }
    return join;
  }

  /**
   * A cut kept the first `keep` points of an axis (0: the whole axis went), and what it took had no other way down to
   * roots. A join with an end at a point that went is parted that day, and the tie goes with the wood.
   */
  part(axisId: string, keep: number, day: number, causeId: string): void {
    for (const end of this.endsByAxis.get(axisId) ?? []) {
      if (end.pointIndex < keep) continue;
      const join = this.joins.find((j) => j.ends.includes(end))!;
      if (join.partedDay !== null) continue;
      join.partedDay = day;
      join.partedBy = causeId;
      // the tie goes with the wood: there is nothing left to hold together
      if (join.tie && join.tie.offDay === null) join.tie.offDay = day;
    }
  }

  /**
   * A cut split an axis and what was above it lives on as an axis of its own (`network.ts`): the ends of joins on it
   * at `keep` or beyond now stand on `toAxisId`, `keep` points lower.
   */
  moveEnds(fromAxisId: string, toAxisId: string, keep: number): void {
    const stay: JoinEnd[] = [];
    const moved: JoinEnd[] = [];
    for (const end of this.endsByAxis.get(fromAxisId) ?? []) {
      if (end.pointIndex < keep) {
        stay.push(end);
        continue;
      }
      end.axisId = toAxisId;
      end.pointIndex -= keep;
      moved.push(end);
    }
    this.endsByAxis.set(fromAxisId, stay);
    if (moved.length) this.endsByAxis.set(toAxisId, [...(this.endsByAxis.get(toAxisId) ?? []), ...moved]);
  }

  /** The joins that conduct on a day, from the state `from` on. */
  conducting(day: number, from: JoinStateAhead): Join[] {
    return this.joins.filter((j) => conductsOn(j, day, from));
  }

  /** Loosen or take off the tie of a join. Returns what the log says of it. */
  loosen(world: JoinWorld, joinId: string, release: TieRelease, holdsMm: number | undefined): string {
    const join = this.joins.find((j) => j.id === joinId);
    if (!join) return `nothing done: the join "${joinId}" has not been made`;
    const tie = join.tie;
    if (!tie) return `nothing done: the join "${joinId}" is ${join.way.heldBy}, not tied`;
    if (tie.offDay !== null) return `nothing done: the tie of "${joinId}" is already off`;
    if (release === 'remove') {
      tie.offDay = world.day;
      return `the tie of "${joinId}" taken off`;
    }
    const now = this.diameters(world, join);
    const was = tie.holds[tie.holds.length - 1]!.holdsMm;
    // the room the tie was first given over the thicker stem; none where it went on snug
    const room = tie.holds[0]!.holdsMm - Math.max(...join.bindMm);
    const to = holdsMm ?? (now ? Math.max(...now) + Math.max(0, room) : was);
    tie.holds.push({ day: world.day, holdsMm: to });
    return `the tie of "${joinId}" loosened to hold stems up to ${to.toFixed(0)} mm (it held up to ${was.toFixed(0)} mm)${now ? `, over stems of ${now.map((d) => d.toFixed(0)).join(' and ')} mm` : ''}`;
  }

  /** At a year's end, after the stems have thickened: each standing join's two diameters. */
  yearEnd(world: JoinWorld, year: number): void {
    for (const join of this.joins) {
      if (join.partedDay !== null) continue;
      const mm = this.diameters(world, join);
      if (!mm) continue;
      const [a, b] = join.ends.map((e) => world.axes.get(e.axisId)!);
      join.girth.push({ year, mm, gapMm: meetingOf(a!, join.ends[0].pointIndex, b!, join.ends[1].pointIndex).gapMm });
      const under = (end: JoinEnd) => {
        const axis = world.axes.get(end.axisId)!;
        return end.pointIndex > 0 && end.pointIndex - 1 < axis.alive ? 2 * axis.radiusMm[end.pointIndex - 1]! : null;
      };
      join.below.push({ year, mm: [under(join.ends[0]), under(join.ends[1])] });
    }
  }

  /** The diameters of the two stems at a join now, mm; null where either point is gone. */
  private diameters(world: JoinWorld, join: Join): [number, number] | null {
    const out: number[] = [];
    for (const end of join.ends) {
      const axis = world.axes.get(end.axisId)!;
      if (end.pointIndex >= axis.alive) return null;
      out.push(2 * axis.radiusMm[end.pointIndex]!);
    }
    return [out[0]!, out[1]!];
  }
}

/**
 * A join's states, each with the day it begins, up to `lastDay`: held from the bind; then grown over, merged wood and
 * a shared ring on the drawn days if it takes, or parted on the day it would have grown over if it does not; and
 * parted on the day a cut took either stem, with every state after that day dropped.
 */
export function statesOf(join: Join, lastDay = Infinity): StateFrom[] {
  const out: StateFrom[] = [{ state: 'held', day: join.day }];
  if (join.takes) for (const s of JOIN_STATES_AHEAD) out.push({ state: s, day: join.stateDays[s] });
  else out.push({ state: 'parted', day: join.stateDays.grown_over });
  let kept = out;
  if (join.partedDay !== null) {
    kept = out.filter((s) => s.day < join.partedDay! || (s.state === 'held' && s.day <= join.partedDay!));
    if (!kept.some((s) => s.state === 'parted')) kept.push({ state: 'parted', day: join.partedDay });
  }
  return kept.filter((s) => s.day <= lastDay);
}

/** The day a join begins to conduct, from the state `from` on; null where it never does (it does not take). */
export function conductsFromDay(join: Join, from: JoinStateAhead): number | null {
  return join.takes ? join.stateDays[from] : null;
}

/** Whether a join conducts on a day: it took, has reached the state `from`, and has not parted. */
export function conductsOn(join: Join, day: number, from: JoinStateAhead): boolean {
  const d = conductsFromDay(join, from);
  return d !== null && day >= d && (join.partedDay === null || day < join.partedDay);
}

/** The state of a join on a day; null before it was made. */
export function stateOn(join: Join, day: number): JoinState | null {
  let at: JoinState | null = null;
  for (const s of statesOf(join)) if (s.day <= day) at = s.state;
  return at;
}

/** The diameter of stem the tie holds without pressing on a day, mm; null where it is off or not yet on. */
export function tieHoldsOn(tie: Tie, day: number): number | null {
  if (day < tie.onDay || (tie.offDay !== null && day >= tie.offDay)) return null;
  let w: number | null = null;
  for (const c of tie.holds) if (c.day <= day) w = c.holdsMm;
  return w;
}

/**
 * Both stems lie on a member or cable at the join: a tie there goes round the support behind them too, as a gardener
 * ties a crossing to the frame, since nothing can pass between a stem and the face it is pressed on. Wording only:
 * nothing in the growth depends on it.
 */
export function liesOnMember(world: { readonly axes: ReadonlyMap<string, Axis> }, join: Join): boolean {
  return join.ends.every((e) => {
    const away = world.axes.get(e.axisId)?.away[e.pointIndex];
    return !!away && Math.hypot(away.x, away.y, away.z) > 0.5;
  });
}

/**
 * Where a tie bites: each year's end at which a stem at the join is thicker than the tie holding it, the first of
 * each stretch the tie stood at one size. The tie is not modelled as harming the stem; this is a warning only.
 */
export function tieBites(join: Join, cal: Calendar): { year: number; stemMm: number; holdsMm: number }[] {
  const tie = join.tie;
  if (!tie) return [];
  const out: { year: number; stemMm: number; holdsMm: number; since: number }[] = [];
  for (const g of join.girth) {
    const day = cal.dayOfYearDay(g.year + 1, 1) - 1;
    const w = tieHoldsOn(tie, day);
    if (w === null) continue;
    const stem = Math.max(...g.mm);
    if (stem <= w) continue;
    const since = tie.holds.filter((c) => c.day <= day).length;
    if (out.some((b) => b.since === since)) continue;
    out.push({ year: g.year, stemMm: stem, holdsMm: w, since });
  }
  return out.map(({ year, stemMm, holdsMm }) => ({ year, stemMm, holdsMm }));
}

/**
 * The provisional figures the joins of a run rest on: each method's row once, for each taxon it was used on; and,
 * where a join conducted by `lastDay`, the state it conducts from and how the pipes split at it.
 */
export function joinProvenance(joins: readonly Join[], conducted: { lastDay: number; from: JoinStateAhead } | null = null): ProvenanceEntry[] {
  const seen = new Map<string, Join>();
  for (const j of joins) seen.set(`${j.taxonId} ${joinWayKey(j.way)}`, j);
  const out = [...seen].flatMap(([key, j]) => collectProvenance(`joins ${key}`, joinTiming(j.way, j.taxonId)));
  if (conducted && joins.some((j) => conductsOn(j, Math.min(conducted.lastDay, conductsFromDay(j, conducted.from) ?? -1), conducted.from))) out.push(...collectProvenance('joins conducting', { from: JOIN_CONDUCTS_FROM, split: PIPE_SPLIT_POWER }));
  return out;
}

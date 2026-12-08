/** Turn the state of a simulation into the render-data contract. */
import type { Vec3 } from '../math/vec3.ts';
import { summariseProvenance } from '../provenance.ts';
import { RENDER_CONTRACT, type RenderAppendage, type RenderData, type RenderFlower, type RenderFruit, type RenderJoin, type RenderLeaf, type RenderSeason, type RenderStem, type Triple } from '../render/contract.ts';
import type { Simulation } from './engine.ts';
import { conductsFromState } from './join-model.ts';
import { joinProvenance, statesOf } from './joins.ts';
import type { OnCutPiece } from './types.ts';
import { modelProvenance, param } from './model.ts';
import { throughNewYear, windowFrom, windowTo } from './windows.ts';

const triple = (v: Vec3): Triple => [v.x, v.y, v.z];
// adding zero turns a rounded -0 into 0, which is what JSON would make of it anyway
const round = (x: number, places: number) => Math.round(x * 10 ** places) / 10 ** places + 0;
/** A direction, to four places: enough to draw by, and a quarter of the text. */
const unit = (v: Vec3): Triple => [round(v.x, 4), round(v.y, 4), round(v.z, 4)];
/** A place, to a hundredth of a millimetre. */
const point = (v: Vec3): Triple => [round(v.x, 5), round(v.y, 5), round(v.z, 5)];

/** The stem a piece cut off an axis is drawn as: piece `k` of `axisId`'s `cutOff`. */
export const cutPieceId = (axisId: string, k: number): string => `${axisId}~cut${k}`;

type Placed = { axisId: string; pointIndex: number; cutOff?: OnCutPiece };
/**
 * How the radius of a stem point is spread over its life in the drawing (the contract's `thickening.exponent`):
 * radius(t) = tip + (final - tip) * ((t - born) / (lastDay - born)) ^ exponent. The engine thickens a stem once a year
 * and keeps only its radius now; this curve is how the drawing, and the report of where a stem presses into the
 * structure (presses.ts), fill in the years between.
 */
export const DRAWN_THICKENING_EXPONENT = 1.35;

/**
 * The way each held point of a stem thickens out from its support, as drawn: the `away` it was laid with, except at
 * the few points where that would take it into what it lies on (`Timber.thickeningAway`). Free points (away zero) are
 * left as they are. The engine's own record is not changed: side shoots and leaves are placed from it.
 */
function drawnAway(sim: Simulation, contact: readonly Vec3[], away: readonly Vec3[], radiusMm: readonly number[]): Vec3[] {
  return away.map((w, i) => (w.x * w.x + w.y * w.y + w.z * w.z > 0.25 ? sim.timber.thickeningAway(contact[i]!, w, radiusMm[i]! / 1000) : w));
}

/** The stem an organ is drawn on, and its point there: a piece a cut took off, where it went with one. */
const stemOf = (o: { axisId: string; cutOff?: OnCutPiece }): string => (o.cutOff ? cutPieceId(o.axisId, o.cutOff.piece) : o.axisId);
const pointOf = (o: Placed): number => (o.cutOff ? o.cutOff.pointIndex : o.pointIndex);

export function toRenderData(sim: Simulation): RenderData {
  const cal = sim.calendar;
  const lastDay = Math.max(0, sim.day);
  const lastYear = cal.dateOf(lastDay).year;
  const data: RenderData = {
    contract: RENDER_CONTRACT,
    scenario: sim.scenario.name,
    start: sim.scenario.start,
    lastDay,
    frame: 'right-handed, metres, x east, y north, z up',
    plants: [],
    stems: [],
    leaves: [],
    flowers: [],
    fruits: [],
    appendages: [],
    seasons: [],
    events: sim.events.map((e) => ({ day: e.day, date: e.date, plantId: e.plantId, type: e.type, outcome: e.outcome })),
    thickening: { tipRadiusMm: 2, exponent: DRAWN_THICKENING_EXPONENT },
    statement: 'A scenario, not a forecast. Growth rates, dates and flowering chances are provisional assumptions that have not been measured on plants.',
    assumptions: summariseProvenance([]),
  };

  const provenance = [];
  const counted = new Set<string>();
  for (const plant of sim.plants.values()) {
    const taxon = sim.scenario.taxa.get(plant.taxonId)!;
    const { profile, model } = taxon;
    if (!counted.has(plant.taxonId)) provenance.push(...modelProvenance(model));
    counted.add(plant.taxonId);
    // bring thickness up to the last day; it only ever grows, so this is safe to repeat
    sim.thicken(plant);
    data.thickening.tipRadiusMm = Math.sqrt(param(model, 'thickening.tipRadiusSquaredMm2'));
    data.plants.push({ id: plant.id, taxonId: plant.taxonId, label: profile.names.label, stationId: plant.stationId, plantedDay: plant.plantedDay, leafHabit: profile.leafHabit.value, flowerDisplay: profile.flowering.display });

    for (let year = plant.firstPlantedYear; year <= lastYear; year++) {
      const doy = (d: number) => cal.dayOfYearDay(year, d);
      const flush = param(model, 'phenology.leafFlushDoy');
      const colour = param(model, 'phenology.autumnColourDoy');
      const fall = param(model, 'phenology.leafFallDoy');
      const season: RenderSeason = {
        plantId: plant.id,
        year,
        budburstDay: doy(param(model, 'phenology.budburstDoy')),
        growthEndDay: doy(param(model, 'phenology.growthEndDoy')),
        // a flush that runs through the new year began the year before; a colouring or a fall that does ends the year after
        leafFlush: windowTo(cal, flush, year),
        autumnColour: windowFrom(cal, colour, year),
        leafFall: windowFrom(cal, fall, year),
      };
      // and what of last year's fall runs on into this year, or of next year's flush begins in it, is said in this year's entry
      if (throughNewYear(fall)) {
        season.autumnColourBefore = windowFrom(cal, colour, year - 1);
        season.leafFallBefore = windowFrom(cal, fall, year - 1);
      }
      if (throughNewYear(flush)) season.leafFlushAfter = windowTo(cal, flush, year + 1);
      data.seasons.push(season);
    }

    for (const id of plant.axisIds) {
      const a = sim.axes.get(id)!;
      if (a.contact.length < 2) continue;
      // the contract has no word for a flowering side shoot yet: it is short flowering wood, which is what it calls a spur
      const stem: RenderStem = { id: a.id, plantId: plant.id, parentId: a.parent?.axisId ?? null, role: a.role, order: a.order, contact: [], away: [], bornDay: [], removedDay: [], radiusMm: [] };
      // a part a cut left living through a join: its base is a cut face from the day of the cut
      if (a.cutFrom) stem.baseCutDay = a.cutFrom.day;
      const away = drawnAway(sim, a.contact, a.away, a.radiusMm);
      for (let i = 0; i < a.contact.length; i++) {
        const c = a.contact[i]!;
        const w = away[i]!;
        stem.contact.push(round(c.x, 5), round(c.y, 5), round(c.z, 5));
        stem.away.push(round(w.x, 4), round(w.y, 4), round(w.z, 4));
        stem.bornDay.push(a.bornDayAt[i]!);
        stem.removedDay.push(a.removedDayAt[i] ?? -1);
        stem.radiusMm.push(round(a.radiusMm[i]!, 2));
      }
      data.stems.push(stem);
      // what cuts took off it, each drawn as a stem of its own from the cut end until the day it went
      (a.cutOff ?? []).forEach((piece, k) => {
        const cut: RenderStem = { id: cutPieceId(a.id, k), plantId: plant.id, parentId: a.id, role: a.role, order: a.order, contact: [], away: [], bornDay: [], removedDay: [], radiusMm: [] };
        const pieceAway = drawnAway(sim, piece.contact, piece.away, piece.radiusMm);
        for (let i = 0; i < piece.contact.length; i++) {
          const c = piece.contact[i]!;
          const w = pieceAway[i]!;
          cut.contact.push(round(c.x, 5), round(c.y, 5), round(c.z, 5));
          cut.away.push(round(w.x, 4), round(w.y, 4), round(w.z, 4));
          cut.bornDay.push(piece.bornDayAt[i]!);
          cut.removedDay.push(piece.removedDayAt[i] ?? -1);
          cut.radiusMm.push(round(piece.radiusMm[i]!, 2));
        }
        data.stems.push(cut);
      });
    }
  }

  for (const leaf of sim.leaves) {
    const out: RenderLeaf = { plantId: leaf.plantId, stemId: stemOf(leaf), position: triple(leaf.position), direction: triple(leaf.direction), lengthM: round(leaf.lengthM, 3), firstYear: leaf.firstYear, lastYear: leaf.lastYear, evergreen: leaf.evergreen, bornDay: leaf.bornDay, removedDay: leaf.removedDay ?? -1 };
    if (leaf.form !== undefined) out.form = leaf.form;
    out.stemPoint = pointOf(leaf);
    data.leaves.push(out);
  }

  for (const bud of sim.buds) {
    if (bud.openDay === null || !bud.position) continue;
    const out: RenderFlower = {
      plantId: bud.plantId,
      stemId: stemOf(bud),
      position: triple(bud.position),
      lengthM: round(bud.lengthM, 3),
      year: bud.floweringYear,
      developDay: bud.developDay,
      openDay: bud.openDay,
      // a flower cut off, or killed with its plant, is gone from that day
      spentDay: bud.spentDay ?? bud.endedDay ?? -1,
    };
    if (bud.direction) out.direction = unit(bud.direction);
    if (bud.form !== undefined) out.form = bud.form;
    if (bud.pointIndex !== null) out.stemPoint = bud.cutOff ? bud.cutOff.pointIndex : bud.pointIndex;
    data.flowers.push(out);
  }

  for (const fruit of sim.fruits) {
    const out: RenderFruit = { plantId: fruit.plantId, stemId: stemOf(fruit), position: point(fruit.position), lengthM: round(fruit.lengthM, 3), year: fruit.year, swell: [fruit.swell[0], fruit.swell[1]], ripen: [fruit.ripen[0], fruit.ripen[1]], removedDay: fruit.removedDay ?? -1 };
    if (fruit.direction) out.direction = unit(fruit.direction);
    out.stemPoint = pointOf(fruit);
    if (fruit.form !== undefined) out.form = fruit.form;
    data.fruits.push(out);
  }

  for (const a of sim.appendages) {
    const out: RenderAppendage = { plantId: a.plantId, stemId: stemOf(a), kind: a.kind, position: point(a.position), direction: unit(a.direction), lengthM: round(a.lengthM, 4), holding: a.holding, stemPoint: pointOf(a), bornDay: a.bornDay, removedDay: a.removedDay ?? -1 };
    if (a.heldDiameterMm !== null) out.heldDiameterMm = round(a.heldDiameterMm, 1);
    data.appendages.push(out);
  }

  // joins only where there are any, so that a run with none is exactly as it was
  if (sim.joins.joins.length) {
    data.joins = sim.joins.joins.map((j): RenderJoin => {
      const states = statesOf(j, lastDay);
      const out: RenderJoin = {
        id: j.id,
        position: point(j.position),
        ends: [
          { plantId: j.ends[0].plantId, stemId: j.ends[0].axisId, stemPoint: j.ends[0].pointIndex },
          { plantId: j.ends[1].plantId, stemId: j.ends[1].axisId, stemPoint: j.ends[1].pointIndex },
        ],
        day: j.day,
        how: j.way.how,
        heldBy: j.way.heldBy,
        bark: j.way.bark,
        states,
        tie: j.tie ? { onDay: j.tie.onDay, offDay: j.tie.offDay !== null && j.tie.offDay <= lastDay ? j.tie.offDay : -1, holds: j.tie.holds.filter((w) => w.day <= lastDay).map((w) => ({ day: w.day, holdsMm: round(w.holdsMm, 1) })) } : null,
        timings: 'provisional',
      };
      const parted = states.find((s) => s.state === 'parted');
      if (parted) out.partedBy = parted.day === j.partedDay ? 'cut' : 'did_not_take';
      return out;
    });
    provenance.push(...joinProvenance(sim.joins.joins, { lastDay, from: conductsFromState(sim.scenario) }));
  }

  data.assumptions = summariseProvenance(provenance);
  return data;
}

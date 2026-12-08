/**
 * The reader of a taxon's observations: `species/<id>/observations.json`. docs/LIVING_STRUCTURE_OBSERVATIONS.md.
 *
 *   { "schemaVersion": 1, "taxonId": "<id>", "observations": [ { "id": "<id>.<source>.<what>", ... } ] }
 *
 * An observation is one thing somebody measured or stated, with who says so and whether that was read. It is
 * evidence, so its status is one of the four that need a source. A figure chosen to make something run is not an
 * observation and has no place here.
 *
 * Portable: nothing here touches the file system. `loadObservations` in `../node/load-taxa.ts` reads the folder.
 */
import { z } from 'zod';
import {
  AGE_CLOCK,
  EVIDENCE_NEEDS_SOURCE,
  EVIDENCE_STATUS,
  JOIN_BARK,
  JOIN_HELD_BY,
  JOIN_METHOD,
  JOIN_STATE,
  MEASURED_FROM,
  NOT_SAID,
  OBSERVATION_QUANTITY,
  OBSERVATION_STATISTIC,
  OBSERVATION_UNIT,
  PLANT_PART,
  ROOTED_IN,
  STEM_CUT,
  STEM_JOINED,
  STEM_SUPPORT,
  SUBJECT_RELATION,
  WOOD_LOADING,
} from '../vocab.ts';
import type { ObservationFile } from './types.ts';

const slug = z.string().regex(/^[a-z0-9]+(-[a-z0-9]+)*$/, 'ids are lower-case ASCII words joined by hyphens');
const observationId = z.string().regex(/^[a-z0-9]+(-[a-z0-9]+)*(\.[a-z0-9]+(-[a-z0-9]+)*)+$/, 'an observation id is the taxon id and words joined by dots: salix-alba.mylo2023.diameter-foot');
const isoDate = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, 'dates are ISO: 2027-04-01');
const text = z.string().min(1);

const figure = z.union([
  z.number(),
  z.tuple([z.number(), z.number()]).refine(([a, b]) => a <= b, 'a range is [low, high]'),
]);

const orNotSaid = <T extends readonly [string, ...string[]]>(words: T) => z.enum([...words, NOT_SAID] as [string, ...string[]]);

const grown = z.strictObject({
  rootedIn: orNotSaid(ROOTED_IN),
  support: orNotSaid(STEM_SUPPORT),
  cut: orNotSaid(STEM_CUT),
  joined: orNotSaid(STEM_JOINED),
  where: text.optional(),
});

const observation = z
  .strictObject({
    id: observationId,
    quantity: z.enum(OBSERVATION_QUANTITY),
    value: figure.nullable(),
    unit: text,
    statistic: z.enum(OBSERVATION_STATISTIC),
    spread: z.strictObject({ kind: z.enum(['interquartile_range', 'standard_deviation']), value: z.number().nonnegative() }).optional(),
    n: z.number().int().positive().nullable(),
    says: text,
    subject: z.strictObject({ name: text, relation: z.enum(SUBJECT_RELATION), part: z.enum(PLANT_PART) }),
    age: z
      .strictObject({ years: figure, about: z.boolean(), clock: z.enum(AGE_CLOCK), basis: text.optional() })
      .nullable(),
    at: z.strictObject({ from: z.enum(MEASURED_FROM), m: z.number().nonnegative().optional() }),
    grown,
    join: z
      .strictObject({
        other: text,
        method: orNotSaid(JOIN_METHOD),
        heldBy: orNotSaid(JOIN_HELD_BY),
        bark: orNotSaid(JOIN_BARK),
        state: z.enum(JOIN_STATE).optional(),
      })
      .optional(),
    loading: z.enum(WOOD_LOADING).optional(),
    overYears: z.number().positive().optional(),
    atDiameterMm: figure.optional(),
    counted: z.enum(AGE_CLOCK).optional(),
    status: z.enum(EVIDENCE_STATUS),
    source: text,
    read: z.boolean(),
    via: z.string().regex(/^https:\/\//, 'an account read is an https URL').optional(),
    note: text.optional(),
    record: z
      .strictObject({ site: text, planted: isoDate, measured: isoDate, structure: text, line: z.number().int().positive() })
      .optional(),
  })
  .superRefine((o, ctx) => {
    const issue = (path: string, message: string) => ctx.addIssue({ code: 'custom', path: [path], message });
    const join = o.quantity.startsWith('join_');

    if (!EVIDENCE_NEEDS_SOURCE.includes(o.status)) issue('status', `an observation is evidence: its status is one of ${EVIDENCE_NEEDS_SOURCE.join(', ')}, never "${o.status}"`);
    if (o.status === 'measured' && !o.record) issue('record', 'status "measured" is Bower\'s own measurement and says where it came from: site, dates, structure and record line');
    if (o.record && o.status !== 'measured') issue('record', 'only Bower\'s own measurements, status "measured", carry a record');
    if (o.read && o.status !== 'measured' && !/^https:\/\//.test(o.source)) issue('source', 'a source that was read is an https URL; only Bower\'s own measurement may name its record line instead');
    if (!o.read && !o.via) issue('via', 'a figure whose source was not read names the account that was, as an https URL');

    if (o.unit !== OBSERVATION_UNIT[o.quantity]) issue('unit', `${o.quantity} is written in ${OBSERVATION_UNIT[o.quantity]}`);
    if (o.value === null && o.quantity !== 'join_seen') issue('value', 'only join_seen may leave its value empty, where the source says joins were seen and not how many');
    if (o.value === null && o.statistic !== NOT_SAID) issue('statistic', 'an empty value has no statistic: write not_said');
    if (o.statistic === 'range' && !Array.isArray(o.value)) issue('value', 'a range is [low, high]');
    if ((o.statistic === 'median' || o.statistic === 'mean' || o.statistic === 'single') && Array.isArray(o.value)) issue('value', `a ${o.statistic} is one figure`);
    if (o.statistic === 'single' && o.n !== null && o.n !== 1) issue('n', 'a single stem is n 1');
    if ((o.statistic === 'count') !== (o.quantity === 'join_seen' && o.value !== null)) issue('statistic', 'a count of pairs seen joined, and only that, is a count');
    if (o.spread && o.statistic !== 'median' && o.statistic !== 'mean') issue('spread', 'a spread goes with a median or a mean');
    if (o.quantity.endsWith('_share_taken') || o.quantity.endsWith('_gain')) {
      for (const v of Array.isArray(o.value) ? o.value : o.value === null ? [] : [o.value]) if (v < 0 || (o.quantity === 'join_share_taken' && v > 1)) issue('value', `${o.quantity} is a share: 0.5 is a half`);
    }

    if (join && !o.join) issue('join', `${o.quantity} says what was joined and how`);
    if (!join && o.join) issue('join', `only an observation of a join has join details, not ${o.quantity}`);
    if (o.quantity === 'join_seasons_to_state' && !o.join?.state) issue('join', 'join_seasons_to_state names the state reached');
    if (o.quantity === 'join_seasons_to_state' && !o.counted) issue('counted', 'join_seasons_to_state says what its season is counted from');
    if (o.quantity !== 'join_seasons_to_state' && o.counted) issue('counted', 'only join_seasons_to_state says what its season is counted from');
    if ((o.quantity === 'join_strength' || o.quantity === 'green_wood_strength') !== (o.loading !== undefined)) issue('loading', 'a strength, and only a strength, says how it was loaded');
    if (o.quantity.endsWith('_gain') !== (o.overYears !== undefined)) issue('overYears', 'a gain, and only a gain, says the years it was gained over');
    if ((o.quantity === 'bend_radius') !== (o.atDiameterMm !== undefined)) issue('atDiameterMm', 'a bend radius, and only a bend radius, says the stem diameter it was found at');
    if ((o.at.from === 'ground' || o.at.from === 'join') !== (o.at.m !== undefined)) issue('at', 'a distance is given from the ground or from a join, and only then');
  });

export const observationFileSchema = z
  .strictObject({
    schemaVersion: z.literal(1),
    taxonId: slug,
    observations: z.array(observation).min(1),
  })
  .superRefine((f, ctx) => {
    const seen = new Set<string>();
    f.observations.forEach((o, i) => {
      if (!o.id.startsWith(`${f.taxonId}.`)) ctx.addIssue({ code: 'custom', path: ['observations', i, 'id'], message: `an observation id begins with its file's taxon id, "${f.taxonId}."` });
      if (seen.has(o.id)) ctx.addIssue({ code: 'custom', path: ['observations', i, 'id'], message: `"${o.id}" is used twice` });
      seen.add(o.id);
    });
  });

/** Parse and validate one taxon's observations. Throws with a readable list of every problem. */
export function parseObservations(json: unknown, origin = 'observations'): ObservationFile {
  const result = observationFileSchema.safeParse(json);
  if (!result.success) {
    const lines = result.error.issues.map((i) => `  ${i.path.join('.') || '(root)'}: ${i.message}`);
    throw new Error(`${origin} is not a valid file of observations:\n${lines.join('\n')}`);
  }
  return result.data as ObservationFile;
}

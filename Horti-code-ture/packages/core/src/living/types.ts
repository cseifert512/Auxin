/**
 * Observations of living stems, and the shape of every answer given from them.
 * docs/LIVING_STRUCTURE_OBSERVATIONS.md.
 *
 * Types only. The questions (`./questions.ts`) import nothing from here at run time, so a caller can load them in
 * Node without this package's dependencies installed, as `attachment.ts` is loaded. The reader that checks a file
 * of observations is `./schema.ts`, and it needs zod.
 */
import type {
  AgeClock,
  EvidenceStatus,
  JoinBark,
  JoinHeldBy,
  JoinMethod,
  JoinState,
  MeasuredFrom,
  ObservationQuantity,
  ObservationStatistic,
  PlantPart,
  RootedIn,
  StemCut,
  StemJoined,
  StemSupport,
  SubjectRelation,
  WoodLoading,
} from '../vocab.ts';

export type NotSaid = 'not_said';

/** A number, or a low and a high. */
export type Figure = number | [number, number];

/** How a stem was grown, or is to be: four things said apart. An observation may say `not_said` of any. */
export interface Grown {
  rootedIn: RootedIn | NotSaid;
  support: StemSupport | NotSaid;
  cut: StemCut | NotSaid;
  joined: StemJoined | NotSaid;
  /** The place, in words, where an observation was made. */
  where?: string | undefined;
}

/** How a stem is to be grown, as a question gives it: all four said. */
export interface GrownAsked {
  rootedIn: RootedIn;
  support: StemSupport;
  cut: StemCut;
  joined: StemJoined;
}

/** How old the plant, the join or the wood was when observed, and counted from what. */
export interface Age {
  years: Figure;
  /** The source gives the age as "about", or it was worked out here. */
  about: boolean;
  clock: AgeClock;
  /** How the age was arrived at, where it is not the source's own figure. */
  basis?: string | undefined;
}

/** Where on the stem: a distance in metres above the ground or above a join, breast height, or not said. */
export interface At {
  from: MeasuredFrom;
  m?: number | undefined;
}

/** The plant an observation was made on. */
export interface Subject {
  /** As the source names it. */
  name: string;
  relation: SubjectRelation;
  part: PlantPart;
}

/** For an observation of a join: what it joined, and how. */
export interface JoinDetail {
  /** The other plant: a taxon id of this library, or a name as the source gives it. */
  other: string;
  method: JoinMethod | NotSaid;
  heldBy: JoinHeldBy | NotSaid;
  bark: JoinBark | NotSaid;
  /** The state reached: required for `join_seasons_to_state`. */
  state?: JoinState | undefined;
}

/** Where one of Bower's own measurements came from. Required for status `measured`, and only for it. */
export interface BowerRecord {
  site: string;
  /** ISO dates. */
  planted: string;
  measured: string;
  /** The structure folder or release the stem belongs to. */
  structure: string;
  /** The line of that working copy's record.jsonl the measurement was taken from. */
  line: number;
}

/** One thing somebody measured or stated. */
export interface Observation {
  /** Unique in the library, beginning with the taxon id of the file it is in. */
  id: string;
  quantity: ObservationQuantity;
  /** Null only for `join_seen` where the source says joins were seen and not how many. */
  value: Figure | null;
  unit: string;
  statistic: ObservationStatistic;
  /** The spread the source gives beside a median or a mean. */
  spread?: { kind: 'interquartile_range' | 'standard_deviation'; value: number } | undefined;
  /** How many stems, pairs or test pieces. Null where the source does not say. */
  n: number | null;
  /** The source's own figure or words, as given. */
  says: string;
  subject: Subject;
  /** Null where the source does not say. */
  age: Age | null;
  at: At;
  grown: Grown;
  join?: JoinDetail | undefined;
  loading?: WoodLoading | undefined;
  /** For a gain: the years it was gained over. */
  overYears?: number | undefined;
  /** For a bend radius: the stem diameter it was found at, mm. */
  atDiameterMm?: Figure | undefined;
  /** For `join_seasons_to_state`: what the season is counted from. */
  counted?: AgeClock | undefined;
  /** The library's evidence status. An observation is evidence, so it is never a choice and never unknown. */
  status: EvidenceStatus;
  /** Where the figure comes from: a URL, or a citation where the source itself was not opened. */
  source: string;
  /** Whether that source was itself opened and the figure found in it. */
  read: boolean;
  /** Where the source was not read: the account that was, which tells of it. */
  via?: string | undefined;
  note?: string | undefined;
  record?: BowerRecord | undefined;
}

/** One taxon's file of observations: `species/<id>/observations.json`. */
export interface ObservationFile {
  schemaVersion: 1;
  taxonId: string;
  observations: Observation[];
}

/** One end of a low and a high: the figure and the observation it came from. */
export interface End {
  value: number;
  from: string;
}

/** A low and a high, each naming the observation it came from. */
export interface Span {
  low: End;
  high: End;
  unit: string;
}

/** An observation an answer rests on, and how it was used. */
export type Used = Observation & { how: string };

/** An observation that bears on a question and could not answer it. */
export type Aside = Observation & {
  whyNot: string;
  /**
   * Seasons since planting at which it would have answered, a low and a high, where the stock's age lets that be
   * worked out. Null otherwise.
   */
  wouldAnswerAt: [number, number] | null;
};

/** Every answer from observations has these parts. */
export interface LivingAnswer<V> {
  question: 'thickness' | 'leader' | 'bend' | 'join' | 'green_wood';
  /** False is unknown. There is never a default. */
  known: boolean;
  /** Null when not known. */
  value: V | null;
  /** One sentence in plain words, to quote. */
  why: string;
  restsOn: Used[];
  /** The age asked is beyond every age observed: then the answer is unknown. */
  pastObservedAges: boolean;
  /** What was observed was grown differently from what was asked, or how it was grown is not said. */
  grownDifferently: boolean;
  /** Each difference in words: "observed in containers, asked in the ground". */
  differences: string[];
  alsoSeen: Aside[];
}

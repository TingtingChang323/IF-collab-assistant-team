// Shapes returned by src/ifcollab/api/server.py. Keep in sync with _public() and the routes there.

export type BehaviorId = string;

export interface Behavior {
  id: BehaviorId;
  name: string;
  color: string;
  color_dark: string;
}

export interface Sample {
  id: string;
  name: string;
  task_context: string;
}

export interface Codebook {
  version: string;
  markdown: string;
  /** rule id → rule text, e.g. "B1-C1" → "Adds a new reason…" */
  rules: Record<string, string>;
}

export interface Health {
  ready: boolean;
  model: string;
  detail?: string;
}

export type Step =
  | "UPLOADED" | "LOADED" | "DEIDENTIFIED" | "IDENTIFIED" | "AWAITING_REVIEW"
  | "REVIEWED" | "REVISED" | "METRICS" | "REPORTED";

export type RunStatus = "idle" | "running" | "completed" | "failed";

export interface Utterance {
  utt_id: string;
  turn: number;
  speaker: string;
  text: string;
}

export interface Label {
  label: BehaviorId;
  rules: string[];
  evidence: string;
  responds_to: string | null;
}

export interface LabelRecord {
  utt_id: string;
  labels: Label[];
  none_rule: string | null;
  rationale: string;
}

export type LabelMap = Record<string, LabelRecord>;

/** One row of GET /api/sessions (store.SUMMARY_FIELDS). */
export interface SessionSummary {
  id: string;
  title: string;
  parent: string | null;
  created: string;
  source: string;
  step: Step;
  run_status: RunStatus;
  guardrails: boolean;
  n_utterances: number;
}

export interface Versions {
  model: string;
  codebook: string;
  few_shot: string;
  prompt: string;
}

export interface BehaviorMetric {
  name: string;
  count: number;
  rate_per_100: number;
  n_speakers: number;
}

export interface Metrics {
  n_utterances: number;
  n_speakers: number;
  n_agent_failed: number;
  behaviors: Record<BehaviorId, BehaviorMetric>;
}

export interface DiffItem {
  utt_id: string;
  added: BehaviorId[];
  removed: BehaviorId[];
  comment: string | null;
}

export interface Session extends SessionSummary {
  error: string | null;
  task_context: string;
  reviewer: string;
  versions: Versions | null;
  metrics: Metrics | null;
  failures: Record<string, unknown>;
  transcript: Utterance[];
  labels: { agent: LabelMap; final: LabelMap };
  diff: { items: DiffItem[] } | null;
  next_run: "run1" | "run2" | null;
}

export interface ReviewItem {
  utt_id: string;
  agent_labels: BehaviorId[];
  human_labels: BehaviorId[];
  comment: string;
}

export interface ReviewExport {
  session_id: string;
  reviewer: string;
  exported_at: string;
  items: ReviewItem[];
}

export interface ReviewResponse {
  status: "saved";
  run: "running" | "busy";
}

/** Server-sent events the page reacts to. The agent emits more kinds; those are ignored here. */
export type RunEvent =
  | { type: "tool_result"; step: Step }
  | { type: "progress"; done: number; total: number }
  | { type: "done"; step: Step }
  | { type: "failed"; error: string }
  | { type: "idle" };

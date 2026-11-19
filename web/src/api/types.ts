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

export interface Session {
  id: string;
  created: string;
  source: string;
  step: Step;
  run_status: RunStatus;
  error: string | null;
  guardrails: boolean;
  task_context: string;
  reviewer: string;
  n_utterances: number;
  failures: Record<string, unknown>;
  transcript: Utterance[];
  labels: { agent: LabelMap; final: LabelMap };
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

import type { Step } from "@/api/types";

// Coaches see five stages; the pipeline steps (session.step) map onto them.
export const STAGES = ["Load discussion", "Remove names", "Identify behaviors", "Your review", "Write report"] as const;

/** Index of the stage in progress; STAGES.length means all done. */
export const STAGE_OF: Record<Step, number> = {
  UPLOADED: 0, LOADED: 1, DEIDENTIFIED: 2, IDENTIFIED: 3, AWAITING_REVIEW: 3,
  REVIEWED: 4, REVISED: 4, METRICS: 4, REPORTED: 5,
};

export const STATUS_TEXT: Record<Step, string> = {
  UPLOADED: "Loading the discussion…",
  LOADED: "Removing participant names…",
  DEIDENTIFIED: "Identifying behaviors…",
  IDENTIFIED: "Preparing your review…",
  AWAITING_REVIEW: "Ready for your review.",
  REVIEWED: "Updating explanations from your review…",
  REVISED: "Calculating group numbers…",
  METRICS: "Writing the coach report…",
  REPORTED: "Report ready.",
};

/** Steps where the run has stopped on purpose, so the status line still makes sense when idle. */
export const RESTING_STEPS: ReadonlySet<Step> = new Set(["AWAITING_REVIEW", "REPORTED"]);

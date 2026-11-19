import type { BehaviorId, LabelMap, LabelRecord, ReviewExport, Session } from "@/api/types";

export interface ReviewEntry {
  labels: BehaviorId[];
  comment: string;
}

/** utt_id → the reviewer's current labels and comment. */
export type ReviewState = Record<string, ReviewEntry>;

export type ReviewFilter = "all" | "labeled" | "changed" | "commented";

export const labelsOf = (rec: LabelRecord | undefined): BehaviorId[] => (rec ? rec.labels.map((l) => l.label) : []);

/** Agent labels as the starting point, overlaid with a saved draft for utterances that still exist. */
export function initialReviewState(session: Pick<Session, "transcript" | "labels">, draft: ReviewState | null): ReviewState {
  const state: ReviewState = {};
  for (const u of session.transcript) {
    state[u.utt_id] = draft?.[u.utt_id] ?? { labels: labelsOf(session.labels.agent[u.utt_id]), comment: "" };
  }
  return state;
}

/** Label order does not matter: only the set of behaviors counts as a change. */
export function sameLabels(a: readonly BehaviorId[], b: readonly BehaviorId[]): boolean {
  const before = new Set(a);
  const after = new Set(b);
  return before.size === after.size && [...before].every((id) => after.has(id));
}

export const isChanged = (agent: LabelMap, state: ReviewState, uttId: string): boolean =>
  !sameLabels(labelsOf(agent[uttId]), state[uttId]?.labels ?? []);

const hasComment = (state: ReviewState, uttId: string) => (state[uttId]?.comment.trim() ?? "") !== "";

/** Toggle one behavior, keeping labels in the canonical behavior order. */
export function toggleLabel(labels: BehaviorId[], id: BehaviorId, order: readonly BehaviorId[]): BehaviorId[] {
  const set = new Set(labels);
  if (set.has(id)) set.delete(id);
  else set.add(id);
  return order.filter((b) => set.has(b));
}

export function reviewCounts(agent: LabelMap, state: ReviewState) {
  const ids = Object.keys(state);
  return {
    total: ids.length,
    changed: ids.filter((id) => isChanged(agent, state, id)).length,
    commented: ids.filter((id) => hasComment(state, id)).length,
  };
}

export function matchesFilter(filter: ReviewFilter, agent: LabelMap, state: ReviewState, uttId: string): boolean {
  switch (filter) {
    case "all": return true;
    case "labeled": return labelsOf(agent[uttId]).length > 0;
    case "changed": return isChanged(agent, state, uttId);
    case "commented": return hasComment(state, uttId);
  }
}

export function buildExport(session: Pick<Session, "id" | "reviewer" | "transcript" | "labels">, state: ReviewState,
  now: Date = new Date()): ReviewExport {
  return {
    session_id: session.id,
    reviewer: session.reviewer,
    exported_at: now.toISOString(),
    items: session.transcript.map((u) => {
      const agent = labelsOf(session.labels.agent[u.utt_id]);
      const human = state[u.utt_id]?.labels ?? [];
      // The server compares label lists in order: an unchanged set is sent in the agent's order.
      return { utt_id: u.utt_id, agent_labels: agent, human_labels: sameLabels(agent, human) ? agent : human,
        comment: state[u.utt_id]?.comment ?? "" };
    }),
  };
}

// Drafts are a convenience only: storage may be unavailable, so every access is guarded.
const draftKey = (sessionId: string) => `review-draft:${sessionId}`;

export function loadDraft(sessionId: string): ReviewState | null {
  try {
    return JSON.parse(localStorage.getItem(draftKey(sessionId)) ?? "null") as ReviewState | null;
  } catch {
    return null;
  }
}

export function saveDraft(sessionId: string, state: ReviewState): void {
  try {
    localStorage.setItem(draftKey(sessionId), JSON.stringify(state));
  } catch {
    /* ignore */
  }
}

export function clearDraft(sessionId: string): void {
  try {
    localStorage.removeItem(draftKey(sessionId));
  } catch {
    /* ignore */
  }
}

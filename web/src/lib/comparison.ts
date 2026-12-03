import type { BehaviorId, Session } from "@/api/types";

export function discussionStats(session: Session, skill: BehaviorId) {
  const total = session.metrics?.n_utterances ?? 0;
  const metric = session.metrics?.behaviors[skill];
  if (!metric || total <= 0) return null;
  return { count: metric.count, total, rate: (100 * metric.count) / total };
}

export function rateChange(before: Session, after: Session, skill: BehaviorId): number | null {
  if (!before.versions?.codebook || before.versions.codebook !== after.versions?.codebook) return null;
  const baseline = discussionStats(before, skill);
  const followup = discussionStats(after, skill);
  if (!baseline || !followup) return null;
  return Math.round((followup.rate - baseline.rate) * 10) / 10;
}

export function discussionEvidence(session: Session, skill: BehaviorId) {
  if (!session.guardrails) return [];
  return session.transcript.flatMap((turn) => {
    const labels = session.labels.final[turn.utt_id]?.labels ?? [];
    const quotes = [...new Set(labels.filter((label) => label.label === skill && label.evidence.trim()
      && turn.text.includes(label.evidence)).map((label) => label.evidence))];
    return quotes.length ? [{ turn, quotes }] : [];
  });
}

export function isMatchedPair(before: Session, after: Session): boolean {
  return before.guardrails && after.guardrails && before.pair?.phase === "before" && after.pair?.phase === "after"
    && before.pair.peer_id === after.id && after.pair.peer_id === before.id;
}

export function speakerObservations(session: Session, skillIds: BehaviorId[]) {
  const observations = new Map<string, Map<BehaviorId, { turn: number; quote: string }>>();
  if (!session.guardrails) return observations;
  for (const { speaker } of session.transcript) observations.set(speaker, new Map());
  for (const id of skillIds) {
    for (const { turn, quotes } of discussionEvidence(session, id)) {
      const entry = observations.get(turn.speaker);
      if (entry && !entry.has(id)) entry.set(id, { turn: turn.turn, quote: quotes[0]! });
    }
  }
  return observations;
}

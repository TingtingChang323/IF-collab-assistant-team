import { describe, expect, it } from "vitest";
import type { Session } from "@/api/types";
import { discussionEvidence, discussionStats, isMatchedPair, rateChange, speakerObservations } from "./comparison";

function discussion(count: number, total: number, codebook = "v1.3"): Session {
  const label = { label: "B3", rules: [], evidence: "check I understand", responds_to: null };
  return {
    id: "sample", title: "Fixture", parent: null, source: "sample", created: "2026-12-02T00:00:00Z",
    step: "REPORTED", run_status: "completed", n_utterances: total, guardrails: true, improve: null,
    error: null, task_context: "", reviewer: "coach", failures: {}, diff: null, next_run: null,
    versions: { codebook, model: "fixture", few_shot: "", prompt: "" },
    metrics: { n_utterances: total, n_speakers: 3, n_agent_failed: 0, behaviors: {
      B3: { name: "Listening to Understand", count, rate_per_100: 100 * count / total, n_speakers: count },
    } },
    transcript: [{ utt_id: "1", turn: 1, speaker: "Speaker A", text: "Let me check I understand." }],
    labels: { agent: {}, final: { "1": { utt_id: "1", none_rule: null, rationale: "",
      labels: [label, label, { ...label, evidence: "not in the transcript" }],
    } } },
  };
}

describe("discussion comparison", () => {
  it("normalizes by each discussion's length and gives a signed change", () => {
    const earlier = discussion(1, 4);
    const followup = discussion(2, 5);
    expect(discussionStats(earlier, "B3")).toEqual({ count: 1, total: 4, rate: 25 });
    expect(discussionStats(followup, "B3")).toEqual({ count: 2, total: 5, rate: 40 });
    expect(rateChange(earlier, followup, "B3")).toBe(15);
    expect(rateChange(followup, earlier, "B3")).toBe(-15);
  });

  it("separates zero observations from missing data and incomparable rules", () => {
    const before = discussion(0, 4);
    expect(discussionStats(before, "B3")?.rate).toBe(0);
    expect(discussionStats(before, "B4")).toBeNull();
    expect(rateChange(before, discussion(2, 5, "v1.4"), "B3")).toBeNull();
    expect(rateChange(before, { ...discussion(2, 5), versions: null }, "B3")).toBeNull();
  });

  it("only shows valid quotes from reviewed labels with guardrails on", () => {
    const session = discussion(1, 4);
    expect(discussionEvidence(session, "B3").map(({ quotes }) => quotes)).toEqual([["check I understand"]]);
    expect(discussionEvidence(session, "B4")).toEqual([]);
    expect(discussionEvidence({ ...session, guardrails: false }, "B3")).toEqual([]);
  });
});

it("only matches reciprocal before and after links and keeps verbatim speaker observations", () => {
  const baseline: Session = { ...discussion(1, 4), id: "baseline", pair: { phase: "before", peer_id: "followup" } };
  const followup: Session = { ...discussion(2, 5), id: "followup", pair: { phase: "after", peer_id: "baseline" } };
  expect(isMatchedPair(baseline, followup)).toBe(true);
  expect(isMatchedPair(followup, baseline)).toBe(false);
  expect(isMatchedPair(baseline, { ...followup, pair: undefined })).toBe(false);
  expect(speakerObservations(baseline, ["B3"]).get("Speaker A")?.get("B3"))
    .toEqual({ turn: 1, quote: "check I understand" });
});

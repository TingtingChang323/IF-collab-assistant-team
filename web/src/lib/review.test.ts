import { describe, expect, it } from "vitest";
import type { LabelRecord } from "@/api/types";
import { buildExport, initialReviewState, isChanged, matchesFilter, reviewCounts, toggleLabel } from "./review";

const rec = (utt_id: string, labels: string[]): LabelRecord => ({
  utt_id, labels: labels.map((label) => ({ label, rules: [], evidence: "", responds_to: null })), none_rule: null, rationale: "",
});
const session = {
  id: "s1", reviewer: "ting",
  transcript: [{ utt_id: "u1", turn: 1, speaker: "Speaker A", text: "x" }, { utt_id: "u2", turn: 2, speaker: "Speaker B", text: "y" }],
  labels: { agent: { u1: rec("u1", ["B3", "B1"]), u2: rec("u2", []) }, final: {} },
};
const ORDER = ["B1", "B2", "B3", "B4", "B5"];

describe("review state", () => {
  it("starts from the agent's labels so an untouched review agrees with the agent", () => {
    const state = initialReviewState(session, null);
    expect(state.u1!.labels).toEqual(["B3", "B1"]);
    expect(reviewCounts(session.labels.agent, state)).toEqual({ total: 2, changed: 0, commented: 0 });
  });

  it("restores a draft but drops entries for utterances that are not in this transcript", () => {
    const draft = { u2: { labels: ["B2"], comment: "asks why" }, stale: { labels: ["B5"], comment: "" } };
    const state = initialReviewState(session, draft);
    expect(state.u2).toEqual(draft.u2);
    expect(state).not.toHaveProperty("stale");
  });

  it("does not count a reorder as a change: the diff and the improvement loop compare sets", () => {
    const state = { u1: { labels: ["B1", "B3"], comment: "" }, u2: { labels: [], comment: "" } };
    expect(isChanged(session.labels.agent, state, "u1")).toBe(false);
  });

  it("counts removing or adding a behavior as a change", () => {
    const state = { u1: { labels: ["B1"], comment: "" }, u2: { labels: ["B4"], comment: " " } };
    expect(reviewCounts(session.labels.agent, state)).toEqual({ total: 2, changed: 2, commented: 0 });
    expect(matchesFilter("labeled", session.labels.agent, state, "u2")).toBe(false);
  });

  it("toggles in canonical behavior order", () => {
    expect(toggleLabel(["B3"], "B1", ORDER)).toEqual(["B1", "B3"]);
    expect(toggleLabel(["B1", "B3"], "B1", ORDER)).toEqual(["B3"]);
  });

  it("exports every utterance with agent and human labels, which the server requires", () => {
    const state = { u1: { labels: ["B1"], comment: "only builds" }, u2: { labels: [], comment: "" } };
    const body = buildExport(session, state, new Date("2026-11-18T00:00:00Z"));
    expect(body).toEqual({
      session_id: "s1", reviewer: "ting", exported_at: "2026-11-18T00:00:00.000Z",
      items: [
        { utt_id: "u1", agent_labels: ["B3", "B1"], human_labels: ["B1"], comment: "only builds" },
        { utt_id: "u2", agent_labels: [], human_labels: [], comment: "" },
      ],
    });
  });

  it("sends an unchanged set in the agent's order, so the server does not ask the agent to revise it", () => {
    const state = { u1: { labels: ["B1", "B3"], comment: "" }, u2: { labels: [], comment: "" } };
    expect(buildExport(session, state).items[0]!.human_labels).toEqual(["B3", "B1"]);
  });
});

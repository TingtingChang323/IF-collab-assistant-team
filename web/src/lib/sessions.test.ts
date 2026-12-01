import { describe, expect, it } from "vitest";
import { groupByDate, matchesSearch, recentFirst, statusOf } from "./sessions";

describe("statusOf", () => {
  it("shows a failure even at a resting step, so a broken run is never mistaken for one awaiting review", () => {
    expect(statusOf({ step: "AWAITING_REVIEW", run_status: "failed", improve: null }).label).toBe("Failed");
  });

  it("asks for the coach's action only when the run has stopped at review", () => {
    expect(statusOf({ step: "AWAITING_REVIEW", run_status: "completed", improve: null }).tone).toBe("action");
    expect(statusOf({ step: "IDENTIFIED", run_status: "running", improve: null }).label).toBe("Running");
    expect(statusOf({ step: "REPORTED", run_status: "completed", improve: null }).label).toBe("Report ready");
  });

  it("flags a codebook proposal that waits for the coach, and stops flagging it once decided", () => {
    const improve = (status: "ready" | "applied") =>
      ({ requested: true, status, base_codebook: "v1.3", applied_version: null, error: null });
    expect(statusOf({ step: "REPORTED", run_status: "completed", improve: improve("ready") }).label).toBe("Codebook proposal");
    expect(statusOf({ step: "REPORTED", run_status: "completed", improve: improve("applied") }).label).toBe("Report ready");
  });
});

describe("groupByDate", () => {
  const now = new Date(2026, 10, 19, 9, 0); // local time, like the sidebar
  const at = (d: number, h = 12) => ({ created: new Date(2026, 10, d, h).toISOString() });

  it("splits on local calendar days, not 24-hour windows", () => {
    const groups = groupByDate([at(19, 1), at(18, 23), at(13), at(12, 23)], now);
    expect(groups.map((g) => [g.group, g.items.length])).toEqual([["Today", 1], ["This week", 2], ["Older", 1]]);
  });

  it("drops empty groups so the sidebar shows no bare headings", () => {
    expect(groupByDate([at(1)], now).map((g) => g.group)).toEqual(["Older"]);
  });
});

it("search matches title or source, ignoring case", () => {
  const s = { title: "Week 3 group", source: "sample:28a79969" };
  expect(matchesSearch(s, "WEEK")).toBe(true);
  expect(matchesSearch(s, "28a7")).toBe(true);
  expect(matchesSearch(s, "week 4")).toBe(false);
});

describe("recentFirst", () => {
  const s = (created: string, step: "REPORTED" | "AWAITING_REVIEW") =>
    ({ created, step, run_status: "completed", improve: null }) as const;

  it("puts a discussion waiting for the coach's review above newer finished ones, so it is not forgotten", () => {
    const waiting = s("2026-11-01T10:00:00Z", "AWAITING_REVIEW");
    const newer = s("2026-11-20T10:00:00Z", "REPORTED");
    expect(recentFirst([newer, waiting], 2)).toEqual([waiting, newer]);
  });

  it("otherwise shows the newest first and only as many as asked", () => {
    const old = s("2026-11-01T10:00:00Z", "REPORTED");
    const mid = s("2026-11-10T10:00:00Z", "REPORTED");
    const recent = s("2026-11-20T10:00:00Z", "REPORTED");
    expect(recentFirst([old, recent, mid], 2)).toEqual([recent, mid]);
  });
});

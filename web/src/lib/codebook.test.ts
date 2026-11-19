import { describe, expect, it } from "vitest";
import { bumpVersion, headingId, ruleHead, searchRules, sectionOfRule, sections, splitRuleIds } from "./codebook";

const MD = [
  "# Codebook (v1.3)", "intro",
  "## 1. Overall label rules", "- **R1.** One utterance.",
  "## 3. Behavior classes",
  "### B1. Building on Ideas", "- **B1-C1.** Adds a reason.",
  "## 5. Output format", "```json", "## not a heading", "```",
].join("\n");

describe("sections", () => {
  it("gives every rule's section the id that sectionOfRule points to, so a rule link always finds its section", () => {
    const ids = sections(MD).map((s) => s.id);
    expect(ids).toContain(sectionOfRule("R1"));
    expect(ids).toContain(sectionOfRule("B1-C1"));
  });

  it("does not split inside fenced code, where ## is example output, not a heading", () => {
    const out = sections(MD).find((s) => s.id === "section-5")!;
    expect(out.markdown).toContain("## not a heading");
    expect(sections(MD)).toHaveLength(4);
  });
});

describe("rule ids", () => {
  const known = new Set(["B2-N1", "R8"]);

  it("links only rules that exist, so a mistyped id in model output is not a dead link", () => {
    const parts = splitRuleIds("Rules B2-N1 and B9-C9; none rule R8.", known);
    expect(parts.filter((p) => p.ruleId).map((p) => p.ruleId)).toEqual(["B2-N1", "R8"]);
    expect(parts.map((p) => p.text).join("")).toBe("Rules B2-N1 and B9-C9; none rule R8.");
  });

  it("recognizes a rule head only in the codebook's bold form", () => {
    expect(ruleHead("B1-C2.")).toBe("B1-C2");
    expect(ruleHead("B1-C2")).toBeNull();
    expect(headingId("B4. Navigating Complexity")).toBe("behavior-B4");
  });

  it("search needs every word and matches ids too", () => {
    const rules = { "B1-N1": "Plain agreement or praise", "B3-C1": "Restates in own words" };
    expect(searchRules(rules, "plain praise").map(([id]) => id)).toEqual(["B1-N1"]);
    expect(searchRules(rules, "b3-c")).toHaveLength(1);
    expect(searchRules(rules, "  ")).toEqual([]);
  });
});

it("bumps the version like the server, so the Apply button names the version that will be written", () => {
  expect(bumpVersion("v1.3")).toBe("v1.4");
  expect(bumpVersion("v1.9")).toBe("v1.10");
});

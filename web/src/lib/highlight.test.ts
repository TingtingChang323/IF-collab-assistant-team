import { describe, expect, it } from "vitest";
import { highlight } from "./highlight";

const marked = (text: string, evidence: string[]) => highlight(text, evidence).filter((s) => s.marked).map((s) => s.text);

describe("highlight", () => {
  it("keeps the full text, so the reviewer never sees a shortened utterance", () => {
    const text = "I think the 7 matters because odd numbers flip";
    expect(highlight(text, ["the 7 matters", "odd numbers"]).map((s) => s.text).join("")).toBe(text);
  });

  it("merges overlapping evidence into one mark instead of duplicating words", () => {
    expect(marked("we could try A and B", ["try A and", "A and B"])).toEqual(["try A and B"]);
  });

  it("ignores evidence that is not in the text rather than marking the wrong words", () => {
    expect(marked("hello there", ["goodbye", ""])).toEqual([]);
  });
});

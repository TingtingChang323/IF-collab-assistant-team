import { readFileSync } from "node:fs";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import { ruleAnchor, sections } from "@/lib/codebook";
import { CodebookMarkdown } from "./CodebookMarkdown";

const markdown = readFileSync(new URL("../../../skills/collab-behav-assessment/codebook.md", import.meta.url), "utf8");
// Same pattern as codebook.rule_ids() on the server: the ids an AI label may cite.
const ruleIds = [...markdown.matchAll(/\*\*(R\d+|[A-Z]\d+-[CN]\d+)\.\*\*/g)].map((m) => m[1]!);
const html = renderToStaticMarkup(<CodebookMarkdown markdown={markdown} />);

it("gives every rule in the real codebook an anchor, so each rule link in a review lands on its rule", () => {
  expect(ruleIds.length).toBeGreaterThan(50);
  const missing = ruleIds.filter((id) => !html.includes(`id="${ruleAnchor(id)}"`));
  expect(missing).toEqual([]);
});

it("gives every contents entry a heading anchor", () => {
  const missing = sections(markdown).filter((s) => !html.includes(`id="${s.id}"`)).map((s) => s.title);
  expect(missing).toEqual([]);
});

it("shows raw HTML in the source as text instead of rendering it", () => {
  const out = renderToStaticMarkup(<CodebookMarkdown markdown={'- **R1.** hi <img src=x onerror="alert(1)">'} />);
  expect(out).not.toContain("<img");
});

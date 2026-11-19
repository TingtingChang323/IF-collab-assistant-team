// Mirrors RULE_ID in src/ifcollab/domain/codebook.py: R1..R16 and B1-C1 / B1-N1 style behavior rules.
const RULE_ID = /\b(R\d+|[A-Z]\d+-[CN]\d+)\b/g;
const RULE_HEAD = /^(R\d+|[A-Z]\d+-[CN]\d+)\.$/;

/** Same rule as codebook_update.bump on the server: the minor number goes up by one (v1.9 → v1.10). */
export function bumpVersion(version: string): string {
  const [major, minor] = version.replace(/^v/, "").split(".");
  return `v${major}.${Number(minor) + 1}`;
}

export const ruleAnchor = (id: string) => `rule-${id}`;

/** If `text` is a rule head as written in the codebook ("B1-C2."), its rule id. */
export const ruleHead = (text: string) => RULE_HEAD.exec(text.trim())?.[1] ?? null;

/** Stable ids for headings: "1. Overall label rules" → section-1, "B2. Curious Questioning" → behavior-B2. */
export function headingId(title: string): string {
  const section = /^(\d+)\./.exec(title);
  if (section) return `section-${section[1]}`;
  const behavior = /^([A-Z]\d+)\./.exec(title);
  if (behavior) return `behavior-${behavior[1]}`;
  return title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

/** The section that holds a rule: overall rules live in Section 1, behavior rules under their behavior. */
export const sectionOfRule = (id: string) => (id.startsWith("R") ? "section-1" : `behavior-${id.split("-")[0]}`);

export interface Section {
  id: string;
  title: string;
  level: 2 | 3;
  markdown: string;
}

/** Split at ## and ### headings (ignoring fenced code). A ## section ends where its first ### begins. */
export function sections(markdown: string): Section[] {
  const out: Section[] = [];
  let fenced = false;
  for (const line of markdown.split("\n")) {
    if (line.startsWith("```")) fenced = !fenced;
    const heading = fenced ? null : /^(##|###) (.+)$/.exec(line);
    if (heading) {
      const title = heading[2]!.trim();
      out.push({ id: headingId(title), title, level: heading[1] === "##" ? 2 : 3, markdown: "" });
    }
    const current = out[out.length - 1];
    if (current) current.markdown += `${line}\n`;
  }
  return out;
}

export interface TextPart {
  text: string;
  ruleId?: string;
}

/** Split text so that ids of known rules can be shown as links; unknown look-alikes stay plain text. */
export function splitRuleIds(text: string, known: ReadonlySet<string>): TextPart[] {
  const parts: TextPart[] = [];
  let at = 0;
  for (const m of text.matchAll(RULE_ID)) {
    const id = m[1]!;
    if (!known.has(id)) continue;
    if (m.index > at) parts.push({ text: text.slice(at, m.index) });
    parts.push({ text: id, ruleId: id });
    at = m.index + id.length;
  }
  if (at < text.length) parts.push({ text: text.slice(at) });
  return parts;
}

/** Rules whose id or text contains every word of the query. */
export function searchRules(rules: Record<string, string>, query: string): [string, string][] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (words.length === 0) return [];
  return Object.entries(rules).filter(([id, text]) => {
    const hay = `${id} ${text}`.toLowerCase();
    return words.every((w) => hay.includes(w));
  });
}

import type { Element, ElementContent } from "hast";
import { memo, type ReactNode } from "react";
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { headingId, ruleAnchor, ruleHead } from "@/lib/codebook";

const textOf = (node: ElementContent): string =>
  node.type === "text" ? node.value : node.type === "element" ? node.children.map(textOf).join("") : "";

const firstElement = (node: Element) => node.children.find((c): c is Element => c.type === "element");

/** A list item that starts with a bold rule head ("**B1-C2.** …"), directly or inside a paragraph. */
function ruleIdOf(li: Element | undefined): string | null {
  let first = li && firstElement(li);
  if (first?.tagName === "p") first = firstElement(first);
  return first?.tagName === "strong" ? ruleHead(textOf(first)) : null;
}

const heading = (Tag: "h2" | "h3") =>
  function Heading({ node, children }: { node?: Element; children?: ReactNode }) {
    return <Tag id={node ? headingId(textOf(node)) : undefined}>{children}</Tag>;
  };

const components: Components = {
  h2: heading("h2"),
  h3: heading("h3"),
  li({ node, children }) {
    const id = ruleIdOf(node);
    return <li id={id ? ruleAnchor(id) : undefined} data-rule={id ?? undefined}>{children}</li>;
  },
};

/** Codebook Markdown with anchors on headings and rules. Raw HTML in the source is shown as text, never rendered. */
export const CodebookMarkdown = memo(function CodebookMarkdown({ markdown }: { markdown: string }) {
  return (
    <div className="codebook">
      <Markdown remarkPlugins={[remarkGfm]} components={components}>{markdown}</Markdown>
    </div>
  );
});

/** Scroll a rule or heading into view and flash it so the eye finds it. */
export function revealAnchor(container: ParentNode, id: string): boolean {
  const el = container.querySelector<HTMLElement>(`[id="${CSS.escape(id)}"]`);
  if (!el) return false;
  el.scrollIntoView({ block: "center" });
  el.classList.remove("anchor-flash");
  void el.offsetWidth; // restart the animation when the same rule is opened twice
  el.classList.add("anchor-flash");
  return true;
}

import { highlight } from "@/lib/highlight";

/** Untrusted transcript text, rendered as escaped text with evidence spans marked. */
export function HighlightedText({ text, evidence }: { text: string; evidence: readonly string[] }) {
  return (
    <>
      {highlight(text, evidence).map((s, i) =>
        s.marked
          ? <mark key={i} className="rounded-sm bg-highlight px-px text-highlight-foreground">{s.text}</mark>
          : <span key={i}>{s.text}</span>,
      )}
    </>
  );
}

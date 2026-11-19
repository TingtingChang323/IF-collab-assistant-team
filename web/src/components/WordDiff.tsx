import { diffWords } from "diff";

/** Old → new rule text, word by word. Removed words are struck through; screen readers hear "removed"/"added". */
export function WordDiff({ before, after }: { before: string; after: string }) {
  return (
    <p className="leading-relaxed [overflow-wrap:anywhere]">
      {diffWords(before, after).map((part, i) =>
        part.removed ? (
          <del key={i} className="rounded-sm bg-destructive text-destructive-foreground line-through decoration-1">
            <span className="sr-only">removed: </span>{part.value}
          </del>
        ) : part.added ? (
          <ins key={i} className="rounded-sm bg-success/15 text-success no-underline">
            <span className="sr-only">added: </span>{part.value}
          </ins>
        ) : (
          <span key={i}>{part.value}</span>
        ),
      )}
    </p>
  );
}

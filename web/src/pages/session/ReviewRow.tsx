import { memo } from "react";
import type { Behavior, BehaviorId, LabelRecord, Utterance } from "@/api/types";
import { BehaviorChip, behaviorColorVars, MutedChip } from "@/components/BehaviorChip";
import { HighlightedText } from "@/components/HighlightedText";
import { RuleText } from "@/components/RuleText";
import { labelsOf, sameLabels, toggleLabel, type ReviewEntry } from "@/lib/review";
import { cn } from "@/lib/utils";

interface ReviewRowProps {
  utterance: Utterance;
  record: LabelRecord | undefined;
  failed: boolean;
  entry: ReviewEntry;
  behaviors: Behavior[];
  order: BehaviorId[];
  onChange: (uttId: string, entry: ReviewEntry) => void;
}

export const ReviewRow = memo(function ReviewRow({ utterance: u, record, failed, entry, behaviors, order, onChange }: ReviewRowProps) {
  const agentIds = labelsOf(record);
  const changed = !sameLabels(agentIds, entry.labels);
  const nameOf = (id: BehaviorId) => behaviors.find((b) => b.id === id)?.name ?? id;

  return (
    <article aria-label={`Turn ${u.turn}, ${u.speaker}`}
      className={cn("grid gap-x-5 gap-y-3 border-b py-4 last:border-b-0 md:grid-cols-[minmax(0,1fr)_minmax(16rem,32%)]",
        changed && "-mx-2 rounded-sm bg-changed px-2 shadow-[inset_4px_0_0_var(--changed-line)]")}>
      <div className="min-w-0">
        <div className="text-xs font-semibold text-muted-foreground">{u.turn}. {u.speaker}</div>
        <p className="mt-1.5 text-sm leading-relaxed [overflow-wrap:anywhere]">
          <HighlightedText text={u.text} evidence={record?.labels.map((l) => l.evidence) ?? []} />
        </p>
        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          <span className="text-xs text-muted-foreground">AI:</span>
          {agentIds.length > 0
            ? behaviors.filter((b) => agentIds.includes(b.id)).map((b) => <BehaviorChip key={b.id} behavior={b} />)
            : <MutedChip>{failed ? "AI could not label" : "None"}</MutedChip>}
        </div>
        {record && (
          <details className="mt-1 text-sm text-muted-foreground">
            <summary className="w-fit cursor-pointer font-medium text-primary">Evidence and AI reasoning</summary>
            {record.rationale && <p className="mt-1"><RuleText text={record.rationale} /></p>}
            {record.labels.map((l) => (
              <p key={l.label} className="mt-1">{nameOf(l.label)}: rule <RuleText text={l.rules.join(", ")} />; evidence “{l.evidence}”</p>
            ))}
            {record.none_rule && <p className="mt-1">None rule: <RuleText text={record.none_rule} /></p>}
          </details>
        )}
      </div>
      <div className="min-w-0 rounded-md bg-muted/55 p-3">
        <div className="mb-2 text-xs font-semibold text-muted-foreground">Your labels</div>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Your labels">
          {behaviors.map((b) => {
            const on = entry.labels.includes(b.id);
            return (
              <button key={b.id} type="button" aria-pressed={on} style={behaviorColorVars(b)}
                onClick={() => onChange(u.utt_id, { ...entry, labels: toggleLabel(entry.labels, b.id, order) })}
                className={cn("cursor-pointer rounded-full border-[1.5px] min-h-7 px-2.5 py-0.5 text-xs font-semibold transition-colors",
                  "focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary",
                  on ? "border-transparent bg-(--c) text-card dark:bg-(--c-dark)"
                    : "border-(--c) text-(--c) opacity-70 hover:opacity-100 dark:border-(--c-dark) dark:text-(--c-dark)")}>
                {b.name}
              </button>
            );
          })}
        </div>
        <textarea rows={1} value={entry.comment} aria-label="Comment"
          onChange={(e) => onChange(u.utt_id, { ...entry, comment: e.target.value })}
          placeholder="Add a comment"
          className="mt-2 block min-h-8 w-full resize-y rounded-md border bg-card px-2 py-1 text-sm
            focus-visible:outline-2 focus-visible:outline-primary" />
      </div>
    </article>
  );
});

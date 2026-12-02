import { useState } from "react";
import { useBehaviors } from "@/api/hooks";
import type { Behavior, DiffItem, Session } from "@/api/types";
import { BehaviorChip, MutedChip } from "@/components/BehaviorChip";
import { HighlightedText } from "@/components/HighlightedText";
import { Card, CardHeader } from "@/components/ui/card";
import { Segmented } from "@/components/ui/segmented";
import { labelsOf } from "@/lib/review";

const FILTERS = [{ value: "all", label: "All" }, { value: "reviewed", label: "Changed or commented" }] as const;

/** After submission: the final labels, and what the reviewer changed or said, read-only. */
export function ReviewedList({ session }: { session: Session }) {
  const behaviors = useBehaviors();
  const [filter, setFilter] = useState<"all" | "reviewed">("all");
  const final = session.labels.final;
  const diff = new Map((session.diff?.items ?? []).map((d) => [d.utt_id, d]));
  const pick = (ids: readonly string[]) => behaviors.list.filter((b) => ids.includes(b.id));

  return (
    <Card>
      <CardHeader title="Reviewed labels"
        description={`Your labels are final. ${diff.size} utterances were changed or commented on.`}
        action={<Segmented label="Filter utterances" value={filter} options={FILTERS} onChange={setFilter} />} />
      {Object.keys(final).length === 0 && (
        <p className="mb-2 text-sm text-muted-foreground">Final labels appear once the agent has applied your review.</p>
      )}
      {session.transcript.filter((u) => filter === "all" || diff.has(u.utt_id)).map((u) => {
        const rec = final[u.utt_id];
        const d = diff.get(u.utt_id);
        const ids = labelsOf(rec);
        return (
          <article key={u.utt_id} aria-label={`Turn ${u.turn}, ${u.speaker}`} className="border-b py-4 last:border-b-0">
            <div className="text-xs font-semibold text-muted-foreground">{u.turn}. {u.speaker}</div>
            <p className="mt-1.5 text-sm leading-relaxed [overflow-wrap:anywhere]">
              <HighlightedText text={u.text} evidence={rec?.labels.map((l) => l.evidence) ?? []} />
            </p>
            <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
              {ids.length > 0 ? pick(ids).map((b) => <BehaviorChip key={b.id} behavior={b} />) : <MutedChip>None</MutedChip>}
            </div>
            {d && <ReviewNote item={d} pick={pick} />}
          </article>
        );
      })}
    </Card>
  );
}

function ReviewNote({ item, pick }: { item: DiffItem; pick: (ids: readonly string[]) => Behavior[] }) {
  return (
    <div className="mt-2 space-y-1 rounded-md bg-changed px-2.5 py-1.5 text-sm shadow-[inset_3px_0_0_var(--changed-line)]">
      {item.added.length > 0 && <p>You added: {pick(item.added).map((b) => b.name).join(", ")}</p>}
      {item.removed.length > 0 && <p>You removed: <s>{pick(item.removed).map((b) => b.name).join(", ")}</s></p>}
      {item.comment && <p className="text-muted-foreground">Comment: {item.comment}</p>}
    </div>
  );
}

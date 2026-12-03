import { useBehaviors } from "@/api/hooks";
import type { Session } from "@/api/types";
import { BehaviorChip } from "@/components/BehaviorChip";
import { Card, CardHeader } from "@/components/ui/card";

export function OverviewTab({ session }: { session: Session }) {
  const behaviors = useBehaviors();
  const m = session.metrics;
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader title="Discussion" />
        <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-[auto_1fr]">
          <dt className="text-muted-foreground">Task</dt>
          <dd>{session.task_context || "—"}</dd>
          <dt className="text-muted-foreground">Utterances</dt>
          <dd className="tabular-nums">{session.n_utterances}</dd>
          <dt className="text-muted-foreground">Reviewer</dt>
          <dd>{session.reviewer || "—"}</dd>
        </dl>
      </Card>
      <Card>
        <CardHeader title="Group metrics"
          description={m ? `${m.n_speakers} speakers, ${m.n_utterances} utterances.` : undefined} />
        {m ? (
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {behaviors.list.map((b) => {
              const x = m.behaviors[b.id];
              return (
                <li key={b.id} className="rounded-md border bg-background p-3.5">
                  <BehaviorChip behavior={b} />
                  <div className="mt-2 text-2xl font-semibold tabular-nums">{x?.count ?? 0}</div>
                  <div className="text-xs text-muted-foreground">
                    {x ? `${x.rate_per_100} per 100 utterances · ${x.n_speakers} speakers` : "Not observed"}
                  </div>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">Group metrics appear after the review and calculations are complete.</p>
        )}
      </Card>
    </div>
  );
}

import { ListChecks } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useCoachingPlan, useSaveCoachingPlan } from "@/api/hooks";
import type { CoachingPlan, Session } from "@/api/types";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Field, Textarea } from "@/components/ui/field";

const EMPTY_PLAN: CoachingPlan = { action: "", look_for: "", notes: "" };

export function CoachingPlanTab({ session }: { session: Session }) {
  const saved = useCoachingPlan(session.id);
  const save = useSaveCoachingPlan(session.id);
  const [draft, setDraft] = useState<CoachingPlan | null>(null);
  const plan = draft ?? saved.data ?? EMPTY_PLAN;
  const suggestions = session.report_sections?.behaviors.filter((item) => item.next_step.trim()) ?? [];
  const update = (field: keyof CoachingPlan, value: string) => setDraft({ ...plan, [field]: value });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!plan.action.trim() || save.isPending) return;
    save.mutate(plan, { onSuccess: () => setDraft(null) });
  };

  return (
    <Card>
      <CardHeader title="Plan the next discussion"
        description="Choose one action to try, decide what to look for, and return here after the next discussion." />
      {saved.isPending ? <p role="status">Loading coaching plan…</p> : saved.isError ? (
        <Alert>{saved.error.message} <Button size="sm" onClick={() => void saved.refetch()}>Try again</Button></Alert>
      ) : (
        <form onSubmit={submit} className="max-w-2xl space-y-4">
          {suggestions.length > 0 && (
            <details className="rounded-md border bg-background px-4 py-3">
              <summary className="cursor-pointer text-sm font-semibold">Suggestions from this report</summary>
              <ul className="mt-3 space-y-3">
                {suggestions.map(({ name, next_step }) => (
                  <li key={name} className="border-t pt-3">
                    <p className="text-sm font-semibold">{name}</p>
                    <p className="mt-1 text-sm leading-relaxed text-muted-foreground">{next_step}</p>
                    <Button size="sm" className="mt-2" disabled={save.isPending || plan.action === next_step}
                      onClick={() => update("action", next_step)} aria-label={`Use suggestion for ${name}`}>
                      Use in plan
                    </Button>
                  </li>
                ))}
              </ul>
            </details>
          )}
          <Field label="Action to try" hint="Write a prompt or activity you can use with the group.">
            <Textarea required rows={3} maxLength={1000} value={plan.action} disabled={save.isPending}
              onChange={(event) => update("action", event.target.value)} />
          </Field>
          <Field label="What to look for" hint="Describe an observable sign that the group is practicing the skill.">
            <Textarea rows={2} maxLength={1000} value={plan.look_for} disabled={save.isPending}
              onChange={(event) => update("look_for", event.target.value)} />
          </Field>
          <Field label="Follow-up notes" hint="Record what happened after you tried the action.">
            <Textarea rows={3} maxLength={2000} value={plan.notes} disabled={save.isPending}
              onChange={(event) => update("notes", event.target.value)} />
          </Field>
          {save.isError && draft && <Alert>{save.error.message}</Alert>}
          <div className="flex flex-wrap items-center gap-3">
            <Button type="submit" variant="primary" disabled={!draft || !plan.action.trim() || save.isPending}>
              <ListChecks aria-hidden />{save.isPending ? "Saving…" : "Save coaching plan"}
            </Button>
            {saved.data && !draft && <span role="status" className="text-sm text-muted-foreground">Saved with this analysis</span>}
          </div>
        </form>
      )}
    </Card>
  );
}

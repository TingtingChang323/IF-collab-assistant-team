import { BookOpen } from "lucide-react";
import { useCallback, useMemo, useState } from "react";
import { useBehaviors, useCodebook, useSubmitReview } from "@/api/hooks";
import type { Session } from "@/api/types";
import { BehaviorChip } from "@/components/BehaviorChip";
import { CodebookSheet, type RuleRequest } from "@/components/CodebookSheet";
import { RuleLinkContext } from "@/components/RuleText";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Segmented } from "@/components/ui/segmented";
import {
  buildExport, clearDraft, initialReviewState, loadDraft, matchesFilter, reviewCounts, saveDraft,
  type ReviewEntry, type ReviewFilter, type ReviewState,
} from "@/lib/review";
import { ReviewRow } from "./ReviewRow";
import { SubmitReviewDialog } from "./SubmitReviewDialog";

const FILTERS = [
  { value: "all", label: "All" },
  { value: "labeled", label: "AI labeled" },
  { value: "changed", label: "Changed" },
  { value: "commented", label: "Commented" },
] as const;

export function ReviewTab({ session, onRunStarted }: { session: Session; onRunStarted: () => void }) {
  const behaviors = useBehaviors();
  const submit = useSubmitReview(session.id);
  const [state, setState] = useState<ReviewState>(() => initialReviewState(session, loadDraft(session.id)));
  const [filter, setFilter] = useState<ReviewFilter>("all");
  const codebook = useCodebook();
  const [sheetOpen, setSheetOpen] = useState(false);
  const [rule, setRule] = useState<RuleRequest | null>(null);
  const openRule = useCallback((id: string) => {
    setRule((r) => ({ id, n: (r?.n ?? 0) + 1 }));
    setSheetOpen(true);
  }, []);
  const ruleLinks = useMemo(() => ({ known: new Set(Object.keys(codebook.data?.rules ?? {})), open: openRule }),
    [codebook.data, openRule]);

  const update = useCallback((uttId: string, entry: ReviewEntry) => {
    setState((prev) => {
      const next = { ...prev, [uttId]: entry };
      saveDraft(session.id, next);
      return next;
    });
  }, [session.id]);

  const [confirming, setConfirming] = useState(false);
  const send = (proposeCodebook: boolean) => submit.mutate({ body: buildExport(session, state), proposeCodebook }, {
    onSuccess: (resp) => {
      clearDraft(session.id);
      if (resp.run === "running") onRunStarted();
    },
  });

  const agent = session.labels.agent;
  const counts = reviewCounts(agent, state);
  const order = behaviors.list.map((b) => b.id);
  return (
    <Card>
      <CardHeader title="Review the labels"
        description="Your labels are final. Toggle behaviors and leave a comment when you change something or want to explain. The agent then rewrites its reasoning to match your labels and may add a note if it disagrees."
        action={<Button variant="primary" onClick={() => setConfirming(true)}>Submit review</Button>} />
      <Dialog open={confirming} onOpenChange={setConfirming}>
        <SubmitReviewDialog counts={counts} pending={submit.isPending} error={submit.error?.message} onSubmit={send} />
      </Dialog>
      <div className="sticky top-0 z-10 -mx-5 mb-2 space-y-2 border-b bg-card/95 px-5 py-2 backdrop-blur sm:-mx-6 sm:px-6">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <Segmented label="Filter utterances" value={filter} options={FILTERS} onChange={setFilter} />
          <span className="text-sm text-muted-foreground" aria-live="polite">
            {counts.changed} changed · {counts.commented} commented · {counts.total} utterances
          </span>
          <Button size="sm" className="ml-auto" aria-pressed={sheetOpen} onClick={() => setSheetOpen((o) => !o)}>
            <BookOpen aria-hidden />Codebook
          </Button>
        </div>
        <div className="flex flex-wrap gap-1.5">{behaviors.list.map((b) => <BehaviorChip key={b.id} behavior={b} />)}</div>
      </div>
      <RuleLinkContext.Provider value={ruleLinks}>
        {session.transcript.filter((u) => matchesFilter(filter, agent, state, u.utt_id)).map((u) => (
          <ReviewRow key={u.utt_id} utterance={u} record={agent[u.utt_id]} failed={u.utt_id in session.failures}
            entry={state[u.utt_id]!} behaviors={behaviors.list} order={order} onChange={update} />
        ))}
      </RuleLinkContext.Provider>
      <CodebookSheet open={sheetOpen} onOpenChange={setSheetOpen} request={rule} onOpenRule={openRule} />
    </Card>
  );
}

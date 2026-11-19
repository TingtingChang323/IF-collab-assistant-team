import { Loader2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { type Decisions, useApplyProposal, useCodebook, useDeclineProposal, useProposal, useRetryProposal } from "@/api/hooks";
import type { ProposalFile, Session } from "@/api/types";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Dialog, DialogClose, DialogContent } from "@/components/ui/dialog";
import { bumpVersion } from "@/lib/codebook";
import { type Decision, ProposalCard } from "./ProposalCard";

/** Review → proposed rule changes → the coach accepts, edits, or rejects each → codebook.md is updated. */
export function CodebookUpdateTab({ session, onRunStarted }: { session: Session; onRunStarted: () => void }) {
  const improve = session.improve!;
  const proposal = useProposal(session.id, true);
  const codebook = useCodebook();
  const retry = useRetryProposal(session.id);
  const retryButton = (label: string) => (
    <Button disabled={retry.isPending} onClick={() => retry.mutate(undefined, { onSuccess: onRunStarted })}>{label}</Button>
  );

  if (improve.status === "waiting" || improve.status === "analyzing") {
    return (
      <Card>
        <p className="flex items-center gap-2 text-muted-foreground" aria-live="polite">
          <Loader2 className="size-4 animate-spin" aria-hidden />
          {improve.status === "waiting"
            ? "Waiting for the report. Codebook changes are proposed after it is written, with the codebook version that labeled this discussion."
            : "Reading your changes and comments and drafting rule changes…"}
        </p>
      </Card>
    );
  }
  if (improve.status === "failed") {
    return (
      <Card className="space-y-3">
        <Alert>Proposing codebook changes failed: {improve.error}</Alert>
        {retry.error && <Alert>{retry.error.message}</Alert>}
        {retryButton("Try again")}
      </Card>
    );
  }
  if (proposal.isPending) return <p className="text-muted-foreground">Loading proposal…</p>;
  if (proposal.isError) return <Alert>{proposal.error.message}</Alert>;
  const file = proposal.data.proposal;
  if (!file) return <Alert>The proposal file is missing.</Alert>;

  const stale = improve.status === "ready" && codebook.data && codebook.data.version !== file.base_codebook;
  return (
    <div className="space-y-4">
      {improve.status === "applied" && (
        <Alert variant="warning">
          Applied: the codebook is now {improve.applied_version}. New analyses use it; re-run this one from the ⋯ menu to compare.{" "}
          <Link to="/codebook/changes" className="underline">See all codebook changes</Link>
        </Alert>
      )}
      {improve.status === "declined" && <Alert variant="warning">You declined these changes; the codebook was not changed.</Alert>}
      {stale && (
        <Card className="space-y-3">
          <Alert variant="warning">
            This proposal was made for codebook {file.base_codebook}, but the codebook is now {codebook.data?.version}.
            Make it again so it builds on the current rules.
          </Alert>
          {retryButton("Make the proposal again")}
        </Card>
      )}
      {improve.status === "ready" && !stale
        ? <Decide session={session} file={file} />
        : <ProposalList session={session} file={file} decisions={null} onChange={() => undefined} />}
      {file.rejected.length > 0 && (
        <details className="text-sm text-muted-foreground">
          <summary className="cursor-pointer">{file.rejected.length} suggestions were filtered out by the safety checks</summary>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {file.rejected.map((r, i) => <li key={i}>{r.proposal.rule_id ?? r.proposal.behavior ?? "rule"}: {r.reason}</li>)}
          </ul>
        </details>
      )}
    </div>
  );
}

type FileProps = { session: Session; file: ProposalFile };

function Decide({ session, file }: FileProps) {
  const apply = useApplyProposal(session.id);
  const decline = useDeclineProposal(session.id);
  const [decisions, setDecisions] = useState<Record<string, Decision>>(() =>
    Object.fromEntries(file.proposals.map((p) => [p.id, { accept: null, text: p.new_text, editing: false }])));
  const [confirm, setConfirm] = useState<"apply" | "decline" | null>(null);
  const accepted = file.proposals.filter((p) => decisions[p.id]?.accept === true);
  const undecided = file.proposals.filter((p) => decisions[p.id]?.accept === null).length;
  const next = bumpVersion(file.base_codebook);

  const body: Decisions = Object.fromEntries(file.proposals.map((p) => {
    const d = decisions[p.id]!;
    return [p.id, { accept: d.accept === true, new_text: d.text.trim() !== p.new_text ? d.text.trim() : null }];
  }));

  if (file.proposals.length === 0) {
    return (
      <Card className="space-y-3">
        <CardHeader title="No changes proposed" description="The model found no pattern in your review that a rule change would fix." />
        <Button onClick={() => decline.mutate()} disabled={decline.isPending}>Close this proposal</Button>
      </Card>
    );
  }
  return (
    <>
      <ProposalList session={session} file={file} decisions={decisions}
        onChange={(id, d) => setDecisions((all) => ({ ...all, [id]: d }))} />
      <div className="sticky bottom-0 flex flex-wrap items-center gap-3 rounded-lg border bg-card/95 p-3 backdrop-blur">
        <span className="text-sm text-muted-foreground">
          {accepted.length} accepted{undecided > 0 && ` · ${undecided} undecided (not applied)`}
        </span>
        <Button className="ml-auto" onClick={() => setConfirm("decline")}>Decline all</Button>
        <Button variant="primary" disabled={accepted.length === 0} onClick={() => setConfirm("apply")}>
          Apply {accepted.length} {accepted.length === 1 ? "change" : "changes"} → {next}
        </Button>
      </div>
      <Dialog open={confirm !== null} onOpenChange={(o) => !o && setConfirm(null)}>
        {confirm === "apply" && (
          <DialogContent title={`Update the codebook to ${next}?`}
            description={`${accepted.length} rule ${accepted.length === 1 ? "change is" : "changes are"} written to codebook.md. The current version is kept in data/feedback/codebook_changes/, and new analyses will use ${next}. Commit the file to share it with the team.`}
            footer={<>
              <DialogClose asChild><Button>Cancel</Button></DialogClose>
              <Button variant="primary" disabled={apply.isPending} onClick={() => apply.mutate(body, { onSuccess: () => setConfirm(null) })}>
                {apply.isPending ? "Applying…" : `Apply → ${next}`}
              </Button>
            </>}>
            <ul className="list-disc pl-5 text-sm">{accepted.map((p) => <li key={p.id} className="font-mono">{p.rule_id}</li>)}</ul>
            {apply.error && <Alert className="mt-3">{apply.error.message}</Alert>}
          </DialogContent>
        )}
        {confirm === "decline" && (
          <DialogContent title="Decline all proposed changes?" description="The codebook stays as it is. You cannot apply this proposal later."
            footer={<>
              <DialogClose asChild><Button>Cancel</Button></DialogClose>
              <Button variant="primary" disabled={decline.isPending} onClick={() => decline.mutate(undefined, { onSuccess: () => setConfirm(null) })}>
                Decline all
              </Button>
            </>}>
            {decline.error && <Alert>{decline.error.message}</Alert>}
          </DialogContent>
        )}
      </Dialog>
    </>
  );
}

function ProposalList({ session, file, decisions, onChange }: FileProps & {
  decisions: Record<string, Decision> | null;
  onChange: (id: string, d: Decision) => void;
}) {
  const utterances = new Map(session.transcript.map((u) => [u.utt_id, u]));
  const reviewed = new Map((session.diff?.items ?? []).map((d) => [d.utt_id, d]));
  return (
    <Card>
      <CardHeader title="Proposed codebook changes"
        description={`From your review, for codebook ${file.base_codebook}. Accept, edit, or reject each change.`} />
      <div className="space-y-3">
        {file.proposals.map((p) => (
          <ProposalCard key={p.id} proposal={p} decision={decisions?.[p.id] ?? null} onChange={(d) => onChange(p.id, d)}
            utterances={utterances} agent={session.labels.agent} reviewed={reviewed} />
        ))}
      </div>
    </Card>
  );
}

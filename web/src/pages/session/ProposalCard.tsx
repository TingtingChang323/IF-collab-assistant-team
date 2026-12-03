import { Check, Pencil, X } from "lucide-react";
import { Link } from "react-router-dom";
import { useBehaviors } from "@/api/hooks";
import type { DiffItem, LabelMap, Proposal, Utterance } from "@/api/types";
import { BehaviorChip, MutedChip } from "@/components/BehaviorChip";
import { WordDiff } from "@/components/WordDiff";
import { Button } from "@/components/ui/button";
import { ruleAnchor } from "@/lib/codebook";
import { labelsOf } from "@/lib/review";
import { cn } from "@/lib/utils";

export interface Decision {
  accept: boolean | null; // null: not decided yet (skipped on apply)
  text: string;
  editing: boolean;
}

interface ProposalCardProps {
  proposal: Proposal;
  decision: Decision | null; // null: read-only (already applied or declined)
  onChange: (d: Decision) => void;
  utterances: Map<string, Utterance>;
  agent: LabelMap;
  reviewed: Map<string, DiffItem>;
}

const STATUS_TEXT = { accepted: "Accepted", rejected: "Not applied", pending: "Pending" } as const;

export function ProposalCard({ proposal: p, decision, onChange, utterances, agent, reviewed }: ProposalCardProps) {
  const text = decision?.text ?? p.new_text;
  const target = p.kind === "edit_rule"
    ? <Link to={`/codebook#${ruleAnchor(p.rule_id)}`} className="font-mono text-primary underline">{p.rule_id}</Link>
    : <span><span className="font-mono">{p.rule_id}</span> · new {p.rule_type === "C" ? "Counts" : "Does not count"} rule for {p.behavior}</span>;

  return (
    <article aria-label={`Proposal ${p.rule_id}`}
      className={cn("rounded-md border bg-background p-4",
        decision?.accept === true && "border-success",
        decision?.accept === false && "border-destructive-foreground/40")}>
      <header className="mb-3 flex flex-wrap items-center gap-2 text-sm">
        <span className="rounded-full bg-muted px-2 py-px text-xs font-semibold">{p.kind === "edit_rule" ? "Edit rule" : "Add rule"}</span>
        {target}
        {!decision && <span className="ml-auto text-xs text-muted-foreground">{STATUS_TEXT[p.status]}</span>}
      </header>

      {decision?.editing ? (
        <textarea value={decision.text} maxLength={300} rows={3} aria-label="New rule text"
          onChange={(e) => onChange({ ...decision, text: e.target.value })}
          className="block w-full rounded-md border bg-card px-2 py-1.5 text-sm focus-visible:outline-2 focus-visible:outline-primary" />
      ) : p.old_text ? (
        <div className="text-sm"><WordDiff before={p.old_text} after={text} /></div>
      ) : (
        <p className="rounded-sm bg-success/15 px-1 text-sm text-success">{text}</p>
      )}
      <p className="mt-2 text-sm text-muted-foreground">Why: {p.reason}</p>

      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-muted-foreground">Based on {p.utt_ids.length} reviewed {p.utt_ids.length === 1 ? "utterance" : "utterances"}</summary>
        <ul className="mt-2 space-y-2">
          {p.utt_ids.map((id) => <Evidence key={id} utt={utterances.get(id)} agent={labelsOf(agent[id])} item={reviewed.get(id)} />)}
        </ul>
      </details>

      {decision && (
        <div className="mt-4 flex flex-wrap gap-2 border-t pt-3" role="group" aria-label={`Decision for ${p.rule_id}`}>
          <Button size="sm" variant={decision.accept === true ? "primary" : "outline"} aria-pressed={decision.accept === true}
            onClick={() => onChange({ ...decision, accept: decision.accept === true ? null : true, editing: false })}>
            <Check aria-hidden />Accept
          </Button>
          <Button size="sm" aria-pressed={decision.editing} onClick={() => onChange({ ...decision, editing: !decision.editing })}>
            <Pencil aria-hidden />{decision.editing ? "Done editing" : "Edit"}
          </Button>
          <Button size="sm" aria-pressed={decision.accept === false}
            onClick={() => onChange({ ...decision, accept: decision.accept === false ? null : false, editing: false })}>
            <X aria-hidden />Reject
          </Button>
          {decision.text !== p.new_text && (
            <Button size="sm" variant="ghost" onClick={() => onChange({ ...decision, text: p.new_text })}>Undo edit</Button>
          )}
        </div>
      )}
    </article>
  );
}

function Evidence({ utt, agent, item }: { utt: Utterance | undefined; agent: string[]; item: DiffItem | undefined }) {
  const behaviors = useBehaviors();
  const chips = (ids: readonly string[]) => {
    const list = behaviors.list.filter((b) => ids.includes(b.id));
    return list.length ? list.map((b) => <BehaviorChip key={b.id} behavior={b} />) : <MutedChip>None</MutedChip>;
  };
  if (!utt) return null;
  return (
    <li className="rounded-md bg-muted p-2.5">
      <div className="text-xs text-muted-foreground">{utt.turn}. {utt.speaker}</div>
      <p className="[overflow-wrap:anywhere]">{utt.text}</p>
      <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs">
        <span className="text-muted-foreground">AI:</span>{chips(agent)}
        <span className="ml-2 text-muted-foreground">You:</span>{chips(item?.human_labels ?? agent)}
      </div>
      {item?.comment && <p className="mt-1 text-xs text-muted-foreground">Comment: {item.comment}</p>}
    </li>
  );
}

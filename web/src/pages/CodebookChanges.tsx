import { Link } from "react-router-dom";
import { useCodebookChanges } from "@/api/hooks";
import { WordDiff } from "@/components/WordDiff";
import { Alert } from "@/components/ui/alert";
import { Card, CardHeader } from "@/components/ui/card";
import { ruleAnchor } from "@/lib/codebook";
import { formatTime } from "@/lib/sessions";

/** Every codebook version made from a review, newest first, with the analysis it came from. */
export function CodebookChanges() {
  const changes = useCodebookChanges();
  if (changes.isPending) return <p className="text-muted-foreground">Loading codebook changes…</p>;
  if (changes.isError) return <Alert>{changes.error.message}</Alert>;
  if (changes.data.length === 0) {
    return (
      <Card>
        <CardHeader title="Codebook changes" description="No changes yet. When you submit a review, tick “Use this review to propose codebook changes”." />
      </Card>
    );
  }
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold">Codebook changes</h1>
      {changes.data.map((c) => (
        <Card key={c.version}>
          <CardHeader title={`${c.base_version} → ${c.version}`}
            description={<>
              {formatTime(c.applied_at)} · from <Link to={`/sessions/${c.session_id}`} className="underline">this analysis</Link>
              {" "}· previous version saved as <span className="font-mono">{c.snapshot}</span>
            </>} />
          <ul className="space-y-3 text-sm">
            {c.changes.map((x) => (
              <li key={x.rule_id} className="rounded-md border p-3">
                <div className="mb-1 flex items-center gap-2">
                  <span className="rounded-full bg-muted px-2 py-px text-xs font-semibold">{x.kind === "edit_rule" ? "Edited" : "Added"}</span>
                  <Link to={`/codebook#${ruleAnchor(x.rule_id)}`} className="font-mono text-primary underline">{x.rule_id}</Link>
                </div>
                {x.old_text ? <WordDiff before={x.old_text} after={x.new_text} /> : <p>{x.new_text}</p>}
                <p className="mt-1 text-muted-foreground">Why: {x.reason}</p>
              </li>
            ))}
          </ul>
        </Card>
      ))}
    </div>
  );
}

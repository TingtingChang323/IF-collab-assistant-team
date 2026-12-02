import { type LiveRun, useRunSession } from "@/api/hooks";
import type { Session } from "@/api/types";
import { StageStepper } from "@/components/StageStepper";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { RESTING_STEPS, STATUS_TEXT } from "@/lib/stages";

interface RunProgressProps {
  session: Session;
  live: LiveRun;
  onRunStarted: () => void;
}

/** Stage strip, one plain-language status line, and Continue after a stop. Shown above every tab.
 * Tool calls go to the server terminal and events.jsonl, never here. */
export function RunProgress({ session, live, onRunStarted }: RunProgressProps) {
  const run = useRunSession(session.id);
  const running = session.run_status === "running";
  const failed = session.run_status === "failed";
  const step = running && live.step ? live.step : session.step;
  const status = running || RESTING_STEPS.has(step) ? STATUS_TEXT[step] : "";
  const canRun = !running && session.next_run !== null;

  return (
    <section className="space-y-3" aria-label="Analysis progress">
      <StageStepper step={step} />
      {status && <p className="text-sm text-muted-foreground" aria-live="polite">{status}</p>}
      {running && live.progress && (
        <div>
          <div className="mb-1 flex justify-between text-sm">
            <span>Utterances checked</span>
            <span className="tabular-nums">{live.progress.done} / {live.progress.total}</span>
          </div>
          <div className="h-2 overflow-hidden rounded bg-muted" role="progressbar" aria-label="Utterances checked"
            aria-valuemin={0} aria-valuemax={live.progress.total} aria-valuenow={live.progress.done}>
            <div className="h-full bg-primary transition-[width] duration-200"
              style={{ width: `${(100 * live.progress.done) / live.progress.total}%` }} />
          </div>
        </div>
      )}
      {failed && <Alert>The analysis stopped: {session.error}</Alert>}
      {run.error && <Alert>{run.error.message}</Alert>}
      {canRun && (
        <Button variant="primary" disabled={run.isPending} onClick={() => run.mutate(undefined, { onSuccess: onRunStarted })}>
          {session.step === "UPLOADED" && !failed ? "Start" : "Continue"}
        </Button>
      )}
    </section>
  );
}

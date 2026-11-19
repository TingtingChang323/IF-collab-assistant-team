import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { DialogClose, DialogContent } from "@/components/ui/dialog";

interface SubmitReviewDialogProps {
  counts: { changed: number; commented: number };
  pending: boolean;
  error: string | undefined;
  onSubmit: (proposeCodebook: boolean) => void;
}

/** Confirm the review, and choose whether it should also drive codebook changes (after the report is written). */
export function SubmitReviewDialog({ counts, pending, error, onSubmit }: SubmitReviewDialogProps) {
  const canPropose = counts.changed + counts.commented > 0;
  const [propose, setPropose] = useState(false);
  return (
    <DialogContent title="Submit your review?"
      description={`${counts.changed} changed · ${counts.commented} commented. Your labels are final; the agent then writes the report from them.`}
      footer={<>
        <DialogClose asChild><Button>Keep reviewing</Button></DialogClose>
        <Button variant="primary" disabled={pending} onClick={() => onSubmit(canPropose && propose)}>
          {pending ? "Submitting…" : "Submit review"}
        </Button>
      </>}>
      <label className="flex items-start gap-2 text-sm">
        <input type="checkbox" className="mt-0.5 size-4 accent-primary" checked={canPropose && propose} disabled={!canPropose}
          onChange={(e) => setPropose(e.target.checked)} />
        <span>
          Use this review to propose codebook changes
          <span className="block text-muted-foreground">
            {canPropose
              ? "After the report is written, the model suggests rule edits from your changes and comments. Nothing changes until you accept them."
              : "Change a label or leave a comment first: proposals are based on them."}
          </span>
        </span>
      </label>
      {error && <Alert className="mt-3">{error}</Alert>}
    </DialogContent>
  );
}

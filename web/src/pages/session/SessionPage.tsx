import { useState } from "react";
import { useParams } from "react-router-dom";
import { useRunEvents, useSession } from "@/api/hooks";
import { Alert } from "@/components/ui/alert";
import { OverviewTab } from "./OverviewTab";
import { ReportTab } from "./ReportTab";
import { ReviewTab } from "./ReviewTab";

/** Route wrapper: remount per session so review state and live run state never leak between sessions. */
export function SessionRoute() {
  const { id = "" } = useParams();
  return <SessionPage key={id} id={id} />;
}

function SessionPage({ id }: { id: string }) {
  const session = useSession(id);
  const [generation, setGeneration] = useState(0);
  const live = useRunEvents(id, generation);
  const followRun = () => setGeneration((g) => g + 1);

  if (session.isPending) return <p className="text-muted-foreground">Loading session…</p>;
  if (session.isError) return <Alert>{session.error.message}</Alert>;

  const s = session.data;
  return (
    <>
      <OverviewTab session={s} live={live} onRunStarted={followRun} />
      {s.step === "AWAITING_REVIEW" && <ReviewTab session={s} onRunStarted={followRun} />}
      {s.step === "REPORTED" && <ReportTab sessionId={s.id} />}
    </>
  );
}

import { useState } from "react";
import { useParams } from "react-router-dom";
import { useRunEvents, useSession } from "@/api/hooks";
import type { Session, Step } from "@/api/types";
import { Alert } from "@/components/ui/alert";
import { Card } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { STAGE_OF } from "@/lib/stages";
import { OverviewTab } from "./OverviewTab";
import { ReportTab } from "./ReportTab";
import { ReviewedList } from "./ReviewedList";
import { ReviewTab } from "./ReviewTab";
import { RunProgress } from "./RunProgress";
import { SessionHeader } from "./SessionHeader";

type Tab = "overview" | "review" | "report";

/** The tab a step calls for: the coach lands where the work is. */
const defaultTab = (step: Step): Tab => (step === "AWAITING_REVIEW" ? "review" : step === "REPORTED" ? "report" : "overview");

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

  if (session.isPending) return <p className="text-muted-foreground">Loading analysis…</p>;
  if (session.isError) return <Alert>{session.error.message}</Alert>;
  return <SessionView session={session.data} live={live} onRunStarted={followRun} />;
}

function SessionView({ session, live, onRunStarted }: { session: Session; live: ReturnType<typeof useRunEvents>; onRunStarted: () => void }) {
  // A tab the user picked holds only while the step is unchanged; a new step moves them to its tab.
  const [choice, setChoice] = useState<{ step: Step; tab: Tab }>();
  const tab = choice?.step === session.step ? choice.tab : defaultTab(session.step);
  const reviewOpen = STAGE_OF[session.step] >= STAGE_OF.AWAITING_REVIEW;

  return (
    <>
      <SessionHeader session={session} />
      <Card><RunProgress session={session} live={live} onRunStarted={onRunStarted} /></Card>
      <Tabs value={tab} onValueChange={(t) => setChoice({ step: session.step, tab: t as Tab })}>
        <TabsList aria-label="Analysis sections">
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="review" disabled={!reviewOpen}>
            Review{session.step === "AWAITING_REVIEW" && <span aria-label="needs your review" className="size-1.5 rounded-full bg-changed-line" />}
          </TabsTrigger>
          <TabsTrigger value="report" disabled={session.step !== "REPORTED"}>Report</TabsTrigger>
        </TabsList>
        <TabsContent value="overview" className="pt-4"><OverviewTab session={session} /></TabsContent>
        <TabsContent value="review" className="pt-4">
          {session.step === "AWAITING_REVIEW"
            ? <ReviewTab session={session} onRunStarted={onRunStarted} />
            : reviewOpen && <ReviewedList session={session} />}
        </TabsContent>
        <TabsContent value="report" className="pt-4">
          {session.step === "REPORTED" && <ReportTab sessionId={session.id} />}
        </TabsContent>
      </Tabs>
    </>
  );
}

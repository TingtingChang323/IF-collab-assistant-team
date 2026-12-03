import { useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { useRunEvents, useSession } from "@/api/hooks";
import type { Session } from "@/api/types";
import { Alert } from "@/components/ui/alert";
import { Card } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { STAGE_OF } from "@/lib/stages";
import { CoachingPlanTab } from "./CoachingPlanTab";
import { CodebookUpdateTab } from "./CodebookUpdateTab";
import { OverviewTab } from "./OverviewTab";
import { ReportTab } from "./ReportTab";
import { ReviewedList } from "./ReviewedList";
import { ReviewTab } from "./ReviewTab";
import { RunProgress } from "./RunProgress";
import { SessionHeader } from "./SessionHeader";

type Tab = "overview" | "review" | "report" | "codebook" | "plan";

/** The tab the session's state calls for: the coach lands where the work is. */
function defaultTab(s: Session): Tab {
  if (s.step === "AWAITING_REVIEW") return "review";
  if (s.improve?.status === "ready") return "codebook";
  return s.step === "REPORTED" ? "report" : "overview";
}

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
  // A tab the user picked holds only while the state is unchanged; a new step (or proposal) moves them to its tab.
  const stateKey = `${session.step}:${session.improve?.status ?? ""}`;
  const [choice, setChoice] = useState<{ key: string; tab: Tab }>();
  const [params, setParams] = useSearchParams();
  const planOpen = session.step === "REPORTED";
  const tab = planOpen && params.get("tab") === "plan"
    ? "plan" : choice?.key === stateKey ? choice.tab : defaultTab(session);
  const changeTab = (next: Tab) => {
    const url = new URLSearchParams(params);
    if (next === "plan") url.set("tab", "plan");
    else url.delete("tab");
    if (url.toString() !== params.toString()) setParams(url, { replace: true });
    setChoice({ key: stateKey, tab: next });
  };
  const reviewOpen = STAGE_OF[session.step] >= STAGE_OF.AWAITING_REVIEW;

  return (
    <>
      <SessionHeader session={session} />
      <Card><RunProgress session={session} live={live} onRunStarted={onRunStarted} /></Card>
      <Tabs value={tab} onValueChange={(t) => changeTab(t as Tab)}>
        <TabsList aria-label="Analysis sections">
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="review" disabled={!reviewOpen}>
            Review{session.step === "AWAITING_REVIEW" && <span aria-label="needs your review" className="size-1.5 rounded-full bg-changed-line" />}
          </TabsTrigger>
          <TabsTrigger value="report" disabled={session.step !== "REPORTED"}>Report</TabsTrigger>
          {planOpen && <TabsTrigger value="plan">Coaching plan</TabsTrigger>}
          {session.improve?.requested && (
            <TabsTrigger value="codebook">
              Codebook update{session.improve.status === "ready" && <span aria-label="waiting for your decision" className="size-1.5 rounded-full bg-changed-line" />}
            </TabsTrigger>
          )}
        </TabsList>
        <TabsContent value="overview" className="pt-4"><OverviewTab session={session} /></TabsContent>
        <TabsContent value="review" className="pt-4">
          {session.step === "AWAITING_REVIEW"
            ? <ReviewTab session={session} onRunStarted={onRunStarted} />
            : reviewOpen && <ReviewedList session={session} />}
        </TabsContent>
        <TabsContent value="report" className="pt-4">
          {session.step === "REPORTED" && <ReportTab sessionId={session.id} onOpenPlan={() => changeTab("plan")} />}
        </TabsContent>
        <TabsContent value="plan" className="pt-4">
          {planOpen && <CoachingPlanTab session={session} />}
        </TabsContent>
        <TabsContent value="codebook" className="pt-4">
          {session.improve?.requested && <CodebookUpdateTab session={session} onRunStarted={onRunStarted} />}
        </TabsContent>
      </Tabs>
    </>
  );
}

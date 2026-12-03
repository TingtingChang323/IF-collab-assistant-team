import { Link, useSearchParams } from "react-router-dom";
import { useBehaviors, useCoachingPlan, useSession, useSessions } from "@/api/hooks";
import type { Behavior, Session, SessionSummary } from "@/api/types";
import { StatusBadge } from "@/components/StatusBadge";
import { HighlightedText } from "@/components/HighlightedText";
import { Alert } from "@/components/ui/alert";
import { Card, CardHeader } from "@/components/ui/card";
import { Field, Select } from "@/components/ui/field";
import { discussionEvidence, discussionStats, isMatchedPair, rateChange, speakerObservations } from "@/lib/comparison";
import { formatTime } from "@/lib/sessions";

export function CompareDiscussions() {
  const sessions = useSessions();
  const behaviors = useBehaviors();
  const [params, setParams] = useSearchParams();
  const available = sessions.data ?? [];
  const completed = available.filter((session) => session.step === "REPORTED");
  const before = available.find(({ id }) => id === params.get("before"));
  const after = available.find(({ id }) => id === params.get("after"));
  const beforeId = before?.id ?? "";
  const afterId = after?.id ?? "";
  const waiting = before && after && beforeId !== afterId && (before.step !== "REPORTED" || after.step !== "REPORTED");
  const skill = behaviors.byId.get(params.get("skill") ?? "") ?? behaviors.list[0];
  const choose = (key: string, value: string) => setParams((current) => {
    const next = new URLSearchParams(current);
    if (value) next.set(key, value);
    else next.delete(key);
    return next;
  }, { replace: true });

  return (
    <div className="space-y-5">
      <header>
        <h1 className="page-title">Compare discussions</h1>
        <p className="page-description">See how a group used a skill in an earlier discussion and a follow-up.</p>
      </header>
      {sessions.isError && <Alert>{sessions.error.message}</Alert>}
      {behaviors.isError && <Alert>{behaviors.error.message}</Alert>}
      {(sessions.isPending || behaviors.isPending) && <p role="status">Loading comparison options…</p>}
      {sessions.isSuccess && completed.length < 2 && !waiting && (
        <Card>
          <CardHeader title="Two completed reports are needed"
            description="Finish the coach reports for an earlier discussion and its follow-up to compare them." />
          <div className="flex flex-wrap gap-4 text-sm font-semibold text-primary">
            <Link to="/" className="underline">Open analysis history</Link>
            <Link to="/new" className="underline">Upload both discussions</Link>
          </div>
        </Card>
      )}
      {waiting && <PairProgress before={before} after={after} />}
      {completed.length >= 2 && !waiting && (
        <Card>
          <div className="grid gap-4 md:grid-cols-3">
            <DiscussionPicker label="Earlier discussion" value={beforeId} unavailable={afterId}
              sessions={completed} onChange={(id) => choose("before", id)} />
            <DiscussionPicker label="Follow-up discussion" value={afterId} unavailable={beforeId}
              sessions={completed} onChange={(id) => choose("after", id)} />
            <Field label="Focus skill">
              <Select value={skill?.id ?? ""} onChange={(event) => choose("skill", event.target.value)}>
                {behaviors.list.map((behavior) => <option key={behavior.id} value={behavior.id}>{behavior.name}</option>)}
              </Select>
            </Field>
          </div>
        </Card>
      )}
      {beforeId && afterId && beforeId === afterId && <Alert>Choose two different discussions.</Alert>}
      {beforeId && afterId && beforeId !== afterId && !waiting && skill && (
        <Comparison beforeId={beforeId} afterId={afterId} skill={skill} behaviors={behaviors.list} />
      )}
    </div>
  );
}

function PairProgress({ before, after }: { before: SessionSummary; after: SessionSummary }) {
  return (
    <Card>
      <CardHeader title="Both transcripts are uploaded"
        description="Open the before analysis, start it, and review its labels. Then repeat for the after analysis. The model runs one job at a time." />
      <ul className="grid gap-3 sm:grid-cols-2">
        {[before, after].map((session) => (
          <li key={session.id} className="space-y-2 rounded-md border bg-background p-3">
            <StatusBadge session={session} />
            <Link to={`/sessions/${session.id}`} className="block text-sm font-semibold text-primary underline">{session.title}</Link>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function DiscussionPicker({ label, value, unavailable, sessions, onChange }: {
  label: string; value: string; unavailable: string; sessions: SessionSummary[]; onChange: (id: string) => void;
}) {
  return (
    <Field label={label}>
      <Select value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">Choose a completed analysis</option>
        {sessions.map((session) => (
          <option key={session.id} value={session.id} disabled={session.id === unavailable && session.id !== value}>
            {session.title} · {formatTime(session.created)}
          </option>
        ))}
      </Select>
    </Field>
  );
}

function Comparison({ beforeId, afterId, skill, behaviors }: {
  beforeId: string; afterId: string; skill: Behavior; behaviors: Behavior[];
}) {
  const before = useSession(beforeId);
  const after = useSession(afterId);
  if (before.isError || after.isError) return <Alert>{before.error?.message ?? after.error?.message}</Alert>;
  if (before.isPending || after.isPending) return <p role="status">Loading discussions…</p>;
  if (before.data.step !== "REPORTED" || after.data.step !== "REPORTED") return <Alert>Both coach reports must be complete.</Alert>;

  const delta = rateChange(before.data, after.data, skill.id);
  const sameRules = before.data.versions?.codebook && before.data.versions.codebook === after.data.versions?.codebook;
  return (
    <section className="space-y-4" aria-label={`Comparison for ${skill.name}`}>
      <div className="rounded-lg border bg-selection p-4">
        <h2 className="text-base font-semibold">{skill.name}</h2>
        <p className="mt-1 text-sm font-medium">
          {delta === null ? sameRules ? "A change cannot be calculated because one discussion is missing metrics."
            : "A change cannot be calculated because the codebook versions differ or are unknown."
            : delta === 0 ? "No difference at the displayed precision."
            : `${Math.abs(delta).toFixed(1)} ${delta > 0 ? "more" : "fewer"} matching turns per 100 utterances in the follow-up.`}
        </p>
        <p className="mt-1 text-sm text-muted-foreground">
          Use this as a coaching signal. The topic, group, and discussion format can all affect the result.
        </p>
      </div>
      <EarlierPlan key={beforeId} sessionId={beforeId} />
      <div className="grid items-start gap-4 md:grid-cols-2">
        <DiscussionPanel session={before.data} skill={skill} label="Earlier discussion" />
        <DiscussionPanel session={after.data} skill={skill} label="Follow-up discussion" />
      </div>
      {isMatchedPair(before.data, after.data) && (
        <SpeakerComparison before={before.data} after={after.data} behaviors={behaviors} comparable={Boolean(sameRules)} />
      )}
    </section>
  );
}

function SpeakerComparison({ before, after, behaviors, comparable }: {
  before: Session; after: Session; behaviors: Behavior[]; comparable: boolean;
}) {
  const ids = behaviors.map(({ id }) => id);
  const earlier = speakerObservations(before, ids);
  const followup = speakerObservations(after, ids);
  return (
    <Card>
      <CardHeader title="Speaker observations"
        description="Examples of what each anonymous speaker did in these discussions. There are no scores or rankings." />
      <ul className="divide-y">
        {[...earlier.keys()].filter((speaker) => followup.has(speaker)).sort().map((speaker) => (
          <li key={speaker} className="py-3">
            <h4 className="text-sm font-semibold">{speaker}</h4>
            <div className="mt-2 grid gap-3 sm:grid-cols-2">
              <SpeakerEvidence title="Before" observations={earlier.get(speaker)} behaviors={behaviors} />
              <SpeakerEvidence title="After" observations={followup.get(speaker)} behaviors={behaviors}
                baseline={comparable ? earlier.get(speaker) : undefined} />
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}

type SpeakerExamples = Map<string, { turn: number; quote: string }>;

function SpeakerEvidence({ title, observations, behaviors, baseline }: {
  title: string; observations?: SpeakerExamples; behaviors: Behavior[]; baseline?: SpeakerExamples;
}) {
  return (
    <div className="rounded-md border bg-background p-3">
      <p className="text-xs font-semibold uppercase text-muted-foreground">{title}</p>
      {!observations?.size ? <p className="mt-1 text-sm text-muted-foreground">No reviewed example in this discussion.</p> : (
        <ul className="mt-2 space-y-2">
          {behaviors.map(({ id, name }) => {
            const example = observations.get(id);
            if (!example) return null;
            return (
              <li key={id} className="text-sm break-words">
                <span className="font-semibold">{name}</span>
                {baseline && !baseline.has(id) && <span className="ml-2 text-xs text-muted-foreground">Observed only after</span>}
                <p className="text-muted-foreground">Turn {example.turn} · <q>{example.quote}</q></p>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

function EarlierPlan({ sessionId }: { sessionId: string }) {
  const plan = useCoachingPlan(sessionId);
  if (plan.isPending) return <p className="text-sm text-muted-foreground" role="status">Loading the earlier coaching plan…</p>;
  if (plan.isError) return <Alert>Could not load the earlier coaching plan. {plan.error.message}</Alert>;
  if (!plan.data) return null;
  return (
    <Card>
      <CardHeader title="Plan from the earlier discussion" />
      <dl className="space-y-3 text-sm [overflow-wrap:anywhere]">
        <div><dt className="font-semibold">Action to try</dt><dd className="whitespace-pre-wrap">{plan.data.action}</dd></div>
        {plan.data.look_for && (
          <div><dt className="font-semibold">What to look for</dt><dd className="whitespace-pre-wrap">{plan.data.look_for}</dd></div>
        )}
        {plan.data.notes && (
          <div><dt className="font-semibold">Follow-up notes</dt><dd className="whitespace-pre-wrap">{plan.data.notes}</dd></div>
        )}
      </dl>
    </Card>
  );
}

function DiscussionPanel({ session, skill, label }: { session: Session; skill: Behavior; label: string }) {
  const stats = discussionStats(session, skill.id);
  const examples = discussionEvidence(session, skill.id);
  return (
    <Card>
      <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">{label}</p>
      <h3 className="mt-1 font-semibold break-words">{session.title}</h3>
      <p className="mt-1 text-xs text-muted-foreground">Analysis created {formatTime(session.created)}</p>
      {session.task_context && <p className="mt-2 text-sm text-muted-foreground break-words">{session.task_context}</p>}
      <div className="my-4 rounded-md bg-muted/70 px-3 py-3">
        {stats ? (
          <>
            <p className="text-lg font-semibold tabular-nums">{stats.rate.toFixed(1)} per 100 utterances</p>
            <p className="text-sm text-muted-foreground">{stats.count} matching turns out of {stats.total} utterances</p>
          </>
        ) : <p className="text-sm text-muted-foreground">Group metrics are unavailable for this skill.</p>}
      </div>
      <h4 className="mb-2 text-sm font-semibold">Evidence from the reviewed transcript</h4>
      {!session.guardrails ? (
        <p className="text-sm text-muted-foreground">Evidence is hidden because this analysis ran with safety guardrails off.</p>
      ) : examples.length ? (
        <>
          <EvidenceList examples={examples.slice(0, 3)} />
          {examples.length > 3 && (
            <details className="mt-3 text-sm">
              <summary className="cursor-pointer font-medium text-primary">Show {examples.length - 3} more</summary>
              <div className="mt-2"><EvidenceList examples={examples.slice(3)} /></div>
            </details>
          )}
        </>
      ) : <p className="text-sm text-muted-foreground">No verified examples for this skill.</p>}
      <div className="mt-4 flex flex-wrap gap-4 border-t pt-3 text-sm font-semibold text-primary">
        <Link to={`/sessions/${session.id}`} className="underline">Open analysis</Link>
        <Link to={`/sessions/${session.id}?tab=plan`} className="underline">Coaching plan</Link>
      </div>
    </Card>
  );
}

function EvidenceList({ examples }: { examples: ReturnType<typeof discussionEvidence> }) {
  return (
    <ul className="space-y-2">
      {examples.map(({ turn, quotes }) => (
        <li key={turn.utt_id} className="rounded-md border bg-background p-3">
          <p className="text-xs font-medium text-muted-foreground">Turn {turn.turn} · {turn.speaker}</p>
          <p className="mt-1 text-sm leading-relaxed break-words"><HighlightedText text={turn.text} evidence={quotes} /></p>
        </li>
      ))}
    </ul>
  );
}

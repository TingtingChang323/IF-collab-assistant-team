import { ArrowRight, ChevronRight, FileText, Sparkles, UserCheck, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useBehaviors, useSessions } from "@/api/hooks";
import { behaviorColorVars } from "@/components/BehaviorChip";
import { BrandBanner, BubbleCluster, IfLogo } from "@/components/brand";
import { StatusBadge } from "@/components/StatusBadge";
import { buttonVariants } from "@/components/ui/button";
import { formatTime, recentFirst } from "@/lib/sessions";
import { cn } from "@/lib/utils";

// Icon backgrounds from the brand palette; icon colors keep at least 3:1 contrast.
const STEPS: { icon: LucideIcon; tone: string; title: string; text: string }[] = [
  { icon: Sparkles, tone: "bg-accent text-brand-navy", title: "The agent labels",
    text: "Each utterance gets behavior labels from the codebook rules, with a verbatim quote as evidence." },
  { icon: UserCheck, tone: "bg-brand-coral text-brand-navy", title: "You review",
    text: "Confirm or correct every label. Your labels are final, and the agent revises its reasoning to match." },
  { icon: FileText, tone: "bg-brand-periwinkle text-white", title: "Get the report",
    text: "A group-level coach report with metrics and examples, never a ranking of individual students." },
];

export function Home() {
  return (
    <div className="space-y-10">
      <BrandBanner aside={<BubbleCluster className="hidden w-52 shrink-0 md:block" />}>
        <IfLogo className="h-9" />
        <h1 className="mt-8 max-w-xl text-3xl leading-tight font-semibold sm:text-4xl">See how your group thinks together</h1>
        <p className="mt-3 max-w-xl text-muted-foreground">
          An assistant for discussion coaches. It marks every collaborative move with evidence, you confirm it, and you
          get a group report to coach from.
        </p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Link to="/new" className={buttonVariants({ variant: "primary", size: "lg" })}>
            Start a new analysis<ArrowRight aria-hidden />
          </Link>
          <Link to="/codebook" className={buttonVariants({ size: "lg" })}>Read the codebook</Link>
        </div>
      </BrandBanner>

      <Section title="How it works">
        <ol className="grid gap-4 md:grid-cols-3">
          {STEPS.map(({ icon: Icon, tone, title, text }, i) => (
            <li key={title} className="rounded-xl border bg-card p-5 shadow-card">
              <span aria-hidden className={cn("flex size-10 items-center justify-center rounded-full rounded-bl-none", tone)}>
                <Icon className="size-5" />
              </span>
              <p className="mt-4 text-xs font-semibold tracking-wide text-muted-foreground uppercase">Step {i + 1}</p>
              <h3 className="mt-1 font-semibold">{title}</h3>
              <p className="mt-1.5 text-sm text-muted-foreground">{text}</p>
            </li>
          ))}
        </ol>
      </Section>

      <Section title="Five collaborative behaviors" description="What the agent looks for in every utterance.">
        <Behaviors />
      </Section>

      <Section title="Recent analyses">
        <RecentAnalyses />
      </Section>
    </div>
  );
}

function Section({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <section>
      <h2 className="text-xl font-semibold">{title}</h2>
      {description && <p className="mt-1 text-sm text-muted-foreground">{description}</p>}
      <div className="mt-4">{children}</div>
    </section>
  );
}

function Behaviors() {
  const { list } = useBehaviors();
  return (
    <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
      {list.map((b) => (
        <li key={b.id} style={behaviorColorVars(b)}
          className="rounded-xl border border-t-4 border-t-(--c) bg-card p-4 shadow-card dark:border-t-(--c-dark)">
          <span className="font-mono text-xs font-semibold text-(--c) dark:text-(--c-dark)">{b.id}</span>
          <h3 className="mt-1 text-sm leading-snug font-semibold">{b.name}</h3>
          <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{b.definition}</p>
        </li>
      ))}
    </ul>
  );
}

function RecentAnalyses() {
  const sessions = useSessions();
  if (sessions.isPending) return <p className="text-sm text-muted-foreground">Loading analyses…</p>;
  if (sessions.isError) return <p className="text-sm text-muted-foreground">Could not load analyses: {sessions.error.message}</p>;
  if (sessions.data.length === 0) {
    return (
      <div className="rounded-xl border border-dashed bg-card p-6 text-center text-sm text-muted-foreground">
        No analyses yet. <Link to="/new" className="font-semibold text-primary underline-offset-4 hover:underline">Start the first one</Link>.
      </div>
    );
  }
  return (
    <ul className="divide-y overflow-hidden rounded-xl border bg-card shadow-card">
      {recentFirst(sessions.data, 4).map((s) => (
        <li key={s.id}>
          <Link to={`/sessions/${s.id}`}
            className="flex items-center gap-3 px-5 py-3.5 hover:bg-muted focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary">
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm font-medium">{s.title}</div>
              <div className="mt-0.5 text-xs text-muted-foreground">{formatTime(s.created)}</div>
            </div>
            <StatusBadge session={s} />
            <ChevronRight aria-hidden className="size-4 shrink-0 text-muted-foreground" />
          </Link>
        </li>
      ))}
    </ul>
  );
}

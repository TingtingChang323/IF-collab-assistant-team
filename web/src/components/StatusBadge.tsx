import type { SessionSummary } from "@/api/types";
import { statusOf, type StatusTone } from "@/lib/sessions";
import { cn } from "@/lib/utils";

const TONE: Record<StatusTone, string> = {
  running: "bg-primary/15 text-primary",
  action: "bg-warning text-warning-foreground",
  done: "bg-success/15 text-success",
  error: "bg-destructive text-destructive-foreground",
  idle: "bg-muted text-muted-foreground",
};

export function StatusBadge({ session, className }: { session: Pick<SessionSummary, "step" | "run_status" | "improve">; className?: string }) {
  const { label, tone } = statusOf(session);
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full px-2 py-px text-[11px] font-semibold whitespace-nowrap", TONE[tone], className)}>
      {tone === "running" && <span aria-hidden className="size-1.5 animate-pulse rounded-full bg-current" />}
      {label}
    </span>
  );
}

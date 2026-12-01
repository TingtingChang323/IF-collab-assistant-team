import type { SessionSummary } from "@/api/types";

export type StatusTone = "running" | "action" | "done" | "error" | "idle";

/** The one status a coach needs to see for a session in the list or header. */
export function statusOf(s: Pick<SessionSummary, "step" | "run_status" | "improve">): { label: string; tone: StatusTone } {
  if (s.run_status === "running") return { label: "Running", tone: "running" };
  if (s.run_status === "failed") return { label: "Failed", tone: "error" };
  if (s.step === "AWAITING_REVIEW") return { label: "Needs review", tone: "action" };
  if (s.improve?.status === "ready") return { label: "Codebook proposal", tone: "action" };
  if (s.improve?.status === "analyzing") return { label: "Proposing changes", tone: "running" };
  if (s.step === "REPORTED") return { label: "Report ready", tone: "done" };
  return { label: "Not started", tone: "idle" };
}

export const DATE_GROUPS = ["Today", "This week", "Older"] as const;
export type DateGroup = (typeof DATE_GROUPS)[number];

/** Group by local calendar day: "This week" is the 6 days before today. Empty groups are dropped. */
export function groupByDate<T extends Pick<SessionSummary, "created">>(items: readonly T[], now: Date = new Date()) {
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const weekStart = today - 6 * 86_400_000;
  const groups = new Map<DateGroup, T[]>(DATE_GROUPS.map((g) => [g, []]));
  for (const item of items) {
    const t = new Date(item.created).getTime();
    groups.get(t >= today ? "Today" : t >= weekStart ? "This week" : "Older")!.push(item);
  }
  return DATE_GROUPS.map((group) => ({ group, items: groups.get(group)! })).filter((g) => g.items.length > 0);
}

export const matchesSearch = (s: Pick<SessionSummary, "title" | "source">, query: string) => {
  const q = query.trim().toLowerCase();
  return !q || s.title.toLowerCase().includes(q) || s.source.toLowerCase().includes(q);
};

export const formatTime = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

/** The home page's short list: sessions waiting for the coach (or running) first, then the newest. */
export function recentFirst<T extends Pick<SessionSummary, "step" | "run_status" | "improve" | "created">>(items: readonly T[], limit: number) {
  const urgent = (s: T) => ["action", "running"].includes(statusOf(s).tone);
  return [...items]
    .sort((a, b) => Number(urgent(b)) - Number(urgent(a)) || b.created.localeCompare(a.created))
    .slice(0, limit);
}

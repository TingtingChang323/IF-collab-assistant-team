import { NavLink } from "react-router-dom";
import { useSessions } from "@/api/hooks";
import { StatusBadge } from "@/components/StatusBadge";
import { formatTime, groupByDate, matchesSearch } from "@/lib/sessions";
import { cn } from "@/lib/utils";

/** Past sessions grouped by day. Every state (loading, error, empty, no match) has its own message. */
export function SessionList({ query, onNavigate }: { query: string; onNavigate: () => void }) {
  const sessions = useSessions();
  if (sessions.isPending) return <Note>Loading analyses…</Note>;
  if (sessions.isError) return <Note>Could not load analyses: {sessions.error.message}</Note>;
  if (sessions.data.length === 0) return <Note>No analyses yet. Start one with New analysis.</Note>;

  const groups = groupByDate(sessions.data.filter((s) => matchesSearch(s, query)));
  if (groups.length === 0) return <Note>No analysis matches “{query}”.</Note>;
  return (
    <nav aria-label="Past analyses" className="space-y-4">
      {groups.map(({ group, items }) => (
        <section key={group}>
          <h3 className="px-2 pb-1 text-[11px] font-semibold tracking-wide text-muted-foreground uppercase">{group}</h3>
          <ul className="space-y-0.5">
            {items.map((s) => (
              <li key={s.id}>
                <NavLink to={`/sessions/${s.id}`} onClick={onNavigate}
                  className={({ isActive }) => cn("block rounded-md px-2 py-1.5 hover:bg-muted",
                    "focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary", isActive && "bg-muted")}>
                  <div className="truncate text-sm font-medium" title={s.title}>{s.title}</div>
                  <div className="mt-0.5 flex items-center justify-between gap-2 text-xs text-muted-foreground">
                    <span>{formatTime(s.created)}</span>
                    <StatusBadge session={s} />
                  </div>
                </NavLink>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </nav>
  );
}

const Note = ({ children }: { children: React.ReactNode }) => <p className="px-2 text-sm text-muted-foreground">{children}</p>;

import { ChevronRight } from "lucide-react";
import { Link } from "react-router-dom";
import { useSessions } from "@/api/hooks";
import { StatusBadge } from "@/components/StatusBadge";
import { formatTime, matchesSearch } from "@/lib/sessions";

export function SessionList({ query }: { query: string }) {
  const sessions = useSessions();
  if (sessions.isPending) return <Note>Loading analyses…</Note>;
  if (sessions.isError) return <Note>Could not load analyses. {sessions.error.message}</Note>;
  if (sessions.data.length === 0) {
    return <Note>No analyses yet. <Link to="/new" className="font-semibold text-primary underline">Start an analysis</Link>.</Note>;
  }

  const matches = sessions.data.filter((s) => matchesSearch(s, query));
  const items = [...matches].sort((a, b) => b.created.localeCompare(a.created));
  if (items.length === 0) return <Note>No analyses match “{query.trim()}”.</Note>;

  return (
    <>
      <div aria-hidden className="hidden grid-cols-[minmax(0,1fr)_10rem_9rem_1rem] gap-4 border-y bg-muted/70 px-5 py-2.5 text-xs font-semibold text-muted-foreground sm:grid">
        <span>Analysis</span><span>Created</span><span>Status</span>
      </div>
      <ul aria-label="Analysis results" className="divide-y border-t sm:border-t-0">
        {items.map((s) => (
          <li key={s.id}>
            <Link to={`/sessions/${s.id}`} className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto_1rem] items-center gap-x-3 gap-y-1 px-4 py-3.5
              hover:bg-muted/60 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary
              sm:grid-cols-[minmax(0,1fr)_10rem_9rem_1rem] sm:gap-x-4 sm:px-5">
              <span className="col-start-1 row-start-1 text-sm font-semibold [overflow-wrap:anywhere]">{s.title}</span>
              <time dateTime={s.created} className="col-start-1 row-start-2 text-xs text-muted-foreground sm:col-start-2 sm:row-start-1 sm:text-sm">
                {formatTime(s.created)}
              </time>
              <StatusBadge session={s} className="col-start-2 row-span-2 row-start-1 justify-self-start sm:col-start-3 sm:row-span-1" />
              <ChevronRight aria-hidden className="col-start-3 row-span-2 row-start-1 size-4 text-muted-foreground sm:col-start-4 sm:row-span-1" />
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}

const Note = ({ children }: { children: React.ReactNode }) => (
  <p role="status" className="border-t px-5 py-6 text-sm text-muted-foreground">{children}</p>
);

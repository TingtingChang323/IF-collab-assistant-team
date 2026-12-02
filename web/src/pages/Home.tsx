import { Search } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { useBehaviors } from "@/api/hooks";
import { SessionList } from "@/components/layout/SessionList";

export function Home() {
  const [query, setQuery] = useState("");
  const behaviors = useBehaviors();

  return (
    <div className="space-y-8">
      <header>
        <h1 className="page-title">Analyses</h1>
        <p className="page-description">Review group discussions and prepare feedback for discussion coaches.</p>
      </header>
      <section className="overflow-hidden rounded-lg border bg-card" aria-labelledby="analysis-history">
        <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-4 sm:px-5">
          <h2 id="analysis-history" className="text-lg font-semibold">Analysis history</h2>
          <label className="relative w-full sm:w-60">
            <span className="sr-only">Search analyses</span>
            <Search aria-hidden className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
            <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search analyses"
              className="h-9 w-full rounded-md border bg-background pr-2 pl-9 text-sm focus-visible:outline-2 focus-visible:outline-primary" />
          </label>
        </div>
        <SessionList query={query} />
      </section>
      <section className="space-y-3" aria-labelledby="behavior-reference">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="behavior-reference" className="text-lg font-semibold">Behavior reference</h2>
          <Link to="/codebook" className="text-sm font-semibold text-primary underline-offset-4 hover:underline">Read the codebook</Link>
        </div>
        {behaviors.list.length > 0 && (
          <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
            {behaviors.list.map((b) => (
              <li key={b.id} className="rounded-md border bg-card px-3.5 py-3 text-sm">
                <h3 className="font-semibold">{b.name}</h3>
                <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{b.definition}</p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

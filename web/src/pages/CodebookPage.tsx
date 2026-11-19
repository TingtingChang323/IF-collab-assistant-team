import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useCodebook } from "@/api/hooks";
import { CodebookMarkdown, revealAnchor } from "@/components/CodebookMarkdown";
import { RuleResults } from "@/components/CodebookSheet";
import { Alert } from "@/components/ui/alert";
import { Card } from "@/components/ui/card";
import { ruleAnchor, searchRules, sections } from "@/lib/codebook";
import { cn } from "@/lib/utils";

/** The whole codebook with a contents list and rule search. Any rule can be linked as /codebook#rule-B1-C2. */
export function CodebookPage() {
  const codebook = useCodebook();
  const location = useLocation();
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const body = useRef<HTMLDivElement>(null);
  const outline = useMemo(() => (codebook.data ? sections(codebook.data.markdown) : []), [codebook.data]);

  // The content loads after navigation, so the browser cannot jump to the hash by itself.
  useEffect(() => {
    if (codebook.data && body.current && location.hash) revealAnchor(body.current, decodeURIComponent(location.hash.slice(1)));
  }, [codebook.data, location.hash]);

  if (codebook.isPending) return <p className="text-muted-foreground">Loading codebook…</p>;
  if (codebook.isError) return <Alert>{codebook.error.message}</Alert>;

  const results = searchRules(codebook.data.rules, query);
  return (
    <div className="grid gap-4 lg:grid-cols-[15rem_minmax(0,1fr)]">
      <aside className="lg:sticky lg:top-16 lg:max-h-[calc(100dvh-5rem)] lg:self-start lg:overflow-y-auto">
        <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search rules"
          aria-label="Search rules"
          className="mb-3 h-8 w-full rounded-md border bg-card px-2 text-sm focus-visible:outline-2 focus-visible:outline-primary" />
        {query ? (
          <RuleResults results={results} onOpen={(id) => navigate({ hash: ruleAnchor(id) })} />
        ) : (
          <nav aria-label="Codebook contents">
            <ul className="space-y-0.5 text-sm">
              {outline.map((s) => (
                <li key={s.id}>
                  <Link to={{ hash: s.id }} className={cn("block rounded px-2 py-1 hover:bg-muted",
                    s.level === 3 && "pl-5 text-muted-foreground", location.hash === `#${s.id}` && "bg-muted font-medium text-foreground")}>
                    {s.title}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        )}
      </aside>
      <Card>
        <p className="mb-2 text-right text-sm">
          <Link to="/codebook/changes" className="text-primary underline">Version history</Link>
        </p>
        <div ref={body}>
          <CodebookMarkdown markdown={codebook.data.markdown} />
        </div>
      </Card>
    </div>
  );
}

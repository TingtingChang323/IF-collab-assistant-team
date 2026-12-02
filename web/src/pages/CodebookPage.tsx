import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useCodebook } from "@/api/hooks";
import { CodebookMarkdown, revealAnchor } from "@/components/CodebookMarkdown";
import { RuleResults } from "@/components/CodebookSheet";
import { Alert } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";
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
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="page-title">Codebook</h1>
          <p className="page-description">Definitions and rules for labeling discussion behaviors.</p>
        </div>
        <Link to="/codebook/changes" className={buttonVariants()}>Version history</Link>
      </header>
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold">Contents</h2>
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search rules"
            aria-label="Search rules"
            className="h-9 w-full rounded-md border bg-background px-3 text-sm focus-visible:outline-2 focus-visible:outline-primary sm:w-60" />
        </div>
        {query ? (
          <div className="mt-3"><RuleResults results={results} onOpen={(id) => navigate({ hash: ruleAnchor(id) })} /></div>
        ) : (
          <nav aria-label="Codebook contents" className="mt-3">
            <ul className="flex flex-wrap gap-1.5 text-sm">
              {outline.map((s) => (
                <li key={s.id}>
                  <Link to={{ hash: s.id }} aria-current={location.hash === `#${s.id}` ? "location" : undefined}
                    className={cn("block rounded-md border px-2.5 py-1.5 hover:bg-muted",
                      s.level === 3 && "text-muted-foreground", location.hash === `#${s.id}` && "bg-selection font-medium text-foreground")}>
                    {s.title}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        )}
      </Card>
      <Card className="sm:p-7">
        <div ref={body}>
          <CodebookMarkdown markdown={codebook.data.markdown} />
        </div>
      </Card>
    </div>
  );
}

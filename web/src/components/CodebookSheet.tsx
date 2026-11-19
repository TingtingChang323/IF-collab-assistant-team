import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useCodebook } from "@/api/hooks";
import { CodebookMarkdown, revealAnchor } from "@/components/CodebookMarkdown";
import { Dialog, SheetContent } from "@/components/ui/dialog";
import { Select } from "@/components/ui/field";
import { ruleAnchor, searchRules, sectionOfRule, sections } from "@/lib/codebook";

/** A rule to show; `n` changes on every request so opening the same rule again scrolls to it again. */
export interface RuleRequest {
  id: string;
  n: number;
}

interface CodebookSheetProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  request: RuleRequest | null;
  onOpenRule: (id: string) => void;
}

/** Sections a reviewer looks up while labeling: overall rules, each behavior, and the tie-breakers. */
const BROWSABLE = (id: string, level: number) => level === 3 || id === "section-1" || id === "section-4";

/** The codebook beside the review list: one section at a time, opened at the rule the AI cited. */
export function CodebookSheet({ open, onOpenChange, request, onOpenRule }: CodebookSheetProps) {
  const codebook = useCodebook();
  const browsable = useMemo(
    () => (codebook.data ? sections(codebook.data.markdown).filter((s) => BROWSABLE(s.id, s.level)) : []),
    [codebook.data],
  );
  // A section the user picked holds until the next rule request.
  const [picked, setPicked] = useState<{ n: number; id: string }>();
  const n = request?.n ?? 0;
  const sectionId = picked?.n === n ? picked.id : request ? sectionOfRule(request.id) : "section-1";
  const section = browsable.find((s) => s.id === sectionId) ?? browsable[0];
  const [query, setQuery] = useState("");
  const results = codebook.data ? searchRules(codebook.data.rules, query) : [];
  const body = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (open && request && body.current) revealAnchor(body.current, ruleAnchor(request.id));
  }, [open, request, section]);

  // Keep the review list clear of the panel on wide screens (see .sheet-open in index.css).
  useEffect(() => {
    if (!open) return;
    document.documentElement.classList.add("sheet-open");
    return () => document.documentElement.classList.remove("sheet-open");
  }, [open]);

  const openRule = (id: string) => {
    setQuery("");
    onOpenRule(id);
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange} modal={false}>
      <SheetContent title={<>Codebook <span className="font-mono text-sm text-muted-foreground">{codebook.data?.version}</span></>}>
        <div className="space-y-2 border-b px-4 py-3">
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search rules (e.g. agreement, B2-N1)"
            aria-label="Search rules"
            className="h-8 w-full rounded-md border bg-background px-2 text-sm focus-visible:outline-2 focus-visible:outline-primary" />
          {!query && (
            <Select aria-label="Codebook section" className="mt-0" value={section?.id ?? ""}
              onChange={(e) => setPicked({ n, id: e.target.value })}>
              {browsable.map((s) => <option key={s.id} value={s.id}>{s.title}</option>)}
            </Select>
          )}
        </div>
        <div ref={body} className="min-h-0 flex-1 overflow-y-auto px-4 py-2">
          {codebook.isPending && <p className="text-sm text-muted-foreground">Loading codebook…</p>}
          {codebook.isError && <p className="text-sm text-destructive-foreground">{codebook.error.message}</p>}
          {query ? (
            <RuleResults results={results} onOpen={openRule} />
          ) : (
            section && <CodebookMarkdown markdown={section.markdown} />
          )}
        </div>
        <div className="border-t px-4 py-2 text-xs">
          <Link to="/codebook" className="text-primary underline">Open the full codebook</Link>
        </div>
      </SheetContent>
    </Dialog>
  );
}

export function RuleResults({ results, onOpen }: { results: [string, string][]; onOpen: (id: string) => void }) {
  if (results.length === 0) return <p className="py-2 text-sm text-muted-foreground">No rule matches.</p>;
  return (
    <ul className="divide-y text-sm">
      {results.map(([id, text]) => (
        <li key={id}>
          <button type="button" onClick={() => onOpen(id)}
            className="w-full cursor-pointer py-2 text-left hover:bg-muted focus-visible:outline-2 focus-visible:outline-primary">
            <span className="font-mono font-semibold">{id}</span> <span className="text-muted-foreground">{text}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}

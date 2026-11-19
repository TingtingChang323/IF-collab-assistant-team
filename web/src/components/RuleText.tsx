import { createContext, useContext } from "react";
import { splitRuleIds } from "@/lib/codebook";

interface RuleLinks {
  known: ReadonlySet<string>;
  open: (ruleId: string) => void;
}

/** Provided where a codebook panel can open; without a provider, rule ids render as plain text. */
export const RuleLinkContext = createContext<RuleLinks | null>(null);

/** Text (often model output) with each known rule id turned into a button that opens that rule. */
export function RuleText({ text }: { text: string }) {
  const links = useContext(RuleLinkContext);
  if (!links) return <>{text}</>;
  return (
    <>
      {splitRuleIds(text, links.known).map((p, i) =>
        p.ruleId ? (
          <button key={i} type="button" onClick={() => links.open(p.ruleId!)} title={`Open rule ${p.ruleId} in the codebook`}
            className="cursor-pointer rounded font-mono text-primary underline decoration-dotted underline-offset-2 hover:decoration-solid
              focus-visible:outline-2 focus-visible:outline-primary">
            {p.text}
          </button>
        ) : (
          <span key={i}>{p.text}</span>
        ),
      )}
    </>
  );
}

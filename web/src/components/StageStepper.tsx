import { Check } from "lucide-react";
import type { Step } from "@/api/types";
import { STAGE_OF, STAGES } from "@/lib/stages";
import { cn } from "@/lib/utils";

export function StageStepper({ step }: { step: Step }) {
  const reached = STAGE_OF[step];
  return (
    <>
      <ol className="grid grid-cols-5 gap-2 sm:gap-3" aria-label="Analysis stages">
        {STAGES.map((name, i) => {
          const done = i < reached;
          const current = i === reached;
          return (
            <li key={name} aria-current={current ? "step" : undefined}
              className={cn("min-w-0 border-t-3 pt-2 text-xs sm:text-sm",
                done && "border-primary",
                current && "border-accent font-semibold",
                !done && !current && "border-border text-muted-foreground")}>
              <span className="sr-only sm:not-sr-only">
                {done && <Check className="mr-1 inline-block size-3.5 align-text-bottom" aria-hidden />}
                {name}
                {done && <span className="sr-only"> (complete)</span>}
              </span>
            </li>
          );
        })}
      </ol>
      <p className="-mt-0.5 text-sm font-semibold sm:hidden">{STAGES[reached] ?? "Analysis complete"}</p>
    </>
  );
}

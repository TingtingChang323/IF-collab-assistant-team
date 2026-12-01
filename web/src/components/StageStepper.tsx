import { Check } from "lucide-react";
import type { Step } from "@/api/types";
import { STAGE_OF, STAGES } from "@/lib/stages";
import { cn } from "@/lib/utils";

export function StageStepper({ step }: { step: Step }) {
  const reached = STAGE_OF[step];
  return (
    <ol className="grid grid-cols-5 gap-1.5" aria-label="Analysis stages">
      {STAGES.map((name, i) => {
        const done = i < reached;
        const current = i === reached;
        return (
          <li key={name} aria-current={current ? "step" : undefined}
            className={cn("flex items-center justify-center gap-1 rounded-md px-1 py-2 text-center text-xs sm:text-sm",
              done && "bg-success font-semibold text-card",
              current && "bg-accent/15 font-semibold outline-2 -outline-offset-2 outline-primary",
              !done && !current && "bg-muted text-muted-foreground")}>
            {done && <Check className="size-3.5 shrink-0" aria-hidden />}
            <span>{name}</span>
            {done && <span className="sr-only">(done)</span>}
          </li>
        );
      })}
    </ol>
  );
}

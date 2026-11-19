import type { CSSProperties, ReactNode } from "react";
import type { Behavior } from "@/api/types";
import { cn } from "@/lib/utils";

/** Light and dark colors come from behaviors.json; CSS picks one by color scheme. */
export const behaviorColorVars = (b: Behavior) => ({ "--c": b.color, "--c-dark": b.color_dark }) as CSSProperties;

export function BehaviorChip({ behavior }: { behavior: Behavior }) {
  return (
    <span style={behaviorColorVars(behavior)} title={behavior.id}
      className="rounded-full border-[1.5px] border-current px-2 py-px text-xs font-bold text-(--c) dark:text-(--c-dark)">
      {behavior.name}
    </span>
  );
}

export function MutedChip({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn("rounded-full border px-2 py-px text-xs text-muted-foreground", className)}>{children}</span>;
}

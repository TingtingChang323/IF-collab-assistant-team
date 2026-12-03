import markUrl from "@/assets/if-mark.png";
import { cn } from "@/lib/utils";

export const IfMark = ({ className }: { className?: string }) => (
  <img src={markUrl} alt="" className={cn("w-auto", className)} />
);

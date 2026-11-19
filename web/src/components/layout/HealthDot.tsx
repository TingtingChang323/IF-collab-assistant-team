import { useHealth } from "@/api/hooks";
import { cn } from "@/lib/utils";

export function HealthDot() {
  const { data, isError, isPending } = useHealth();
  const text = isPending ? "Checking model…"
    : isError ? "Server not reachable"
    : data.ready ? `Model ready: ${data.model}` : `Model not available: ${data.model}. Is Ollama running?`;
  return (
    <div className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
      <span aria-hidden className={cn("size-2.5 rounded-full bg-muted-foreground",
        data?.ready && "bg-success", (isError || data?.ready === false) && "bg-destructive-foreground")} />
      {text}
    </div>
  );
}

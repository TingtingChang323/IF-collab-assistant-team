import { Link, Outlet } from "react-router-dom";
import { HealthDot } from "./HealthDot";

export function AppShell() {
  return (
    <div className="mx-auto max-w-5xl px-4 pb-16">
      <header className="flex flex-wrap items-start justify-between gap-4 pt-8 pb-5">
        <div>
          <h1 className="text-2xl font-bold leading-tight">
            <Link to="/new" className="hover:underline">Discussion Behavior Assistant</Link>
          </h1>
          <p className="mt-1 text-muted-foreground">
            The agent proposes behavior labels, you review them, and the agent writes the coaching report from your labels.
            Everything runs on this computer.
          </p>
        </div>
        <HealthDot />
      </header>
      <main className="space-y-4">
        <Outlet />
      </main>
    </div>
  );
}

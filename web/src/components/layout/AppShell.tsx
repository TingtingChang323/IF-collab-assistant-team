import { Plus } from "lucide-react";
import { Link, NavLink, Outlet, useMatch } from "react-router-dom";
import { IfMark } from "@/components/brand";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { HealthDot } from "./HealthDot";

export function AppShell() {
  const session = useMatch("/sessions/:id");
  const links = [
    { to: "/", label: "Analyses", sectionActive: Boolean(session) },
    { to: "/compare", label: "Compare" },
    { to: "/codebook", label: "Codebook" },
    { to: "/codebook/changes", label: "Codebook changes" },
  ];

  return (
    <div className="min-h-dvh">
      <a href="#main-content" className="sr-only focus:not-sr-only focus:absolute focus:z-30 focus:bg-card focus:p-3">
        Skip to content
      </a>
      <header className="navy-theme bg-background text-foreground">
        <div className="mx-auto grid max-w-7xl grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 px-4 sm:px-8
          lg:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]">
          <Link to="/" className="flex w-fit min-w-0 items-center gap-2 py-3 focus-visible:outline-2 focus-visible:outline-accent">
            <IfMark className="h-8 shrink-0 sm:h-9" />
            <span className="min-w-0">
              <span className="block text-sm leading-tight font-semibold">Interactivity Foundation</span>
              <span className="hidden text-xs text-muted-foreground sm:block">Discussion Behavior Assistant</span>
            </span>
          </Link>
          <nav aria-label="Main navigation" className="col-span-2 row-start-2 flex flex-wrap items-stretch gap-x-3 whitespace-nowrap
            sm:gap-x-6 lg:col-span-1 lg:col-start-2 lg:row-start-1 lg:self-stretch">
            {links.map(({ to, label, sectionActive }) => (
              <NavLink key={to} to={to} end
                className={({ isActive }) => cn("flex min-h-10 items-center border-b-[3px] px-0.5 pt-[3px] text-xs font-medium sm:text-sm",
                  "focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent",
                  isActive || sectionActive ? "border-accent text-foreground" : "border-transparent text-muted-foreground hover:text-foreground")}>
                {label}
              </NavLink>
            ))}
          </nav>
          <div className="col-start-2 row-start-1 flex items-center justify-end gap-4 lg:col-start-3">
            <div className="hidden xl:block"><HealthDot /></div>
            <Link to="/new" className={cn(buttonVariants({ variant: "primary" }), "px-2.5 sm:px-3")}>
              <Plus aria-hidden />New analysis
            </Link>
          </div>
        </div>
      </header>
      <main id="main-content" tabIndex={-1} className="mx-auto max-w-5xl space-y-5 px-4 py-8 focus:outline-none sm:px-8 sm:py-10">
        <Outlet />
      </main>
      <footer className="mx-auto max-w-5xl px-4 pb-6 sm:px-8 xl:hidden">
        <HealthDot />
      </footer>
    </div>
  );
}

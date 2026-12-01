import { BookOpen, History, House, Plus, Search } from "lucide-react";
import { useState } from "react";
import { Link, NavLink } from "react-router-dom";
import { useCodebook } from "@/api/hooks";
import { IfMark } from "@/components/brand";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { HealthDot } from "./HealthDot";
import { SessionList } from "./SessionList";

const navItem = ({ isActive }: { isActive: boolean }) =>
  cn("flex items-center gap-2 rounded-md px-1 py-1 text-sm hover:bg-muted", isActive && "bg-muted font-medium");

/** `onNavigate` closes the mobile drawer after a link is followed. */
export function Sidebar({ onNavigate }: { onNavigate: () => void }) {
  const [query, setQuery] = useState("");
  const codebook = useCodebook();
  return (
    <div className="navy-theme flex h-full flex-col bg-background text-foreground">
      <div className="space-y-3 p-3">
        <Link to="/" onClick={onNavigate} className="flex items-center gap-2.5 px-1 pt-1 font-heading text-base leading-tight font-semibold">
          <IfMark className="h-8 shrink-0" />
          Discussion Behavior Assistant
        </Link>
        <Link to="/new" onClick={onNavigate} className={cn(buttonVariants({ variant: "primary" }), "w-full")}>
          <Plus aria-hidden />New analysis
        </Link>
        <label className="relative block">
          <span className="sr-only">Search analyses</span>
          <Search aria-hidden className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search"
            className="h-8 w-full rounded-md border bg-background pr-2 pl-8 text-sm focus-visible:outline-2 focus-visible:outline-primary" />
        </label>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto px-1 pb-3">
        <SessionList query={query} onNavigate={onNavigate} />
      </div>
      <div className="space-y-2 border-t p-3 text-xs">
        <NavLink to="/" end onClick={onNavigate} className={navItem}>
          <House className="size-4" aria-hidden />Home
        </NavLink>
        <NavLink to="/codebook" end onClick={onNavigate} className={navItem}>
          <BookOpen className="size-4" aria-hidden />Codebook
          {codebook.data && <span className="ml-auto font-mono text-xs text-muted-foreground">{codebook.data.version}</span>}
        </NavLink>
        <NavLink to="/codebook/changes" onClick={onNavigate} className={navItem}>
          <History className="size-4" aria-hidden />Codebook changes
        </NavLink>
        <HealthDot />
      </div>
    </div>
  );
}

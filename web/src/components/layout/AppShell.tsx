import { Menu, PanelLeft } from "lucide-react";
import { useState } from "react";
import { Outlet, useMatch } from "react-router-dom";
import { useSessions } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Dialog, DrawerContent } from "@/components/ui/dialog";
import { Sidebar } from "./Sidebar";

const COLLAPSED_KEY = "sidebar-collapsed";

function readCollapsed(): boolean {
  try {
    return localStorage.getItem(COLLAPSED_KEY) === "1";
  } catch {
    return false;
  }
}

/** Sidebar on wide screens (collapsible, remembered), a drawer on small ones. */
export function AppShell() {
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const toggle = () => {
    const next = !collapsed;
    setCollapsed(next);
    try {
      localStorage.setItem(COLLAPSED_KEY, next ? "1" : "0");
    } catch {
      /* a preference only */
    }
  };

  return (
    <div className="flex min-h-dvh">
      {!collapsed && (
        <aside className="sticky top-0 hidden h-dvh w-72 shrink-0 lg:block">
          <Sidebar onNavigate={() => undefined} />
        </aside>
      )}
      <Dialog open={drawerOpen} onOpenChange={setDrawerOpen}>
        <DrawerContent title="Analyses">
          <Sidebar onNavigate={() => setDrawerOpen(false)} />
        </DrawerContent>
      </Dialog>
      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-20 flex h-12 items-center gap-2 border-b bg-background/90 px-3 backdrop-blur">
          <Button variant="ghost" size="sm" className="lg:hidden" aria-label="Open analyses" onClick={() => setDrawerOpen(true)}>
            <Menu />
          </Button>
          <Button variant="ghost" size="sm" className="hidden lg:inline-flex" onClick={toggle}
            aria-label={collapsed ? "Show sidebar" : "Hide sidebar"} aria-pressed={!collapsed}>
            <PanelLeft />
          </Button>
          <Breadcrumb />
        </header>
        <main className="mx-auto max-w-5xl space-y-4 px-4 py-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

function Breadcrumb() {
  const home = useMatch("/");
  const session = useMatch("/sessions/:id");
  const codebook = useMatch("/codebook");
  const changes = useMatch("/codebook/changes");
  const sessions = useSessions();
  const [area, page] = home ? [null, "Home"] : codebook ? ["Reference", "Codebook"] : changes ? ["Reference", "Codebook changes"]
    : ["Analyses", session ? sessions.data?.find((s) => s.id === session.params.id)?.title ?? "Analysis" : "New analysis"];
  return (
    <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-sm text-muted-foreground">
      {area && <><span>{area}</span><span aria-hidden>›</span></>}
      <span className="truncate font-medium text-foreground" aria-current="page">{page}</span>
    </nav>
  );
}

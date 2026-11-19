import * as D from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export const Dialog = D.Root;
export const DialogClose = D.Close;

const overlay = "fixed inset-0 z-40 bg-black/40";

interface DialogContentProps {
  title: string;
  description?: ReactNode;
  children?: ReactNode;
  footer?: ReactNode;
}

/** A centered modal. Radix traps focus, closes on Escape, and returns focus to the trigger. */
export function DialogContent({ title, description, children, footer }: DialogContentProps) {
  return (
    <D.Portal>
      <D.Overlay className={overlay} />
      <D.Content className="fixed top-1/2 left-1/2 z-50 w-[calc(100%-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2
        rounded-xl border bg-card p-5 shadow-xl focus:outline-none">
        <D.Title className="text-base font-semibold">{title}</D.Title>
        <D.Description className={cn("mt-1 text-sm text-muted-foreground", !description && "sr-only")}>
          {description ?? title}
        </D.Description>
        {children && <div className="mt-4">{children}</div>}
        {footer && <div className="mt-5 flex justify-end gap-2">{footer}</div>}
        <D.Close aria-label="Close" className="absolute top-3 right-3 rounded p-1 text-muted-foreground hover:bg-muted">
          <X className="size-4" />
        </D.Close>
      </D.Content>
    </D.Portal>
  );
}

/** A panel sliding in from the left (the sidebar on small screens). */
export function DrawerContent({ title, children }: { title: string; children: ReactNode }) {
  return (
    <D.Portal>
      <D.Overlay className={overlay} />
      <D.Content className="fixed inset-y-0 left-0 z-50 w-72 max-w-[85vw] border-r bg-card shadow-xl focus:outline-none">
        <D.Title className="sr-only">{title}</D.Title>
        <D.Description className="sr-only">{title}</D.Description>
        {children}
      </D.Content>
    </D.Portal>
  );
}

/** A non-modal panel on the right: the page behind it stays usable (e.g. reviewing while reading rules). */
export function SheetContent({ title, children }: { title: ReactNode; children: ReactNode }) {
  return (
    <D.Portal>
      <D.Content onInteractOutside={(e) => e.preventDefault()}
        className="fixed inset-y-0 right-0 z-30 flex w-[30rem] max-w-full flex-col border-l bg-card shadow-xl focus:outline-none">
        <div className="flex items-center justify-between gap-2 border-b px-4 py-3">
          <D.Title className="text-base font-semibold">{title}</D.Title>
          <D.Close aria-label="Close" className="rounded p-1 text-muted-foreground hover:bg-muted"><X className="size-4" /></D.Close>
        </div>
        <D.Description className="sr-only">Codebook rules</D.Description>
        {children}
      </D.Content>
    </D.Portal>
  );
}

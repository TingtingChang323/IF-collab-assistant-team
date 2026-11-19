import * as M from "@radix-ui/react-dropdown-menu";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

export const DropdownMenu = M.Root;
export const DropdownMenuTrigger = M.Trigger;

export const DropdownMenuContent = ({ className, ...p }: ComponentProps<typeof M.Content>) => (
  <M.Portal>
    <M.Content align="end" sideOffset={4}
      className={cn("z-50 min-w-48 rounded-lg border bg-card p-1 text-sm shadow-lg", className)} {...p} />
  </M.Portal>
);

export const DropdownMenuItem = ({ className, ...p }: ComponentProps<typeof M.Item>) => (
  <M.Item className={cn("flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 outline-none select-none",
    "data-[highlighted]:bg-muted data-[disabled]:pointer-events-none data-[disabled]:opacity-50 [&_svg]:size-4", className)} {...p} />
);

export const DropdownMenuSeparator = () => <M.Separator className="my-1 h-px bg-border" />;

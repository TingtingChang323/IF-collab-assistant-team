import * as T from "@radix-ui/react-tabs";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

export const Tabs = T.Root;
export const TabsContent = T.Content;

export const TabsList = ({ className, ...p }: ComponentProps<typeof T.List>) => (
  <T.List className={cn("flex gap-1 overflow-x-auto border-b", className)} {...p} />
);

export const TabsTrigger = ({ className, ...p }: ComponentProps<typeof T.Trigger>) => (
  <T.Trigger className={cn("flex min-h-11 cursor-pointer items-center gap-1.5 border-b-[3px] border-transparent px-3 pt-[3px] text-sm",
    "whitespace-nowrap text-muted-foreground hover:text-foreground",
    "data-[state=active]:border-accent data-[state=active]:font-semibold data-[state=active]:text-foreground",
    "disabled:cursor-not-allowed disabled:opacity-55 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary", className)} {...p} />
);

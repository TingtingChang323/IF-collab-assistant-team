import { cva, type VariantProps } from "class-variance-authority";
import { AlertTriangle, CircleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

const alertVariants = cva("flex gap-2 rounded-md px-3 py-2.5 text-sm whitespace-pre-line [&_svg]:mt-0.5 [&_svg]:size-4 [&_svg]:shrink-0", {
  variants: {
    variant: {
      warning: "bg-warning text-warning-foreground",
      error: "bg-destructive text-destructive-foreground",
    },
  },
});

type AlertProps = VariantProps<typeof alertVariants> & { children: ReactNode; className?: string };

/** Errors are announced to screen readers; warnings are not urgent. */
export function Alert({ variant = "error", children, className }: AlertProps) {
  const Icon = variant === "warning" ? AlertTriangle : CircleAlert;
  return (
    <div role={variant === "error" ? "alert" : "note"} className={cn(alertVariants({ variant }), className)}>
      <Icon aria-hidden />
      <div>{children}</div>
    </div>
  );
}

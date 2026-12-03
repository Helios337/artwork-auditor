import { cva, type VariantProps } from "class-variance-authority";
import * as React from "react";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium",
  {
    variants: {
      variant: {
        default: "border-slate-200 bg-slate-100 text-slate-700",
        pass: "border-emerald-200 bg-emerald-50 text-emerald-700",
        fail: "border-red-200 bg-red-50 text-red-700",
        review: "border-amber-200 bg-amber-50 text-amber-800",
        neutral: "border-slate-200 bg-white text-slate-600",
        critical: "border-red-300 bg-red-100 text-red-800",
        high: "border-orange-200 bg-orange-50 text-orange-800",
        medium: "border-amber-200 bg-amber-50 text-amber-800",
        low: "border-slate-200 bg-slate-50 text-slate-600",
        info: "border-sky-200 bg-sky-50 text-sky-700",
      },
    },
    defaultVariants: { variant: "default" },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}

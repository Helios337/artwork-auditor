import { Badge } from "@/components/ui/badge";

const VERDICT: Record<string, { label: string; variant: "pass" | "fail" | "review" | "neutral" }> = {
  pass: { label: "PASS", variant: "pass" },
  fail: { label: "FAIL", variant: "fail" },
  needs_review: { label: "NEEDS REVIEW", variant: "review" },
  not_applicable: { label: "NOT APPLICABLE", variant: "neutral" },
};

const SEVERITY = {
  critical: "critical",
  high: "high",
  medium: "medium",
  low: "low",
  info: "info",
} as const;

export function VerdictBadge({ verdict }: { verdict: string | null }) {
  const entry = VERDICT[verdict ?? ""] ?? { label: "PENDING", variant: "neutral" as const };
  return <Badge variant={entry.variant}>{entry.label}</Badge>;
}

export function SeverityBadge({ severity }: { severity: string }) {
  const variant = SEVERITY[severity as keyof typeof SEVERITY] ?? "neutral";
  return <Badge variant={variant}>{severity.toUpperCase()}</Badge>;
}

export function StatusBadge({ status }: { status: string }) {
  const variant =
    status === "succeeded"
      ? "pass"
      : status === "failed"
        ? "fail"
        : status === "running"
          ? "info"
          : "neutral";
  return <Badge variant={variant}>{status.toUpperCase()}</Badge>;
}

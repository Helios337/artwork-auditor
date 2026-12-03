"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { SeverityBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { api, type Finding } from "@/lib/api";

const SEVERITY_RANK: Record<string, number> = {
  critical: 0,
  high: 1,
  medium: 2,
  low: 3,
  info: 4,
};

function ReviewActions({ finding }: { finding: Finding }) {
  const router = useRouter();
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function decide(decision: "accept" | "reject") {
    setPending(decision);
    setError(null);
    try {
      await api(`/api/findings/${finding.id}/review`, {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ decision, reviewer_email: "reviewer@local" }),
      });
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Review failed");
    } finally {
      setPending(null);
    }
  }

  if (finding.status !== "open" && finding.status !== "needs_review") {
    return (
      <Badge variant={finding.status === "accepted" ? "fail" : "pass"}>
        {finding.status.toUpperCase()}
      </Badge>
    );
  }

  return (
    <div className="flex flex-col items-end gap-1">
      <div className="flex gap-2">
        <Button size="sm" variant="destructive" onClick={() => decide("accept")} disabled={!!pending}>
          {pending === "accept" ? "..." : "Confirm"}
        </Button>
        <Button size="sm" variant="outline" onClick={() => decide("reject")} disabled={!!pending}>
          {pending === "reject" ? "..." : "Dismiss"}
        </Button>
      </div>
      {error ? <span className="text-[11px] text-red-600">{error}</span> : null}
    </div>
  );
}

export function FindingList({ findings }: { findings: Finding[] }) {
  const ordered = [...findings].sort(
    (a, b) => (SEVERITY_RANK[a.severity] ?? 9) - (SEVERITY_RANK[b.severity] ?? 9),
  );

  if (ordered.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-slate-300 bg-white px-6 py-12 text-center text-sm text-slate-500">
        No findings. Either the artwork passed every approved rule, or no rules
        were applicable to this run.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {ordered.map((finding) => (
        <article key={finding.id} className="rounded-lg border border-slate-200 bg-white p-5">
          <div className="flex items-start justify-between gap-4">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <SeverityBadge severity={finding.severity} />
                <span className="font-mono text-xs text-slate-500">{finding.code}</span>
                <Badge variant="neutral">{Math.round(finding.confidence * 100)}% confidence</Badge>
              </div>
              <h3 className="text-sm font-semibold text-slate-900">{finding.title}</h3>
              <p className="text-sm text-slate-600">{finding.description}</p>
            </div>
            <ReviewActions finding={finding} />
          </div>

          <dl className="mt-4 grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
            <div className="rounded-md bg-slate-50 px-3 py-2">
              <dt className="text-xs font-medium uppercase text-slate-500">Expected</dt>
              <dd className="mt-1 text-slate-800">{finding.expected ?? "-"}</dd>
            </div>
            <div className="rounded-md bg-slate-50 px-3 py-2">
              <dt className="text-xs font-medium uppercase text-slate-500">Detected</dt>
              <dd className="mt-1 text-slate-800">{finding.detected ?? "-"}</dd>
            </div>
          </dl>

          {finding.recommended_fix ? (
            <p className="mt-3 text-sm text-slate-600">
              <span className="font-medium text-slate-800">Fix: </span>
              {finding.recommended_fix}
            </p>
          ) : null}

          {finding.evidence.length > 0 ? (
            <p className="mt-3 text-xs text-slate-500">
              {finding.evidence.length} evidence location
              {finding.evidence.length === 1 ? "" : "s"} highlighted on the artwork.
            </p>
          ) : null}
        </article>
      ))}
    </div>
  );
}

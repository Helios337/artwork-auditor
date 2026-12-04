import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { ChecksResponse } from "@/lib/api";

const STATUS_VARIANT = {
  pass: "pass",
  fail: "fail",
  needs_review: "review",
  not_applicable: "neutral",
} as const;

const STATUS_LABEL = {
  pass: "PASS",
  fail: "FAIL",
  needs_review: "REVIEW",
  not_applicable: "N/A",
} as const;

export function ChecksPanel({ checks }: { checks: ChecksResponse }) {
  const summary = checks.summary;

  return (
    <Card>
      <CardHeader className="flex flex-wrap items-center justify-between gap-3">
        <CardTitle>All checks</CardTitle>
        <div className="flex flex-wrap gap-2 text-xs">
          <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-emerald-700">
            {summary.pass ?? 0} passed
          </span>
          <span className="rounded-full border border-red-200 bg-red-50 px-2 py-0.5 text-red-700">
            {summary.fail ?? 0} failed
          </span>
          <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-amber-800">
            {summary.needs_review ?? 0} need review
          </span>
          {summary.not_applicable ? (
            <span className="rounded-full border border-slate-200 bg-white px-2 py-0.5 text-slate-600">
              {summary.not_applicable} n/a
            </span>
          ) : null}
        </div>
      </CardHeader>
      <CardContent className="p-0">
        <ul className="divide-y divide-slate-100">
          {checks.items.map((check) => (
            <li key={check.rule_id} className="flex items-start gap-3 px-5 py-3">
              <Badge variant={STATUS_VARIANT[check.status]} className="mt-0.5 shrink-0">
                {STATUS_LABEL[check.status]}
              </Badge>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs text-slate-500">{check.code}</span>
                  <span className="text-xs text-slate-400">{check.category}</span>
                </div>
                <p className="text-sm text-slate-800">{check.requirement}</p>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  {check.source_document}
                  {check.source_page ? `, ${check.source_page}` : ""}
                </p>
              </div>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import type { CompareResponse } from "@/lib/api";

const VARIANT = {
  match: "pass",
  mismatch: "fail",
  missing: "review",
  not_linked: "neutral",
} as const;

export function ComparePanel({ comparison }: { comparison: CompareResponse }) {
  if (!comparison.linked) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Specification comparison</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-slate-600">
            No product specification is linked to this artwork, so there is nothing
            to compare against. Link the artwork to a product with an approved
            specification to enable this stage.
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader className="flex flex-wrap items-center justify-between gap-3">
        <CardTitle>Specification comparison</CardTitle>
        <div className="flex flex-wrap gap-2 text-xs">
          {(["match", "mismatch", "missing"] as const).map((status) => (
            <span
              key={status}
              className="rounded-full border border-slate-200 bg-white px-2 py-0.5 text-slate-600"
            >
              {status}: {comparison.summary[status] ?? 0}
            </span>
          ))}
        </div>
      </CardHeader>
      <Table>
        <THead>
          <TR>
            <TH>Field</TH>
            <TH>Approved</TH>
            <TH>Printed</TH>
            <TH className="text-right">Status</TH>
          </TR>
        </THead>
        <TBody>
          {comparison.items.map((row) => (
            <TR key={row.field}>
              <TD className="align-top">
                <p className="font-medium text-slate-900">{row.label}</p>
                {row.note ? (
                  <p className="mt-0.5 text-[11px] text-amber-700">{row.note}</p>
                ) : null}
              </TD>
              <TD className="max-w-[240px] align-top break-words text-xs text-slate-600">
                {row.expected ?? "-"}
              </TD>
              <TD className="max-w-[240px] align-top break-words text-xs text-slate-600">
                {row.detected ?? "-"}
              </TD>
              <TD className="align-top text-right">
                <Badge variant={VARIANT[row.status]}>{row.status.toUpperCase()}</Badge>
              </TD>
            </TR>
          ))}
          {comparison.items.length === 0 ? (
            <TR>
              <TD colSpan={4} className="py-10 text-center text-sm text-slate-500">
                No comparison rows were recorded for this run.
              </TD>
            </TR>
          ) : null}
        </TBody>
      </Table>
    </Card>
  );
}

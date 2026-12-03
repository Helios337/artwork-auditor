import Link from "next/link";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { StatusBadge, VerdictBadge } from "@/components/status-badge";
import { api, type AnalysisRun } from "@/lib/api";
import { formatDate } from "@/lib/utils";

export const dynamic = "force-dynamic";

export default async function AnalysesPage() {
  let runs: AnalysisRun[] = [];
  try {
    runs = await api<AnalysisRun[]>("/api/analysis");
  } catch {
    runs = [];
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold text-slate-900">Audits</h1>
        <p className="mt-1 text-sm text-slate-500">
          Every run pins the exact artwork, rule versions and specification used.
        </p>
      </header>

      <Card>
        <CardHeader>
          <CardTitle>All audit runs</CardTitle>
        </CardHeader>
        <Table>
          <THead>
            <TR>
              <TH>Run</TH>
              <TH>Status</TH>
              <TH>Stage</TH>
              <TH>Verdict</TH>
              <TH>Started</TH>
              <TH>Finished</TH>
            </TR>
          </THead>
          <TBody>
            {runs.map((run) => (
              <TR key={run.id}>
                <TD>
                  <Link
                    href={`/analyses/${run.id}`}
                    className="font-mono text-xs text-slate-700 hover:underline"
                  >
                    {run.id.slice(0, 8)}
                  </Link>
                </TD>
                <TD>
                  <StatusBadge status={run.status} />
                </TD>
                <TD className="text-slate-600">{run.stage}</TD>
                <TD>
                  <VerdictBadge verdict={run.verdict} />
                </TD>
                <TD className="whitespace-nowrap text-slate-600">{formatDate(run.started_at)}</TD>
                <TD className="whitespace-nowrap text-slate-600">{formatDate(run.finished_at)}</TD>
              </TR>
            ))}
            {runs.length === 0 ? (
              <TR>
                <TD colSpan={6} className="py-10 text-center text-sm text-slate-500">
                  No audits yet. Upload artwork and run one.
                </TD>
              </TR>
            ) : null}
          </TBody>
        </Table>
      </Card>
    </div>
  );
}

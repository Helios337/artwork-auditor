import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { StatusBadge, VerdictBadge } from "@/components/status-badge";
import { RunAuditButton } from "@/components/run-audit-button";
import { api, type AnalysisRun, type Artwork, type Rulebook } from "@/lib/api";
import { formatBytes, formatDate } from "@/lib/utils";

export const dynamic = "force-dynamic";

async function safe<T>(promise: Promise<T>, fallback: T): Promise<T> {
  try {
    return await promise;
  } catch {
    return fallback;
  }
}

function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <Card>
      <CardContent>
        <div className="text-xs font-medium uppercase tracking-wide text-slate-500">
          {label}
        </div>
        <div className="mt-2 text-3xl font-semibold text-slate-900">{value}</div>
        {hint ? <div className="mt-1 text-xs text-slate-500">{hint}</div> : null}
      </CardContent>
    </Card>
  );
}

export default async function DashboardPage() {
  const [artworks, rulebooks, runs] = await Promise.all([
    safe(api<Artwork[]>("/api/artwork"), []),
    safe(api<Rulebook[]>("/api/rulebooks"), []),
    safe(api<AnalysisRun[]>("/api/analysis"), []),
  ]);

  const approved = rulebooks.filter((r) => r.status === "approved").length;
  const needsReview = runs.filter((r) => r.verdict === "needs_review").length;
  const failed = runs.filter((r) => r.verdict === "fail").length;

  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-2xl font-semibold text-slate-900">Dashboard</h1>
        <p className="mt-1 text-sm text-slate-500">
          Artwork launch readiness across the current rulebook set.
        </p>
      </header>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Artworks" value={artworks.length} hint="Uploaded files" />
        <Stat label="Approved rulebooks" value={approved} hint={`${rulebooks.length} total`} />
        <Stat label="Audits run" value={runs.length} hint={`${failed} failed`} />
        <Stat label="Needs review" value={needsReview} hint="Awaiting a human" />
      </div>

      <Card>
        <CardHeader className="flex items-center justify-between">
          <CardTitle>Recent artwork</CardTitle>
          <Link href="/upload" className="text-xs font-medium text-slate-600 hover:text-slate-900">
            Upload artwork
          </Link>
        </CardHeader>
        <Table>
          <THead>
            <TR>
              <TH>File</TH>
              <TH>Category</TH>
              <TH>Pages</TH>
              <TH>Size</TH>
              <TH>Uploaded</TH>
              <TH className="text-right">Action</TH>
            </TR>
          </THead>
          <TBody>
            {artworks.slice(0, 8).map((artwork) => (
              <TR key={artwork.id}>
                <TD className="font-medium text-slate-900">{artwork.filename}</TD>
                <TD className="text-slate-600">{artwork.category ?? "-"}</TD>
                <TD className="text-slate-600">{artwork.page_count}</TD>
                <TD className="text-slate-600">{formatBytes(artwork.size_bytes)}</TD>
                <TD className="whitespace-nowrap text-slate-600">{formatDate(artwork.created_at)}</TD>
                <TD className="text-right">
                  <RunAuditButton artworkId={artwork.id} />
                </TD>
              </TR>
            ))}
            {artworks.length === 0 ? (
              <TR>
                <TD colSpan={6} className="py-10 text-center text-sm text-slate-500">
                  No artwork yet. Upload a PDF or image to begin.
                </TD>
              </TR>
            ) : null}
          </TBody>
        </Table>
      </Card>

      <Card>
        <CardHeader className="flex items-center justify-between">
          <CardTitle>Recent audits</CardTitle>
          <Link href="/analyses" className="text-xs font-medium text-slate-600 hover:text-slate-900">
            View all
          </Link>
        </CardHeader>
        <Table>
          <THead>
            <TR>
              <TH>Run</TH>
              <TH>Status</TH>
              <TH>Stage</TH>
              <TH>Verdict</TH>
              <TH>Started</TH>
            </TR>
          </THead>
          <TBody>
            {runs.slice(0, 8).map((run) => (
              <TR key={run.id}>
                <TD>
                  <Link href={`/analyses/${run.id}`} className="font-mono text-xs text-slate-700 hover:underline">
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
                <TD className="text-slate-600">{formatDate(run.started_at)}</TD>
              </TR>
            ))}
            {runs.length === 0 ? (
              <TR>
                <TD colSpan={5} className="py-10 text-center text-sm text-slate-500">
                  No audits yet.
                </TD>
              </TR>
            ) : null}
          </TBody>
        </Table>
      </Card>
    </div>
  );
}

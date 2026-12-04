"use client";

import { useState } from "react";
import { Download, FileText, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type Report } from "@/lib/api";

export function ReportPanel({
  analysisId,
  initialReport,
}: {
  analysisId: string;
  initialReport: Report | null;
}) {
  const [report, setReport] = useState<Report | null>(initialReport);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function generate() {
    setPending(true);
    setError(null);
    try {
      const created = await api<Report>(`/api/reports/${analysisId}/generate`, {
        method: "POST",
      });
      setReport(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate the report");
    } finally {
      setPending(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Audit report</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-wrap items-center justify-between gap-4">
        <div className="max-w-lg">
          <p className="text-sm text-slate-700">
            {report
              ? "A PDF report is ready. It contains the summary, specification comparison, findings and evidence pages."
              : "Generate a PDF with the summary, specification comparison, findings and trimmed evidence pages."}
          </p>
          {report ? (
            <p className="mt-1 font-mono text-[11px] text-slate-500">
              sha256 {report.content_hash.slice(0, 24)}...
            </p>
          ) : null}
          {error ? <p className="mt-1 text-xs text-red-600">{error}</p> : null}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {report?.download_url ? (
            <a
              href={report.download_url}
              className="inline-flex h-10 items-center gap-2 rounded-md border border-slate-300 bg-white px-4 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-100"
            >
              <Download className="h-4 w-4" />
              Download PDF
            </a>
          ) : null}
          <Button onClick={generate} disabled={pending} size="lg">
            {pending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <FileText className="h-4 w-4" />
            )}
            {report ? "Regenerate" : "Generate report"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

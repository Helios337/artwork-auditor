import Link from "next/link";
import { notFound } from "next/navigation";
import { AutoRefresh } from "@/components/auto-refresh";
import { ArtworkViewer } from "@/components/artwork-viewer";
import { ChatPanel } from "@/components/chat-panel";
import { ChecksPanel } from "@/components/checks-panel";
import { ComparePanel } from "@/components/compare-panel";
import { FindingList } from "@/components/finding-list";
import { ReportPanel } from "@/components/report-panel";
import { StatusBadge, VerdictBadge } from "@/components/status-badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  api,
  type AnalysisRun,
  type Artwork,
  type ChecksResponse,
  type CompareResponse,
  type FindingList as FindingListType,
  type Report,
} from "@/lib/api";
import { formatDate } from "@/lib/utils";

export const dynamic = "force-dynamic";

const STAGES = [
  { key: "render", label: "Process" },
  { key: "ocr", label: "Extract" },
  { key: "rules", label: "Rules" },
  { key: "compare", label: "Compare" },
  { key: "report", label: "Report" },
];

function stageIndex(stage: string): number {
  if (stage === "complete") return 3;
  if (stage === "rendered") return 0;
  const index = STAGES.findIndex((entry) => entry.key === stage);
  return index === -1 ? 0 : index;
}

export default async function AnalysisPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;

  let run: AnalysisRun;
  try {
    run = await api<AnalysisRun>(`/api/analysis/${id}`);
  } catch {
    notFound();
  }

  const [artwork, findings, checks, comparison, report] = await Promise.all([
    api<Artwork>(`/api/artwork/${run.artwork_id}`).catch(() => null),
    api<FindingListType>(`/api/findings/${id}`).catch(() => null),
    api<ChecksResponse>(`/api/analysis/${id}/checks`).catch(() => null),
    api<CompareResponse>(`/api/analysis/${id}/compare`).catch(() => null),
    api<Report>(`/api/reports/${id}`).catch(() => null),
  ]);

  const current = stageIndex(run.stage);
  const pending = run.status === "queued" || run.status === "running";
  const finished = run.status === "succeeded";

  const steps = [
    { label: "Process", done: finished, active: !finished && current === 0 },
    { label: "Extract", done: finished, active: !finished && current === 1 },
    { label: "Rules", done: finished, active: !finished && current === 2 },
    { label: "Compare", done: finished && !!comparison?.linked, active: false },
    { label: "Report", done: !!report, active: false },
  ];

  return (
    <div className="space-y-8">
      {pending ? <AutoRefresh /> : null}

      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <Link href="/analyses" className="hover:underline">
              Audits
            </Link>
            <span>/</span>
            <span className="font-mono">{run.id.slice(0, 8)}</span>
          </div>
          <h1 className="mt-1 text-2xl font-semibold text-slate-900">
            {artwork?.filename ?? "Artwork audit"}
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Started {formatDate(run.started_at)} - finished {formatDate(run.finished_at)}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={run.status} />
          <VerdictBadge verdict={run.verdict} />
        </div>
      </header>

      <Card>
        <CardContent>
          <ol className="flex flex-wrap items-center gap-3 text-xs">
            {steps.map((step, index) => {
              const state = step.done ? "done" : step.active ? "active" : "todo";
              return (
                <li key={step.label} className="flex items-center gap-2">
                  <span
                    className={
                      state === "done"
                        ? "flex h-6 w-6 items-center justify-center rounded-full bg-emerald-100 text-emerald-700"
                        : state === "active"
                          ? "flex h-6 w-6 items-center justify-center rounded-full bg-slate-900 text-white"
                          : "flex h-6 w-6 items-center justify-center rounded-full bg-slate-100 text-slate-400"
                    }
                  >
                    {index + 1}
                  </span>
                  <span className={state === "todo" ? "text-slate-400" : "text-slate-700"}>
                    {step.label}
                  </span>
                  {index < steps.length - 1 ? (
                    <span className="mx-1 h-px w-6 bg-slate-200" />
                  ) : null}
                </li>
              );
            })}
          </ol>
          <p className="mt-3 text-xs text-slate-500">
            Current stage: <span className="font-medium text-slate-700">{run.stage}</span>.
            Compare needs a linked specification. Report is generated on demand.
          </p>
        </CardContent>
      </Card>

      {run.error ? (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {run.error}
        </div>
      ) : null}

      <section className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <div className="lg:sticky lg:top-6">
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
              Artwork with evidence
            </h2>
            {artwork ? (
              <ArtworkViewer artwork={artwork} findings={findings?.items ?? []} />
            ) : (
              <p className="text-sm text-slate-500">Artwork unavailable.</p>
            )}
          </div>
        </div>

        <div className="lg:col-span-5">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
            Findings
          </h2>
          <div className="mb-3 flex flex-wrap gap-2">
            {Object.entries(findings?.counts ?? {}).map(([status, count]) => (
              <span
                key={status}
                className="rounded-full border border-slate-200 bg-white px-2 py-0.5 text-xs text-slate-600"
              >
                {status.replace("_", " ")}: {count}
              </span>
            ))}
          </div>
          <FindingList findings={findings?.items ?? []} />
        </div>
      </section>

      {checks ? <ChecksPanel checks={checks} /> : null}

      {comparison ? <ComparePanel comparison={comparison} /> : null}

      <ReportPanel analysisId={id} initialReport={report} />

      <ChatPanel analysisId={id} />
    </div>
  );
}

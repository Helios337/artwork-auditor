"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Label, Select } from "@/components/ui/input";
import { FileDropzone } from "@/components/file-dropzone";
import { api, type AnalysisRun, type Artwork } from "@/lib/api";

const CATEGORIES = ["food", "beverage", "cosmetic", "pharma"];
const JURISDICTIONS = ["IN", "US", "EU"];

type CreatedAudit = { filename: string; analysisId: string; verdict: string | null };

export function UploadForm() {
  const router = useRouter();
  const [selected, setSelected] = useState<File[]>([]);
  const [category, setCategory] = useState("food");
  const [jurisdiction, setJurisdiction] = useState("US");
  const [pending, setPending] = useState(false);
  const [progress, setProgress] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<CreatedAudit[]>([]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (selected.length === 0) {
      setError("Choose one or more PDF, PNG or JPEG files first.");
      return;
    }

    setPending(true);
    setError(null);
    setCreated([]);
    const finished: CreatedAudit[] = [];
    const failures: string[] = [];

    for (const [index, file] of selected.entries()) {
      setProgress(`${index + 1} of ${selected.length}: ${file.name}`);
      try {
        const form = new FormData();
        form.append("file", file);
        form.append("category", category);
        form.append("jurisdiction", jurisdiction);

        const artwork = await api<Artwork>("/api/artwork/upload", {
          method: "POST",
          body: form,
        });
        const analysis = await api<AnalysisRun>(`/api/analysis/${artwork.id}/run`, {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: "{}",
        });
        finished.push({
          filename: file.name,
          analysisId: analysis.id,
          verdict: analysis.verdict,
        });
      } catch (err) {
        failures.push(`${file.name}: ${err instanceof Error ? err.message : "failed"}`);
      }
    }

    setProgress(null);
    setPending(false);

    if (finished.length === 1 && failures.length === 0) {
      router.push(`/analyses/${finished[0].analysisId}`);
      return;
    }

    setCreated(finished);
    if (failures.length) setError(failures.join("; "));
    setSelected([]);
  }

  return (
    <Card>
      <CardContent className="p-6">
        <form onSubmit={submit} className="space-y-6">
          <FileDropzone
            id="file"
            files={selected}
            onFilesChange={setSelected}
            accept="application/pdf,image/png,image/jpeg"
            multiple
            title="Drop packaging artwork here"
            description="PDF, PNG or JPEG. Select several files to audit them in one run."
            hint="Vector PDFs enable font-size checks. Raster images cannot be measured physically."
            disabled={pending}
          />

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <Label htmlFor="category">Product category</Label>
              <Select
                id="category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                disabled={pending}
              >
                {CATEGORIES.map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label htmlFor="jurisdiction">Destination market</Label>
              <Select
                id="jurisdiction"
                value={jurisdiction}
                onChange={(e) => setJurisdiction(e.target.value)}
                disabled={pending}
              >
                {JURISDICTIONS.map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          {error ? (
            <div className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          ) : null}

          {created.length > 0 ? (
            <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
              <p className="flex items-center gap-2 font-medium">
                <CheckCircle2 className="h-4 w-4" />
                {created.length} audit{created.length === 1 ? "" : "s"} created
              </p>
              <ul className="mt-2 space-y-1">
                {created.map((item) => (
                  <li key={item.analysisId} className="flex items-center gap-2">
                    <span className="truncate font-mono text-xs">{item.filename}</span>
                    <Link
                      href={`/analyses/${item.analysisId}`}
                      className="shrink-0 text-xs underline hover:no-underline"
                    >
                      open audit
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-5">
            <p className="text-xs text-slate-500">
              {selected.length > 0
                ? `${selected.length} file${selected.length === 1 ? "" : "s"} ready`
                : "No files selected"}
            </p>
            <Button type="submit" size="lg" disabled={pending || selected.length === 0}>
              {pending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  {progress ?? "Uploading..."}
                </>
              ) : selected.length > 1 ? (
                `Upload and audit ${selected.length} files`
              ) : (
                "Upload and audit"
              )}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

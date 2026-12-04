"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { api, type AnalysisRun, type Artwork } from "@/lib/api";

const CATEGORIES = ["food", "beverage", "cosmetic", "pharma"];
const JURISDICTIONS = ["IN", "US", "EU"];

type CreatedAudit = { filename: string; analysisId: string; verdict: string | null };

export function UploadForm() {
  const router = useRouter();
  const fileRef = useRef<HTMLInputElement>(null);
  const [selected, setSelected] = useState<File[]>([]);
  const [category, setCategory] = useState("food");
  const [jurisdiction, setJurisdiction] = useState("US");
  const [pending, setPending] = useState(false);
  const [progress, setProgress] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<CreatedAudit[]>([]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const files = selected.length ? selected : Array.from(fileRef.current?.files ?? []);
    if (files.length === 0) {
      setError("Choose one or more PDF, PNG or JPEG files first.");
      return;
    }

    setPending(true);
    setError(null);
    setCreated([]);
    const finished: CreatedAudit[] = [];
    const failures: string[] = [];

    for (const [index, file] of files.entries()) {
      setProgress(`${index + 1} of ${files.length}: ${file.name}`);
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
    if (failures.length) {
      setError(failures.join("; "));
    }
    if (fileRef.current) fileRef.current.value = "";
    setSelected([]);
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Upload packaging artwork</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="space-y-5">
          <div>
            <Label htmlFor="file">Artwork files</Label>
            <Input
              id="file"
              ref={fileRef}
              type="file"
              multiple
              accept="application/pdf,image/png,image/jpeg"
              className="h-auto py-2"
              onChange={(event) => setSelected(Array.from(event.target.files ?? []))}
            />
            <p className="mt-1 text-xs text-slate-500">
              Select one or many. PDF preferred; vector PDFs enable font-size
              checks, raster images cannot be measured physically.
            </p>
            {selected.length > 0 ? (
              <p className="mt-2 text-xs text-slate-600">
                {selected.length} file{selected.length === 1 ? "" : "s"} selected:{" "}
                {selected.map((file) => file.name).join(", ")}
              </p>
            ) : null}
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label htmlFor="category">Product category</Label>
              <Select id="category" value={category} onChange={(e) => setCategory(e.target.value)}>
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
            <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {error}
            </div>
          ) : null}

          {created.length > 0 ? (
            <div className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-3 text-sm text-emerald-800">
              <p className="font-medium">
                {created.length} audit{created.length === 1 ? "" : "s"} created.
              </p>
              <ul className="mt-2 space-y-1">
                {created.map((item) => (
                  <li key={item.analysisId}>
                    <span className="font-mono text-xs">{item.filename}</span>{" "}
                    <Link
                      href={`/analyses/${item.analysisId}`}
                      className="underline hover:no-underline"
                    >
                      open audit
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          <Button type="submit" disabled={pending}>
            {pending
              ? progress ?? "Uploading and queuing audits..."
              : `Upload and audit${selected.length > 1 ? ` (${selected.length})` : ""}`}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { api, type AnalysisRun, type Artwork } from "@/lib/api";

const CATEGORIES = ["food", "beverage", "cosmetic", "pharma"];
const JURISDICTIONS = ["IN", "US", "EU"];

export function UploadForm() {
  const router = useRouter();
  const fileRef = useRef<HTMLInputElement>(null);
  const [category, setCategory] = useState("food");
  const [jurisdiction, setJurisdiction] = useState("US");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const file = fileRef.current?.files?.[0];
    if (!file) {
      setError("Choose a PDF, PNG or JPEG file first.");
      return;
    }

    setPending(true);
    setError(null);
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
      router.push(`/analyses/${analysis.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
      setPending(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Upload packaging artwork</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="space-y-5">
          <div>
            <Label htmlFor="file">Artwork file</Label>
            <Input
              id="file"
              ref={fileRef}
              type="file"
              accept="application/pdf,image/png,image/jpeg"
              className="h-auto py-2"
            />
            <p className="mt-1 text-xs text-slate-500">
              PDF preferred. Vector PDFs enable font-size checks; raster images
              cannot be measured physically.
            </p>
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

          <Button type="submit" disabled={pending}>
            {pending ? "Uploading and queuing audit..." : "Upload and audit"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

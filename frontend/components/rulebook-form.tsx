"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { FileDropzone } from "@/components/file-dropzone";
import { api, type Rulebook } from "@/lib/api";

const CATEGORIES = ["food", "beverage", "cosmetic", "pharma"];

type RulePayload = {
  code: string;
  category: string;
  requirement: string;
  source_document: string;
  source_page?: string | null;
  jurisdiction: string;
  product_category?: string | null;
  severity?: string;
  validation_method?: string;
  params?: Record<string, unknown>;
};

function parseRules(raw: string): RulePayload[] {
  const parsed = JSON.parse(raw);
  const rules = Array.isArray(parsed) ? parsed : parsed.rules;
  if (!Array.isArray(rules)) {
    throw new Error("Rules JSON must be an array or an object with a 'rules' array.");
  }
  return rules as RulePayload[];
}

export function RulebookForm() {
  const router = useRouter();
  const [sources, setSources] = useState<File[]>([]);
  const [rulesFiles, setRulesFiles] = useState<File[]>([]);
  const [title, setTitle] = useState("");
  const [jurisdiction, setJurisdiction] = useState("US");
  const [category, setCategory] = useState("food");
  const [pending, setPending] = useState(false);
  const [progress, setProgress] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<{ title: string; id: string; ruleCount: number }[]>([]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (sources.length === 0) {
      setError("Choose one or more PDF or Word rulebooks.");
      return;
    }
    if (!title.trim()) {
      setError("Give the rulebook a title.");
      return;
    }

    let sharedRules: RulePayload[] | null = null;
    const rulesFile = rulesFiles[0];
    if (rulesFile) {
      if (sources.length > 1) {
        setError("Structured rules JSON can only be used with a single rulebook.");
        return;
      }
      try {
        sharedRules = parseRules(await rulesFile.text());
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not read the rules JSON.");
        return;
      }
    }

    setPending(true);
    setError(null);
    setCreated([]);
    const finished: { title: string; id: string; ruleCount: number }[] = [];
    const failures: string[] = [];

    for (const [index, file] of sources.entries()) {
      setProgress(`${index + 1} of ${sources.length}: ${file.name}`);
      const rulebookTitle = sources.length === 1 ? title.trim() : `${title.trim()} - ${file.name}`;
      try {
        const form = new FormData();
        form.append("file", file);
        form.append("title", rulebookTitle);
        form.append("jurisdiction", jurisdiction);
        form.append("product_category", category);

        const rulebook = await api<Rulebook>("/api/rulebooks/upload", {
          method: "POST",
          body: form,
        });

        if (sharedRules) {
          await api(`/api/rulebooks/${rulebook.id}/rules/bulk`, {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({
              rules: sharedRules.map((rule) => ({
                ...rule,
                jurisdiction: rule.jurisdiction || jurisdiction,
                product_category: rule.product_category ?? category,
              })),
            }),
          });
        }

        finished.push({
          title: rulebookTitle,
          id: rulebook.id,
          ruleCount: rulebook.rule_count + (sharedRules?.length ?? 0),
        });
      } catch (err) {
        failures.push(`${file.name}: ${err instanceof Error ? err.message : "failed"}`);
      }
    }

    setProgress(null);
    setPending(false);
    setCreated(finished);
    if (failures.length) setError(failures.join("; "));
    setSources([]);
    setRulesFiles([]);
    setTitle("");
    router.refresh();
  }

  return (
    <Card>
      <CardContent className="p-6">
        <form onSubmit={submit} className="space-y-5">
          <div>
            <Label htmlFor="title">Title</Label>
            <Input
              id="title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="FSSAI Labelling and Display Regulations"
              disabled={pending}
            />
            <p className="mt-1 text-xs text-slate-500">
              With several files, each rulebook is titled with its file name.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <Label htmlFor="jurisdiction">Jurisdiction</Label>
              <Select
                id="jurisdiction"
                value={jurisdiction}
                onChange={(e) => setJurisdiction(e.target.value)}
                disabled={pending}
              >
                <option value="IN">IN - India</option>
                <option value="US">US - United States</option>
                <option value="EU">EU - Europe</option>
              </Select>
            </div>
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
          </div>

          <div>
            <Label>Source documents</Label>
            <FileDropzone
              id="pdf"
              files={sources}
              onFilesChange={setSources}
              accept="application/pdf,.docx"
              multiple
              title="Drop rulebooks here"
              description="PDF or Word. Select several to import them together."
              disabled={pending}
            />
          </div>

          <div>
            <Label>Structured rules (optional)</Label>
            <FileDropzone
              id="rules"
              files={rulesFiles}
              onFilesChange={setRulesFiles}
              accept="application/json"
              multiple={false}
              title="Drop a rules JSON file"
              description="Only for a single rulebook. Otherwise rules are read from the document."
              hint="Use the RULE <CODE> block format for deterministic extraction."
              disabled={pending}
            />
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
                {created.length} rulebook{created.length === 1 ? "" : "s"} uploaded as drafts
              </p>
              <ul className="mt-2 space-y-1">
                {created.map((item) => (
                  <li key={item.id} className="flex items-center gap-2">
                    <span className="truncate">{item.title}</span>
                    <span className="shrink-0 text-xs">({item.ruleCount} rules)</span>
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-xs">
                Drafts produce no findings until a human approves them on the{" "}
                <Link href="/rulebooks" className="underline hover:no-underline">
                  rulebooks page
                </Link>
                .
              </p>
            </div>
          ) : null}

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-5">
            <p className="text-xs text-slate-500">
              {sources.length > 0
                ? `${sources.length} file${sources.length === 1 ? "" : "s"} ready`
                : "No files selected"}
            </p>
            <Button type="submit" size="lg" disabled={pending || sources.length === 0}>
              {pending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  {progress ?? "Uploading..."}
                </>
              ) : sources.length > 1 ? (
                `Upload ${sources.length} rulebooks`
              ) : (
                "Upload rulebook"
              )}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

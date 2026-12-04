"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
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
  const pdfRef = useRef<HTMLInputElement>(null);
  const rulesRef = useRef<HTMLInputElement>(null);
  const [selected, setSelected] = useState<File[]>([]);
  const [title, setTitle] = useState("");
  const [jurisdiction, setJurisdiction] = useState("US");
  const [category, setCategory] = useState("food");
  const [pending, setPending] = useState(false);
  const [progress, setProgress] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<{ title: string; id: string; ruleCount: number }[]>([]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const files = selected.length ? selected : Array.from(pdfRef.current?.files ?? []);
    if (files.length === 0) {
      setError("Choose one or more PDF or Word rulebooks.");
      return;
    }
    if (!title.trim()) {
      setError("Give the rulebook a title.");
      return;
    }

    let sharedRules: RulePayload[] | null = null;
    const rulesFile = rulesRef.current?.files?.[0];
    if (rulesFile) {
      if (files.length > 1) {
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

    for (const [index, file] of files.entries()) {
      setProgress(`${index + 1} of ${files.length}: ${file.name}`);
      const rulebookTitle =
        files.length === 1 ? title.trim() : `${title.trim()} - ${file.name}`;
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
    if (failures.length) {
      setError(failures.join("; "));
    }
    if (pdfRef.current) pdfRef.current.value = "";
    if (rulesRef.current) rulesRef.current.value = "";
    setSelected([]);
    setTitle("");
    router.refresh();
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Add rulebooks</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="space-y-4">
          <div>
            <Label htmlFor="title">Title</Label>
            <Input
              id="title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="FSSAI Labelling and Display Regulations"
            />
            <p className="mt-1 text-xs text-slate-500">
              When you select several files, each rulebook is titled with the file name.
            </p>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label htmlFor="jurisdiction">Jurisdiction</Label>
              <Select
                id="jurisdiction"
                value={jurisdiction}
                onChange={(e) => setJurisdiction(e.target.value)}
              >
                <option value="IN">IN - India</option>
                <option value="US">US - United States</option>
                <option value="EU">EU - Europe</option>
              </Select>
            </div>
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
          </div>
          <div>
            <Label htmlFor="pdf">Source documents (PDF or Word, multiple allowed)</Label>
            <Input
              id="pdf"
              ref={pdfRef}
              type="file"
              multiple
              accept="application/pdf,.docx"
              className="h-auto py-2"
              onChange={(event) => setSelected(Array.from(event.target.files ?? []))}
            />
            {selected.length > 0 ? (
              <p className="mt-2 text-xs text-slate-600">
                {selected.length} file{selected.length === 1 ? "" : "s"} selected:{" "}
                {selected.map((file) => file.name).join(", ")}
              </p>
            ) : null}
          </div>
          <div>
            <Label htmlFor="rules">Structured rules (JSON, optional, single rulebook only)</Label>
            <Input
              id="rules"
              ref={rulesRef}
              type="file"
              accept="application/json"
              className="h-auto py-2"
            />
            <p className="mt-1 text-xs text-slate-500">
              Rules are extracted from the document automatically. Use the RULE
              &lt;CODE&gt; block format for deterministic extraction; free-form
              documents are sent to the configured LLM. Everything stays in draft
              until a human approves the rulebook.
            </p>
          </div>

          {error ? (
            <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {error}
            </div>
          ) : null}

          {created.length > 0 ? (
            <div className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-3 text-sm text-emerald-800">
              <p className="font-medium">
                {created.length} rulebook{created.length === 1 ? "" : "s"} uploaded as drafts.
              </p>
              <ul className="mt-2 space-y-1">
                {created.map((item) => (
                  <li key={item.id}>
                    {item.title}{" "}
                    <span className="text-xs">({item.ruleCount} rules)</span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          <Button type="submit" disabled={pending}>
            {pending
              ? progress ?? "Uploading rulebooks..."
              : `Upload rulebook${selected.length > 1 ? `s (${selected.length})` : ""}`}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

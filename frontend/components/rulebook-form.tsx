"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { api, type Rulebook } from "@/lib/api";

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
  const [title, setTitle] = useState("");
  const [jurisdiction, setJurisdiction] = useState("US");
  const [category, setCategory] = useState("food");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const pdf = pdfRef.current?.files?.[0];
    if (!pdf) {
      setError("Choose the source rulebook PDF.");
      return;
    }
    if (!title.trim()) {
      setError("Give the rulebook a title.");
      return;
    }

    setPending(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("file", pdf);
      form.append("title", title);
      form.append("jurisdiction", jurisdiction);
      form.append("product_category", category);

      const rulebook = await api<Rulebook>("/api/rulebooks/upload", {
        method: "POST",
        body: form,
      });

      const rulesFile = rulesRef.current?.files?.[0];
      if (rulesFile) {
        const rules = parseRules(await rulesFile.text());
        await api(`/api/rulebooks/${rulebook.id}/rules/bulk`, {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({
            rules: rules.map((rule) => ({
              ...rule,
              jurisdiction: rule.jurisdiction || jurisdiction,
              product_category: rule.product_category ?? category,
            })),
          }),
        });
      }

      pdfRef.current!.value = "";
      if (rulesRef.current) rulesRef.current.value = "";
      setTitle("");
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setPending(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Add a rulebook</CardTitle>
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
                <option value="food">food</option>
                <option value="beverage">beverage</option>
                <option value="cosmetic">cosmetic</option>
                <option value="pharma">pharma</option>
              </Select>
            </div>
          </div>
          <div>
            <Label htmlFor="pdf">Source document (PDF or Word)</Label>
            <Input
              id="pdf"
              ref={pdfRef}
              type="file"
              accept="application/pdf,.docx"
              className="h-auto py-2"
            />
            <p className="mt-1 text-xs text-slate-500">
              Rules are extracted automatically. Use the RULE &lt;CODE&gt; block format
              for deterministic extraction; free-form documents are sent to the
              configured LLM and always land as drafts.
            </p>
          </div>
          <div>
            <Label htmlFor="rules">Structured rules (JSON, optional)</Label>
            <Input
              id="rules"
              ref={rulesRef}
              type="file"
              accept="application/json"
              className="h-auto py-2"
            />
            <p className="mt-1 text-xs text-slate-500">
              Rules stay in draft until a human approves the rulebook.
            </p>
          </div>

          {error ? (
            <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {error}
            </div>
          ) : null}

          <Button type="submit" disabled={pending}>
            {pending ? "Uploading..." : "Upload rulebook"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

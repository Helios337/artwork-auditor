"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { api, type AnalysisRun } from "@/lib/api";

export function RunAuditButton({ artworkId }: { artworkId: string }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    setPending(true);
    setError(null);
    try {
      const analysis = await api<AnalysisRun>(`/api/analysis/${artworkId}/run`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: "{}",
      });
      router.push(`/analyses/${analysis.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start the audit");
      setPending(false);
    }
  }

  return (
    <span className="inline-flex flex-col items-end gap-1">
      <Button size="sm" onClick={run} disabled={pending}>
        {pending ? "Starting..." : "Run audit"}
      </Button>
      {error ? <span className="text-[11px] text-red-600">{error}</span> : null}
    </span>
  );
}

"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { api, type Rulebook } from "@/lib/api";

export function ApproveRulebookButton({
  rulebookId,
  disabled,
}: {
  rulebookId: string;
  disabled?: boolean;
}) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function approve() {
    setPending(true);
    setError(null);
    try {
      await api<Rulebook>(`/api/rulebooks/${rulebookId}/approve`, { method: "POST" });
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval failed");
    } finally {
      setPending(false);
    }
  }

  return (
    <span className="inline-flex flex-col items-end gap-1">
      <Button size="sm" variant="success" onClick={approve} disabled={pending || disabled}>
        {pending ? "Approving..." : "Approve"}
      </Button>
      {error ? <span className="text-[11px] text-red-600">{error}</span> : null}
    </span>
  );
}

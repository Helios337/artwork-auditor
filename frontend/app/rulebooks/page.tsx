import { Badge } from "@/components/ui/badge";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { ApproveRulebookButton } from "@/components/approve-rulebook-button";
import { RulebookForm } from "@/components/rulebook-form";
import { api, type Rulebook } from "@/lib/api";
import { formatDate } from "@/lib/utils";

export const dynamic = "force-dynamic";

export default async function RulebooksPage() {
  let rulebooks: Rulebook[] = [];
  try {
    rulebooks = await api<Rulebook[]>("/api/rulebooks");
  } catch {
    rulebooks = [];
  }

  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-2xl font-semibold text-slate-900">Rulebooks</h1>
        <p className="mt-1 text-sm text-slate-500">
          Rules are proposed as drafts and only produce findings after a human
          approves them.
        </p>
      </header>

      <RulebookForm />

      <Card>
        <CardHeader>
          <CardTitle>Rulebook library</CardTitle>
        </CardHeader>
        <Table>
          <THead>
            <TR>
              <TH>Title</TH>
              <TH>Jurisdiction</TH>
              <TH>Category</TH>
              <TH>Rules</TH>
              <TH>Status</TH>
              <TH>Created</TH>
              <TH className="text-right">Action</TH>
            </TR>
          </THead>
          <TBody>
            {rulebooks.map((rulebook) => (
              <TR key={rulebook.id}>
                <TD className="font-medium text-slate-900">{rulebook.title}</TD>
                <TD className="text-slate-600">{rulebook.jurisdiction}</TD>
                <TD className="text-slate-600">{rulebook.product_category ?? "-"}</TD>
                <TD className="text-slate-600">
                  {rulebook.rule_count}
                  {rulebook.extraction_method ? (
                    <span className="ml-1 text-[10px] text-slate-400">
                      ({rulebook.extraction_method})
                    </span>
                  ) : null}
                </TD>
                <TD>
                  <Badge variant={rulebook.status === "approved" ? "pass" : "neutral"}>
                    {rulebook.status.toUpperCase()}
                  </Badge>
                </TD>
                <TD className="whitespace-nowrap text-slate-600">{formatDate(rulebook.created_at)}</TD>
                <TD className="text-right">
                  {rulebook.status === "approved" ? (
                    <span className="text-xs text-slate-400">Approved</span>
                  ) : (
                    <ApproveRulebookButton
                      rulebookId={rulebook.id}
                      disabled={rulebook.rule_count === 0}
                    />
                  )}
                </TD>
              </TR>
            ))}
            {rulebooks.length === 0 ? (
              <TR>
                <TD colSpan={7} className="py-10 text-center text-sm text-slate-500">
                  No rulebooks yet.
                </TD>
              </TR>
            ) : null}
          </TBody>
        </Table>
      </Card>
    </div>
  );
}

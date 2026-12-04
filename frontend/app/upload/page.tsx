import { CheckCircle2, Gauge, Upload } from "lucide-react";
import { UploadForm } from "@/components/upload-form";

const STEPS = [
  { icon: Upload, title: "Upload", body: "Drop the finished artwork. The original file is preserved unchanged." },
  { icon: Gauge, title: "Automated checks", body: "Text, typography, claims, logos, colour and barcodes are compared to the approved rules." },
  { icon: CheckCircle2, title: "Human review", body: "Confirmed issues and uncertain ones are separated for a reviewer to resolve." },
];

const CHECKS = [
  "Net quantity and units",
  "Ingredient list and allergens",
  "Nutrition values and %DV",
  "Marketing claims",
  "Regulatory and brand logos",
  "Minimum type size",
  "Brand colour",
  "Barcode check digit",
];

export default function UploadPage() {
  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-2xl font-semibold text-slate-900">Upload artwork</h1>
        <p className="mt-1 max-w-2xl text-sm text-slate-500">
          Submit one or many packaging artworks. Each run is pinned to the exact
          file, app rule versions and approved specification used for the audit.
        </p>
      </header>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <UploadForm />
        </div>

        <aside className="space-y-4">
          <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold text-slate-900">How it works</h2>
            <ol className="mt-4 space-y-4">
              {STEPS.map(({ icon: Icon, title, body }, index) => (
                <li key={title} className="flex gap-3">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-100 text-slate-600">
                    <Icon className="h-4 w-4" />
                  </span>
                  <div>
                    <p className="text-sm font-medium text-slate-900">
                      {index + 1}. {title}
                    </p>
                    <p className="mt-0.5 text-xs leading-relaxed text-slate-500">{body}</p>
                  </div>
                </li>
              ))}
            </ol>
          </section>

          <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold text-slate-900">What gets checked</h2>
            <ul className="mt-3 grid grid-cols-1 gap-1.5 text-xs text-slate-600">
              {CHECKS.map((check) => (
                <li key={check} className="flex items-center gap-2">
                  <span className="h-1.5 w-1.5 rounded-full bg-slate-300" />
                  {check}
                </li>
              ))}
            </ul>
          </section>
        </aside>
      </div>
    </div>
  );
}

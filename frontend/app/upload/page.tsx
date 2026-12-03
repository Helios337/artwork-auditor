import { UploadForm } from "@/components/upload-form";

export default function UploadPage() {
  return (
    <div className="max-w-2xl space-y-6">
      <header>
        <h1 className="text-2xl font-semibold text-slate-900">Upload artwork</h1>
        <p className="mt-1 text-sm text-slate-500">
          The original file is preserved unchanged. Every finding links back to
          the exact bytes that were audited.
        </p>
      </header>
      <UploadForm />
    </div>
  );
}

"use client";

import { useRef, useState } from "react";
import { FileText, Image as ImageIcon, UploadCloud, X } from "lucide-react";
import { cn, formatBytes } from "@/lib/utils";

type FileDropzoneProps = {
  id: string;
  files: File[];
  onFilesChange: (files: File[]) => void;
  accept: string;
  multiple?: boolean;
  title: string;
  description?: string;
  hint?: string;
  disabled?: boolean;
};

function KindIcon({ file }: { file: File }) {
  const isImage = file.type.startsWith("image/");
  const Icon = isImage ? ImageIcon : FileText;
  return (
    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-slate-100 text-slate-600">
      <Icon className="h-4 w-4" />
    </span>
  );
}

export function FileDropzone({
  id,
  files,
  onFilesChange,
  accept,
  multiple = true,
  title,
  description,
  hint,
  disabled = false,
}: FileDropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  function add(incoming: FileList | File[]) {
    if (disabled) return;
    const list = Array.from(incoming);
    if (list.length === 0) return;

    if (!multiple) {
      onFilesChange(list.slice(0, 1));
      return;
    }

    const merged = [...files];
    for (const file of list) {
      const duplicate = merged.some(
        (existing) => existing.name === file.name && existing.size === file.size,
      );
      if (!duplicate) merged.push(file);
    }
    onFilesChange(merged);
  }

  function open() {
    if (!disabled) inputRef.current?.click();
  }

  function remove(file: File) {
    onFilesChange(files.filter((existing) => existing !== file));
  }

  return (
    <div
      className={cn(
        "rounded-xl border border-dashed transition-colors",
        dragging
          ? "border-slate-900 bg-slate-100 ring-2 ring-slate-900/10"
          : "border-slate-300 bg-slate-50/60 hover:border-slate-400",
        disabled && "cursor-not-allowed opacity-60",
      )}
      onDragOver={(event) => {
        event.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        add(event.dataTransfer.files);
      }}
    >
      <div
        role="button"
        tabIndex={disabled ? -1 : 0}
        aria-label={title}
        aria-disabled={disabled}
        onClick={open}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            open();
          }
        }}
        className="flex cursor-pointer flex-col items-center justify-center gap-2 px-6 py-10 text-center focus:outline-none focus-visible:ring-2 focus-visible:ring-slate-900/20"
      >
        <span className="flex h-11 w-11 items-center justify-center rounded-full bg-white shadow-sm ring-1 ring-slate-200">
          <UploadCloud className="h-5 w-5 text-slate-600" />
        </span>
        <p className="text-sm font-medium text-slate-900">{title}</p>
        {description ? <p className="max-w-sm text-xs text-slate-500">{description}</p> : null}
        <p className="mt-1 text-[11px] text-slate-400">{hint ?? "Click to browse or drag files here"}</p>
        <input
          id={id}
          ref={inputRef}
          type="file"
          multiple={multiple}
          accept={accept}
          disabled={disabled}
          className="sr-only"
          onChange={(event) => {
            add(event.target.files ?? []);
            event.target.value = "";
          }}
        />
      </div>

      {files.length > 0 ? (
        <ul className="space-y-2 border-t border-slate-200 bg-white/70 p-3">
          {files.map((file) => (
            <li
              key={`${file.name}-${file.size}`}
              className="flex items-center gap-3 rounded-lg border border-slate-200 bg-white px-3 py-2"
            >
              <KindIcon file={file} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm text-slate-800">{file.name}</p>
                <p className="text-[11px] text-slate-500">{formatBytes(file.size)}</p>
              </div>
              <button
                type="button"
                onClick={() => remove(file)}
                className="rounded p-1 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700"
                aria-label={`Remove ${file.name}`}
              >
                <X className="h-4 w-4" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

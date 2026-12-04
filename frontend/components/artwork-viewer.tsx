"use client";

import { useState } from "react";
import { pageImageUrl, type Artwork, type Finding } from "@/lib/api";

const STATUS_COLOUR: Record<string, string> = {
  open: "border-red-600 bg-red-500/10",
  accepted: "border-red-600 bg-red-500/10",
  needs_review: "border-amber-500 bg-amber-400/10",
  rejected: "border-slate-400 bg-slate-400/10",
  modified: "border-sky-500 bg-sky-400/10",
};

const ZOOM_LEVELS = [1, 1.5, 2, 3];

export function ArtworkViewer({
  artwork,
  findings,
}: {
  artwork: Artwork;
  findings: Finding[];
}) {
  const [zoom, setZoom] = useState(1);
  const pages = artwork.pages ?? [];

  if (pages.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-slate-300 bg-white px-6 py-12 text-center text-sm text-slate-500">
        No rendered pages yet. The audit has not processed this artwork.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {pages.map((page) => {
        const boxes = findings.flatMap((finding) =>
          finding.evidence
            .filter((evidence) => evidence.artwork_page_id === page.id && evidence.bbox)
            .map((evidence) => ({
              id: evidence.id,
              bbox: evidence.bbox!,
              status: finding.status,
              label: `${finding.code} - ${finding.title}`,
            })),
        );

        return (
          <figure key={page.id} className="overflow-hidden rounded-lg border border-slate-200 bg-white">
            <figcaption className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-2 text-xs text-slate-500">
              <span>
                Page {page.page_number} - {page.width_px}x{page.height_px}px
                {page.has_native_text
                  ? " - native text"
                  : page.has_ocr_text
                    ? " - OCR text"
                    : " - raster only"}
              </span>
              <span className="flex items-center gap-3">
                <span className="flex items-center gap-1">
                  <span className="inline-block h-2 w-2 rounded-sm border-2 border-red-600 bg-red-500/20" />
                  confirmed
                </span>
                <span className="flex items-center gap-1">
                  <span className="inline-block h-2 w-2 rounded-sm border-2 border-amber-500 bg-amber-400/20" />
                  review
                </span>
                <span className="flex items-center gap-1">
                  {ZOOM_LEVELS.map((level) => (
                    <button
                      key={level}
                      onClick={() => setZoom(level)}
                      className={
                        zoom === level
                          ? "rounded bg-slate-900 px-1.5 py-0.5 text-white"
                          : "rounded px-1.5 py-0.5 hover:bg-slate-100"
                      }
                    >
                      {level * 100}%
                    </button>
                  ))}
                </span>
                <a
                  href={pageImageUrl(artwork.id, page.page_number)}
                  target="_blank"
                  rel="noreferrer"
                  className="hover:underline"
                >
                  Full size
                </a>
              </span>
            </figcaption>
            <div className="max-h-[70vh] overflow-auto bg-slate-100 p-4">
              <div className="relative" style={{ width: `${zoom * 100}%` }}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={pageImageUrl(artwork.id, page.page_number)}
                  alt={`Artwork page ${page.page_number}`}
                  className="block w-full rounded shadow-sm"
                />
                {boxes.map((box) => {
                  const left = (box.bbox.x0 / page.width_px) * 100;
                  const top = (box.bbox.y0 / page.height_px) * 100;
                  const width = ((box.bbox.x1 - box.bbox.x0) / page.width_px) * 100;
                  const height = ((box.bbox.y1 - box.bbox.y0) / page.height_px) * 100;
                  return (
                    <div
                      key={box.id}
                      title={box.label}
                      className={`evidence-box pointer-events-none absolute border-2 ${
                        STATUS_COLOUR[box.status] ?? STATUS_COLOUR.needs_review
                      }`}
                      style={{
                        left: `${left}%`,
                        top: `${top}%`,
                        width: `${width}%`,
                        height: `${height}%`,
                        minWidth: 6,
                        minHeight: 6,
                      }}
                    />
                  );
                })}
              </div>
            </div>
          </figure>
        );
      })}
    </div>
  );
}

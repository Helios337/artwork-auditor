// Server components run in Node and need an absolute URL. The browser uses a
// relative path so the same code works locally, in Docker and behind a tunnel.
const SERVER_BASE = process.env.API_BASE_URL ?? "http://localhost:8000";
const CLIENT_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";

function base(): string {
  return typeof window === "undefined" ? SERVER_BASE : CLIENT_BASE;
}

export type ArtworkPage = {
  id: string;
  page_number: number;
  width_px: number;
  height_px: number;
  dpi: number | null;
  storage_key: string;
  has_native_text: boolean;
  has_ocr_text: boolean;
};

export type Artwork = {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  content_hash: string;
  page_count: number;
  status: string;
  category: string | null;
  jurisdiction: string | null;
  product_id: string | null;
  created_at: string;
  pages?: ArtworkPage[];
};

export type Rulebook = {
  id: string;
  title: string;
  jurisdiction: string;
  product_category: string | null;
  source_filename: string;
  content_hash: string;
  status: string;
  version: number;
  created_at: string;
  rule_count: number;
  extraction_method: string | null;
};

export type AnalysisRun = {
  id: string;
  artwork_id: string;
  status: string;
  stage: string;
  verdict: string | null;
  error: string | null;
  inputs_snapshot: Record<string, unknown>;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
};

export type BBox = { x0: number; y0: number; x1: number; y1: number };

export type Evidence = {
  id: string;
  artwork_page_id: string | null;
  bbox: BBox | null;
  snippet: string | null;
  source_ref: string | null;
};

export type Finding = {
  id: string;
  analysis_run_id: string;
  rule_id: string | null;
  code: string;
  title: string;
  description: string;
  expected: string | null;
  detected: string | null;
  severity: string;
  confidence: number;
  status: string;
  recommended_fix: string | null;
  evidence: Evidence[];
  created_at: string;
};

export type FindingList = {
  analysis_id: string;
  verdict: string | null;
  counts: Record<string, number>;
  items: Finding[];
};

export type Check = {
  rule_id: string;
  code: string;
  requirement: string;
  category: string;
  severity: string;
  status: "pass" | "fail" | "needs_review" | "not_applicable";
  finding_id: string | null;
  source_document: string;
  source_page: string | null;
};

export type ChecksResponse = {
  analysis_id: string;
  verdict: string | null;
  summary: Record<string, number>;
  items: Check[];
};

export type ComparisonRow = {
  field: string;
  label: string;
  expected: string | null;
  detected: string | null;
  status: "match" | "mismatch" | "missing" | "not_linked";
  note: string | null;
};

export type CompareResponse = {
  analysis_id: string;
  linked: boolean;
  summary: Record<string, number>;
  items: ComparisonRow[];
};

export type Report = {
  id: string;
  analysis_run_id: string;
  format: string;
  content_hash: string;
  created_at: string;
  download_url: string | null;
};

export type ChatCitation = {
  finding_id: string | null;
  code: string;
  title: string;
  status: string;
  severity: string;
  confidence: number | null;
  source: string | null;
};

export type ChatAnswer = {
  answer: string;
  citations: ChatCitation[];
  provider: string;
  model: string | null;
};

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${base()}${path}`, {
    cache: "no-store",
    ...init,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const message =
      body?.error?.message ?? body?.detail ?? `Request failed (${response.status})`;
    throw new ApiError(message, response.status);
  }
  return response.json() as Promise<T>;
}

export function pageImageUrl(artworkId: string, pageNumber: number): string {
  // Always relative: the browser resolves it against the page origin, and Next
  // proxies /api to the backend.
  return `/api/artwork/${artworkId}/pages/${pageNumber}/image`;
}

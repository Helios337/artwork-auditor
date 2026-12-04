# Roadmap

Status legend: done, in progress, planned.

## Phase 1 - Foundation (done)

- Monorepo: FastAPI backend, Next.js frontend, Docker Compose for infra.
- 15-table schema with UUIDs, timestamps, foreign keys and content hashes.
- Alembic migrations applied to PostgreSQL.
- Upload APIs for artwork and rulebooks with magic-byte validation and size limits.
- Rule approval gate: draft rules cannot produce findings.
- Health endpoint, structured error responses, CORS.
- 69 backend tests, TypeScript clean, production build passes.

## Phase 2 - Vision (partially done)

Done:
- PDF page count and rendering at configurable DPI.
- PDF-native text extraction with font name, size in points, colour and bbox.
- PaddleOCR for raster images and flattened PDFs, with per-word confidence and
  pixel-space boxes.
- Raster image wrapping and quality metrics (sharpness, contrast, resolution).
- Rendered pages stored in object storage and served to the UI.
- Artwork viewer with zoom and evidence bounding-box overlay, labelled native,
  OCR or raster.
- No-text guard: a page with neither native text nor readable OCR returns one
  review finding instead of a cascade of false "missing" failures.
- OCR findings are always routed to review; typography is never measured from
  OCR.

Remaining:
- Deskew and perspective correction with OpenCV.
- Multi-panel grouping (front/back/side as one logical artwork).
- OCR accuracy measurement against the sample corpus.

## Phase 3 - Rulebook intelligence (done)

- Structured rule model with source document, page, jurisdiction, severity,
  validation method, approval status and content hash.
- Human approval gate and rule versioning by content hash.
- Rulebook upload as PDF or DOCX.
- Deterministic extraction from the `RULE <CODE>` block format, plus
  LLM-assisted draft extraction for free-form documents.
- Jurisdiction filtering: a US artwork only runs US and global rules.

Remaining:
- Effective-date filtering.
- pgvector retrieval for the assistant only.

## Phase 4 - Compliance engine (done for the current rule set)

- 24 validators: net quantity qualifier and dual units, spec match, font size
  per declaration, ingredient presence and spec diff, allergen wording,
  serving size unit, servings consistency, %DV consistency, calorie
  consistency, macro sum, foreign nutrition format, claim conflicts, claim to
  logo requirements, prohibited terms, manufacturer address, UPC/EAN check
  digit and spec match, statement of identity, brand presence, dieline
  detection, logo presence, brand colour.
- Content sheet (xlsx) ingestion into a versioned product specification.
- Field extraction with per-field confidence and pixel-space evidence boxes.
- No-text guard: a raster artwork returns one review finding instead of a
  cascade of false "missing" failures.
- Verdict aggregation: confirmed FAIL beats pending review.
- Verified on a real US carton: 31 checks, 19 findings.

Remaining:
- Numeric tolerance policy per nutrient, configurable per rule.
- Ingredient synonym dictionary (e.g. "vegetable oil" vs "rapeseed oil").
- Multi-panel presence checks (declaration found on any panel).

## Phase 5 - Visual validation (partially done)

Done:
- Logo detection against a per-brand asset library (multi-scale template
  matching). No assets ship, so logo rules route to review until templates are
  added.
- Barcode decoding (zxing-cpp) with UPC-A and EAN-13 check digit validation and
  comparison to the approved UPC.
- Brand colour comparison in CIELAB with configurable delta-E.
- Typography from PDF font metadata per declaration.

Remaining:
- Rotation-invariant logo matching.
- Layout and placement rules.
- Colour checks restricted to vector fills rather than the whole page.

## Phase 6 - Findings and review (partially done)

Done:
- Finding, evidence and review-decision models.
- Accept/reject workflow with verdict recomputation.
- Idempotent runs pinned to artwork hash, spec hash and rule content hashes.
- Evidence boxes rendered on the original artwork.
- Per-rule check list showing what passed, failed, needs review or is not
  applicable.

Remaining:
- Confidence calibration against a golden set.
- Revalidation of affected findings after a review decision.
- Audit log writes for every state change.

## Phase 7 - Frontend and reports (done for the demo)

Done:
- Dashboard, upload, rulebook manager, audit list, analysis workspace,
  artwork viewer with zoom, finding cards, review actions, checks panel.
- Specification comparison panel: approved versus printed, with deltas.
- PDF report generation with summary, comparison, findings and evidence
  pages, stored and hashed.
- Grounded follow-up assistant over checks and findings, with citations, that
  works with or without an LLM.

Remaining:
- Product specification editor and content-sheet upload in the UI.
- Auth and reviewer identity.
- Report templates per customer.

## Known gaps

- No authentication. Reviewer identity comes from the request body.
- Celery is not wired; background work runs in-process. The seam is
  `analysis_service.process_run`, which takes a run id and opens its own session.
- pgvector is not enabled in the local Homebrew database. The Docker image
  (`pgvector/pgvector:pg16`) includes it.
- No golden evaluation set yet. The real-artwork test is a regression test, not
  a measured accuracy benchmark.

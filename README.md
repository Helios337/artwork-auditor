# artwork-auditor

AI-assisted decision support for packaging artwork launch readiness.
It extracts declarations from artwork, checks them against approved rules and
product specifications, and returns PASS / FAIL / NEEDS_REVIEW with evidence
bounding boxes on the original artwork.

This is **not** an autonomous legal approval system. Human review is a required
step for anything the engine cannot prove deterministically.

## Status

Phase 1 (foundation), Phase 2 (vision, native text) and Phase 4 (compliance
engine) are implemented and verified against a real US carton. See
`docs/ROADMAP.md`.

## Architecture

```
backend/   FastAPI + SQLAlchemy + Alembic (modular monolith)
frontend/  Next.js + TypeScript + Tailwind
samples/   generated test artworks and the controlled sample rulebook
```

The API and worker run natively. PostgreSQL, Redis and MinIO run in Docker
Compose. PaddleOCR's official Docker images are x86_64 only, so containerising
the worker on Apple Silicon is not supported; run it natively instead.

## Quick start

```bash
cp .env.example .env
make up                 # postgres, redis, minio
make install            # backend venv + deps
make migrate            # create schema
make run                # http://localhost:8000/docs

cd frontend && npm install && npm run dev   # http://localhost:3000
```

Generate the sample artworks and rulebook:

```bash
cd backend && .venv/bin/python -m app.scripts.seed_samples
```

Audit the real Dancing Fish carton against its content sheet:

```bash
cd backend && .venv/bin/python -m app.scripts.ingest_real \
  --artwork ../samples/real/dancingfish_carton.pdf \
  --sheet ../samples/real/dancingfish_content_sheet.xlsx
```

Generate and upload the internal company rulebook (DOCX + PDF):

```bash
cd backend && .venv/bin/python -m app.scripts.seed_company_rulebook --upload
```

Run tests:

```bash
make test
```

## Brand assets (logo detection)

Logo detection is scaffolded but ships with no assets, because the brand and
regulatory marks are proprietary. Drop PNG or JPG templates into
`backend/var/brand_assets/logos/` and each file becomes a logo name: for
example `usda_organic.png` becomes `usda_organic`, which a rule can reference
with `"validator": "logo_present", "params": {"logo": "usda_organic"}`.
Detection uses multi-scale normalised cross-correlation, so use a clean,
front-on crop of the mark on a plain background. Until templates exist, every
logo rule returns NEEDS_REVIEW with the reason "no logo asset library
configured" rather than guessing. The same applies to brand colour: the check
works today from the rendered page, but the palette must be supplied in the
rule parameters (`"hex": "#5e3991", "delta_e": 8`).

## Rulebook documents

Rulebooks can be uploaded as PDF or DOCX. Two ingestion paths exist. A document
written in the `RULE <CODE>` block format is parsed deterministically, with no
model involved. A free-form document is sent to the configured LLM, which
proposes draft rules that must be approved before they can produce findings.
Both paths land in `draft`; nothing is auto-approved.

## Follow-up questions

Each audit has a grounded assistant. It answers from the run's checks and
findings only, cites check codes, and can answer about checks that passed as
well as failures. With an LLM configured it generates the answer; without one a
deterministic retrieval fallback answers from the same data, so the feature
works offline.

## Verified on real data

`samples/real/` holds a real US granola carton (a dieline proof) and its content
sheet. The engine runs 31 approved rules (20 US FDA/FPLA, 11 company) and
returns FAIL with 19 findings: 10 confirmed, 9 routed to review.

| Severity | Rule | Finding |
| --- | --- | --- |
| critical | FPLA-NETQTY-001 | "480g" has no "Net Wt" qualifier |
| high | FPLA-NETQTY-002 | No US customary unit (oz) |
| high | SPEC-ING-001 | Artwork adds walnuts, flax, pumpkin seeds, strawberries; honey 1% vs 9% |
| high | FDA-ALLERGEN-001 | "May Contain" used for allergens that are ingredients |
| high | FDA-NUTR-002 | Serving size "85" has no unit |
| high | FDA-NUTR-004 | 10 of 11 %DV values do not match the declared amounts |
| high | FDA-NUTR-005 | EU "Typical Values per 100g" panel on a US pack |
| high | FDA-NUTR-006 | Macros imply 535 kcal, panel declares 166 kcal |
| high | FDA-CLAIM-001 | "No Added Sugar" with honey and coconut sugar |
| high | FDA-MFG-001 | Manufacturer name with no place of business |
| high | FDA-ART-001 | File is a dieline proof, not final art |
| high | MKT-001 | Company rulebook repeats the no-added-sugar conflict |
| high | MKT-002 | Organic claim without a verified USDA seal |
| high | BRAND-LOGO-001 | Primary logo not verifiable (no asset library) |
| high | REG-LOGO-001/002 | USDA and vegan marks not verifiable |
| medium | FDA-NUTR-003 | 8 servings x 85 does not reconcile with 480g |
| medium | FDA-NUTR-007 | Macros total 115g for an 85-unit serving |
| medium | REG-LOGO-003 | Recycling mark not verifiable |

Checks that passed include the net quantity matching the spec, the 4.36 mm type
size, ingredient and nutrition presence, the statement of identity, the brand
name, the brand purple `#5e3991`, and the barcode: it decoded as
`0120000000036` (EAN-13) with a valid check digit matching the approved UPC.

The content sheet's own reviewer notes independently flag the allergen wording
and the serving-size ambiguity, which is a useful sanity check on the engine.

## Design decisions

| Decision | Choice | Why |
| --- | --- | --- |
| v1 jurisdiction | India: FSSAI + Legal Metrology | Stated first in the brief; rules are well documented |
| v1 category | Packaged food | Highest declaration density, clearest rule set |
| Artwork types | Vector PDF primary, raster secondary | Physical font size is only measurable from vector PDFs |
| Tenancy | Single tenant | No auth requirement in v1; reviewer identified by header |
| Async jobs | DB status row + in-process runner | Celery adds infra without benefit until analysis is slow |
| Rule retrieval | Deterministic SQL filters | Rules number in the dozens; vector search is for chat only |
| LLM role | Extraction assist and explanations | Never the final compliance decision |
| Confidence | Deterministic signals, not model self-report | LLM confidence numbers are fake precision |

## What the engine will not do

- Claim a physical font size from a photograph without a known scale.
- Invent a legal citation. Rules are proposed by AI only as drafts and must be
  approved by a human before they can produce findings.
- Return PASS for a rule whose validation method is semantic or visual_measure.
  Those can only return NEEDS_REVIEW.

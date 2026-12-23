<div align="center">

# artwork-auditor

**Is this packaging artwork ready to launch?**

AI-assisted review of packaging artwork against regulatory and company rules.
Every finding carries evidence and a source. Anything the engine cannot prove is
routed to a human instead of guessed.

[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Tests](https://img.shields.io/badge/tests-69%20passing-brightgreen)](#tests)
[![Status](https://img.shields.io/badge/status-verified%20on%20real%20artwork-blue)](#verified-on-a-real-carton)

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Helios337/artwork-auditor/blob/main/notebooks/artwork_auditor_colab.ipynb)

</div>

![Analysis workspace](docs/analysis.png)

## Why this exists

A design agency hands over final artwork. Before the company prints a million
cartons, someone has to answer four questions:

1. Is every required declaration present?
2. Does the text match the approved product information?
3. Are the numbers and claims internally consistent?
4. Does it follow the rules for the country it ships to?

That review is slow, repetitive and easy to get wrong. This tool does the
mechanical part and shows its work, so a human can focus on judgement calls.

## What it does

| Capability | Detail |
| --- | --- |
| Reads artwork | PDF text layer with font name, size in points, colour and bounding box. Raster images and flattened PDFs are read with PaddleOCR; boxes are in pixels and physical type size is never claimed from OCR. |
| Reads visual facts | Barcode decoding (UPC-A and EAN-13), dominant colour palette in CIELAB, logo presence against a per-brand asset library. |
| Reads rules | Rulebooks as PDF or Word. A structured block format is parsed deterministically; free-form documents are proposed as drafts by an LLM. |
| Reads product data | Approved content sheets (xlsx) become a versioned product specification. |
| Compares | 24 validators covering presence, format, spec match, numeric consistency, claims, allergens, typography, colour and layout. |
| Compares to the spec | Field-by-field comparison of net quantity, product name, brand, ingredients, allergens, claims and nutrition, with approved versus printed values and the delta. |
| Reports | Generates a PDF with the summary, specification comparison, findings and evidence pages, hashed so the exact report is auditable. |
| Explains | Every finding has expected vs detected, a description, a confidence, a source citation and a bounding box on the artwork. |
| Distinguishes | Confirmed problems are `FAIL`. Ambiguous ones are `NEEDS_REVIEW`. Everything else is `PASS`, shown explicitly. |
| Answers questions | A grounded assistant answers about any check, including ones that passed, and cites check codes. |

## How it works

```mermaid
flowchart TD
    art["Upload the artwork"] --> pages["Render the pages"]
    pages --> facts["Extract text and visual facts"]
    rules["Upload the rules"] --> approve["Parse and approve"]
    spec["Approved specification"] --> version["Version and hash"]
    facts --> validators["Deterministic validators"]
    approve --> validators
    version --> validators
    validators --> findings["Findings with evidence"]
    findings --> verdict{"PASS, FAIL or<br/>NEEDS_REVIEW"}
    verdict --> human["Human review and Q&A"]
```

The LLM never makes a compliance decision. It proposes draft rules and writes
explanations. Every verdict comes from Python.

## Quick start

### Local

```bash
cp .env.example .env
make up                 # postgres, redis, minio
make install            # backend venv + dev dependencies
make install-ocr        # optional: PaddleOCR for raster artwork
make migrate            # schema
make run                # API on http://localhost:8000

cd frontend && npm install && npm run dev   # UI on http://localhost:3000
```

Load the sample data:

```bash
cd backend
.venv/bin/python -m app.scripts.seed_samples
.venv/bin/python -m app.scripts.seed_company_rulebook --local
.venv/bin/python -m app.scripts.ingest_real \
  --artwork ../samples/real/dancingfish_carton.pdf \
  --sheet ../samples/real/dancingfish_content_sheet.xlsx
```

### Google Colab

Open [`notebooks/artwork_auditor_colab.ipynb`](notebooks/artwork_auditor_colab.ipynb)
and run the cells. It uses SQLite, so no Postgres or Docker is needed, and it
opens the UI through the Colab port proxy.

The notebook asks for a GitHub token because the repository is private. Use a
fine-grained token with read-only access.

If the Colab badge cannot open the private repository directly, download the
notebook and upload it to Colab, or open it from Colab's GitHub tab after
authorizing the repository.

### Docker

`docker-compose.yml` runs PostgreSQL with pgvector, Redis and MinIO. The API and
worker run natively, because PaddleOCR's Docker images are x86_64 only and this
project targets Apple Silicon too.

## Verified on a real carton

`samples/real/` contains a real US granola carton (a dieline proof) and its
content sheet. The engine runs 31 approved rules and returns **FAIL** with 19
findings: 10 confirmed, 9 routed to review.

| Severity | Rule | Finding |
| --- | --- | --- |
| critical | FPLA-NETQTY-001 | "480g" has no "Net Wt" qualifier |
| high | FPLA-NETQTY-002 | No US customary unit (oz) |
| high | SPEC-ING-001 | Artwork adds walnuts, flax, pumpkin seeds, strawberries; honey 1% vs 9% |
| high | FDA-ALLERGEN-001 | "May Contain" used for allergens that are ingredients |
| high | FDA-NUTR-002 | Serving size "85" has no unit |
| high | FDA-NUTR-004 | 10 of 11 %DV values contradict the declared amounts |
| high | FDA-NUTR-005 | EU "Typical Values per 100g" panel on a US pack |
| high | FDA-NUTR-006 | Macros imply 535 kcal, panel declares 166 kcal |
| high | FDA-CLAIM-001 | "No Added Sugar" with honey and coconut sugar |
| high | FDA-MFG-001 | Manufacturer name with no place of business |
| high | FDA-ART-001 | File is a dieline proof, not final art |
| high | MKT-002 | Organic claim without a verified USDA seal |
| medium | FDA-NUTR-003 | 8 servings x 85 does not reconcile with 480g |
| medium | FDA-NUTR-007 | Macros total 115g for an 85-unit serving |

Checks that **passed**: net quantity matches the spec, the 4.36 mm type size,
ingredient and nutrition presence, statement of identity, brand name, brand
purple `#5e3991`, and the barcode, which decoded as `0120000000036` (EAN-13)
with a valid check digit matching the approved UPC.

The content sheet's own reviewer notes independently flag the allergen wording
and the serving-size ambiguity. The engine reached the same conclusions and
routed both to review.

## Rulebooks

A rulebook is a document, not code. The deterministic format is readable in Word
and in a PDF:

```
RULE BRAND-LOGO-001
category: brand
severity: high
validator: logo_present
params: {"logo": "primary_logo", "min_width_mm": 20}
requirement: The primary brand logo must appear on the front panel.
source: Brand Guidelines v2
page: Section 3.1
```

Upload it as PDF or DOCX. Rules land as `draft` and cannot produce findings
until a human approves the rulebook. Free-form documents go through the
configured LLM, which proposes drafts with the same approval gate.

## Architecture

```
backend/
  app/
    api/            REST endpoints
    vision/         PDF render, OCR hooks, barcode, colour, logos
    extraction/     text and visual field extraction, LLM client
    ingestion/      content sheets, rulebook documents
    rules/          validators and the compliance engine
    review/         human decisions and verdict aggregation
    services/       artwork, analysis, checks, chat, reports
    models/         SQLAlchemy schema
    tests/          69 tests, including a real-artwork regression
frontend/
  app/              dashboard, upload, rulebooks, audits, workspace
  components/       viewer, findings, checks, chat, UI kit
samples/
  real/             the real carton and content sheet
  rulebooks/        the company rulebook in DOCX and PDF
notebooks/          Colab runner
```

## Where AI is used

AI is used in two places, and it never decides compliance:

| Place | What the model does | Guard |
| --- | --- | --- |
| Rulebook ingestion | Reads a free-form PDF or DOCX and proposes draft rules with a validator and params. | Drafts only. Nothing fires until a human approves the rulebook. Unknown validators are skipped, not guessed. |
| Follow-up Q&A | Answers questions about a run's checks and findings, citing check codes. | Grounded on the stored checks plus facts read from the artwork. A `pass` check is described as passing. Without a key it falls back to deterministic retrieval. |

The compliance verdict is never AI. Every PASS, FAIL and NEEDS_REVIEW comes from
Python validators. `VLM_MODEL` is configurable but not wired to vision yet, so
logo, colour and barcode checks are deterministic and measurably wrong or right.
OCR is PaddleOCR, not an LLM, and its output is treated as low-trust text.

`GET /api/health` reports `llm: configured | disabled` and the active model, so
you can confirm the key loaded without exposing it.

To enable AI, copy `.env.example` to `.env` and set the key:

```bash
cp .env.example .env
# OpenRouter: base URL https://openrouter.ai/api/v1, provider-prefixed model IDs
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_API_KEY=sk-or-v1-...
LLM_MODEL=openai/gpt-4o-mini
```

## Design decisions

| Decision | Choice | Why |
| --- | --- | --- |
| Verdict authority | Python validators | An LLM cannot be audited or cross-examined |
| Rule approval | Human gate | AI-proposed rules must never auto-activate |
| Confidence | Deterministic signals | Model self-reported confidence is fake precision |
| Ambiguity | Route to review | A false FAIL destroys trust faster than a missed one |
| Typography | PDF font metadata only | Physical size is unknowable from a photo |
| Rule retrieval | SQL filters | Rules number in the dozens; vector search is for chat |
| Async jobs | DB status row | Celery adds infra without benefit at this scale |
| API access | Same-origin proxy | Works locally, in Docker and behind a Colab tunnel |

## Limitations

- **OCR is enabled, but OCR text is noisier than a native layer.** Flattened
  PDFs and images are read with PaddleOCR. Any text-derived finding from an OCR
  page is routed to review, never confirmed, because recognition on dense
  packaging copy is not reliable enough to assert a failure. Typography is never
  measured from OCR: a scan has no known scale.
- **Logo detection is scaffolded.** No brand assets ship with the repo, so logo
  rules return `NEEDS_REVIEW` until templates are added to
  `backend/var/brand_assets/logos/`.
- **Colour is sampled from the whole page**, not restricted to vector fills.
- **No authentication.** Reviewer identity comes from the request body.
- **No golden evaluation set.** The real-artwork test is a regression test, not
  a measured accuracy benchmark.

## Tests

```bash
make test        # 69 backend tests
make lint        # ruff
cd frontend && npx tsc --noEmit
```

## Roadmap

See [`docs/ROADMAP.md`](docs/ROADMAP.md) for phase status and known gaps.

## License

Proprietary. All rights reserved.

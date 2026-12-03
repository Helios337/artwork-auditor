"""Ingest the real Dancing Fish artwork and content sheet, then audit it.

Usage:
    python -m app.scripts.ingest_real \
        --artwork "/path/to/carton.pdf" \
        --sheet "/path/to/content_sheet.xlsx"
"""

# ruff: noqa: E501

from __future__ import annotations

import argparse
import hashlib
import json
import uuid
from datetime import date
from pathlib import Path

import pymupdf
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.storage import get_storage, sha256_bytes
from app.ingestion.content_sheet import parse_content_sheet
from app.models.artwork import Artwork
from app.models.enums import ApprovalStatus
from app.models.finding import Finding
from app.models.product import Product, ProductSpecification
from app.models.rulebook import Rule, Rulebook
from app.schemas.artwork import ArtworkUploadMeta
from app.scripts.us_rules import US_RULES
from app.services import analysis_service, artwork_service


def _rules_pdf(title: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), title, fontsize=14)
    y = 110
    for rule in US_RULES:
        page.insert_text((72, y), f"{rule['code']}: {rule['requirement']}", fontsize=8)
        y += 18
    data = doc.tobytes()
    doc.close()
    return data


def _get_or_create_rulebook(db: Session) -> Rulebook:
    title = "US Packaged Food - FDA/FPLA"
    rulebook = db.scalar(select(Rulebook).where(Rulebook.title == title))
    if rulebook is None:
        data = _rules_pdf(title)
        rulebook = Rulebook(
            title=title,
            jurisdiction="US",
            product_category="food",
            source_filename="us_fda_fpla_rules.pdf",
            content_type="application/pdf",
            size_bytes=len(data),
            content_hash=hashlib.sha256(data).hexdigest(),
            storage_key=f"rulebooks/{uuid.uuid4()}/source.pdf",
            status=ApprovalStatus.APPROVED.value,
        )
        get_storage().save(rulebook.storage_key, data)
        db.add(rulebook)
        db.flush()

    existing = {
        rule.code: rule
        for rule in db.scalars(select(Rule).where(Rule.rulebook_id == rulebook.id))
    }
    for rule in US_RULES:
        canonical = json.dumps(rule, sort_keys=True, default=str).encode()
        digest = hashlib.sha256(canonical).hexdigest()
        current = existing.get(rule["code"])
        if current is not None:
            current.params = rule["params"]
            current.requirement = rule["requirement"]
            current.severity = rule["severity"]
            current.content_hash = digest
            continue
        db.add(
            Rule(
                rulebook_id=rulebook.id,
                code=rule["code"],
                category=rule["category"],
                requirement=rule["requirement"],
                source_document=rule["source_document"],
                source_page=rule.get("source_page"),
                jurisdiction="US",
                product_category="food",
                severity=rule["severity"],
                validation_method=rule["validation_method"],
                approval_status=ApprovalStatus.APPROVED.value,
                params=rule["params"],
                content_hash=digest,
            )
        )
    db.commit()
    db.refresh(rulebook)
    return rulebook


def _get_or_create_spec(db: Session, data: dict) -> ProductSpecification:
    digest = hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()
    existing = db.scalar(
        select(ProductSpecification).where(ProductSpecification.content_hash == digest)
    )
    if existing is not None:
        return existing

    product = Product(
        name=data.get("product_name") or "Unnamed product",
        brand=data.get("brand"),
        category="food",
        jurisdiction="US",
    )
    db.add(product)
    db.flush()

    spec = ProductSpecification(
        product_id=product.id,
        version=1,
        data=data,
        status=ApprovalStatus.APPROVED.value,
        content_hash=digest,
        effective_from=date.today(),
    )
    db.add(spec)
    db.commit()
    db.refresh(spec)
    return spec


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artwork", required=True)
    parser.add_argument("--sheet", required=True)
    args = parser.parse_args()

    sheet_bytes = Path(args.sheet).read_bytes()
    artwork_bytes = Path(args.artwork).read_bytes()
    spec_data = parse_content_sheet(sheet_bytes)

    with SessionLocal() as db:
        _get_or_create_rulebook(db)
        spec = _get_or_create_spec(db, spec_data)

        artwork = db.scalar(
            select(Artwork).where(
                Artwork.content_hash == sha256_bytes(artwork_bytes),
                Artwork.product_id == spec.product_id,
            )
        )
        if artwork is None:
            artwork = artwork_service.create_artwork(
                db,
                get_storage(),
                data=artwork_bytes,
                filename=Path(args.artwork).name,
                meta=ArtworkUploadMeta(
                    category="food", jurisdiction="US", product_id=spec.product_id
                ),
            )

        run = analysis_service.create_run(db, artwork.id, spec_id=spec.id)
        analysis_service.process_run(run.id)
        db.refresh(run)

        findings = list(
            db.scalars(select(Finding).where(Finding.analysis_run_id == run.id))
        )

        print(f"\nproduct : {spec_data.get('product_name')} ({spec_data.get('brand')})")
        print(f"spec    : {spec.id}")
        print(f"artwork : {artwork.id}  pages={artwork.page_count}")
        print(f"run     : {run.id}")
        print(f"verdict : {run.verdict}")
        print(f"checks  : {run.inputs_snapshot.get('checks_run')}  findings: {len(findings)}")
        if run.error:
            print(f"error   : {run.error}")

        print("\nFINDINGS")
        for finding in sorted(findings, key=lambda f: f.severity):
            print(f"\n  [{finding.severity.upper():8s}] {finding.code}  ({finding.status}, conf {finding.confidence:.2f})")
            print(f"    {finding.title}")
            print(f"    expected: {finding.expected}")
            print(f"    detected: {finding.detected}")
            print(f"    evidence: {len(finding.evidence)} box(es)")
        print()


if __name__ == "__main__":
    main()

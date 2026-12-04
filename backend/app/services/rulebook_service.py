import json
import logging
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationError
from app.core.storage import Storage, sha256_bytes
from app.core.validation import DOCX_TYPE, EXTENSIONS, validate_upload
from app.ingestion import rulebook_doc
from app.models.enums import ApprovalStatus
from app.models.rulebook import Rule, Rulebook
from app.schemas.rulebook import RulebookUploadMeta

logger = logging.getLogger(__name__)

RULEBOOK_TYPES = {"application/pdf", DOCX_TYPE}


def create_rulebook(
    db: Session,
    storage: Storage,
    *,
    data: bytes,
    filename: str,
    meta: RulebookUploadMeta,
) -> Rulebook:
    content_type = validate_upload(data, allowed=RULEBOOK_TYPES)
    digest = sha256_bytes(data)
    rulebook_id = uuid.uuid4()
    storage_key = f"rulebooks/{rulebook_id}/source{EXTENSIONS[content_type]}"
    storage.save(storage_key, data)

    rulebook = Rulebook(
        id=rulebook_id,
        title=meta.title,
        jurisdiction=meta.jurisdiction,
        product_category=meta.product_category,
        source_filename=filename[:512],
        content_type=content_type,
        size_bytes=len(data),
        content_hash=digest,
        storage_key=storage_key,
        status=ApprovalStatus.DRAFT.value,
        notes=meta.notes,
    )
    db.add(rulebook)
    db.commit()
    db.refresh(rulebook)
    logger.info("Stored rulebook %s (%s)", rulebook.id, rulebook.title)
    return rulebook


def list_rulebooks(db: Session, *, limit: int = 50, offset: int = 0) -> list[Rulebook]:
    stmt = (
        select(Rulebook)
        .order_by(Rulebook.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt))


def add_rule(db: Session, rulebook: Rulebook, payload: dict) -> Rule:
    if rulebook.status == ApprovalStatus.APPROVED.value:
        raise ValidationError("Cannot add rules to an approved rulebook. Create a new version.")

    canonical = json.dumps(payload, sort_keys=True, default=str).encode()
    rule = Rule(
        rulebook_id=rulebook.id,
        code=payload["code"],
        category=payload["category"],
        requirement=payload["requirement"],
        source_document=payload["source_document"],
        source_page=payload.get("source_page"),
        source_section=payload.get("source_section"),
        jurisdiction=payload["jurisdiction"],
        product_category=payload.get("product_category"),
        effective_date=payload.get("effective_date"),
        severity=payload.get("severity", "medium"),
        validation_method=payload.get("validation_method", "deterministic"),
        approval_status=ApprovalStatus.DRAFT.value,
        params=payload.get("params", {}),
        content_hash=sha256_bytes(canonical),
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


def ingest_rules_from_document(
    db: Session, rulebook: Rulebook, data: bytes
) -> tuple[int, str]:
    """Extract draft rules from the uploaded PDF/DOCX. Never auto-approves."""
    try:
        rules, method = rulebook_doc.ingest(
            data,
            rulebook.content_type,
            jurisdiction=rulebook.jurisdiction,
            product_category=rulebook.product_category,
        )
    except Exception:
        logger.exception("Rule extraction failed for rulebook %s", rulebook.id)
        return 0, "failed"

    rulebook.extraction_method = method
    db.commit()

    created = 0
    for payload in rules:
        try:
            add_rule(db, rulebook, payload)
            created += 1
        except Exception:
            logger.exception("Could not add extracted rule %s", payload.get("code"))
    return created, method


def approve_rulebook(db: Session, rulebook_id: uuid.UUID) -> Rulebook:
    """Approving a rulebook approves its draft rules. Human gate, by design."""
    rulebook = db.get(Rulebook, rulebook_id)
    if rulebook is None:
        raise NotFoundError("Rulebook not found")

    rules = list(db.scalars(select(Rule).where(Rule.rulebook_id == rulebook_id)))
    if not rules:
        raise ValidationError("Cannot approve a rulebook with no rules")

    for rule in rules:
        if rule.approval_status == ApprovalStatus.DRAFT.value:
            rule.approval_status = ApprovalStatus.APPROVED.value

    rulebook.status = ApprovalStatus.APPROVED.value
    db.commit()
    db.refresh(rulebook)
    logger.info("Approved rulebook %s with %d rules", rulebook.id, len(rules))
    return rulebook

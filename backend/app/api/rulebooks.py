import uuid

from fastapi import APIRouter, File, Form, UploadFile
from sqlalchemy import func, select

from app.api.deps import DbSession, StorageDep
from app.core.errors import NotFoundError
from app.models.rulebook import Rule, Rulebook
from app.schemas.rulebook import (
    RulebookDetail,
    RulebookOut,
    RulebookUploadMeta,
    RuleBulkCreate,
    RuleCreate,
    RuleOut,
)
from app.services import rulebook_service

router = APIRouter(prefix="/rulebooks", tags=["rulebooks"])


def _out(rulebook: Rulebook, rule_count: int, method: str | None = None) -> RulebookOut:
    return RulebookOut(
        id=rulebook.id,
        title=rulebook.title,
        jurisdiction=rulebook.jurisdiction,
        product_category=rulebook.product_category,
        source_filename=rulebook.source_filename,
        content_hash=rulebook.content_hash,
        status=rulebook.status,
        version=rulebook.version,
        created_at=rulebook.created_at,
        rule_count=rule_count,
        extraction_method=method or rulebook.extraction_method,
    )


@router.post("/upload", response_model=RulebookOut, status_code=201)
async def upload_rulebook(
    db: DbSession,
    storage: StorageDep,
    file: UploadFile = File(...),
    title: str = Form(...),
    jurisdiction: str = Form(...),
    product_category: str | None = Form(default=None),
    notes: str | None = Form(default=None),
) -> RulebookOut:
    data = await file.read()
    rulebook = rulebook_service.create_rulebook(
        db,
        storage,
        data=data,
        filename=file.filename or "rulebook.pdf",
        meta=RulebookUploadMeta(
            title=title,
            jurisdiction=jurisdiction,
            product_category=product_category,
            notes=notes,
        ),
    )
    count, method = rulebook_service.ingest_rules_from_document(db, rulebook, data)
    return _out(rulebook, count, method)


@router.get("", response_model=list[RulebookOut])
def list_rulebooks(db: DbSession, limit: int = 50, offset: int = 0) -> list[RulebookOut]:
    rulebooks = rulebook_service.list_rulebooks(db, limit=limit, offset=offset)
    counts = dict(
        db.execute(
            select(Rule.rulebook_id, func.count(Rule.id)).group_by(Rule.rulebook_id)
        ).all()
    )
    return [_out(rb, counts.get(rb.id, 0)) for rb in rulebooks]


@router.get("/{rulebook_id}", response_model=RulebookDetail)
def get_rulebook(rulebook_id: uuid.UUID, db: DbSession) -> RulebookDetail:
    rulebook = db.get(Rulebook, rulebook_id)
    if rulebook is None:
        raise NotFoundError("Rulebook not found")
    rules = list(db.scalars(select(Rule).where(Rule.rulebook_id == rulebook_id)))
    return RulebookDetail(
        **_out(rulebook, len(rules)).model_dump(),
        rules=[RuleOut.model_validate(r) for r in rules],
    )


@router.post("/{rulebook_id}/rules", response_model=RuleOut, status_code=201)
def add_rule(rulebook_id: uuid.UUID, payload: RuleCreate, db: DbSession) -> Rule:
    rulebook = db.get(Rulebook, rulebook_id)
    if rulebook is None:
        raise NotFoundError("Rulebook not found")
    return rulebook_service.add_rule(db, rulebook, payload.model_dump())


@router.post("/{rulebook_id}/rules/bulk", response_model=list[RuleOut], status_code=201)
def add_rules_bulk(
    rulebook_id: uuid.UUID, payload: RuleBulkCreate, db: DbSession
) -> list[Rule]:
    rulebook = db.get(Rulebook, rulebook_id)
    if rulebook is None:
        raise NotFoundError("Rulebook not found")
    return [
        rulebook_service.add_rule(db, rulebook, rule.model_dump()) for rule in payload.rules
    ]


@router.post("/{rulebook_id}/approve", response_model=RulebookOut)
def approve_rulebook(rulebook_id: uuid.UUID, db: DbSession) -> RulebookOut:
    rulebook = rulebook_service.approve_rulebook(db, rulebook_id)
    count = db.scalar(select(func.count(Rule.id)).where(Rule.rulebook_id == rulebook.id))
    return _out(rulebook, count or 0)

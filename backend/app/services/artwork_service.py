import logging
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.core.storage import Storage, sha256_bytes
from app.core.validation import EXTENSIONS, validate_upload
from app.models.artwork import Artwork
from app.schemas.artwork import ArtworkUploadMeta
from app.vision import pdf_parser

logger = logging.getLogger(__name__)


def create_artwork(
    db: Session,
    storage: Storage,
    *,
    data: bytes,
    filename: str,
    meta: ArtworkUploadMeta,
) -> Artwork:
    content_type = validate_upload(data)
    digest = sha256_bytes(data)
    artwork_id = uuid.uuid4()
    storage_key = f"artwork/{artwork_id}/original{EXTENSIONS[content_type]}"

    if content_type == "application/pdf":
        try:
            count = pdf_parser.page_count(data)
        except Exception as exc:  # corrupt or encrypted PDF
            raise ValidationError(f"Could not read PDF: {exc}") from exc
    else:
        count = 1

    storage.save(storage_key, data)

    artwork = Artwork(
        id=artwork_id,
        filename=filename[:512],
        content_type=content_type,
        size_bytes=len(data),
        content_hash=digest,
        storage_key=storage_key,
        page_count=count,
        product_id=meta.product_id,
        category=meta.category,
        jurisdiction=meta.jurisdiction,
    )
    db.add(artwork)
    db.commit()
    db.refresh(artwork)
    logger.info("Stored artwork %s (%s, %d bytes)", artwork.id, content_type, len(data))
    return artwork


def list_artworks(db: Session, *, limit: int = 50, offset: int = 0) -> list[Artwork]:
    stmt = (
        select(Artwork)
        .order_by(Artwork.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt))

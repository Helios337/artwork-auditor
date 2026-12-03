import uuid

from fastapi import APIRouter, File, Form, Response, UploadFile
from sqlalchemy import select

from app.api.deps import DbSession, StorageDep
from app.core.config import settings
from app.core.errors import AppError, NotFoundError
from app.models.artwork import Artwork, ArtworkPage
from app.schemas.artwork import ArtworkDetail, ArtworkOut, ArtworkPageOut, ArtworkUploadMeta
from app.services import artwork_service

router = APIRouter(prefix="/artwork", tags=["artwork"])


@router.post("/upload", response_model=ArtworkDetail, status_code=201)
async def upload_artwork(
    db: DbSession,
    storage: StorageDep,
    file: UploadFile = File(...),
    category: str | None = Form(default=None),
    jurisdiction: str | None = Form(default=None),
    product_id: uuid.UUID | None = Form(default=None),
) -> ArtworkDetail:
    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise AppError("File too large", status_code=413, code="file_too_large")

    artwork = artwork_service.create_artwork(
        db,
        storage,
        data=data,
        filename=file.filename or "artwork",
        meta=ArtworkUploadMeta(
            category=category, jurisdiction=jurisdiction, product_id=product_id
        ),
    )
    return _detail(artwork)


@router.get("", response_model=list[ArtworkOut])
def list_artwork(db: DbSession, limit: int = 50, offset: int = 0) -> list[Artwork]:
    return artwork_service.list_artworks(db, limit=limit, offset=offset)


@router.get("/{artwork_id}", response_model=ArtworkDetail)
def get_artwork(artwork_id: uuid.UUID, db: DbSession) -> ArtworkDetail:
    artwork = db.get(Artwork, artwork_id)
    if artwork is None:
        raise NotFoundError("Artwork not found")
    return _detail(artwork)


@router.get("/{artwork_id}/pages/{page_number}/image")
def get_page_image(
    artwork_id: uuid.UUID, page_number: int, db: DbSession, storage: StorageDep
) -> Response:
    page = db.scalar(
        select(ArtworkPage).where(
            ArtworkPage.artwork_id == artwork_id,
            ArtworkPage.page_number == page_number,
        )
    )
    if page is None:
        raise NotFoundError("Artwork page not found")
    return Response(content=storage.read(page.storage_key), media_type="image/png")


def _detail(artwork: Artwork) -> ArtworkDetail:
    return ArtworkDetail(
        **ArtworkOut.model_validate(artwork).model_dump(),
        pages=[
            ArtworkPageOut(
                id=p.id,
                page_number=p.page_number,
                width_px=p.width_px,
                height_px=p.height_px,
                dpi=p.dpi,
                storage_key=p.storage_key,
                has_native_text=bool(p.native_text),
                has_ocr_text=bool(p.ocr_text),
            )
            for p in artwork.pages
        ],
    )

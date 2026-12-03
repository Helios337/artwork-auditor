from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.storage import Storage, get_storage

DbSession = Annotated[Session, Depends(get_db)]


def storage_dep() -> Storage:
    return get_storage()


StorageDep = Annotated[Storage, Depends(storage_dep)]

"""ÖRNEK router. Kopyaladıktan sonra `items` adlarını kendi kaynağınla değiştir."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db

from . import schemas, service

# prefix: çoğul kaynak adı. tags[0]: modül adı (operationId bundan üretilir).
router = APIRouter(prefix="/items", tags=["template"])


@router.get("", response_model=list[schemas.ItemOut])
def list_items(db: Session = Depends(get_db)) -> list[schemas.ItemOut]:
    return [schemas.ItemOut.model_validate(i) for i in service.list_items(db)]


@router.post("", response_model=schemas.ItemOut, status_code=status.HTTP_201_CREATED)
def create_item(payload: schemas.ItemCreate, db: Session = Depends(get_db)) -> schemas.ItemOut:
    # Gerçek modüllerde yetki bağımlılığı ZORUNLU: ör. `user = Depends(get_current_user)`
    return schemas.ItemOut.model_validate(service.create_item(db, payload))

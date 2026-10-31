from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import schemas
from .models import Item


def list_items(db: Session) -> Sequence[Item]:
    return db.scalars(select(Item).order_by(Item.id)).all()


def create_item(db: Session, payload: schemas.ItemCreate) -> Item:
    item = Item(name=payload.name)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item

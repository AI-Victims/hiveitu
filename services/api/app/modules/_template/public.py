"""Bu modülün diğer modüllere açık arayüzü.

Diğer modüller YALNIZCA bu dosyayı import edebilir:
    from app.modules.<modül>.public import ...
`tests/test_architecture.py` bu kuralı CI'da zorunlu kılar.

Buraya eklenen her şey bir sözleşmedir: imzayı değiştirmek, kullanan modülleri bozar.
"""

from .models import Item
from .service import list_items

__all__ = ["Item", "list_items"]

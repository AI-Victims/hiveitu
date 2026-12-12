"""`petitions` modülünün diğer modüllere açık arayüzü (T-04.1).

Diğer modüller YALNIZCA bu dosyayı import edebilir (`tests/test_architecture.py`).
- #34 (admin, FR-46): `describe_signature_threshold` eşiği kaynağıyla döner,
  `set_signature_threshold` kaydeder. Eşik yükselmediyse çağıran ardından
  `open_communities_reaching_threshold`'u çağırır. Yöneticinin değeri yoksa
  `PETITION_SIGNATURE_THRESHOLD` ayarı geçerlidir (#153).
"""

from .service import (
    SignatureThreshold,
    ThresholdSource,
    describe_signature_threshold,
    get_signature_threshold,
    open_communities_reaching_threshold,
    set_signature_threshold,
)

__all__ = [
    "SignatureThreshold",
    "ThresholdSource",
    "describe_signature_threshold",
    "get_signature_threshold",
    "open_communities_reaching_threshold",
    "set_signature_threshold",
]

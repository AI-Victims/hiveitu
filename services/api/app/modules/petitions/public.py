"""`petitions` modülünün diğer modüllere açık arayüzü (T-04.1).

Diğer modüller YALNIZCA bu dosyayı import edebilir (`tests/test_architecture.py`).
- #34 (admin): `get_signature_threshold` şimdilik `PETITION_SIGNATURE_THRESHOLD` ayarını okur
  (#153); #34 bunu yönetici ayarına bağlar ve eşik düşünce `open_communities_reaching_threshold`
  çağırır (FR-46).
"""

from .service import get_signature_threshold, open_communities_reaching_threshold

__all__ = ["get_signature_threshold", "open_communities_reaching_threshold"]

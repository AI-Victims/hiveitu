"""`communities` modülünün diğer modüllere açık arayüzü (T-03.1).

Diğer modüller YALNIZCA bu dosyayı import edebilir (`tests/test_architecture.py`).
- #21 slaytlar (FR-22): `is_member`, `can_moderate`.
- #17 dilekçeler (FR-17): `ensure_community_for_course`; imzacılar topluluğa üye olur.
- #31 profil (FR-38): `list_user_communities`.
"""

from .service import (
    CommunityRef,
    can_moderate,
    ensure_community_for_course,
    is_member,
    list_user_communities,
)

__all__ = [
    "CommunityRef",
    "can_moderate",
    "ensure_community_for_course",
    "is_member",
    "list_user_communities",
]

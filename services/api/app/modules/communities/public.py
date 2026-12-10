"""`communities` modülünün diğer modüllere açık arayüzü (T-03.1).

Diğer modüller YALNIZCA bu dosyayı import edebilir (`tests/test_architecture.py`).
- #21 slaytlar (FR-22): `is_member`, `can_moderate`.
- #17 dilekçeler (FR-17): `ensure_community_for_course`; imzacılar topluluğa üye olur.
- #31 profil (FR-38): `list_user_communities`.
- #34 moderasyon (FR-42): `remove_thread`, `remove_comment`.
- #19 çalışma grupları (FR-18): `get_community_ref`, `is_community_member`.
"""

from .service import (
    CommunityRef,
    can_moderate,
    ensure_community_for_course,
    get_community_ref,
    is_community_member,
    is_member,
    list_user_communities,
    remove_comment,
    remove_thread,
)

__all__ = [
    "CommunityRef",
    "can_moderate",
    "ensure_community_for_course",
    "get_community_ref",
    "is_community_member",
    "is_member",
    "list_user_communities",
    "remove_comment",
    "remove_thread",
]

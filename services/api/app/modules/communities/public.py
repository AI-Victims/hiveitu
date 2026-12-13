"""`communities` modülünün diğer modüllere açık arayüzü (T-03.1).

Diğer modüller YALNIZCA bu dosyayı import edebilir (`tests/test_architecture.py`).
- #21 slaytlar (FR-22): `is_member`, `can_moderate`.
- #17 dilekçeler (FR-17): `ensure_community_for_course`; imzacılar topluluğa üye olur.
- #31 profil (FR-38): `list_user_communities`.
- #34 moderasyon (FR-40, FR-42): `get_reportable_threads`, `get_reportable_comments`,
  `moderated_community_ids`, `is_community_member`, `ensure_community_for_course`,
  `remove_thread`, `remove_comment`.
- #19 çalışma grupları (FR-18): `get_community_ref`, `is_community_member`.
"""

from .service import (
    CommunityRef,
    ReportableContent,
    can_moderate,
    ensure_community_for_course,
    get_community_ref,
    get_reportable_comments,
    get_reportable_threads,
    is_community_member,
    is_member,
    list_user_communities,
    moderated_community_ids,
    remove_comment,
    remove_thread,
)

__all__ = [
    "CommunityRef",
    "ReportableContent",
    "can_moderate",
    "ensure_community_for_course",
    "get_community_ref",
    "get_reportable_comments",
    "get_reportable_threads",
    "is_community_member",
    "is_member",
    "list_user_communities",
    "moderated_community_ids",
    "remove_comment",
    "remove_thread",
]

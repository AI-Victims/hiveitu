"""AI kullanım kaydı (#124, NFR-12).

Her LLM çağrısı için bir satır: hangi modülün hangi işlemi, hangi sağlayıcı ve model, kaç token,
kimin için (#364). Prompt ve cevap saklanmaz. Satırlar yalnızca `public.record_usage` ile oluşur.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

NAME_MAX = 32
MODEL_MAX = 64


class AIUsageRecord(Base):
    __tablename__ = "ai_usage_records"
    __table_args__ = (
        Index(None, "created_at"),  # aylık toplam
        Index(None, "user_id", "created_at"),  # kullanıcının günlük toplamı (#364)
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    module: Mapped[str] = mapped_column(String(NAME_MAX))
    operation: Mapped[str] = mapped_column(String(NAME_MAX))
    provider: Mapped[str] = mapped_column(String(NAME_MAX))
    model: Mapped[str] = mapped_column(String(MODEL_MAX))
    input_tokens: Mapped[int] = mapped_column(Integer)
    output_tokens: Mapped[int] = mapped_column(Integer)
    # Çağrının konusu, ör. ("document", 42). İsteğe bağlı; yabancı anahtar değil, konu silinse de
    # kayıt kalır.
    subject_type: Mapped[str | None] = mapped_column(String(NAME_MAX))
    subject_id: Mapped[int | None] = mapped_column(Integer)
    # Kimin için (#364): slayt sorusunu soran, taslağı isteyen ya da kontrol edilen içeriğin sahibi.
    # Boş: #364'ten önceki kayıtlar ve sahibi olmayan içerik (asistan cevabı). Kullanıcı silinirse
    # kayıt kalır (`SET NULL`): aylık bütçe toplamı düşmemeli.
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

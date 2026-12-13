"""AI kullanım kaydı (#124, NFR-12).

Her LLM çağrısı için bir satır: hangi modülün hangi işlemi, hangi sağlayıcı ve model, kaç token.
Prompt, cevap ve kullanıcı saklanmaz. Satırlar yalnızca `public.record_usage` ile oluşur.
"""

from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

NAME_MAX = 32
MODEL_MAX = 64


class AIUsageRecord(Base):
    __tablename__ = "ai_usage_records"
    __table_args__ = (Index(None, "created_at"),)  # aylık toplam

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

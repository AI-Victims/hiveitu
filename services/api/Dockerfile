# HiveITU API imajı. Yerelde ve Railway'de aynı imaj (ADR-0012 §2, R-03).
#
#   Hafif (AI yok):   docker build -t hiveitu-api .
#   Prod (AI ile):    docker build --build-arg EXTRAS="[ai]" -t hiveitu-api .
#
# Railway'de `EXTRAS=[ai]` servis değişkeni olarak girilir; Railway servis değişkenlerini
# Dockerfile'daki ARG'lara build argümanı olarak verir (#43, docs/deploy/).
# `GIT_SHA`: deploy edilen commit; `deploy.yml` her deploy'dan önce servis değişkeni olarak yazar,
# imaja `BUILD_GIT_SHA` adıyla gömülür ve `/api/v1/health` `commit` alanında döner (#88).
# Ayrı ad: Railway servis değişkenlerini çalışma anında da verir; `GIT_SHA` adıyla gömülseydi
# servisteki (başka bir deploy'a ait olabilecek) değer imajdakini ezerdi. Yerelde verilmezse `null`.

# ---------- 1. aşama: bağımlılıklar ve embedding modeli ----------
FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HF_HOME=/opt/hf

# Yalnızca "" (AI yok) veya "[ai]". `dev` gibi başka extra'lar imaja girmez.
ARG EXTRAS=""
# Build sırasında indirilecek model; `app/core/config.py`'deki varsayılanla aynı olmalı.
ARG EMBEDDING_MODEL="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

RUN case "$EXTRAS" in \
      ""|"[ai]") ;; \
      *) echo "EXTRAS yalnızca boş veya [ai] olabilir (verilen: $EXTRAS)" >&2; exit 1 ;; \
    esac

RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH

# torch'un CPU sürümü: PyPI'deki varsayılan sürüm CUDA paketlerini (nvidia-*) getirir ve imajı
# birkaç GB büyütür. Önce CPU index'inden kurulur; sentence-transformers bunu yeterli bulur.
RUN if [ "$EXTRAS" = "[ai]" ]; then \
      pip install --index-url https://download.pytorch.org/whl/cpu torch; \
    fi

WORKDIR /build
COPY pyproject.toml ./
COPY app ./app
# Venv'e yalnızca bağımlılıklar kalır; paketin kendisi kaldırılır. Uygulama /app'teki kopyadan
# çalışır: docker-compose `./app`'i /app/app'e bağlar (--reload), alembic `prepend_sys_path = .`
# ve scripts/ `sys.path` ile kodu klasörden okur. Paket venv'de kalsaydı aynı kodun iki kopyası olurdu.
RUN pip install ".${EXTRAS}" \
    && pip uninstall -y hiveitu-api \
    && if pip list 2>/dev/null | grep -qi '^nvidia-'; then \
         echo "CUDA paketleri kuruldu; torch CPU sürümü değil" >&2; exit 1; \
       fi

# Embedding modeli ilk istekte değil, build sırasında indirilir (HF_HOME imaja kopyalanır).
RUN mkdir -p "$HF_HOME" \
    && if [ "$EXTRAS" = "[ai]" ]; then \
         python -c "import sys; from sentence_transformers import SentenceTransformer; SentenceTransformer(sys.argv[1])" "$EMBEDDING_MODEL"; \
       fi

# ---------- 2. aşama: çalışma imajı ----------
FROM python:3.12-slim

# HF_HUB_OFFLINE=1: model çalışırken asla indirilmez; yalnızca build'de indirilen kullanılır.
# EMBEDDING_MODEL çalışırken farklı bir modele çevrilirse yükleme hata verir (imaj yeniden build edilmeli).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/venv/bin:$PATH \
    HF_HOME=/opt/hf \
    HF_HUB_OFFLINE=1 \
    CHROMA_PATH=/data/chroma

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app \
    && mkdir -p /data/chroma \
    && chown app:app /data/chroma

# Container root olarak başlar, yalnızca Chroma klasörünü `app`'e verir ve komutu `app`
# kullanıcısına geçerek çalıştırır. Railway volume'u `root:root 755` olarak bağlıyor; imajdaki
# `chown` volume'un altında kalır ve `app` yazamaz (#43). `setpriv` util-linux'tan, imajda var.
# Komut zaten root olmayan bir kullanıcıyla başlatılırsa (`docker run --user`) dokunmadan çalıştırır.
# Root'tan `app`'e geçerken betik kendini yeniden çalıştırır ("$0"), böylece migration da `app` olur.
# `MIGRATE_ON_START=true` ise komuttan önce `alembic upgrade head` çalışır. Veritabanı henüz hazır
# değilse (ör. restart sonrası) 5 sn arayla en çok 5 kez denenir; hepsi başarısız olursa container
# açılmaz (#114). Railway'de pre-deploy ayarı yalnızca panelde durduğu için yedektir (#103).
# Tek API instance'ı olduğu için eşzamanlı migration yok (ADR-0012 §2.4). Yerelde ve CI'da kapalı.
# Testi: tests/test_entrypoint.py (bu satırları okur; içlerinde tek tırnak kullanma).
RUN printf '%s\n' \
      '#!/bin/sh' \
      'set -e' \
      'if [ "$(id -u)" = "0" ]; then' \
      '  mkdir -p "$CHROMA_PATH"' \
      '  find "$CHROMA_PATH" ! -user app -exec chown app:app {} +' \
      '  exec setpriv --reuid=app --regid=app --init-groups "$0" "$@"' \
      'fi' \
      'if [ "${MIGRATE_ON_START:-false}" = "true" ]; then' \
      '  attempt=1' \
      '  until alembic upgrade head; do' \
      '    if [ "$attempt" -ge 5 ]; then exit 1; fi' \
      '    echo "hiveitu-entrypoint: alembic upgrade head failed (attempt $attempt/5), retrying in 5 s" >&2' \
      '    attempt=$((attempt + 1))' \
      '    sleep 5' \
      '  done' \
      'fi' \
      'exec "$@"' \
      > /usr/local/bin/hiveitu-entrypoint \
    && chmod 0755 /usr/local/bin/hiveitu-entrypoint

COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /opt/hf /opt/hf

WORKDIR /app
COPY app ./app
COPY alembic.ini ./
COPY alembic ./alembic
COPY scripts ./scripts

EXPOSE 8000
# Build bilgisi en sonda: SHA her commit'te değiştiği için önceki katmanların önbelleğini bozmaz.
ARG GIT_SHA=""
ENV BUILD_GIT_SHA=$GIT_SHA

ENTRYPOINT ["/usr/local/bin/hiveitu-entrypoint"]
# Railway `PORT`'u kendisi verir (8080); yerelde 8000.
CMD ["sh", "-c", "exec uvicorn app.main:app --no-server-header --host 0.0.0.0 --port ${PORT:-8000}"]

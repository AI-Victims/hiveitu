FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# AI bağımlılıkları için: docker build --build-arg EXTRAS="[ai]" .
ARG EXTRAS=""

COPY pyproject.toml ./
COPY app ./app
RUN pip install ".${EXTRAS}"

COPY alembic.ini ./
COPY alembic ./alembic
COPY scripts ./scripts

EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

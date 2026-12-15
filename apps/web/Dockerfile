# Web uygulamasının (apps/web) prod imajı (#243, ADR-0012 §2.5).
#
# Build bağlamı REPO KÖKÜDÜR: web, workspace paketlerine (@hiveitu/shared, @hiveitu/tokens) bağlı.
#   docker build -f apps/web/Dockerfile --build-arg VITE_API_URL=https://<api> .
# Railway: servis değişkeni RAILWAY_DOCKERFILE_PATH=apps/web/Dockerfile; servis değişkenleri
# aşağıdaki ARG'lara build argümanı olarak verilir (docs/deploy/railway.md §3.4).

# --- 1. Build: Vite ile statik dosyalar -------------------------------------------------
FROM node:22-alpine AS build
WORKDIR /repo

# pnpm sürümü kökteki `packageManager` alanından gelir (corepack).
RUN corepack enable

# Önce yalnızca manifest'ler: kaynak değişince bağımlılık katmanı önbellekten gelir.
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/web/package.json apps/web/
COPY packages/shared/package.json packages/shared/
COPY packages/tokens/package.json packages/tokens/
RUN pnpm install --frozen-lockfile --filter "@hiveitu/web..."

COPY apps/web apps/web
COPY packages/shared packages/shared
COPY packages/tokens packages/tokens

# API'nin public adresi; Vite build sırasında koda gömülür. Boşsa build durur: aksi hâlde hata
# ancak tarayıcıda, sayfa açılırken görünür (app/api.ts).
ARG VITE_API_URL
# Deploy edilen commit; /version.json'da döner (deploy sonrası kontrol için).
ARG GIT_SHA
RUN test -n "$VITE_API_URL" \
      || { echo "VITE_API_URL build argümanı gerekli (API'nin https adresi)." >&2; exit 1; } \
    && VITE_API_URL="$VITE_API_URL" pnpm --filter @hiveitu/web build \
    && printf '{"commit": %s}\n' "$(if [ -n "$GIT_SHA" ]; then printf '"%s"' "$GIT_SHA"; else printf null; fi)" \
      > apps/web/dist/version.json

# --- 2. Servis: Caddy ile statik dosyalar ----------------------------------------------
FROM caddy:2-alpine
COPY apps/web/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /repo/apps/web/dist /srv
# Railway PORT'u kendisi verir; yerelde verilmezse 8080.
ENV PORT=8080
EXPOSE 8080
# Root olmadan (nobody): yalnızca /srv'yi okur, 1024 üstü bir portu dinler; admin API kapalı.
USER 65534:65534

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute

from app import __version__
from app.core.config import get_settings
from app.core.discovery import discover_routers
from app.core.errors import InternalErrorMiddleware, register_error_handlers
from app.core.logging import configure_logging
from app.core.security_headers import SecurityHeadersMiddleware
from app.jobs import lifespan

API_PREFIX = "/api/v1"


def _operation_id(route: APIRoute) -> str:
    """Kararlı operationId: `<tag>_<fonksiyon_adı>` (ör. `courses_list_courses`).

    Paylaşılan TS istemcisi bu isimlerden üretilir; fonksiyon adını değiştirmek
    istemci tarafında kırıcı (breaking) değişikliktir.
    """
    tag = route.tags[0] if route.tags else "default"
    return f"{tag}_{route.name}".replace("-", "_").lower()


def create_app() -> FastAPI:
    # uvicorn yalnızca kendi logger'larını kurar; app.* INFO satırları için (#252).
    configure_logging()
    settings = get_settings()
    is_prod = settings.env == "prod"
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        generate_unique_id_function=_operation_id,
        lifespan=lifespan,
        # Prod'da arayüz ve şema URL'leri kapalı (#399). `app.openapi()` (contract:generate)
        # URL'den bağımsız çalışır, sözleşme üretimi etkilenmez.
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
    )
    # Sıra önemli: önce eklenen middleware içte kalır. 500 zarfı CORS başlıklarını alsın diye
    # InternalErrorMiddleware, CORSMiddleware'in İÇİNDE olmalı (bkz. errors.py).
    app.add_middleware(InternalErrorMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # En son eklenen en dışta olur: CORS ve 500 zarfı dahil her yanıt başlıkları alır.
    app.add_middleware(SecurityHeadersMiddleware, hsts=is_prod)
    register_error_handlers(app)

    api = APIRouter(prefix=API_PREFIX)
    for router in discover_routers():
        api.include_router(router)
    app.include_router(api)
    return app


app = create_app()

"""Uygulama logger'larının yapılandırması (#252).

uvicorn yalnızca kendi logger'larını (`uvicorn`, `uvicorn.error`, `uvicorn.access`) kurar.
Burada bir şey yapılmazsa `app.*` logger'ları kökün WARNING seviyesini devralır ve `qcache hit`,
`LLM çağrısı: … input_tokens=…` gibi INFO satırları hiç yazılmaz.

Yalnızca `app` logger'ı yapılandırılır. Kök logger'a ve üçüncü taraf kütüphanelere (httpx,
anthropic, sqlalchemy, uvicorn) dokunulmaz; onların INFO gürültüsü açılmaz.
"""

import logging
import sys
from typing import TextIO

APP_LOGGER = "app"
_HANDLER_NAME = "hiveitu-app"
_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


class _StdoutHandler(logging.StreamHandler):
    """Her kayıtta o anki `sys.stdout`'a yazar.

    Akış oluşturulurken sabitlenirse, stdout'u değiştiren araçlar (pytest'in yakalaması gibi)
    kapattıktan sonra kapalı akışa yazmaya çalışır. Standart kütüphanenin `logging.lastResort`
    handler'ı stderr için aynı yolu izler.
    """

    @property
    def stream(self) -> TextIO:
        return sys.stdout

    @stream.setter
    def stream(self, _value: TextIO) -> None:
        pass


def configure_logging(stream: TextIO | None = None) -> None:
    """`app` logger'ını INFO'ya alır ve stdout'a yazan tek bir handler ekler.

    Tekrar çağrılması güvenlidir: handler zaten varsa ikincisi eklenmez (testler `create_app()`'i
    birçok kez çağırır). Seviye daha önce elle verilmişse ezilmez. `propagate` açık kalır; pytest'in
    `caplog`'u kayıtları kök logger'dan okur. `stream` yalnızca testler içindir.
    """
    logger = logging.getLogger(APP_LOGGER)
    if logger.level == logging.NOTSET:
        logger.setLevel(logging.INFO)
    if any(h.name == _HANDLER_NAME for h in logger.handlers):
        return
    handler: logging.Handler = _StdoutHandler() if stream is None else logging.StreamHandler(stream)
    handler.name = _HANDLER_NAME
    handler.setFormatter(logging.Formatter(_FORMAT))
    logger.addHandler(handler)

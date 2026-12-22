"""Her yanıta güvenlik başlıkları ekleyen küçük ASGI middleware (#399).

API yanıtları JSON ya da indirilen dosyadır (ör. dilekçe PDF'i); API yanıtları çerçevelenmez
(iframe/WebView), bu yüzden `X-Frame-Options: DENY` web/mobil gömme modunu etkilemez (gömülen
şey web uygulamasıdır).
HSTS yalnızca prod'da eklenir: yerelde http üzerinden çalışılır.
"""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_BASE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}
_HSTS = "max-age=31536000; includeSubDomains"


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp, *, hsts: bool = False) -> None:
        self.app = app
        self.headers = dict(_BASE_HEADERS)
        if hsts:
            self.headers["Strict-Transport-Security"] = _HSTS

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in self.headers.items():
                    headers[name] = value
            await send(message)

        await self.app(scope, receive, send_with_headers)

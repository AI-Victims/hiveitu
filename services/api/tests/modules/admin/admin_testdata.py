"""T-12.1 (#34) admin testlerinin ortak yardımcıları (`conftest` import edilemediği için burada)."""

from dataclasses import dataclass

from httpx import Response

API = "/api/v1"
ADMIN_API = f"{API}/admin"
TERM_CODE = "2026-2027-bahar"
TERM_NAME = "2026–2027 Bahar"
HEADER = "course_code,course_name,crn,instructor"
ROWS = (
    "BLG 101E,Bilgisayar Mühendisliğine Giriş,21345,Ayşe Yılmaz",
    "MAT 103E,Matematik I,22001,Zeynep Kaya",
)


@dataclass(frozen=True)
class Person:
    """Gerçek oturumu olan kullanıcı."""

    id: int
    email: str
    headers: dict[str, str]
    refresh_token: str


def make_csv(*rows: str, header: str = HEADER) -> bytes:
    return ("\r\n".join([header, *rows]) + "\r\n").encode()


def error(response: Response) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]

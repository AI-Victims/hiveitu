from pydantic import BaseModel


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    roles: list[str]
    email_verified: bool

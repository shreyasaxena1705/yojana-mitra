from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


def _password_strength(v: str) -> str:
    if len(v) < 8 or not any(c.isdigit() for c in v) or not any(c.isalpha() for c in v):
        raise ValueError("Password must be at least 8 characters and include a letter and a number.")
    return v


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(max_length=128)
    confirm_password: str
    preferred_language: str = Field(default="en", pattern="^(en|hi)$")

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Please enter your name.")
        return v

    @field_validator("password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        return _password_strength(v)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(max_length=128)

    @field_validator("new_password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        return _password_strength(v)


class UpdateAccountIn(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    preferred_language: str | None = Field(default=None, pattern="^(en|hi)$")


class RoleUpdateIn(BaseModel):
    role: str = Field(pattern="^(CITIZEN|CONTENT_MANAGER|ADMIN)$")


def user_out(user) -> dict:
    return {"id": str(user.id), "email": user.email, "display_name": user.display_name, "role": user.role,
            "preferred_language": getattr(user, "preferred_language", "en") or "en",
            "is_active": user.is_active, "created_at": user.created_at.isoformat(),
            "deletion_requested_at": user.deletion_requested_at.isoformat() if user.deletion_requested_at else None}

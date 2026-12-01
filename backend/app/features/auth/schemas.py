from datetime import datetime
from enum import Enum

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.core.exceptions import AppException


class RegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=20)
    password: str = Field(..., min_length=6, max_length=64)
    confirm_password: str = Field(..., min_length=6, max_length=64)
    verify_code: str = Field(..., min_length=6, max_length=6)

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        if len(v) < 3 or len(v) > 20:
            raise AppException("用户名长度应为3-20个字符", "INVALID_USERNAME", 400)
        return v

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 6 or len(v) > 64:
            raise AppException("密码长度应为6-64个字符", "INVALID_PASSWORD", 400)
        return v

    # 跨字段验证使用model_validator
    @model_validator(mode="after")
    def validate_confirm_password(self) -> "RegisterRequest":
        if self.password != self.confirm_password:
            raise AppException("两次输入的密码不一致", "PASSWORD_MISMATCH", 400)
        return self

    model_config = {"validate_assignment": True}


class RegisterResponse(BaseModel):
    message: str
    code: str = "SUCCESS"


class EmailLoginRequest(BaseModel):
    email: EmailStr
    verify_code: str = Field(..., min_length=6, max_length=6)


class TokenResponse(BaseModel):
    id: str
    token: str
    created_at: datetime


class UserResponse(BaseModel):
    email: EmailStr
    username: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class LoginResponse(BaseModel):
    token: TokenResponse
    user: UserResponse
    message: str
    code: str = "SUCCESS"


class UsernameLoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=20)
    password: str = Field(..., min_length=6, max_length=64)


class Purpose(str, Enum):
    REGISTER = "register"
    LOGIN = "login"
    PASSWORD_RESET = "password_reset"


class SendVerifyCodeRequest(BaseModel):
    email: EmailStr
    username: str
    purpose: Purpose


class SendVerifyCodeResponse(BaseModel):
    message: str
    code: str = "SUCCESS"


class PasswordResetVerifyRequest(BaseModel):
    email: EmailStr
    verify_code: str = Field(pattern=r"^[0-9]{6}$")


class PasswordResetVerification(BaseModel):
    reset_token: str


class PasswordResetRequest(BaseModel):
    email: EmailStr
    reset_token: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=16)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, password: str) -> str:
        digits = "0123456789"
        categories = (
            any(char.isalpha() for char in password),
            any(char in digits for char in password),
            any(not char.isalpha() and char not in digits for char in password),
        )
        if sum(categories) < 2:
            raise AppException(
                "密码至少包含字母、数字、特殊字符中的两种", "INVALID_PASSWORD", 400
            )
        return password


class ValidUserResponse(BaseModel):
    user: UserResponse | None
    message: str
    code: str


class LogoutResponse(BaseModel):
    message: str
    code: str = "SUCCESS"

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbDep, SettingsDep
from app.core.errors import PermissionDenied
from app.core.security import create_access_token
from app.models import Role
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_response(user, settings) -> TokenResponse:  # type: ignore[no-untyped-def]
    return TokenResponse(
        access_token=create_access_token(user.id, user.role.value, settings),
        user=UserOut.model_validate(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(body: RegisterRequest, db: DbDep, settings: SettingsDep) -> TokenResponse:
    """Create an employee account. Admins are created with ADMIN_EMAIL / ADMIN_PASSWORD."""
    if not settings.allow_registration:
        raise PermissionDenied("Registration is disabled.")
    user = auth_service.create_user(
        db, email=body.email, name=body.name, password=body.password, role=Role.EMPLOYEE
    )
    return _token_response(user, settings)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: DbDep, settings: SettingsDep) -> TokenResponse:
    user = auth_service.authenticate(db, body.email, body.password)
    return _token_response(user, settings)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)

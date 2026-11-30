"""Authentication boundary with isolated demo personas."""

from dataclasses import dataclass
from typing import Annotated, Literal
from uuid import UUID, uuid5

import jwt
from fastapi import Depends, Header
from jwt import PyJWKClient

from app.core.config import Settings, get_settings
from app.core.errors import ApiError

Role = Literal["parent", "tutor", "admin"]
DEMO_NAMESPACE = UUID("e7c109f1-0607-4b55-8d6c-94e279e26957")


@dataclass(frozen=True)
class Principal:
    """Authenticated application identity; role comes from server-owned data."""

    user_id: UUID
    auth_subject: str
    role: Role
    display_name: str


def _demo_principal(persona: str, settings: Settings) -> Principal:
    if not settings.demo_auth_enabled or settings.app_env not in {"demo", "test"}:
        raise ApiError(401, "invalid_authentication", "Demo authentication is unavailable")
    personas: dict[str, tuple[Role, str]] = {
        "parent": ("parent", "Mei's family"),
        "tutor": ("tutor", "Aisha Rahman"),
        "tutor-jun": ("tutor", "Jun Liang"),
        "tutor-nadia": ("tutor", "Nadia Pillai"),
        "admin": ("admin", "Demo administrator"),
        "parent-b": ("parent", "Daniel's family"),
    }
    match = personas.get(persona)
    if match is None:
        raise ApiError(401, "invalid_authentication", "Unknown demo persona")
    role, name = match
    return Principal(uuid5(DEMO_NAMESPACE, persona), f"demo:{persona}", role, name)


def _jwt_principal(token: str, settings: Settings) -> Principal:
    if not settings.supabase_jwks_url:
        raise ApiError(503, "authentication_unavailable", "Authentication is not configured")
    try:
        signing_key = PyJWKClient(settings.supabase_jwks_url).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            audience=settings.supabase_jwt_audience,
            issuer=settings.supabase_jwt_issuer,
            options={"require": ["exp", "sub", "aud", "iss"]},
        )
        subject = str(claims["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise ApiError(401, "invalid_authentication", "Access token is invalid or expired") from exc
    # Production persistence resolves this subject to a server-owned role.
    # Until that account is configured, the boundary denies access.
    raise ApiError(403, "account_not_provisioned", f"Account {subject[:8]} is not provisioned")


def require_principal(
    authorization: Annotated[str | None, Header()] = None,
    x_demo_user: Annotated[str | None, Header()] = None,
    settings: Settings = Depends(get_settings),
) -> Principal:
    """Authenticate either a production bearer token or isolated demo persona."""
    if authorization and authorization.startswith("Bearer "):
        return _jwt_principal(authorization.removeprefix("Bearer ").strip(), settings)
    if x_demo_user:
        return _demo_principal(x_demo_user, settings)
    raise ApiError(401, "authentication_required", "Sign in to continue")


def require_role(*roles: Role):
    """Create a dependency that authorises one of the supplied server-owned roles."""

    def dependency(principal: Principal = Depends(require_principal)) -> Principal:
        if principal.role not in roles:
            raise ApiError(403, "forbidden", "Your account cannot perform this action")
        return principal

    return dependency

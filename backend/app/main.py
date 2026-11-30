"""FastAPI composition root."""

from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auth import Principal, require_principal, require_role
from app.core.config import get_settings
from app.core.errors import ApiError, error_payload
from app.db.session import get_session
from app.modules.assessments.router import router as assessments_router
from app.modules.billing.router import router as billing_router
from app.modules.matching.router import router as matching_router
from app.modules.resources.router import router as resources_router

settings = get_settings()
app = FastAPI(title="TutorMatch AI", version="0.1.0", openapi_url="/api/v1/openapi.json")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Demo-User", "X-Request-ID"],
)
app.include_router(resources_router)
app.include_router(matching_router)
app.include_router(billing_router)
app.include_router(assessments_router)


class HealthResponse(BaseModel):
    """Public service health projection."""

    status: str
    service: str = "tutormatch-api"


class MeResponse(BaseModel):
    """Safe authenticated account projection."""

    id: UUID
    role: str
    display_name: str


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Attach a request identifier and baseline browser security headers."""
    candidate = request.headers.get(settings.request_id_header)
    try:
        request_id = UUID(candidate) if candidate else uuid4()
    except ValueError:
        request_id = uuid4()
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers[settings.request_id_header] = str(request_id)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.exception_handler(ApiError)
async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
    """Translate expected application failures into the stable envelope."""
    request_id = getattr(request.state, "request_id", uuid4())
    return JSONResponse(status_code=exc.status_code, content=error_payload(exc, request_id))


@app.get("/api/v1/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report process liveness without touching dependencies."""
    return HealthResponse(status="ok")


@app.get("/api/v1/ready", response_model=HealthResponse)
def ready(session: Session = Depends(get_session)) -> HealthResponse:
    """Report readiness after checking database connectivity."""
    session.execute(text("SELECT 1"))
    return HealthResponse(status="ready")


@app.get("/api/v1/me", response_model=MeResponse)
def me(principal: Principal = Depends(require_principal)) -> MeResponse:
    """Return a safe projection of the current account."""
    return MeResponse(
        id=principal.user_id,
        role=principal.role,
        display_name=principal.display_name,
    )


@app.get("/api/v1/admin/ping")
def admin_ping(principal: Principal = Depends(require_role("admin"))) -> dict[str, str]:
    """Verify that server-side role checks deny non-administrators."""
    return {"status": "ok", "admin": principal.display_name}

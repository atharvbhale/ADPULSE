import hmac

from fastapi import FastAPI, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.api.routes.ads import router as ads_router
from app.api.routes.auth import router as auth_router
from app.api.routes.creative import router as creative_router
from app.api.routes.imports import router as imports_router
from app.api.routes.workspaces import router as workspaces_router
from app.api.routes.workflow import router as workflow_router
from app.core.config import settings, PROJECT_ROOT
from app.core.database import get_db
from app.models.ad import Ad, AdObservation  # noqa: F401
from app.models.analysis import AdMediaAsset, CreativeAnalysis  # noqa: F401
from app.models.analysis_job import AnalysisJob
from app.models.identity import Membership, Organization, User, UserSession  # noqa: F401
from app.models.workspace import Workspace  # noqa: F401
from app.models.workflow import (  # noqa: F401
    ProductFact, EvidenceReview, Opportunity, Experiment, ExperimentVariant, ExperimentResult, Learning,
)

app = FastAPI(
    title=settings.app_name,
    version="1.6.0",
    description="Evidence-first creative intelligence API.",
)

@app.middleware("http")
async def require_trusted_pages_proxy(request: Request, call_next):
    """In production, accept application traffic only through the Pages proxy.

    Health and readiness remain directly reachable for container/platform
    probes. The shared secret is never returned to the browser; Pages adds it
    to the upstream request at the edge.
    """
    if settings.environment.strip().casefold() == "production" and request.url.path not in {"/health", "/ready"} and request.method != "OPTIONS":
        supplied = request.headers.get("X-ADPULSE-Proxy-Secret", "")
        expected = settings.proxy_shared_secret or ""
        if not supplied or not hmac.compare_digest(supplied, expected):
            return JSONResponse(
                status_code=403,
                content={"detail": "This API accepts application traffic only through its trusted frontend proxy."},
            )
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.allowed_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
    expose_headers=["X-CSRF-Token"],
)

app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(ads_router, prefix=settings.api_prefix)
app.include_router(creative_router, prefix=settings.api_prefix)
app.include_router(imports_router, prefix=settings.api_prefix)
app.include_router(workspaces_router, prefix=settings.api_prefix)
app.include_router(workflow_router, prefix=settings.api_prefix)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": "adpulse-api", "version": "1.6.0"}


def migration_state_is_current(database_revisions, migration_heads) -> bool:
    """A database is current only when its stamped revisions equal Alembic's heads."""
    return bool(migration_heads) and set(database_revisions) == set(migration_heads)


@app.get("/ready", tags=["system"])
def readiness(db: Session = Depends(get_db)):
    """Read-only readiness probe against the repository's actual Alembic heads."""
    from fastapi import HTTPException

    try:
        config = Config(str(PROJECT_ROOT / "alembic.ini"))
        script = ScriptDirectory.from_config(config)
        expected_heads = set(script.get_heads())
        db.execute(select(1))
        database_revisions = set(
            db.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
        )
        if not migration_state_is_current(database_revisions, expected_heads):
            raise HTTPException(status_code=503, detail="Database migrations are not at the current Alembic head")
    except HTTPException:
        raise
    except Exception as exc:
        # Do not expose connection strings or provider exception contents.
        raise HTTPException(status_code=503, detail="Database is not ready") from exc
    return {"status": "ready", "service": "adpulse-api", "migration_heads": sorted(expected_heads)}

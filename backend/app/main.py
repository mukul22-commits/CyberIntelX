import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler

from backend.app.api.v1 import api_router
from backend.app.api.v1.admin_users import router as admin_users_router
from backend.app.api.v1.alerts import router as alerts_router
from backend.app.api.v1.analytics import router as analytics_router
from backend.app.api.v1.audit import router as audit_router
from backend.app.api.v1.auth import router as auth_router
from backend.app.api.v1.cases import router as cases_router
from backend.app.api.v1.campaigns import router as campaigns_router
from backend.app.api.v1.complaints import router as complaints_router
from backend.app.api.v1.complaints_internal import router as complaints_internal_router
from backend.app.api.v1.evidence import router as evidence_router
from backend.app.api.v1.iocs import router as iocs_router
from backend.app.api.v1.intel import router as intel_router
from backend.app.api.v1.reports import router as reports_router
from backend.app.api.v1.threat_monitoring import router as threat_monitoring_router
from backend.app.core.config import get_settings
from backend.app.core.metrics import MetricsMiddleware, render_metrics
from backend.app.core.rate_limit import limiter
from backend.app.core.request_id import RequestIDMiddleware
from backend.app.core.security import SecurityHeadersMiddleware
from backend.app.services.auth import AuthService
from backend.app.services.rbac import seed_defaults
from backend.app.db.session import async_session_factory

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

settings = get_settings()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(MetricsMiddleware)

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
    api_router.include_router(alerts_router, prefix="/alerts", tags=["alerts"])
    api_router.include_router(analytics_router, prefix="/analytics", tags=["analytics"])
    api_router.include_router(audit_router, prefix="/audit", tags=["audit"])
    api_router.include_router(admin_users_router, prefix="/admin", tags=["admin-users"])
    api_router.include_router(cases_router, prefix="/cases", tags=["cases"])
    api_router.include_router(campaigns_router, prefix="/campaigns", tags=["campaigns"])
    api_router.include_router(evidence_router, prefix="/evidence", tags=["evidence"])
    api_router.include_router(iocs_router, prefix="/iocs", tags=["iocs"])
    api_router.include_router(intel_router, prefix="/intel", tags=["intel"])
    api_router.include_router(reports_router, prefix="/reports", tags=["reports"])
    api_router.include_router(complaints_router, prefix="/public", tags=["public-complaints"])
    api_router.include_router(complaints_internal_router, prefix="/complaints", tags=["complaints"])
    api_router.include_router(threat_monitoring_router, prefix="/threat-monitoring", tags=["threat-monitoring"])
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get("/health")
    async def health_check():
        return {"status": "healthy", "version": settings.VERSION}

    @app.get("/metrics")
    async def metrics_endpoint():
        body, content_type = render_metrics()
        return Response(content=body, media_type=content_type)

    @app.on_event("startup")
    async def startup_event():
        logger.info("CyberIntelX %s starting up", settings.VERSION)
        async with async_session_factory() as session:
            service = AuthService(session)
            seeded = await service.seed_admin_if_needed()
            await session.commit()
            if seeded:
                logger.info("Seeded admin user: %s", seeded.email)
            # Materialise RBAC roles/permissions (migration 015 only creates tables).
            try:
                stats = await seed_defaults(session)
                await session.commit()
                logger.info("RBAC seeded: %s", stats)
            except Exception:
                await session.rollback()
                logger.exception("RBAC seeding failed (permission checks use the static matrix)")

    @app.on_event("shutdown")
    async def shutdown_event():
        logger.info("CyberIntelX shutting down")

    return app


app = create_app()

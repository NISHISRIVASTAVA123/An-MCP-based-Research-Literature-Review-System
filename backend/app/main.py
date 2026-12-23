"""Main FastAPI Application Entrypoint.

MCP-Based Multi-Agent Framework for Autonomous Scientific Literature Review
and Research Gap Assessment (Phase 1).
"""

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.services.persistence.database import init_db
from backend.app.services.workflow.workflow_orchestrator import recover_interrupted_workflows_on_startup
from backend.app.api.routes import (
    research,
    strategy,
    search,
    papers,
    exports,
    mcp_routes,
    screening_routes,
    document_routes,
    evidence_routes,
    graph_routes,
    synthesis_routes,
    counterevidence_routes,
    claim_verification_routes,
    gap_assessment_routes,
    report_routes,
    evaluation_routes,
    workflow_routes,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle event handler for database initialization and cleanup."""
    logger.info(f"Starting {settings.APP_NAME} (v{settings.APP_VERSION}) in {settings.APP_ENV} mode...")
    init_db()
    try:
        recovered_count = recover_interrupted_workflows_on_startup()
        if recovered_count:
            logger.warning(f"Recovered {recovered_count} interrupted workflow run(s) on startup.")
    except Exception as exc:
        logger.warning(f"Workflow startup recovery check skipped: {exc}")
    logger.info("Application startup sequence complete.")
    yield
    logger.info("Application shutdown completed.")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Autonomous academic literature retrieval and research gap assessment system. "
        "Provides multi-provider search (OpenAlex, Semantic Scholar, Crossref, arXiv), "
        "reproducible query strategy generation, canonical metadata normalization, "
        "hierarchical deduplication, and Model Context Protocol (MCP) tool exposure."
    ),
    lifespan=lifespan,
)

# CORS middleware for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
app.include_router(research.router)
app.include_router(strategy.router)
app.include_router(search.router)
app.include_router(papers.router)
app.include_router(exports.router)
app.include_router(mcp_routes.router)
app.include_router(screening_routes.router)
app.include_router(document_routes.router)
app.include_router(evidence_routes.router)
app.include_router(graph_routes.router)
app.include_router(synthesis_routes.router)
app.include_router(counterevidence_routes.router)
app.include_router(claim_verification_routes.router)
app.include_router(gap_assessment_routes.router)
app.include_router(report_routes.router)
app.include_router(evaluation_routes.router)
app.include_router(workflow_routes.router)


@app.get("/api/health", tags=["Health"])
def health_check():
    """Health probe endpoint."""
    return {
        "status": "healthy",
        "system": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "phase": "Phase 1: Research Input, Search Strategy & Literature Retrieval",
    }


# Mount built frontend static files if available (including SPA fallback for deep links like /evaluation/:id/metrics/:slug)
frontend_dist_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "frontend", "dist")
if os.path.exists(frontend_dist_path):
    assets_dir = os.path.join(frontend_dist_path, "assets")
    if os.path.exists(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        if full_path.startswith("api/") or full_path in ("docs", "redoc", "openapi.json"):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = os.path.abspath(os.path.join(frontend_dist_path, full_path))
        dist_abs = os.path.abspath(frontend_dist_path)
        if full_path and os.path.commonpath([candidate, dist_abs]) == dist_abs and os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(os.path.join(frontend_dist_path, "index.html"))
else:
    @app.get("/", tags=["Health"])
    def root_status():
        return {
            "status": "online",
            "system": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "phase": "Phase 1: Research Input, Search Strategy & Literature Retrieval",
            "docs_url": "/docs",
            "mcp_tools_url": "/api/mcp/tools",
        }



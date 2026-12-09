"""dashboard/api.py
FastAPI application entry point.

Endpoints:
  GET  /                       → Serve dashboard SPA (index.html)
  GET  /static/*               → Static frontend assets
  GET  /api/health             → Health check
  GET  /api/database           → Database summary
  GET  /api/stats              → Full precomputed stats payload (Film Explorer data included)
  POST /api/refresh-stats      → Recompute stats from DB (foreground, returns new payload)
  POST /api/update-database    → Run full ingestion + enrichment pipeline in background
  GET  /api/status             → Background job status
  (all /api/stats/* and /api/movies/* sub-routes via routers)
"""

import sqlite3
import sys
import threading
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from dashboard.database import get_db
from dashboard.routes import stats, movies, assistant
from core.stats import compute_all_stats, query_movies

FRONTEND_DIR = Path(__file__).parent / "frontend"

app = FastAPI(
    title="Letterboxd Data Analyzer",
    description="FastAPI dashboard for personal movie statistics.",
    version="2.0.0",
)

# ── Routers ──────────────────────────────────────────────────────────────────
app.include_router(stats.router)
app.include_router(movies.router)
app.include_router(assistant.router)

# ── Background Job State ─────────────────────────────────────────────────────
_JOB_LOCK = threading.Lock()
_JOB_STATE: dict = {
    "status": "idle",        # idle | running | done | failed
    "message": "Ready",
    "last_updated": None,
    "last_error": None,
    "started_at": None,
    "finished_at": None,
}


def _set_job_state(status: str, message: str, error: str | None = None):
    with _JOB_LOCK:
        _JOB_STATE["status"] = status
        _JOB_STATE["message"] = message
        if error:
            _JOB_STATE["last_error"] = str(error)
        if status == "running":
            _JOB_STATE["started_at"] = datetime.now().isoformat()
        elif status in ("done", "failed"):
            _JOB_STATE["finished_at"] = datetime.now().isoformat()
            if status == "done":
                _JOB_STATE["last_updated"] = datetime.now().strftime("%b %d, %Y %I:%M %p")


def _run_background_pipeline():
    """Background task: full ingestion + TMDb enrichment pipeline."""
    try:
        _set_job_state("running", "Running database setup and CSV import...")
        from core.main import run_pipeline
        run_pipeline(interactive=False, refresh_stats=False)
        _set_job_state("done", "Database update completed successfully!")
    except Exception as exc:
        print(f"[Background Job Error]: {exc}", file=sys.stderr)
        _set_job_state("failed", f"Job failed: {exc}", error=str(exc))


# ── Core API Endpoints ────────────────────────────────────────────────────────

@app.get("/api/health", tags=["System"])
def health_check():
    return {
        "status": "running",
        "message": "Letterboxd Data Analyzer API is working",
    }


@app.get("/api/database", tags=["System"])
def database_info(conn: sqlite3.Connection = Depends(get_db)):
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM active_movies")
    total_movies = cursor.fetchone()[0]
    cursor.execute("SELECT value FROM app_metadata WHERE key = 'last_csv_import'")
    row = cursor.fetchone()
    last_import = row[0] if row else None
    return {
        "database": "connected",
        "total_movies": total_movies,
        "last_csv_import": last_import,
    }


@app.get("/api/stats", tags=["Statistics"])
def full_stats(conn: sqlite3.Connection = Depends(get_db)):
    """
    Return the complete stats payload including the flat movies list.
    This is what the frontend fetches on load and after refresh.
    """
    payload = compute_all_stats(conn)
    # Attach full flat movie list (needed by Film Explorer)
    payload["movies"] = query_movies(conn, sort_by="rated_date_desc")
    return payload


@app.post("/api/refresh-stats", tags=["Statistics"])
def refresh_stats(conn: sqlite3.Connection = Depends(get_db)):
    """Recompute statistics from the current database (synchronous, fast)."""
    with _JOB_LOCK:
        if _JOB_STATE["status"] == "running":
            from fastapi import HTTPException
            raise HTTPException(
                status_code=409,
                detail="A background pipeline job is already running."
            )
    _set_job_state("running", "Recomputing stats...")
    try:
        payload = compute_all_stats(conn)
        payload["movies"] = query_movies(conn, sort_by="rated_date_desc")
        _set_job_state("done", "Stats refreshed successfully!")
        return {"success": True, "message": "Stats refreshed.", "data": payload}
    except Exception as exc:
        _set_job_state("failed", f"Refresh failed: {exc}", error=str(exc))
        from fastapi import HTTPException
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/update-database", tags=["System"])
def update_database():
    """Trigger full ingestion pipeline in a background thread (202 Accepted)."""
    with _JOB_LOCK:
        if _JOB_STATE["status"] == "running":
            from fastapi import HTTPException
            raise HTTPException(
                status_code=409,
                detail="An update is already running in the background."
            )
    thread = threading.Thread(target=_run_background_pipeline, daemon=True)
    thread.start()
    from fastapi.responses import JSONResponse
    return JSONResponse(
        status_code=202,
        content={"success": True, "message": "Database update started in background."}
    )


@app.get("/api/status", tags=["System"])
def job_status():
    """Return current background job status."""
    with _JOB_LOCK:
        return dict(_JOB_STATE)


# ── Static Files & SPA ────────────────────────────────────────────────────────

app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static",
)


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(FRONTEND_DIR / "index.html")

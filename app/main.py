import logging
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__, analytics
from .api import admin, auth, dashboard
from .config import BASE_DIR, settings
from .db import init_db
from .ml import trainer

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
FRONTEND = BASE_DIR / "frontend"


def _scheduler():
    interval = settings.RETRAIN_INTERVAL_HOURS * 3600
    while True:
        time.sleep(interval)
        try:
            trainer.run_training(trigger="scheduled")
        except Exception:
            logging.getLogger("segmentation").exception("Scheduled retraining failed")
        finally:
            analytics.invalidate_cache()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if settings.RETRAIN_INTERVAL_HOURS > 0:
        threading.Thread(target=_scheduler, daemon=True).start()
    yield


app = FastAPI(title=settings.APP_NAME, version=__version__, lifespan=lifespan,
              docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
app.add_middleware(GZipMiddleware, minimum_size=800)
if settings.CORS_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


app.include_router(auth.router, prefix="/api/v1")
app.include_router(dashboard.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")


@app.get("/health", include_in_schema=False)
def health():
    return {"status": "ok", "version": __version__}


@app.exception_handler(analytics.NoActiveModel)
async def no_model(_: Request, __):
    return JSONResponse({"detail": "Segments are not available yet."}, status_code=503)


app.mount("/assets", StaticFiles(directory=FRONTEND), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith("api/"):
        return JSONResponse({"detail": "Not found."}, status_code=404)
    return FileResponse(FRONTEND / "index.html", headers={"Cache-Control": "no-cache"})

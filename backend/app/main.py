import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware import Middleware

from app.config import FRONTEND_ORIGINS, IS_PRODUCTION, RUN_WORKER, validate_config
from app.database.db import connect_to_mongo, disconnect_from_mongo, get_db
from app.vectorstore.pg_store import connect_to_postgres, disconnect_from_postgres, ping as ping_postgres
from app.middlewares.auth_middleware import AuthMiddleware
from app.middlewares.request_middleware import RequestMiddleware
from app.routes.include_routers import include_routers
from app.services.job_service import run_worker
from app.utils.observability import setup_observability

setup_observability()
logger = logging.getLogger(__name__)

# Order matters: CORS wraps auth so that rejected requests still get CORS headers
middleware = [
    Middleware(RequestMiddleware),
    Middleware(
        CORSMiddleware,
        allow_origins=FRONTEND_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "X-Requested-With", "X-Unlock-Token"],
        expose_headers=["X-Request-ID", "Retry-After"],
    ),
    Middleware(AuthMiddleware),
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_config()
    await connect_to_mongo()
    await connect_to_postgres()
    worker = asyncio.create_task(run_worker()) if RUN_WORKER else None
    yield
    if worker:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)
    await disconnect_from_postgres()
    await disconnect_from_mongo()


app = FastAPI(
    title="InsightFlow",
    lifespan=lifespan,
    middleware=middleware,
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None,
    openapi_url=None if IS_PRODUCTION else "/openapi.json",
)
app.include_router(include_routers)


@app.get("/")
def root():
    return {"name": "InsightFlow API"}


@app.get("/livez")
@app.get("/publichealth")
async def live():
    return {"status": "ok"}


@app.get("/readyz")
async def ready():
    try:
        await asyncio.wait_for((await get_db()).command("ping"), 3)
        await asyncio.wait_for(ping_postgres(), 3)
    except Exception:
        logger.exception("Readiness check failed")
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ok"}

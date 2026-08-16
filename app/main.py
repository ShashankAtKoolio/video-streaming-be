from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
import logging

from app.config import settings
from app.db import Base, engine
from app.routers import stream, videos, watch
from app.routers import auth as auth_router
from app.storage import ensure_storage_dirs

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s:     %(name)s: %(message)s",
)
logger = logging.getLogger("app")

ensure_storage_dirs()
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Local Hybrid Video Streaming", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_protected_requests(request: Request, call_next):
    if request.method == "POST" and request.url.path.rstrip("/") == "/videos":
        auth = request.headers.get("authorization")
        logger.info(
            "incoming POST /videos authorization=%s token_len=%s dots=%s query_access_token=%s",
            "yes" if auth else "NO",
            len(auth) if auth else 0,
            auth.count(".") if auth else 0,
            "yes" if request.query_params.get("access_token") else "NO",
        )
    response = await call_next(request)
    if response.status_code == 401:
        logger.warning("401 %s %s", request.method, request.url.path)
    return response


def _error_payload(detail: object) -> dict:
    if isinstance(detail, dict):
        return detail
    return {"error": str(detail)}


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content=_error_payload(exc.detail))


@app.exception_handler(StarletteHTTPException)
async def starlette_http_exception_handler(_request: Request, exc: StarletteHTTPException):
    return JSONResponse(status_code=exc.status_code, content=_error_payload(exc.detail))


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=400, content={"error": "Invalid body", "details": exc.errors()})


@app.get("/health")
def health():
    return {"ok": True}


app.include_router(auth_router.router)
app.include_router(videos.router)
app.include_router(stream.router)
app.include_router(watch.router)

if settings.public_dir.exists():
    app.mount("/", StaticFiles(directory=settings.public_dir, html=True), name="public")

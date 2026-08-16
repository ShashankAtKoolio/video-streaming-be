from datetime import datetime, timedelta, timezone
import logging

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import User

logger = logging.getLogger("auth")

bearer_scheme = HTTPBearer(auto_error=False, description="Paste the JWT only (no 'Bearer ' prefix)")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=10)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def create_token(user_id: str, email: str) -> str:
    payload = {
        "id": user_id,
        "email": email,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(days=7),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        logger.warning("auth: token expired")
        raise HTTPException(status_code=401, detail={"error": "Token expired. Login again."}) from exc
    except jwt.PyJWTError as exc:
        logger.warning("auth: jwt decode failed: %s token_len=%s dots=%s prefix=%s",
                       type(exc).__name__, len(token), token.count("."), token[:12])
        raise HTTPException(
            status_code=401,
            detail={"error": "Invalid token. Copy the full token from /auth/login (three parts: xxx.yyy.zzz)."},
        ) from exc


def _strip_bearer(value: str | None) -> str | None:
    if not value:
        return None
    raw = value.strip()
    if raw.lower().startswith("bearer "):
        raw = raw.split(" ", 1)[1].strip()
    return raw or None


def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    access_token: str | None = Query(
        default=None,
        description="Optional JWT if Swagger file upload does not send Authorization",
    ),
    db: Session = Depends(get_db),
) -> User:
    header_auth = request.headers.get("authorization")
    raw = _strip_bearer(creds.credentials if creds else None)
    source = "http_bearer" if raw else None
    if not raw:
        raw = _strip_bearer(header_auth)
        source = "authorization_header" if raw else source
    if not raw:
        raw = _strip_bearer(access_token)
        source = "access_token_query" if raw else source

    logger.info(
        "auth %s %s header_present=%s header_names=%s bearer_cred=%s query_present=%s token_len=%s dots=%s source=%s",
        request.method,
        request.url.path,
        bool(header_auth),
        ",".join(sorted(request.headers.keys())),
        bool(creds and creds.credentials),
        bool(access_token),
        len(raw) if raw else 0,
        raw.count(".") if raw else 0,
        source,
    )

    if not raw:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "Missing token. Login at POST /auth/login, copy the full token, click Authorize at the top of /docs, paste token only (no Bearer)."
            },
        )
    payload = decode_token(raw)
    user = db.get(User, payload.get("id"))
    if not user:
        logger.warning("auth: user not found id=%s", payload.get("id"))
        raise HTTPException(status_code=401, detail={"error": "Token user not found. Register/login again."})
    logger.info("auth ok user=%s via=%s", user.email, source)
    return user

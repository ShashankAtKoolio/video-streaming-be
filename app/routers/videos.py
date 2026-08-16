from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.auth import get_current_user
from app.config import settings
from app.db import get_db
from app.jobs import transcode_job
from app.models import User, Video, VideoStatus
from app.queue import transcode_queue
from app.serializers import serialize_video
from app.storage import public_origin, upload_path

router = APIRouter(tags=["videos"])

ALLOWED_EXT = {".mp4", ".webm", ".mov", ".mkv", ".avi"}
ALLOWED_MIME = {
    "video/mp4",
    "video/webm",
    "video/quicktime",
    "video/x-matroska",
    "video/x-msvideo",
    "application/octet-stream",
}


def _origin(request: Request) -> str:
    return public_origin(request.url.scheme, request.headers.get("host"))


@router.post("/videos", status_code=201)
async def upload_video(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    video: UploadFile = File(...),
    title: str = Form(""),
    description: str = Form(""),
    category: str = Form("Uploads"),
):
    filename = video.filename or "video.mp4"
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ".mp4"
    mime = video.content_type or "application/octet-stream"
    if ext not in ALLOWED_EXT and mime not in ALLOWED_MIME:
        raise HTTPException(
            status_code=400,
            detail={"error": "Unsupported video type", "allowed": sorted(ALLOWED_EXT)},
        )

    video_id = uuid4().hex[:24]
    dest = upload_path(f"{video_id}{ext}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    size = 0
    try:
        with dest.open("wb") as handle:
            while True:
                chunk = await video.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > settings.max_upload_bytes:
                    dest.unlink(missing_ok=True)
                    raise HTTPException(status_code=400, detail={"error": "Upload too large"})
                handle.write(chunk)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail={"error": "Failed to save upload"}) from exc
    finally:
        await video.close()

    clean_title = title.strip() or filename or "Untitled"
    clean_category = category.strip() or "Uploads"

    row = Video(
        id=video_id,
        owner_id=user.id,
        title=clean_title,
        description=description,
        category=clean_category,
        status=VideoStatus.processing,
        original_path=str(dest),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    row.owner = user

    transcode_queue.enqueue(
        transcode_job,
        video_id,
        str(dest),
        job_id=f"transcode-{video_id}",
        result_ttl=86400,
        failure_ttl=86400,
    )
    return {"video": serialize_video(row, _origin(request))}


@router.get("/videos/categories")
def categories(db: Session = Depends(get_db)):
    rows = (
        db.query(Video.category, func.count(Video.id))
        .filter(Video.status == VideoStatus.ready)
        .group_by(Video.category)
        .order_by(Video.category.asc())
        .all()
    )
    return {"categories": [{"name": name, "count": count} for name, count in rows]}


@router.get("/videos")
def list_videos(
    request: Request,
    q: str | None = None,
    category: str | None = None,
    status: str | None = None,
    page: int = 1,
    limit: int = 20,
    db: Session = Depends(get_db),
):
    page = max(1, page)
    limit = min(50, max(1, limit))
    query = db.query(Video).options(joinedload(Video.owner))
    if status in {"processing", "ready", "failed"}:
        query = query.filter(Video.status == VideoStatus(status))
    else:
        query = query.filter(Video.status == VideoStatus.ready)
    if category:
        query = query.filter(Video.category == category)
    if q and q.strip():
        query = query.filter(Video.title.ilike(f"%{q.strip()}%"))

    total = query.count()
    videos = (
        query.order_by(Video.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    origin = _origin(request)
    return {
        "page": page,
        "limit": limit,
        "total": total,
        "videos": [serialize_video(v, origin) for v in videos],
    }


@router.get("/videos/{video_id}")
def get_video(video_id: str, request: Request, db: Session = Depends(get_db)):
    video = db.query(Video).options(joinedload(Video.owner)).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail={"error": "Video not found"})
    return {"video": serialize_video(video, _origin(request))}

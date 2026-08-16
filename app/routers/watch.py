from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.auth import get_current_user
from app.db import get_db
from app.models import User, Video, VideoStatus, WatchProgress
from app.serializers import serialize_video
from app.storage import public_origin

router = APIRouter(prefix="/watch", tags=["watch"])


class ProgressBody(BaseModel):
    positionSeconds: float = Field(ge=0)


def _origin(request: Request) -> str:
    return public_origin(request.url.scheme, request.headers.get("host"))


@router.get("/continue")
def continue_watching(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(WatchProgress)
        .join(Video)
        .options(joinedload(WatchProgress.video).joinedload(Video.owner))
        .filter(
            WatchProgress.user_id == user.id,
            WatchProgress.position_seconds > 1,
            Video.status == VideoStatus.ready,
        )
        .order_by(WatchProgress.updated_at.desc())
        .limit(20)
        .all()
    )
    origin = _origin(request)
    return {
        "items": [
            {
                "positionSeconds": row.position_seconds,
                "updatedAt": row.updated_at.isoformat() if row.updated_at else None,
                "video": serialize_video(row.video, origin),
            }
            for row in rows
        ]
    }


@router.put("/{video_id}")
def save_progress(
    video_id: str,
    body: ProgressBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video = db.get(Video, video_id)
    if not video or video.status != VideoStatus.ready:
        raise HTTPException(status_code=404, detail={"error": "Video not found or not ready"})

    position = body.positionSeconds
    if video.duration is not None and position > video.duration:
        position = video.duration
    if video.duration and video.duration > 0 and position / video.duration > 0.95:
        position = 0

    progress = (
        db.query(WatchProgress)
        .filter(WatchProgress.user_id == user.id, WatchProgress.video_id == video_id)
        .first()
    )
    if progress:
        progress.position_seconds = position
    else:
        progress = WatchProgress(
            id=uuid4().hex[:24],
            user_id=user.id,
            video_id=video_id,
            position_seconds=position,
        )
        db.add(progress)
    db.commit()
    db.refresh(progress)
    return {
        "progress": {
            "videoId": progress.video_id,
            "positionSeconds": progress.position_seconds,
            "updatedAt": progress.updated_at.isoformat() if progress.updated_at else None,
        }
    }


@router.get("/{video_id}")
def get_progress(
    video_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    progress = (
        db.query(WatchProgress)
        .filter(WatchProgress.user_id == user.id, WatchProgress.video_id == video_id)
        .first()
    )
    if not progress:
        return {"progress": {"videoId": video_id, "positionSeconds": 0, "updatedAt": None}}
    return {
        "progress": {
            "videoId": progress.video_id,
            "positionSeconds": progress.position_seconds,
            "updatedAt": progress.updated_at.isoformat() if progress.updated_at else None,
        }
    }

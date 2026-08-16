from datetime import datetime

from app.models import User, Video, VideoStatus


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()


def user_public(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "createdAt": iso(user.created_at),
    }


def serialize_video(video: Video, origin: str = "", include_owner: bool = True) -> dict:
    owner = None
    if include_owner and video.owner is not None:
        owner = {"id": video.owner.id, "name": video.owner.name, "email": video.owner.email}
    return {
        "id": video.id,
        "ownerId": video.owner_id,
        "title": video.title,
        "description": video.description,
        "category": video.category,
        "status": video.status.value if isinstance(video.status, VideoStatus) else video.status,
        "duration": video.duration,
        "createdAt": iso(video.created_at),
        "updatedAt": iso(video.updated_at),
        "owner": owner,
        "thumbnailUrl": f"{origin}/media/thumbs/{video.id}.jpg" if video.thumbnail_path else None,
        "streamUrl": (
            f"{origin}/stream/{video.id}/master.m3u8" if video.status == VideoStatus.ready else None
        ),
    }

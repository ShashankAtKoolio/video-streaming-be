from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import PATHS
from app.db import get_db
from app.models import Video, VideoStatus
from app.storage import hls_dir, safe_join

router = APIRouter(tags=["stream"])

CONTENT_TYPES = {
    ".m3u8": "application/vnd.apple.mpegurl",
    ".ts": "video/mp2t",
    ".m4s": "video/iso.segment",
    ".mp4": "video/mp4",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}


def _file_response(path: Path, cache: str) -> FileResponse:
    media = CONTENT_TYPES.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(
        path,
        media_type=media,
        headers={"Cache-Control": cache, "Access-Control-Allow-Origin": "*"},
    )


@router.get("/stream/{video_id}/master.m3u8")
def master_playlist(video_id: str, db: Session = Depends(get_db)):
    video = db.get(Video, video_id)
    if not video or video.status != VideoStatus.ready:
        raise HTTPException(status_code=404, detail={"error": "Stream not available"})
    path = hls_dir(video_id) / "master.m3u8"
    if not path.exists():
        raise HTTPException(status_code=404, detail={"error": "Playlist not found"})
    return _file_response(path, "public, max-age=60")


@router.get("/stream/{video_id}/{rest:path}")
def stream_file(video_id: str, rest: str, db: Session = Depends(get_db)):
    video = db.get(Video, video_id)
    if not video or video.status != VideoStatus.ready:
        raise HTTPException(status_code=404, detail={"error": "Stream not available"})
    path = safe_join(hls_dir(video_id), rest)
    if path is None:
        raise HTTPException(status_code=400, detail={"error": "Invalid path"})
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail={"error": "Segment not found"})
    return _file_response(path, "public, max-age=3600")


@router.get("/media/thumbs/{filename}")
def thumbnail(filename: str):
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail={"error": "Invalid filename"})
    path = PATHS["thumbs"] / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail={"error": "Thumbnail not found"})
    return _file_response(path, "public, max-age=86400")

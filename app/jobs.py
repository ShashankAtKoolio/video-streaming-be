from app.db import SessionLocal
from app.ffmpeg import generate_thumbnail, probe_duration, transcode_to_hls
from app.models import Video, VideoStatus


def transcode_job(video_id: str, input_path: str) -> None:
    print(f"[worker] Transcoding video {video_id}")
    db = SessionLocal()
    try:
        duration = probe_duration(input_path)
        thumb = None
        try:
            thumb = generate_thumbnail(input_path, video_id)
        except Exception as err:  # noqa: BLE001
            print(f"[worker] Thumbnail failed for {video_id}: {err}")

        result = transcode_to_hls(input_path, video_id)
        video = db.get(Video, video_id)
        if not video:
            raise RuntimeError(f"Video {video_id} not found")
        video.status = VideoStatus.ready
        video.duration = duration
        video.thumbnail_path = thumb
        video.hls_path = result["master_playlist"]
        video.error_message = None
        db.commit()
        print(f"[worker] Ready: {video_id}")
    except Exception as err:  # noqa: BLE001
        message = str(err)[:2000]
        print(f"[worker] Failed {video_id}: {message}")
        video = db.get(Video, video_id)
        if video:
            video.status = VideoStatus.failed
            video.error_message = message
            db.commit()
        raise
    finally:
        db.close()

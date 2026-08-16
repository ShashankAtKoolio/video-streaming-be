from pathlib import Path

from app.config import PATHS, settings


def ensure_storage_dirs() -> None:
    for folder in PATHS.values():
        folder.mkdir(parents=True, exist_ok=True)


def upload_path(filename: str) -> Path:
    return PATHS["uploads"] / filename


def hls_dir(video_id: str) -> Path:
    return PATHS["hls"] / video_id


def thumb_path(video_id: str, ext: str = "jpg") -> Path:
    return PATHS["thumbs"] / f"{video_id}.{ext}"


def safe_join(base: Path, *parts: str) -> Path | None:
    target = (base / Path(*parts)).resolve()
    base_resolved = base.resolve()
    try:
        target.relative_to(base_resolved)
    except ValueError:
        return None
    return target


def public_origin(scheme: str, host: str | None) -> str:
    return f"{scheme}://{host or f'localhost:{settings.port}'}"

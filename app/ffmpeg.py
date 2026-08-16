
import subprocess

from app.storage import hls_dir, thumb_path

FILTER = ";".join(
    [
        "[0:v]split=3[v360][v720][v1080]",
        "[v360]scale=w=640:h=360:force_original_aspect_ratio=decrease,pad=640:360:(ow-iw)/2:(oh-ih)/2[v360o]",
        "[v720]scale=w=1280:h=720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2[v720o]",
        "[v1080]scale=w=1920:h=1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2[v1080o]",
    ]
)


def _run(command: list[str]) -> None:
    proc = subprocess.run(command, capture_output=True, text=True)
    if proc.returncode != 0:
        stderr = (proc.stderr or "")[-4000:]
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(command)}\n{stderr}")


def probe_duration(input_path: str) -> float | None:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            input_path,
        ],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return None
    try:
        value = float(proc.stdout.strip())
    except ValueError:
        return None
    return value if value == value else None  # not NaN


def generate_thumbnail(input_path: str, video_id: str) -> str:
    out = thumb_path(video_id, "jpg")
    out.parent.mkdir(parents=True, exist_ok=True)
    _run(
        [
            "ffmpeg",
            "-y",
            "-ss",
            "00:00:02",
            "-i",
            input_path,
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(out),
        ]
    )
    return str(out)


def transcode_to_hls(input_path: str, video_id: str) -> dict[str, str]:
    out_dir = hls_dir(video_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    segment = str(out_dir / "stream_%v_%03d.ts")
    playlist = str(out_dir / "stream_%v.m3u8")

    with_audio = [
        "ffmpeg",
        "-y",
        "-i",
        input_path,
        "-filter_complex",
        FILTER,
        "-map",
        "[v360o]",
        "-map",
        "a:0?",
        "-c:v:0",
        "libx264",
        "-b:v:0",
        "800k",
        "-maxrate:v:0",
        "856k",
        "-bufsize:v:0",
        "1200k",
        "-c:a:0",
        "aac",
        "-b:a:0",
        "96k",
        "-map",
        "[v720o]",
        "-map",
        "a:0?",
        "-c:v:1",
        "libx264",
        "-b:v:1",
        "2800k",
        "-maxrate:v:1",
        "2996k",
        "-bufsize:v:1",
        "4200k",
        "-c:a:1",
        "aac",
        "-b:a:1",
        "128k",
        "-map",
        "[v1080o]",
        "-map",
        "a:0?",
        "-c:v:2",
        "libx264",
        "-b:v:2",
        "5000k",
        "-maxrate:v:2",
        "5350k",
        "-bufsize:v:2",
        "7500k",
        "-c:a:2",
        "aac",
        "-b:a:2",
        "192k",
        "-var_stream_map",
        "v:0,a:0 v:1,a:1 v:2,a:2",
        "-master_pl_name",
        "master.m3u8",
        "-f",
        "hls",
        "-hls_time",
        "4",
        "-hls_playlist_type",
        "vod",
        "-hls_segment_filename",
        segment,
        "-hls_flags",
        "independent_segments",
        playlist,
    ]

    no_audio = [
        "ffmpeg",
        "-y",
        "-i",
        input_path,
        "-filter_complex",
        FILTER,
        "-map",
        "[v360o]",
        "-c:v:0",
        "libx264",
        "-b:v:0",
        "800k",
        "-map",
        "[v720o]",
        "-c:v:1",
        "libx264",
        "-b:v:1",
        "2800k",
        "-map",
        "[v1080o]",
        "-c:v:2",
        "libx264",
        "-b:v:2",
        "5000k",
        "-var_stream_map",
        "v:0 v:1 v:2",
        "-master_pl_name",
        "master.m3u8",
        "-f",
        "hls",
        "-hls_time",
        "4",
        "-hls_playlist_type",
        "vod",
        "-hls_segment_filename",
        segment,
        "-hls_flags",
        "independent_segments",
        playlist,
    ]

    try:
        _run(with_audio)
    except RuntimeError as first_error:
        try:
            _run(no_audio)
        except RuntimeError:
            raise first_error from None

    master = out_dir / "master.m3u8"
    if not master.exists():
        raise RuntimeError("master.m3u8 was not created")
    return {"hls_dir": str(out_dir), "master_playlist": str(master)}

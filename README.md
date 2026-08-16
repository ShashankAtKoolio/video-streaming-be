# Local Hybrid Video Streaming Platform (Python)

YouTube-style **upload** + Netflix-style **catalog / adaptive HLS / resume watching**, all on localhost.

Backend: **Python + FastAPI + SQLAlchemy + Redis Queue (RQ) + FFmpeg**.

## Prerequisites

- **Python 3.11+**
- **Docker** (Postgres + Redis)
- **FFmpeg** (includes `ffprobe`) on your PATH

```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt install ffmpeg
```

## Quick start

```bash
# 1. Start databases
docker compose up -d

# 2. Python env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. API (terminal 1)
uvicorn app.main:app --reload --host 0.0.0.0 --port 3040

# 4. Transcode worker (terminal 2)
python -m app.worker
```

- API: http://localhost:3040
- Player: http://localhost:3040/player.html
- Health: http://localhost:3040/health
- Docs: http://localhost:3040/docs

Copy `.env.example` to `.env` if needed (local Docker defaults are already set).

## API overview

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| POST | `/auth/register` | — | Create account |
| POST | `/auth/login` | — | Get JWT |
| GET | `/auth/me` | JWT | Current user |
| POST | `/videos` | JWT | Multipart upload (`video` file + fields) |
| GET | `/videos` | — | Catalog (`q`, `category`, `status`, `page`, `limit`) |
| GET | `/videos/categories` | — | Category counts |
| GET | `/videos/:id` | — | Video detail |
| GET | `/stream/:id/master.m3u8` | — | HLS master playlist |
| GET | `/stream/:id/*` | — | Variant playlists & `.ts` segments |
| PUT | `/watch/:videoId` | JWT | Save progress `{ "positionSeconds": 42 }` |
| GET | `/watch/:videoId` | JWT | Load progress |
| GET | `/watch/continue` | JWT | Continue watching list |

## Curl examples

### Register & login

```bash
curl -s -X POST http://localhost:3040/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"demo@example.com","password":"secret12","name":"Demo"}'
```

Save the `token` from the response.

### Upload a video

```bash
export TOKEN=paste_jwt_here

curl -s -X POST http://localhost:3040/videos \
  -H "Authorization: Bearer $TOKEN" \
  -F "video=@/path/to/sample.mp4" \
  -F "title=My First Upload" \
  -F "description=Testing local streaming" \
  -F "category=Action"
```

Poll until `status` is `ready`:

```bash
curl -s http://localhost:3040/videos/VIDEO_ID
```

### Stream in the browser

```
http://localhost:3040/player.html?id=VIDEO_ID
```

Paste your JWT in the player to enable **resume**.

## Project layout

```
app/
  main.py           # FastAPI app
  worker.py         # RQ transcode worker
  routers/          # auth, videos, stream, watch
  ffmpeg.py         # HLS ladder + thumbnail
  models.py         # SQLAlchemy models
public/player.html  # hls.js test player
storage/            # local media
docker-compose.yml  # Postgres 16 + Redis 7
```

## How it works

1. Client uploads MP4/WebM → saved under `storage/uploads/`.
2. An RQ job is queued on Redis.
3. Worker runs FFmpeg → `storage/hls/<videoId>/master.m3u8` + thumbnail.
4. Browser uses **hls.js** to play adaptive bitrate HLS.
5. Watch position is stored in Postgres for Netflix-style resume.

## Notes

- Default API port is **3040**.
- Max upload size defaults to **2 GB** (`MAX_UPLOAD_BYTES`).
- Transcoding is CPU-heavy; run one worker.
- Existing Postgres tables from the earlier Node/Prisma version are reused.

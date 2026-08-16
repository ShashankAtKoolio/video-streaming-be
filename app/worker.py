from redis import Redis
from rq import Worker

from app.config import settings
from app.storage import ensure_storage_dirs


def main() -> None:
    ensure_storage_dirs()
    print(f'[worker] Listening on queue "{settings.queue_name}" (redis {settings.redis_url})')
    redis_conn = Redis.from_url(settings.redis_url)
    worker = Worker([settings.queue_name], connection=redis_conn)
    worker.work()


if __name__ == "__main__":
    main()

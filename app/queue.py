import redis
from rq import Queue

from app.config import settings

_redis = redis.from_url(settings.redis_url)
transcode_queue = Queue(settings.queue_name, connection=_redis)

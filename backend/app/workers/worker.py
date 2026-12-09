"""RQ worker entrypoint: `python -m app.workers.worker`."""
from __future__ import annotations

import redis
from rq import Worker

from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging


def main() -> None:
    s = get_settings()
    setup_logging(s.log_level)
    log = get_logger(__name__)
    log.info("starting automation worker, redis=%s", s.redis_url)
    conn = redis.from_url(s.redis_url)
    worker = Worker(["automation"], connection=conn)
    worker.work(with_scheduler=True)


if __name__ == "__main__":
    main()

"""Redis: carries job IDs and counts requests. Nothing here may be the only copy."""

from functools import lru_cache
from typing import Any
from uuid import UUID

from celery import Celery  # pyright: ignore[reportMissingTypeStubs]
from redis import Redis

from core.settings import settings


@lru_cache
def celery() -> Celery:
    address = settings().redis_url.get_secret_value()
    app = Celery("brains", broker=address)
    app.conf.update(  # pyright: ignore[reportUnknownMemberType]
        task_ignore_result=True,
        task_serializer="json",
        accept_content=["json"],
        broker_connection_retry_on_startup=True,
        broker_transport_options={"socket_connect_timeout": 3, "socket_timeout": 10},
        worker_prefetch_multiplier=1,
        # No time limit here: it would beat the one each live worker is started with, so quick
        # jobs could hang as long as slow ones. See .railway/railway.ts. Windows obeys neither.
        worker_hijack_root_logger=False,
    )
    return app


def send(job_id: UUID, queue: str, wait: int = 0, *, last: bool = False) -> None:
    """`last`: only when nothing else waits in that queue."""
    order = 9 if last else 0  # With Redis, 0 goes first.
    celery().send_task(  # pyright: ignore[reportUnknownMemberType]
        "run", args=[str(job_id)], queue=queue, countdown=wait, retry=False, priority=order
    )


@lru_cache
def _redis() -> Redis:
    return Redis.from_url(settings().redis_url.get_secret_value(), socket_timeout=2)  # pyright: ignore[reportUnknownMemberType]


def forget(name: str) -> None:
    _redis().delete(f"count:{name}")  # pyright: ignore[reportUnknownMemberType]


def count(name: str, seconds: int, amount: int = 1) -> int:
    """How much of this there was in the current period, this time included."""
    pipe: Any = _redis().pipeline()  # pyright: ignore[reportUnknownMemberType]
    with pipe:
        pipe.incr(f"count:{name}", amount)
        pipe.expire(f"count:{name}", seconds, nx=True)
        return int(pipe.execute()[0])

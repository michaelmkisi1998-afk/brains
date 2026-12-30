"""Lets a job finish in the middle of a request, after each of its questions to the database."""

from collections.abc import Callable
from typing import Any

from sqlalchemy import event

from conftest import Post
from core.database import engine


def while_it_finishes(
    post: Post, begin: Callable[[int], object], look: Callable[[], dict[str, Any]]
) -> list[dict[str, Any]]:
    """What is seen when the job ends after the first question, the second and so on, until a look
    is over before its job. `begin` starts a new job each time."""
    seen: list[dict[str, Any]] = []
    for after in range(1, 60):
        begin(after)
        asked = 0

        def count(*_: object, after: int = after) -> None:
            nonlocal asked
            asked += 1
            if asked == after:
                post.deliver()

        event.listen(engine(), "after_cursor_execute", count)
        try:
            shown = look()
        finally:
            event.remove(engine(), "after_cursor_execute", count)
        post.deliver()
        if asked < after:
            return seen
        seen.append(shown)
    raise AssertionError("The look asks too many questions")

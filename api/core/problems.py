"""The one shape for every error a person can see."""


class Problem(Exception):
    def __init__(
        self,
        status: int,
        type: str,
        title: str,
        detail: str = "",
        action: str = "",
        *,
        wait: int | None = None,
        keep: bool = False,
    ) -> None:
        """`wait` is in seconds. `keep` saves what the request wrote before it was refused."""
        super().__init__(type)
        self.status, self.type, self.title = status, type, title
        self.detail, self.action = detail, action
        self.wait, self.keep = wait, keep


def not_found() -> Problem:
    return Problem(404, "not_found", "Not found", "It does not exist, or it is not yours to open.")


def changed_elsewhere() -> Problem:
    return Problem(
        412,
        "changed_elsewhere",
        "This was changed somewhere else",
        "Your change was not saved, so that it does not replace the other one.",
        "Look at it again.",
    )

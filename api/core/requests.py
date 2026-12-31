"""What every request passes through: its ID, its origin, its log line and its errors."""

import json
import logging
import time
from contextvars import ContextVar
from hashlib import sha256
from ipaddress import IPv6Address, ip_address
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from core.database import new_id, transaction
from core.models import ErrorEvent
from core.problems import Problem
from core.settings import settings

log = logging.getLogger("brains.requests")
request_id: ContextVar[UUID | None] = ContextVar("request_id", default=None)

SAFE = {"GET", "HEAD", "OPTIONS"}
BIGGEST_BODY = 1024 * 1024


def client_address(request: Request) -> str | None:
    """The person's own address, from the one header that our host writes itself."""
    if (name := settings().address_header) != "none":
        given = request.headers.getlist(name)
        try:
            # Two values mean that a visitor sent one of them, so neither is believed.
            (only,) = given
            return _in_full(str(ip_address(only.strip())))
        except ValueError:
            log.warning("The header %s does not hold one address", name)
    return _in_full(request.client.host) if request.client else None


def _in_full(address: str) -> str:
    """IPv6 without shortening, so that addresses on one network begin alike."""
    try:
        found = ip_address(address)
    except ValueError:
        return address
    if isinstance(found, IPv6Address) and found.ipv4_mapped:
        return str(found.ipv4_mapped)
    return found.exploded


def _answer(problem: Problem) -> JSONResponse:
    body = {
        "type": problem.type,
        "title": problem.title,
        "status": problem.status,
        "detail": problem.detail,
        "action": problem.action,
        "request_id": str(request_id.get()),
    }
    headers = {"Retry-After": str(problem.wait)} if problem.wait else None
    return JSONResponse(body, problem.status, headers, media_type="application/problem+json")


class RequestGuard:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started, status = time.perf_counter(), 500
        current = new_id()
        request_id.set(current)
        request = Request(scope)

        async def reply(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [
                    *message["headers"],
                    (b"x-request-id", str(current).encode()),
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                ]
            await send(message)

        try:
            if problem := _refusal(request):
                await _answer(problem)(scope, receive, reply)
            else:
                await self.app(scope, receive, reply)
        finally:
            # The route's pattern, not the address, because an address may hold private words.
            route = getattr(scope.get("route"), "path", "unknown")
            took = round((time.perf_counter() - started) * 1000)
            line = {"request_id": str(current), "method": request.method, "route": route}
            log.info(json.dumps(line | {"status": status, "ms": took}))


def _refusal(request: Request) -> Problem | None:
    if request.method in SAFE:
        return None
    # Neither uses the cookie of a signed-in person, so no other website can act for them there.
    no_cookie = request.url.path.startswith(("/api/internal/", "/api/v1/sync/"))
    if not no_cookie and request.headers.get("origin") != settings().web_address:
        return Problem(403, "wrong_origin", "This request did not come from BRAINS")
    size = request.headers.get("content-length", "0")
    if "transfer-encoding" in request.headers or not size.isdigit() or int(size) > BIGGEST_BODY:
        return Problem(413, "too_large", "This request is too large")
    return None


def install(app: FastAPI) -> None:
    app.add_middleware(RequestGuard)
    answer_errors(app)


def answer_errors(app: FastAPI, *, record: bool = True) -> None:
    """An app inside another one does not record a fault, because the outer one also does."""

    @app.exception_handler(Problem)
    def expected(request: Request, error: Problem) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
        answer = _answer(error)
        if cookie := getattr(request.state, "device_cookie", None):
            answer.headers.append("set-cookie", cookie)
        return answer

    @app.exception_handler(RequestValidationError)
    def invalid(_: Request, error: RequestValidationError) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
        # Names the fields but never repeats what was typed, which could be a password.
        fields = sorted({str(e["loc"][-1]) for e in error.errors()})
        detail = f"Check: {', '.join(fields)}."
        return _answer(Problem(422, "not_valid", "Something is missing or not valid", detail))

    @app.exception_handler(HTTPException)
    def refused(_: Request, error: HTTPException) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
        return _answer(Problem(error.status_code, "not_found", "Not found"))

    @app.exception_handler(Exception)
    def unexpected(_: Request, error: Exception) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
        if record:
            record_error("api", error)
        return _answer(
            Problem(
                500,
                "our_fault",
                "Something went wrong on our side",
                "Your work up to the last save is safe.",
                "Try again. If it happens again, send us the number below.",
            )
        )


def record_error(source: str, error: Exception) -> None:
    """Saves where it broke. The message stays in the server log, as it may hold private data."""
    place = "unknown"
    trace = error.__traceback__
    while trace:
        code = trace.tb_frame.f_code
        place = f"{code.co_qualname}:{trace.tb_lineno}"
        trace = trace.tb_next
    kind = type(error).__name__
    try:
        with transaction() as db:
            db.add(
                ErrorEvent(
                    request_id=request_id.get(),
                    source=source,
                    error_type=kind,
                    message=f"{kind} in {place}",
                    fingerprint=sha256(f"{kind}{place}".encode()).hexdigest()[:16],
                )
            )
    except Exception:
        log.exception("Could not save an error record")

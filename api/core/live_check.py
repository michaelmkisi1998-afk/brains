"""Refuses to start the live site with a missing, unsafe or misplaced setting.

It names the setting and says what is wrong, and never repeats a value. On this PC it does nothing.
"""

import base64
import binascii
import os
from collections.abc import Callable, Mapping
from typing import Literal
from urllib.parse import SplitResult, parse_qs, urlsplit

Service = Literal["api", "quick", "slow", "migrate", "clock"]
Test = Callable[[str], str | None]
"""Says what is wrong with a value, without repeating it. None if it is fine."""

HERE = {"", "localhost", "127.0.0.1", "::1", "0.0.0.0", "host.docker.internal"}  # noqa: S104
KNOWN = {"local", "localsecret", "none", "a secret for tests only", "for-tests", "password"}
"""Values in our own public files."""


def _split(value: str) -> SplitResult | None:
    try:
        url = urlsplit(value)
        return url if url.hostname and url.port != 0 else None
    except ValueError:
        return None


def _secret(least: int) -> Test:
    def test(value: str) -> str | None:
        if value in KNOWN:
            return "is a value for tests"
        return None if len(value) >= least else f"is shorter than {least} characters"

    return test


def _site(value: str) -> str | None:
    url = _split(value)
    if not url or url.scheme != "https" or url.hostname in HERE:
        return "must be the live address and start with https://"
    # The browser's Origin header is compared with it, letter for letter.
    return None if value == f"https://{url.netloc}".lower() else "must have nothing after the name"


def _database(role: str | None, *, direct: bool = False) -> Test:
    def test(value: str) -> str | None:
        url = _split(value)
        if not url or not url.scheme.startswith("postgresql") or url.hostname in HERE:
            return "must be the address of the live database"
        if (url.password or "") in {"", *KNOWN}:
            return "has no real password"
        if role and url.username != role:
            return f"must use the role {role}"
        if not role and (url.username or "").startswith("brains_"):
            return "must use the role that owns the database"
        # Without both, someone on the way could pretend to be the database and get the password.
        options = parse_qs(url.query)
        if [options.get("sslmode"), options.get("sslrootcert")] != [["verify-full"], ["system"]]:
            return "must end in ?sslmode=verify-full&sslrootcert=system"
        if direct and "-pooler." in (url.hostname or ""):
            return "must be the direct address, not the pooled one"
        return None

    return test


def _queue(value: str) -> str | None:
    url = _split(value)
    private = url and url.scheme == "redis" and (url.hostname or "").endswith(".railway.internal")
    if not url or url.hostname in HERE or not (private or url.scheme == "rediss"):
        return "must be the private address of our Redis, or start with rediss://"
    return None if (url.password or "") not in {"", *KNOWN} else "has no real password"


def _key(value: str) -> str | None:
    try:
        raw = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        return "must be 32 random bytes in base64"
    if len(raw) != 32:
        return "must be 32 random bytes in base64"
    return "is a value for tests" if len(set(raw)) < 16 or raw == bytes(range(32)) else None


def _mail(value: str) -> str | None:
    url = _split(value)
    if not url or (url.scheme, url.netloc.rpartition("@")[2]) != ("https", "api.resend.com"):
        return "must be https://resend:the-key@api.resend.com/emails"
    return None if (url.password or "").startswith("re_") else "has no key of Resend"


def _ai(value: str) -> str | None:
    # Any other key asks Anthropic itself, while the privacy notice says OpenRouter.
    if not value.startswith("sk-or-") or value != value.strip():
        return "must be a key of OpenRouter, which starts with sk-or-"
    return _secret(20)(value)


def _sender(value: str) -> str | None:
    bad = "@" not in value or value.rstrip("> ").endswith((".example", "example.com"))
    return "must be an address on our own domain" if bad else None


def _store(value: str) -> str | None:
    url = _split(value)
    host = (url.hostname or "") if url and url.scheme == "https" else ""
    in_eu = host.endswith(".eu.r2.cloudflarestorage.com")
    return None if in_eu else "must be the EU address of Cloudflare R2"


def _api(value: str) -> str | None:
    url = _split(value)
    private = url and url.scheme == "http" and (url.hostname or "").endswith(".railway.internal")
    return None if private else "must be the API's private address"


def _filled(value: str) -> str | None:
    return None if value.strip() else "is empty"


def _is(wanted: str) -> Test:
    return lambda value: None if value == wanted else f"must be {wanted}"


def _image(value: str) -> str | None:
    name, _, digest = value.partition("@sha256:")
    fixed = name and len(digest) == 64 and not set(digest) - set("0123456789abcdef")
    return None if fixed else "must end in @sha256: and the image's full hash"


SHARED: dict[str, Test] = {
    "WEB_ADDRESS": _site,
    "DATABASE_URL": _database("brains_app"),
    "VIEW_URL": _database("brains_viewer"),
    "REDIS_URL": _queue,
    "ENCRYPTION_KEY": _key,
    "SCHEDULE_SECRET": _secret(32),
    "MAIL_URL": _mail,
    "MAIL_FROM": _sender,
    "ADDRESS_HEADER": _is("x-real-ip"),
    "FILES_URL": _store,
    "FILES_BUCKET": _filled,
    "FILES_KEY": _secret(16),
    "FILES_SECRET": _secret(32),
}
SLOW: dict[str, Test] = {
    "PRIVACY_URL": _database("brains_privacy"),
    "AI_KEY": _ai,
    "SANDBOX": _is("modal"),
    "SANDBOX_IMAGE": _image,
    "MODAL_TOKEN_ID": _secret(10),
    "MODAL_TOKEN_SECRET": _secret(10),
}
OWNER: dict[str, Test] = {"MIGRATION_URL": _database(None, direct=True)}
CLOCK: dict[str, Test] = {"API_URL": _api, "SCHEDULE_SECRET": _secret(32)}

NEEDS: dict[Service, dict[str, Test]] = {
    "api": SHARED,
    "quick": SHARED | {"WORKER": _is("quick")},
    "slow": SHARED | SLOW | {"WORKER": _is("slow")},
    "migrate": OWNER,
    "clock": CLOCK,
}
"""If one service is broken into, it must not hold the keys of the others. So any other BRAINS_ name
is refused, which also catches a spelling mistake."""

LIBRARIES = {"OPENALEX_KEY", "SEMANTIC_SCHOLAR_KEY", "CROSSREF_CONTACT"}
MAY: dict[Service, set[str]] = {"api": LIBRARIES, "slow": LIBRARIES}
"""Settings that may also be empty. These two services ask the libraries of sources."""

STRAY = {
    "DATABASE_URL",
    "REDIS_URL",
}
SUPPLIERS = ("ANTHROPIC_", "MODAL_")
"""Other programs read all these by themselves, past every test here. One would send the texts and
our key to another address, and another would write the texts in the log."""


def faults(service: Service, env: Mapping[str, str]) -> list[str]:
    if env.get("BRAINS_ENVIRONMENT") != "production":
        # On this PC the setting may be in .env. A host always says who it is.
        hosted = "RAILWAY_ENVIRONMENT_ID" in env
        return ["BRAINS_ENVIRONMENT must be production on the live host"] if hosted else []
    found: list[str] = []
    for name, test in NEEDS[service].items():
        value = env.get(f"BRAINS_{name}", "")
        if wrong := test(value) if value else "is missing":
            found.append(f"BRAINS_{name} {wrong}")
    may = {*NEEDS[service], *MAY.get(service, set())}
    known = {"BRAINS_ENVIRONMENT", *(f"BRAINS_{name}" for name in may)}
    if "FILES_URL" in NEEDS[service]:
        known.add("BRAINS_FILES_PUBLIC_URL")
        if env.get("BRAINS_FILES_PUBLIC_URL"):
            found.append("BRAINS_FILES_PUBLIC_URL must be empty: it is for this PC only")
    found += [
        f"{name} does not belong to this service. Remove it here"
        for name in sorted(env)
        if env[name]
        and (
            name in STRAY
            or name.startswith(SUPPLIERS)
            or (name.startswith("BRAINS_") and name not in known)
        )
    ]
    if env.get("RAILWAY_PUBLIC_DOMAIN") or env.get("RAILWAY_TCP_PROXY_DOMAIN"):
        # Anyone who reached it directly could write their own address in the header we believe.
        found.append("This service has a public address or a TCP proxy. Only web may have one")
    return found


def check(service: Service) -> None:
    if found := faults(service, os.environ):
        raise SystemExit("\n".join(["BRAINS did not start:", *(f"- {f}" for f in found)]))

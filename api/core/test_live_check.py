import base64
import os
import subprocess
import sys
from pathlib import Path

import pytest

from core import jobs
from core.live_check import NEEDS, STRAY, Service, faults
from core.settings import Settings

NEON = "ep-test-123.eu-central-1.aws.neon.tech"
KEY = base64.b64encode(bytes(range(100, 132))).decode()
MARK = "do-not-show-me-0123456789"
"""Part of every made-up secret here, so that a message that repeats one is caught."""


TLS = "?sslmode=verify-full&sslrootcert=system"


def database(role: str, host: str = NEON) -> str:
    return f"postgresql+psycopg://{role}:{MARK}@{host}/brains{TLS}"


GOOD = {
    "API_URL": "http://api.railway.internal:8000",
    "WEB_ADDRESS": "https://brains.test",
    "DATABASE_URL": database("brains_app", NEON.replace("123", "123-pooler")),
    "VIEW_URL": database("brains_viewer"),
    "PRIVACY_URL": database("brains_privacy"),
    "MIGRATION_URL": database("neondb_owner"),
    "BACKUP_URL": database("brains_backup"),
    "REDIS_URL": f"redis://default:{MARK}@redis.railway.internal:6379",
    "ENCRYPTION_KEY": KEY,
    "SCHEDULE_SECRET": MARK * 2,
    "MAIL_URL": f"https://resend:re_{MARK}@api.resend.com/emails",
    "MAIL_FROM": "BRAINS <hello@brains.test>",
    "ADDRESS_HEADER": "x-real-ip",
    "FILES_URL": "https://abc.eu.r2.cloudflarestorage.com",
    "FILES_BUCKET": "brains-files",
    "FILES_KEY": MARK,
    "FILES_SECRET": MARK * 2,
    "BACKUP_KEY": MARK,
    "BACKUP_SECRET": MARK * 2,
    "AI_KEY": f"sk-or-{MARK}",
    "SANDBOX": "modal",
    "SANDBOX_IMAGE": f"ghcr.io/someone/brains-sandbox@sha256:{'0a' * 32}",
    "MODAL_TOKEN_ID": MARK,
    "MODAL_TOKEN_SECRET": MARK,
}
SERVICES: tuple[Service, ...] = ("api", "quick", "slow", "migrate", "clock")


def live(service: Service, **changed: str) -> dict[str, str]:
    needed = {name: GOOD.get(name, service) for name in NEEDS[service]} | changed
    return {"BRAINS_ENVIRONMENT": "production"} | {f"BRAINS_{n}": v for n, v in needed.items()}


@pytest.mark.parametrize("service", SERVICES)
def test_good_settings_start(service: Service) -> None:
    assert faults(service, live(service)) == []


@pytest.mark.parametrize("service", SERVICES)
def test_each_missing_setting_is_named(service: Service) -> None:
    for name in NEEDS[service]:
        assert faults(service, live(service, **{name: ""})) == [f"BRAINS_{name} is missing"]
        env = live(service)
        del env[f"BRAINS_{name}"]
        assert faults(service, env) == [f"BRAINS_{name} is missing"]


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("WEB_ADDRESS", "http://localhost:3000"),
        ("WEB_ADDRESS", "http://brains.test"),
        ("WEB_ADDRESS", "https://brains.test/"),
        ("DATABASE_URL", "postgresql+psycopg://brains_app:local@127.0.0.1:55432/brains"),
        ("DATABASE_URL", database("neondb_owner")),
        ("DATABASE_URL", database("brains_app").replace(MARK, "local")),
        ("DATABASE_URL", database("brains_app").removesuffix(TLS)),
        ("DATABASE_URL", database("brains_app").replace(TLS, "?sslmode=require")),
        ("DATABASE_URL", database("brains_app").replace(TLS, "?sslmode=verify-full")),
        ("DATABASE_URL", database("brains_app") + "&sslmode=disable"),
        ("VIEW_URL", database("brains_app")),
        ("PRIVACY_URL", database("brains_app")),
        ("REDIS_URL", "redis://127.0.0.1:56379/0"),
        ("REDIS_URL", "redis://redis.railway.internal:6379"),
        ("REDIS_URL", f"redis://default:{MARK}@proxy.rlwy.net:12345"),
        ("REDIS_URL", f"redis://default:{MARK}@railway.internal.elsewhere.test:6379"),
        ("ENCRYPTION_KEY", base64.b64encode(bytes(range(32))).decode()),
        ("ENCRYPTION_KEY", base64.b64encode(bytes(32)).decode()),
        ("ENCRYPTION_KEY", base64.b64encode(b"too short").decode()),
        ("ENCRYPTION_KEY", MARK),
        ("SCHEDULE_SECRET", "a secret for tests only"),
        ("MAIL_URL", "smtp://127.0.0.1:51025"),
        ("MAIL_URL", f"smtp://user:{MARK}@smtp.supplier.test:587"),
        ("MAIL_URL", "https://api.resend.com/emails"),
        ("MAIL_URL", f"https://resend:re_{MARK}@api.resend.com.elsewhere.test/emails"),
        ("MAIL_URL", f"https://resend:re_{MARK}@api.resend.com:8443/emails"),
        ("MAIL_FROM", "BRAINS <no-reply@brains.example>"),
        ("ADDRESS_HEADER", "x-forwarded-for"),
        ("FILES_URL", "http://127.0.0.1:57070"),
        ("FILES_URL", "https://abc.r2.cloudflarestorage.com"),
        ("FILES_KEY", "local"),
        ("FILES_SECRET", "localsecret"),
        ("FILES_PUBLIC_URL", "http://127.0.0.1:57070"),
        ("AI_KEY", "for-tests"),
        ("AI_KEY", f"sk-ant-{MARK}"),
        ("AI_KEY", f" sk-or-{MARK}"),
        ("AI_KEY", "sk-or-short"),
        ("SANDBOX", "docker"),
        ("SANDBOX_IMAGE", "brains-sandbox:dev"),
        ("SANDBOX_IMAGE", "ghcr.io/someone/brains-sandbox@sha256:short"),
    ],
)
def test_a_value_from_this_pc_is_refused(name: str, value: str) -> None:
    found = faults("slow", live("slow", **{name: value}))
    assert len(found) == 1
    assert found[0].startswith(f"BRAINS_{name} ")
    assert value not in found[0]
    assert MARK not in found[0]


def test_migrations_need_the_owner_on_the_direct_address() -> None:
    pooled = database("neondb_owner", NEON.replace("123", "123-pooler"))
    for bad in (database("brains_app"), pooled):
        assert len(faults("migrate", live("migrate", MIGRATION_URL=bad))) == 1


def test_redis_elsewhere_must_be_encrypted() -> None:
    assert faults("api", live("api", REDIS_URL=f"rediss://default:{MARK}@redis.test:6380")) == []


@pytest.mark.parametrize("service", SERVICES)
def test_whatever_a_service_does_not_know_is_refused(service: Service) -> None:
    for name in {*GOOD, "TRUSTED_PROXIES", "OWNER_EMAIL", "FILE_BUCKET"} - {*NEEDS[service]}:
        found = faults(service, live(service, **{name: GOOD.get(name, MARK)}))
        assert found == [f"BRAINS_{name} does not belong to this service. Remove it here"]
    others = {
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_LOG",  # "debug" would write researchers' text in the log.
        "ANTHROPIC_BASE_URL",
        "MODAL_TOKEN_ID",
        "MODAL_LOGLEVEL",
        "MODAL_ANYTHING_NEW",
    }
    for name in {*STRAY, *others}:
        found = faults(service, live(service) | {name: MARK})
        assert found == [f"{name} does not belong to this service. Remove it here"]


@pytest.mark.parametrize("service", SERVICES)
def test_only_who_asks_the_libraries_may_hold_their_keys(service: Service) -> None:
    for name in ("OPENALEX_KEY", "SEMANTIC_SCHOLAR_KEY", "CROSSREF_CONTACT"):
        found = faults(service, live(service, **{name: MARK}))
        assert (found == []) == (service in ("api", "slow"))


def test_who_may_hold_the_sharpest_keys() -> None:
    def holders(name: str) -> list[Service]:
        return [s for s in SERVICES if name in NEEDS[s]]

    assert holders("AI_KEY") == holders("PRIVACY_URL") == holders("SANDBOX_IMAGE") == ["slow"]
    assert holders("SANDBOX") == holders("MODAL_TOKEN_ID") == holders("MODAL_TOKEN_SECRET")
    assert holders("MODAL_TOKEN_SECRET") == ["slow"]
    assert holders("MIGRATION_URL") == ["migrate"]
    assert holders("BACKUP_URL") == holders("BACKUP_KEY") == holders("BACKUP_SECRET") == []
    assert holders("DATABASE_URL") == ["api", "quick", "slow"]


@pytest.mark.parametrize("service", SERVICES)
@pytest.mark.parametrize("name", ["RAILWAY_PUBLIC_DOMAIN", "RAILWAY_TCP_PROXY_DOMAIN"])
def test_only_web_can_be_reached_from_outside(service: Service, name: str) -> None:
    (said,) = faults(service, live(service) | {name: "x.up.railway.app"})
    assert said.startswith("This service has a public address or a TCP proxy.")


def test_a_host_never_runs_as_this_pc() -> None:
    assert faults("api", {"BRAINS_ENVIRONMENT": "local"}) == []
    hosted = {"BRAINS_ENVIRONMENT": "local", "RAILWAY_ENVIRONMENT_ID": "x"}
    assert faults("api", hosted) == ["BRAINS_ENVIRONMENT must be production on the live host"]
    assert len(faults("migrate", {"RAILWAY_ENVIRONMENT_ID": "x"})) == 1


def test_no_quick_job_needs_what_only_the_slow_worker_has() -> None:
    """Whoever adds one here first looks that it uses no AI, no sandbox and no brains_privacy."""
    import worker as worker  # Registers every job.

    quick = {kind for kind, (_, queue) in jobs._handlers.items() if queue == "quick"}  # pyright: ignore[reportPrivateUsage]
    assert quick == {"account_email", "account_marker", "ai_warning", "file_tidy"}


def test_loading_modal_sets_nothing_that_we_would_refuse() -> None:
    code = (
        "import os; old = {**os.environ}; import modal, core.sandbox_live;"
        "print([n for n in os.environ if os.environ[n] != old.get(n)])"
    )
    here = Path(__file__).parents[1]
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code], cwd=here, capture_output=True, text=True, check=True
    )
    assert done.stdout.strip() == "[]"


@pytest.mark.parametrize(
    ("program", "kind"), [("main", ""), ("worker", "quick"), ("worker", "slow"), ("worker", "")]
)
def test_the_real_programs_stop_and_show_no_value(program: str, kind: str) -> None:
    """In their own process, with every setting filled in but one of them unsafe."""
    kept = {k: v for k, v in os.environ.items() if not k.startswith("BRAINS_")}
    env = kept | live("api", FILES_URL="https://elsewhere.test", MIGRATION_URL=MARK)
    env |= {"BRAINS_FILES_PUBLIC_URL": ""} | ({"BRAINS_WORKER": kind} if kind else {})
    command = [sys.executable, "-c", f"import {program}"]
    here = Path(__file__).parents[1]
    done = subprocess.run(command, cwd=here, env=env, capture_output=True, text=True, check=False)  # noqa: S603
    said = done.stdout + done.stderr
    assert done.returncode == 1
    assert "BRAINS_FILES_URL must be the EU address" in said
    assert "BRAINS_MIGRATION_URL does not belong" in said
    assert ("BRAINS_AI_KEY is missing" in said) == (kind == "slow")
    assert ("BRAINS_WORKER is missing" in said) == (program == "worker" and not kind)
    assert MARK not in said
    assert "elsewhere" not in said


def test_the_settings_themselves_repeat_no_value() -> None:
    """Pydantic would otherwise show the first settings it was given."""
    with pytest.raises(ValueError, match="database_url") as error:
        Settings(environment="local", web_address=MARK, _env_file=None, database_url=None)  # pyright: ignore[reportCallIssue, reportArgumentType]
    assert MARK not in str(error.value)

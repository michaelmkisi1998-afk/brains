"""The live sandbox, with a stand-in for Modal. It proves what we ask for, and not what Modal does:
that is proved on the live site, by the steps in docs/deploy.md."""

import subprocess
from collections.abc import Iterator
from inspect import signature
from typing import Any

import modal
import pytest
from modal.exception import ExecTimeoutError, SandboxFilesystemError

from core import sandbox, sandbox_live
from core.sandbox import NoVirusList, SandboxError, check_file, docx_to_pdf, measure_pdf, read_file
from core.sandbox_live import AS_NOBODY, INPUT, refresh_virus_list
from core.settings import SandboxSettings

IMAGE = f"ghcr.io/someone/brains-sandbox@sha256:{'0a' * 32}"
PRIVATE = b"Jina la mgonjwa"
# The stand-in takes only what the real package takes, so an update that changes it is caught.
REAL_CREATE = signature(modal.Sandbox.create)
REAL_EXEC = signature(modal.Sandbox.exec)


class Machine:
    """Remembers all that is asked of it."""

    def __init__(self, answer: list[bytes], code: int, fails: Exception | None) -> None:
        self.answer, self.code, self.fails = answer, code, fails
        self.made: dict[str, Any] = {}
        self.main: tuple[str, ...] = ()
        self.files: dict[str, bytes] = {}
        self.ran: list[tuple[tuple[str, ...], dict[str, Any]]] = []
        self.ended, self.read = 0, 0
        self.filesystem = self
        self.stdout = self.pieces()

    def pieces(self) -> Iterator[bytes]:
        for piece in self.answer:
            self.read += len(piece)
            yield piece

    def wait_until_ready(self, *, timeout: int) -> None: ...

    def write_bytes(self, data: bytes, path: str) -> None:
        self.files[path] = data

    def exec(self, *command: str, **options: Any) -> "Machine":
        REAL_EXEC.bind(None, *command, **options)
        self.ran.append((command, options))
        if self.fails:
            raise self.fails
        return self

    def wait(self) -> int:
        return self.code

    def terminate(self, *, wait: bool = False) -> None:
        self.ended += 1


class Shared:
    read_only = False

    def with_mount_options(self, *, read_only: bool) -> "Shared":
        self.read_only = read_only
        return self


@pytest.fixture
def modal_answers(monkeypatch: pytest.MonkeyPatch) -> Any:
    def answers(*pieces: bytes, code: int = 0, fails: Exception | None = None) -> Machine:
        machine = Machine(list(pieces), code, fails)

        def create(*main: str, **options: Any) -> Machine:
            REAL_CREATE.bind(*main, **options)
            machine.main, machine.made = main, options
            return machine

        def give(what: Any) -> Any:
            def given(*_: Any, **__: Any) -> Any:
                return what

            return given

        def named(name: str) -> str:
            return name

        monkeypatch.setattr(modal.Client, "from_credentials", give("client"))
        monkeypatch.setattr(modal.App, "lookup", give("app"))
        monkeypatch.setattr(modal.Image, "from_registry", named)
        monkeypatch.setattr(modal.Volume, "from_name", give(Shared()))
        monkeypatch.setattr(modal.Sandbox, "create", create)
        monkeypatch.setenv("BRAINS_SANDBOX", "modal")
        monkeypatch.setenv("BRAINS_SANDBOX_IMAGE", IMAGE)
        monkeypatch.setenv("BRAINS_MODAL_TOKEN_ID", "the-id")
        monkeypatch.setenv("BRAINS_MODAL_TOKEN_SECRET", "the-secret")
        return machine

    return answers


def test_it_asks_for_no_network_the_eu_and_a_machine_of_its_own(modal_answers: Any) -> None:
    machine = modal_answers(b"%PDF-", b"1.7")
    assert docx_to_pdf(PRIVATE, 120) == b"%PDF-1.7"
    made = machine.made
    assert (made["block_network"], made["region"], made["runtime"]) == (True, "eu", "vm")
    assert made["image"] == IMAGE
    assert made["memory"] == (512, 2048)
    assert made["cpu"][1] == 2.0
    assert made["volumes"] == {}
    assert 120 < made["timeout"] <= 300, "Modal must end it even if this worker is killed"
    assert machine.ended == 1


def test_it_is_given_no_setting_and_opens_no_port(modal_answers: Any) -> None:
    machine = modal_answers(b"{}")
    read_file(PRIVATE, "docx")
    known = {"app", "image", "region", "runtime", "client", "block_network"}
    assert {*machine.made} == known | {"cpu", "memory", "timeout", "volumes"}
    assert "the-secret" not in repr(machine.ran)
    assert {*machine.ran[0][1]} == {"timeout", "workdir", "stderr", "text"}


def test_no_word_of_a_file_reaches_the_kept_log(modal_answers: Any) -> None:
    """Modal keeps what the main program prints, and in the United States."""
    machine = modal_answers(b"{}")
    read_file(PRIVATE, "docx")
    assert machine.main == ("sleep", "infinity")
    assert machine.files == {INPUT: PRIVATE}
    assert PRIVATE.decode() not in repr((machine.main, machine.made, machine.ran))


def test_the_same_scripts_run_as_here(modal_answers: Any) -> None:
    machine = modal_answers(b'{"result": "clean"}')
    assert check_file(PRIVATE, "pdf", 240) is None
    command, options = machine.ran[0]
    assert command == (
        *("sh", "-c", AS_NOBODY, "sh"),
        *("sh", "-c", sandbox.CHECK, "sh", "240", "pdf"),
    )
    assert options["timeout"] == 270


def test_only_a_scan_sees_the_virus_list_and_cannot_change_it(modal_answers: Any) -> None:
    machine = modal_answers(b'{"result": "clean"}')
    check_file(PRIVATE, "pdf")
    (place,) = machine.made["volumes"]
    assert place == "/var/lib/clamav"
    assert machine.made["volumes"][place].read_only is True
    assert machine.made["memory"][1] == 3072
    machine = modal_answers(b"{}")
    measure_pdf(PRIVATE)
    assert machine.made["volumes"] == {}


def test_an_old_virus_list_is_never_clean(modal_answers: Any) -> None:
    modal_answers(b'{"result": "no_definitions"}')
    with pytest.raises(NoVirusList):
        check_file(PRIVATE, "pdf")


def test_a_failure_is_an_error_and_the_machine_ends(modal_answers: Any) -> None:
    machine = modal_answers(b'{"result": "clean"}', code=124)
    with pytest.raises(SandboxError, match="124"):
        check_file(PRIVATE, "pdf")
    assert machine.ended == 1
    machine = modal_answers(fails=ExecTimeoutError("x"))
    with pytest.raises(SandboxError, match="too long"):
        check_file(PRIVATE, "pdf")
    assert machine.ended == 1


def test_too_much_output_is_cut_off(modal_answers: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sandbox, "MOST_CONTENT", 1000)
    machine = modal_answers(*[b"x" * 400] * 100)
    with pytest.raises(SandboxError, match="too much"):
        measure_pdf(PRIVATE)
    assert machine.read == 1200, "The rest is never fetched"
    assert machine.ended == 1


def test_modals_own_words_are_not_repeated(modal_answers: Any) -> None:
    modal_answers(fails=SandboxFilesystemError(PRIVATE.decode()))
    with pytest.raises(SandboxError) as error:
        measure_pdf(PRIVATE)
    assert PRIVATE.decode() not in str(error.value)
    assert error.value.__suppress_context__


def test_an_image_without_its_hash_is_refused(
    modal_answers: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    machine = modal_answers(b"{}")
    monkeypatch.setenv("BRAINS_SANDBOX_IMAGE", "ghcr.io/someone/brains-sandbox:latest")
    with pytest.raises(SandboxError, match="hash"):
        measure_pdf(PRIVATE)
    assert machine.made == {}


def test_the_refresh_has_a_network_but_no_file(modal_answers: Any) -> None:
    machine = modal_answers()
    refresh_virus_list(SandboxSettings())
    assert "block_network" not in machine.made
    assert machine.files == {}
    assert machine.made["volumes"]["/var/lib/clamav"].read_only is False
    assert machine.ended == 1
    modal_answers(code=1)
    with pytest.raises(SandboxError, match="not refreshed"):
        refresh_virus_list(SandboxSettings())


def test_this_pc_keeps_using_docker(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[list[str]] = []

    def popen(command: list[str], **_: Any) -> None:
        asked.append(command)
        raise OSError

    def live(*_: Any, **__: Any) -> None:
        pytest.fail("This is not live")

    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(sandbox_live, "run", live)
    with pytest.raises(OSError):  # noqa: PT011
        measure_pdf(b"")
    assert asked[0][:2] == ["docker", "run"]


@pytest.mark.sandbox
def test_root_becomes_nobody_in_the_real_image() -> None:
    """Modal starts every program as root. The same wrapper, started as root in Docker."""
    none = "grep -c '^Cap.*:[[:space:]]*0*$' /proc/self/status"
    script = f"id -u; cat; {none}; touch /opt/x && echo wrote; env"
    command = [
        *("docker", "run", "--rm", "--interactive", "--network", "none", "--user", "root"),
        *("--cap-drop", "ALL", "--cap-add", "SETUID", "--cap-add", "SETGID"),
        *("--cap-add", "SETPCAP", "--env", "SECRET=x", sandbox.IMAGE),
        *("sh", "-c", f'printf "the file " > {INPUT}; {AS_NOBODY}', "sh", "sh", "-c", script),
    ]
    done = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
    lines = done.stdout.split()
    assert lines[:4] == ["10001", "the", "file", "5"], done.stderr
    assert "wrote" not in lines
    assert {line.split("=")[0] for line in lines[4:]} == {"HOME", "PATH", "PWD"}

"""The sandbox of the live site: a small virtual machine at Modal, in the EU, without a network.

What differs from Docker, from Modal's own documentation (read on 29 December 2026):
- It ignores the image's USER and starts as root, so AS_NOBODY gives up every right first.
- Whatever a sandbox's main program prints is kept in the United States for a day. So the main
  program only sleeps, and the file and the answer travel through "exec", which goes straight to
  the machine in the EU and is not kept.
- Its folders cannot all be made read-only. The whole machine is thrown away after one file.
"""

from contextlib import suppress
from functools import lru_cache
from typing import Any

import modal
from modal.exception import Error, ExecTimeoutError
from modal.stream_type import StreamType

from core.sandbox import SandboxError
from core.settings import SandboxSettings

APP = "brains-sandbox"
VIRUS_LIST = "brains-clamav"
REGION = "eu"
INPUT = "/input"
START = 120
"""Seconds to wait for a machine. Modal never uses another region, even if the EU is full."""
AS_NOBODY = (
    "exec env -i HOME=/home/sandbox PATH=/usr/local/bin:/usr/bin:/bin "
    "setpriv --reuid=10001 --regid=10001 --clear-groups --no-new-privs "
    f'--bounding-set=-all --inh-caps=-all "$@" < {INPUT}'
)
"""Root opens the file, and only then becomes the image's ordinary user. No setting goes along."""
REFRESH = (
    "freshclam --config-file=/etc/freshclam-brains.conf --user=root --stdout "
    "&& chmod -R a+rX /var/lib/clamav"
)


@lru_cache
def _client(id: str, secret: str) -> modal.Client:
    return modal.Client.from_credentials(id, secret)


def _open(chosen: SandboxSettings, **options: Any) -> modal.Sandbox:
    if "@sha256:" not in chosen.sandbox_image:
        raise SandboxError("The live sandbox image must be named by its hash")
    client = _client(
        chosen.modal_token_id.get_secret_value(), chosen.modal_token_secret.get_secret_value()
    )
    return modal.Sandbox.create(
        *("sleep", "infinity"),
        app=modal.App.lookup(APP, client=client, create_if_missing=True),
        image=modal.Image.from_registry(chosen.sandbox_image),  # pyright: ignore[reportUnknownMemberType]
        region=REGION,
        runtime="vm",
        client=client,
        **options,
    )


def _volume(chosen: SandboxSettings) -> modal.Volume:
    client = _client(
        chosen.modal_token_id.get_secret_value(), chosen.modal_token_secret.get_secret_value()
    )
    return modal.Volume.from_name(VIRUS_LIST, create_if_missing=True, version=2, client=client)


def run(
    chosen: SandboxSettings,
    script: str,
    data: bytes,
    seconds: int,
    arguments: tuple[str, ...],
    *,
    megabytes: int,
    scan: bool,
    most: int,
) -> bytes:
    """The same promise as the Docker one: all of the answer, or a SandboxError."""
    machine = None
    try:
        shared = {"/var/lib/clamav": _volume(chosen).with_mount_options(read_only=True)}
        machine = _open(
            chosen,
            block_network=True,
            cpu=(0.5, 2.0),
            memory=(512, megabytes),
            # Modal ends it by itself, even if this worker is killed meanwhile.
            timeout=START + seconds + 60,
            volumes=shared if scan else {},
        )
        machine.wait_until_ready(timeout=START)
        machine.filesystem.write_bytes(data, INPUT)
        program = machine.exec(
            *("sh", "-c", AS_NOBODY, "sh"),
            *("sh", "-c", script, "sh", str(seconds), *arguments),
            timeout=seconds + 30,
            workdir="/work",
            stderr=StreamType.DEVNULL,
            text=False,
        )
        answer = bytearray()
        for piece in program.stdout:
            answer += piece
            if len(answer) > most:
                raise SandboxError("The sandbox sent back too much")
        code = program.wait()
    except ExecTimeoutError:
        raise SandboxError("The sandbox took too long") from None
    except Error as error:
        # Modal's words may repeat a part of what was sent, so only the kind is kept.
        raise SandboxError(f"The live sandbox failed: {type(error).__name__}") from None
    finally:
        _end(machine)
    if code != 0:
        raise SandboxError(f"The sandbox failed with code {code}")
    return bytes(answer)


def _end(machine: modal.Sandbox | None) -> None:
    if machine:
        with suppress(Error):  # It has a time limit of its own.
            machine.terminate()


def refresh_virus_list(chosen: SandboxSettings) -> None:
    """The only sandbox with a network, so it is never given an uploaded file."""
    machine = None
    try:
        machine = _open(
            chosen,
            memory=(512, 3072),
            timeout=START + 900,
            volumes={"/var/lib/clamav": _volume(chosen)},
        )
        machine.wait_until_ready(timeout=START)
        quiet = StreamType.DEVNULL
        code = machine.exec("sh", "-c", REFRESH, timeout=900, stdout=quiet, stderr=quiet).wait()
        if code != 0:
            raise SandboxError(f"The virus list was not refreshed: code {code}")
        machine.terminate(wait=True)  # The list is saved when the machine has stopped.
    except Error as error:
        _end(machine)
        raise SandboxError(f"The virus list was not refreshed: {type(error).__name__}") from None

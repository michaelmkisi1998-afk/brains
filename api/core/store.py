"""The file store: Cloudflare R2, or its stand-in on this PC. Nothing here knows about projects.

Run "python -m core.store" to make the bucket on this PC.
"""

import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from hashlib import sha256
from typing import IO, TYPE_CHECKING
from unicodedata import normalize
from urllib.parse import quote

from boto3.session import Session
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from core.settings import settings

if TYPE_CHECKING:
    from mypy_boto3_s3.client import S3Client

LINK_LIFE = timedelta(minutes=5)
LONGEST_NAME = 150


@dataclass(frozen=True)
class Link:
    url: str
    expires_at: datetime


class StoreError(RuntimeError):
    pass


@lru_cache
def _client(url: str) -> "S3Client":
    return Session().client(  # pyright: ignore[reportUnknownMemberType]
        "s3",
        endpoint_url=url,
        aws_access_key_id=settings().files_key.get_secret_value(),
        aws_secret_access_key=settings().files_secret.get_secret_value(),
        region_name="us-east-1",  # R2 has one region, and takes this name for it.
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            connect_timeout=5,
            read_timeout=60,
            retries={"total_max_attempts": 3, "mode": "standard"},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )


def _store() -> "S3Client":
    return _client(settings().files_url)


def _link(action: str, values: dict[str, object]) -> Link:
    expires = datetime.now(UTC) + LINK_LIFE
    url = _client(settings().files_public_url or settings().files_url).generate_presigned_url(
        action,
        Params={"Bucket": settings().files_bucket, **values},
        ExpiresIn=int(LINK_LIFE.total_seconds()),
    )
    return Link(url, expires)


def upload_link(key: str, size: int) -> Link:
    """The browser sends the file with PUT. The store refuses any other size or place."""
    return _link("put_object", {"Key": key, "ContentLength": size})


def download_link(key: str, name: str, media_type: str, ending: str) -> Link:
    """Always saved as a file and never opened as a page, whatever its name says."""
    name = safe_name(name, ending)
    plain = name.encode("ascii", "replace").decode().replace("?", "_")
    how = f"attachment; filename=\"{plain}\"; filename*=UTF-8''{quote(name, safe='')}"
    kind = {"ResponseContentDisposition": how, "ResponseContentType": media_type}
    return _link("get_object", {"Key": key, **kind})


def safe_name(name: str, ending: str) -> str:
    kept = [c for c in normalize("NFC", name) if c.isprintable() and c not in '\\/:*?"<>|%;']
    stem = "".join(kept).strip(". ")
    if stem.lower().endswith(ending):
        stem = stem[: -len(ending)]
    return (stem[:LONGEST_NAME].strip(". ") or "document") + ending


def code(error: ClientError) -> str:
    return str(error.response.get("Error", {}).get("Code"))


def read(key: str, most: int) -> bytes | None:
    """Up to `most` bytes and one more, which shows that there are too many. None if missing."""
    try:
        got = _store().get_object(Bucket=settings().files_bucket, Key=key)
    except ClientError as error:
        if code(error) == "NoSuchKey":
            return None
        raise
    with got["Body"] as body:
        return body.read(most + 1)


def write_once(key: str, data: bytes) -> None:
    """Never replaces a file. Safe to repeat with the same bytes. Reads back what was kept."""
    try:
        _store().put_object(Bucket=settings().files_bucket, Key=key, Body=data, IfNoneMatch="*")
    except ClientError as error:
        if code(error) != "PreconditionFailed":
            raise
    if read(key, len(data)) != data:
        raise StoreError("The store does not hold what was sent")


def write_file_once(key: str, file: IO[bytes], digest: bytes) -> None:
    """The same for a file that is too large for memory."""
    file.seek(0)
    try:
        _store().put_object(Bucket=settings().files_bucket, Key=key, Body=file, IfNoneMatch="*")
    except ClientError as error:
        if code(error) != "PreconditionFailed":
            raise
    found = sha256()
    body = _store().get_object(Bucket=settings().files_bucket, Key=key)["Body"]
    with body:
        for piece in body.iter_chunks(1024 * 1024):
            found.update(piece)
    if found.digest() != digest:
        raise StoreError("The store does not hold what was sent")


def delete(key: str) -> None:
    _store().delete_object(Bucket=settings().files_bucket, Key=key)


def delete_all(start: str) -> None:
    """Everything whose key begins with this, also what no row knows any more."""
    if not start.endswith("/") or start.count("/") < 2:
        raise StoreError("Name one project")
    pages = _store().get_paginator("list_objects_v2")
    for page in pages.paginate(Bucket=settings().files_bucket, Prefix=start):
        for item in page.get("Contents", []):
            delete(item.get("Key", ""))


def make_bucket() -> None:
    """On this PC and in tests only. The live bucket is made by hand, in the EU."""
    if settings().secure:
        raise StoreError("The live bucket is made by hand")
    bucket, end = settings().files_bucket, time.monotonic() + 30
    while True:
        try:
            _store().create_bucket(Bucket=bucket)
            break
        except ClientError as error:
            if code(error) != "BucketAlreadyOwnedByYou":
                raise
            break
        except BotoCoreError:  # The store may still be starting.
            if time.monotonic() > end:
                raise
            time.sleep(0.5)
    # Without this, a browser refuses to send a file to another address than the web app's.
    _store().put_bucket_cors(
        Bucket=bucket,
        CORSConfiguration={
            "CORSRules": [
                {
                    "AllowedOrigins": [settings().web_address],
                    "AllowedMethods": ["PUT"],
                    "AllowedHeaders": ["content-type"],
                    "MaxAgeSeconds": 3600,
                }
            ]
        },
    )


def names(prefix: str, after: str = "") -> dict[str, datetime]:
    """Every name that begins so, in order, and when the store itself says that it was written.

    Only those after the given one, if there is one.
    """
    pages = _store().get_paginator("list_objects_v2")
    found = pages.paginate(Bucket=settings().files_bucket, Prefix=prefix, StartAfter=after)
    items = [item for page in found for item in page.get("Contents", [])]
    return {item.get("Key", ""): item["LastModified"] for item in items if "LastModified" in item}


def stored() -> set[str]:
    found = _store().list_objects_v2(Bucket=settings().files_bucket)
    return {item.get("Key", "") for item in found.get("Contents", [])}


def empty_test_bucket() -> None:
    if not settings().files_bucket.startswith("brains-test-"):
        raise StoreError("Only a test bucket may be emptied")
    for key in stored():
        delete(key)


def remove_test_bucket() -> None:
    _store().delete_bucket(Bucket=settings().files_bucket)


if __name__ == "__main__":
    make_bucket()

"""Proves the rules of the real file store, with the app's own key: python -m core.store_check

It writes a few small files of its own, tries to break each rule, and removes them again.
"""

import sys
import time
from collections.abc import Callable
from datetime import timedelta
from http.client import HTTPConnection, HTTPSConnection
from urllib.parse import urlsplit
from uuid import uuid4

from botocore.exceptions import ClientError

from core import store
from core.settings import settings

BACKUPS = "brains-backups"


def _send(
    method: str, url: str, body: bytes = b"", headers: dict[str, str] | None = None
) -> tuple[int, dict[str, str]]:
    to = urlsplit(url)
    kind = HTTPSConnection if to.scheme == "https" else HTTPConnection
    link = kind(to.hostname or "", to.port, timeout=30)
    try:
        link.request(method, f"{to.path}?{to.query}", body, headers or {})
        answer = link.getresponse()
        return answer.status, {name.lower(): value for name, value in answer.getheaders()}
    finally:
        link.close()


def _never_replaced(place: str) -> bool:
    store.write_once(place, b"first")
    store.write_once(place, b"first")  # The same bytes again are fine.
    try:
        store.write_once(place, b"other")
    except store.StoreError:
        return store.read(place, 10) == b"first"
    return False


def _only_the_promised_file(place: str) -> bool:
    link = store.upload_link(place, 5).url
    elsewhere = link.replace(place, f"{place}-elsewhere")
    refused = [_send("PUT", link, b"too long")[0], _send("PUT", elsewhere, b"12345")[0]]
    return min(refused) >= 400 and _send("PUT", link, b"12345")[0] == 200


def _useless_when_old(place: str) -> bool:
    kept, store.LINK_LIFE = store.LINK_LIFE, timedelta(seconds=1)
    try:
        link = store.upload_link(place, 5).url
    finally:
        store.LINK_LIFE = kept
    time.sleep(3)
    return _send("PUT", link, b"12345")[0] == 403


def _only_our_site(place: str) -> bool:
    link = store.upload_link(place, 5).url

    def allowed(origin: str, method: str) -> bool:
        asked = {"Access-Control-Request-Method": method, "Origin": origin}
        status, headers = _send("OPTIONS", link, headers=asked)
        return status < 300 and headers.get("access-control-allow-origin") in (origin, "*")

    here = settings().web_address
    others = [allowed("https://elsewhere.example", "PUT"), allowed(here, "DELETE")]
    return allowed(here, "PUT") and not any(others)


def _not_the_backups(_: str) -> bool:
    try:
        store._store().list_objects_v2(Bucket=BACKUPS, MaxKeys=1)  # pyright: ignore[reportPrivateUsage]
    except ClientError as error:
        # Only a clear no counts. A wrong name or a bad moment proves nothing.
        status = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        return store.code(error) == "AccessDenied" and status == 403
    return False


CHECKS: dict[str, Callable[[str], bool]] = {
    "A finished file is never replaced": _never_replaced,
    "An upload link takes only the promised size and place": _only_the_promised_file,
    "An old upload link is useless": _useless_when_old,
    "Only our own site may upload, and only with PUT": _only_our_site,
    "The app's key cannot see the backups": _not_the_backups,
}


def check() -> dict[str, bool]:
    found: dict[str, bool] = {}
    for number, (words, test) in enumerate(CHECKS.items()):
        place = f"waiting/check-{uuid4()}-{number}"
        try:
            found[words] = test(place)
        finally:
            for key in (place, f"{place}-elsewhere"):
                store.delete(key)
    return found


if __name__ == "__main__":
    results = check()
    for words, good in results.items():
        sys.stdout.write(f"{'pass' if good else 'FAIL'}  {words}\n")
    sys.exit(0 if all(results.values()) else 1)

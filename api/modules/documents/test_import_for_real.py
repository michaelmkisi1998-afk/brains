"""A real file through the real sandbox, the file store and the database."""

import time

import pytest

from conftest import Post, Researcher
from core.test_files import project, upload
from modules.documents.test_documents import body, lines
from modules.documents.test_reader import PRACTICE

pytestmark = [
    pytest.mark.sandbox,
    pytest.mark.xdist_group("virus-scan"),
    pytest.mark.usefixtures("bucket"),
]


def test_a_real_file_is_ready_to_edit_within_a_minute(researcher: Researcher, post: Post) -> None:
    client = researcher("doc-real@example.com")
    files_at = project(client)
    began = time.monotonic()
    file = upload(client, files_at, (PRACTICE / "3-many-tables.docx").read_bytes()).split("/")[-1]
    post.deliver()
    at = files_at.replace("/files", "/documents")
    id = client.post(at, json=body(file)).json()["id"]
    post.deliver()
    took = time.monotonic() - began
    document = client.get(f"{at}/{id}").json()["document"]
    assert (document["parse_status"], document["pages"]) == ("parsed", 16)
    rows = lines(client, f"{at}/{id}")
    assert rows[-1]["heading"] == "REFERENCES"
    kinds = {
        block["kind"]
        for row in rows
        for block in client.get(f"{at}/{id}/sections/{row['id']}").json()["blocks"]
    }
    assert kinds == {"paragraph", "table", "figure", "contents"}
    print(f"16 pages in {took:.1f} s")
    assert took < 60

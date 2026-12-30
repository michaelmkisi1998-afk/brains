"""Files that came after a backup are found, and nothing that BRAINS knows is ever touched."""

from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, text

from conftest import Researcher
from core import files, store
from modules.hq import lost_files

pytestmark = [pytest.mark.database, pytest.mark.usefixtures("bucket")]


@pytest.fixture
def kept(researcher: Researcher) -> str:
    """A file with its row, as every normal file has."""
    client = researcher(f"files-{uuid4().hex[:8]}@example.com")
    body = {"title": "Water", "starting_point": "chapter_1", "language": "en"}
    project = client.post("/api/v1/projects", json=body).json()["id"]
    return f"files/{project}/{files.keep_export(UUID(project), b'known', 'pdf')}"


def _lost() -> str:
    key = f"files/{uuid4()}/{uuid4()}"
    store.write_once(key, b"came after the backup")
    return key


def test_only_lost_files_are_deleted_and_only_after_a_yes(
    kept: str, owner: Engine, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    lost, waiting = _lost(), f"waiting/{uuid4()}"
    store.write_once(waiting, b"on its way")
    assert lost_files.find() == {}, "A new file may only be on its way"

    monkeypatch.setattr(lost_files, "YOUNG", timedelta(seconds=-5))
    assert set(lost_files.find()) == {lost}
    assert lost_files.main([]) == 0
    assert "Nothing was deleted" in capsys.readouterr().out
    assert store.stored() == {kept, lost, waiting}

    assert lost_files.main(["yes"]) == 0
    assert store.stored() == {kept, waiting}
    with owner.connect() as c:
        query = "SELECT details FROM audit_events WHERE action = 'files.lost_deleted'"
        assert c.execute(text(query)).scalars().all()[-1] == {"files": 1}


def test_a_database_that_knows_no_file_stops_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lost = _lost()

    class Empty:
        def __enter__(self) -> "Empty":
            return self

        def __exit__(self, *_: object) -> None: ...

        def scalars(self, _: object) -> list[str]:
            return []

    def empty(_: object) -> Empty:
        return Empty()

    monkeypatch.setattr(lost_files, "Session", empty)
    with pytest.raises(SystemExit, match="Is it the right one"):
        lost_files.main(["yes"])
    assert store.stored() == {lost}

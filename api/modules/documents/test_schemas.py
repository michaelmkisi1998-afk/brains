import pytest
from pydantic import ValidationError

from modules.documents.schemas import Cell, Table


@pytest.mark.parametrize(
    "rows",
    [
        [[Cell(text="", down=1_000_000)]],
        [[Cell(text="", across=2), Cell(text="")]],
        [[Cell(text=""), Cell(text="", down=2)], [Cell(text="", across=2)]],
    ],
)
def test_a_table_whose_cells_do_not_fit_is_refused(rows: list[list[Cell]]) -> None:
    with pytest.raises(ValidationError, match="do not fit"):
        Table(columns=2, rows=rows)


def test_huge_tables_are_refused() -> None:
    with pytest.raises(ValidationError, match="too large"):
        Table(columns=60, rows=[[]] * 1000)
    with pytest.raises(ValidationError):
        Cell(text="", across=64)


def test_joined_cells_that_fit_are_accepted() -> None:
    Table(columns=2, rows=[[Cell(text="", down=2), Cell(text="")], [Cell(text="")]])

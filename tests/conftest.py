import typing as t
from pathlib import Path

import polars as pl
import pytest
import typst
from inline_snapshot import Format, TextDiff, register_format
from typst import TypstWarning


@register_format
class TypstFormat(TextDiff, Format[str]):
    "Stores strings in `.typ` files."

    suffix = ".typ"
    priority = 10

    def is_format_for(self, value: object) -> bool:
        return isinstance(value, str)

    def encode(self, value: str, path: Path) -> None:
        with path.open("w", encoding="utf-8", newline="\n") as f:
            f.write(value)

    def decode(self, path: Path) -> str:
        with path.open("r", encoding="utf-8", newline="\n") as f:
            return f.read()


@pytest.fixture
def table_check(
    tmp_path: Path, request: pytest.FixtureRequest
) -> t.Callable[[str], list[TypstWarning]]:
    def compile_with_warnings(result: str) -> list[TypstWarning]:
        pdf_bytes, warnings = typst.compile_with_warnings(result.encode())

        (tmp_path / f"{request.node.name}.pdf").write_bytes(pdf_bytes)

        return warnings

    return compile_with_warnings


@pytest.fixture
def basic_data() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "string": ["a", "b", "c", "random-letters", None],
            "int": [10, 10000, 1000000, 568282638583, None],
            "float": [float("NaN"), 0.000001, 0.1368753, 163985.8374, None],
        }
    )


@pytest.fixture
def group_data() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "group": ["group_a", "group_b", "group_a", "group_b"],
            "fruit": ["apple", "pear", "banana", "kiwi"],
            "count": [10, 73, 3, 477],
        }
    )


@pytest.fixture
def summary_data() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "category": ["Computing", "Office", "Computing", "Office"],
            "product": ["Laptop", "Chair", "Monitor", "Desk"],
            "units": [12, 20, 8, 5],
            "revenue": [1200.0, 600.0, 950.0, 750.0],
            "stock": [True, True, False, True],
        }
    )


@pytest.fixture
def multi_stub_data() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "category": ["Computing", "Office", "Computing", "Office"],
            "subcategory": ["Portable", "Seating", "Displays", "Seating"],
            "product": ["Laptop", "Chair", "Monitor", "Desk"],
            "region": ["North", "North", "South", "South"],
            "units": [12, 20, 8, 5],
            "revenue": [1200.0, 600.0, 950.0, 750.0],
        }
    )


@pytest.fixture
def column_selector_data() -> pl.DataFrame:
    """Data with a known column order, for testing integer column selectors."""
    return pl.DataFrame(
        {
            "product": ["Apples", "Bananas", "Pears"],
            "region": ["North", "South", "North"],
            "revenue": [1200.5, 950.0, 1432.25],
            "margin": [0.42, 0.38, 0.45],
            "units": [105, 98, 121],
        }
    )

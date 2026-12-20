import numpy as np
import pandas as pd
import polars as pl
import pytest
from inline_snapshot import external

from typ_tables import TypTable, locators, style

MISSING_GROUP_HEADING = "[#table.cell(colspan: 2, stroke: (bottom: 1pt))[]]"


def _polars_none() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "group": [None, "b", None, "a"],
            "row": ["r1", "r2", "r3", "r4"],
            "count": [10, 73, 3, 477],
        }
    )


def _polars_float_nan() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "group": [float("nan"), 2.0, float("nan"), 1.0],
            "row": ["r1", "r2", "r3", "r4"],
            "count": [10, 73, 3, 477],
        }
    )


def _polars_nullable_int() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "group": [None, 2, None, 1],
            "row": ["r1", "r2", "r3", "r4"],
            "count": [10, 73, 3, 477],
        }
    )


def _pandas_object_mixed_missing() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "group": [None, "b", np.nan, "a"],
            "row": ["r1", "r2", "r3", "r4"],
            "count": [10, 73, 3, 477],
        }
    )


def _pandas_float_nan() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "group": [np.nan, 2.0, np.nan, 1.0],
            "row": ["r1", "r2", "r3", "r4"],
            "count": [10, 73, 3, 477],
        }
    )


def _pandas_nullable_string() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "group": pd.Series([pd.NA, "b", pd.NA, "a"], dtype="string"),
            "row": ["r1", "r2", "r3", "r4"],
            "count": [10, 73, 3, 477],
        }
    )


def _pandas_nullable_int() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "group": pd.Series([pd.NA, 2, pd.NA, 1], dtype="Int64"),
            "row": ["r1", "r2", "r3", "r4"],
            "count": [10, 73, 3, 477],
        }
    )


def _pandas_categorical() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "group": pd.Categorical([None, "b", None, "a"]),
            "row": ["r1", "r2", "r3", "r4"],
            "count": [10, 73, 3, 477],
        }
    )


MISSING_GROUP_CASES = [
    pytest.param(_polars_none, id="polars-none"),
    pytest.param(_polars_float_nan, id="polars-float-nan"),
    pytest.param(_pandas_object_mixed_missing, id="pandas-object-mixed-missing"),
    pytest.param(_pandas_float_nan, id="pandas-float-nan"),
    pytest.param(_pandas_nullable_string, id="pandas-nullable-string"),
    pytest.param(_pandas_nullable_int, id="pandas-nullable-int"),
    pytest.param(_pandas_categorical, id="pandas-categorical"),
]


class TestMissingGroup:
    @pytest.mark.parametrize("frame_factory", MISSING_GROUP_CASES)
    def test_missing_group_is_last_with_empty_heading(self, table_check, frame_factory) -> None:
        result = TypTable(frame_factory(), rowname_col="row", groupname_col="group").to_typst()

        assert result.count(MISSING_GROUP_HEADING) == 1
        assert result.index("[r2]") < result.index("[r4]") < result.index(MISSING_GROUP_HEADING)
        assert result.index(MISSING_GROUP_HEADING) < result.index("[r1]") < result.index("[r3]")

        warnings = table_check(result)

        assert len(warnings) == 0

    @pytest.mark.parametrize(
        ("polars_factory", "pandas_factory"),
        [
            pytest.param(
                _polars_none,
                _pandas_object_mixed_missing,
                id="string-object-mixed",
            ),
            pytest.param(_polars_none, _pandas_nullable_string, id="string-nullable"),
            pytest.param(_polars_none, _pandas_categorical, id="string-categorical"),
            pytest.param(_polars_float_nan, _pandas_float_nan, id="float-nan"),
            pytest.param(
                _polars_nullable_int,
                _pandas_nullable_int,
                id="nullable-int",
            ),
        ],
    )
    def test_missing_group_pandas_polars_parity(
        self, table_check, polars_factory, pandas_factory
    ) -> None:
        polars_result = TypTable(
            polars_factory(), rowname_col="row", groupname_col="group"
        ).to_typst()
        pandas_result = TypTable(
            pandas_factory(), rowname_col="row", groupname_col="group"
        ).to_typst()

        assert pandas_result == polars_result

        warnings = table_check(pandas_result)

        assert len(warnings) == 0

    def test_missing_group_snapshot(self, table_check) -> None:
        df = pl.DataFrame(
            {
                "group": ["b", None, "a", None],
                "fruit": ["apple", "pear", "banana", "kiwi"],
                "count": [10, 73, 3, 477],
            }
        )
        result = TypTable(df, rowname_col="fruit", groupname_col="group").to_typst()

        assert result == external("uuid:26accd2a-b311-4cfa-9cc1-4aa5395036bc.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    @pytest.mark.parametrize(
        "frame_factory",
        [
            pytest.param(
                lambda: pd.DataFrame(
                    {
                        "group": [1.0, np.nan, 2.0],
                        "row": ["r1", "r2", "r3"],
                        "count": [10, 73, 3],
                    }
                ),
                id="pandas-float",
            ),
            pytest.param(
                lambda: pd.DataFrame(
                    {
                        "group": pd.Series([1, pd.NA, 2], dtype="Int64"),
                        "row": ["r1", "r2", "r3"],
                        "count": [10, 73, 3],
                    }
                ),
                id="pandas-nullable-int",
            ),
            pytest.param(
                lambda: pl.DataFrame(
                    {
                        "group": [1.0, None, 2.0],
                        "row": ["r1", "r2", "r3"],
                        "count": [10, 73, 3],
                    }
                ),
                id="polars-null",
            ),
        ],
    )
    def test_formatted_missing_group_heading_stays_empty(self, table_check, frame_factory) -> None:
        result = (
            TypTable(frame_factory(), rowname_col="row", groupname_col="group")
            .fmt_number(columns="group", decimals=1)
            .to_typst()
        )

        assert result.count(MISSING_GROUP_HEADING) == 1
        assert result.count("colspan: 2") == 3

        warnings = table_check(result)

        assert len(warnings) == 0

    @pytest.mark.parametrize("backend", ["polars", "pandas"])
    def test_sub_missing_group_cell_does_not_replace_empty_heading(
        self, table_check, backend
    ) -> None:
        df = pl.DataFrame(
            {
                "group": ["a", None],
                "row": ["r1", "r2"],
                "count": [1, 2],
            }
        )
        native = df if backend == "polars" else df.to_pandas()

        result = (
            TypTable(native, rowname_col="row", groupname_col="group")
            .sub_missing(columns="group", missing_text="<NA>")
            .to_typst()
        )

        assert result.count(MISSING_GROUP_HEADING) == 1
        assert result.count("colspan: 2") == 2

        warnings = table_check(result)

        assert len(warnings) == 0

    @pytest.mark.parametrize(
        "frame_factory",
        [
            pytest.param(_polars_none, id="polars-none"),
            pytest.param(_pandas_object_mixed_missing, id="pandas-object-mixed-missing"),
            pytest.param(_pandas_nullable_string, id="pandas-nullable-string"),
            pytest.param(_pandas_categorical, id="pandas-categorical"),
        ],
    )
    def test_style_missing_row_group(self, table_check, frame_factory) -> None:
        result = (
            TypTable(frame_factory(), rowname_col="row", groupname_col="group")
            .tab_style(
                locator=locators.LocRowGroup(group=[None]),
                text=style.TextStyle(fill="red"),
            )
            .to_typst()
        )

        assert result.count("fill: red") == 1
        assert "[#table.cell(colspan: 2, stroke: (bottom: 1pt))[#text(fill: red)[]]]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_style_all_row_groups_with_multiple_missing_values(self, table_check) -> None:
        result = (
            TypTable(
                _pandas_object_mixed_missing(),
                rowname_col="row",
                groupname_col="group",
            )
            .tab_style(
                locator=locators.LocRowGroup(),
                text=style.TextStyle(fill="red"),
            )
            .to_typst()
        )

        assert result.count("#text(fill: red)") == 3
        assert "#text(fill: red)[]" in result
        assert "#text(fill: red)[b]" in result
        assert "#text(fill: red)[a]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

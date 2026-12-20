"""Tests for mixed fraction formatting with fmt_fraction."""

import numpy as np
import pandas as pd
import polars as pl
import pytest
from inline_snapshot import external

from typ_tables import TypTable
from typ_tables._formats import _coerce_value_to_numeric, _numeric


class TestFractionFormatting:
    @pytest.mark.parametrize(
        ("args", "result"),
        [
            ({}, external("uuid:default-fraction.typ")),
            ({"rows": [0, 2]}, external("uuid:just-some-rows-fraction.typ")),
            ({"accuracy": "med"}, external("uuid:med-accuracy-fraction.typ")),
            ({"accuracy": "high"}, external("uuid:high-accuracy-fraction.typ")),
            ({"accuracy": 8}, external("uuid:fixed-denominator-fraction.typ")),
            (
                {"accuracy": 4, "simplify": False},
                external("uuid:no-simplify-fraction.typ"),
            ),
            ({"layout": "diagonal"}, external("uuid:diagonal-fraction.typ")),
            ({"use_seps": False}, external("uuid:no-separators-fraction.typ")),
            ({"pattern": "{x} cups"}, external("uuid:pattern-fraction.typ")),
            ({"sep_mark": "."}, external("uuid:separator-mark-fraction.typ")),
        ],
        ids=[
            "default",
            "just-some-rows",
            "med-accuracy",
            "high-accuracy",
            "fixed-denominator",
            "no-simplify",
            "diagonal",
            "no-separators",
            "pattern",
            "separator-mark",
        ],
    )
    def test_fmt_fraction(self, table_check, args, result):
        df = pl.DataFrame(
            {
                "float": [
                    0.5,
                    1.25,
                    3.75,
                    3.14159,
                    0.0,
                    5.0,
                    -1.5,
                    -0.25,
                    0.999,
                    -0.999,
                    0.001,
                    -0.001,
                    1000000.5,
                    None,
                    float("NaN"),
                    float("inf"),
                    float("-inf"),
                ],
                "integer": [
                    -3,
                    0,
                    2,
                    1,
                    250,
                    10,
                    -5,
                    7,
                    1234,
                    -1234,
                    100000,
                    7,
                    1000000,
                    None,
                    None,
                    None,
                    None,
                ],
            }
        )

        table = TypTable(df).fmt_fraction(**args)
        typst_table = table.to_typst()

        assert typst_table == result

        warnings = table_check(typst_table)

        assert len(warnings) == 0

    def test_fmt_fraction_diagonal_markup(self, table_check):
        df = pl.DataFrame({"x": [1.5, -0.25, 2.0, 0.0]})

        result = TypTable(df).fmt_fraction(columns="x", layout="diagonal").to_typst()

        assert "[1 #super[1]\u2044#sub[2]]" in result
        assert "[-#super[1]\u2044#sub[4]]" in result
        assert "[2]" in result
        assert "[0]" in result
        assert len(table_check(result)) == 0


class TestFractionRules:
    @pytest.mark.parametrize(
        ("value", "args", "expected"),
        [
            (0.5, {}, "1/2"),
            (0.25, {"accuracy": 2}, "1/2"),
            (-0.25, {"accuracy": 2}, "-1/2"),
            (0.125, {"accuracy": 4}, "1/4"),
            (-0.125, {"accuracy": 4}, "-1/4"),
            (0.999, {}, "1"),
            (-0.999, {}, "-1"),
            (0.001, {}, "0"),
            (-0.001, {}, "0"),
            (0.75, {}, "3/4"),
            (-0.75, {}, "-3/4"),
            (2.5, {}, "2 1/2"),
            (-2.5, {}, "-2 1/2"),
            (1234.5, {"min_sep_threshold": 2}, "1234 1/2"),
            (12345.5, {"min_sep_threshold": 2}, "12,345 1/2"),
            (0.00025, {"accuracy": 2000}, "1/2000"),
            (-0.00025, {"accuracy": 2000}, "-1/2000"),
            (0.1666, {"accuracy": 3}, "0"),
            (-0.1666, {"accuracy": 3}, "0"),
        ],
        ids=[
            "half",
            "positive-half-away",
            "negative-half-away",
            "positive-quarter",
            "negative-quarter",
            "round-up-whole",
            "round-up-negative-whole",
            "round-down-zero",
            "negative-round-down-zero",
            "three-quarters",
            "negative-three-quarters",
            "positive-mixed",
            "negative-mixed",
            "threshold-two-unseparated",
            "threshold-two-separated",
            "fixed-double-rounding-positive-half",
            "fixed-double-rounding-negative-half",
            "fixed-double-rounding-positive-midpoint",
            "fixed-double-rounding-negative-midpoint",
        ],
    )
    def test_fraction_rules(self, table_check, value, args, expected):
        df = pl.DataFrame({"x": [value]})

        result = TypTable(df).fmt_fraction(columns="x", **args).to_typst()

        assert f"[{expected}]" in result
        assert len(table_check(result)) == 0

    @pytest.mark.parametrize(
        ("values", "dtype", "expected"),
        [
            ([-3, 0, 2], "int64", ["-3", "0", "2"]),
            ([1, 250], "uint8", ["1", "250"]),
            ([1.5, -0.25], "float32", ["1 1/2", "-1/4"]),
            ([1, -2], "Int64", ["1", "-2"]),
        ],
    )
    def test_pandas_dtypes(self, table_check, values, dtype, expected):
        df = pd.DataFrame({"x": pd.Series(values, dtype=dtype)})

        result = TypTable(df).fmt_fraction(columns="x").to_typst()

        expected_cells = [f"[#table.cell(stroke: (bottom: 0.6pt))[{value}]]" for value in expected]
        assert all(cell in result for cell in expected_cells)
        assert len(table_check(result)) == 0

    def test_pandas_object_float32_scalars(self, table_check):
        df = pd.DataFrame({"x": pd.Series([np.float32(1.5), np.float32(-0.25)], dtype=object)})

        result = TypTable(df).fmt_fraction(columns="x").to_typst()

        assert "[1 1/2]" in result
        assert "[-1/4]" in result
        assert len(table_check(result)) == 0

    def test_coerce_numpy_scalars(self):
        assert _coerce_value_to_numeric(np.int64(2)) == 2
        assert _coerce_value_to_numeric(np.float32(1.5)) == 1.5
        assert _coerce_value_to_numeric("not a number") == "not a number"
        assert _coerce_value_to_numeric(value=True) == "True"
        assert _coerce_value_to_numeric(value=False) == "False"
        assert _coerce_value_to_numeric(value=np.True_) == "True"

    def test_round_rhu_negative_to_zero(self):
        assert _numeric.round_rhu(-0.0001, 0) == 0
        assert _numeric.round_rhu(2.5, 0) == 3
        assert _numeric.round_rhu(-2.5, 0) == -3

    def test_non_numeric_strings_are_ignored(self, table_check):
        df = pl.DataFrame({"x": ["stuff", "1.5"]})

        result = TypTable(df).fmt_fraction(columns="x").to_typst()

        assert "[stuff]" in result
        assert "[1 1/2]" in result
        assert len(table_check(result)) == 0


class TestFractionLocale:
    @pytest.mark.parametrize(
        ("locale", "value", "expected"),
        [
            ("en-US", 1234.5, "1,234 1/2"),
            ("de-DE", 1234.5, "1.234 1/2"),
            ("fr-FR", 1234.5, "1\u202f234 1/2"),
            ("en-IN", 1234567.5, "12,34,567 1/2"),
        ],
        ids=["en-us", "de-de", "fr-fr", "en-in"],
    )
    def test_locale_separators(self, table_check, locale, value, expected):
        df = pl.DataFrame({"x": [value]})

        result = TypTable(df).fmt_fraction(columns="x", locale=locale).to_typst()

        assert f"[{expected}]" in result
        assert len(table_check(result)) == 0

    def test_table_locale_and_explicit_sep_mark(self, table_check):
        df = pl.DataFrame({"x": [1234.5]})

        result = TypTable(df, locale="de-DE").fmt_fraction(columns="x").to_typst()

        assert "[1.234 1/2]" in result
        assert len(table_check(result)) == 0

        result = TypTable(df).fmt_fraction(columns="x", sep_mark="_").to_typst()

        assert "[1_234 1/2]" in result
        assert len(table_check(result)) == 0


class TestFractionValidation:
    @pytest.mark.parametrize("accuracy", ["ultra", "", 0, -1, 1.5, True])
    def test_invalid_accuracy(self, accuracy):
        df = pl.DataFrame({"x": [0.5]})
        table = TypTable(df)

        with pytest.raises(ValueError, match="accuracy must be"):
            table.fmt_fraction(columns="x", accuracy=accuracy)

    def test_invalid_layout(self):
        df = pl.DataFrame({"x": [0.5]})
        table = TypTable(df)

        with pytest.raises(ValueError, match="layout must be"):
            table.fmt_fraction(columns="x", layout="stacked")  # pyrefly: ignore [bad-argument-type]

    def test_invalid_min_sep_threshold(self):
        df = pl.DataFrame({"x": [0.5]})
        table = TypTable(df)

        with pytest.raises(ValueError, match="must be an integer of 1 or more"):
            table.fmt_fraction(columns="x", min_sep_threshold=0)

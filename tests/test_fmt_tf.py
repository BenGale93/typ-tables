"""Tests for boolean formatting with fmt_tf."""

import numpy as np
import pandas as pd
import polars as pl
import pytest
from inline_snapshot import external

from typ_tables import TypTable
from typ_tables._escape import formatted
from typ_tables._formats import Tf


@pytest.mark.parametrize(
    ("args", "result"),
    [
        ({}, external("uuid:default-tf.typ")),
        ({"rows": [0]}, external("uuid:just-top-row-tf.typ")),
        ({"tf_style": "yes-no"}, external("uuid:yes-no-style.typ")),
        ({"tf_style": "up-down"}, external("uuid:up-down-style.typ")),
        ({"tf_style": "check-mark"}, external("uuid:check-mark-style.typ")),
        ({"tf_style": "circles"}, external("uuid:circles-style.typ")),
        ({"tf_style": "squares"}, external("uuid:squares-style.typ")),
        ({"tf_style": "diamonds"}, external("uuid:diamonds-style.typ")),
        ({"tf_style": "arrows"}, external("uuid:arrows-style.typ")),
        ({"tf_style": "triangles"}, external("uuid:triangles-style.typ")),
        ({"tf_style": "triangles-lr"}, external("uuid:triangles-lr-style.typ")),
        ({"pattern": "[{x}]"}, external("uuid:pattern-tf.typ")),
        ({"true_val": "Y", "false_val": "N"}, external("uuid:custom-values.typ")),
        ({"na_val": "N/A"}, external("uuid:na-value.typ")),
        (
            {"true_val": "Y", "false_val": "N", "na_val": "N/A"},
            external("uuid:custom-all-values.typ"),
        ),
    ],
    ids=[
        "default",
        "just-top-row",
        "yes-no-style",
        "up-down-style",
        "check-mark-style",
        "circles-style",
        "squares-style",
        "diamonds-style",
        "arrows-style",
        "triangles-style",
        "triangles-lr-style",
        "pattern",
        "custom-values",
        "na-value",
        "custom-all-values",
    ],
)
def test_fmt_tf(table_check, args, result):
    """Test fmt_tf with various configurations."""
    df = pl.DataFrame(
        {
            "bool": [True, False, True, False, None],
            "other": [1, 2, 3, 4, 5],
        }
    )

    table = TypTable(df).fmt_tf(columns="bool", **args)
    typst_table = table.to_typst()

    assert typst_table == result

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_fmt_tf_multiple_columns(table_check):
    """Test fmt_tf with multiple boolean columns."""
    df = pl.DataFrame(
        {
            "bool1": [True, False, True],
            "bool2": [False, True, False],
            "other": [1, 2, 3],
        }
    )

    table = TypTable(df).fmt_tf(columns=["bool1", "bool2"], tf_style="yes-no")
    typst_table = table.to_typst()

    assert typst_table == external("uuid:multiple-columns-tf.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_fmt_tf_all_boolean_columns(table_check):
    """Test fmt_tf on all boolean columns."""
    df = pl.DataFrame(
        {
            "bool1": [True, False, True],
            "bool2": [False, True, False],
            "bool3": [True, True, False],
        }
    )

    table = TypTable(df).fmt_tf(tf_style="arrows")
    typst_table = table.to_typst()

    assert typst_table == external("uuid:all-boolean-columns-tf.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_fmt_tf_non_boolean_values_unchanged(table_check):
    """Test that fmt_tf leaves non-boolean values unchanged."""
    df = pl.DataFrame({"value": ["hello", "world", None]})

    result = (
        TypTable(df)
        .fmt_tf(columns="value", tf_style="yes-no", pattern="Value: {x}", na_val="NA")
        .to_typst()
    )

    assert "[hello]" in result
    assert "[world]" in result
    assert "[NA]" in result
    assert "Value:" not in result
    assert len(table_check(result)) == 0


def test_fmt_tf_mixed_values_only_formats_booleans(table_check):
    """Test fmt_tf format booleans in a mixed object column and leave other values alone."""
    df = pd.DataFrame({"value": pd.Series([True, False, "hello", 10, None], dtype=object)})

    result = (
        TypTable(df)
        .fmt_tf(columns="value", tf_style="yes-no", pattern="Value: {x}", na_val="NA")
        .to_typst()
    )

    assert "Value: yes" in result
    assert "Value: no" in result
    assert "[hello]" in result
    assert "Value: hello" not in result
    assert "[10]" in result
    assert "Value: 10" not in result
    assert "[NA]" in result
    assert "Value: NA" not in result
    assert len(table_check(result)) == 0


def test_fmt_tf_value_leaves_non_boolean_unchanged():
    """Test Tf.fmt_value returns non-boolean values as strings without applying pattern."""
    formatter = Tf(pattern="[{x}]")

    assert formatter.fmt_value("hello", None) == "hello"
    assert formatter.fmt_value(10, None) == "10"


def test_fmt_tf_invalid_tf_style():
    """Test that invalid tf_style raises ValueError."""
    df = pl.DataFrame(
        {
            "bool": [True, False],
        }
    )

    table = TypTable(df).fmt_tf(columns="bool", tf_style="invalid-style")  # type: ignore [bad-argument-type]

    with pytest.raises(ValueError, match="Invalid `tf_style`"):
        table.to_typst()


def test_fmt_tf_invalid_tf_style_with_non_boolean_values():
    """Test that invalid tf_style still raises when no values are booleans."""
    df = pl.DataFrame({"value": ["hello"]})

    table = TypTable(df).fmt_tf(columns="value", tf_style="invalid-style")  # type: ignore [bad-argument-type]

    with pytest.raises(ValueError, match="Invalid `tf_style`"):
        table.to_typst()


def test_fmt_tf_none_without_na_val(table_check):
    """Test that None values without na_val are handled correctly."""
    df = pl.DataFrame(
        {
            "bool": [True, False, None],
        }
    )

    table = TypTable(df).fmt_tf(columns="bool")
    typst_table = table.to_typst()

    assert typst_table == external("uuid:none-without-na-val.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_fmt_tf_pattern_with_na_val(table_check):
    """Test fmt_tf with pattern and na_val."""
    df = pl.DataFrame(
        {
            "bool": [True, False, None],
        }
    )

    table = TypTable(df).fmt_tf(columns="bool", tf_style="yes-no", pattern="[{x}]", na_val="?")
    typst_table = table.to_typst()

    assert typst_table == external("uuid:pattern-with-na-val.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_fmt_tf_override_true_only(table_check):
    """Test fmt_tf with only true_val override."""
    df = pl.DataFrame(
        {
            "bool": [True, False, True],
        }
    )

    table = TypTable(df).fmt_tf(columns="bool", true_val="PASS")
    typst_table = table.to_typst()

    assert typst_table == external("uuid:override-true-only.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_fmt_tf_pandas_nullable_boolean(table_check):
    """Test fmt_tf on nullable pandas boolean columns with missing values."""
    df = pd.DataFrame({"bool": pd.Series([True, False, None], dtype="boolean")})

    result = TypTable(df).fmt_tf(columns="bool", tf_style="yes-no", na_val="NA").to_typst()

    assert "[yes]" in result
    assert "[no]" in result
    assert "[NA]" in result
    assert len(table_check(result)) == 0


def test_fmt_tf_numpy_boolean_scalars(table_check):
    """Test fmt_tf accepts NumPy boolean scalars in object columns."""
    df = pd.DataFrame(
        {
            "bool": pd.Series(
                [np.True_, np.False_, np.nan],
                dtype=object,
            )
        }
    )

    result = TypTable(df).fmt_tf(columns="bool", tf_style="yes-no", na_val="NA").to_typst()

    assert "[yes]" in result
    assert "[no]" in result
    assert "[NA]" in result
    assert len(table_check(result)) == 0


def test_fmt_tf_value_accepts_numpy_bool():
    """Test Tf.fmt_value directly accepts NumPy boolean scalars."""
    formatter = Tf()

    assert formatter.fmt_value(np.True_, None) == formatted("true")
    assert formatter.fmt_value(np.False_, None) == formatted("false")


def test_fmt_tf_override_false_only(table_check):
    """Test fmt_tf with only false_val override."""
    df = pl.DataFrame(
        {
            "bool": [True, False, True],
        }
    )

    table = TypTable(df).fmt_tf(columns="bool", false_val="FAIL")
    typst_table = table.to_typst()

    assert typst_table == external("uuid:override-false-only.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0

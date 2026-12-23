from decimal import Decimal

import numpy as np
import pandas as pd
import polars as pl
import pytest
from inline_snapshot import external
from narwhals import selectors as ncs

from typ_tables import TypTable
from typ_tables._formats._numeric import (
    format_number_fixed_decimals,
    format_number_n_sigfig,
    insert_group_seps,
    rounds_to_zero,
    scale_value,
    value_to_engineering_notation,
    value_to_scientific_notation,
)


class TestSubMissing:
    def test_to_typst_string_int_float_with_missing(self, table_check, basic_data) -> None:
        table = TypTable(basic_data).sub_missing(missing_text="Missing")
        result = table.to_typst()

        assert result == external("uuid:e8d0edad-ae47-441a-940a-82555cbed295.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_to_typst_missing_two_variants(self, table_check, basic_data) -> None:
        table = (
            TypTable(basic_data)
            .sub_missing(missing_text="Missing", columns=ncs.numeric())
            .sub_missing(missing_text="-", columns="string")
        )
        result = table.to_typst()

        assert result == external("uuid:6ca1530f-c719-4a20-becf-0fb230fe14ec.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_to_typst_format_float_with_missing(self, table_check, basic_data) -> None:
        table = TypTable(basic_data).fmt_number().sub_missing(missing_text="Missing")
        result = table.to_typst()

        assert result == external("uuid:f7450830-7a1b-440f-bc59-221a534372a5.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

        from_pandas_table = (
            TypTable(basic_data.to_pandas()).fmt_number().sub_missing(missing_text="Missing")
        )
        pandas_result = from_pandas_table.to_typst()

        assert pandas_result == external("uuid:4e42ced7-d53a-44bc-b9e2-266b334abed2.typ")

        warnings = table_check(pandas_result)

        assert len(warnings) == 0

    def test_to_typst_string_containing_nan_is_not_replaced(self, table_check) -> None:
        # `"financial"` and `"banana"` contain `"nan"` as a substring but are not missing.
        df = pl.DataFrame({"s": ["financial", "banana", "nan", "hello"]})
        table = TypTable(df).sub_missing(columns="s", missing_text="<MISSING>")
        result = table.to_typst()

        assert "[financial]" in result
        assert "[banana]" in result
        assert "[hello]" in result

        assert result.count(r"[\<MISSING\>]") == 1

        warnings = table_check(result)

        assert len(warnings) == 0


class TestPandasMissingValues:
    empty_cell = "[#table.cell(stroke: (bottom: 0.6pt))[]]"

    @pytest.mark.parametrize("rows", [None, [0]], ids=["all-rows", "first-row"])
    def test_object_string_nan_with_numeric_formatter(self, table_check, rows) -> None:
        df = pd.DataFrame({"a": pd.Series(["1.567", np.nan], dtype=object)})

        result = TypTable(df).fmt_number(columns="a", rows=rows, decimals=1).to_typst()

        assert "[1.6]" in result
        assert "[nan]" not in result
        assert result.count(self.empty_cell) == 1
        assert len(table_check(result)) == 0

    def test_object_string_nan_with_date_formatter(self, table_check) -> None:
        df = pd.DataFrame({"a": pd.Series(["2020-01-01", np.nan], dtype=object)})

        result = TypTable(df).fmt_date(columns="a").to_typst()

        assert "[2020-01-01]" in result
        assert "[nan]" not in result
        assert result.count(self.empty_cell) == 1
        assert len(table_check(result)) == 0

    @pytest.mark.parametrize(
        ("values", "dtype"),
        [
            ([1, None], "Int64"),
            ([1.5, None], "Float64"),
            ([True, None], "boolean"),
            (["x", None], "string"),
            (["x", None], "category"),
        ],
        ids=["int", "float", "boolean", "string", "category"],
    )
    def test_pandas_nullable_missing_with_sub_missing(self, table_check, values, dtype) -> None:
        df = pd.DataFrame({"a": pd.Series(values, dtype=dtype)})

        result = TypTable(df).sub_missing(missing_text="Missing").to_typst()

        assert "[Missing]" in result
        assert r"\<NA\>" not in result
        assert "[None]" not in result
        assert "[nan]" not in result
        assert result.count("[Missing]") == 1
        assert len(table_check(result)) == 0

    def test_object_string_nan_formatted_then_sub_missing(self, table_check) -> None:
        df = pd.DataFrame({"a": pd.Series(["1.567", np.nan], dtype=object)})

        result = (
            TypTable(df)
            .fmt_number(columns="a", decimals=1)
            .sub_missing(missing_text="Missing")
            .to_typst()
        )

        assert "[1.6]" in result
        assert "[Missing]" in result
        assert "[nan]" not in result
        assert len(table_check(result)) == 0


class TestNumpyScalars:
    def test_numpy_integer_and_float32_scalars_in_numeric_formatters(self, table_check) -> None:
        df = pd.DataFrame(
            {
                "int": pd.Series([np.int64(1234), np.int32(-5)], dtype=object),
                "float": pd.Series([np.float32(1.567), np.float32(2.5)], dtype=object),
            }
        )

        result = (
            TypTable(df)
            .fmt_integer(columns="int")
            .fmt_number(columns="float", decimals=1)
            .to_typst()
        )

        assert "[1,234]" in result
        assert "[-5]" in result
        assert "[1.6]" in result
        assert "[2.5]" in result
        assert len(table_check(result)) == 0


class TestColumnIndex:
    def test_fmt_number_by_column_index(self, table_check, column_selector_data) -> None:
        table = TypTable(column_selector_data).fmt_number(columns=2)
        result = table.to_typst()

        assert "1,200.50" in result
        # Only the selected column is formatted.
        assert "0.42" in result
        assert "105" in result

        warnings = table_check(result)

        assert len(warnings) == 0


class TestRowIndex:
    def test_fmt_number_by_negative_row_index(self, table_check, column_selector_data) -> None:
        table = TypTable(column_selector_data).fmt_number(columns="revenue", rows=-1, decimals=0)
        result = table.to_typst()

        # Only the last row's `revenue` is formatted.
        assert "[1,432]" in result
        assert "[1200.5]" in result
        assert "[950.0]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

    @pytest.mark.parametrize("backend", ["polars", "pandas"])
    def test_fmt_number_by_bool_row_mask(self, table_check, column_selector_data, backend) -> None:
        df = column_selector_data if backend == "polars" else column_selector_data.to_pandas()
        table = TypTable(df).fmt_number(columns="revenue", rows=[True, False, True], decimals=0)
        result = table.to_typst()

        # Only rows 0 and 2 have their `revenue` formatted.
        assert "[1,200]" in result
        assert "[950.0]" in result
        assert "[1,432]" in result

        warnings = table_check(result)

        assert len(warnings) == 0


class TestFString:
    def test_add_text(self, table_check):
        df = pl.DataFrame(
            {
                "string": ["a", "b", "c", None],
                "int": [10, 10000, 1000000, None],
            }
        )

        table = TypTable(df).fmt(f_string="^{}*", columns="string")
        result = table.to_typst()

        assert result == external("uuid:38194acd-2a5c-49dc-950b-86b6defddd49.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_add_text_twice(self, table_check):
        df = pl.DataFrame(
            {
                "string": ["a", "b", "c", None],
                "int": [10, 10000, 1000000, None],
            }
        )

        table = TypTable(df).fmt(f_string="^{}*", columns="string").fmt(f_string="_{}_")
        result = table.to_typst()

        assert result == external("uuid:ca688b19-cd8a-442a-9fcc-94b32eff3b79.typ")

        warnings = table_check(result)

        assert len(warnings) == 0


@pytest.mark.parametrize(
    ("args", "result"),
    [
        ({}, external("uuid:default-numeric.typ")),
        ({"rows": [0]}, external("uuid:just-top-row.typ")),
        ({"decimals": 5}, external("uuid:five-decimals.typ")),
        ({"n_sigfig": 3}, external("uuid:three-sigfig.typ")),
        ({"drop_trailing_zeros": True}, external("uuid:drop-trailing-zeros.typ")),
        (
            {"decimals": 0, "drop_trailing_zeros": True},
            external("uuid:decimals-0-drop-trailing-zeros.typ"),
        ),
        (
            {"drop_trailing_dec_mark": False, "decimals": 0},
            external("uuid:drop-trailing-dec-mark.typ"),
        ),
        ({"use_seps": False}, external("uuid:no-separators.typ")),
        ({"accounting": True}, external("uuid:accounting-floats.typ")),
        ({"scale_by": 10}, external("uuid:scale-by-ten.typ")),
        ({"compact": True}, external("uuid:compact-numbers.typ")),
        ({"pattern": "${x}"}, external("uuid:dollar-pattern.typ")),
        ({"dec_mark": ",", "sep_mark": "."}, external("uuid:use-different-marks.typ")),
        ({"force_sign": True}, external("uuid:force-sign-symbol.typ")),
        ({"compact": True, "n_sigfig": 3}, external("uuid:compact-sigfigs.typ")),
        ({"use_seps": False, "n_sigfig": 3}, external("uuid:no-seps-sigfigs.typ")),
    ],
    ids=[
        "default",
        "just-top-row",
        "five-decimals",
        "three-sigfig",
        "drop-trailing-zeros",
        "decimals-0-drop-trailing-zeros",
        "drop-trailing-dec-mark",
        "no-separators",
        "accounting",
        "scale-by-ten",
        "compact",
        "dollar-pattern",
        "different-marks",
        "force-sign",
        "compact-sigfigs",
        "no-seps-sigfigs",
    ],
)
def test_numeric(table_check, args, result):
    df = pl.DataFrame(
        {
            "float": [
                0.0,
                100.0000001,
                1.3572354,
                1.0,
                10000000,
                1e20,
                0.0005009,
                None,
                -10.0000001,
                -1.3572354,
                -1.0,
                -10000000,
                float("NaN"),
                float("inf"),
                float("-inf"),
            ],
            "integer": [
                0,
                100,
                1,
                113525,
                10000000,
                100000000000000000,
                993383853,
                None,
                -10,
                -1,
                -0,
                -10000000,
                -868238,
                -342523532,
                None,
            ],
        }
    )

    table = TypTable(df).fmt_number(**args)
    typst_table = table.to_typst()

    assert typst_table == result

    warnings = table_check(typst_table)

    assert len(warnings) == 0


class TestNumericHelpers:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("0", True),
            ("0.00", True),
            ("-0.00", True),
            ("-0", True),
            ("0E0", True),
            ("10.00", False),
            ("0.01", False),
            ("nan", False),
            ("inf", False),
            ("-inf", False),
            ("", False),
        ],
    )
    def test_rounds_to_zero(self, value, expected):
        assert rounds_to_zero(value) is expected

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (0.0, "0"),
            (10.0, "10"),
            (100.0, "100"),
            (1000.0, "1,000"),
            (-100.0, "-100"),
            (-1000.0, "-1,000"),
        ],
    )
    def test_fixed_decimals_zero_with_drop_trailing_zeros_keeps_integer_zeros(
        self, value, expected
    ):
        result = format_number_fixed_decimals(value, decimals=0, drop_trailing_zeros=True)

        assert result == expected

    @pytest.mark.parametrize(
        ("value", "decimals", "expected"),
        [
            (1.20, 2, "1.2"),
            (1.00, 2, "1."),
            (100.00, 2, "100."),
            (1000.50, 2, "1,000.5"),
        ],
    )
    def test_fixed_decimals_drop_trailing_zeros_only_strips_fraction(
        self, value, decimals, expected
    ):
        result = format_number_fixed_decimals(value, decimals=decimals, drop_trailing_zeros=True)

        assert result == expected

    @pytest.mark.parametrize(
        ("integer_part", "min_sep_threshold", "expected"),
        [
            ("123", 1, "123"),
            ("1234", 1, "1,234"),
            ("12345", 1, "12,345"),
            ("123456", 1, "123,456"),
            ("1234", 2, "1234"),
            ("12345", 2, "12,345"),
            ("12345", 3, "12345"),
            ("123456", 3, "123,456"),
        ],
    )
    def test_insert_group_seps_boundaries(self, integer_part, min_sep_threshold, expected):
        assert insert_group_seps(integer_part, ",", min_sep_threshold=min_sep_threshold) == expected

    def test_insert_group_seps_group_sizes_and_overrides(self):
        assert insert_group_seps("123", ",", group_sizes=(3, 2)) == "123"
        assert insert_group_seps("1234", ",", group_sizes=(3, 2)) == "1,234"
        assert insert_group_seps("12345", ",", group_sizes=(3, 2)) == "12,345"
        assert insert_group_seps("123456", ",", group_sizes=(3, 2)) == "1,23,456"
        assert insert_group_seps("1234567", ",", group_sizes=(3, 2)) == "12,34,567"
        assert insert_group_seps("1234", ",", group_sizes=()) == "1234"
        assert insert_group_seps("1234567", ",", use_seps=False) == "1234567"
        assert (
            insert_group_seps(
                "1234567", ",", use_seps=False, min_sep_threshold=0, group_sizes=(3, 2)
            )
            == "1234567"
        )

    def test_grouping_configuration_applies_to_both_number_paths(self):
        assert format_number_fixed_decimals(1234567, decimals=0, group_sizes=(3, 2)) == "12,34,567"
        assert format_number_n_sigfig(1234567, n_sigfig=7, group_sizes=(3, 2)) == "12,34,567"
        assert format_number_fixed_decimals(1234567, decimals=0, group_sizes=()) == "1234567"
        assert format_number_n_sigfig(1234567, n_sigfig=7, group_sizes=()) == "1234567"
        assert (
            format_number_fixed_decimals(1234567, decimals=0, use_seps=False, group_sizes=(3, 2))
            == "1234567"
        )
        assert (
            format_number_n_sigfig(1234567, n_sigfig=7, use_seps=False, group_sizes=(3, 2))
            == "1234567"
        )


class TestSignificantDigitPrecision:
    @pytest.mark.parametrize(
        ("value", "n_sigfig", "expected"),
        [
            (32.85, 3, "32.9"),
            (-79.65, 3, "-79.7"),
            (3.45, 2, "3.5"),
            (1e-307, 3, "0." + "0" * 306 + "100"),
            (-1e-307, 3, "-0." + "0" * 306 + "100"),
            (1e-310, 2, "0." + "0" * 309 + "10"),
            (5e-324, 1, "0." + "0" * 323 + "5"),
            (999.9999999999999, 3, "1,000"),
        ],
    )
    def test_format_number_n_sigfig_rounds_stored_value(self, value, n_sigfig, expected):
        assert format_number_n_sigfig(value, n_sigfig=n_sigfig) == expected

    def test_format_number_n_sigfig_large_finite_value(self):
        result = format_number_n_sigfig(1e308, n_sigfig=3, use_seps=False)

        assert result == "1" + "0" * 308

    @pytest.mark.parametrize(
        ("value", "n_sigfig", "expected"),
        [
            (32.85, 3, "3.29E1"),
            (9.315e-08, 3, "9.31E-8"),
            (5.125e-25, 3, "5.13E-25"),
            (1e-307, 3, "1.00E-307"),
            (1e-308, 3, "1.00E-308"),
            (1.5e-310, 2, "1.5E-310"),
            (-5e-324, 1, "-5E-324"),
            (1e308, 3, "1.00E308"),
            (999.9999999999999, 3, "1.00E3"),
        ],
    )
    def test_scientific_notation_rounds_stored_value(self, value, n_sigfig, expected):
        assert value_to_scientific_notation(value, n_sigfig=n_sigfig) == expected

    @pytest.mark.parametrize(
        ("value", "kwargs", "expected"),
        [
            (6.7405e-05, {}, "67.40E-6"),
            (-6.7405e-05, {}, "-67.40E-6"),
            (9.395e-12, {}, "9.40E-12"),
            (4565.0, {}, "4.56E3"),
            (12345, {}, "12.34E3"),
            (2.5e-320, {}, "25.00E-321"),
            (5e-324, {}, "4.94E-324"),
            (1e-307, {"n_sigfig": 3}, "100E-309"),
            (999.9999999999999, {}, "1.00E3"),
        ],
    )
    def test_engineering_notation_rounds_stored_value(self, value, kwargs, expected):
        assert value_to_engineering_notation(value, **kwargs) == expected

    def test_engineering_notation_accepts_decimal(self):
        assert value_to_engineering_notation(Decimal("0.125")) == "125.00E-3"

    @pytest.mark.parametrize(
        ("method", "kwargs", "value", "expected"),
        [
            ("fmt_number", {"n_sigfig": 3}, 1e-307, "0." + "0" * 306 + "100"),
            ("fmt_number", {"n_sigfig": 3}, -1e-307, "-0." + "0" * 306 + "100"),
            (
                "fmt_scientific",
                {"n_sigfig": 3},
                1e-307,
                "1.00 #sym.times 10#super[-307]",
            ),
            (
                "fmt_scientific",
                {"n_sigfig": 3},
                5e-324,
                "4.94 #sym.times 10#super[-324]",
            ),
            (
                "fmt_engineering",
                {"n_sigfig": 3},
                1e-307,
                "100 #sym.times 10#super[-309]",
            ),
            (
                "fmt_engineering",
                {"decimals": 2},
                5e-324,
                "4.94 #sym.times 10#super[-324]",
            ),
            (
                "fmt_number",
                {"compact": True, "n_sigfig": 3},
                1e-307,
                "0." + "0" * 306 + "100",
            ),
            ("fmt_bytes", {"n_sigfig": 3}, 1e-307, "0.00 B"),
        ],
    )
    def test_tiny_values_do_not_overflow(self, table_check, method, kwargs, value, expected):
        df = pl.DataFrame({"x": [value]})
        result = getattr(TypTable(df), method)(columns="x", **kwargs).to_typst()

        assert f"[{expected}]" in result
        assert len(table_check(result)) == 0

    @pytest.mark.parametrize(
        ("method", "kwargs", "value", "expected"),
        [
            ("fmt_number", {"n_sigfig": 3}, 32.85, "32.9"),
            ("fmt_number", {"n_sigfig": 3}, -79.65, "-79.7"),
            ("fmt_number", {"n_sigfig": 2}, 3.45, "3.5"),
            ("fmt_scientific", {"n_sigfig": 3}, 32.85, "3.29 #sym.times 10#super[1]"),
            ("fmt_scientific", {"n_sigfig": 3}, 9.315e-08, "9.31 #sym.times 10#super[-8]"),
            ("fmt_scientific", {"n_sigfig": 3}, 5.125e-25, "5.13 #sym.times 10#super[-25]"),
            (
                "fmt_engineering",
                {"decimals": 2},
                6.7405e-05,
                "67.40 #sym.times 10#super[-6]",
            ),
            (
                "fmt_engineering",
                {"decimals": 2},
                -6.7405e-05,
                "-67.40 #sym.times 10#super[-6]",
            ),
            ("fmt_engineering", {"decimals": 2}, 9.395e-12, "9.40 #sym.times 10#super[-12]"),
            ("fmt_engineering", {"decimals": 2}, 4565.0, "4.56 #sym.times 10#super[3]"),
            ("fmt_engineering", {"decimals": 2}, 12345, "12.34 #sym.times 10#super[3]"),
            (
                "fmt_engineering",
                {"decimals": 2},
                2.5e-320,
                "25.00 #sym.times 10#super[-321]",
            ),
            (
                "fmt_engineering",
                {"decimals": 2},
                999.9999999999999,
                "1.00 #sym.times 10#super[3]",
            ),
            ("fmt_number", {"compact": True, "decimals": 2}, 4565.0, "4.56K"),
            ("fmt_number", {"compact": True, "decimals": 2}, 12345, "12.34K"),
            ("fmt_number", {"compact": True, "decimals": 2}, 67405.0, "67.40K"),
            ("fmt_number", {"compact": True, "decimals": 2}, 113525, "113.52K"),
            ("fmt_number", {"compact": True, "decimals": 2}, 999.9999999999999, "1.00K"),
            ("fmt_bytes", {"decimals": 1}, 1150, "1.2 kB"),
            ("fmt_bytes", {"decimals": 1}, 1850, "1.8 kB"),
            ("fmt_bytes", {"decimals": 1}, 5550, "5.6 kB"),
            ("fmt_bytes", {"decimals": 2}, 1145, "1.14 kB"),
            ("fmt_bytes", {"decimals": 2}, 2675, "2.68 kB"),
            ("fmt_bytes", {"decimals": 15}, 10**15 - 1, "999.999999999999 TB"),
        ],
    )
    def test_rounding_once_from_stored_value(self, table_check, method, kwargs, value, expected):
        df = pl.DataFrame({"x": [value]})
        result = getattr(TypTable(df), method)(columns="x", **kwargs).to_typst()

        assert f"[{expected}]" in result
        assert len(table_check(result)) == 0

    def test_bytes_rounds_once_from_exact_byte_count(self, table_check):
        df = pl.DataFrame({"x": [1234567890123456789, -9007199254740993]})
        result = TypTable(df).fmt_bytes(columns="x", decimals=18).to_typst()

        assert "[1.234567890123456789 EB]" in result
        assert "[-9.007199254740993 PB]" in result
        assert len(table_check(result)) == 0

    def test_precision_snapshot(self, table_check):
        df = pl.DataFrame(
            {
                "number": [999.9999999999999, 32.85, -79.65],
                "scientific": [1e-307, 5e-324, 32.85],
                "engineering": [1e-307, 5e-324, 6.7405e-05],
                "compact": [999.9999999999999, 4565.0, 12345],
                "bytes": [0, 1150, 10**15 - 1],
            }
        )
        table = (
            TypTable(df)
            .fmt_number(columns="number", n_sigfig=3)
            .fmt_scientific(columns="scientific", n_sigfig=3)
            .fmt_engineering(columns="engineering", decimals=2)
            .fmt_number(columns="compact", compact=True, n_sigfig=3)
            .fmt_bytes(columns="bytes", decimals=1)
        )
        result = table.to_typst()

        assert result == external("uuid:precision-formatting.typ")
        assert len(table_check(result)) == 0


class TestLargeIntegerPrecision:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (2**53 + 1, "9,007,199,254,740,993.00"),
            (-(2**53 + 1), "-9,007,199,254,740,993.00"),
            (np.int64(1234567890123456789), "1,234,567,890,123,456,789.00"),
            (np.uint64(2**64 - 1), "18,446,744,073,709,551,615.00"),
        ],
    )
    def test_format_number_fixed_decimals_keeps_integer_digits(self, value, expected):
        result = format_number_fixed_decimals(value, decimals=2)

        assert result == expected

    @pytest.mark.parametrize(
        ("value", "n_sigfig", "expected"),
        [
            (1234567890123456789, 19, "1,234,567,890,123,456,789"),
            (-9007199254740993, 19, "-9,007,199,254,740,993.000"),
            (1234567890123456789, 18, "1,234,567,890,123,456,790"),
            (-9007199254740993, 18, "-9,007,199,254,740,993.00"),
        ],
    )
    def test_format_number_n_sigfig_keeps_integer_digits(self, value, n_sigfig, expected):
        result = format_number_n_sigfig(value, n_sigfig=n_sigfig)

        assert result == expected

    @pytest.mark.parametrize(
        ("method", "kwargs", "expected"),
        [
            (
                "fmt_number",
                {},
                ["1,234,567,890,123,456,789.00", "-9,007,199,254,740,993.00"],
            ),
            (
                "fmt_number",
                {"scale_by": 1},
                ["1,234,567,890,123,456,789.00", "-9,007,199,254,740,993.00"],
            ),
            (
                "fmt_number",
                {"scale_by": 1.0},
                ["1,234,567,890,123,456,789.00", "-9,007,199,254,740,993.00"],
            ),
            (
                "fmt_integer",
                {},
                ["1,234,567,890,123,456,789", "-9,007,199,254,740,993"],
            ),
            (
                "fmt_currency",
                {"currency": "USD"},
                [r"\$1,234,567,890,123,456,789.00", r"-\$9,007,199,254,740,993.00"],
            ),
            (
                "fmt_number",
                {"scale_by": 1000},
                [
                    "1,234,567,890,123,456,789,000.00",
                    "-9,007,199,254,740,993,000.00",
                ],
            ),
            (
                "fmt_integer",
                {"scale_by": 1000},
                ["1,234,567,890,123,456,789,000", "-9,007,199,254,740,993,000"],
            ),
            (
                "fmt_currency",
                {"currency": "USD", "scale_by": 1000},
                [
                    r"\$1,234,567,890,123,456,789,000.00",
                    r"-\$9,007,199,254,740,993,000.00",
                ],
            ),
            (
                "fmt_number",
                {"scale_by": 2.5},
                ["3,086,419,725,308,641,972.50", "-22,517,998,136,852,482.50"],
            ),
            (
                "fmt_number",
                {"scale_by": 0.5},
                ["617,283,945,061,728,394.50", "-4,503,599,627,370,496.50"],
            ),
            (
                "fmt_number",
                {"compact": True, "decimals": 15},
                ["1,234.567890123456789Q", "-9.007199254740993Q"],
            ),
            (
                "fmt_currency",
                {"currency": "USD", "compact": True, "decimals": 15},
                [r"\$1,234.567890123456789Q", r"-\$9.007199254740993Q"],
            ),
            (
                "fmt_number",
                {"n_sigfig": 19},
                ["1,234,567,890,123,456,789", "-9,007,199,254,740,993.000"],
            ),
            (
                "fmt_number",
                {"n_sigfig": 18},
                ["1,234,567,890,123,456,790", "-9,007,199,254,740,993.00"],
            ),
            (
                "fmt_scientific",
                {"n_sigfig": 19},
                [
                    "1.234567890123456789 #sym.times 10#super[18]",
                    "-9.007199254740993000 #sym.times 10#super[15]",
                ],
            ),
            (
                "fmt_engineering",
                {"n_sigfig": 19},
                [
                    "1.234567890123456789 #sym.times 10#super[18]",
                    "-9.007199254740993000 #sym.times 10#super[15]",
                ],
            ),
            (
                "fmt_percentage",
                {"decimals": 0},
                ["123,456,789,012,345,678,900%", "-900,719,925,474,099,300%"],
            ),
        ],
    )
    def test_large_integer_formatters_keep_all_digits(self, table_check, method, kwargs, expected):
        # Both values fit in pandas' int64, so the same data can exercise Polars and pandas.
        df = pl.DataFrame({"x": [1234567890123456789, -9007199254740993]})

        for frame in (df, df.to_pandas()):
            result = getattr(TypTable(frame), method)(columns="x", **kwargs).to_typst()

            for rendered in expected:
                assert f"[{rendered}]" in result
            assert len(table_check(result)) == 0

    def test_scale_value_nonfinite_float_factor_returns_float(self):
        result = scale_value(2**53 + 1, float("inf"))

        assert result == float("inf")
        assert isinstance(result, float)

    def test_very_large_integers_keep_all_digits(self, table_check):
        # Polars stores these as Int128, beyond pandas' fixed-width integer limits.
        value = 123456789012345678901234567890
        df = pl.DataFrame({"x": [value, -value]})

        cases: list[tuple[str, dict[str, object], list[str]]] = [
            (
                "fmt_number",
                {},
                ["123,456,789,012,345,678,901,234,567,890.00"],
            ),
            (
                "fmt_integer",
                {},
                ["123,456,789,012,345,678,901,234,567,890"],
            ),
            (
                "fmt_currency",
                {"currency": "USD"},
                [r"\$123,456,789,012,345,678,901,234,567,890.00"],
            ),
            (
                "fmt_number",
                {"scale_by": 1000},
                ["123,456,789,012,345,678,901,234,567,890,000.00"],
            ),
        ]
        for method, kwargs, expected in cases:
            result = getattr(TypTable(df), method)(columns="x", **kwargs).to_typst()

            assert f"[{expected[0]}]" in result
            assert f"[-{expected[0]}]" in result
            assert len(table_check(result)) == 0

    def test_large_integer_snapshot(self, table_check):
        df = pl.DataFrame(
            {
                "number": [1234567890123456789, -9007199254740993],
                "integer": [1234567890123456789, -9007199254740993],
                "currency": [1234567890123456789, -9007199254740993],
                "scaled": [1234567890123456789, -9007199254740993],
                "scaled_float": [1234567890123456789, -9007199254740993],
                "compact": [1234567890123456789, -9007199254740993],
                "sigfig": [1234567890123456789, -9007199254740993],
            }
        )

        def build_typst(frame):
            return (
                TypTable(frame)
                .fmt_number(columns="number")
                .fmt_integer(columns="integer")
                .fmt_currency(columns="currency", currency="USD")
                .fmt_number(columns="scaled", scale_by=1000)
                .fmt_number(columns="scaled_float", scale_by=2.5)
                .fmt_number(columns="compact", compact=True, decimals=15)
                .fmt_number(columns="sigfig", n_sigfig=18)
                .to_typst()
            )

        result = build_typst(df)

        assert result == external("uuid:large-integers.typ")
        assert len(table_check(result)) == 0

        pandas_result = build_typst(df.to_pandas())

        assert pandas_result == result
        assert len(table_check(pandas_result)) == 0

    def test_very_large_integer_snapshot(self, table_check):
        # Int128 values beyond pandas' fixed-width integer limits.
        value = 123456789012345678901234567890
        df = pl.DataFrame(
            {
                "number": [value, -value],
                "integer": [value, -value],
                "currency": [value, -value],
                "compact": [value, -value],
                "sigfig": [value, -value],
            }
        )
        result = (
            TypTable(df)
            .fmt_number(columns="number")
            .fmt_integer(columns="integer")
            .fmt_currency(columns="currency", currency="USD")
            .fmt_number(columns="compact", compact=True, decimals=15)
            .fmt_number(columns="sigfig", n_sigfig=33)
            .to_typst()
        )

        assert result == external("uuid:very-large-integers.typ")
        assert len(table_check(result)) == 0


class TestRoundingCarry:
    @pytest.mark.parametrize(
        ("method", "kwargs", "value", "expected"),
        [
            ("fmt_number", {"compact": True, "decimals": 1}, 999999, "1.0M"),
            ("fmt_number", {"n_sigfig": 3}, 999.9, "1,000"),
            ("fmt_scientific", {"decimals": 2}, 999.9, "1.00 #sym.times 10#super[3]"),
            ("fmt_scientific", {"decimals": 2}, 9.999, "1.00 #sym.times 10#super[1]"),
            ("fmt_scientific", {"decimals": 2}, -9.999, "-1.00 #sym.times 10#super[1]"),
            ("fmt_scientific", {"n_sigfig": 1}, 9.9, "1 #sym.times 10#super[1]"),
            ("fmt_engineering", {"decimals": 2}, 999999, "1.00 #sym.times 10#super[6]"),
            ("fmt_bytes", {"decimals": 2}, 999999, "1 MB"),
            (
                "fmt_bytes",
                {"decimals": 2, "drop_trailing_zeros": False},
                999999,
                "1.00 MB",
            ),
            ("fmt_currency", {"currency": "USD", "compact": True}, 999999, r"\$1.00M"),
        ],
    )
    def test_confirmed_examples(self, table_check, method, kwargs, value, expected):
        df = pl.DataFrame({"x": [value]})
        result = getattr(TypTable(df), method)(columns="x", **kwargs).to_typst()

        assert f"[{expected}]" in result
        assert len(table_check(result)) == 0

    @pytest.mark.parametrize(
        ("data", "format_calls", "result"),
        [
            (
                {
                    "sigfig": [999.4, 999.5, -999.5, 99.95, 999.9, 9.994],
                    "compact": [999949.0, 999950.0, -999950.0, 999999.0, -999999.0, 1e18],
                    "compact_sig": [
                        999499.0,
                        999500.0,
                        -999500.0,
                        999999.0,
                        -999999.0,
                        9.9994e17,
                    ],
                },
                [
                    ("fmt_number", {"columns": "sigfig", "n_sigfig": 3}),
                    ("fmt_number", {"columns": "compact", "compact": True, "decimals": 1}),
                    ("fmt_number", {"columns": "compact_sig", "compact": True, "n_sigfig": 3}),
                ],
                external("uuid:rounding-carry-number.typ"),
            ),
            (
                {
                    "x": [
                        99.94,
                        99.95,
                        -999.9,
                        999.4,
                        999.5,
                        999.9,
                        999.994,
                        999.995,
                        9.999,
                        -9.999,
                    ],
                },
                [("fmt_scientific", {"columns": "x", "decimals": 2})],
                external("uuid:rounding-carry-scientific.typ"),
            ),
            (
                {
                    "x": [999.4, 999.5, 999499.0, 999500.0, -999500.0, 999999.0],
                },
                [("fmt_engineering", {"columns": "x", "decimals": 2})],
                external("uuid:rounding-carry-engineering.typ"),
            ),
            (
                {
                    "x": [999.994, 999.995, 999999.0, -999999.0, 1e18, -1e18],
                },
                [("fmt_currency", {"columns": "x", "currency": "USD", "compact": True})],
                external("uuid:rounding-carry-currency.typ"),
            ),
            (
                {
                    "decimal_2": [999994.0, 999995.0, -999995.0, 999999.0, 1e27, -1e27],
                    "decimal_1": [999949.0, 999950.0, -999950.0, 999999.0, 1e27, -1e27],
                    "binary": [
                        1048524.0,
                        1048525.0,
                        -1048575.0,
                        1048575.0,
                        1024.0**9,
                        -(1024.0**9),
                    ],
                },
                [
                    ("fmt_bytes", {"columns": "decimal_2", "decimals": 2}),
                    ("fmt_bytes", {"columns": "decimal_1", "decimals": 1}),
                    ("fmt_bytes", {"columns": "binary", "standard": "binary"}),
                ],
                external("uuid:rounding-carry-bytes.typ"),
            ),
        ],
        ids=["number", "scientific", "engineering", "currency", "bytes"],
    )
    def test_rounding_carry_snapshots(self, table_check, data, format_calls, result):
        df = pl.DataFrame(data)

        table = TypTable(df)
        for method, kwargs in format_calls:
            table = getattr(table, method)(**kwargs)
        typst_table = table.to_typst()

        assert typst_table == result
        assert len(table_check(typst_table)) == 0

        pandas_table = TypTable(df.to_pandas())
        for method, kwargs in format_calls:
            pandas_table = getattr(pandas_table, method)(**kwargs)
        pandas_result = pandas_table.to_typst()

        assert pandas_result == typst_table
        assert len(table_check(pandas_result)) == 0


class TestRoundedToZero:
    @pytest.mark.parametrize(
        ("value", "method", "kwargs", "expected"),
        [
            (-0.001, "fmt_number", {"decimals": 0}, "[0]"),
            (-0.001, "fmt_number", {"decimals": 1}, "[0.0]"),
            (-0.001, "fmt_number", {"decimals": 2}, "[0.00]"),
            (-0.001, "fmt_number", {"decimals": 0, "accounting": True}, "[0]"),
            (-0.001, "fmt_number", {"decimals": 1, "accounting": True}, "[0.0]"),
            (-0.001, "fmt_number", {"decimals": 2, "accounting": True}, "[0.00]"),
            (-0.001, "fmt_number", {"decimals": 0, "force_sign": True}, "[0]"),
            (-0.001, "fmt_number", {"decimals": 1, "force_sign": True}, "[0.0]"),
            (-0.001, "fmt_number", {"decimals": 2, "force_sign": True}, "[0.00]"),
            (0.001, "fmt_number", {"decimals": 2, "force_sign": True}, "[0.00]"),
            (-0.001, "fmt_integer", {}, "[0]"),
            (-0.001, "fmt_integer", {"accounting": True}, "[0]"),
            (-0.001, "fmt_integer", {"force_sign": True}, "[0]"),
            (-0.001, "fmt_percentage", {"decimals": 0}, "[0%]"),
            (-0.001, "fmt_percentage", {"decimals": 0, "accounting": True}, "[0%]"),
            (-0.001, "fmt_percentage", {"decimals": 0, "force_sign": True}, "[0%]"),
            (-0.001, "fmt_percentage", {"decimals": 0, "placement": "left"}, "[%0]"),
            (
                -0.001,
                "fmt_percentage",
                {"decimals": 0, "placement": "left", "force_sign": True},
                "[%0]",
            ),
            (
                -0.001,
                "fmt_percentage",
                {"decimals": 0, "placement": "left", "accounting": True},
                "[%0]",
            ),
            (-0.001, "fmt_percentage", {"decimals": 0, "scale_values": False}, "[0%]"),
            (-0.001, "fmt_percentage", {"decimals": 1, "scale_values": False}, "[0.0%]"),
            (-0.001, "fmt_percentage", {"decimals": 2, "scale_values": False}, "[0.00%]"),
            (0.001, "fmt_percentage", {"decimals": 0, "force_sign": True}, "[0%]"),
            (-0.001, "fmt_currency", {"currency": "USD", "decimals": 0}, r"[\$0]"),
            (-0.001, "fmt_currency", {"currency": "USD", "decimals": 1}, r"[\$0.0]"),
            (-0.001, "fmt_currency", {"currency": "USD", "decimals": 2}, r"[\$0.00]"),
            (
                -0.001,
                "fmt_currency",
                {"currency": "USD", "decimals": 2, "accounting": True},
                r"[\$0.00]",
            ),
            (
                -0.001,
                "fmt_currency",
                {"currency": "USD", "decimals": 2, "force_sign": True},
                r"[\$0.00]",
            ),
            (
                0.001,
                "fmt_currency",
                {"currency": "USD", "decimals": 2, "force_sign": True},
                r"[\$0.00]",
            ),
            (
                -0.001,
                "fmt_currency",
                {"currency": "USD", "decimals": 2, "placement": "right"},
                r"[0.00\$]",
            ),
            (
                -0.001,
                "fmt_currency",
                {"currency": "USD", "decimals": 2, "placement": "right", "force_sign": True},
                r"[0.00\$]",
            ),
            (
                -0.001,
                "fmt_currency",
                {"currency": "USD", "decimals": 2, "placement": "right", "accounting": True},
                r"[0.00\$]",
            ),
        ],
    )
    def test_negative_values_that_round_to_zero(self, table_check, value, method, kwargs, expected):
        df = pl.DataFrame({"x": [value]})
        result = getattr(TypTable(df), method)(columns="x", **kwargs).to_typst()

        assert expected in result
        assert len(table_check(result)) == 0

    def test_rounded_to_zero_snapshot(self, table_check):
        df = pl.DataFrame(
            {
                "number_0": [-0.001],
                "number_1": [-0.001],
                "number_2": [-0.001],
                "negative_force_sign": [-0.001],
                "positive_force_sign": [0.001],
                "accounting": [-0.001],
                "percentage_0": [-0.001],
                "percentage_1": [-0.001],
                "percentage_2": [-0.001],
                "percentage_left": [-0.001],
                "percentage_force_sign": [0.001],
                "currency_0": [-0.001],
                "currency_1": [-0.001],
                "currency_2": [-0.001],
                "currency_accounting": [-0.001],
                "currency_force_sign": [0.001],
                "currency_right": [-0.001],
                "currency_right_accounting": [-0.001],
                "currency_right_force_sign": [0.001],
            }
        )
        table = (
            TypTable(df)
            .fmt_number(columns="number_0", decimals=0)
            .fmt_number(columns="number_1", decimals=1)
            .fmt_number(columns="number_2", decimals=2)
            .fmt_number(columns="negative_force_sign", decimals=2, force_sign=True)
            .fmt_number(columns="positive_force_sign", decimals=2, force_sign=True)
            .fmt_number(columns="accounting", decimals=2, accounting=True)
            .fmt_percentage(columns="percentage_0", decimals=0)
            .fmt_percentage(columns="percentage_1", decimals=1, scale_values=False)
            .fmt_percentage(columns="percentage_2", decimals=2, scale_values=False)
            .fmt_percentage(columns="percentage_left", decimals=0, placement="left")
            .fmt_percentage(columns="percentage_force_sign", decimals=0, force_sign=True)
            .fmt_currency(columns="currency_0", currency="USD", decimals=0)
            .fmt_currency(columns="currency_1", currency="USD", decimals=1)
            .fmt_currency(columns="currency_2", currency="USD", decimals=2)
            .fmt_currency(columns="currency_accounting", currency="USD", accounting=True)
            .fmt_currency(columns="currency_force_sign", currency="USD", force_sign=True)
            .fmt_currency(columns="currency_right", currency="USD", placement="right")
            .fmt_currency(
                columns="currency_right_accounting",
                currency="USD",
                placement="right",
                accounting=True,
            )
            .fmt_currency(
                columns="currency_right_force_sign",
                currency="USD",
                placement="right",
                force_sign=True,
            )
        )
        typst_table = table.to_typst()

        assert typst_table == external("uuid:rounded-to-zero.typ")
        assert len(table_check(typst_table)) == 0

    def test_rounded_to_zero_nonfinite_snapshot(self, table_check):
        df = pl.DataFrame(
            {
                "number": [float("nan"), float("inf"), float("-inf")],
                "accounting": [float("nan"), float("inf"), float("-inf")],
                "force_sign": [float("nan"), float("inf"), float("-inf")],
                "percentage": [float("nan"), float("inf"), float("-inf")],
                "currency": [float("nan"), float("inf"), float("-inf")],
                "scientific": [float("nan"), float("inf"), float("-inf")],
                "engineering": [float("nan"), float("inf"), float("-inf")],
            }
        )
        table = (
            TypTable(df)
            .fmt_number(columns="number", decimals=2)
            .fmt_number(columns="accounting", decimals=2, accounting=True)
            .fmt_number(columns="force_sign", decimals=2, force_sign=True)
            .fmt_percentage(columns="percentage", decimals=2)
            .fmt_currency(columns="currency", currency="USD")
            .fmt_scientific(columns="scientific", decimals=2, force_sign_m=True, force_sign_n=True)
            .fmt_engineering(
                columns="engineering", decimals=2, force_sign_m=True, force_sign_n=True
            )
        )
        typst_table = table.to_typst()

        assert typst_table == external("uuid:rounded-to-zero-nonfinite.typ")
        assert len(table_check(typst_table)) == 0

    @pytest.mark.parametrize(
        ("method", "kwargs", "expected"),
        [
            ("fmt_percentage", {"decimals": 1}, "[-0.1%]"),
            ("fmt_percentage", {"decimals": 2}, "[-0.10%]"),
        ],
    )
    def test_percentage_values_that_do_not_round_to_zero_keep_sign(
        self, table_check, method, kwargs, expected
    ):
        df = pl.DataFrame({"x": [-0.001]})
        result = getattr(TypTable(df), method)(columns="x", **kwargs).to_typst()

        assert expected in result
        assert len(table_check(result)) == 0

    @pytest.mark.parametrize(
        ("value", "method", "kwargs", "expected"),
        [
            (float("nan"), "fmt_number", {"decimals": 2}, "[nan]"),
            (float("nan"), "fmt_number", {"decimals": 2, "accounting": True}, "[nan]"),
            (float("inf"), "fmt_number", {"decimals": 2}, "[inf]"),
            (float("inf"), "fmt_number", {"decimals": 2, "force_sign": True}, "[inf]"),
            (float("-inf"), "fmt_number", {"decimals": 2}, "[-inf]"),
            (float("-inf"), "fmt_number", {"decimals": 2, "force_sign": True}, "[-inf]"),
            (float("-inf"), "fmt_number", {"decimals": 2, "accounting": True}, "[(inf)]"),
            (float("nan"), "fmt_currency", {"currency": "USD"}, "[nan]"),
            (float("inf"), "fmt_currency", {"currency": "USD"}, "[inf]"),
            (float("-inf"), "fmt_currency", {"currency": "USD"}, "[-inf]"),
            (
                float("-inf"),
                "fmt_currency",
                {"currency": "USD", "accounting": True},
                "[(inf)]",
            ),
            (float("nan"), "fmt_percentage", {"decimals": 2}, "[nan]"),
            (float("-inf"), "fmt_percentage", {"decimals": 2}, "[-inf]"),
            (
                float("-inf"),
                "fmt_percentage",
                {"decimals": 2, "accounting": True},
                "[(inf)]",
            ),
            (float("-inf"), "fmt_scientific", {"decimals": 2, "force_sign_m": True}, "[-inf]"),
            (float("-inf"), "fmt_engineering", {"decimals": 2, "force_sign_m": True}, "[-inf]"),
        ],
    )
    def test_non_finite_values_are_not_treated_as_zero(
        self, table_check, value, method, kwargs, expected
    ):
        df = pl.DataFrame({"x": [value]})
        result = getattr(TypTable(df), method)(columns="x", **kwargs).to_typst()

        assert expected in result
        assert len(table_check(result)) == 0


class TestMinSepThreshold:
    @pytest.mark.parametrize(
        ("threshold", "value", "expected"),
        [
            (1, 123, "123"),
            (1, 1234, "1,234"),
            (1, 123456, "123,456"),
            (2, 1234, "1234"),
            (2, 12345, "12,345"),
            (2, 123456, "123,456"),
            (3, 12345, "12345"),
            (3, 123456, "123,456"),
        ],
    )
    def test_number_boundaries(self, table_check, threshold, value, expected):
        df = pl.DataFrame({"n": [value]})
        result = (
            TypTable(df).fmt_number(columns="n", decimals=0, min_sep_threshold=threshold).to_typst()
        )

        assert f"[{expected}]" in result
        assert len(table_check(result)) == 0

    @pytest.mark.parametrize(("threshold", "expected"), [(2, "12,345"), (3, "12345")])
    def test_number_n_sigfig_threshold(self, table_check, threshold, expected):
        df = pl.DataFrame({"n": [12345]})
        result = (
            TypTable(df).fmt_number(columns="n", n_sigfig=5, min_sep_threshold=threshold).to_typst()
        )

        assert f"[{expected}]" in result
        assert len(table_check(result)) == 0

    def test_use_seps_false_wins(self, table_check):
        df = pl.DataFrame({"n": [123456]})
        result = (
            TypTable(df)
            .fmt_number(columns="n", decimals=0, use_seps=False, min_sep_threshold=1)
            .to_typst()
        )

        assert "[123456]" in result
        assert len(table_check(result)) == 0

    def test_integer(self, table_check):
        df = pl.DataFrame({"n": [1234, 12345]})
        table = TypTable(df)
        result = table.fmt_integer(columns="n", min_sep_threshold=2).to_typst()

        assert "[1234]" in result
        assert "[12,345]" in result
        assert len(table_check(result)) == 0

    @pytest.mark.parametrize(("threshold", "expected"), [(2, "12,345%"), (3, "12345%")])
    def test_percentage(self, table_check, threshold, expected):
        df = pl.DataFrame({"n": [123.45]})
        result = (
            TypTable(df)
            .fmt_percentage(columns="n", decimals=0, min_sep_threshold=threshold)
            .to_typst()
        )

        assert f"[{expected}]" in result
        assert len(table_check(result)) == 0

    @pytest.mark.parametrize(
        ("threshold", "expected"),
        [(2, r"[\$12,345.00]"), (3, r"[\$12345.00]")],
    )
    def test_currency(self, table_check, threshold, expected):
        df = pl.DataFrame({"n": [12345.0]})
        result = (
            TypTable(df)
            .fmt_currency(columns="n", currency="USD", min_sep_threshold=threshold)
            .to_typst()
        )

        assert expected in result
        assert len(table_check(result)) == 0

    def test_bytes(self, table_check):
        df = pl.DataFrame({"n": [12345]})
        table = TypTable(df)
        result = table.fmt_bytes(columns="n", min_sep_threshold=3).to_typst()

        assert "[12.3 kB]" in result
        assert len(table_check(result)) == 0

    def test_pandas_backend(self, table_check):
        df = pl.DataFrame({"n": [1234, 12345]}).to_pandas()
        table = TypTable(df)
        result = table.fmt_number(columns="n", decimals=0, min_sep_threshold=2).to_typst()

        assert "[1234]" in result
        assert "[12,345]" in result
        assert len(table_check(result)) == 0

    @pytest.mark.parametrize("threshold", [0, -1, 1.5, True, "2"])
    def test_invalid_threshold(self, threshold):
        df = pl.DataFrame({"n": [1234]})
        table = TypTable(df)

        with pytest.raises(ValueError, match="must be an integer of 1 or more"):
            table.fmt_number(columns="n", min_sep_threshold=threshold)

    @pytest.mark.parametrize(
        "method",
        ["fmt_number", "fmt_integer", "fmt_percentage", "fmt_currency", "fmt_bytes"],
    )
    def test_all_methods_validate_threshold(self, method):
        df = pl.DataFrame({"n": [1234]})
        table = TypTable(df)
        kwargs = {"currency": "USD"} if method == "fmt_currency" else {}

        with pytest.raises(ValueError, match="must be an integer of 1 or more"):
            getattr(table, method)(columns="n", min_sep_threshold=0, **kwargs)


def test_numeric_string_column(table_check):
    df = pl.DataFrame({"string": ["stuff", "1.2653"]})

    table = TypTable(df).fmt_number()
    typst_table = table.to_typst()

    assert typst_table == external("uuid:38852fc1-fc60-42d1-b559-054d076d00dc.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_string_column_fmt_numeric_and_integer(table_check):
    df = pl.DataFrame(
        {
            "string": ["stuff", "more_stuff"],
            "other_string": ["stuff", "more_stuff"],
        }
    )

    table = TypTable(df).fmt_number(columns="string").fmt_integer(columns="other_string")
    typst_table = table.to_typst()

    assert typst_table == external("uuid:fc51b5f6-3c07-4def-b65e-e8c8d0c195bb.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


NUMERIC_FORMATTER_CASES: list[tuple[str, dict[str, object]]] = [
    ("fmt_number", {}),
    ("fmt_integer", {}),
    ("fmt_fraction", {}),
    ("fmt_percentage", {}),
    ("fmt_scientific", {}),
    ("fmt_engineering", {}),
    ("fmt_currency", {"currency": "USD"}),
    ("fmt_bytes", {}),
]


@pytest.mark.parametrize(("method", "kwargs"), NUMERIC_FORMATTER_CASES)
@pytest.mark.parametrize("backend", ["polars", "pandas"])
def test_numeric_formatters_leave_booleans_unchanged(table_check, method, kwargs, backend):
    if backend == "polars":
        df = pl.DataFrame(
            {
                "flag": [True, False, None],
                "number": [1.5, 2.5, None],
            }
        )
    else:
        df = pd.DataFrame(
            {
                "mixed": pd.Series([True, False, 1.5, "text", None], dtype=object),
                "nullable": pd.Series([True, False, None, None, None], dtype="boolean"),
                "numpy_bool": pd.Series([np.True_, np.False_, None, None, None], dtype=object),
            }
        )

    result = getattr(TypTable(df), method)(pattern="Value: {x}", **kwargs).to_typst()

    boolean_cells = 1 if backend == "polars" else 3
    formatted_number_cells = 2 if backend == "polars" else 1
    assert result.count("[True]") == boolean_cells
    assert result.count("[False]") == boolean_cells
    assert "[Value: True]" not in result
    assert "[Value: False]" not in result
    assert result.count("[Value:") == formatted_number_cells
    if backend == "pandas":
        assert "[text]" in result
        assert "[Value: text]" not in result

    assert len(table_check(result)) == 0


@pytest.mark.parametrize(
    ("args", "result"),
    [
        ({}, external("uuid:default-integer.typ")),
        ({"rows": [0]}, external("uuid:just-top-row-int.typ")),
        ({"use_seps": False}, external("uuid:no-separators-int.typ")),
        ({"accounting": True}, external("uuid:accounting-int.typ")),
        ({"scale_by": 10}, external("uuid:scale-by-ten-int.typ")),
        ({"compact": True}, external("uuid:compact-numbers-int.typ")),
        ({"pattern": "${x}"}, external("uuid:dollar-pattern-int.typ")),
        ({"force_sign": True}, external("uuid:force-sign-symbol-int.typ")),
    ],
    ids=[
        "default",
        "just-top-row",
        "no-separators",
        "accounting",
        "scale-by-ten",
        "compact",
        "dollar-pattern",
        "force-sign",
    ],
)
def test_integer(table_check, args, result):
    df = pl.DataFrame(
        {
            "float": [
                0.0,
                100.0000001,
                1.69,
                1.0,
                10000000,
                1e20,
                0.0005009,
                None,
                -10.0000001,
                -1.3572354,
                -1.0,
                -10000000,
                float("NaN"),
                float("inf"),
                float("-inf"),
            ],
            "integer": [
                0,
                100,
                1,
                113525,
                10000000,
                100000000000000000,
                993383853,
                None,
                -10,
                -1,
                -0,
                -10000000,
                -868238,
                -342523532,
                None,
            ],
        }
    )

    table = TypTable(df).fmt_integer(**args)
    typst_table = table.to_typst()

    assert typst_table == result

    warnings = table_check(typst_table)

    assert len(warnings) == 0


@pytest.mark.parametrize(
    ("args", "result"),
    [
        ({}, external("uuid:default-percentage.typ")),
        ({"rows": [0]}, external("uuid:just-top-row-perc.typ")),
        ({"decimals": 5}, external("uuid:five-decimals-perc.typ")),
        ({"drop_trailing_zeros": True}, external("uuid:drop-trailing-zeros-perc.typ")),
        (
            {"drop_trailing_dec_mark": False, "decimals": 0},
            external("uuid:drop-trailing-dec-mark-perc.typ"),
        ),
        ({"use_seps": False}, external("uuid:no-separators-perc.typ")),
        ({"accounting": True}, external("uuid:accounting-floats-perc.typ")),
        ({"scale_values": True}, external("uuid:scale-values.typ")),
        ({"pattern": "${x}"}, external("uuid:dollar-pattern-perc.typ")),
        ({"dec_mark": ",", "sep_mark": "."}, external("uuid:use-different-marks-perc.typ")),
        ({"force_sign": True}, external("uuid:force-sign-symbol-perc.typ")),
        ({"placement": "left"}, external("uuid:placement-left.typ")),
        ({"incl_space": True}, external("uuid:include-space.typ")),
        ({"force_sign": True, "placement": "left"}, external("uuid:force-sign-and-placement.typ")),
    ],
    ids=[
        "default",
        "just-top-row",
        "five-decimals",
        "drop-trailing-zeros",
        "drop-trailing-dec-mark",
        "no-separators",
        "accounting",
        "scale-values",
        "dollar-pattern",
        "different-marks",
        "force-sign",
        "placement-left",
        "include-space",
        "force-sign-and-placement",
    ],
)
def test_percentage(table_check, args, result):
    df = pl.DataFrame(
        {
            "float": [
                0.0,
                100.0000001,
                1.69,
                1.0,
                10000000,
                1e20,
                0.0005009,
                None,
                -10.0000001,
                -1.3572354,
                -1.0,
                -10000000,
                float("NaN"),
                float("inf"),
                float("-inf"),
            ],
        }
    )

    table = TypTable(df).fmt_percentage(**args)
    typst_table = table.to_typst()

    assert typst_table == result

    warnings = table_check(typst_table)

    assert len(warnings) == 0


@pytest.mark.parametrize(
    ("method", "kwargs", "value", "expected"),
    [
        ("fmt_scientific", {"n_sigfig": 4, "drop_trailing_zeros": True}, 1.23, "1.230"),
        ("fmt_engineering", {"n_sigfig": 4, "drop_trailing_zeros": True}, 1.23, "1.230"),
        ("fmt_scientific", {"n_sigfig": 4, "drop_trailing_zeros": False}, 1.23, "1.230"),
        ("fmt_engineering", {"n_sigfig": 4, "drop_trailing_zeros": False}, 1.23, "1.230"),
        (
            "fmt_scientific",
            {"n_sigfig": 4, "decimals": 5, "drop_trailing_zeros": True},
            1.2,
            "1.200",
        ),
        (
            "fmt_engineering",
            {"n_sigfig": 4, "decimals": 5, "drop_trailing_zeros": True},
            1.2,
            "1.200",
        ),
        ("fmt_scientific", {"n_sigfig": 2, "drop_trailing_zeros": True}, 1.2, "1.2"),
        ("fmt_engineering", {"n_sigfig": 2, "drop_trailing_zeros": True}, 1.2, "1.2"),
        (
            "fmt_scientific",
            {"n_sigfig": 4, "drop_trailing_zeros": True},
            0.00123,
            "1.230 #sym.times 10#super[-3]",
        ),
        (
            "fmt_engineering",
            {"n_sigfig": 4, "drop_trailing_zeros": True},
            0.00123,
            "1.230 #sym.times 10#super[-3]",
        ),
        (
            "fmt_scientific",
            {"n_sigfig": 4, "drop_trailing_zeros": True},
            0.0123,
            "1.230 #sym.times 10#super[-2]",
        ),
        (
            "fmt_engineering",
            {"n_sigfig": 4, "drop_trailing_zeros": True},
            0.0123,
            "12.30 #sym.times 10#super[-3]",
        ),
        ("fmt_scientific", {"n_sigfig": 4, "drop_trailing_zeros": True}, -1.23, "-1.230"),
        ("fmt_engineering", {"n_sigfig": 4, "drop_trailing_zeros": True}, -1.23, "-1.230"),
        (
            "fmt_scientific",
            {"n_sigfig": 4, "drop_trailing_zeros": True},
            -0.00123,
            "-1.230 #sym.times 10#super[-3]",
        ),
        (
            "fmt_engineering",
            {"n_sigfig": 4, "drop_trailing_zeros": True},
            -0.00123,
            "-1.230 #sym.times 10#super[-3]",
        ),
        ("fmt_scientific", {"decimals": 4, "drop_trailing_zeros": True}, 1.23, "1.23"),
        ("fmt_engineering", {"decimals": 4, "drop_trailing_zeros": True}, 1.23, "1.23"),
        ("fmt_scientific", {"decimals": 4, "drop_trailing_zeros": False}, 1.23, "1.2300"),
        ("fmt_engineering", {"decimals": 4, "drop_trailing_zeros": False}, 1.23, "1.2300"),
        (
            "fmt_scientific",
            {"decimals": 0, "drop_trailing_dec_mark": False},
            100.0,
            "1. #sym.times 10#super[2]",
        ),
        (
            "fmt_engineering",
            {"decimals": 0, "drop_trailing_dec_mark": False},
            100.0,
            "100. #sym.times 10#super[0]",
        ),
        (
            "fmt_scientific",
            {"decimals": 0, "drop_trailing_dec_mark": True},
            100.0,
            "1 #sym.times 10#super[2]",
        ),
        (
            "fmt_engineering",
            {"decimals": 0, "drop_trailing_dec_mark": True},
            100.0,
            "100 #sym.times 10#super[0]",
        ),
        (
            "fmt_scientific",
            {"decimals": 0, "drop_trailing_zeros": True},
            100.0,
            "1 #sym.times 10#super[2]",
        ),
        (
            "fmt_engineering",
            {"decimals": 0, "drop_trailing_zeros": True},
            100.0,
            "100 #sym.times 10#super[0]",
        ),
        (
            "fmt_scientific",
            {"decimals": 2, "drop_trailing_dec_mark": False},
            1.23,
            "1.23",
        ),
        (
            "fmt_engineering",
            {"decimals": 2, "drop_trailing_dec_mark": False},
            1.23,
            "1.23",
        ),
        (
            "fmt_scientific",
            {"n_sigfig": 4, "drop_trailing_dec_mark": False},
            1.23,
            "1.230",
        ),
        (
            "fmt_engineering",
            {"n_sigfig": 4, "drop_trailing_dec_mark": False},
            1.23,
            "1.230",
        ),
        (
            "fmt_scientific",
            {"n_sigfig": 1, "drop_trailing_dec_mark": False},
            2.3,
            "2.",
        ),
        (
            "fmt_engineering",
            {"n_sigfig": 1, "drop_trailing_dec_mark": False},
            2.3,
            "2.",
        ),
    ],
)
def test_scientific_engineering_sigfig_and_trailing_marks(
    table_check, method, kwargs, value, expected
):
    df = pl.DataFrame({"x": [value]})
    table = getattr(TypTable(df), method)(columns="x", **kwargs)
    result = table.to_typst()

    assert f"[{expected}]" in result
    assert len(table_check(result)) == 0


@pytest.mark.parametrize(
    ("args", "result"),
    [
        ({}, external("uuid:default-scientific.typ")),
        ({"rows": [0]}, external("uuid:just-top-row-sci.typ")),
        ({"decimals": 5}, external("uuid:five-decimals-sci.typ")),
        ({"n_sigfig": 3}, external("uuid:three-sigfig-sci.typ")),
        (
            {"n_sigfig": 4, "decimals": 5, "drop_trailing_zeros": True},
            external("uuid:sigfig-trailing-zeros-true-sci.typ"),
        ),
        (
            {"n_sigfig": 4, "decimals": 5, "drop_trailing_zeros": False},
            external("uuid:sigfig-trailing-zeros-false-sci.typ"),
        ),
        ({"drop_trailing_zeros": True}, external("uuid:drop-trailing-zeros-sci.typ")),
        (
            {"drop_trailing_dec_mark": False, "decimals": 0},
            external("uuid:drop-trailing-dec-mark-sci.typ"),
        ),
        ({"scale_by": 10}, external("uuid:scale-by-ten-sci.typ")),
        ({"pattern": "${x}"}, external("uuid:dollar-pattern-sci.typ")),
        ({"dec_mark": ",", "sep_mark": "."}, external("uuid:use-different-marks-sci.typ")),
        ({"force_sign_m": True, "force_sign_n": True}, external("uuid:force-sign-sci.typ")),
    ],
    ids=[
        "default",
        "just-top-row",
        "five-decimals",
        "three-sigfig",
        "sigfig-trailing-zeros-true",
        "sigfig-trailing-zeros-false",
        "drop-trailing-zeros",
        "drop-trailing-dec-mark",
        "scale-by-ten",
        "dollar-pattern",
        "different-marks",
        "force-sign",
    ],
)
def test_scientific(table_check, args, result):
    df = pl.DataFrame(
        {
            "float": [
                0.0,
                100.0000001,
                1.3572354,
                1.0,
                10000000,
                1e20,
                0.0005009,
                None,
                -10.0000001,
                -1.3572354,
                -1.0,
                -10000000,
                float("NaN"),
                float("inf"),
                float("-inf"),
            ],
            "integer": [
                0,
                100,
                1,
                113525,
                10000000,
                100000000000000000,
                993383853,
                None,
                -10,
                -1,
                -0,
                -10000000,
                -868238,
                -342523532,
                None,
            ],
        }
    )

    table = TypTable(df).fmt_scientific(**args)
    typst_table = table.to_typst()

    assert typst_table == result

    warnings = table_check(typst_table)

    assert len(warnings) == 0


@pytest.mark.parametrize(
    ("args", "result"),
    [
        ({}, external("uuid:default-engineering.typ")),
        ({"rows": [0]}, external("uuid:just-top-row-eng.typ")),
        ({"decimals": 5}, external("uuid:five-decimals-eng.typ")),
        ({"n_sigfig": 3}, external("uuid:three-sigfig-eng.typ")),
        (
            {"n_sigfig": 4, "decimals": 5, "drop_trailing_zeros": True},
            external("uuid:sigfig-trailing-zeros-true-eng.typ"),
        ),
        (
            {"n_sigfig": 4, "decimals": 5, "drop_trailing_zeros": False},
            external("uuid:sigfig-trailing-zeros-false-eng.typ"),
        ),
        ({"drop_trailing_zeros": True}, external("uuid:drop-trailing-zeros-eng.typ")),
        (
            {"drop_trailing_dec_mark": False, "decimals": 0},
            external("uuid:drop-trailing-dec-mark-eng.typ"),
        ),
        ({"scale_by": 10}, external("uuid:scale-by-ten-eng.typ")),
        ({"pattern": "${x}"}, external("uuid:dollar-pattern-eng.typ")),
        ({"dec_mark": ",", "sep_mark": "."}, external("uuid:use-different-marks-eng.typ")),
        ({"force_sign_m": True, "force_sign_n": True}, external("uuid:force-sign-eng.typ")),
    ],
    ids=[
        "default",
        "just-top-row",
        "five-decimals",
        "three-sigfig",
        "sigfig-trailing-zeros-true",
        "sigfig-trailing-zeros-false",
        "drop-trailing-zeros",
        "drop-trailing-dec-mark",
        "scale-by-ten",
        "dollar-pattern",
        "different-marks",
        "force-sign",
    ],
)
def test_engineering(table_check, args, result):
    df = pl.DataFrame(
        {
            "float": [
                0.0,
                100.0000001,
                1.3572354,
                1.0,
                10000000,
                1e20,
                0.0005009,
                None,
                -10.0000001,
                -1.3572354,
                -1.0,
                -10000000,
                float("NaN"),
                float("inf"),
                float("-inf"),
            ],
            "integer": [
                0,
                100,
                1,
                113525,
                10000000,
                100000000000000000,
                993383853,
                None,
                -10,
                -1,
                -0,
                -10000000,
                -868238,
                -342523532,
                None,
            ],
        }
    )

    table = TypTable(df).fmt_engineering(**args)
    typst_table = table.to_typst()

    assert typst_table == result

    warnings = table_check(typst_table)

    assert len(warnings) == 0


@pytest.mark.parametrize(
    ("args", "result"),
    [
        ({"currency": "USD"}, external("uuid:default-usd.typ")),
        ({"currency": "GBP"}, external("uuid:default-gbp.typ")),
        ({"currency": "USD", "rows": [0]}, external("uuid:just-top-row-currency.typ")),
        ({"currency": "USD", "decimals": 5}, external("uuid:five-decimals-currency.typ")),
        (
            {"currency": "USD", "drop_trailing_dec_mark": False, "decimals": 0},
            external("uuid:drop-trailing-dec-mark-currency.typ"),
        ),
        ({"currency": "USD", "use_seps": False}, external("uuid:no-separators-currency.typ")),
        ({"currency": "USD", "accounting": True}, external("uuid:accounting-floats-currency.typ")),
        ({"currency": "EUR", "compact": True}, external("uuid:compact-euros.typ")),
        ({"currency": "USD", "scale_by": 10}, external("uuid:scale-by-10-currency.typ")),
        ({"currency": "USD", "pattern": "${x}"}, external("uuid:dollar-pattern-currency.typ")),
        (
            {"currency": "USD", "dec_mark": ",", "sep_mark": "."},
            external("uuid:use-different-marks-currency.typ"),
        ),
        ({"currency": "USD", "force_sign": True}, external("uuid:force-sign-symbol-currency.typ")),
        ({"currency": "USD", "placement": "right"}, external("uuid:placement-currency.typ")),
        ({"currency": "USD", "incl_space": True}, external("uuid:include-currency.typ")),
        (
            {"currency": "USD", "force_sign": True, "placement": "right"},
            external("uuid:force-sign-and-currency.typ"),
        ),
        (
            {"currency": "USD", "use_subunits": False},
            external("uuid:use-subunits-false.typ"),
        ),
        ({"currency": "UZS"}, external("uuid:currency-uzs.typ")),
    ],
    ids=[
        "default-usd",
        "default-gbp",
        "just-top-row",
        "five-decimals",
        "drop-trailing-dec-mark",
        "no-separators",
        "accounting",
        "compact-euros",
        "scale-by-ten",
        "dollar-pattern",
        "different-marks",
        "force-sign",
        "placement-right",
        "include-space",
        "force-sign-and-currency",
        "use-subunits-false",
        "uzs",
    ],
)
def test_currency(table_check, args, result):
    df = pl.DataFrame(
        {
            "float": [
                0.0,
                100.0000001,
                1.69,
                1.0,
                10000000,
                1e20,
                0.0005009,
                None,
                -10.0000001,
                -1.3572354,
                -1.0,
                -10000000,
                float("NaN"),
                float("inf"),
                float("-inf"),
            ],
        }
    )

    table = TypTable(df).fmt_currency(**args)
    typst_table = table.to_typst()

    assert typst_table == result

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_currency_exponents(table_check):
    df = pl.DataFrame({"amount": [1234.567] * 6})
    table = (
        TypTable(df)
        .fmt_currency(rows=[0], currency="JPY")
        .fmt_currency(rows=[1], currency="BHD")
        .fmt_currency(rows=[2], currency="USD")
        .fmt_currency(rows=[3], currency="XAU")
        .fmt_currency(rows=[4], currency="JPY", decimals=2)
        .fmt_currency(rows=[5], currency="BHD", decimals=1, use_subunits=False)
    )
    result = table.to_typst()
    assert "[BD1,234.567]" in result
    assert result == external("uuid:ad15fca1-f87d-4d46-a5b3-9ec1797f57c7.typ")
    assert len(table_check(result)) == 0


def test_currency_bad_code():
    df = pl.DataFrame({"test": [10]})

    table = TypTable(df).fmt_currency(currency="TST")

    with pytest.raises(ValueError, match=r"'TST' is not a recognised"):
        table.to_typst()


def test_currency_use_subunits_false(table_check):
    df = pl.DataFrame({"float": [1234.56, 0.6, 2.5, 1e20, None]})

    table = TypTable(df).fmt_currency(currency="USD", use_subunits=False)
    typst_table = table.to_typst()

    # Subunits are dropped and the value is rounded to a whole number.
    assert r"[\$1,235]" in typst_table
    assert r"[\$1]" in typst_table
    assert r"[\$2]" in typst_table
    assert r"[\$100,000,000,000,000,000,000]" in typst_table
    assert "1,234.56" not in typst_table

    warnings = table_check(typst_table)

    assert len(warnings) == 0


@pytest.mark.parametrize(
    ("args", "result"),
    [
        ({}, external("uuid:default-bytes.typ")),
        ({"rows": [0]}, external("uuid:just-top-row-bytes.typ")),
        ({"decimals": 5}, external("uuid:five-decimals-bytes.typ")),
        ({"n_sigfig": 3}, external("uuid:three-sigfig-bytes.typ")),
        ({"drop_trailing_zeros": True}, external("uuid:drop-trailing-zeros-bytes.typ")),
        (
            {"drop_trailing_dec_mark": False, "decimals": 0},
            external("uuid:drop-trailing-dec-mark-bytes.typ"),
        ),
        ({"use_seps": False}, external("uuid:no-separators-bytes.typ")),
        ({"pattern": "${x}"}, external("uuid:dollar-pattern-bytes.typ")),
        ({"dec_mark": ",", "sep_mark": "."}, external("uuid:use-different-marks-bytes.typ")),
        ({"force_sign": True}, external("uuid:force-sign-symbol-bytes.typ")),
        ({"standard": "binary"}, external("uuid:binary-standard.typ")),
        ({"incl_space": False}, external("uuid:no-space-bytes.typ")),
        ({"standard": "binary", "decimals": 2}, external("uuid:binary-two-decimals.typ")),
    ],
    ids=[
        "default",
        "just-top-row",
        "five-decimals",
        "three-sigfig",
        "drop-trailing-zeros",
        "drop-trailing-dec-mark",
        "no-separators",
        "dollar-pattern",
        "different-marks",
        "force-sign",
        "binary-standard",
        "no-space",
        "binary-two-decimals",
    ],
)
def test_bytes(table_check, args, result):
    df = pl.DataFrame(
        {
            "bytes": [
                0,
                100,
                1000,
                1024,
                1000000,
                1048576,
                1000000000,
                1073741824,
                1000000000000,
                1099511627776,
                None,
                -100,
                -1000,
                -1048576,
            ],
        }
    )

    table = TypTable(df).fmt_bytes(**args)
    typst_table = table.to_typst()

    assert typst_table == result

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_bytes_special_values(table_check):
    """Test bytes formatter with inf, -inf, and nan values."""
    df = pl.DataFrame(
        {
            "bytes": [
                float("inf"),
                float("-inf"),
                float("nan"),
                1000.0,
            ],
        }
    )

    table = TypTable(df).fmt_bytes()
    typst_table = table.to_typst()

    assert typst_table == external("uuid:bytes-special-values.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


class TestLocaleFormatting:
    @pytest.mark.parametrize(
        ("locale", "expected"),
        [
            ("en-US", "1,234.50"),
            ("en-GB", "1,234.50"),
            ("de-DE", "1.234,50"),
            ("fr-FR", "1\u202f234,50"),
        ],
    )
    def test_number_locales(self, table_check, locale, expected):
        df = pl.DataFrame({"n": [1234.5]})
        table = TypTable(df)
        result = table.fmt_number(columns="n", locale=locale).to_typst()

        assert f"[{expected}]" in result
        assert len(table_check(result)) == 0

    def test_table_locale_applies_to_formatter(self, table_check):
        df = pl.DataFrame({"n": [1234.5]})
        table = TypTable(df, locale="de-DE")
        result = table.fmt_number(columns="n").to_typst()

        assert "[1.234,50]" in result
        assert len(table_check(result)) == 0

    def test_tab_options_locale_after_formatter(self, table_check):
        df = pl.DataFrame({"n": [1234.5]})
        table = TypTable(df)
        result = table.fmt_number(columns="n").tab_options(locale="de-DE").to_typst()

        assert "[1.234,50]" in result
        assert len(table_check(result)) == 0

    def test_tab_options_clears_locale_after_formatter(self, table_check):
        df = pl.DataFrame({"n": [1234.5]})
        table = TypTable(df, locale="de-DE").fmt_number(columns="n")
        result = table.tab_options(locale=None).to_typst()

        assert "[1,234.50]" in result
        assert len(table_check(result)) == 0

    def test_tab_options_clears_table_locale_but_keeps_per_call_locale(self, table_check):
        df = pl.DataFrame({"n": [1234.5]})
        result = (
            TypTable(df, locale="de-DE")
            .fmt_number(columns="n", locale="fr-FR")
            .tab_options(locale=None)
            .to_typst()
        )

        assert "[1\u202f234,50]" in result
        assert len(table_check(result)) == 0

    def test_per_call_locale_overrides_table_locale(self, table_check):
        df = pl.DataFrame({"n": [1234.5]})
        table = TypTable(df, locale="de-DE")
        result = table.fmt_number(columns="n", locale="en-US").to_typst()

        assert "[1,234.50]" in result
        assert len(table_check(result)) == 0

    def test_explicit_marks_override_locale(self, table_check):
        df = pl.DataFrame({"n": [1234.5]})
        table = TypTable(df)
        result = table.fmt_number(
            columns="n", locale="de-DE", sep_mark=",", dec_mark="."
        ).to_typst()

        assert "[1,234.50]" in result
        assert len(table_check(result)) == 0

    def test_use_seps_false_overrides_locale(self, table_check):
        df = pl.DataFrame({"n": [1234.5]})
        table = TypTable(df, locale="de-DE")
        result = table.fmt_number(columns="n", use_seps=False).to_typst()

        assert "[1234,50]" in result
        assert len(table_check(result)) == 0

    def test_locale_min_sep_threshold(self, table_check):
        df = pl.DataFrame({"n": [1234, 12345]})
        table = TypTable(df)
        result = table.fmt_number(columns="n", locale="es-ES", decimals=0).to_typst()

        assert "[1234]" in result
        assert "[12.345]" in result
        assert len(table_check(result)) == 0

    def test_explicit_min_sep_threshold_overrides_locale(self, table_check):
        df = pl.DataFrame({"n": [1234]})
        table = TypTable(df)
        result = table.fmt_number(
            columns="n", locale="es-ES", decimals=0, min_sep_threshold=1
        ).to_typst()

        assert "[1.234]" in result
        assert len(table_check(result)) == 0

    @pytest.mark.parametrize("locale", ["en-IN", "hi-IN"])
    def test_indian_grouping(self, table_check, locale):
        df = pl.DataFrame({"n": [12345678, 12345678]})
        table = TypTable(df)
        result = (
            table.fmt_number(columns="n", rows=[0], locale=locale, decimals=0)
            .fmt_integer(columns="n", rows=[1], locale=locale)
            .to_typst()
        )

        assert result.count("[1,23,45,678]") == 2
        assert len(table_check(result)) == 0

    def test_integer_locale(self, table_check):
        df = pl.DataFrame({"n": [1234567]})
        table = TypTable(df)
        result = table.fmt_integer(columns="n", locale="de-DE").to_typst()

        assert "[1.234.567]" in result
        assert len(table_check(result)) == 0

    @pytest.mark.parametrize(
        ("locale", "expected"),
        [("en-US", "[1,234.50%]"), ("de-DE", "[1.234,50 %]")],
    )
    def test_percentage_locale(self, table_check, locale, expected):
        df = pl.DataFrame({"n": [12.345]})
        table = TypTable(df)
        result = table.fmt_percentage(columns="n", locale=locale).to_typst()

        assert expected in result
        assert len(table_check(result)) == 0

    def test_percentage_explicit_affix_overrides_locale(self, table_check):
        df = pl.DataFrame({"n": [12.345]})
        table = TypTable(df)
        result = table.fmt_percentage(
            columns="n", locale="de-DE", placement="left", incl_space=False
        ).to_typst()

        assert "[%1.234,50]" in result
        assert len(table_check(result)) == 0

    @pytest.mark.parametrize(
        ("locale", "expected"),
        [
            ("en-US", r"[\$1,234.50]"),
            ("de-DE", r"[1.234,50 \$]"),
        ],
    )
    def test_currency_locale(self, table_check, locale, expected):
        df = pl.DataFrame({"n": [1234.5]})
        table = TypTable(df)
        result = table.fmt_currency(columns="n", currency="USD", locale=locale).to_typst()

        assert expected in result
        assert len(table_check(result)) == 0

    def test_currency_negative_and_accounting_locale(self, table_check):
        df = pl.DataFrame({"n": [-1234.5, -1234.5]})
        table = TypTable(df)
        result = (
            table.fmt_currency(columns="n", currency="USD", locale="en-US", rows=[0])
            .fmt_currency(columns="n", currency="USD", locale="de-DE", rows=[1])
            .to_typst()
        )

        assert r"[(\$1,234.50)]" in result
        assert r"[-1.234,50 \$]" in result
        assert len(table_check(result)) == 0

    def test_currency_explicit_accounting_and_placement_override_locale(self, table_check):
        df = pl.DataFrame({"n": [-1234.5]})
        table = TypTable(df)
        result = table.fmt_currency(
            columns="n",
            currency="USD",
            locale="en-US",
            accounting=False,
            placement="left",
            incl_space=False,
        ).to_typst()

        assert r"[-\$1,234.50]" in result
        assert len(table_check(result)) == 0

    def test_scientific_locale(self, table_check):
        df = pl.DataFrame({"n": [1234.5]})
        table = TypTable(df)
        result = table.fmt_scientific(columns="n", decimals=2, locale="de-DE").to_typst()

        assert "1,23 · 10#super[3]" in result
        assert len(table_check(result)) == 0

    def test_engineering_locale(self, table_check):
        df = pl.DataFrame({"n": [1234.5]})
        table = TypTable(df)
        result = table.fmt_engineering(columns="n", decimals=2, locale="de-DE").to_typst()

        assert "1,23 · 10#super[3]" in result
        assert len(table_check(result)) == 0

    def test_scientific_explicit_dec_mark_overrides_locale(self, table_check):
        df = pl.DataFrame({"n": [1234.5]})
        table = TypTable(df)
        result = table.fmt_scientific(
            columns="n", decimals=2, locale="de-DE", dec_mark="."
        ).to_typst()

        assert "1.23 · 10#super[3]" in result
        assert len(table_check(result)) == 0

    def test_scientific_drops_locale_decimal_mark(self, table_check):
        df = pl.DataFrame({"n": [1000.0]})
        table = TypTable(df)
        result = table.fmt_scientific(
            columns="n", decimals=2, drop_trailing_zeros=True, locale="de-DE"
        ).to_typst()

        assert "[1 · 10#super[3]]" in result
        assert len(table_check(result)) == 0

    def test_bytes_locale(self, table_check):
        df = pl.DataFrame({"n": [1500]})
        table = TypTable(df)
        result = table.fmt_bytes(columns="n", locale="de-DE").to_typst()

        assert "[1,5 kB]" in result
        assert len(table_check(result)) == 0

    def test_bytes_explicit_incl_space(self, table_check):
        df = pl.DataFrame({"n": [1500]})
        table = TypTable(df)
        result = table.fmt_bytes(columns="n", locale="de-DE", incl_space=False).to_typst()

        assert "[1,5kB]" in result
        assert len(table_check(result)) == 0

    def test_pandas_backend_locale(self, table_check):
        df = pl.DataFrame({"n": [1234.5]}).to_pandas()
        table = TypTable(df)
        result = table.fmt_number(columns="n", locale="de-DE").to_typst()

        assert "[1.234,50]" in result
        assert len(table_check(result)) == 0

    def test_invalid_per_call_locale_raises(self):
        df = pl.DataFrame({"n": [1234.5]})
        table = TypTable(df)

        with pytest.raises(ValueError, match="'xx-YY' is not a recognised locale"):
            table.fmt_number(columns="n", locale="xx-YY")

    def test_locale_formatting_snapshot(self, table_check):
        df = pl.DataFrame(
            {
                "item": ["Widget", "Gadget"],
                "revenue": [-1234.5, 9876.5],
                "margin": [0.1234, 0.5],
                "units": [1234567, 987654],
                "sci": [1234.5, 0.00123],
                "eng": [1234.5, 0.00123],
                "storage": [1500, 2500000],
            }
        )
        table = (
            TypTable(df, locale="de-DE")
            .fmt_currency(columns="revenue", currency="EUR")
            .fmt_percentage(columns="margin", decimals=1)
            .fmt_integer(columns="units", locale="en-IN")
            .fmt_scientific(columns="sci", decimals=2)
            .fmt_engineering(columns="eng", decimals=2)
            .fmt_bytes(columns="storage")
        )
        result = table.to_typst()

        assert result == external("uuid:locale-formatting.typ")
        assert len(table_check(result)) == 0

"""Tests for `TypTable.data_color()` numeric sequential colour scales."""

from decimal import Decimal

import narwhals as nw
import polars as pl
import pytest
from inline_snapshot import external

from typ_tables import TypTable, locators, style


class TestDataColorBasic:
    def test_single_column_inferred_domain(self, table_check):
        df = pl.DataFrame({"value": [1, 2, 3, 4, 5]})
        table = TypTable(df).data_color(columns="value")
        result = table.to_typst()

        assert result == external("uuid:data-color-basic-1.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_multiple_columns(self, table_check):
        df = pl.DataFrame({"a": [1, 2, 3], "b": [10, 20, 30]})
        table = TypTable(df).data_color(columns=["a", "b"])
        result = table.to_typst()

        assert result == external("uuid:data-color-basic-2.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_all_columns_by_default(self, table_check):
        df = pl.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
        table = TypTable(df).data_color()
        result = table.to_typst()

        assert result == external("uuid:data-color-basic-3.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_explicit_palette_list(self, table_check):
        df = pl.DataFrame({"value": [1, 2, 3]})
        table = TypTable(df).data_color(columns="value", palette=["#000000", "#ffffff"])
        result = table.to_typst()

        assert result == external("uuid:data-color-basic-4.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_alpha_palette_stops(self, table_check):
        df = pl.DataFrame({"value": [1, 2]})
        result = (
            TypTable(df).data_color(columns="value", palette=["#00000080", "#ffffff80"]).to_typst()
        )

        assert 'fill: rgb("#00000080")' in result
        assert 'fill: rgb("#ffffff80")' in result
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_named_palette(self, table_check):
        df = pl.DataFrame({"value": [1, 2, 3]})
        table = TypTable(df).data_color(columns="value", palette="reds")
        result = table.to_typst()

        assert result == external("uuid:data-color-basic-5.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_reverse(self, table_check):
        df = pl.DataFrame({"value": [1, 2, 3]})
        table = TypTable(df).data_color(columns="value", reverse=True)
        result = table.to_typst()

        assert result == external("uuid:data-color-basic-6.typ")
        warnings = table_check(result)
        assert len(warnings) == 0


class TestDataColorDomain:
    def test_explicit_domain(self, table_check):
        df = pl.DataFrame({"value": [1, 5, 10]})
        table = TypTable(df).data_color(columns="value", domain=(0, 10))
        result = table.to_typst()

        assert result == external("uuid:data-color-domain-1.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_constant_domain(self, table_check):
        df = pl.DataFrame({"value": [5, 5, 5]})
        table = TypTable(df).data_color(columns="value", domain=(5, 5))
        result = table.to_typst()

        assert result == external("uuid:data-color-domain-2.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_domain_from_rows_subset(self, table_check):
        df = pl.DataFrame({"value": [1, 2, 3, 100, 200]})
        table = TypTable(df).data_color(columns="value", rows=[0, 1, 2])
        result = table.to_typst()

        assert result == external("uuid:data-color-domain-3.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_domain_low_equals_high(self, table_check):
        df = pl.DataFrame({"value": [5, 5, 5]})
        table = TypTable(df).data_color(columns="value")
        result = table.to_typst()

        assert result == external("uuid:data-color-domain-4.typ")
        warnings = table_check(result)
        assert len(warnings) == 0


class TestDataColorMissing:
    def test_missing_values_unstyled(self, table_check):
        df = pl.DataFrame({"value": [1, None, 3]})
        table = TypTable(df).data_color(columns="value")
        result = table.to_typst()

        assert result == external("uuid:data-color-missing-1.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_missing_fill(self, table_check):
        df = pl.DataFrame({"value": [1, None, 3]})
        table = TypTable(df).data_color(columns="value", missing_fill="#cccccc")
        result = table.to_typst()

        assert result == external("uuid:data-color-missing-2.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_all_missing_column(self, table_check):
        df = pl.DataFrame({"value": [None, None, None]}, schema={"value": pl.Int64})
        table = TypTable(df).data_color(columns="value", missing_fill="#cccccc")
        result = table.to_typst()

        assert result == external("uuid:data-color-missing-3.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_all_missing_non_numeric_column(self, table_check):
        pd = pytest.importorskip("pandas")
        df = pd.DataFrame({"value": pd.Series([None, None, None], dtype="object")})
        table = TypTable(df).data_color(columns="value", missing_fill="#cccccc")
        result = table.to_typst()

        assert result == external("uuid:data-color-missing-5.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_nan_values(self, table_check):
        df = pl.DataFrame({"value": [1.0, float("nan"), 3.0]})
        table = TypTable(df).data_color(columns="value")
        result = table.to_typst()

        assert result == external("uuid:data-color-missing-4.typ")
        warnings = table_check(result)
        assert len(warnings) == 0


class TestDataColorInfinities:
    def test_positive_infinity_clamps_high(self, table_check):
        df = pl.DataFrame({"value": [1.0, float("inf"), 3.0]})
        table = TypTable(df).data_color(columns="value", domain=(0, 10))
        result = table.to_typst()

        assert result == external("uuid:data-color-inf-1.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_negative_infinity_clamps_low(self, table_check):
        df = pl.DataFrame({"value": [1.0, float("-inf"), 3.0]})
        table = TypTable(df).data_color(columns="value", domain=(0, 10))
        result = table.to_typst()

        assert result == external("uuid:data-color-inf-2.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_out_of_domain_finite_is_missing(self, table_check):
        df = pl.DataFrame({"value": [1.0, 100.0, 3.0]})
        table = TypTable(df).data_color(columns="value", domain=(0, 10))
        result = table.to_typst()

        assert result == external("uuid:data-color-inf-3.typ")
        warnings = table_check(result)
        assert len(warnings) == 0


class TestDataColorBooleans:
    def test_boolean_column(self, table_check):
        df = pl.DataFrame({"flag": [True, False, True]})
        table = TypTable(df).data_color(columns="flag")
        result = table.to_typst()

        assert result == external("uuid:data-color-bool-1.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_boolean_column_with_missing(self, table_check):
        df = pl.DataFrame({"flag": [True, None, False]}, schema={"flag": pl.Boolean})
        table = TypTable(df).data_color(columns="flag", missing_fill="#cccccc")
        result = table.to_typst()

        assert result == external("uuid:data-color-bool-2.typ")
        warnings = table_check(result)
        assert len(warnings) == 0


class TestDataColorRows:
    def test_row_selector_list(self, table_check):
        df = pl.DataFrame({"value": [1, 2, 3, 4, 5]})
        table = TypTable(df).data_color(columns="value", rows=[0, 2, 4])
        result = table.to_typst()

        assert result == external("uuid:data-color-rows-1.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_row_selector_expression(self, table_check):
        df = pl.DataFrame({"value": [1, 2, 3, 4, 5]})
        table = TypTable(df).data_color(columns="value", rows=nw.col("value") > 2)
        result = table.to_typst()

        assert result == external("uuid:data-color-rows-2.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_row_selector_mask(self, table_check):
        df = pl.DataFrame({"value": [1, 2, 3, 4, 5]})
        table = TypTable(df).data_color(columns="value", rows=[True, False, True, False, True])
        result = table.to_typst()

        assert result == external("uuid:data-color-rows-3.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_empty_rows_noop(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        table = TypTable(df).data_color(columns="value", rows=[])
        result = table.to_typst()

        # Should produce the same output as no data_color call
        table_no_color = TypTable(df)
        assert result == table_no_color.to_typst()


class TestDataColorValidation:
    def test_non_numeric_column_rejected(self):
        df = pl.DataFrame({"name": ["a", "b", "c"]})
        with pytest.raises(ValueError, match="non-numeric"):
            TypTable(df).data_color(columns="name")

    def test_invalid_palette_name(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        with pytest.raises(ValueError, match="Unknown palette"):
            TypTable(df).data_color(columns="value", palette="nonexistent")

    def test_invalid_palette_too_few_stops(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        with pytest.raises(ValueError, match="at least two"):
            TypTable(df).data_color(columns="value", palette=["#000000"])

    def test_invalid_empty_palette_list(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        with pytest.raises(ValueError, match="at least two"):
            TypTable(df).data_color(columns="value", palette=[])

    def test_invalid_empty_palette_name(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        with pytest.raises(ValueError, match="Unknown palette"):
            TypTable(df).data_color(columns="value", palette="")

    def test_invalid_palette_color(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        with pytest.raises(ValueError, match="Invalid colour"):
            TypTable(df).data_color(columns="value", palette=["#000000", "not-a-color"])

    def test_invalid_domain_length(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        with pytest.raises(ValueError, match="domain"):
            TypTable(df).data_color(columns="value", domain=(0,))  # pyrefly: ignore[bad-argument-type]

    def test_invalid_domain_low_greater_than_high(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        with pytest.raises(ValueError, match=r"low.*high"):
            TypTable(df).data_color(columns="value", domain=(10, 0))

    def test_invalid_domain_non_finite(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        with pytest.raises(ValueError, match="finite"):
            TypTable(df).data_color(columns="value", domain=(0, float("inf")))

    def test_invalid_domain_boolean(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        with pytest.raises(TypeError, match="boolean"):
            TypTable(df).data_color(columns="value", domain=(False, True))

    def test_invalid_domain_string_bound(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        with pytest.raises(TypeError, match="must be a number"):
            TypTable(df).data_color(columns="value", domain=("0", 10))  # pyrefly: ignore[bad-argument-type]

    def test_decimal_domain(self, table_check):
        df = pl.DataFrame({"value": [Decimal("1.5"), Decimal("2.5")]})
        result = (
            TypTable(df)
            .data_color(columns="value", domain=(Decimal("1.5"), Decimal("2.5")))
            .to_typst()
        )

        assert 'fill: rgb("#f7fbff")' in result
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_decimal_column(self, table_check):
        df = pl.DataFrame({"value": [Decimal("1.5"), Decimal("2.5"), Decimal("3.5")]})
        table = TypTable(df).data_color(columns="value")
        result = table.to_typst()

        assert result == external("uuid:data-color-decimal-1.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_infinite_excluded_from_inferred_domain(self, table_check):
        df = pl.DataFrame({"value": [1.0, float("inf"), 3.0]})
        table = TypTable(df).data_color(columns="value")
        result = table.to_typst()

        assert result == external("uuid:data-color-inf-4.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_all_infinite_column(self, table_check):
        df = pl.DataFrame({"value": [float("inf"), float("inf"), float("inf")]})
        table = TypTable(df).data_color(columns="value", missing_fill="#cccccc")
        result = table.to_typst()

        assert result == external("uuid:data-color-inf-5.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_invalid_missing_fill(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        with pytest.raises(ValueError, match="Invalid missing_fill colour"):
            TypTable(df).data_color(columns="value", missing_fill="not-a-color")

    def test_validation_does_not_mutate_state(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        table = TypTable(df)
        with pytest.raises(ValueError, match="Unknown palette"):
            table.data_color(columns="value", palette="nonexistent")
        assert table.to_typst() == TypTable(df).to_typst()


class TestDataColorInteraction:
    def test_tab_style_before_data_color(self, table_check):
        df = pl.DataFrame({"value": [1, 2, 3]})
        table = (
            TypTable(df)
            .tab_style(cell=style.CellStyle(fill="red"), locator=locators.LocBody())
            .data_color(columns="value")
        )
        result = table.to_typst()

        assert result == external("uuid:data-color-interaction-1.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_tab_style_after_data_color(self, table_check):
        df = pl.DataFrame({"value": [1, 2, 3]})
        table = (
            TypTable(df)
            .data_color(columns="value")
            .tab_style(cell=style.CellStyle(fill="red"), locator=locators.LocBody())
        )
        result = table.to_typst()

        assert result == external("uuid:data-color-interaction-2.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_multiple_data_color_calls(self, table_check):
        df = pl.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
        table = TypTable(df).data_color(columns="a").data_color(columns="b", palette="reds")
        result = table.to_typst()

        assert result == external("uuid:data-color-interaction-3.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_styling_based_on_source_before_formatting(self, table_check):
        df = pl.DataFrame({"value": [1, 2, 3]})
        table = TypTable(df).fmt_number(columns="value", decimals=0).data_color(columns="value")
        result = table.to_typst()

        assert result == external("uuid:data-color-interaction-4.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_styling_based_on_source_before_sub_missing(self, table_check):
        df = pl.DataFrame({"value": [1, None, 3]})
        result = (
            TypTable(df)
            .sub_missing(missing_text="missing")
            .data_color(columns="value", missing_fill="#cccccc")
            .to_typst()
        )

        assert "[missing]" in result
        assert 'fill: rgb("#cccccc")' in result
        assert 'fill: rgb("#f7fbff")' in result
        assert 'fill: rgb("#08306b")' in result
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_later_data_color_overrides_earlier_fill(self, table_check):
        df = pl.DataFrame({"value": [1, None, 3]})
        result = (
            TypTable(df)
            .data_color(
                columns="value",
                palette=["#000000", "#000000"],
                missing_fill="#000000",
            )
            .data_color(columns="value", palette=["#ffffff", "#ffffff"])
            .to_typst()
        )

        assert 'fill: rgb("#ffffff")' in result
        # The missing cell got no second fill, so the earlier fill remains.
        assert 'fill: rgb("#000000")' in result
        warnings = table_check(result)
        assert len(warnings) == 0


class TestDataColorStubAndGroups:
    def test_stub_columns_not_colored(self, table_check):
        df = pl.DataFrame({"name": ["a", "b", "c"], "value": [1, 2, 3]})
        table = TypTable(df, rowname_col="name").data_color()
        result = table.to_typst()

        assert result == external("uuid:data-color-stub-1.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_row_group_not_colored(self, table_check):
        df = pl.DataFrame(
            {"group": ["g1", "g1", "g2"], "name": ["a", "b", "c"], "value": [1, 2, 3]}
        )
        table = TypTable(df, rowname_col="name", groupname_col="group").data_color()
        result = table.to_typst()

        assert result == external("uuid:data-color-stub-2.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_summary_rows_not_colored(self, table_check):
        df = pl.DataFrame({"group": ["g1", "g1"], "name": ["a", "b"], "value": [1, 2]})
        table = (
            TypTable(df, rowname_col="name", groupname_col="group")
            .summary_rows(fns={"Total": nw.col("value").sum()})
            .data_color()
        )
        result = table.to_typst()

        assert result == external("uuid:data-color-stub-3.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_header_and_footer_not_colored(self, table_check):
        df = pl.DataFrame({"value": [1, 2, 3]})
        result = (
            TypTable(df)
            .tab_header("Colour test")
            .tab_footer("Colour note")
            .data_color(columns="value")
            .to_typst()
        )

        header_line = next(line for line in result.splitlines() if "Colour test" in line)
        footer_line = next(line for line in result.splitlines() if "Colour note" in line)
        assert "fill:" not in header_line
        assert "fill:" not in footer_line
        warnings = table_check(result)
        assert len(warnings) == 0


class TestDataColorPandas:
    def test_pandas_backend(self, table_check):
        pd = pytest.importorskip("pandas")
        df = pd.DataFrame({"value": [1, 2, 3]})
        table = TypTable(df).data_color(columns="value")
        result = table.to_typst()

        assert result == external("uuid:data-color-pandas-1.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_pandas_nullable_dtypes(self, table_check):
        pd = pytest.importorskip("pandas")
        df = pd.DataFrame({"value": pd.Series([1, None, 3], dtype="Int64")})
        table = TypTable(df).data_color(columns="value")
        result = table.to_typst()

        assert result == external("uuid:data-color-pandas-2.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

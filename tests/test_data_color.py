"""Tests for `TypTable.data_color()` colour scales."""

from datetime import date, datetime, time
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


class TestDataColorAutocolorText:
    def test_light_and_dark_backgrounds_choose_contrast_text(self, table_check):
        df = pl.DataFrame({"value": [1, 2]})
        result = (
            TypTable(df)
            .data_color(columns="value", palette=["#ffffff", "#000000"], domain=(1, 2))
            .to_typst()
        )

        lines = [line for line in result.splitlines() if "table.cell" in line]
        # value 1 is white -> black text; value 2 is black -> white text
        assert 'fill: rgb("#ffffff")' in lines[1]
        assert 'text(fill: rgb("#000000"))[1]' in lines[1]
        assert 'fill: rgb("#000000")' in lines[2]
        assert 'text(fill: rgb("#ffffff"))[2]' in lines[2]
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_midpoint_palette_colour_gets_black_text(self, table_check):
        df = pl.DataFrame({"value": [0, 1, 2]})
        result = (
            TypTable(df)
            .data_color(columns="value", palette=["#000000", "#ffffff"], domain=(0, 2))
            .to_typst()
        )

        lines = [line for line in result.splitlines() if "table.cell" in line]
        # Midpoint interpolates to #808080, which is light enough for black text.
        assert 'fill: rgb("#808080")' in lines[2]
        assert 'text(fill: rgb("#000000"))[1]' in lines[2]
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_contrast_threshold_tie_is_deterministic(self, table_check):
        df = pl.DataFrame({"value": [117, 118]})
        result = (
            TypTable(df)
            .data_color(columns="value", palette=["#757575", "#767676"], domain=(117, 118))
            .to_typst()
        )

        lines = [line for line in result.splitlines() if "table.cell" in line]
        # Gray 117 is below the contrast threshold -> white text; 118 -> black.
        assert 'fill: rgb("#757575")' in lines[1]
        assert 'text(fill: rgb("#ffffff"))[117]' in lines[1]
        assert 'fill: rgb("#767676")' in lines[2]
        assert 'text(fill: rgb("#000000"))[118]' in lines[2]
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_translucent_background_composited_over_white(self, table_check):
        df = pl.DataFrame({"value": [1, 2]})
        result = (
            TypTable(df).data_color(columns="value", palette=["#00000080", "#00000080"]).to_typst()
        )

        # 50% black over white is mid-grey, so black text rather than white.
        assert 'fill: rgb("#00000080")' in result
        assert 'text(fill: rgb("#000000"))[1]' in result
        assert 'text(fill: rgb("#000000"))[2]' in result
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_missing_fill_gets_contrast_text(self, table_check):
        df = pl.DataFrame({"value": [1, None, 3]})
        result = TypTable(df).data_color(columns="value", missing_fill="#000000").to_typst()

        lines = [line for line in result.splitlines() if "table.cell" in line]
        assert 'fill: rgb("#000000")' in lines[2]
        assert 'text(fill: rgb("#ffffff"))[]' in lines[2]
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_missing_without_fill_preserves_text_style(self, table_check):
        df = pl.DataFrame({"value": [1, None, 3]})
        result = (
            TypTable(df)
            .tab_style(
                text=style.TextStyle(fill="red"),
                locator=locators.LocBody(columns="value", rows=[1]),
            )
            .data_color(columns="value")
            .to_typst()
        )

        lines = [line for line in result.splitlines() if "table.cell" in line]
        assert "text(fill: red)[]" in lines[2]
        assert "table.cell(fill:" not in lines[2]
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_autocolor_text_false_leaves_text_unchanged(self, table_check):
        df = pl.DataFrame({"value": [1, 2]})
        result = (
            TypTable(df)
            .data_color(
                columns="value",
                palette=["#ffffff", "#000000"],
                autocolor_text=False,
            )
            .to_typst()
        )

        assert "#text(" not in result
        assert 'fill: rgb("#ffffff")' in result
        assert 'fill: rgb("#000000")' in result
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_tab_style_text_before_data_color(self, table_check):
        df = pl.DataFrame({"value": [1, 2]})
        result = (
            TypTable(df)
            .tab_style(
                text=style.TextStyle(fill="red"),
                locator=locators.LocBody(columns="value", rows=[0]),
            )
            .data_color(
                columns="value",
                palette=["#000000", "#000000"],
                domain=(1, 2),
            )
            .to_typst()
        )

        lines = [line for line in result.splitlines() if "table.cell" in line]
        # Generated contrast text wins when data_color() is called later.
        assert 'text(fill: rgb("#ffffff"))[1]' in lines[1]
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_tab_style_text_after_data_color(self, table_check):
        df = pl.DataFrame({"value": [1, 2]})
        result = (
            TypTable(df)
            .data_color(
                columns="value",
                palette=["#000000", "#000000"],
                domain=(1, 2),
            )
            .tab_style(
                text=style.TextStyle(fill="red"),
                locator=locators.LocBody(columns="value", rows=[0]),
            )
            .to_typst()
        )

        lines = [line for line in result.splitlines() if "table.cell" in line]
        # Later tab_style() text fill wins over generated contrast text.
        assert "text(fill: red)[1]" in lines[1]
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_tab_style_fill_after_data_color_keeps_contrast_text(self, table_check):
        df = pl.DataFrame({"value": [1, 2]})
        result = (
            TypTable(df)
            .data_color(
                columns="value",
                palette=["#ffffff", "#ffffff"],
                domain=(1, 2),
            )
            .tab_style(
                cell=style.CellStyle(fill="red"),
                locator=locators.LocBody(columns="value", rows=[0]),
            )
            .to_typst()
        )

        lines = [line for line in result.splitlines() if "table.cell" in line]
        # Background is overridden to red, but text contrast is still computed
        # from the data_color() fill (white -> black text).
        assert "fill: red" in lines[1]
        assert 'text(fill: rgb("#000000"))[1]' in lines[1]
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_multiple_data_color_calls_and_later_missing_preservation(self, table_check):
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

        lines = [line for line in result.splitlines() if "table.cell" in line]
        # Non-missing cells get the later white fill with black text.
        assert 'fill: rgb("#ffffff")' in lines[1]
        assert 'text(fill: rgb("#000000"))[1]' in lines[1]
        assert 'fill: rgb("#ffffff")' in lines[3]
        assert 'text(fill: rgb("#000000"))[3]' in lines[3]
        # Missing cell receives no rule from the later call; both earlier fill
        # and its contrast text are preserved.
        assert 'fill: rgb("#000000")' in lines[2]
        assert 'text(fill: rgb("#ffffff"))[]' in lines[2]
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_autocolor_snapshot_polars(self, table_check):
        df = pl.DataFrame({"value": [1, None, 3]})
        table = TypTable(df).data_color(
            columns="value",
            palette=["#ffffff", "#000000"],
            missing_fill="#cccccc",
        )
        result = table.to_typst()

        assert result == external("uuid:data-color-autocolor-1.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_autocolor_snapshot_pandas(self, table_check):
        pd = pytest.importorskip("pandas")
        df = pd.DataFrame({"value": [1, None, 3]})
        table = TypTable(df).data_color(
            columns="value",
            palette=["#ffffff", "#000000"],
            missing_fill="#cccccc",
        )
        result = table.to_typst()

        assert result == external("uuid:data-color-autocolor-2.typ")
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
    def test_unsupported_column_rejected(self):
        df = pl.DataFrame({"list_col": [[1, 2], [3, 4]]})
        with pytest.raises(ValueError, match="unsupported"):
            TypTable(df).data_color(columns="list_col")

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


class TestDataColorCategorical:
    def test_string_column_first_appearance_order(self, table_check):
        df = pl.DataFrame({"name": ["alice", "bob", "alice", "charlie"]})
        table = TypTable(df).data_color(columns="name", palette=["#ff0000", "#00ff00", "#0000ff"])
        result = table.to_typst()

        assert result == external("uuid:data-color-cat-1.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_repeated_values_same_color(self, table_check):
        df = pl.DataFrame({"name": ["alice", "bob", "alice"]})
        result = TypTable(df).data_color(columns="name", palette=["#ff0000", "#00ff00"]).to_typst()

        # alice appears twice, both should have the same fill
        lines = [line for line in result.splitlines() if "alice" in line]
        assert len(lines) == 2
        # Both alice lines should have the same fill color
        assert lines[0] == lines[1]
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_fewer_categories_than_palette_stops(self, table_check):
        df = pl.DataFrame({"name": ["a", "b"]})
        # 2 categories, 4 palette stops → truncate to first 2
        table = TypTable(df).data_color(
            columns="name", palette=["#ff0000", "#00ff00", "#0000ff", "#ffff00"]
        )
        result = table.to_typst()

        assert 'fill: rgb("#ff0000")' in result
        assert 'fill: rgb("#00ff00")' in result
        assert 'fill: rgb("#0000ff")' not in result
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_more_categories_than_palette_stops(self, table_check):
        df = pl.DataFrame({"name": ["a", "b", "c", "d", "e"]})
        # 5 categories, 3 palette stops → interpolate through whole palette
        table = TypTable(df).data_color(columns="name", palette=["#ff0000", "#00ff00", "#0000ff"])
        result = table.to_typst()

        assert result == external("uuid:data-color-cat-2.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_multiple_columns_mixed_categories(self, table_check):
        df = pl.DataFrame({"fruit": ["apple", "banana", "apple"], "color": ["red", "blue", "red"]})
        table = TypTable(df).data_color(columns=["fruit", "color"], palette=["#ff0000", "#00ff00"])
        result = table.to_typst()

        assert result == external("uuid:data-color-cat-3.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_ordered_categorical_enum_with_unused_levels(self, table_check):
        df = pl.DataFrame({"cat": ["a", "b"]}, schema={"cat": pl.Enum(["a", "b", "c", "d"])})
        # Enum has declared levels [a, b, c, d], all should get colors even though c, d unused
        table = TypTable(df).data_color(
            columns="cat", palette=["#ff0000", "#00ff00", "#0000ff", "#ffff00"]
        )
        result = table.to_typst()

        # a → #ff0000, b → #00ff00 (first two of 4 palette stops, truncated to 4 categories)
        assert 'fill: rgb("#ff0000")' in result
        assert 'fill: rgb("#00ff00")' in result
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_unordered_categorical(self, table_check):
        pd = pytest.importorskip("pandas")
        df = pd.DataFrame({"cat": pd.Categorical(["b", "a", "b"], categories=["a", "b", "c"])})
        table = TypTable(df).data_color(columns="cat", palette=["#ff0000", "#00ff00"])
        result = table.to_typst()

        # Unordered categorical: first-appearance order → b first, then a
        assert result == external("uuid:data-color-cat-4.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_ordered_pandas_categorical(self, table_check):
        pd = pytest.importorskip("pandas")
        df = pd.DataFrame(
            {"cat": pd.Categorical(["b", "a"], categories=["a", "b", "c"], ordered=True)}
        )
        table = TypTable(df).data_color(columns="cat", palette=["#ff0000", "#00ff00", "#0000ff"])
        result = table.to_typst()

        # Ordered categorical: declared order [a, b, c], so a→#ff0000, b→#00ff00
        assert 'fill: rgb("#ff0000")' in result  # a
        assert 'fill: rgb("#00ff00")' in result  # b
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_date_column_sorted_by_value(self, table_check):
        df = pl.DataFrame({"d": [date(2024, 1, 3), date(2024, 1, 1), date(2024, 1, 2)]})
        table = TypTable(df).data_color(columns="d", palette=["#ff0000", "#00ff00", "#0000ff"])
        result = table.to_typst()

        # Dates sorted by value: 2024-01-01 → #ff0000, 2024-01-02 → #00ff00, 2024-01-03 → #0000ff
        assert result == external("uuid:data-color-cat-5.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_datetime_column_sorted_by_value(self, table_check):
        df = pl.DataFrame(
            {"dt": [datetime(2024, 1, 1, 12), datetime(2024, 1, 1, 10), datetime(2024, 1, 1, 11)]}
        )
        table = TypTable(df).data_color(columns="dt", palette=["#ff0000", "#00ff00", "#0000ff"])
        result = table.to_typst()

        assert result == external("uuid:data-color-cat-6.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_time_column_sorted_by_value(self, table_check):
        df = pl.DataFrame({"t": [time(15, 0), time(9, 0), time(12, 0)]})
        table = TypTable(df).data_color(columns="t", palette=["#ff0000", "#00ff00", "#0000ff"])
        result = table.to_typst()

        assert result == external("uuid:data-color-cat-7.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_categorical_domain_list(self, table_check):
        df = pl.DataFrame({"name": ["alice", "bob", "charlie"]})
        # Explicit domain overrides first-appearance ordering
        table = TypTable(df).data_color(
            columns="name",
            palette=["#ff0000", "#00ff00", "#0000ff"],
            domain=["charlie", "alice", "bob"],
        )
        result = table.to_typst()

        # charlie → #ff0000, alice → #00ff00, bob → #0000ff
        assert result == external("uuid:data-color-cat-8.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_categorical_domain_out_of_domain_values(self, table_check):
        df = pl.DataFrame({"name": ["alice", "bob", "charlie"]})
        # Domain only includes alice and bob; charlie is out-of-domain → treated as missing
        table = TypTable(df).data_color(
            columns="name",
            palette=["#ff0000", "#00ff00"],
            domain=["alice", "bob"],
            missing_fill="#cccccc",
        )
        result = table.to_typst()

        assert 'fill: rgb("#ff0000")' in result  # alice
        assert 'fill: rgb("#00ff00")' in result  # bob
        assert 'fill: rgb("#cccccc")' in result  # charlie (out-of-domain → missing_fill)
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_categorical_missing_values(self, table_check):
        df = pl.DataFrame({"name": ["alice", None, "bob"]}, schema={"name": pl.String})
        table = TypTable(df).data_color(
            columns="name", palette=["#ff0000", "#00ff00"], missing_fill="#cccccc"
        )
        result = table.to_typst()

        assert 'fill: rgb("#ff0000")' in result  # alice
        assert 'fill: rgb("#00ff00")' in result  # bob
        assert 'fill: rgb("#cccccc")' in result  # None → missing_fill
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_categorical_missing_unstyled(self, table_check):
        df = pl.DataFrame({"name": ["alice", None, "bob"]}, schema={"name": pl.String})
        table = TypTable(df).data_color(columns="name", palette=["#ff0000", "#00ff00"])
        result = table.to_typst()

        # None should have no fill
        assert result == external("uuid:data-color-cat-9.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_reverse_categorical(self, table_check):
        df = pl.DataFrame({"name": ["a", "b", "c"]})
        table = TypTable(df).data_color(
            columns="name", palette=["#ff0000", "#00ff00", "#0000ff"], reverse=True
        )
        result = table.to_typst()

        # Reversed palette: #0000ff, #00ff00, #ff0000 → a→#0000ff, b→#00ff00, c→#ff0000
        assert result == external("uuid:data-color-cat-10.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_mixed_numeric_and_categorical_columns(self, table_check):
        df = pl.DataFrame({"num": [1, 2, 3], "name": ["a", "b", "c"]})
        table = TypTable(df).data_color(columns=["num", "name"], palette=["#ff0000", "#00ff00"])
        result = table.to_typst()

        # num uses numeric scale, name uses categorical
        assert result == external("uuid:data-color-cat-11.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_pandas_string_column(self, table_check):
        pd = pytest.importorskip("pandas")
        df = pd.DataFrame({"name": ["alice", "bob", "alice"]})
        table = TypTable(df).data_color(columns="name", palette=["#ff0000", "#00ff00"])
        result = table.to_typst()

        assert result == external("uuid:data-color-cat-12.typ")
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_row_selector_order_does_not_affect_inference(self, table_check):
        df = pl.DataFrame({"name": ["a", "b", "c", "d"]})
        # rows=[2, 0] should produce the same mapping as rows=[0, 2]
        # because first-appearance order follows table row order
        result_asc = (
            TypTable(df)
            .data_color(columns="name", rows=[0, 2], palette=["#ff0000", "#00ff00"])
            .to_typst()
        )
        result_desc = (
            TypTable(df)
            .data_color(columns="name", rows=[2, 0], palette=["#ff0000", "#00ff00"])
            .to_typst()
        )

        assert result_asc == result_desc
        warnings = table_check(result_asc)
        assert len(warnings) == 0

    def test_polars_pandas_identical_output(self):
        pd = pytest.importorskip("pandas")
        data = {"name": ["alice", "bob", "alice", "charlie"]}

        pl_result = (
            TypTable(pl.DataFrame(data))
            .data_color(columns="name", palette=["#ff0000", "#00ff00", "#0000ff"])
            .to_typst()
        )
        pd_result = (
            TypTable(pd.DataFrame(data))
            .data_color(columns="name", palette=["#ff0000", "#00ff00", "#0000ff"])
            .to_typst()
        )

        assert pl_result == pd_result


class TestDataColorCategoricalValidation:
    def test_invalid_categorical_domain_type(self):
        df = pl.DataFrame({"name": ["a", "b", "c"]})
        with pytest.raises((ValueError, TypeError), match="domain"):
            TypTable(df).data_color(columns="name", domain=123)  # pyrefly: ignore[bad-argument-type]

    def test_invalid_categorical_domain_not_list(self):
        df = pl.DataFrame({"name": ["a", "b", "c"]})
        with pytest.raises((ValueError, TypeError), match="domain"):
            TypTable(df).data_color(columns="name", domain=("a", "b"))  # pyrefly: ignore[bad-argument-type]

    def test_mixed_type_column_rejected(self):
        pd = pytest.importorskip("pandas")
        df = pd.DataFrame({"mixed": pd.Series([1, "a", 2.5], dtype="object")})
        with pytest.raises(ValueError, match=r"mixed|unsupported|invalid"):
            TypTable(df).data_color(columns="mixed")

    def test_unsupported_dtype_rejected(self):
        df = pl.DataFrame({"list_col": [[1, 2], [3, 4]]})
        with pytest.raises(ValueError, match=r"unsupported|invalid|non-numeric"):
            TypTable(df).data_color(columns="list_col")

    def test_categorical_domain_with_numeric_column(self):
        df = pl.DataFrame({"value": [1, 2, 3]})
        # A list domain on a numeric column should be rejected
        with pytest.raises((ValueError, TypeError), match="domain"):
            TypTable(df).data_color(columns="value", domain=["a", "b", "c"])

    def test_numeric_domain_with_categorical_column(self):
        df = pl.DataFrame({"name": ["a", "b", "c"]})
        # A tuple domain on a categorical column should be rejected
        with pytest.raises((ValueError, TypeError), match="domain"):
            TypTable(df).data_color(columns="name", domain=(0, 10))

    def test_empty_categorical_domain(self):
        df = pl.DataFrame({"name": ["a", "b", "c"]})
        with pytest.raises(ValueError, match="empty"):
            TypTable(df).data_color(columns="name", domain=[])

    def test_categorical_domain_with_missing_value(self):
        df = pl.DataFrame({"name": ["a", "b", "c"]})
        with pytest.raises(ValueError, match="missing"):
            TypTable(df).data_color(columns="name", domain=["a", None, "c"])

    def test_categorical_domain_with_duplicate_values(self):
        df = pl.DataFrame({"name": ["a", "b", "c"]})
        with pytest.raises(ValueError, match="duplicate"):
            TypTable(df).data_color(columns="name", domain=["a", "b", "a"])

    def test_categorical_domain_with_unhashable_value(self):
        df = pl.DataFrame({"name": ["a", "b", "c"]})
        with pytest.raises(TypeError, match="hashable"):
            TypTable(df).data_color(columns="name", domain=["a", ["b"], "c"])

    def test_all_missing_categorical_column(self, table_check):
        df = pl.DataFrame({"name": [None, None, None]}, schema={"name": pl.String})
        table = TypTable(df).data_color(columns="name", missing_fill="#cccccc")
        result = table.to_typst()

        assert 'fill: rgb("#cccccc")' in result
        warnings = table_check(result)
        assert len(warnings) == 0

    def test_all_missing_unsupported_dtype_column(self, table_check):
        df = pl.DataFrame({"list_col": [None, None, None]}, schema={"list_col": pl.List(pl.Int64)})
        table = TypTable(df).data_color(columns="list_col", missing_fill="#cccccc")
        result = table.to_typst()

        assert 'fill: rgb("#cccccc")' in result
        warnings = table_check(result)
        assert len(warnings) == 0

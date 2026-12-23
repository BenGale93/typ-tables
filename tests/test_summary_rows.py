from datetime import date

import narwhals as nw
import pandas as pd
import polars as pl
import pytest
from inline_snapshot import external
from narwhals import selectors as ncs

from typ_tables import TypTable, _locators, locators, style
from typ_tables._stub import GroupRowInfo


class TestGroupRowInfoName:
    def test_name_fallbacks(self):
        assert GroupRowInfo(group_id="a", group_label="Group A").name == "Group A"
        assert GroupRowInfo(group_id="a").name == "a"
        assert GroupRowInfo(group_id=None).name == ""


class TestResolveSummaryRowPositions:
    def test_none_selects_all(self):
        assert _locators.resolve_summary_row_positions(None, ["Total", "Average"]) == [0, 1]

    def test_label_and_list_selectors(self):
        labels = ["Total", "Average"]
        assert _locators.resolve_summary_row_positions("Average", labels) == [1]
        assert _locators.resolve_summary_row_positions("Missing", labels) == []
        assert _locators.resolve_summary_row_positions(["Total", "Missing"], labels) == [0]

    def test_position_selectors(self):
        labels = ["Total", "Average"]
        assert _locators.resolve_summary_row_positions(1, labels) == [1]
        assert _locators.resolve_summary_row_positions(-1, labels) == [1]
        assert _locators.resolve_summary_row_positions([0, -2, 1, 0], labels) == [0, 1]

    def test_out_of_range_position_raises(self):
        with pytest.raises(IndexError, match="Summary row index 5 is out of range"):
            _locators.resolve_summary_row_positions(5, ["Total"])
        with pytest.raises(IndexError, match="Summary row index -2 is out of range"):
            _locators.resolve_summary_row_positions(-2, ["Total"])


class TestGrandSummaryRows:
    def test_grand_summary_ungrouped(self, table_check, summary_data):
        table = (
            TypTable(summary_data)
            .fmt_number(columns="revenue", decimals=1)
            .fmt_integer(columns="stock")
            .grand_summary_rows(
                fns={
                    "Grand Total": nw.col("units", "revenue").sum(),
                    "Average": nw.col("units", "revenue").mean(),
                }
            )
        )
        result = table.to_typst()

        assert result == external("uuid:ec73fe48-163f-4ef9-a8aa-54150f320919.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_grand_summary_adds_synthetic_stub(self, table_check, summary_data):
        table = TypTable(summary_data.select(["units", "revenue"])).grand_summary_rows(
            fns={"Total": nw.col("units", "revenue").sum()}
        )
        result = table.to_typst()

        assert result == external("uuid:17608437-ae41-4bcc-99a8-0a936c5d0c3f.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_grand_summary_side_top(self, table_check, summary_data):
        table = (
            TypTable(summary_data, rowname_col="product")
            .grand_summary_rows(fns={"Top": nw.col("units").sum()}, side="top", missing_text="N/A")
            .grand_summary_rows(fns={"Bottom": nw.col("units").sum()})
        )
        result = table.to_typst()

        assert result.index("[Top]") < result.index("[Laptop]")
        assert result.index("[Desk]") < result.index("[Bottom]")
        assert result.count("[N\\/A]") > 0

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_summary_formatting_ignores_row_selectors(self, table_check):
        df = pl.DataFrame({"label": ["a", "b"], "x": [1.0, 2.0]})
        table = (
            TypTable(df, rowname_col="label")
            .fmt_number(columns="x", rows=[1], decimals=2)
            .grand_summary_rows(fns={"Total": nw.col("x").sum()})
        )
        result = table.to_typst()

        assert "[1.0]" in result
        assert "[2.00]" in result
        assert "[3.00]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_grand_summary_uses_table_locale(self, table_check, summary_data):
        table = (
            TypTable(summary_data, rowname_col="product", locale="de-DE")
            .fmt_number(columns="revenue", decimals=1)
            .grand_summary_rows(fns={"Grand Total": nw.col("revenue").sum()})
        )
        result = table.to_typst()

        assert "[3.500,0]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_grand_summary_after_clearing_table_locale(self, table_check, summary_data):
        table = (
            TypTable(summary_data, rowname_col="product", locale="de-DE")
            .fmt_number(columns="revenue", decimals=1)
            .tab_options(locale=None)
            .grand_summary_rows(fns={"Grand Total": nw.col("revenue").sum()})
        )
        result = table.to_typst()

        assert "[3,500.0]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_grand_summary_missing_and_non_numeric_values(self, table_check):
        df = pl.DataFrame(
            {
                "label": ["a", "b"],
                "x": [1.0, 2.0],
                "y": [None, None],
                "text": ["alpha", "beta"],
            }
        )
        table = TypTable(df, rowname_col="label").grand_summary_rows(
            fns={"Text": nw.col("text").min(), "Null": nw.col("y").mean()},
            missing_text="N/A",
        )
        result = table.to_typst()

        assert "[alpha]" in result
        assert result.count("[N\\/A]") == 5

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_grand_summary_inherits_fstring_and_prefers_missing_text(self, table_check):
        df = pl.DataFrame({"label": ["a", "b"], "name": ["a", "b"], "value": [1, 2]})
        table = (
            TypTable(df, rowname_col="label")
            .fmt(f_string="^{}*", columns="name")
            .sub_missing(missing_text="missing")
            .grand_summary_rows(fns={"First": nw.col("name").min()}, missing_text="—")
        )
        result = table.to_typst()

        assert "[^a\\*]" in result
        assert "[—]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_grand_summary_pandas_parity(self, table_check, summary_data):
        fns = {"Total": nw.col("units", "revenue").sum()}
        polars_result = TypTable(summary_data).grand_summary_rows(fns=fns).to_typst()
        pandas_result = TypTable(summary_data.to_pandas()).grand_summary_rows(fns=fns).to_typst()

        assert pandas_result == polars_result

        warnings = table_check(pandas_result)

        assert len(warnings) == 0

    def test_summary_expression_with_selector_ignores_row_index(self, table_check, summary_data):
        table = TypTable(summary_data).grand_summary_rows(
            fns={"Numeric totals": ncs.numeric().sum()}
        )
        result = table.to_typst()

        assert "[45]" in result
        assert "[3500.0]" in result
        assert "__row_index" not in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_grand_summary_empty_fns_raises(self, summary_data):
        with pytest.raises(ValueError, match="at least one summary row"):
            TypTable(summary_data).grand_summary_rows(fns={})

    def test_invalid_side_raises(self, summary_data):
        with pytest.raises(ValueError, match="side must be 'bottom' or 'top'"):
            TypTable(summary_data).grand_summary_rows(
                fns={"Total": nw.col("units").sum()},
                side="middle",  # type: ignore[arg-type]
            )

    def test_expression_must_aggregate(self, summary_data):
        table = TypTable(summary_data).grand_summary_rows(fns={"Rows": nw.col("units")})

        with pytest.raises(ValueError, match="must aggregate to a single row"):
            table.to_typst()

    def test_expression_unknown_column_raises(self, summary_data):
        table = TypTable(summary_data).grand_summary_rows(
            fns={"Total": nw.col("units").sum().alias("other")}
        )

        with pytest.raises(ValueError, match="unknown column 'other'"):
            table.to_typst()

    def test_clear_defaults_removes_summary_emphasis(self, table_check, summary_data):
        table = (
            TypTable(summary_data, rowname_col="product")
            .grand_summary_rows(fns={"Total": nw.col("units").sum()})
            .clear_defaults()
        )
        result = table.to_typst()

        assert 'weight: "bold"' not in result

        warnings = table_check(result)

        assert len(warnings) == 0


class TestGroupSummaryRows:
    def test_group_and_grand_summary(self, table_check, summary_data):
        table = (
            TypTable(summary_data, rowname_col="product", groupname_col="category")
            .fmt_number(columns="revenue", decimals=1)
            .summary_rows(
                fns={"Total": nw.col("units", "revenue").sum()},
                groups=["Computing", "Office"],
            )
            .grand_summary_rows(fns={"Grand Total": nw.col("units", "revenue").sum()})
        )
        result = table.to_typst()

        assert result == external("uuid:dba246a2-bb31-48be-8dbf-1b6b8d5607b7.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_group_summary_side_top(self, table_check, summary_data):
        table = (
            TypTable(summary_data, rowname_col="product", groupname_col="category")
            .summary_rows(fns={"Total": nw.col("units", "revenue").sum()}, side="top")
            .grand_summary_rows(fns={"Grand": nw.col("units").sum()}, side="top")
        )
        result = table.to_typst()

        assert result.index("[Grand]") < result.index("[Computing]")
        assert result.index("[Computing]") < result.index("[Total]")
        assert result.index("[Total]") < result.index("[Laptop]")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_group_summary_uses_table_locale(self, table_check, summary_data):
        table = (
            TypTable(
                summary_data,
                rowname_col="product",
                groupname_col="category",
                locale="de-DE",
            )
            .fmt_number(columns="revenue", decimals=0)
            .summary_rows(fns={"Total": nw.col("revenue").sum()})
        )
        result = table.to_typst()

        assert "[2.150]" in result
        assert "[1.350]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_group_summary_pandas_parity(self, table_check, summary_data):
        fns = {"Total": nw.col("units", "revenue").sum()}
        polars_result = (
            TypTable(summary_data, rowname_col="product", groupname_col="category")
            .summary_rows(fns=fns)
            .to_typst()
        )
        pandas_result = (
            TypTable(summary_data.to_pandas(), rowname_col="product", groupname_col="category")
            .summary_rows(fns=fns)
            .to_typst()
        )

        assert pandas_result == polars_result

        warnings = table_check(pandas_result)

        assert len(warnings) == 0

    def test_groups_filter_str_list_and_unknown(self, table_check, summary_data):
        fns = {"Total": nw.col("units").sum()}
        str_result = (
            TypTable(summary_data, rowname_col="product", groupname_col="category")
            .summary_rows(fns=fns, groups="Computing")
            .to_typst()
        )
        selected_groups: list[str] = ["Computing", "Office"]
        list_result = (
            TypTable(summary_data, rowname_col="product", groupname_col="category")
            .summary_rows(fns=fns, groups=selected_groups)
            .to_typst()
        )
        tuple_result = (
            TypTable(summary_data, rowname_col="product", groupname_col="category")
            .summary_rows(fns=fns, groups=("Computing",))
            .to_typst()
        )
        unknown_result = (
            TypTable(summary_data, rowname_col="product", groupname_col="category")
            .summary_rows(fns=fns, groups="Unknown")
            .to_typst()
        )

        assert str_result.count("[Total]") == 1
        assert list_result.count("[Total]") == 2
        assert tuple_result.count("[Total]") == 1
        assert "[Total]" not in unknown_result

        for result in [str_result, list_result, tuple_result, unknown_result]:
            warnings = table_check(result)

            assert len(warnings) == 0

    def test_group_summary_multiple_calls_both_sides(self, table_check, summary_data):
        table = (
            TypTable(summary_data, rowname_col="product", groupname_col="category")
            .summary_rows(fns={"Top": nw.col("units").sum()}, side="top")
            .summary_rows(fns={"Bottom": nw.col("units").sum()})
        )
        result = table.to_typst()

        assert result.index("[Top]") < result.index("[Laptop]")
        assert result.index("[Monitor]") < result.index("[Bottom]")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_group_summary_requires_groups(self, summary_data):
        table = TypTable(summary_data, rowname_col="product")

        with pytest.raises(ValueError, match="requires row groups"):
            table.summary_rows(fns={"Total": nw.col("units").sum()})

    def test_group_summary_empty_fns_raises(self, summary_data):
        table = TypTable(summary_data, rowname_col="product", groupname_col="category")

        with pytest.raises(ValueError, match="at least one summary row"):
            table.summary_rows(fns={})

    @pytest.mark.parametrize(
        "group_values",
        [
            pytest.param(["", "a", ""], id="empty-string"),
            pytest.param([None, "a", None], id="missing"),
            pytest.param([1, 0, 1], id="integers"),
            pytest.param([True, False, True], id="booleans"),
            pytest.param(
                [date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 1)],
                id="dates",
            ),
        ],
    )
    def test_every_group_key_gets_summary(self, table_check, group_values):
        df = pl.DataFrame({"g": group_values, "row": ["r1", "r2", "r3"], "x": [1, 2, 3]})
        table = TypTable(df, rowname_col="row", groupname_col="g").summary_rows(
            fns={"Total": nw.col("x").sum()}
        )
        result = table.to_typst()

        assert result.count("[Total]") == 2
        assert "[4]" in result
        assert "[2]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

    @pytest.mark.parametrize("backend", ["polars", "pandas"])
    def test_missing_group_key_has_consistent_label_and_selection(self, table_check, backend):
        df = pl.DataFrame({"g": [None, "a", None], "row": ["r1", "r2", "r3"], "x": [1, 2, 3]})
        native = df if backend == "polars" else df.to_pandas()
        table = TypTable(native, rowname_col="row", groupname_col="g").summary_rows(
            fns={"Total": nw.col("x").sum()}, groups=[None]
        )
        result = table.to_typst()

        assert "[#table.cell(colspan: 2, stroke: (bottom: 1pt))[]]" in result
        assert result.count("[Total]") == 1
        assert "[4]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

    @pytest.mark.parametrize("backend", ["polars", "pandas"])
    def test_missing_group_summary_rows_render_last(self, table_check, backend):
        df = pl.DataFrame(
            {
                "g": [None, "a", None],
                "row": ["r1", "r2", "r3"],
                "x": [10, 20, 30],
            }
        )
        native = df if backend == "polars" else df.to_pandas()
        table = TypTable(native, rowname_col="row", groupname_col="g").summary_rows(
            fns={"Total": nw.col("x").sum()}
        )
        result = table.to_typst()
        missing_heading = "[#table.cell(colspan: 2, stroke: (bottom: 1pt))[]]"

        assert result.count(missing_heading) == 1
        assert result.count("[Total]") == 2
        assert result.index("[r2]") < result.index(missing_heading) < result.index("[r1]")
        assert result.index("[r1]") < result.index("[r3]") < result.index("[40]")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_group_keys_that_stringify_alike_stay_distinct(self, table_check):
        df = pd.DataFrame({"g": [1, "1"], "row": ["r1", "r2"], "x": [10, 20]})
        table = TypTable(df, rowname_col="row", groupname_col="g").summary_rows(
            fns={"Total": nw.col("x").sum()}
        )
        result = table.to_typst()

        assert result.count("colspan: 2") == 2
        assert result.count("[Total]") == 2

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_unhashable_group_key_raises(self):
        df = pd.DataFrame({"g": [[1], [2]], "row": ["r1", "r2"], "x": [1, 2]})
        with pytest.raises(TypeError, match="Group keys must be hashable"):
            TypTable(df, rowname_col="row", groupname_col="g")

    def test_groups_filter_uses_original_non_string_key_type(self, table_check):
        df = pl.DataFrame({"g": [1, 2, 1], "row": ["r1", "r2", "r3"], "x": [1, 2, 3]})
        table = (
            TypTable(df, rowname_col="row", groupname_col="g")
            .summary_rows(fns={"Total": nw.col("x").sum()}, groups=1)
            .tab_style(
                locator=locators.LocSummary(groups=[1]),
                cell=style.CellStyle(fill="red"),
            )
        )
        result = table.to_typst()

        assert result.count("[Total]") == 1
        assert result.count("fill: red") == 1
        assert "[4]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_group_summary_missing_aggregates(self, table_check):
        df = pl.DataFrame(
            {
                "g": ["a", "a", "b"],
                "row": ["r1", "r2", "r3"],
                "x": [1, 2, 3],
                "y": [None, None, None],
            }
        )
        table = TypTable(df, rowname_col="row", groupname_col="g").summary_rows(
            fns={"Missing": nw.col("y").mean()}, missing_text="N/A"
        )
        result = table.to_typst()

        assert result.count("[Missing]") == 2
        assert result.count("[N\\/A]") == 4

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_group_summary_hidden_and_moved_columns(self, table_check, summary_data):
        table = (
            TypTable(summary_data, rowname_col="product", groupname_col="category")
            .summary_rows(fns={"Total": nw.col("units", "revenue").sum()})
            .cols_hide("revenue")
            .cols_move("units", after="stock")
        )
        result = table.to_typst()

        assert "revenue" not in result
        assert result.index("[stock]") < result.index("[units]")
        assert "[Total]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_summary_rows_placed_before_footer(self, table_check, summary_data):
        table = (
            TypTable(summary_data, rowname_col="product", groupname_col="category")
            .summary_rows(fns={"Total": nw.col("units").sum()})
            .tab_footer("Footer note")
        )
        result = table.to_typst()

        assert result.index("[Total]") < result.index("table.footer")

        warnings = table_check(result)

        assert len(warnings) == 0

    @pytest.mark.parametrize("render_first", [True, False])
    def test_synthetic_stub_survives_cols_move(self, table_check, summary_data, render_first):
        table = TypTable(summary_data.select(["units", "revenue"])).grand_summary_rows(
            fns={"Total": nw.col("units", "revenue").sum()}
        )
        if render_first:
            _ = table.to_typst()
        table = table.cols_move("units", after="revenue")
        result = table.to_typst()

        assert result.index("[revenue]") < result.index("[units]")
        assert "columns: 3" in result

        warnings = table_check(result)

        assert len(warnings) == 0


class TestSummaryStyling:
    def test_style_summary_rows(self, table_check, summary_data):
        table = (
            TypTable(summary_data, rowname_col="product", groupname_col="category")
            .summary_rows(fns={"Total": nw.col("units", "revenue").sum()})
            .grand_summary_rows(fns={"Grand": nw.col("units", "revenue").sum()})
            .tab_style(
                locator=locators.LocSummary(groups="Computing", columns="units"),
                cell=style.CellStyle(fill="red"),
            )
            .tab_style(
                locator=locators.LocSummary(groups=["Office"], rows="Total"),
                cell=style.CellStyle(inset="4pt"),
            )
            .tab_style(
                locator=locators.LocSummaryStub(groups=["Office"], rows="Total"),
                text=style.TextStyle(fill="blue"),
            )
            .tab_style(
                locator=locators.LocSummary(rows=0),
                text=style.TextStyle(size="10pt"),
            )
            .tab_style(
                locator=locators.LocSummaryStub(),
                cell=style.CellStyle(inset="2pt"),
            )
            .tab_style(
                locator=locators.LocGrandSummary(columns=["revenue"]),
                cell=style.CellStyle(align="right"),
            )
            .tab_style(
                locator=locators.LocGrandSummary(rows=0),
                cell=style.CellStyle(inset="3pt"),
            )
            .tab_style(
                locator=locators.LocGrandSummaryStub(rows=0),
                text=style.TextStyle(fill="green"),
            )
            .tab_style(
                locator=locators.LocGrandSummaryStub(),
                cell=style.CellStyle(inset="1pt"),
            )
        )
        result = table.to_typst()

        assert result == external("uuid:67da7091-4b95-4fed-90bb-3d7efbeeab8e.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_summary_styles_on_table_without_summaries(self, table_check, summary_data):
        table = (
            TypTable(summary_data, rowname_col="product")
            .tab_style(locator=locators.LocSummary(), cell=style.CellStyle(fill="red"))
            .tab_style(locator=locators.LocSummaryStub(), cell=style.CellStyle(fill="red"))
            .tab_style(locator=locators.LocGrandSummary(), cell=style.CellStyle(fill="red"))
            .tab_style(locator=locators.LocGrandSummaryStub(), cell=style.CellStyle(fill="red"))
        )
        result = table.to_typst()

        assert "fill: red" not in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_style_missing_group_key_with_row_group_locator(self, table_check):
        df = pl.DataFrame({"g": [None, "a", None], "row": ["r1", "r2", "r3"], "x": [1, 2, 3]})
        table = TypTable(df, rowname_col="row", groupname_col="g").tab_style(
            locator=locators.LocRowGroup(group=[None]),
            text=style.TextStyle(fill="red"),
        )
        result = table.to_typst()

        assert result.count("fill: red") == 1
        assert result.count("#text(fill: red)[]") == 1

        warnings = table_check(result)

        assert len(warnings) == 0

    @pytest.mark.parametrize("backend", ["polars", "pandas"])
    def test_style_missing_group_summary_rows(self, table_check, backend):
        df = pl.DataFrame(
            {
                "g": [None, "a", None],
                "row": ["r1", "r2", "r3"],
                "x": [10, 20, 30],
            }
        )
        native = df if backend == "polars" else df.to_pandas()
        table = (
            TypTable(native, rowname_col="row", groupname_col="g")
            .summary_rows(fns={"Total": nw.col("x").sum()})
            .tab_style(
                locator=locators.LocSummary(groups=[None]),
                cell=style.CellStyle(fill="red"),
            )
            .tab_style(
                locator=locators.LocSummaryStub(groups=[None]),
                text=style.TextStyle(fill="blue"),
            )
        )
        result = table.to_typst()
        missing_heading = "[#table.cell(colspan: 2, stroke: (bottom: 1pt))[]]"

        assert result.count("fill: red") == 1
        assert result.count("fill: blue") == 1
        assert result.index(missing_heading) < result.index("fill: red")
        assert result.index(missing_heading) < result.index("fill: blue")
        assert "[40]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_summary_style_unknown_group_is_noop(self, table_check, summary_data):
        table = (
            TypTable(summary_data, rowname_col="product", groupname_col="category")
            .summary_rows(fns={"Total": nw.col("units").sum()})
            .tab_style(
                locator=locators.LocSummary(groups="Unknown"),
                cell=style.CellStyle(fill="red"),
            )
        )
        result = table.to_typst()

        assert "fill: red" not in result

        warnings = table_check(result)

        assert len(warnings) == 0

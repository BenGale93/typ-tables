import narwhals as nw
import pytest
from inline_snapshot import external
from narwhals.exceptions import ColumnNotFoundError

from typ_tables import TypTable, locators, style


class TestRownameValidation:
    def test_empty_rowname_list_raises(self, multi_stub_data) -> None:
        with pytest.raises(ValueError, match=r"rowname_col must contain at least one column\."):
            TypTable(multi_stub_data, rowname_col=[])

    def test_duplicate_rowname_columns_raise(self, multi_stub_data) -> None:
        with pytest.raises(ValueError, match=r"rowname_col cannot contain duplicate columns\."):
            TypTable(multi_stub_data, rowname_col=["category", "category"])

    def test_unknown_rowname_column_raises(self, multi_stub_data) -> None:
        with pytest.raises(ColumnNotFoundError, match=r"missing"):
            TypTable(multi_stub_data, rowname_col=["category", "missing"])

    def test_single_item_list_matches_string(self, multi_stub_data) -> None:
        list_result = TypTable(multi_stub_data, rowname_col=["product"]).to_typst()
        str_result = TypTable(multi_stub_data, rowname_col="product").to_typst()

        assert list_result == str_result

    def test_groupname_requires_stub_column(self, multi_stub_data) -> None:
        with pytest.raises(
            ValueError, match=r"If groupname_col is provided, so must rowname_col\."
        ):
            TypTable(multi_stub_data, groupname_col="region")


class TestMultiStubRendering:
    def test_two_stub_columns_snapshot(self, table_check, multi_stub_data) -> None:
        table = TypTable(
            multi_stub_data,
            rowname_col=["category", "product"],
            groupname_col="region",
        ).tab_stubhead("Item")
        result = table.to_typst()

        assert result == external("uuid:multi-stub-two.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    @pytest.mark.parametrize("backend", ["polars", "pandas"])
    def test_two_stub_columns_pandas_polars_parity(
        self, table_check, multi_stub_data, backend
    ) -> None:
        native = multi_stub_data if backend == "polars" else multi_stub_data.to_pandas()
        expected = TypTable(
            multi_stub_data,
            rowname_col=["category", "product"],
            groupname_col="region",
        ).to_typst()

        result = TypTable(
            native,
            rowname_col=["category", "product"],
            groupname_col="region",
        ).to_typst()

        assert result == expected

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_three_stub_columns_snapshot(self, table_check, multi_stub_data) -> None:
        table = TypTable(
            multi_stub_data,
            rowname_col=["category", "subcategory", "product"],
        ).tab_stubhead("Product details")
        result = table.to_typst()

        assert result == external("uuid:multi-stub-three.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_stub_order_follows_supplied_order(self, table_check, multi_stub_data) -> None:
        table = TypTable(
            multi_stub_data,
            rowname_col=["product", "category"],
        ).tab_stubhead("Item")
        result = table.to_typst()

        assert result == external("uuid:multi-stub-order.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_spanners_with_multiple_stub_columns(self, table_check, multi_stub_data) -> None:
        table = (
            TypTable(multi_stub_data, rowname_col=["category", "product"])
            .tab_spanner("Product Info", columns=["category", "product"])
            .tab_spanner("Sales", columns=["units", "revenue"])
        )
        result = table.to_typst()

        assert result == external("uuid:multi-stub-spanners.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    @pytest.mark.parametrize("backend", ["polars", "pandas"])
    def test_hide_all_stub_columns_removes_stub_header(
        self, table_check, multi_stub_data, backend
    ) -> None:
        native = multi_stub_data if backend == "polars" else multi_stub_data.to_pandas()
        table = (
            TypTable(native, rowname_col=["category", "product"])
            .tab_stubhead("Item")
            .cols_hide(["category", "product"])
        )
        result = table.to_typst()
        expected = TypTable(
            multi_stub_data.select(["subcategory", "region", "units", "revenue"])
        ).to_typst()

        assert result == expected
        assert "Item" not in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_hide_all_stub_columns_removes_spanner_over_stubs(
        self, table_check, multi_stub_data
    ) -> None:
        table = (
            TypTable(multi_stub_data, rowname_col=["category", "product"])
            .tab_spanner("Product Info", columns=["category", "product"])
            .cols_hide(["category", "product"])
        )
        result = table.to_typst()
        expected = TypTable(
            multi_stub_data.select(["subcategory", "region", "units", "revenue"])
        ).to_typst()

        assert result == expected
        assert "Product Info" not in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_hide_one_stub_column_keeps_remaining_stub(self, table_check, multi_stub_data) -> None:
        table = (
            TypTable(multi_stub_data, rowname_col=["category", "product"])
            .tab_stubhead("Item")
            .cols_hide("category")
        )
        result = table.to_typst()

        assert "Computing" not in result
        assert "[Laptop]" in result
        assert "colspan: 2" not in result

        warnings = table_check(result)

        assert len(warnings) == 0


class TestMultiStubStyling:
    def test_loc_stub_styles_all_stub_columns(self, table_check, multi_stub_data) -> None:
        table = TypTable(
            multi_stub_data.select(["category", "product", "units", "revenue"]),
            rowname_col=["category", "product"],
        ).tab_style(locator=locators.LocStub(), text=style.TextStyle(fill="red"))
        result = table.to_typst()

        assert result.count("#text(fill: red)") == 8
        assert "#text(fill: red)[Computing]" in result
        assert "#text(fill: red)[Laptop]" in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_loc_stub_columns_targets_one_stub(self, table_check, multi_stub_data) -> None:
        table = TypTable(
            multi_stub_data.select(["category", "product", "units"]),
            rowname_col=["category", "product"],
        ).tab_style(
            locator=locators.LocStub(columns="product"),
            text=style.TextStyle(fill="blue"),
        )
        result = table.to_typst()

        assert result.count("#text(fill: blue)") == 4
        assert "#text(fill: blue)[Laptop]" in result
        assert "#text(fill: blue)[Computing]" not in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_loc_stub_integer_column_uses_source_order(self, table_check, multi_stub_data) -> None:
        df = multi_stub_data.select(["category", "product", "units"])
        table = TypTable(df, rowname_col=["product", "category"]).tab_style(
            locator=locators.LocStub(columns=0),
            text=style.TextStyle(fill="blue"),
        )
        result = table.to_typst()

        assert result.count("#text(fill: blue)") == 4
        assert "#text(fill: blue)[Computing]" in result
        assert "#text(fill: blue)[Laptop]" not in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_loc_stub_columns_ignores_non_stub_columns(self, table_check, multi_stub_data) -> None:
        table = TypTable(
            multi_stub_data.select(["category", "product", "units"]),
            rowname_col=["category", "product"],
        ).tab_style(
            locator=locators.LocStub(columns=["category", "units"]),
            text=style.TextStyle(fill="green"),
        )
        result = table.to_typst()

        assert result.count("#text(fill: green)") == 4
        assert "#text(fill: green)[Computing]" in result
        assert "#text(fill: green)[12]" not in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_loc_body_skips_all_stub_columns(self, table_check, multi_stub_data) -> None:
        df = multi_stub_data.select(["category", "product", "units", "revenue"])
        all_body = (
            TypTable(df, rowname_col=["category", "product"])
            .tab_style(locator=locators.LocBody(), text=style.TextStyle(fill="blue"))
            .to_typst()
        )
        data_only = (
            TypTable(df, rowname_col=["category", "product"])
            .tab_style(
                locator=locators.LocBody(columns=["units", "revenue"]),
                text=style.TextStyle(fill="blue"),
            )
            .to_typst()
        )

        assert all_body == data_only
        assert all_body.count("#text(fill: blue)") == 8

        warnings = table_check(all_body)

        assert len(warnings) == 0

    def test_loc_stub_without_stub_columns_is_noop(self, table_check, multi_stub_data) -> None:
        table = TypTable(multi_stub_data.select(["units", "revenue"])).tab_style(
            locator=locators.LocStub(),
            text=style.TextStyle(fill="red"),
        )
        result = table.to_typst()

        assert "fill: red" not in result

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_loc_summary_stub_spans_all_stub_columns(self, table_check, multi_stub_data) -> None:
        df = multi_stub_data.select(["region", "category", "product", "units"])
        table = (
            TypTable(df, rowname_col=["category", "product"], groupname_col="region")
            .summary_rows(fns={"Total": nw.col("units").sum()})
            .grand_summary_rows(fns={"Grand": nw.col("units").sum()})
            .tab_style(
                locator=locators.LocSummaryStub(),
                text=style.TextStyle(fill="red"),
            )
            .tab_style(
                locator=locators.LocGrandSummaryStub(),
                text=style.TextStyle(fill="blue"),
            )
        )
        result = table.to_typst()

        assert result.count("fill: red") == 2
        assert result.count("fill: blue") == 1
        assert result.count("colspan: 2") == 4

        warnings = table_check(result)

        assert len(warnings) == 0


class TestMultiStubSummary:
    def test_summary_rows_span_all_stub_columns_snapshot(
        self, table_check, multi_stub_data
    ) -> None:
        df = multi_stub_data.select(["region", "category", "product", "units", "revenue"])
        table = (
            TypTable(df, rowname_col=["category", "product"], groupname_col="region")
            .summary_rows(fns={"Total": nw.col("units").sum()})
            .grand_summary_rows(fns={"Grand": nw.col("units").sum()})
        )
        result = table.to_typst()

        assert result == external("uuid:multi-stub-summary.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

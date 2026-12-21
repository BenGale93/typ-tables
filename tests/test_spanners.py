import polars as pl
import pytest
from inline_snapshot import external, snapshot

from typ_tables import TypTable, _style, locators, style
from typ_tables._escape import Typst
from typ_tables._rendering import Cell, Content
from typ_tables._spanners import Spanner, SpannerCell, Spanners
from typ_tables._style import CellStyleForCell


class TestSpannerCell:
    def test_to_typst_labeled_cell_uses_stroke_for_bottom_rule(self):
        cell = SpannerCell(label="Numeric", id_="numeric", colspan=2)
        style_holder = _style.StyleHolder(
            cell=_style.CellStyleForCell(align="center", stroke="1.2pt")
        )

        assert cell.to_typst(style_holder) == snapshot(
            Cell(
                content=Content(
                    value="""\

  Numeric
  #v(5pt)
  #place(bottom + center, line(length: 100%, stroke: 1.2pt))\
"""
                ),
                colspan=2,
                cell_style=CellStyleForCell(align="center"),
            )
        )

    def test_to_typst_labeled_cell_uses_only_bottom_stroke_for_rule(self):
        cell = SpannerCell(label="Numeric", id_="numeric", colspan=2)
        style_holder = _style.StyleHolder(
            cell=_style.CellStyleForCell(
                align="center",
                stroke=_style.Sides(top="0.5pt", right="2pt", bottom="1.2pt"),
            )
        )

        assert cell.to_typst(style_holder) == snapshot(
            Cell(
                content=Content(
                    value="""\

  Numeric
  #v(5pt)
  #place(bottom + center, line(length: 100%, stroke: 1.2pt))\
"""
                ),
                colspan=2,
                cell_style=CellStyleForCell(align="center"),
            )
        )

    def test_to_typst_escapes_special_characters_in_label(self):
        cell = SpannerCell(label="Growth #1 [net]", id_="growth", colspan=2)
        style_holder = _style.StyleHolder(
            cell=_style.CellStyleForCell(align="center", stroke="1.2pt")
        )

        assert cell.to_typst(style_holder) == snapshot(
            Cell(
                content=Content(
                    value="""\

  Growth \\#1 \\[net\\]
  #v(5pt)
  #place(bottom + center, line(length: 100%, stroke: 1.2pt))\
"""
                ),
                colspan=2,
                cell_style=CellStyleForCell(align="center"),
            )
        )

    def test_to_typst_blank_cell_drops_stroke(self):
        cell = SpannerCell(label="", id_=None, colspan=1)
        style_holder = _style.StyleHolder(
            cell=_style.CellStyleForCell(align="center", stroke="1.2pt")
        )

        assert cell.to_typst(style_holder) == snapshot(
            Cell(content=Content(value=""), cell_style=CellStyleForCell(align="center"))
        )

    def test_to_typst_labeled_cell_without_cell_style_uses_no_rule_stroke(self):
        cell = SpannerCell(label="Numeric", id_="numeric", colspan=2)
        style_holder = _style.StyleHolder()

        assert cell.to_typst(style_holder) == snapshot(
            Cell(
                content=Content(
                    value="""\

  Numeric
  #v(5pt)
  #place(bottom + center, line(length: 100%, stroke: none))\
"""
                ),
                colspan=2,
            )
        )


class TestSpanners:
    def test_spanner_id_defaults_to_label_string(self):
        spanner = Spanner.from_data(label="Date", spanning=["Year", "Month", "Day"])

        assert spanner.id_ == "Date"

    def test_add_single_spanner(self):
        spanners = Spanners()
        spanner = Spanner.from_data(label="Date", spanning=["Year", "Month", "Day"])

        spanners.add_spanner(spanner)

        assert spanners.get_spanner_by_id("Date")[0] == 0

    def test_add_single_spanner_specific_level(self):
        spanners = Spanners()
        spanner = Spanner.from_data(label="Date", spanning=["Year", "Month", "Day"])

        spanners.add_spanner(spanner, level=1)

        assert spanners.get_spanner_by_id("Date")[0] == 1

    def test_add_two_disjoint_spanners(self):
        spanners = Spanners()
        spanner_1 = Spanner.from_data(label="Date", spanning=["Year", "Month", "Day"])
        spanner_2 = Spanner.from_data(label="Measurement", spanning=["Wind", "Temp"])

        spanners.add_spanner(spanner_1)
        spanners.add_spanner(spanner_2)

        assert spanners.get_spanner_by_id("Date")[0] == 0
        assert spanners.get_spanner_by_id("Measurement")[0] == 0

    def test_add_spanner_spanner(self):
        spanners = Spanners()
        spanner_1 = Spanner.from_data(label="Date", spanning=["Year", "Month", "Day"])
        spanner_2 = Spanner.from_data(label="Measurement", spanning=["Wind", "Temp"])
        spanner_3 = Spanner.from_data(
            label="Top", spanning=["Year", "Month", "Day", "Wind", "Temp"]
        )

        spanners.add_spanner(spanner_1)
        spanners.add_spanner(spanner_2)
        spanners.add_spanner(spanner_3)

        assert spanners.get_spanner_by_id("Top")[0] == 1

    def test_add_three_overlapping_spanners(self):
        spanners = Spanners()
        spanner_1 = Spanner.from_data(label="hp", spanning=["hp", "hp_rpm"])
        spanner_2 = Spanner.from_data(
            label="performance", spanning=["hp", "hp_rpm", "trq", "trq_rpm"]
        )
        spanner_3 = Spanner.from_data(label="trq", spanning=["trq", "trq_rpm"])

        spanners.add_spanner(spanner_1)
        spanners.add_spanner(spanner_2)
        spanners.add_spanner(spanner_3)

        assert spanners.get_spanner_by_id("hp")[0] == 0
        assert spanners.get_spanner_by_id("performance")[0] == 1
        assert spanners.get_spanner_by_id("trq")[0] == 2  # order dependent

    def test_add_spanner_under_existing_spanner(self):
        spanners = Spanners()
        spanner_1 = Spanner.from_data(label="hp", spanning=["hp", "hp_rpm"])
        spanner_2 = Spanner.from_data(
            label="performance", spanning=["hp", "hp_rpm", "trq", "trq_rpm"]
        )
        spanner_3 = Spanner.from_data(label="trq", spanning=["trq", "trq_rpm"])

        spanners.add_spanner(spanner_1)
        spanners.add_spanner(spanner_2)
        spanners.add_spanner(spanner_3, level=0)

        assert spanners.get_spanner_by_id("hp")[0] == 0
        assert spanners.get_spanner_by_id("performance")[0] == 1
        assert spanners.get_spanner_by_id("trq")[0] == 0

    def test_add_spanner_under_existing_spanner_with_overlap(self):
        spanners = Spanners()
        spanner_1 = Spanner.from_data(label="hp", spanning=["hp", "hp_rpm"])
        spanner_2 = Spanner.from_data(
            label="performance", spanning=["hp", "hp_rpm", "trq", "trq_rpm"]
        )
        spanner_3 = Spanner.from_data(label="trq", spanning=["hp_rpm", "trq", "trq_rpm"])

        spanners.add_spanner(spanner_1)
        spanners.add_spanner(spanner_2)
        spanners.add_spanner(spanner_3, level=0)

        hp_level, hp = spanners.get_spanner_by_id("hp")

        assert hp_level == 0
        assert hp.spanning == ["hp"]
        assert spanners.get_spanner_by_id("performance")[0] == 1
        assert spanners.get_spanner_by_id("trq")[0] == 0

    def test_reject_negative_level(self):
        spanners = Spanners()
        spanner = Spanner.from_data(label="Date", spanning=["Year", "Month", "Day"])

        with pytest.raises(ValueError, match="Level may not be negative"):
            spanners.add_spanner(spanner, level=-1)

    def test_reject_duplicate_spanner_id(self):
        spanners = Spanners()

        spanners.add_spanner(Spanner.from_data(label="Date", spanning=["Year"]))

        with pytest.raises(ValueError, match="Spanner id 'Date' already exists"):
            spanners.add_spanner(Spanner.from_data(label="Date", spanning=["Month"]))

    def test_get_columns_deduplicates_overlapping_spanners_in_order(self):
        spanners = Spanners()
        spanners.add_spanner(Spanner.from_data(label="First", spanning=["a", "b", "c"]))
        spanners.add_spanner(Spanner.from_data(label="Second", spanning=["b", "d"]))

        columns = spanners.get_columns(["Second", "First"]).as_list()

        assert columns == ["a", "b", "c", "d"]

    def test_get_columns_rejects_unknown_spanner_id(self):
        spanners = Spanners()
        spanners.add_spanner(Spanner.from_data(label="First", spanning=["a", "b", "c"]))

        with pytest.raises(ValueError, match="Spanner ids not found: \\['Second'\\]"):
            spanners.get_columns(["First", "Second"])

    def test_clear_blank_spanners_removes_empty_levels(self):
        spanners = Spanners()

        spanners.add_spanner(Spanner.from_data(label="Blank", spanning=[]), level=0)

        assert spanners.build_spanners(["a"]) == []

    def test_build_spanners_adds_blank_cell_after_spanner(self):
        spanners = Spanners()
        spanners.add_spanner(Spanner.from_data(label="First", spanning=["a"]))

        spanner_rows = spanners.build_spanners(["a", "b"])

        assert spanner_rows == [
            [
                SpannerCell(label="First", id_="First", colspan=1),
                SpannerCell(label="", id_=None, colspan=1),
            ]
        ]

    def test_build_spanners_handles_empty_columns_for_multiple_levels(self):
        spanners = Spanners()
        spanners.add_spanner(Spanner.from_data(label="First", spanning=["a"]), level=0)
        spanners.add_spanner(Spanner.from_data(label="Second", spanning=["b"]), level=1)

        spanner_rows = spanners.build_spanners([])

        assert spanner_rows == [[], []]

    def test_add_spanner_under_existing_spanner_with_total_overlap(self):
        spanners = Spanners()
        spanner_1 = Spanner.from_data(label="hp", spanning=["hp", "hp_rpm"])
        spanner_2 = Spanner.from_data(
            label="performance", spanning=["hp", "hp_rpm", "trq", "trq_rpm"]
        )
        spanner_3 = Spanner.from_data(label="trq", spanning=["hp", "hp_rpm", "trq", "trq_rpm"])

        spanners.add_spanner(spanner_1)
        spanners.add_spanner(spanner_2)
        spanners.add_spanner(spanner_3, level=0)

        with pytest.raises(ValueError, match=r"'hp' not found"):
            spanners.get_spanner_by_id("hp")
        assert spanners.get_spanner_by_id("performance")[0] == 1
        assert spanners.get_spanner_by_id("trq")[0] == 0


class TestTabSpanner:
    def test_basic_spanner(self, table_check, basic_data):
        table = TypTable(basic_data).tab_spanner("Numeric", columns=["float", "int"])
        result = table.to_typst()

        assert result == external("uuid:60b5c6ca-6af7-4469-bbf3-c704c9f2fe14.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_two_disjoint_spanners(self, table_check, basic_data):
        table = (
            TypTable(basic_data)
            .tab_spanner("Numeric", columns=["float", "int"])
            .tab_spanner("Not Numeric", columns="string")
        )
        result = table.to_typst()

        assert result == external("uuid:5096f477-c50f-4cb0-bf3e-2bd403decc17.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_spanner_with_stub_column(self, table_check, group_data):
        table = TypTable(group_data, rowname_col="fruit").tab_spanner("Counts", columns="count")

        result = table.to_typst()

        assert result == external("uuid:c4e7e64d-dc37-4d59-8683-c466c5f32bda.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_spanner_with_stub_and_row_group_columns(self, table_check, group_data):
        table = TypTable(group_data, rowname_col="fruit", groupname_col="group").tab_spanner(
            "Counts", columns="count"
        )

        result = table.to_typst()

        assert result == external("uuid:1aadb6f3-4658-4fee-ae48-9a9c1e025b55.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_spanner_over_stub_column(self, table_check, group_data):
        table = TypTable(group_data, rowname_col="fruit").tab_spanner(
            "Counts", columns=["fruit", "count"]
        )

        result = table.to_typst()

        assert result == external("uuid:3eca71bd-51b6-493c-bdc6-553945239abb.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_spanner_over_stub_and_row_group_columns(self, table_check, group_data):
        table = TypTable(group_data, rowname_col="fruit", groupname_col="group").tab_spanner(
            "Counts", columns=["group", "count"]
        )

        result = table.to_typst()

        assert result == external("uuid:7cd67b61-1ea3-4609-93b7-15d683eb4612.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_requires_columns_or_spanners(self, basic_data):
        table = TypTable(basic_data)

        with pytest.raises(NotImplementedError, match="columns/spanners must be specified"):
            table.tab_spanner("Empty")

    def test_gather_moves_directly_selected_columns_together(self, basic_data):
        table = TypTable(basic_data).tab_spanner("Numeric", columns=["float", "int"])

        assert [col.var for col in table._typ_data.boxhead] == ["string", "float", "int"]

    def test_gather_false_preserves_column_order(self, basic_data):
        table = TypTable(basic_data).tab_spanner("Numeric", columns=["float", "int"], gather=False)

        assert [col.var for col in table._typ_data.boxhead] == ["string", "int", "float"]

    def test_higher_level_spanner_from_existing_spanners(self, basic_data):
        table = (
            TypTable(basic_data)
            .tab_spanner("Integers", columns="int", id_="ints")
            .tab_spanner("Floats", columns="float", id_="floats")
            .tab_spanner("Numeric", spanners=["ints", "floats"])
        )

        numeric_level, numeric = table._typ_data.spanners.get_spanner_by_id("Numeric")

        assert numeric_level == 1
        assert numeric.spanning == ["int", "float"]
        assert [col.var for col in table._typ_data.boxhead] == ["string", "int", "float"]

    def test_higher_level_spanner_accepts_spanner_and_column_string(self, basic_data):
        table = (
            TypTable(basic_data)
            .tab_spanner("Numeric", columns=["float", "int"], id_="numeric")
            .tab_spanner("All values", spanners="numeric", columns="string")
        )

        top_level, top = table._typ_data.spanners.get_spanner_by_id("All values")

        assert top_level == 1
        assert top.spanning == ["string", "float", "int"]

    def test_custom_ids_allow_repeated_labels(self, basic_data):
        table = (
            TypTable(basic_data)
            .tab_spanner("Value", columns="int", id_="integer-value")
            .tab_spanner("Value", columns="float", id_="float-value")
        )

        assert table._typ_data.spanners.get_ids() == {"integer-value", "float-value"}

    def test_rejects_duplicate_default_label_id(self, basic_data):
        table = TypTable(basic_data).tab_spanner("Value", columns="int")

        with pytest.raises(ValueError, match="Spanner id 'Value' already exists"):
            table.tab_spanner("Value", columns="float")


@pytest.fixture
def delim_df():
    data = {
        "province.NL_ZH.pop": [1, 2, 3],
        "province.NL_ZH.gdp": [4, 5, 6],
        "province.NL_NH.pop": [7, 8, 9],
        "province.NL_NH.gdp": [10, 11, 12],
    }
    return pl.DataFrame(data)


class TestTabSpannerDelim:
    def test_basic_usage(self, table_check, delim_df):
        table = TypTable(delim_df).tab_spanner_delim()

        result = table.to_typst()

        assert result == external("uuid:a7820bd5-2407-4eb3-800b-94f37a598e9c.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_limit_one(self, table_check, delim_df):
        table = TypTable(delim_df).tab_spanner_delim(limit=1)

        result = table.to_typst()

        assert result == external("uuid:1854e8cd-b350-474f-bece-ac9ca2cf8462.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_split_first(self, table_check, delim_df):
        table = TypTable(delim_df).tab_spanner_delim(split="first", limit=1)

        result = table.to_typst()

        assert result == external("uuid:25c899c1-1631-4225-9360-3302fac85405.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_number_of_delim_does_not_match(self):
        data = {
            "province.NL_ZH.pop": [1, 2, 3],
            "NL_ZH.gdp": [4, 5, 6],
        }
        df = pl.DataFrame(data)

        with pytest.raises(ValueError, match="different length"):
            _ = TypTable(df).tab_spanner_delim()

    def test_no_splits_does_nothing(self, table_check, delim_df):
        table = TypTable(delim_df).tab_spanner_delim(delim="/")

        result = table.to_typst()

        assert result == external("uuid:6e67941e-c8ec-48ca-ad9f-46309375f305.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_single_occurrence_labels_keep_label_ids(self, delim_df):
        table = TypTable(delim_df).tab_spanner_delim()

        assert table._typ_data.spanners.get_ids() == {"province", "NL_ZH", "NL_NH"}

    def test_repeated_labels_across_levels(self, table_check):
        df = pl.DataFrame({"A.A.x": [1], "A.B.x": [2]})
        table = TypTable(df).tab_spanner_delim(delim=".")

        assert table._typ_data.spanners.get_ids() == {"A", "B", "A-1"}
        assert table._typ_data.spanners.get_spanner_by_id("A")[0] == 0
        assert table._typ_data.spanners.get_spanner_by_id("A-1")[0] == 1
        result = table.to_typst()

        assert result == external("uuid:911e93d9-f0fc-47b7-b1c1-b0072b322b04.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_repeated_labels_at_same_level(self):
        df = pl.DataFrame({"A.x": [1], "A.y": [2]})
        table = (
            TypTable(df)
            .tab_spanner_delim(columns=["A.x"], delim=".")
            .tab_spanner_delim(columns=["A.y"], delim=".")
        )

        assert table._typ_data.spanners.get_ids() == {"A", "A-1"}
        assert table._typ_data.spanners.get_spanner_by_id("A")[0] == 0
        assert table._typ_data.spanners.get_spanner_by_id("A-1")[0] == 0

    def test_repeated_label_skips_existing_suffix_id(self):
        df = pl.DataFrame({"A.A.x": [1], "A.B.x": [2], "other": [3]})
        table = (
            TypTable(df)
            .tab_spanner("Existing", columns="other", id_="A-1")
            .tab_spanner_delim(columns=["A.A.x", "A.B.x"], delim=".")
        )

        assert table._typ_data.spanners.get_ids() == {"A-1", "A", "B", "A-2"}

    def test_style_generated_colliding_spanner_id(self, table_check):
        df = pl.DataFrame({"A.A.x": [1], "A.B.x": [2]})
        table = (
            TypTable(df)
            .tab_spanner_delim(delim=".")
            .tab_style(
                text=style.TextStyle(fill="blue"),
                locator=locators.LocSpanner(spanner_ids=["A-1"]),
            )
        )
        result = table.to_typst()

        assert result == external("uuid:84f675dd-d006-4029-9769-e68bac1f8438.typ")

        warnings = table_check(result)

        assert len(warnings) == 0


class TestTabSpannerLabelWith:
    def test_relabel_all_spanners(self, table_check, delim_df):
        table = TypTable(delim_df).tab_spanner_delim().tab_spanner_label_with(str.title)
        result = table.to_typst()

        assert result == external("uuid:d1daf35f-30f0-4614-b25f-77752a32910c.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_filter_by_single_spanner_id(self, table_check, delim_df):
        table = (
            TypTable(delim_df)
            .tab_spanner_delim()
            .tab_spanner_label_with(lambda label: f"Group {label}", spanners="NL_ZH")
        )
        result = table.to_typst()

        assert result == external("uuid:7b3d94e8-377b-4593-b893-2fbd0e931b19.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_filter_by_multiple_spanner_ids_preserves_ids_for_styling(self, table_check, delim_df):
        table = (
            TypTable(delim_df)
            .tab_spanner_delim()
            .tab_spanner_label_with(lambda label: f"Group {label}", spanners=["province", "NL_NH"])
            .tab_style(
                text=style.TextStyle(fill="blue"),
                locator=locators.LocSpanner(spanner_ids=["province"]),
            )
        )
        result = table.to_typst()

        assert result == external("uuid:2c63793c-931e-4f7d-8567-a42addaa1e2a.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_filter_by_levels(self, table_check):
        df = pl.DataFrame({"a.b.c.x": [1], "a.b.d.x": [2]})
        table = (
            TypTable(df)
            .tab_spanner_delim(delim=".")
            .tab_spanner_label_with(str.upper, levels=[0, 2])
        )
        result = table.to_typst()

        assert result == external("uuid:8df076b2-110a-4e4f-b171-a2a7cf6382f2.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_combine_spanners_and_levels(self, table_check, delim_df):
        table = (
            TypTable(delim_df)
            .tab_spanner_delim()
            .tab_spanner_label_with(str.title, spanners=["province", "NL_NH"], levels=1)
        )
        result = table.to_typst()

        assert result == external("uuid:6210a1ac-1f38-4230-8ae9-535501aea387.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_skips_typst_labels_and_accepts_typst_return(self, table_check, basic_data):
        seen = []

        def relabel(label):
            seen.append(label)
            return Typst(f"#underline[{label}]")

        table = (
            TypTable(basic_data)
            .tab_spanner(Typst("#strong[Numeric]"), columns=["float", "int"], id_="numeric")
            .tab_spanner("Text", columns="string", id_="text")
            .tab_spanner_label_with(relabel)
        )
        result = table.to_typst()

        assert seen == ["Text"]
        assert result == external("uuid:6da559f6-e4f5-4861-a494-d36a841a45b8.typ")

        warnings = table_check(result)

        assert len(warnings) == 0

    def test_missing_nonnegative_level_matches_nothing(self, delim_df):
        table = TypTable(delim_df).tab_spanner_delim()
        before = table.to_typst()

        result = table.tab_spanner_label_with(str.upper, levels=5).to_typst()

        assert result == before

    @pytest.mark.parametrize("levels", [-1, [-1]])
    def test_rejects_negative_level(self, basic_data, levels):
        table = TypTable(basic_data).tab_spanner("Numeric", columns=["float", "int"])

        with pytest.raises(ValueError, match="Level may not be negative"):
            table.tab_spanner_label_with(str.upper, levels=levels)

    def test_rejects_unknown_spanner_ids(self, basic_data):
        table = TypTable(basic_data).tab_spanner("Numeric", columns=["float", "int"])

        with pytest.raises(ValueError, match=r"Spanner ids not found: \['missing'\]"):
            table.tab_spanner_label_with(str.upper, spanners=["missing"])

    def test_polars_and_pandas_output_match(self, table_check, delim_df):
        table = TypTable(delim_df).tab_spanner_delim().tab_spanner_label_with(str.title)
        polars_result = table.to_typst()

        pandas_result = (
            TypTable(delim_df.to_pandas())
            .tab_spanner_delim()
            .tab_spanner_label_with(str.title)
            .to_typst()
        )

        assert pandas_result == polars_result

        warnings = table_check(pandas_result)

        assert len(warnings) == 0

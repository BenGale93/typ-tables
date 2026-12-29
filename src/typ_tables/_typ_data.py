"""Module for managing the table state."""

import typing as t
import warnings
from dataclasses import dataclass, field, replace
from functools import cached_property

import narwhals as nw
from narwhals.typing import IntoDataFrame, IntoDataFrameT

from typ_tables import _locale, _locators, ttypes
from typ_tables._boxhead import Boxhead, ColInfo
from typ_tables._constants import ROW_INDEX, SUMMARY_STUB
from typ_tables._escape import Typst, escape_value
from typ_tables._formats import Formatter
from typ_tables._gutter import Gutters
from typ_tables._location import resolve_columns
from typ_tables._rendering import Cell, Content, Figure, Header, Renderable
from typ_tables._rendering.table import Footer
from typ_tables._scalars import is_missing_value, is_null_value, normalize_scalar
from typ_tables._spanners import Spanners
from typ_tables._stub import Stub, normalize_group_selector
from typ_tables._style import (
    CellStyleForCell,
    DefaultStyles,
    Sides,
    StyleHolder,
    TextStyleForCell,
)
from typ_tables._summary import SummaryRow, SummarySpec


@dataclass
class SummaryStyleIndex:
    """Resolved summary cell and stub styles keyed by row identity."""

    body: dict[tuple[str, ttypes.GroupKey | None, int, str], StyleHolder] = field(
        default_factory=dict
    )
    stub: dict[tuple[str, ttypes.GroupKey | None, int], StyleHolder] = field(default_factory=dict)


@dataclass(frozen=True)
class TabOptions:
    """Table options collection."""

    column_labels_hidden: bool = False
    locale: str | None = None


@dataclass(frozen=True)
class Heading:
    """Table heading metadata used to build the top header row.

    Attributes:
        _title: Optional heading title text or raw Typst.
        _subtitle: Optional heading subtitle text or raw Typst.
    """

    _title: str | Typst | None = None
    _subtitle: str | Typst | None = None

    @cached_property
    def title(self) -> str | Typst | None:
        """Return title text escaped for use in renderable content."""
        if self._title is None:
            return self._title
        return escape_value(self._title)

    @cached_property
    def subtitle(self) -> str | Typst | None:
        """Return subtitle text escaped for use in renderable content."""
        if self._subtitle is None:
            return self._subtitle
        return escape_value(self._subtitle)

    def to_typst(self, n_col: int, styles: StyleHolder) -> Header | None:
        """Build a renderable heading header.

        Args:
            n_col: Number of table columns to span.
            styles: Additional styles applied to the heading cell.

        Returns:
            A `Header`, or `None` when no title is set.
        """
        if not self.title:
            return None
        if not self.subtitle:
            title_contents = self.title
        else:
            title_contents = Typst(f"== {self.title} \\\n  {self.subtitle}")

        return Header(
            [Cell(Content(title_contents, styles.text), colspan=n_col, cell_style=styles.cell)]
        )


@dataclass(frozen=True)
class FigureArgs:
    """Figure metadata used to wrap the renderable table in `#figure`.

    Attributes:
        _caption: Optional figure caption text or raw Typst.
    """

    _caption: str | Typst | None = None
    _id: str | None = None

    @cached_property
    def caption(self) -> str | Typst | None:
        """Return caption text escaped for the renderable figure wrapper."""
        if self._caption is None:
            return self._caption
        return escape_value(self._caption)

    def to_typst(self, body: Renderable) -> Figure:
        """Build a renderable figure around an already-built table body."""
        return Figure(body, caption=self.caption, id=self._id)


@dataclass(kw_only=True)
class TypData:
    """Internal container with table structure, formatting, and styling state.

    Attributes:
        boxhead: Column definitions and presentation metadata.
        stub: Row stub and grouping metadata.
        formats: Ordered value formatters.
        substitute: Ordered substitution formatters.
        heading: Heading metadata.
        figure: Figure metadata.
        styles: Style rules keyed by locators.
        stubhead: Optional label for the stub header cell.
    """

    default_styles: DefaultStyles = field(default_factory=DefaultStyles)
    boxhead: Boxhead
    stub: Stub
    formats: list[Formatter]
    substitute: list[Formatter]
    heading: Heading
    figure: FigureArgs
    spanners: Spanners = field(default_factory=Spanners)
    styles: list[_locators.StyledLoc] = field(default_factory=list)
    stubhead: str | Typst = ""
    footer_notes: list[str | Typst] = field(default_factory=list)
    inset: str | Sides[ttypes.Relative] | None = None
    stroke: str | None = "none"
    gutters: Gutters = field(default_factory=Gutters)
    tab_options: TabOptions = field(default_factory=TabOptions)
    summary_rows: list[SummarySpec] = field(default_factory=list)
    grand_summary_rows: list[SummarySpec] = field(default_factory=list)

    @classmethod
    def from_data(
        cls,
        df: ttypes.Data[IntoDataFrame],
        rowname_col: list[str] | None,
        groupname_col: str | None,
    ) -> t.Self:
        """Build `TypData` initialized from a source dataset.

        Args:
            df: Source DataFrame with row index column already attached.
            rowname_col: Ordered source columns used as stub row labels.
            groupname_col: Optional column used for row grouping.

        Returns:
            A `TypData` instance with default formatting, figure, and styles.
        """
        stub = Stub.from_data(df, groupname_col=groupname_col)
        boxhead = Boxhead.from_data(df, rowname_col, groupname_col)
        return cls(
            boxhead=boxhead,
            stub=stub,
            formats=[],
            substitute=[],
            heading=Heading(),
            figure=FigureArgs(),
        )

    def _resolved_locale(self) -> _locale.Locale | None:
        """Resolve the configured table locale, if any."""
        if self.tab_options.locale is None:
            return None
        return _locale.resolve_locale(self.tab_options.locale)

    def format_df(self, df: ttypes.Data[IntoDataFrameT]) -> ttypes.Data[IntoDataFrameT]:
        """Apply all registered formatters to a dataset in order.

        Args:
            df: DataFrame to format.

        Returns:
            The formatted DataFrame.
        """
        resolved_locale = self._resolved_locale()
        new_df = df
        for f in self.formats:
            new_df = f.fmt(new_df, resolved_locale)
        for f in self.substitute:
            new_df = f.fmt(new_df, resolved_locale)
        return new_df

    def alignment(self) -> str:
        """Return Typst alignment tuple for visible table columns.

        Returns:
            A Typst tuple expression like `"(left, right, right)"`.
        """
        alignment_elements = [
            col.column_align for col in self.boxhead.get_stub_and_default_columns()
        ]
        joined_alignments = ", ".join(alignment_elements)
        return f"({joined_alignments})"

    def columns(self) -> str:
        """Return the number of visible table columns as a string.

        Returns:
            Column count represented as a string for Typst templates.
        """
        return str(len(self.boxhead))

    def header(self, original_data: ttypes.Data[IntoDataFrame]) -> list[Header]:
        """Build renderable table header rows.

        Args:
            original_data: Unformatted data.

        Returns:
            Header rows containing optional heading, spanners, and column labels.
        """
        columns = self.boxhead.get_stub_and_default_columns()

        headers: list[Header] = []
        if title_header := self._get_heading(len(columns)):
            headers.append(title_header)
        if spanners := self._get_spanner_headers(columns):
            headers.extend(spanners)

        if not self.tab_options.column_labels_hidden:
            headers.append(self._get_column_label_header(original_data, columns))

        return headers

    def footer(self) -> Footer | None:
        """Build renderable table footer row.

        Returns:
            Optional footer row containing optional heading, spanners, and column labels.
        """
        if not self.footer_notes:
            return None
        footer_content = Typst("\\ ".join(escape_value(c) for c in self.footer_notes))

        columns = self.boxhead.get_stub_and_default_columns()

        n_cols = len(columns)

        footer_style = self._build_footer_style()

        return Footer(
            [
                Cell(
                    content=Content(footer_content, text_style=footer_style.text),
                    colspan=n_cols,
                    cell_style=footer_style.cell,
                )
            ]
        )

    def _build_footer_style(self) -> StyleHolder:
        """Collect the merged style for the footer cell."""
        footer_style = self.default_styles.footer_cell
        for style_info in self.styles:
            if isinstance(style_info, _locators.StyledLocFooter):
                footer_style = footer_style | style_info.style

        return footer_style

    def _get_column_label_header(
        self,
        original_data: ttypes.Data[IntoDataFrame],
        columns: list[ColInfo],
    ) -> Header:
        """Build the header row containing the stub head and column labels."""
        column_label_styles = self._build_column_label_styles(original_data)
        stub_head_style = self._build_stub_head_style()
        stub_columns = [col for col in columns if col.col_type == "stub"]

        cells: list[Cell] = []
        if stub_columns:
            cells.append(
                Cell(
                    Content(self.stubhead, text_style=stub_head_style.text),
                    colspan=len(stub_columns),
                    cell_style=stub_head_style.cell,
                )
            )
        cells.extend(
            self._get_column_label_cell(col, column_label_styles)
            for col in columns
            if col.col_type != "stub"
        )
        return Header(cells)

    def _build_column_label_styles(
        self, original_data: ttypes.Data[IntoDataFrame]
    ) -> dict[str, StyleHolder]:
        """Collect merged styles for each styled column-label cell."""
        column_label_styles: dict[str, StyleHolder] = {}
        for style_info in self.styles:
            if not isinstance(style_info, _locators.StyledLocColumnLabels):
                continue

            columns_to_style = style_info.resolve(original_data)
            for column_to_style in columns_to_style:
                current_style = column_label_styles.get(
                    column_to_style, self.default_styles.header_cells
                )
                column_label_styles[column_to_style] = current_style | style_info.style

        return column_label_styles

    def _build_stub_head_style(self) -> StyleHolder:
        """Collect the merged style for the stub-head cell."""
        stub_head_style = self.default_styles.stub_header_cell
        for style_info in self.styles:
            if isinstance(style_info, _locators.StyledLocStubhead):
                stub_head_style = stub_head_style | style_info.style

        return stub_head_style

    def _get_column_label_cell(
        self,
        col: ColInfo,
        column_label_styles: dict[str, StyleHolder],
    ) -> Cell:
        """Build one data-column label cell in the column-label header row."""
        header_cell_style = column_label_styles.get(col.var, self.default_styles.header_cells)
        return Cell(
            Content(col.name, text_style=header_cell_style.text), cell_style=header_cell_style.cell
        )

    def _get_heading(self, n_col: int) -> Header | None:
        """Build the optional title/subtitle row above the column labels."""
        header_style = self.default_styles.header
        for style_info in self.styles:
            if isinstance(style_info, _locators.StyledLocHeader):
                header_style = header_style | style_info.style

        return self.heading.to_typst(n_col, header_style)

    def _get_spanner_headers(self, columns: list[ColInfo]) -> list[Header]:
        """Build all configured spanner rows above the column labels."""
        spanner_rows = [
            row
            for row in reversed(self.spanners.build_spanners([col.var for col in columns]))
            if any(cell.id_ is not None for cell in row)
        ]
        if not spanner_rows:
            return []

        spanner_styles = self._build_spanner_styles()
        return [
            Header(
                [
                    span_cell.to_typst(
                        spanner_styles.get(span_cell.id_, self.default_styles.spanner_cells)
                    )
                    for span_cell in row
                ]
            )
            for row in spanner_rows
        ]

    def _build_spanner_styles(self) -> dict[str | None, StyleHolder]:
        """Collect merged styles keyed by spanner id."""
        spanner_styles: dict[str | None, StyleHolder] = dict.fromkeys(
            self.spanners.get_ids(), self.default_styles.spanner_cells
        )
        for style_info in self.styles:
            if isinstance(style_info, _locators.StyledLocSpanner):
                if style_info.spanner_ids is None:
                    for id_, style in spanner_styles.items():
                        spanner_styles[id_] = style | style_info.style
                else:
                    for spanner_id in style_info.spanner_ids:
                        current_spanner_style = spanner_styles.get(
                            spanner_id, self.default_styles.spanner_cells
                        )
                        spanner_styles[spanner_id] = current_spanner_style | style_info.style

        return spanner_styles

    def ensure_summary_stub(self) -> None:
        """Add a synthetic stub column when grand summaries exist without a visible stub."""
        if any(col.col_type == "stub" for col in self.boxhead):
            return
        if self.grand_summary_rows and not any(col.var == SUMMARY_STUB for col in self.boxhead):
            self.boxhead.insert(0, ColInfo(var=SUMMARY_STUB, col_type="stub"))

    def format_summary_values(
        self, original_data: ttypes.Data[IntoDataFrame], values: dict[str, object]
    ) -> dict[str, object]:
        """Apply column formatters to summary row values.

        Formatters are applied in registration order to matching columns. They
        receive a single synthetic row containing all summary columns, so row
        selectors are ignored because summary rows are not source rows.

        Args:
            original_data: Unformatted source data used for backend selection.
            values: Raw aggregate values keyed by source column name.

        Returns:
            Formatted summary values keyed by source column name.
        """
        if not values:
            return {}
        frame = nw.from_dict(
            {ROW_INDEX: [0], **{col: [value] for col, value in values.items()}},
            backend=original_data.implementation,
        )
        resolved_locale = self._resolved_locale()
        for formatter in [*self.formats, *self.substitute]:
            cols = [col for col in formatter.cols if col in values]
            if not cols:
                continue
            frame = formatter.func.fmt(frame, cols, [0], resolved_locale)
        return {col: frame[col].item() for col in values}

    def _evaluate_summary(
        self,
        original_data: ttypes.Data[IntoDataFrame],
        subset: ttypes.Data[IntoDataFrame],
        expr: nw.Expr,
    ) -> dict[str, object]:
        """Evaluate one aggregate expression and format its values.

        The internal row-index column is excluded so expressions using Narwhals
        selectors resolve against source columns only.
        """
        result = subset.drop(ROW_INDEX).select(expr)
        if len(result) != 1:
            msg = "Summary expressions must aggregate to a single row."
            raise ValueError(msg)
        source_columns = {col for col in original_data.columns if col != ROW_INDEX}
        values: dict[str, object] = {}
        for col in result.columns:
            if col not in source_columns:
                msg = (
                    f"Summary expression produced unknown column {col!r}; "
                    "use source column names in summary expressions."
                )
                raise ValueError(msg)
            value = result[col].item()
            if not is_missing_value(value):
                values[col] = value
        return self.format_summary_values(original_data, values)

    @staticmethod
    def _order_and_number_rows(rows: list[SummaryRow]) -> list[SummaryRow]:
        """Order top rows before bottom rows and assign positions."""
        ordered = [row for row in rows if row.side == "top"] + [
            row for row in rows if row.side == "bottom"
        ]
        return [replace(row, position=position) for position, row in enumerate(ordered)]

    def _resolve_group_summaries(
        self, original_data: ttypes.Data[IntoDataFrame]
    ) -> dict[ttypes.GroupKey, list[SummaryRow]]:
        """Compute summary rows for each targeted row group."""
        if not self.summary_rows or not self.stub.group_rows:
            return {}
        summaries: dict[ttypes.GroupKey, list[SummaryRow]] = {}
        for group in self.stub.group_rows:
            subset = original_data.filter(nw.col(ROW_INDEX).is_in(group.indices))
            rows: list[SummaryRow] = []
            for spec in self.summary_rows:
                if spec.groups is not None and group.group_id not in spec.groups:
                    continue
                for label, expr in spec.fns.items():
                    values = self._evaluate_summary(original_data, subset, expr)
                    rows.append(
                        SummaryRow(
                            kind="group",
                            label=label,
                            values=values,
                            missing_text=spec.missing_text,
                            side=spec.side,
                            group_id=group.group_id,
                        )
                    )
            ordered = self._order_and_number_rows(rows)
            if ordered:
                summaries[group.group_id] = ordered
        return summaries

    def _resolve_grand_summaries(
        self, original_data: ttypes.Data[IntoDataFrame]
    ) -> list[SummaryRow]:
        """Compute grand summary rows for the whole table."""
        rows: list[SummaryRow] = []
        for spec in self.grand_summary_rows:
            for label, expr in spec.fns.items():
                values = self._evaluate_summary(original_data, original_data, expr)
                rows.append(
                    SummaryRow(
                        kind="grand",
                        label=label,
                        values=values,
                        missing_text=spec.missing_text,
                        side=spec.side,
                    )
                )
        return self._order_and_number_rows(rows)

    @staticmethod
    def _select_group_summary_rows(
        groups: ttypes.GroupKey | t.Sequence[ttypes.GroupKey] | None,
        rows_selector: _locators.SummaryRowSelector,
        group_summaries: dict[ttypes.GroupKey, list[SummaryRow]],
    ) -> list[SummaryRow]:
        """Resolve group and row selectors to group summary rows."""
        selected_groups = normalize_group_selector(groups)
        target_groups = list(group_summaries) if selected_groups is None else list(selected_groups)
        selected: list[SummaryRow] = []
        for group_id in target_groups:
            group_rows = group_summaries.get(group_id, [])
            if not group_rows:
                continue
            labels = [row.label for row in group_rows]
            positions = _locators.resolve_summary_row_positions(rows_selector, labels)
            selected.extend(group_rows[position] for position in positions)
        return selected

    @staticmethod
    def _select_grand_summary_rows(
        rows_selector: _locators.SummaryRowSelector,
        grand_summaries: list[SummaryRow],
    ) -> list[SummaryRow]:
        """Resolve a row selector to grand summary rows."""
        labels = [row.label for row in grand_summaries]
        positions = _locators.resolve_summary_row_positions(rows_selector, labels)
        return [grand_summaries[position] for position in positions]

    @staticmethod
    def _index_summary_body_style(
        index: SummaryStyleIndex,
        target_rows: list[SummaryRow],
        cols: list[str],
        style_info: _locators.StyledLocSummary | _locators.StyledLocGrandSummary,
    ) -> None:
        """Merge one summary body style rule into the style index."""
        for row in target_rows:
            for col in cols:
                key = (row.kind, row.group_id, row.position, col)
                index.body[key] = index.body.get(key, StyleHolder()) | style_info.style

    @staticmethod
    def _index_summary_stub_style(
        index: SummaryStyleIndex,
        target_rows: list[SummaryRow],
        style_info: _locators.StyledLocSummaryStub | _locators.StyledLocGrandSummaryStub,
    ) -> None:
        """Merge one summary stub style rule into the style index."""
        for row in target_rows:
            key = (row.kind, row.group_id, row.position)
            index.stub[key] = index.stub.get(key, StyleHolder()) | style_info.style

    def _build_summary_style_index(
        self,
        original_data: ttypes.Data[IntoDataFrame],
        group_summaries: dict[ttypes.GroupKey, list[SummaryRow]],
        grand_summaries: list[SummaryRow],
    ) -> SummaryStyleIndex:
        """Resolve summary style locators into cell and stub style indexes."""
        index = SummaryStyleIndex()
        for style_info in self.styles:
            if isinstance(style_info, _locators.StyledLocSummary):
                target_rows = self._select_group_summary_rows(
                    style_info.groups, style_info.rows, group_summaries
                )
                cols = resolve_columns(original_data, style_info.columns)
                self._index_summary_body_style(index, target_rows, cols, style_info)
            elif isinstance(style_info, _locators.StyledLocSummaryStub):
                target_rows = self._select_group_summary_rows(
                    style_info.groups, style_info.rows, group_summaries
                )
                self._index_summary_stub_style(index, target_rows, style_info)
            elif isinstance(style_info, _locators.StyledLocGrandSummary):
                target_rows = self._select_grand_summary_rows(style_info.rows, grand_summaries)
                cols = resolve_columns(original_data, style_info.columns)
                self._index_summary_body_style(index, target_rows, cols, style_info)
            elif isinstance(style_info, _locators.StyledLocGrandSummaryStub):
                target_rows = self._select_grand_summary_rows(style_info.rows, grand_summaries)
                self._index_summary_stub_style(index, target_rows, style_info)
        return index

    def _summary_rows_for_side(
        self,
        rows: list[SummaryRow],
        side: str,
        columns: list[ColInfo],
        style_index: SummaryStyleIndex,
    ) -> list[list[Cell]]:
        """Render summary rows matching `side`."""
        return [
            self._get_summary_row(row, columns, style_index) for row in rows if row.side == side
        ]

    def body(
        self, data: ttypes.Data[IntoDataFrame], original_data: ttypes.Data[IntoDataFrame]
    ) -> list[list[Cell]]:
        """Build renderable rows for the table body.

        Args:
            data: Formatted data with table row index intact.
            original_data: Unformatted data.

        Returns:
            Rows of renderable table cells.
        """
        columns = self.boxhead.get_stub_and_default_columns()
        n_cols = len(columns)
        schema = data.schema
        cell_styles = self._build_cell_style_index(original_data, columns)
        row_group_styles = self._build_row_group_styles(original_data)
        group_summaries = self._resolve_group_summaries(original_data)
        grand_summaries = self._resolve_grand_summaries(original_data)
        summary_style_index = self._build_summary_style_index(
            original_data, group_summaries, grand_summaries
        )

        body_cells = self._summary_rows_for_side(
            grand_summaries, "top", columns, summary_style_index
        )

        prev_group_info = None
        ordered_index = self.stub.group_indices_map()
        for index, (i, group_info) in enumerate(ordered_index):
            if group_info is not None and group_info is not prev_group_info:
                body_cells.append(self._get_group_row(group_info, n_cols, row_group_styles))
                prev_group_info = group_info
                group_rows = group_summaries.get(group_info.group_id, [])
                body_cells.extend(
                    self._summary_rows_for_side(group_rows, "top", columns, summary_style_index)
                )

            body_cells.append(self._get_data_row(data, i, columns, cell_styles, schema))

            is_last_in_group = (
                index == len(ordered_index) - 1 or ordered_index[index + 1][1] is not group_info
            )
            if group_info is not None and is_last_in_group:
                group_rows = group_summaries.get(group_info.group_id, [])
                body_cells.extend(
                    self._summary_rows_for_side(group_rows, "bottom", columns, summary_style_index)
                )

        body_cells.extend(
            self._summary_rows_for_side(grand_summaries, "bottom", columns, summary_style_index)
        )

        return body_cells

    def _build_cell_style_index(
        self, data: ttypes.Data[IntoDataFrame], columns: list[ColInfo]
    ) -> dict[_locators.CellPos, StyleHolder]:
        """Precompute merged styles for each addressable body cell."""
        styles: dict[_locators.CellPos, StyleHolder] = {}
        stub_columns = [col.var for col in columns if col.col_type == "stub"]
        stub_column_set = set(stub_columns)

        for style_info in self.styles:
            if isinstance(style_info, _locators.StyledLocBody):
                for pos in style_info.resolve(data):
                    if pos.column in stub_column_set:
                        continue
                    current_style = styles.get(pos, StyleHolder())
                    styles[pos] = current_style | style_info.style[pos.row]

            if isinstance(style_info, _locators.StyledLocStub) and stub_columns:
                for pos in style_info.resolve(data, stub_columns):
                    current_style = styles.get(pos, StyleHolder())
                    styles[pos] = current_style | style_info.style[pos.row]

            if isinstance(style_info, _locators.StyledLocDataColor):
                for pos, fill in style_info.fills.items():
                    current_style = styles.get(pos, StyleHolder())
                    cell_style = CellStyleForCell(fill=fill)
                    text_fill = style_info.text_fills.get(pos)
                    text_style = (
                        TextStyleForCell(fill=text_fill)
                        if text_fill is not None
                        else TextStyleForCell()
                    )
                    styles[pos] = current_style | StyleHolder(text=text_style, cell=cell_style)

        return styles

    def _build_row_group_styles(
        self, original_data: ttypes.Data[IntoDataFrame]
    ) -> _locators.RowGroupStyles:
        """Collect row-group style assignments resolved against source data."""
        row_group_styles = _locators.RowGroupStyles()
        row_group_col = self.boxhead.get_group_column_name()

        for style_info in self.styles:
            if not isinstance(style_info, _locators.StyledLocRowGroup):
                continue
            if row_group_col is None:
                warnings.warn(
                    "Row-group style locator was used but no row-group was set.", stacklevel=2
                )
                continue

            group_values = style_info.resolve(original_data, row_group_col)
            row_group_styles.append(group_values, style_info.style)

        return row_group_styles

    def _get_group_row(
        self,
        group_info: t.Any,
        n_cols: int,
        row_group_styles: _locators.RowGroupStyles,
    ) -> list[Cell]:
        """Build a row-group heading row."""
        group_cell_style = row_group_styles.get_style(
            group_info.group_id, self.default_styles.row_group
        )
        return [
            Cell(
                Content(group_info.name, text_style=group_cell_style.text),
                colspan=n_cols,
                cell_style=group_cell_style.cell,
            )
        ]

    def _get_data_row(
        self,
        data: ttypes.Data[IntoDataFrame],
        row_idx: int,
        columns: list[ColInfo],
        cell_styles: dict[_locators.CellPos, StyleHolder],
        schema: nw.Schema,
    ) -> list[Cell]:
        """Build a single data row."""
        body_cells = []
        for col in columns:
            if col.col_type == "stub":
                default_style = self.default_styles.stub_cell
            else:
                default_style = self.default_styles.body_cell
            body_cell_style = default_style | cell_styles.get(
                _locators.CellPos(row=row_idx, column=col.var)
            )
            if col.var == SUMMARY_STUB:
                cell_content = None
            else:
                cell_content = normalize_scalar(data[row_idx][col.var].item())
                if is_null_value(
                    cell_content, include_numeric_nan=not schema[col.var].is_numeric()
                ):
                    cell_content = None
            body_cells.append(
                Cell(
                    Content(cell_content, text_style=body_cell_style.text),
                    cell_style=body_cell_style.cell,
                )
            )

        return body_cells

    def _get_summary_row(
        self,
        row: SummaryRow,
        columns: list[ColInfo],
        style_index: SummaryStyleIndex,
    ) -> list[Cell]:
        """Build a single summary row."""
        stub_columns = [col for col in columns if col.col_type == "stub"]
        body_cells = [
            self._get_summary_stub_cell(row, len(stub_columns), style_index)
            for _ in stub_columns[:1]
        ]
        body_cells.extend(
            self._get_summary_data_cell(row, col, style_index)
            for col in columns
            if col.col_type != "stub"
        )
        return body_cells

    def _get_summary_stub_cell(
        self,
        row: SummaryRow,
        colspan: int,
        style_index: SummaryStyleIndex,
    ) -> Cell:
        """Build the spanning stub cell for a summary row."""
        default_style = (
            self.default_styles.grand_summary_stub
            if row.kind == "grand"
            else self.default_styles.summary_stub
        )
        cell_style = default_style | style_index.stub.get(
            (row.kind, row.group_id, row.position), StyleHolder()
        )
        return Cell(
            Content(row.label, text_style=cell_style.text),
            colspan=colspan,
            cell_style=cell_style.cell,
        )

    def _get_summary_data_cell(
        self,
        row: SummaryRow,
        col: ColInfo,
        style_index: SummaryStyleIndex,
    ) -> Cell:
        """Build a data cell for a summary row."""
        default_style = (
            self.default_styles.grand_summary_cell
            if row.kind == "grand"
            else self.default_styles.summary_cell
        )
        cell_style = default_style | style_index.body.get(
            (row.kind, row.group_id, row.position, col.var), StyleHolder()
        )
        return Cell(
            Content(row.values.get(col.var, row.missing_text), text_style=cell_style.text),
            cell_style=cell_style.cell,
        )

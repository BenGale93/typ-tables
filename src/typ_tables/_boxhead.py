"""Module containing functionality related to the column headers."""

import typing as t
import warnings
from dataclasses import dataclass

from narwhals.typing import IntoDataFrame

from typ_tables import _constants, _escape, ttypes

ColType = t.Literal["default", "stub", "row_group", "hidden"]


@dataclass
class ColInfo:
    """Container for information about each column."""

    var: str
    col_type: ColType
    column_label: str | _escape.Typst | None = None
    column_align: ttypes.Alignment | ttypes.Auto = "auto"
    column_width: str | None = None

    @property
    def name(self) -> _escape.Typst:
        """Return the name of the column the table should use."""
        return _escape.Typst(_escape.escape_value(self.column_label or self.var))


class Boxhead(list[ColInfo]):
    """Represents the boxhead of the table."""

    def __init__(
        self, columns: t.Iterable[ColInfo] = (), *, stub_order: list[str] | None = None
    ) -> None:
        """Initialise the boxhead with optional explicit stub column order."""
        super().__init__(columns)
        self.stub_order = stub_order

    def __len__(self) -> int:
        """Number of columns the boxhead will render to."""
        return len(self.get_stub_and_default_columns())

    def reorder(self, columns: list[str]) -> t.Self:
        boxh_cols = [col.var for col in self]

        if set(columns) != set(boxh_cols):  # pragma: no cover
            msg = "Reordering vars must contain all boxhead vars."
            raise ValueError(msg)

        new_boxhead = []
        for col in columns:
            indx = boxh_cols.index(col)
            new_boxhead.append(self[indx])

        return type(self)(new_boxhead, stub_order=self.stub_order)

    def set_cols_hidden(self, col_names: t.Iterable[str]) -> None:
        """Sets the columns as hidden."""
        for col in self:
            if col.var in col_names:
                col.col_type = "hidden"

    def set_cols_align(self, col_names: t.Iterable[str], align: ttypes.Alignment) -> None:
        """Sets the alignment of the given columns."""
        col_names = list(col_names)
        for col in self:
            if col.var not in col_names:
                continue
            if col.col_type == "row_group":
                warnings.warn(
                    "Setting alignment on the row group column, this will do nothing.", stacklevel=2
                )
                continue
            col.column_align = align

    def set_cols_label(self, col_labels: dict[str, str | _escape.Typst]) -> None:
        """Sets the labels of the columns using the given map."""
        for col in self:
            new_label = col_labels.get(col.var)
            if new_label is not None:
                col.column_label = new_label

    def label_with(self, fn: t.Callable[[str], str | _escape.Typst], columns: list[str]) -> None:
        """Relabel selected columns using a function of their current label.

        The function receives each column's current plain string label (the
        explicit label if set, otherwise the source column name) and returns
        the new label. Raw Typst labels are left unchanged.
        """
        columns_set = set(columns)
        for col in self:
            if col.var not in columns_set:
                continue
            if isinstance(col.column_label, _escape.Typst):
                continue
            current_label = col.column_label if col.column_label is not None else col.var
            col.column_label = fn(current_label)

    def get_group_column_name(self) -> str | None:
        """Gets the default columns."""
        row_group_cols = self._get_columns_of_type("row_group")
        if len(row_group_cols) == 0:
            return None
        return row_group_cols[0].var

    def get_default_columns(self) -> list[ColInfo]:
        """Gets the default columns."""
        return self._get_columns_of_type("default")

    def get_stub_and_default_columns(self) -> list[ColInfo]:
        """Gets the stub and then default columns."""
        stub_columns = self._get_columns_of_type("stub")
        if self.stub_order is not None:
            by_var = {col.var: col for col in stub_columns}
            ordered_stubs = [by_var.pop(var) for var in self.stub_order if var in by_var]
            ordered_stubs.extend(by_var.values())
            stub_columns = ordered_stubs
        return [*stub_columns, *self.get_default_columns()]

    def _get_columns_of_type(self, col_type: ColType) -> list[ColInfo]:
        return [c for c in self if c.col_type == col_type]

    @classmethod
    def from_data(
        cls,
        data: ttypes.Data[IntoDataFrame],
        rowname_cols: list[str] | None,
        groupname_col: str | None,
    ) -> t.Self:
        """Creates boxhead from the given data."""
        boxhead = cls([])
        for name in data.columns:
            if name == _constants.ROW_INDEX:
                continue
            if rowname_cols is not None and name in rowname_cols:
                col_type = "stub"
            elif name == groupname_col:
                col_type = "row_group"
            else:
                col_type = "default"
            col_info = ColInfo(var=name, col_type=col_type, column_align="auto")
            boxhead.append(col_info)
        return cls(boxhead, stub_order=rowname_cols)

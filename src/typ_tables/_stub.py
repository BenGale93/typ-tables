"""Module containing functionality related to the left hand side of the table."""

import typing as t
from collections.abc import Hashable, Sequence
from dataclasses import dataclass, field

from narwhals.typing import IntoDataFrame

from typ_tables import _constants, ttypes
from typ_tables._scalars import is_missing_value

if t.TYPE_CHECKING:
    from typ_tables._boxhead import Boxhead


def normalize_group_key(value: object) -> ttypes.GroupKey:
    """Normalize a group key so missing values compare consistently.

    Raises:
        TypeError: If the non-missing group key is not hashable.
    """
    if is_missing_value(value):
        return None
    if not isinstance(value, Hashable):
        msg = f"Group keys must be hashable, got {type(value).__name__}."
        raise TypeError(msg)
    return value


def normalize_group_selector(
    groups: ttypes.GroupKey | Sequence[ttypes.GroupKey] | None,
) -> tuple[ttypes.GroupKey, ...] | None:
    """Normalize a scalar or sequence of selected group keys.

    Strings and bytes are treated as scalar keys rather than sequences of
    characters/bytes. Tuples are sequences and are therefore split into
    separate keys; wrap a tuple-valued key in a list to select it as one key.
    """
    if groups is None:
        return None
    if isinstance(groups, (str, bytes)) or not isinstance(groups, Sequence):
        items: Sequence[ttypes.GroupKey] = [t.cast("ttypes.GroupKey", groups)]
    else:
        items = groups
    return tuple(dict.fromkeys(normalize_group_key(item) for item in items))


def normalize_rowname_cols(rowname_col: str | list[str] | None) -> list[str] | None:
    """Normalize the stub column argument to an ordered list of column names.

    Raises:
        ValueError: If an empty list or duplicate column names are supplied.
    """
    if rowname_col is None:
        return None
    if isinstance(rowname_col, str):
        return [rowname_col]
    if not rowname_col:
        msg = "rowname_col must contain at least one column."
        raise ValueError(msg)
    if len(set(rowname_col)) != len(rowname_col):
        msg = "rowname_col cannot contain duplicate columns."
        raise ValueError(msg)
    return list(rowname_col)


@dataclass
class RowInfo:
    """Container class for row information."""

    rownum_i: int
    group_id: ttypes.GroupKey | None = None
    group_label: str | None = None
    built: bool = False


@dataclass
class GroupRowInfo:
    """Container class for grouping row information."""

    group_id: ttypes.GroupKey
    group_label: str | None = None
    indices: list[int] = field(default_factory=list)
    summary_row_side: str | None = None

    @property
    def name(self) -> str:
        """Return the name of the group row."""
        if self.group_label is not None:
            return self.group_label
        if self.group_id is None:
            return ""
        return str(self.group_id)


class GroupRows(list[GroupRowInfo]):
    """List of grouping rows."""

    @classmethod
    def from_data(cls, data: ttypes.Data[IntoDataFrame], group_key: str) -> t.Self:
        """Create an instance from the underlying data.

        Missing group keys are normalised to `None` and placed after groups
        with values.
        """
        group_map: dict[ttypes.GroupKey, list[int]] = {}
        group_values = data[group_key].to_list()
        row_indices = data[_constants.ROW_INDEX].to_list()
        for group, row_index in zip(group_values, row_indices, strict=True):
            group_map.setdefault(normalize_group_key(group), []).append(row_index)

        group_rows = [
            GroupRowInfo(group_id=group_id, indices=ind) for group_id, ind in group_map.items()
        ]
        group_rows.sort(key=lambda group_row: group_row.group_id is None)
        return cls(group_rows)

    def indices_map(self, n: int) -> list[tuple[int, GroupRowInfo | None]]:
        """Return pairs of row index, group label for all rows in data.

        Note that when no groupings exist, n is used to return from range(n).
        In this case, None is used to indicate there is no grouping.
        """
        return (
            [(ii, None) for ii in range(n)]
            if not self
            else [(ind, info) for info in self for ind in info.indices]
        )


class Stub:
    """Container for row information and labels, along with grouping information.

    This class handles the following:

      * Creating row and grouping information from data.
      * Determining row order for final presentation.

    Note that the order of entries in .group_rows determines final rendering order.
    When .group_rows is empty, the original data order is used.
    """

    rows: list[RowInfo]
    group_rows: GroupRows

    def __init__(self, rows: list[RowInfo], group_rows: GroupRows) -> None:
        """Initialise the stub with the given rows and grouping rows."""
        self.rows = rows.copy()
        self.group_rows = group_rows

    @classmethod
    def from_data(
        cls,
        data: ttypes.Data[IntoDataFrame],
        groupname_col: str | None = None,
    ) -> t.Self:
        """Create an instance from the underlying data."""
        n_rows = len(data)
        row_indices = list(range(n_rows))

        group_id = (
            [normalize_group_key(group) for group in data[groupname_col].to_list()]
            if groupname_col is not None
            else [None] * n_rows
        )

        row_info = [
            RowInfo(rownum_i=row_index, group_id=group)
            for row_index, group in zip(row_indices, group_id, strict=True)
        ]

        if groupname_col is None:
            group_rows = GroupRows([])
        else:
            group_rows = GroupRows.from_data(data, group_key=groupname_col)

        return cls(row_info, group_rows)

    def group_indices_map(self) -> list[tuple[int, GroupRowInfo | None]]:
        return self.group_rows.indices_map(len(self.rows))

    def update_group_row_labels(self, data: ttypes.Data[IntoDataFrame], boxhead: "Boxhead") -> None:
        """Updates the group row labels based on the formatted data."""
        rowgroup_var = boxhead.get_group_column_name()
        if rowgroup_var is None:
            return

        for group_row in self.group_rows:
            if group_row.group_id is None:
                group_row.group_label = ""
                continue
            first_index = group_row.indices[0]
            group_row.group_label = str(data.item(row=first_index, column=rowgroup_var))

"""Summary row definitions and computed row metadata."""

import numbers
import typing as t
from dataclasses import dataclass

import narwhals as nw

from typ_tables import ttypes

Side = t.Literal["bottom", "top"]
"""Placement of summary rows relative to the data they summarise."""


def validate_side(side: str) -> Side:
    """Validate and narrow a summary row side value.

    Args:
        side: Requested side value.

    Returns:
        The validated side literal.

    Raises:
        ValueError: If `side` is not `"bottom"` or `"top"`.
    """
    if side not in ("bottom", "top"):
        msg = "side must be 'bottom' or 'top'."
        raise ValueError(msg)
    return t.cast("Side", side)


@dataclass(frozen=True)
class SummarySpec:
    """Definition of one `summary_rows` or `grand_summary_rows` call.

    Attributes:
        fns: Mapping from summary row labels to aggregate expressions.
        side: Whether summary rows are placed at the bottom or top.
        missing_text: Text shown for columns not produced by an expression
            or whose aggregate is missing.
        groups: Normalized group keys targeted by group summaries. `None`
            targets all groups.
    """

    fns: dict[str, nw.Expr]
    side: Side = "bottom"
    missing_text: str = "—"
    groups: tuple[ttypes.GroupKey, ...] | None = None


@dataclass(frozen=True)
class SummaryRow:
    """A computed summary row ready for rendering and styling.

    Attributes:
        kind: Whether this is a group or grand summary row.
        label: Summary row label shown in the stub.
        values: Formatted aggregate values keyed by source column name.
        missing_text: Fallback text for columns without a value.
        side: Whether the row is placed at the bottom or top.
        group_id: Owning normalized group key for group summary rows.
        position: Zero-based row position among summary rows in the same
            scope and side order, with top rows before bottom rows.
    """

    kind: t.Literal["group", "grand"]
    label: str
    values: dict[str, object]
    missing_text: str
    side: Side
    group_id: ttypes.GroupKey | None = None
    position: int = 0


def is_missing_value(value: object) -> bool:
    """Return whether a scalar value should be treated as missing.

    Handles `None`, NaN, NaT, and `pd.NA`-like values without depending on a
    specific backend.

    Args:
        value: Scalar value to inspect.

    Returns:
        `True` for missing scalar values, otherwise `False`.
    """
    if value is None:
        return True
    try:
        if value != value:  # noqa: PLR0124
            return True
    except (TypeError, ValueError):
        return True
    return False


def is_null_value(value: object, *, include_numeric_nan: bool = False) -> bool:
    """Return whether a scalar is null, with explicit handling for numeric NaN.

    Numeric NaN remains available to formatters by default, since they handle
    non-finite values explicitly. Backend null scalars such as `pd.NA` and `NaT`
    are detected without importing a specific DataFrame backend.

    Args:
        value: Scalar value to inspect.
        include_numeric_nan: Whether numeric NaN should count as null. This is
            useful for non-numeric columns, where some backends represent
            missing values as a raw floating-point NaN.

    Returns:
        `True` for null-like scalars, otherwise `False`.
    """
    if isinstance(value, numbers.Number):
        return include_numeric_nan and is_missing_value(value)
    return is_missing_value(value)

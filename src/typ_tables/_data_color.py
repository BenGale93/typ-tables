"""Internal logic for `TypTable.data_color()` numeric sequential colour scales."""

import math
import numbers
import typing as t
from dataclasses import dataclass
from decimal import Decimal

import narwhals as nw
from narwhals.typing import IntoDataFrame

from typ_tables import _color, _locators
from typ_tables._constants import ROW_INDEX
from typ_tables._location import resolve_columns, resolve_rows
from typ_tables._scalars import is_missing_value, normalize_scalar
from typ_tables.ttypes import Data

_DOMAIN_LENGTH = 2


@dataclass(frozen=True)
class Domain:
    """A validated (low, high) domain for a colour scale."""

    low: float
    high: float


@dataclass(frozen=True)
class ColorScaleConfig:
    """Configuration for computing data_color fills."""

    palette: list[_color.Color]
    domain: Domain | None
    missing_fill: str | None


def validate_domain(domain: t.Any) -> Domain:
    """Validate an explicit domain parameter.

    Args:
        domain: The domain value to validate. Must be a (low, high) pair of
            finite, non-boolean numeric values with low <= high.

    Returns:
        A validated `Domain`.

    Raises:
        ValueError: If the domain is malformed, non-finite, or has low > high.
        TypeError: If a domain bound has an invalid type.
    """
    if not isinstance(domain, tuple) or len(domain) != _DOMAIN_LENGTH:
        msg = f"domain must be a (low, high) pair, got {domain!r}"
        raise ValueError(msg)
    low, high = domain
    for v, name in [(low, "low"), (high, "high")]:
        if isinstance(v, bool):
            msg = f"domain {name} must not be a boolean: {v!r}"
            raise TypeError(msg)
        if not isinstance(v, (numbers.Real, Decimal)):
            msg = f"domain {name} must be a number, got {type(v).__name__}"
            raise TypeError(msg)
        if not math.isfinite(float(v)):
            msg = f"domain {name} must be finite, got {v!r}"
            raise ValueError(msg)
    if low > high:
        msg = f"domain low ({low}) must not exceed high ({high})"
        raise ValueError(msg)
    return Domain(low=float(low), high=float(high))


def parse_missing_fill(missing_fill: str | None) -> str | None:
    """Validate and convert a missing_fill colour to a Typst paint string.

    Args:
        missing_fill: A colour string or None.

    Returns:
        A Typst paint string, or None if missing_fill was None.

    Raises:
        ValueError: If the colour string is invalid.
    """
    if missing_fill is None:
        return None
    try:
        color = _color.Color.from_string(missing_fill)
    except ValueError as e:
        msg = f"Invalid missing_fill colour: {missing_fill!r}"
        raise ValueError(msg) from e
    return color.to_typst()


def is_numeric_column(dtype: nw.dtypes.DType) -> bool:
    """Check whether a Narwhals dtype is numeric for data_color purposes.

    Integers, floats, Decimal, and booleans are numeric. Unknown/Null dtypes
    (all-missing columns in some backends) are also accepted.
    """
    if dtype == nw.Boolean:
        return True
    if dtype.is_numeric():
        return True
    return str(dtype) in ("Unknown", "Null")


def _to_finite_float(raw: t.Any) -> float | None:
    """Convert a non-boolean scalar to a finite float, or None if missing/non-finite."""
    if is_missing_value(raw):
        return None
    f = float(raw)  # type: ignore[arg-type]
    return f if math.isfinite(f) else None


def _collect_finite_values(
    values: list[t.Any], selected_rows: list[int], *, is_bool: bool
) -> list[float]:
    """Collect finite numeric values from selected rows."""
    finite_vals: list[float] = []
    for r in selected_rows:
        raw = normalize_scalar(values[r])
        if is_bool:
            if not is_missing_value(raw):
                finite_vals.append(1.0 if raw else 0.0)
            continue
        f = _to_finite_float(raw)
        if f is not None:
            finite_vals.append(f)
    return finite_vals


def infer_domain(values: list[t.Any], selected_rows: list[int], *, is_bool: bool) -> Domain | None:
    """Infer a domain from selected row values using finite values only.

    Args:
        values: All source values for a column.
        selected_rows: Row positions to consider for inference.
        is_bool: Whether the column is boolean (keyword-only).

    Returns:
        A `Domain` from min to max of finite values, or None if no finite
        values exist (all-missing column).
    """
    finite_vals = _collect_finite_values(values, selected_rows, is_bool=is_bool)
    if not finite_vals:
        return None
    return Domain(low=min(finite_vals), high=max(finite_vals))


def _value_to_float(raw: t.Any, *, is_bool: bool) -> float | None:
    """Convert a scalar value to a float for colour mapping.

    Returns None for missing values. Non-finite values (inf, -inf) are
    returned as-is for clamping in `_compute_single_fill`.
    """
    if is_missing_value(raw):
        return None
    if is_bool or isinstance(raw, bool):
        return 1.0 if raw else 0.0
    return float(raw)  # type: ignore[arg-type]


def _compute_single_fill(
    raw: t.Any,
    col_domain: Domain | None,
    config: ColorScaleConfig,
    *,
    is_bool: bool,
) -> str | None:
    """Compute the Typst fill paint string for a single cell value."""
    num_val = _value_to_float(raw, is_bool=is_bool)
    if num_val is None or math.isnan(num_val):
        return config.missing_fill

    if col_domain is None:
        # No domain (all values were non-finite or missing).
        return config.missing_fill

    if math.isinf(num_val):
        num_val = col_domain.high if num_val > 0 else col_domain.low
    elif config.domain is not None and not (col_domain.low <= num_val <= col_domain.high):
        # Finite value outside explicit domain: treat as missing.
        return config.missing_fill

    color = _color.color_for_value(num_val, (col_domain.low, col_domain.high), config.palette)
    return color.to_typst()


def _resolve_selected_columns(
    df: Data[IntoDataFrame],
    boxhead_columns: list[t.Any],
    columns: t.Any,
) -> list[str]:
    """Resolve the column selector to a list of non-stub column names."""
    source_columns = [c for c in df.columns if c != ROW_INDEX]
    stub_cols = {col.var for col in boxhead_columns if col.col_type in ("stub", "row_group")}

    if columns is None:
        return [c for c in source_columns if c not in stub_cols]
    return [c for c in resolve_columns(df, columns) if c not in stub_cols]


def _check_column_numeric(
    df: Data[IntoDataFrame],
    col_name: str,
    selected_rows: list[int],
) -> bool:
    """Check if a column is numeric, returning True for all-missing columns.

    Raises ValueError for non-numeric columns that have non-missing values.
    """
    dtype = df.schema[col_name]
    if is_numeric_column(dtype):
        return dtype == nw.Boolean

    # Check if all selected values are missing — an all-missing column is
    # allowed (no inferred domain, only missing_fill).
    col_values = df[col_name].to_list()
    all_missing = all(is_missing_value(normalize_scalar(col_values[r])) for r in selected_rows)
    if not all_missing:
        msg = (
            f"Column {col_name!r} is non-numeric (dtype: {dtype}). "
            "data_color() requires numeric columns."
        )
        raise ValueError(msg)
    return False


def compute_fills(
    df: Data[IntoDataFrame],
    boxhead_columns: list[t.Any],
    columns: t.Any,
    rows: t.Any,
    config: ColorScaleConfig,
) -> dict[_locators.CellPos, str]:
    """Compute fill paint strings for all selected cells.

    Args:
        df: Source Narwhals DataFrame with row index.
        boxhead_columns: Column info from the table boxhead.
        columns: Column selector.
        rows: Row selector.
        config: Colour scale configuration.

    Returns:
        A mapping from `CellPos` to Typst fill paint strings.

    Raises:
        ValueError: If a selected column is non-numeric.
    """
    selected_columns = _resolve_selected_columns(df, boxhead_columns, columns)
    selected_rows = resolve_rows(df, rows)
    if not selected_rows:
        return {}

    fills: dict[_locators.CellPos, str] = {}

    for col_name in selected_columns:
        is_bool = _check_column_numeric(df, col_name, selected_rows)
        col_values = df[col_name].to_list()

        # Determine domain for this column.
        col_domain = config.domain or infer_domain(col_values, selected_rows, is_bool=is_bool)

        # Compute fill for each selected row.
        for r in selected_rows:
            raw = normalize_scalar(col_values[r])
            pos = _locators.CellPos(column=col_name, row=r)
            fill = _compute_single_fill(raw, col_domain, config, is_bool=is_bool)
            if fill is not None:
                fills[pos] = fill

    return fills

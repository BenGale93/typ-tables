"""Internal logic for `TypTable.data_color()` colour scales."""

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
class NumericDomain:
    """A validated (low, high) domain for a numeric colour scale."""

    low: float
    high: float


@dataclass(frozen=True)
class CategoricalDomain:
    """An ordered list of category values for a categorical colour scale."""

    categories: list[object]


Domain = NumericDomain | CategoricalDomain


@dataclass(frozen=True)
class ColorScaleConfig:
    """Configuration for computing data_color fills."""

    palette: list[_color.Color]
    domain: Domain | None
    missing_fill: _color.Color | None
    autocolor_text: bool = True


@dataclass(frozen=True)
class CellFill:
    """A cell fill and its optional contrast text fill."""

    fill: str
    text_fill: str | None = None


def _validate_numeric_bound(value: object, name: str) -> float:
    """Validate a single numeric domain bound, returning it as a float."""
    if isinstance(value, bool):
        msg = f"domain {name} must not be a boolean: {value!r}"
        raise TypeError(msg)
    if not isinstance(value, (numbers.Real, Decimal)):
        msg = f"domain {name} must be a number, got {type(value).__name__}"
        raise TypeError(msg)
    result = float(value)
    if not math.isfinite(result):
        msg = f"domain {name} must be finite, got {value!r}"
        raise ValueError(msg)
    return result


def validate_numeric_domain(domain: tuple[object, ...]) -> NumericDomain:
    """Validate an explicit numeric domain parameter.

    Args:
        domain: The domain value to validate. Must be a (low, high) pair of
            finite, non-boolean numeric values with low <= high.

    Returns:
        A validated `NumericDomain`.

    Raises:
        ValueError: If the domain is malformed, non-finite, or has low > high.
        TypeError: If a domain bound has an invalid type.
    """
    if len(domain) != _DOMAIN_LENGTH:
        msg = f"domain must be a (low, high) pair, got {domain!r}"
        raise ValueError(msg)
    low = _validate_numeric_bound(domain[0], "low")
    high = _validate_numeric_bound(domain[1], "high")
    if low > high:
        msg = f"domain low ({low}) must not exceed high ({high})"
        raise ValueError(msg)
    return NumericDomain(low=low, high=high)


def validate_categorical_domain(domain: list[object]) -> CategoricalDomain:
    """Validate an explicit categorical domain parameter.

    Args:
        domain: The domain value to validate. Must be a list of category values.

    Returns:
        A validated `CategoricalDomain`.

    Raises:
        ValueError: If the domain is not a list or is empty.
        TypeError: If a domain value has an invalid type.
    """
    if not domain:
        msg = "categorical domain must not be empty"
        raise ValueError(msg)
    # Validate that all values are hashable and comparable
    seen: set[object] = set()
    for v in domain:
        if is_missing_value(v):
            msg = f"categorical domain cannot contain missing values: {v!r}"
            raise ValueError(msg)
        try:
            if v in seen:
                msg = f"categorical domain contains duplicate value: {v!r}"
                raise ValueError(msg)
            seen.add(v)
        except TypeError:
            msg = f"categorical domain value is not hashable: {v!r}"
            raise TypeError(msg) from None
    return CategoricalDomain(categories=list(domain))


def validate_domain(domain: object) -> Domain:
    """Validate an explicit domain parameter.

    Dispatches to numeric or categorical validation based on the domain type.

    Args:
        domain: The domain value to validate.

    Returns:
        A validated `Domain`.

    Raises:
        ValueError: If the domain is malformed.
        TypeError: If a domain bound has an invalid type.
    """
    if isinstance(domain, tuple):
        return validate_numeric_domain(domain)
    if isinstance(domain, list):
        return validate_categorical_domain(domain)
    msg = f"domain must be a (low, high) tuple or a list of categories, got {type(domain).__name__}"
    raise TypeError(msg)


def parse_missing_fill(missing_fill: str | None) -> _color.Color | None:
    """Validate and parse a missing_fill colour.

    Args:
        missing_fill: A colour string or None.

    Returns:
        A parsed `Color`, or None if missing_fill was None.

    Raises:
        ValueError: If the colour string is invalid.
    """
    if missing_fill is None:
        return None
    try:
        return _color.Color.from_string(missing_fill)
    except ValueError as e:
        msg = f"Invalid missing_fill colour: {missing_fill!r}"
        raise ValueError(msg) from e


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


def is_categorical_column(dtype: nw.dtypes.DType) -> bool:
    """Check whether a Narwhals dtype is categorical for data_color purposes.

    Strings, Categorical, Enum, Date, Time, and Datetime are categorical.
    """
    if dtype == nw.String:
        return True
    if isinstance(dtype, (nw.dtypes.Categorical, nw.dtypes.Enum)):
        return True
    return isinstance(dtype, (nw.dtypes.Date, nw.dtypes.Time, nw.dtypes.Datetime))


def get_enum_categories(dtype: nw.dtypes.DType) -> list[object] | None:
    """Get declared categories from an Enum dtype, or None if not an Enum."""
    if isinstance(dtype, nw.dtypes.Enum):
        return list(dtype.categories)
    return None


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


def infer_numeric_domain(
    values: list[t.Any], selected_rows: list[int], *, is_bool: bool
) -> NumericDomain | None:
    """Infer a numeric domain from selected row values using finite values only.

    Args:
        values: All source values for a column.
        selected_rows: Row positions to consider for inference.
        is_bool: Whether the column is boolean (keyword-only).

    Returns:
        A `NumericDomain` from min to max of finite values, or None if no finite
        values exist (all-missing column).
    """
    finite_vals = _collect_finite_values(values, selected_rows, is_bool=is_bool)
    if not finite_vals:
        return None
    return NumericDomain(low=min(finite_vals), high=max(finite_vals))


def infer_categorical_domain(
    values: list[t.Any],
    selected_rows: list[int],
    dtype: nw.dtypes.DType,
) -> CategoricalDomain | None:
    """Infer a categorical domain from selected row values.

    For Enum dtypes, uses declared categories in declared order (including unused levels).
    For Date/Time/Datetime, sorts categories by value.
    For String and unordered Categorical, uses first-appearance order.

    Args:
        values: All source values for a column.
        selected_rows: Row positions to consider for inference.
        dtype: The Narwhals dtype of the column.

    Returns:
        A `CategoricalDomain`, or None if no non-missing values exist.
    """
    # For Enum, use declared categories
    enum_cats = get_enum_categories(dtype)
    if enum_cats is not None:
        return CategoricalDomain(categories=enum_cats)

    # Collect non-missing values in first-appearance order (table row order,
    # regardless of selector ordering)
    seen: list[t.Any] = []
    seen_set: set[t.Any] = set()
    for r in sorted(selected_rows):
        raw = normalize_scalar(values[r])
        if is_missing_value(raw):
            continue
        if raw not in seen_set:
            seen.append(raw)
            seen_set.add(raw)

    if not seen:
        return None

    # For Date/Time/Datetime, sort by value
    if isinstance(dtype, (nw.dtypes.Date, nw.dtypes.Time, nw.dtypes.Datetime)):
        seen.sort()

    return CategoricalDomain(categories=seen)


def _value_to_float(raw: t.Any, *, is_bool: bool) -> float | None:
    """Convert a scalar value to a float for colour mapping.

    Returns None for missing values. Non-finite values (inf, -inf) are
    returned as-is for clamping in `_compute_numeric_fill`.
    """
    if is_missing_value(raw):
        return None
    if is_bool or isinstance(raw, bool):
        return 1.0 if raw else 0.0
    return float(raw)  # type: ignore[arg-type]


def _make_cell_fill(color: _color.Color, config: ColorScaleConfig) -> CellFill:
    """Build a cell fill result, optionally adding a contrast text fill."""
    text_fill = _color.readable_text_color(color).to_typst() if config.autocolor_text else None
    return CellFill(fill=color.to_typst(), text_fill=text_fill)


def _missing_cell_fill(config: ColorScaleConfig) -> CellFill | None:
    """Return the missing-value cell fill, or None when no fill is configured."""
    if config.missing_fill is None:
        return None
    return _make_cell_fill(config.missing_fill, config)


def _compute_numeric_fill(
    raw: t.Any,
    col_domain: NumericDomain | None,
    config: ColorScaleConfig,
    *,
    is_bool: bool,
) -> CellFill | None:
    """Compute the Typst fill for a single numeric cell value."""
    num_val = _value_to_float(raw, is_bool=is_bool)
    if num_val is None or math.isnan(num_val):
        return _missing_cell_fill(config)

    if col_domain is None:
        # No domain (all values were non-finite or missing).
        return _missing_cell_fill(config)

    if math.isinf(num_val):
        num_val = col_domain.high if num_val > 0 else col_domain.low
    elif isinstance(config.domain, NumericDomain) and not (
        col_domain.low <= num_val <= col_domain.high
    ):
        # Finite value outside explicit domain: treat as missing.
        return _missing_cell_fill(config)

    color = _color.color_for_value(num_val, (col_domain.low, col_domain.high), config.palette)
    return _make_cell_fill(color, config)


def _compute_categorical_fill(
    raw: t.Any,
    col_domain: CategoricalDomain | None,
    config: ColorScaleConfig,
) -> CellFill | None:
    """Compute the Typst fill for a single categorical cell value."""
    if is_missing_value(raw) or col_domain is None:
        return _missing_cell_fill(config)

    categories = col_domain.categories
    n_categories = len(categories)
    n_stops = len(config.palette)

    # Check if the value is in the domain
    try:
        idx = categories.index(raw)
    except ValueError:
        # Value not in domain (out-of-domain): treat as missing
        return _missing_cell_fill(config)

    if n_categories <= n_stops:
        # Truncate palette to category count, assign first N stops directly
        truncated_palette = config.palette[:n_categories]
        color = truncated_palette[idx]
    else:
        # More categories than stops: interpolate through the whole palette
        # Map category index to [0, 1] position
        t = 0.0 if n_categories == 1 else idx / (n_categories - 1)
        color = _color.color_for_value(t, (0.0, 1.0), config.palette)

    return _make_cell_fill(color, config)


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


def _check_column_supported(
    df: Data[IntoDataFrame],
    col_name: str,
    selected_rows: list[int],
) -> str:
    """Check if a column is supported, returning 'numeric', 'categorical', or raises.

    Raises ValueError for unsupported column types with non-missing values.
    """
    dtype = df.schema[col_name]

    if is_numeric_column(dtype):
        return "boolean" if dtype == nw.Boolean else "numeric"

    if is_categorical_column(dtype):
        return "categorical"

    # Check if all selected values are missing — an all-missing column is
    # allowed (no inferred domain, only missing_fill).
    col_values = df[col_name].to_list()
    all_missing = all(is_missing_value(normalize_scalar(col_values[r])) for r in selected_rows)
    if not all_missing:
        msg = (
            f"Column {col_name!r} has unsupported dtype {dtype}. "
            "data_color() requires numeric, string, categorical, date, time, or datetime columns."
        )
        raise ValueError(msg)
    # All-missing column with unsupported dtype: treat as categorical (no domain)
    return "categorical"


def _compute_numeric_column_fills(
    df: Data[IntoDataFrame],
    col_name: str,
    selected_rows: list[int],
    config: ColorScaleConfig,
    *,
    is_bool: bool,
) -> dict[_locators.CellPos, CellFill]:
    """Compute fills for a numeric or boolean column."""
    col_values = df[col_name].to_list()

    if isinstance(config.domain, NumericDomain):
        col_domain = config.domain
    elif isinstance(config.domain, CategoricalDomain):
        msg = (
            f"Column {col_name!r} is numeric but a categorical domain "
            "(list) was provided. Use a (low, high) tuple for numeric columns."
        )
        raise TypeError(msg)
    else:
        col_domain = infer_numeric_domain(col_values, selected_rows, is_bool=is_bool)

    fills: dict[_locators.CellPos, CellFill] = {}
    for r in selected_rows:
        raw = normalize_scalar(col_values[r])
        pos = _locators.CellPos(column=col_name, row=r)
        fill = _compute_numeric_fill(raw, col_domain, config, is_bool=is_bool)
        if fill is not None:
            fills[pos] = fill
    return fills


def _compute_categorical_column_fills(
    df: Data[IntoDataFrame],
    col_name: str,
    selected_rows: list[int],
    config: ColorScaleConfig,
) -> dict[_locators.CellPos, CellFill]:
    """Compute fills for a categorical column."""
    col_values = df[col_name].to_list()
    dtype = df.schema[col_name]

    if isinstance(config.domain, CategoricalDomain):
        col_domain = config.domain
    elif isinstance(config.domain, NumericDomain):
        msg = (
            f"Column {col_name!r} is categorical but a numeric domain "
            "(tuple) was provided. Use a list of category values for categorical columns."
        )
        raise TypeError(msg)
    else:
        col_domain = infer_categorical_domain(col_values, selected_rows, dtype)

    fills: dict[_locators.CellPos, CellFill] = {}
    for r in selected_rows:
        raw = normalize_scalar(col_values[r])
        pos = _locators.CellPos(column=col_name, row=r)
        fill = _compute_categorical_fill(raw, col_domain, config)
        if fill is not None:
            fills[pos] = fill
    return fills


def compute_fills(
    df: Data[IntoDataFrame],
    boxhead_columns: list[t.Any],
    columns: t.Any,
    rows: t.Any,
    config: ColorScaleConfig,
) -> dict[_locators.CellPos, CellFill]:
    """Compute fills for all selected cells.

    Args:
        df: Source Narwhals DataFrame with row index.
        boxhead_columns: Column info from the table boxhead.
        columns: Column selector.
        rows: Row selector.
        config: Colour scale configuration.

    Returns:
        A mapping from `CellPos` to `CellFill` values.

    Raises:
        ValueError: If a selected column has an unsupported dtype.
    """
    selected_columns = _resolve_selected_columns(df, boxhead_columns, columns)
    selected_rows = resolve_rows(df, rows)
    if not selected_rows:
        return {}

    fills: dict[_locators.CellPos, CellFill] = {}

    for col_name in selected_columns:
        column_kind = _check_column_supported(df, col_name, selected_rows)

        if column_kind in ("numeric", "boolean"):
            column_fills = _compute_numeric_column_fills(
                df, col_name, selected_rows, config, is_bool=column_kind == "boolean"
            )
        else:
            column_fills = _compute_categorical_column_fills(df, col_name, selected_rows, config)

        fills.update(column_fills)

    return fills

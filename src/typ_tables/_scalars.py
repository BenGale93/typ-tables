"""Generic scalar helpers that do not depend on a specific DataFrame backend."""

import numbers
import typing as t


def normalize_scalar(value: object) -> object:
    """Convert backend scalar wrappers to native Python scalars when possible.

    NumPy scalar types (for example `numpy.bool_`, `numpy.int64`, and
    `numpy.float32`) are converted through their `.item()` method so callers
    receive normal Python `bool`, `int`, and `float` values. Other scalar types
    are returned unchanged.

    Args:
        value: Scalar value to normalise.

    Returns:
        A native Python scalar when available, otherwise the original value.
    """
    item = getattr(value, "item", None)
    if type(value).__module__ == "numpy" and callable(item):
        return t.cast("t.Callable[[], object]", item)()
    return value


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

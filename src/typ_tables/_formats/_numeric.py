"""Numeric formatting helper functions."""

import math
import numbers
import re
import typing as t
from dataclasses import dataclass, replace
from decimal import ROUND_HALF_EVEN, Context, Decimal, localcontext

NumericValue = float | int | Decimal

_DECIMAL_BASE = 1000


def str_detect(string: str, pattern: str) -> bool:
    return bool(re.match(pattern, string))


def round_rhu(x: float, digits: int = 0) -> float:
    """Round a number using Round-Half-Up (away from zero) semantics.

    The absolute value is rounded and the original sign is restored, matching
    Great Tables' `_round_rhu` helper. This makes halves round away from zero,
    for example `2.5` becomes `3` and `-2.5` becomes `-3`.
    """
    z = abs(float(x)) * 10**digits
    z += 0.5 + math.sqrt(2.220446049250313e-16)
    z = math.trunc(z)
    z /= 10**digits
    return -z if x < 0 and z != 0 else z


def remove_minus(string: str) -> str:
    return string.replace("-", "")


@dataclass
class NumericSubConfig:
    decimals: int
    n_sigfig: int | None
    drop_trailing_zeros: bool
    drop_trailing_dec_mark: bool
    use_seps: bool
    min_sep_threshold: int
    sep_mark: str
    dec_mark: str
    force_sign: bool
    group_sizes: tuple[int, ...] = (3,)


def format_number_compactly(value: NumericValue, config: NumericSubConfig) -> str:
    if value == 0:
        return "0"

    if config.n_sigfig is not None:
        validate_n_sigfig(n_sigfig=config.n_sigfig)

    suffixes = ["", "K", "M", "B", "T", "Q"]

    # Determine the power index for the value and put it in the range of 0 to 5 which
    # corresponds to the list of suffixes `["", "K", "M", "B", "T", "Q"]`
    num_power_idx = _decimal_exponent(value) // 3
    num_power_idx = max(0, min(len(suffixes) - 1, num_power_idx))

    # The `units_str` is obtained by indexing a list of suffixes with the `num_power_idx`
    units_str = suffixes[num_power_idx]

    # Scale `x` value by shifting the decimal point exactly, so that the value is
    # rounded only once, from the stored value
    scaled_value = _shift_decimal_point(value, -3 * num_power_idx)

    # Rounding can carry the scaled value up to `1000` (for example, `999,999` with
    # one decimal becomes `1,000.0K`); move to the next suffix and use exactly `1`
    # instead, preserving the sign. The highest suffix has nowhere to carry to.
    if num_power_idx < len(suffixes) - 1 and rounds_up_to(
        scaled_value, threshold=1000, config=config
    ):
        num_power_idx += 1
        units_str = suffixes[num_power_idx]
        scaled_value = math.copysign(1.0, value)

    # Format the value to decimal notation; this is done before the `byte_units` text
    # is affixed to the value
    value_formatted = value_to_decimal_notation(value=scaled_value, config=config)

    # Create a `suffix_pattern` object for affixing the `units_str`, which is the
    # string that represents the 'K', 'M', 'B', 'T', or 'Q' suffix
    suffix_pattern = f"{{x}}{units_str}"

    return suffix_pattern.replace("{x}", value_formatted)


def value_to_decimal_notation(value: NumericValue, config: NumericSubConfig) -> str:
    """Decimal notation.

    Returns a string value with the correct precision or fixed number of decimal places (with
    optional formatting of the decimal part).
    """
    is_positive = value > 0

    if config.n_sigfig:
        # If there is a value provided to `n_sigfig` then number formatting proceeds through the
        # significant digits pathway, which ignores `decimals` and any removal of trailing zero
        # values in the decimal portion of the value
        result = format_number_n_sigfig(
            value=value,
            n_sigfig=config.n_sigfig,
            use_seps=config.use_seps,
            min_sep_threshold=config.min_sep_threshold,
            sep_mark=config.sep_mark,
            dec_mark=config.dec_mark,
            group_sizes=config.group_sizes,
        )

    else:
        # If there is nothing provided to `n_sigfig` then the conventional decimal number formatting
        # pathway is taken; this formats to a specific number of decimal places and removal of
        # trailing zero values can be undertaken
        result = format_number_fixed_decimals(
            value=value,
            decimals=config.decimals,
            drop_trailing_zeros=config.drop_trailing_zeros,
            use_seps=config.use_seps,
            min_sep_threshold=config.min_sep_threshold,
            sep_mark=config.sep_mark,
            dec_mark=config.dec_mark,
            group_sizes=config.group_sizes,
        )

    if config.drop_trailing_dec_mark:
        result = result.rstrip(config.dec_mark)

    if config.drop_trailing_dec_mark is False and config.dec_mark not in result:
        result = result + config.dec_mark

    if rounds_to_zero(result):
        result = result.lstrip("-")
        is_positive = False

    if is_positive and config.force_sign:
        result = "+" + result

    return result


def format_number_n_sigfig(  # noqa: PLR0913
    value: NumericValue,
    *,
    n_sigfig: int,
    use_seps: bool = True,
    min_sep_threshold: int = 1,
    sep_mark: str = ",",
    dec_mark: str = ".",
    group_sizes: tuple[int, ...] = (3,),
) -> str:
    sig_digits, power, is_negative = get_number_profile(value, n_sigfig)

    formatted_value = ("-" if is_negative else "") + insert_decimal_mark(
        digits=sig_digits, power=power, dec_mark="."
    )

    # Get integer and decimal parts
    # Split number at `.` and obtain the integer and decimal parts
    number_parts = formatted_value.split(".")
    integer_part = number_parts[0].lstrip("-")
    decimal_part = number_parts[1] if len(number_parts) > 1 else ""

    # Initialize formatted representations of integer and decimal parts
    formatted_decimal = dec_mark + decimal_part if decimal_part else ""

    # Insert grouping separators within the integer part
    formatted_integer = insert_group_seps(
        integer_part,
        sep_mark,
        use_seps=use_seps,
        min_sep_threshold=min_sep_threshold,
        group_sizes=group_sizes,
    )

    # Add back the negative sign if the number is negative
    if is_negative:
        formatted_integer = "-" + formatted_integer

    # Combine the integer and decimal parts
    return formatted_integer + formatted_decimal


def format_number_fixed_decimals(  # noqa: PLR0913
    value: NumericValue,
    *,
    decimals: int,
    drop_trailing_zeros: bool = False,
    use_seps: bool = True,
    min_sep_threshold: int = 1,
    sep_mark: str = ",",
    dec_mark: str = ".",
    group_sizes: tuple[int, ...] = (3,),
) -> str:
    is_negative = value < 0

    fmt_spec = f".{decimals}f"

    # Get the formatted `x` value. Formatting an integer with `f` converts it to a
    # float, which loses digits above 2**53, so integers go through `Decimal` instead.
    # A `Decimal` is rounded with the rounding mode of the active `decimal` context,
    # so round half to even here, as float formatting does.
    if isinstance(value, numbers.Integral):
        value_str = format(Decimal(int(value)), fmt_spec)
    elif isinstance(value, Decimal):
        with localcontext(Context(rounding=ROUND_HALF_EVEN)):
            value_str = format(value, fmt_spec)
    else:
        value_str = format(value, fmt_spec)

    # Split number at `.` and obtain the integer and decimal parts
    number_parts = value_str.split(".")
    integer_part = number_parts[0].lstrip("-")
    decimal_part = number_parts[1] if len(number_parts) > 1 else ""

    # Initialize formatted representations of integer and decimal parts
    formatted_decimal = dec_mark + decimal_part if decimal_part else ""

    # Insert grouping separators within the integer part
    formatted_integer = insert_group_seps(
        integer_part,
        sep_mark,
        use_seps=use_seps,
        min_sep_threshold=min_sep_threshold,
        group_sizes=group_sizes,
    )

    # Add back the negative sign if the number is negative
    if is_negative:
        formatted_integer = "-" + formatted_integer

    # Combine the integer and decimal parts
    result = formatted_integer + formatted_decimal

    # Drop any trailing zeros from the fractional part only if the option is taken.
    # Guarding on a non-empty decimal part prevents the strip from eating zeros that
    # belong to the integer part when `decimals == 0` (e.g. `1000` -> `1,`). This
    # purposefully doesn't apply to numbers formatted to a specific number of
    # significant digits.
    if drop_trailing_zeros and decimal_part:
        result = result.rstrip("0")

    return result


def insert_group_seps(
    integer_part: str,
    sep_mark: str,
    *,
    use_seps: bool = True,
    min_sep_threshold: int = 1,
    group_sizes: tuple[int, ...] = (3,),
) -> str:
    """Insert grouping separators into an integer part.

    `use_seps=False` disables grouping regardless of the other options. Grouping
    starts once the integer part has at least `min_sep_threshold + 3` digits.
    `group_sizes` is read from the right, repeating its final size (for example
    `(3,)` for international grouping or `(3, 2)` for Indian grouping).
    """
    if not use_seps or not group_sizes or len(integer_part) < min_sep_threshold + 3:
        return integer_part

    groups: list[str] = []
    remaining = integer_part
    group_index = 0
    while remaining:
        size = group_sizes[min(group_index, len(group_sizes) - 1)]
        groups.append(remaining[-size:])
        remaining = remaining[:-size]
        group_index += 1

    return sep_mark.join(reversed(groups))


def rounds_to_zero(value: str) -> bool:
    """Whether a formatted number shows as zero (all of its digits are `0`), e.g. `-0.00`.

    Non-finite values (`inf`, `nan`) have no digits, so they aren't zero.
    """
    digits = [char for char in value if char.isdigit()]
    return bool(digits) and all(char == "0" for char in digits)


def rounds_up_to(value: NumericValue, threshold: float, config: NumericSubConfig) -> bool:
    """Check whether formatting a scaled value carries it up to `threshold`.

    Formatters pick a suffix or unit before formatting, so rounding can carry the
    scaled value past its current scale (for example, `999.9` formatted with two
    decimals becomes `1000.00`). Format a plain, absolute copy exactly as the final
    value is formatted and compare its magnitude, so the check cannot disagree with
    the formatted output.
    """
    check_config = replace(
        config,
        use_seps=False,
        sep_mark=",",
        dec_mark=".",
        force_sign=False,
    )
    formatted = value_to_decimal_notation(_exact_abs(value), check_config)
    return float(formatted) >= threshold


def get_number_profile(value: NumericValue, n_sigfig: int) -> tuple[str, int, bool]:
    """Get key components of a number for decimal number formatting.

    Returns a tuple containing: (1) a string value of significant digits, (2) an
    exponent to get the decimal mark to the proper location, and (3) a boolean
    value that's True if the value is less than zero (i.e., negative).
    """
    # Integers and `Decimal` values are kept exact (a float cannot hold all the
    # digits of an integer above 2**53), while floats keep their stored value.
    exact_value: float | Decimal = (
        _exact_decimal(value) if isinstance(value, (numbers.Integral, Decimal)) else float(value)
    )
    is_negative = exact_value < 0
    abs_value: float | Decimal = _exact_abs(exact_value)

    if abs_value == 0:
        sig_digits = "0" * n_sigfig
        power = -(1 - n_sigfig)
    else:
        # Scientific notation with `n_sigfig - 1` decimals rounds the stored value
        # itself, as `decimals=` formatting does; scaling the value by a power of ten
        # first rounds it twice and overflows for very small values. A rounding carry
        # (e.g., 9.9999 with three significant digits) is reflected in the exponent
        fmt_spec = f".{n_sigfig - 1}e"
        if isinstance(abs_value, Decimal):
            with localcontext(Context(rounding=ROUND_HALF_EVEN)):
                value_str = format(abs_value, fmt_spec)
        else:
            value_str = format(abs_value, fmt_spec)
        mantissa, exponent = value_str.split("e")
        sig_digits = mantissa.replace(".", "")
        power = n_sigfig - 1 - int(exponent)

    return sig_digits, -power, is_negative


def insert_decimal_mark(digits: str, power: int, dec_mark: str) -> str:
    """Places the decimal mark in the correct location within the digits.

    Should the decimal mark be outside the numeric range, zeros will be added.
    If `drop_trailing_zeros` is True, trailing decimal zeros will be removed.

    Examples:
      insert_decimal_mark("123",   2, False) => "12300"
      insert_decimal_mark("123",  -2, False) => "1.23"
      insert_decimal_mark("123",   3, False) => "0.123"
      insert_decimal_mark("123",   5, False) => "0.00123"
      insert_decimal_mark("120",   0, False) => "120."
      insert_decimal_mark("1200", -2, False) => "12.00"
      insert_decimal_mark("1200", -2, True ) => "12"
      insert_decimal_mark("1200", -1, False) => "120.0"
      insert_decimal_mark("1200", -1, True ) => "120"
    """
    if power > 0:
        out = digits + "0" * power

    elif power < 0:
        power = abs(power)
        n_sigfig = len(digits)

        if power < n_sigfig:
            out = digits[:-power] + dec_mark + digits[-power:]

        else:
            out = "0" + dec_mark + "0" * (power - n_sigfig) + digits

    else:
        out = digits + (dec_mark if digits[-1] == "0" and len(digits) > 1 else "")

    return out


def validate_n_sigfig(n_sigfig: int) -> None:  # pragma: no cover
    """Validates the input for the number of significant figures.

    Args:
        n_sigfig (int): The number of significant figures to validate.

    Raises:
        ValueError: If the length of `n_sigfig` is not 1, or if the value is `None` or less than 1.
        TypeError: If the input for `n_sigfig` is not an integer.

    Returns:
        None
    """
    if isinstance(n_sigfig, (list, tuple)):
        msg = "Any input for `n_sigfig` must be a scalar value."
        raise TypeError(msg)
    if not isinstance(n_sigfig, int):
        msg = "Any input for `n_sigfig` must be an integer."
        raise TypeError(msg)
    if n_sigfig < 1:
        msg = "The value for `n_sigfig` must be greater than or equal to `1`."
        raise ValueError(msg)


NaNorInf = t.Literal["nan", "inf"] | None


def is_nan_or_inf(value: float) -> NaNorInf:
    try:
        # NaN and Inf fails here.
        int(value)
    except ValueError:
        return "nan"
    except OverflowError:
        return "inf"


def _get_sci_parts(value: NumericValue, n_sigfig: int) -> tuple[bool, str, int, int]:
    """Returns the properties for constructing a number in scientific notation."""
    sig_digits, power, is_negative = get_number_profile(value, n_sigfig)

    dot_power = -(n_sigfig - 1)
    ten_power = power + n_sigfig - 1

    return is_negative, sig_digits, dot_power, ten_power


def value_to_scientific_notation(
    value: NumericValue,
    decimals: int = 2,
    n_sigfig: int | None = None,
    dec_mark: str = ".",
) -> str:
    """Scientific notation.

    Returns a string value with the correct precision and 10s exponent. An 'E' is placed between
    the decimal value and 10s exponent.
    """
    # Transform value of `decimals` to `n_sigfig`
    if n_sigfig:
        pass
    else:
        n_sigfig = decimals + 1

    is_negative, sig_digits, dot_power, ten_power = _get_sci_parts(value, n_sigfig)

    return (
        ("-" if is_negative else "")
        + insert_decimal_mark(digits=sig_digits, power=dot_power, dec_mark=dec_mark)
        + "E"
        + str(ten_power)
    )


def has_sci_order_zero(value: NumericValue) -> bool:
    return (value >= 1 and value < 10) or (value <= -1 and value > -10) or value == 0  # noqa: PLR2004


def value_to_engineering_notation(
    value: NumericValue,
    decimals: int = 2,
    n_sigfig: int | None = None,
    dec_mark: str = ".",
) -> str:
    """Engineering notation.

    Returns a string value with the correct precision and 10s exponent. An 'E' is placed between
    the decimal value and 10s exponent. The exponent is always a multiple of 3.
    """
    sub_config = NumericSubConfig(
        decimals=decimals,
        n_sigfig=n_sigfig,
        drop_trailing_zeros=False,
        drop_trailing_dec_mark=True,
        use_seps=False,
        min_sep_threshold=1,
        sep_mark=",",
        dec_mark=dec_mark,
        force_sign=False,
    )

    # For engineering notation the exponent is a multiple of 3 (zero, which has no
    # adjusted exponent, gets an exponent of 0)
    power_3 = 0 if value == 0 else _decimal_exponent(value) // 3 * 3

    # Shift the decimal point exactly so the mantissa is rounded once, from the stored
    # value, as in scientific notation
    mantissa = _shift_decimal_point(value, -power_3)

    # Rounding can carry the mantissa up to 1000 (e.g., 999,999.5 with two decimals
    # would give `1000.00E3`); use the next power of 1000 instead (`1.00E6`)
    if rounds_up_to(mantissa, threshold=1000, config=sub_config):
        power_3 += 3
        mantissa = math.copysign(1.0, value)

    m_part = value_to_decimal_notation(value=mantissa, config=sub_config)

    return f"{m_part}E{power_3}"


def scale_value(value: float, scale_by: float) -> NumericValue:
    """Multiply `value` by `scale_by`, keeping integer digits exact.

    Integers stay Python integers for integer scale factors. A finite float factor
    is applied as the decimal of its shortest repr with enough precision to keep
    every digit of the product, instead of converting the integer to a float.
    """
    if isinstance(value, numbers.Integral):
        value = int(value)
    if isinstance(scale_by, numbers.Integral):
        scale_by = int(scale_by)
    if isinstance(value, int) and isinstance(scale_by, float) and math.isfinite(scale_by):
        factor = Decimal(repr(scale_by))
        precision = len(str(abs(value))) + len(factor.as_tuple().digits) + 2
        with localcontext(Context(prec=precision, rounding=ROUND_HALF_EVEN)):
            return Decimal(value) * factor
    return value * scale_by


def _exact_decimal(value: NumericValue) -> Decimal:
    """Get a number's exact value as a `Decimal` (a float's stored value, an integer's digits)."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, numbers.Integral):
        return Decimal(int(value))
    return Decimal(float(value))


def _exact_abs(value: NumericValue) -> NumericValue:
    """Get a number's absolute value (`abs()` rounds a `Decimal` to context precision)."""
    return value.copy_abs() if isinstance(value, Decimal) else abs(value)


def _decimal_exponent(value: NumericValue) -> int:
    """Get the exponent of a finite, nonzero number's leading digit."""
    return _exact_decimal(value).adjusted()


def _shift_decimal_point(value: NumericValue, places: int) -> NumericValue:
    """Multiply a finite number by `10**places` exactly, giving a `Decimal`.

    Changing the exponent of the exact decimal representation avoids the second
    rounding that dividing or multiplying as a float would introduce, and avoids
    overflow or underflow of `10.0**places` for very small values.
    """
    if places == 0:
        return value
    sign, digits, exponent = _exact_decimal(value).as_tuple()
    return Decimal((sign, digits, int(exponent) + places))


def divide_by_power(value: int, base: int, power: int) -> NumericValue:
    """Divide an integer by `base**power` exactly, giving a `Decimal`.

    Dividing by a power of the base as a float rounds the result, so formatting it
    rounds the value a second time. Dividing by `1000**power` shifts the decimal
    point by `3 * power` places, and dividing by `1024**power` (`2**n`, with
    `n = 10 * power`) is the same as multiplying by `5**n` and shifting by `n`
    places.
    """
    if base == _DECIMAL_BASE:
        return _shift_decimal_point(value, -3 * power)
    n = 10 * power
    return _shift_decimal_point(value * 5**n, -n)

"""Module containing cell formatting.

Numeric formatting code is taken from Great-Tables and adapted slightly.
"""

import math
import numbers
import re
import typing as t
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime, time

import narwhals as nw
from narwhals.typing import IntoDataFrame, IntoDataFrameT

from typ_tables import _locale, _location, ttypes
from typ_tables._constants import ROW_INDEX
from typ_tables._escape import Typst, escape_typst_string, escape_value, formatted
from typ_tables._formats import _datetime, _numeric
from typ_tables._formats._fractions_data import _lookup_fraction
from typ_tables._formats._numeric import NumericSubConfig
from typ_tables._scalars import is_null_value, normalize_scalar


class FormatFn(t.Protocol):
    """Protocol defining a formatting function."""

    def fmt(
        self,
        data: ttypes.Data[IntoDataFrameT],
        cols: list[str],
        rows: list[int],
        locale: _locale.Locale | None = None,
    ) -> ttypes.Data[IntoDataFrameT]:
        """Formats the data in the given columns and rows."""


@dataclass
class Formatter:
    """A Formatter container."""

    func: FormatFn
    cols: list[str]
    rows: list[int]

    def fmt(
        self, data: ttypes.Data[IntoDataFrameT], locale: _locale.Locale | None = None
    ) -> ttypes.Data[IntoDataFrameT]:
        """Formats the given data."""
        return self.func.fmt(data, self.cols, self.rows, locale)


def fmt(
    data: ttypes.Data[IntoDataFrame],
    func: FormatFn,
    columns: _location.ColumnSelector | None = None,
    rows: _location.RowSelector | None = None,
) -> Formatter:
    """Create a formatter container."""
    cols = _location.resolve_columns(data, columns)
    rows = _location.resolve_rows(data, rows)

    return Formatter(func, cols, rows)


def _create_when(col: str, rows: list[int], then: nw.Expr, when: nw.Expr | None = None) -> nw.Expr:
    whens = [nw.col(ROW_INDEX).is_in(rows)]
    if when is not None:
        whens.append(when)
    return nw.when(*whens).then(then).otherwise(nw.col(col).cast(nw.String)).alias(col)


@dataclass
class SubMissing:
    """Substitutes missing values in a table."""

    missing_text: str = ""

    def fmt(
        self,
        data: ttypes.Data[IntoDataFrameT],
        cols: list[str],
        rows: list[int],
        locale: _locale.Locale | None = None,
    ) -> ttypes.Data[IntoDataFrameT]:
        """Formatting missing values in the given columns and rows."""
        _ = locale
        whens = []
        for col in cols:
            if data.select(nw.col(col)).schema[col].is_numeric():
                cond = nw.col(col).is_null() | nw.col(col).is_nan()
            else:
                cond = nw.col(col).is_null() | nw.col(col).is_in(["nan", formatted("nan")])

            when = _create_when(col, rows, nw.lit(self.missing_text), cond)
            whens.append(when)
        return data.with_columns(whens)


@dataclass
class FString:
    """Formats columns using the Polars fstring format."""

    f_string: str

    def fmt(
        self,
        data: ttypes.Data[IntoDataFrameT],
        cols: list[str],
        rows: list[int],
        locale: _locale.Locale | None = None,
    ) -> ttypes.Data[IntoDataFrameT]:
        """Formats values in the given columns and rows."""
        _ = locale
        whens = [_create_when(col, rows, nw.format(self.f_string, nw.col(col))) for col in cols]
        return data.with_columns(whens)


def _format_by_cell(
    data: ttypes.Data[IntoDataFrameT],
    cols: list[str],
    rows: list[int],
    fmt_value: t.Callable[[object], str | None],
) -> ttypes.Data[IntoDataFrameT]:
    unique_rows = set(rows)
    schema = data.schema
    new_cols = []
    for col in cols:
        include_numeric_nan = not schema[col].is_numeric()
        values: list[str | None] = []
        for i, raw_value in enumerate(data[col]):
            value = normalize_scalar(raw_value)
            is_null = is_null_value(value, include_numeric_nan=include_numeric_nan)
            if i in unique_rows:
                values.append(fmt_value(None if is_null else value))
            else:
                values.append(None if is_null else str(value))
        new_col = nw.new_series(
            name=col,
            values=values,
            backend=data.implementation,
        )
        new_cols.append(new_col)
    return data.with_columns(*new_cols)


def _coerce_value_to_numeric(value: object) -> float | int | str | None:
    value = normalize_scalar(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return value
    elif value is None:
        return value
    elif isinstance(value, numbers.Integral):
        return str(value) if isinstance(value, bool) else int(value)
    elif isinstance(value, numbers.Real):
        return float(value)
    else:  # pragma: no cover
        return str(value)


def _effective_locale(
    per_call_locale: str | None, table_locale: _locale.Locale | None
) -> _locale.Locale | None:
    if per_call_locale is not None:
        return _locale.resolve_locale(per_call_locale)
    return table_locale


def validate_fraction_accuracy(accuracy: str | int) -> str | int:
    """Validate the accuracy argument for fraction formatting."""
    if isinstance(accuracy, str):
        if accuracy not in ("low", "med", "high"):
            msg = f"accuracy must be 'low', 'med', 'high', or a positive integer, got {accuracy!r}"
            raise ValueError(msg)
        return accuracy
    if isinstance(accuracy, bool) or not isinstance(accuracy, int) or accuracy < 1:
        msg = f"accuracy must be a positive integer when numeric, got {accuracy}"
        raise ValueError(msg)
    return accuracy


def validate_fraction_layout(layout: str) -> str:
    """Validate the layout argument for fraction formatting."""
    if layout not in ("inline", "diagonal"):
        msg = f"layout must be 'inline' or 'diagonal', got {layout!r}"
        raise ValueError(msg)
    return layout


@dataclass(frozen=True)
class NumericOptions:
    sep_mark: str
    dec_mark: str
    min_sep_threshold: int
    group_sizes: tuple[int, ...]


@dataclass(frozen=True)
class IntegerOptions:
    sep_mark: str
    min_sep_threshold: int
    group_sizes: tuple[int, ...]


@dataclass(frozen=True)
class PercentageOptions:
    sep_mark: str
    dec_mark: str
    min_sep_threshold: int
    group_sizes: tuple[int, ...]
    placement: ttypes.Placement
    incl_space: bool
    percent_sign: str


@dataclass(frozen=True)
class ScientificOptions:
    sep_mark: str
    dec_mark: str
    superscript_exponent: str


@dataclass(frozen=True)
class CurrencyOptions:
    sep_mark: str
    dec_mark: str
    min_sep_threshold: int
    group_sizes: tuple[int, ...]
    placement: ttypes.Placement
    incl_space: bool
    accounting: bool


@dataclass(frozen=True)
class FractionOptions:
    sep_mark: str
    min_sep_threshold: int
    group_sizes: tuple[int, ...]


@dataclass(frozen=True)
class BytesOptions:
    sep_mark: str
    dec_mark: str
    min_sep_threshold: int
    group_sizes: tuple[int, ...]
    incl_space: bool


def _apply_pattern(value: str, pattern: str) -> str:
    value = formatted(value)
    if pattern != "{x}":
        value = pattern.replace("{x}", value)
    return value


def _apply_accounting(value: str, is_negative: bool) -> str:  # noqa: FBT001
    if _numeric.rounds_to_zero(value):
        return _numeric.remove_minus(value).lstrip("+")
    if is_negative:
        return f"({_numeric.remove_minus(value)})"
    return value


def _create_affix_pattern(  # noqa: PLR0913
    value_formatted: str,
    affix: str,
    placement: ttypes.Placement,
    *,
    incl_space: bool,
    is_negative: bool,
    is_positive: bool,
    force_sign: bool,
) -> str:
    space_character = " " if incl_space else ""
    affix_pattern = (
        f"{{x}}{space_character}{affix}"
        if placement == "right"
        else f"{affix}{space_character}{{x}}"
    )

    if _numeric.rounds_to_zero(value_formatted):
        is_negative = False
        is_positive = False

    if is_negative and placement == "left":
        value_formatted = value_formatted.replace("-", "")
        value_formatted = affix_pattern.replace("{x}", value_formatted)
        value_formatted = "-" + value_formatted
    elif is_positive and force_sign and placement == "left":
        value_formatted = value_formatted.replace("+", "")
        value_formatted = affix_pattern.replace("{x}", value_formatted)
        value_formatted = "+" + value_formatted
    else:
        value_formatted = affix_pattern.replace("{x}", value_formatted)
    return value_formatted


def _format_numeric_cell(  # noqa: PLR0913
    value: object,
    config: NumericSubConfig,
    *,
    scale_by: float,
    compact: bool,
    accounting: bool,
    pattern: str,
) -> str | None:
    """Format one numeric cell using a resolved numeric config."""
    value = _coerce_value_to_numeric(value)
    if not isinstance(value, (float, int)):
        return value

    nan_or_inf = _numeric.is_nan_or_inf(value)

    value = _numeric.scale_value(value, scale_by)

    is_negative = value < 0

    if nan_or_inf:
        value_formatted = str(value)
    elif compact:
        value_formatted = _numeric.format_number_compactly(value=value, config=config)
    else:
        value_formatted = _numeric.value_to_decimal_notation(value=value, config=config)

    if accounting:
        value_formatted = _apply_accounting(value_formatted, is_negative)

    return _apply_pattern(value_formatted, pattern)


OptionsT = t.TypeVar("OptionsT")


class CellFormatter(ABC, t.Generic[OptionsT]):
    def fmt(
        self,
        data: ttypes.Data[IntoDataFrameT],
        cols: list[str],
        rows: list[int],
        locale: _locale.Locale | None = None,
    ) -> ttypes.Data[IntoDataFrameT]:
        """Formatting values in the given columns and rows."""
        options = self.resolve_options(locale)
        return _format_by_cell(data, cols, rows, lambda value: self.fmt_value(value, options))

    @abstractmethod
    def resolve_options(self, locale: _locale.Locale | None) -> OptionsT:
        pass

    @abstractmethod
    def fmt_value(self, value: object, options: OptionsT) -> str | None:
        pass


@dataclass
class Numeric(CellFormatter[NumericOptions]):
    """Format numeric columns."""

    decimals: int
    n_sigfig: int | None
    drop_trailing_zeros: bool
    drop_trailing_dec_mark: bool
    use_seps: bool
    min_sep_threshold: int | None
    accounting: bool
    scale_by: float
    compact: bool
    sep_mark: str | None
    dec_mark: str | None
    force_sign: bool
    pattern: str
    locale: str | None = None

    def resolve_options(self, locale: _locale.Locale | None) -> NumericOptions:
        """Resolve locale-derived defaults before formatting."""
        effective = _effective_locale(self.locale, locale)
        return NumericOptions(
            sep_mark=_locale.resolve_sep_mark(self.sep_mark, effective),
            dec_mark=_locale.resolve_dec_mark(self.dec_mark, effective),
            min_sep_threshold=_locale.resolve_min_sep_threshold(self.min_sep_threshold, effective),
            group_sizes=_locale.resolve_group_sizes(effective),
        )

    def fmt_value(self, value: object, options: NumericOptions) -> str | None:
        """Formats an individual value."""
        sub_config = NumericSubConfig(
            decimals=self.decimals,
            n_sigfig=self.n_sigfig,
            drop_trailing_zeros=self.drop_trailing_zeros,
            drop_trailing_dec_mark=self.drop_trailing_dec_mark,
            use_seps=self.use_seps,
            min_sep_threshold=options.min_sep_threshold,
            sep_mark=options.sep_mark,
            dec_mark=options.dec_mark,
            force_sign=self.force_sign,
            group_sizes=options.group_sizes,
        )
        return _format_numeric_cell(
            value,
            sub_config,
            scale_by=self.scale_by,
            compact=self.compact,
            accounting=self.accounting,
            pattern=self.pattern,
        )


@dataclass
class Integer(CellFormatter[IntegerOptions]):
    """Format integer columns."""

    use_seps: bool
    min_sep_threshold: int | None
    accounting: bool
    scale_by: float
    compact: bool
    sep_mark: str | None
    force_sign: bool
    pattern: str
    locale: str | None = None

    def resolve_options(self, locale: _locale.Locale | None) -> IntegerOptions:
        """Resolve locale-derived defaults before formatting."""
        effective = _effective_locale(self.locale, locale)
        return IntegerOptions(
            sep_mark=_locale.resolve_sep_mark(self.sep_mark, effective),
            min_sep_threshold=_locale.resolve_min_sep_threshold(self.min_sep_threshold, effective),
            group_sizes=_locale.resolve_group_sizes(effective),
        )

    def fmt_value(self, value: object, options: IntegerOptions) -> str | None:
        """Formats an individual value."""
        sub_config = NumericSubConfig(
            decimals=0,
            n_sigfig=None,
            drop_trailing_zeros=False,
            drop_trailing_dec_mark=True,
            use_seps=self.use_seps,
            min_sep_threshold=options.min_sep_threshold,
            sep_mark=options.sep_mark,
            dec_mark="not used",
            force_sign=self.force_sign,
            group_sizes=options.group_sizes,
        )
        return _format_numeric_cell(
            value,
            sub_config,
            scale_by=self.scale_by,
            compact=self.compact,
            accounting=self.accounting,
            pattern=self.pattern,
        )


@dataclass
class Fraction(CellFormatter[FractionOptions]):
    """Format numeric columns as mixed fractions."""

    accuracy: str | int
    simplify: bool
    layout: str
    use_seps: bool
    min_sep_threshold: int | None
    pattern: str
    sep_mark: str | None
    locale: str | None = None

    def resolve_options(self, locale: _locale.Locale | None) -> FractionOptions:
        """Resolve locale-derived defaults before formatting."""
        effective = _effective_locale(self.locale, locale)
        return FractionOptions(
            sep_mark=_locale.resolve_sep_mark(self.sep_mark, effective),
            min_sep_threshold=_locale.resolve_min_sep_threshold(self.min_sep_threshold, effective),
            group_sizes=_locale.resolve_group_sizes(effective),
        )

    def fmt_value(self, value: object, options: FractionOptions) -> str | None:
        """Formats an individual value."""
        value = _coerce_value_to_numeric(value)
        if not isinstance(value, (float, int)):
            return value

        if _numeric.is_nan_or_inf(value) is not None:
            value_formatted = str(value)
        else:
            value_formatted = self._format_fraction(value, options)

        return _apply_pattern(value_formatted, self.pattern)

    def _format_fraction(self, value: float, options: FractionOptions) -> str:
        is_negative = value < 0
        x_abs = abs(value)

        big_x = int(x_abs)
        small_x = float(x_abs - big_x)

        fraction_str = self._fraction_string(small_x)

        if fraction_str == "1":
            big_x += 1
            fraction_str = ""
        elif fraction_str == "0":
            fraction_str = ""

        big_x_str = (
            _numeric.insert_group_seps(
                str(big_x),
                options.sep_mark,
                use_seps=self.use_seps,
                min_sep_threshold=options.min_sep_threshold,
                group_sizes=options.group_sizes,
            )
            if big_x != 0
            else ""
        )

        return _combine_fraction(
            big_x_str, fraction_str, is_negative=is_negative, layout=self.layout
        )

    def _fraction_string(self, small_x: float) -> str:
        if isinstance(self.accuracy, str):
            # Lookup tables are indexed by thousandths. Fixed denominators use
            # the original fractional part to avoid double rounding.
            small_x = _numeric.round_rhu(small_x * 1000, 0) / 1000
            return _lookup_fraction(small_x, self.accuracy)

        numerator = int(_numeric.round_rhu(small_x * self.accuracy, 0))
        if numerator == 0:
            return "0"
        if numerator == self.accuracy:
            return "1"
        if not self.simplify:
            return f"{numerator}/{self.accuracy}"

        common = math.gcd(numerator, self.accuracy)
        return f"{numerator // common}/{self.accuracy // common}"


def _combine_fraction(big_x_str: str, fraction_str: str, *, is_negative: bool, layout: str) -> str:
    if fraction_str and layout == "diagonal":
        numerator_str, denominator_str = fraction_str.split("/")
        fraction_str = f"#super[{numerator_str}]\u2044#sub[{denominator_str}]"

    parts = [part for part in (big_x_str, fraction_str) if part]
    value_formatted = " ".join(parts) if parts else "0"

    if is_negative and value_formatted != "0":
        value_formatted = "-" + value_formatted

    return value_formatted


@dataclass
class Percentage(CellFormatter[PercentageOptions]):
    """Format percentage columns."""

    decimals: int
    drop_trailing_zeros: bool
    drop_trailing_dec_mark: bool
    scale_values: bool
    use_seps: bool
    min_sep_threshold: int | None
    accounting: bool
    pattern: str
    sep_mark: str | None
    dec_mark: str | None
    force_sign: bool
    placement: ttypes.Placement | None
    incl_space: bool | None
    locale: str | None = None

    def resolve_options(self, locale: _locale.Locale | None) -> PercentageOptions:
        """Resolve locale-derived defaults before formatting."""
        effective = _effective_locale(self.locale, locale)
        return PercentageOptions(
            sep_mark=_locale.resolve_sep_mark(self.sep_mark, effective),
            dec_mark=_locale.resolve_dec_mark(self.dec_mark, effective),
            min_sep_threshold=_locale.resolve_min_sep_threshold(self.min_sep_threshold, effective),
            group_sizes=_locale.resolve_group_sizes(effective),
            placement=_locale.resolve_placement(
                self.placement,
                effective.percent_placement if effective is not None else None,
                default="right",
            ),
            incl_space=_locale.resolve_bool(
                explicit=self.incl_space,
                locale_value=effective.percent_space if effective is not None else None,
                default=False,
            ),
            percent_sign=effective.percent_sign if effective is not None else "%",
        )

    def fmt_value(self, value: object, options: PercentageOptions) -> str | None:
        """Formats an individual value."""
        scale_by = 100 if self.scale_values else 1
        value = _coerce_value_to_numeric(value)
        if not isinstance(value, (float, int)):
            return value

        sub_config = NumericSubConfig(
            decimals=self.decimals,
            n_sigfig=None,
            drop_trailing_zeros=self.drop_trailing_zeros,
            drop_trailing_dec_mark=self.drop_trailing_dec_mark,
            use_seps=self.use_seps,
            min_sep_threshold=options.min_sep_threshold,
            sep_mark=options.sep_mark,
            dec_mark=options.dec_mark,
            force_sign=self.force_sign,
            group_sizes=options.group_sizes,
        )

        is_negative = value < 0
        if _numeric.is_nan_or_inf(value):
            value_formatted = str(value)
        else:
            value = _numeric.scale_value(value, scale_by)
            value_formatted = _numeric.value_to_decimal_notation(value=value, config=sub_config)

            is_positive = value > 0

            value_formatted = _create_affix_pattern(
                value_formatted,
                options.percent_sign,
                placement=options.placement,
                incl_space=options.incl_space,
                is_negative=is_negative,
                is_positive=is_positive,
                force_sign=self.force_sign,
            )

        if self.accounting:
            value_formatted = _apply_accounting(value_formatted, is_negative)

        return _apply_pattern(value_formatted, self.pattern)


@dataclass
class Scientific(CellFormatter[ScientificOptions]):
    """Format scientific columns."""

    decimals: int
    n_sigfig: int | None
    drop_trailing_zeros: bool
    drop_trailing_dec_mark: bool
    scale_by: float
    pattern: str
    sep_mark: str | None
    dec_mark: str | None
    force_sign_m: bool
    force_sign_n: bool
    locale: str | None = None

    def resolve_options(self, locale: _locale.Locale | None) -> ScientificOptions:
        """Resolve locale-derived defaults before formatting."""
        effective = _effective_locale(self.locale, locale)
        return ScientificOptions(
            sep_mark=_locale.resolve_sep_mark(self.sep_mark, effective),
            dec_mark=_locale.resolve_dec_mark(self.dec_mark, effective),
            superscript_exponent=(
                effective.superscript_exponent if effective is not None else "#sym.times"
            ),
        )

    def fmt_value(self, value: object, options: ScientificOptions) -> str | None:
        """Formats an individual value."""
        value = _coerce_value_to_numeric(value)
        if not isinstance(value, (float, int)):
            return value

        if _numeric.is_nan_or_inf(value):
            value_formatted = str(value)
        else:
            value = _numeric.scale_value(value, self.scale_by)
            is_positive = value > 0

            value_notn = self._to_notation(value, options.dec_mark)

            sci_parts = value_notn.split("E")

            m_part, n_part = sci_parts

            # Trailing zeros in the mantissa are significant digits when `n_sigfig`
            # is set, so only strip them from the decimal part when `n_sigfig` is
            # unset. Guarding on the decimal mark keeps integer zeros intact.
            if self.drop_trailing_zeros and self.n_sigfig is None and options.dec_mark in m_part:
                m_part = m_part.rstrip("0")
            if self.drop_trailing_dec_mark:
                m_part = m_part.rstrip(options.dec_mark)
            elif options.dec_mark not in m_part:
                m_part = m_part + options.dec_mark

            is_zero = _numeric.rounds_to_zero(m_part)
            if is_zero:
                m_part = _numeric.remove_minus(m_part)
                is_positive = False

            if is_positive and self.force_sign_m:
                m_part = f"+{m_part}"

            # Suppress the exponent only when the rounded exponent is still zero;
            # rounding can carry a value in [1, 10) up to `10.0` (exponent 1).
            small_pos = _numeric.has_sci_order_zero(value=value) and n_part == "0"

            if self.force_sign_n and not is_zero and not _numeric.str_detect(n_part, "-"):
                n_part = "+" + n_part

            value_formatted = (
                m_part
                if small_pos
                else f"{m_part} {options.superscript_exponent} 10#super[{n_part}]"
            )

        return _apply_pattern(value_formatted, self.pattern)

    def _to_notation(self, value: _numeric.NumericValue, dec_mark: str) -> str:
        return _numeric.value_to_scientific_notation(
            value=value,
            decimals=self.decimals,
            n_sigfig=self.n_sigfig,
            dec_mark=dec_mark,
        )


@dataclass
class Engineering(Scientific):
    """Format engineering columns.

    Engineering notation is like scientific notation, but the exponent is always
    a multiple of 3. This makes it convenient for expressing values in SI units
    (e.g., 1.23E3 = 1.23 k, 1.23E6 = 1.23 M, etc.).
    """

    decimals: int
    n_sigfig: int | None
    drop_trailing_zeros: bool
    drop_trailing_dec_mark: bool
    scale_by: float
    pattern: str
    sep_mark: str | None
    dec_mark: str | None
    force_sign_m: bool
    force_sign_n: bool
    locale: str | None = None

    def _to_notation(self, value: _numeric.NumericValue, dec_mark: str) -> str:
        return _numeric.value_to_engineering_notation(
            value=value,
            decimals=self.decimals,
            n_sigfig=self.n_sigfig,
            dec_mark=dec_mark,
        )


@dataclass
class Currency(CellFormatter[CurrencyOptions]):
    """Format currency columns."""

    currency: str
    use_subunits: bool
    decimals: int | None
    drop_trailing_dec_mark: bool
    use_seps: bool
    min_sep_threshold: int | None
    accounting: bool | None
    scale_by: float
    compact: bool
    pattern: str
    sep_mark: str | None
    dec_mark: str | None
    force_sign: bool
    placement: ttypes.Placement | None
    incl_space: bool | None
    locale: str | None = None

    def resolve_options(self, locale: _locale.Locale | None) -> CurrencyOptions:
        """Resolve locale-derived defaults before formatting."""
        effective = _effective_locale(self.locale, locale)
        return CurrencyOptions(
            sep_mark=_locale.resolve_sep_mark(self.sep_mark, effective),
            dec_mark=_locale.resolve_dec_mark(self.dec_mark, effective),
            min_sep_threshold=_locale.resolve_min_sep_threshold(self.min_sep_threshold, effective),
            group_sizes=_locale.resolve_group_sizes(effective),
            placement=_locale.resolve_placement(
                self.placement,
                effective.currency_placement if effective is not None else None,
                default="left",
            ),
            incl_space=_locale.resolve_bool(
                explicit=self.incl_space,
                locale_value=effective.currency_space if effective is not None else None,
                default=False,
            ),
            accounting=_locale.resolve_bool(
                explicit=self.accounting,
                locale_value=effective.accounting if effective is not None else None,
                default=False,
            ),
        )

    def fmt_value(self, value: object, options: CurrencyOptions) -> str | None:
        """Formats an individual value."""
        value = _coerce_value_to_numeric(value)
        if not isinstance(value, (float, int)):
            return value

        is_negative = value < 0

        if _numeric.is_nan_or_inf(value):
            value_formatted = str(value)
        else:
            value = _numeric.scale_value(value, self.scale_by)

            is_positive = value > 0

            currency_symbol = _locale.get_currency_str(self.currency)

            if currency_symbol == "$":
                currency_symbol = r"\$"

            decimals = self.decimals if self.use_subunits else 0
            if decimals is None:
                decimals = _locale.get_currency_exponent(self.currency)

            sub_config = NumericSubConfig(
                decimals=decimals,
                n_sigfig=None,
                drop_trailing_zeros=False,
                drop_trailing_dec_mark=self.drop_trailing_dec_mark,
                use_seps=self.use_seps,
                min_sep_threshold=options.min_sep_threshold,
                sep_mark=options.sep_mark,
                dec_mark=options.dec_mark,
                force_sign=self.force_sign,
                group_sizes=options.group_sizes,
            )

            if self.compact:
                value_formatted = _numeric.format_number_compactly(value=value, config=sub_config)
            else:
                value_formatted = _numeric.value_to_decimal_notation(value=value, config=sub_config)

            value_formatted = _create_affix_pattern(
                value_formatted,
                currency_symbol,
                placement=options.placement,
                incl_space=options.incl_space,
                is_negative=is_negative,
                is_positive=is_positive,
                force_sign=self.force_sign,
            )

        if options.accounting:
            value_formatted = _apply_accounting(value_formatted, is_negative)

        return _apply_pattern(value_formatted, self.pattern)


@dataclass
class Date(CellFormatter[None]):
    """Format date columns.

    Format input values to date values using one of 17 preset date styles.
    Input can be in the form of `date` type or as an ISO-8601 string
    (in the form of `YYYY-MM-DD HH:MM:SS` or `YYYY-MM-DD`). Values of
    unrelated types are left unchanged.
    """

    date_style: ttypes.DateStyle = "iso"
    pattern: str = "{x}"

    def resolve_options(self, locale: _locale.Locale | None) -> None:
        # Date/time localization (CLDR patterns, names, and ordering) is deferred to #52.
        _ = locale
        _datetime.validate_date_style(self.date_style)

    def fmt_value(self, value: object, options: None) -> str | None:
        """Formats an individual value."""
        _ = options
        if value is None:
            return None

        # If `value` is a string, we assume it is an ISO date string and convert it to a date object
        if isinstance(value, str):
            # Convert the ISO date string to a date object
            value = datetime.fromisoformat(value).date()

        # Leave values of unrelated types unformatted
        elif not isinstance(value, date):
            return str(value)

        # Format the date object using the `date_style`; this also handles the
        # `year_week` and `year_quarter` styles, which `strftime` cannot express
        value_formatted = _datetime.format_date(value, self.date_style)

        return _apply_pattern(value_formatted, self.pattern)


# `time.fromisoformat()` also reads `"12"` and `"1230"` as times, so a time
# string needs its hours and minutes separated by a colon (after the date, in a
# datetime string).
_ISO_HH_MM = re.compile(r"(\d{4}-\d{2}-\d{2}[T ])?\d{2}:\d{2}")


def _iso_str_to_time(value: str) -> time:
    """Convert an ISO time or datetime string to a time object."""
    try:
        parsed_time = time.fromisoformat(value)
    except ValueError as exc:
        time_error = exc
    else:
        if _ISO_HH_MM.match(value) is not None:
            return parsed_time
        msg = f"Invalid isoformat string: '{value}'. A time needs its hours and minutes (`HH:MM`)."
        raise ValueError(msg)

    try:
        date.fromisoformat(value)
    except ValueError:
        pass
    else:
        msg = (
            f"Invalid time string: '{value}' is a date without a time. "
            "Use `fmt_date()` to format dates."
        )
        raise ValueError(msg)

    if _ISO_HH_MM.match(value) is not None:
        try:
            return datetime.fromisoformat(value).time()
        except ValueError:
            pass

    raise time_error


@dataclass
class Time(CellFormatter[None]):
    """Format time columns.

    Format input values to time values using one of 5 preset time styles.
    Input can be `time` or `datetime` values, or strings in the ISO 8601 forms
    of `HH:MM`, `HH:MM:SS`, or `YYYY-MM-DD HH:MM:SS`. Date-only strings raise
    an error pointing to `fmt_date`, and unrelated value types are left
    unchanged.
    """

    time_style: ttypes.TimeStyle = "iso"
    pattern: str = "{x}"

    def resolve_options(self, locale: _locale.Locale | None) -> None:
        # Date/time localization (CLDR patterns, names, and ordering) is deferred to #52.
        _ = locale
        _datetime.validate_time_style(self.time_style)

    def fmt_value(self, value: object, options: None) -> str | None:
        """Formats an individual value."""
        _ = options
        if value is None:
            return None

        if isinstance(value, datetime):
            value = value.time()
        elif isinstance(value, str):
            value = _iso_str_to_time(value)
        elif not isinstance(value, time):
            return str(value)

        # Get the time format string based on the `time_style` value
        time_format_str = _datetime.get_time_format(self.time_style)

        # Format the time object to a string using strftime
        value_formatted = value.strftime(time_format_str)

        return _apply_pattern(value_formatted, self.pattern)


@dataclass
class Datetime(CellFormatter[None]):
    """Format datetime columns.

    Format input values to datetime values using one of 17 preset date styles
    and one of 5 preset time styles. Input can be in the form of `datetime` values,
    or strings in the ISO 8601 forms of `YYYY-MM-DD HH:MM:SS` or `YYYY-MM-DD`.
    Values of unrelated types are left unchanged.
    """

    date_style: ttypes.DateStyle = "iso"
    time_style: ttypes.TimeStyle = "iso"
    format_str: str | None = None
    sep: str = " "
    pattern: str = "{x}"

    def resolve_options(self, locale: _locale.Locale | None) -> None:
        # Date/time localization (CLDR patterns, names, and ordering) is deferred to #52.
        _ = locale
        _datetime.validate_date_style(self.date_style)
        _datetime.validate_time_style(self.time_style)

    def fmt_value(self, value: object, options: None) -> str | None:
        """Formats an individual value."""
        _ = options
        if value is None:
            return None

        # If `value` is a string, assume it is an ISO datetime string
        # and convert it to a datetime object
        if isinstance(value, str):
            # Convert the ISO datetime string to a datetime object
            value = datetime.fromisoformat(value)

        # Leave values of unrelated types unformatted
        elif not isinstance(value, datetime):
            return str(value)

        if self.format_str is not None:
            value_formatted = value.strftime(self.format_str)
        else:
            # Format the date component; this also handles the `year_week` and
            # `year_quarter` styles, which `strftime` cannot express
            date_formatted = _datetime.format_date(value, self.date_style)

            # Get the time format string based on the `time_style` value
            time_format_str = _datetime.get_time_format(self.time_style)

            # Format the time component and join it to the date component
            time_formatted = value.strftime(time_format_str)

            value_formatted = f"{date_formatted}{self.sep}{time_formatted}"

        return _apply_pattern(value_formatted, self.pattern)


TF_FORMATS: dict[str, list[str]] = {
    "true-false": ["true", "false"],
    "yes-no": ["yes", "no"],
    "up-down": ["up", "down"],
    "check-mark": ["#sym.checkmark", "#sym.crossmark"],
    "circles": ["#sym.circle.filled", "#sym.circle"],
    "squares": ["#sym.square.filled", "#sym.square"],
    "diamonds": ["#sym.diamond.filled", "#sym.diamond"],
    "arrows": ["#sym.arrow.t", "#sym.arrow.b"],
    "triangles": ["#sym.triangle.filled.t", "#sym.triangle.filled.b"],
    "triangles-lr": ["#sym.triangle.filled.r", "#sym.triangle.filled.l"],
}


def _get_tf_vals(
    tf_style: str, true_val: str | None = None, false_val: str | None = None
) -> list[str]:
    """Get the `True`/`False` text values based on the `tf_style`, with optional overrides.

    Args:
        tf_style: The `True`/`False` mapping style to use.
        true_val: Optional override for the True value.
        false_val: Optional override for the False value.

    Returns:
        A list of two strings representing the `True` and `False` values.

    Raises:
        ValueError: If `tf_style` is not a valid style.
    """
    # Get the base values from the TF_FORMATS dictionary
    if tf_style not in TF_FORMATS:
        msg = f"Invalid `tf_style`: {tf_style}. Must be one of {list(TF_FORMATS.keys())}."
        raise ValueError(msg)
    tf_vals = TF_FORMATS[tf_style].copy()

    # Override with provided values if any
    if true_val is not None:
        tf_vals[0] = true_val
    if false_val is not None:
        tf_vals[1] = false_val

    return tf_vals


@dataclass
class Tf(CellFormatter[None]):
    """Format boolean columns.

    Format boolean values using preset styles or custom text values.
    Supports mapping True/False values to text or symbols. Non-boolean values
    are left unchanged.
    """

    tf_style: ttypes.TfStyle = "true-false"
    pattern: str = "{x}"
    true_val: str | None = None
    false_val: str | None = None
    na_val: str | None = None

    def resolve_options(self, locale: _locale.Locale | None) -> None:
        _ = locale
        _get_tf_vals(tf_style=self.tf_style, true_val=self.true_val, false_val=self.false_val)

    def fmt_value(self, value: object, options: None) -> str | None:
        """Formats an individual value."""
        _ = options
        value = normalize_scalar(value)
        # Handle None/NA values
        if value is None:
            if self.na_val is None:
                return None
            return self.na_val

        # Leave non-boolean values unformatted
        if not isinstance(value, bool):
            return str(value)

        # Get the True/False text values with overrides
        tf_vals = _get_tf_vals(
            tf_style=self.tf_style, true_val=self.true_val, false_val=self.false_val
        )

        # Get the appropriate text value
        value_formatted = tf_vals[0] if value else tf_vals[1]

        return _apply_pattern(value_formatted, self.pattern)


@dataclass
class Bytes(CellFormatter[BytesOptions]):
    """Format bytes columns.

    Format numeric values as bytes with human-readable units. Supports either
    decimal units (powers of 1000, e.g., "kB", "MB") or binary units (powers of
    1024, e.g., "KiB", "MiB"). Input values are assumed to represent the number
    of bytes and will be automatically scaled to the appropriate unit.
    """

    standard: ttypes.BytesStyle = "decimal"
    decimals: int = 1
    n_sigfig: int | None = None
    drop_trailing_zeros: bool = True
    drop_trailing_dec_mark: bool = True
    use_seps: bool = True
    min_sep_threshold: int | None = None
    pattern: str = "{x}"
    sep_mark: str | None = None
    dec_mark: str | None = None
    force_sign: bool = False
    incl_space: bool = True
    locale: str | None = None

    def resolve_options(self, locale: _locale.Locale | None) -> BytesOptions:
        """Resolve locale-derived defaults before formatting."""
        effective = _effective_locale(self.locale, locale)
        return BytesOptions(
            sep_mark=_locale.resolve_sep_mark(self.sep_mark, effective),
            dec_mark=_locale.resolve_dec_mark(self.dec_mark, effective),
            min_sep_threshold=_locale.resolve_min_sep_threshold(self.min_sep_threshold, effective),
            group_sizes=_locale.resolve_group_sizes(effective),
            incl_space=self.incl_space,
        )

    def fmt_value(self, value: object, options: BytesOptions) -> str | None:
        """Formats an individual value."""
        value = _coerce_value_to_numeric(value)
        if not isinstance(value, (float, int)):
            return value

        if _numeric.is_nan_or_inf(value):
            value_formatted = str(value)
        else:
            # Truncate all byte values by casting to an integer; this is done because bytes
            # are always whole numbers
            value = int(value)

            # Get the `base` value and the `byte_units` list based on the `standard` value
            if self.standard == "decimal":
                # This is the 'decimal' standard (the default)
                base = 1000
                byte_units = ["B", "kB", "MB", "GB", "TB", "PB", "EB", "ZB", "YB"]
            else:
                # This is the 'binary' standard
                base = 1024
                byte_units = ["B", "KiB", "MiB", "GiB", "TiB", "PiB", "EiB", "ZiB", "YiB"]

            # Determine the power index for the value: the exponent of the largest
            # power of `base` that is at most the absolute value, plus 1 (the power
            # index is 1-based), and 1 for zero
            num_power_idx = 1
            while num_power_idx < len(byte_units) and abs(value) >= base**num_power_idx:
                num_power_idx += 1

            sub_config = NumericSubConfig(
                decimals=self.decimals,
                n_sigfig=self.n_sigfig,
                drop_trailing_zeros=self.drop_trailing_zeros,
                drop_trailing_dec_mark=self.drop_trailing_dec_mark,
                use_seps=self.use_seps,
                min_sep_threshold=options.min_sep_threshold,
                sep_mark=options.sep_mark,
                dec_mark=options.dec_mark,
                force_sign=self.force_sign,
                group_sizes=options.group_sizes,
            )

            # Scale `value` by a defined `base` value, this is done by dividing by the
            # `base` value raised to the power index minus 1 (we subtract 1 because the
            # power index is 1-based); the division is exact, so the value is rounded
            # only once, when it is formatted
            scaled_value = _numeric.divide_by_power(value=value, base=base, power=num_power_idx - 1)

            # Rounding can carry the scaled value up to `base` (for example, `999,999`
            # bytes with two decimals becomes `1,000.00 kB`); move to the next unit
            # and use exactly `1` instead, preserving the sign. The highest unit has
            # nowhere to carry to.
            if num_power_idx < len(byte_units) and _numeric.rounds_up_to(
                scaled_value, threshold=base, config=sub_config
            ):
                num_power_idx += 1
                scaled_value = math.copysign(1, value)

            # The `units_str` is obtained by indexing the `byte_units` list with the `num_power_idx`
            # value; this is the string that will be affixed to the formatted value
            units_str = byte_units[num_power_idx - 1]

            # Format the value to decimal notation; this is done before the `byte_units` text
            # is affixed to the value
            value_formatted = _numeric.value_to_decimal_notation(
                value=scaled_value, config=sub_config
            )

            # Create a `bytes_pattern` object for affixing the `units_str`, which is the
            # string that represents the byte units
            space_character = " " if options.incl_space else ""
            bytes_pattern = f"{{x}}{space_character}{units_str}"

            value_formatted = bytes_pattern.replace("{x}", value_formatted)

        return _apply_pattern(value_formatted, self.pattern)


_MARKDOWN_LINK_PATTERN = re.compile(r"^\[(.+?)\]\((.+?)\)$")

LinkLabel = str | Typst | t.Callable[[str], str | Typst]


def _resolve_link_label(label: LinkLabel | None, value: str) -> str | Typst:
    """Resolve a static or callable link label."""
    if label is None:
        return value
    if callable(label):
        return label(value)
    return label


def _link_markup(destination: str, label: str | Typst) -> str:
    """Build escaped Typst link markup."""
    escaped_destination = escape_typst_string(destination)
    escaped_label = escape_value(label)
    return formatted(f'#link("{escaped_destination}")[{escaped_label}]')


@dataclass
class Url(CellFormatter[None]):
    """Format URL columns as Typst links."""

    label: LinkLabel | None = None

    def resolve_options(self, locale: _locale.Locale | None) -> None:
        _ = locale

    def fmt_value(self, value: object, options: None) -> str | None:
        """Formats an individual value."""
        _ = options
        if value is None:
            return None
        if not isinstance(value, str):
            return str(value)

        url = value.strip()
        if not url:
            return value

        markdown_match = _MARKDOWN_LINK_PATTERN.match(url)
        if markdown_match is not None:
            label: str | Typst = markdown_match.group(1)
            destination = markdown_match.group(2)
        else:
            destination = url
            label = _resolve_link_label(self.label, url)

        return _link_markup(destination, label)


@dataclass
class Email(CellFormatter[None]):
    """Format email address columns as Typst mailto links."""

    display_name: LinkLabel | None = None

    def resolve_options(self, locale: _locale.Locale | None) -> None:
        _ = locale

    def fmt_value(self, value: object, options: None) -> str | None:
        """Formats an individual value."""
        _ = options
        if value is None:
            return None
        if not isinstance(value, str):
            return str(value)

        email = value.strip()
        if not email:
            return value

        label = _resolve_link_label(self.display_name, email)
        return _link_markup(f"mailto:{email}", label)

"""Module dealing with localisation details.

Locale data is adapted from Great Tables' `x_locales.csv` and
`x_default_locales.csv` (MIT licensed).
"""

import typing as t
from csv import DictReader
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DATA_MOD = Path(__file__).parent / "data"

Placement = t.Literal["left", "right"]


def read_csv(filepath: Path) -> list[dict[str, t.Any]]:
    with filepath.open(encoding="utf8") as f:
        return list(DictReader(f))


class LocalesDataDict(t.TypedDict):
    locale: str
    decimal: str
    group: str
    decimal_format: str
    percent_sign: str
    percent_format: str
    currency_format: str
    accounting_format: str
    minimum_grouping_digits: str
    currency_code: str
    exp_sign: str
    sup_exp: str
    plus_sign: str
    minus_sign: str
    nan: str
    infinity: str


class DefaultLocalesDataDict(t.TypedDict):
    default_locale: str
    base_locale: str


class CurrenciesDataDict(t.TypedDict):
    curr_code: str
    curr_number: str
    exponent: str
    curr_name: str
    symbol: str


@dataclass(frozen=True)
class Locale:
    """Resolved locale formatting conventions."""

    locale: str
    decimal_mark: str
    group_mark: str
    group_sizes: tuple[int, ...]
    minimum_grouping_digits: int
    percent_sign: str
    percent_placement: Placement
    percent_space: bool
    currency_format: str
    currency_placement: Placement
    currency_space: bool
    accounting_format: str
    accounting: bool
    currency_code: str | None
    exponent_sign: str
    superscript_exponent: str
    plus_sign: str
    minus_sign: str
    nan: str
    infinity: str
    byte_space: bool = True


@cache
def _get_locales_data() -> list[LocalesDataDict]:
    filepath = DATA_MOD / "x_locales.csv"

    return t.cast("list[LocalesDataDict]", read_csv(filepath))


@cache
def _get_default_locales_data() -> list[DefaultLocalesDataDict]:
    filepath = DATA_MOD / "x_default_locales.csv"

    return t.cast("list[DefaultLocalesDataDict]", read_csv(filepath))


@cache
def _get_locales_by_id() -> dict[str, LocalesDataDict]:
    return {row["locale"]: row for row in _get_locales_data()}


@cache
def _get_locales_by_lower_id() -> dict[str, str]:
    return {row["locale"].lower(): row["locale"] for row in _get_locales_data()}


@cache
def _get_default_locales_by_lower_id() -> dict[str, str]:
    return {
        row["default_locale"].lower(): row["base_locale"] for row in _get_default_locales_data()
    }


def _parse_affix(pattern: str, symbol: str) -> tuple[Placement, bool]:
    positive = pattern.split(";", maxsplit=1)[0].replace("\u200e", "").replace("\u200f", "")
    symbol_index = positive.index(symbol)

    if symbol_index == 0:
        remainder = positive[1:]
        return "left", len(remainder) > 0 and remainder[0].isspace()

    prefix = positive[:symbol_index]
    return "right", len(prefix) > 0 and prefix[-1].isspace()


def _parse_group_sizes(decimal_format: str) -> tuple[int, ...]:
    groups = decimal_format.split(".", maxsplit=1)[0].split(",")
    if len(groups) == 1:
        return ()

    last_size = len(groups[-1])
    middle_sizes = tuple(len(part) for part in reversed(groups[1:-1]))
    return (last_size, *middle_sizes)


def _uses_parentheses(pattern: str) -> bool:
    parts = pattern.split(";")
    return len(parts) > 1 and "(" in parts[1] and ")" in parts[1]


def _to_locale(row: LocalesDataDict) -> Locale:
    percent_placement, percent_space = _parse_affix(row["percent_format"], "%")
    currency_placement, currency_space = _parse_affix(row["currency_format"], "¤")

    group = row["group"]
    group_mark = " " if group in {"", "\u00a0"} else group
    currency_code = row["currency_code"] or None

    return Locale(
        locale=row["locale"],
        decimal_mark=row["decimal"],
        group_mark=group_mark,
        group_sizes=_parse_group_sizes(row["decimal_format"]),
        minimum_grouping_digits=int(row["minimum_grouping_digits"]),
        percent_sign=row["percent_sign"],
        percent_placement=percent_placement,
        percent_space=percent_space,
        currency_format=row["currency_format"],
        currency_placement=currency_placement,
        currency_space=currency_space,
        accounting_format=row["accounting_format"],
        accounting=_uses_parentheses(row["accounting_format"]),
        currency_code=currency_code,
        exponent_sign=row["exp_sign"],
        superscript_exponent=row["sup_exp"],
        plus_sign=row["plus_sign"],
        minus_sign=row["minus_sign"],
        nan=row["nan"],
        infinity=row["infinity"],
    )


def resolve_sep_mark(explicit: str | None, locale: Locale | None) -> str:
    """Resolve a grouping separator mark from explicit argument or locale."""
    if explicit is not None:
        return explicit
    if locale is not None:
        return locale.group_mark
    return ","


def resolve_dec_mark(explicit: str | None, locale: Locale | None) -> str:
    """Resolve a decimal mark from explicit argument or locale."""
    if explicit is not None:
        return explicit
    if locale is not None:
        return locale.decimal_mark
    return "."


def validate_min_sep_threshold(value: object) -> int | None:
    """Validate an explicit minimum separator threshold argument."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        msg = f"The `min_sep_threshold=` value must be an integer of 1 or more, not {value!r}."
        raise ValueError(msg)
    return value


def resolve_min_sep_threshold(explicit: int | None, locale: Locale | None) -> int:
    """Resolve the grouping threshold from explicit argument, locale, or default."""
    if explicit is not None:
        return explicit
    if locale is not None:
        return locale.minimum_grouping_digits
    return 1


def resolve_group_sizes(locale: Locale | None) -> tuple[int, ...]:
    """Resolve grouping sizes from locale or use international grouping."""
    return locale.group_sizes if locale is not None else (3,)


def resolve_placement(
    explicit: Placement | None, locale_value: Placement | None, *, default: Placement
) -> Placement:
    """Resolve a left/right placement from explicit argument or locale."""
    if explicit is not None:
        return explicit
    if locale_value is not None:
        return locale_value
    return default


def resolve_bool(*, explicit: bool | None, locale_value: bool | None, default: bool) -> bool:
    """Resolve a boolean formatting option from explicit argument or locale."""
    if explicit is not None:
        return explicit
    if locale_value is not None:
        return locale_value
    return default


@cache
def normalize_locale(locale: str) -> str:
    """Normalise a locale identifier to its canonical packaged locale id.

    Matching is case-insensitive, underscores are accepted in place of
    hyphens, and default locale tags map to their base locale.
    """
    supplied = locale.replace("_", "-")
    lowered = supplied.lower()

    default_base = _get_default_locales_by_lower_id().get(lowered)
    if default_base is not None:
        return default_base

    canonical = _get_locales_by_lower_id().get(lowered)
    if canonical is not None:
        return canonical

    msg = f"'{locale}' is not a recognised locale."
    raise ValueError(msg)


@cache
def _get_resolved_locale(canonical_locale: str) -> Locale:
    return _to_locale(_get_locales_by_id()[canonical_locale])


@cache
def resolve_locale(locale: str) -> Locale:
    """Resolve a locale identifier into typed formatting conventions."""
    return _get_resolved_locale(normalize_locale(locale))


@cache
def _get_currencies_data() -> list[CurrenciesDataDict]:
    filepath = DATA_MOD / "x_currencies.csv"

    return t.cast("list[CurrenciesDataDict]", read_csv(filepath))


@cache
def _get_currencies_index() -> dict[str, CurrenciesDataDict]:
    return {row["curr_code"]: row for row in _get_currencies_data()}


@cache
def _get_currency(currency: str) -> CurrenciesDataDict:
    data = _get_currencies_index().get(currency)
    if data is None:
        msg = f"'{currency}' is not a recognised currency code."
        raise ValueError(msg)
    return data


def get_currency_str(currency: str) -> str:
    return _get_currency(currency)["symbol"]


@cache
def get_currency_exponent(currency: str) -> int:
    exponent = _get_currency(currency)["exponent"]
    return 0 if exponent == "NA" else int(exponent)

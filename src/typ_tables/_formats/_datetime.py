"""Datetime formatting helper functions."""

from datetime import date

from typ_tables import ttypes

_DATE_FORMATS = {
    "iso": "%Y-%m-%d",
    "wday_month_day_year": "%A, %B %d, %Y",
    "wd_m_day_year": "%a, %b %d, %Y",
    "wday_day_month_year": "%A %d %B %Y",
    "month_day_year": "%B %d, %Y",
    "m_day_year": "%b %d, %Y",
    "day_m_year": "%d %b %Y",
    "day_month_year": "%d %B %Y",
    "day_month": "%d %B",
    "day_m": "%d %b",
    "year": "%Y",
    "month": "%B",
    "day": "%d",
    "year.mn.day": "%Y/%m/%d",
    "y.mn.day": "%y/%m/%d",
}

_COMPUTED_DATE_STYLES = ("year_week", "year_quarter")


def validate_date_style(date_style: str) -> None:
    """Validate a date style name."""
    if date_style not in _DATE_FORMATS and date_style not in _COMPUTED_DATE_STYLES:
        valid_styles = [*_DATE_FORMATS, *_COMPUTED_DATE_STYLES]
        msg = f"date_style must be one of: {', '.join(valid_styles)}"
        raise ValueError(msg)


def get_date_format(date_style: ttypes.DateStyle) -> str:
    """Get the date format string based on the date style."""
    validate_date_style(date_style)
    if date_style not in _DATE_FORMATS:
        msg = f"date_style '{date_style}' is computed and has no strftime format string"
        raise ValueError(msg)
    return _DATE_FORMATS[date_style]


def format_date(value: date, date_style: ttypes.DateStyle) -> str:
    """Format the date portion of a value using the given date style.

    `strftime` has no portable quarter directive (`%q` is not a Python format
    code), so the `year_quarter` style is computed explicitly rather than via
    `get_date_format`. The `year_week` style is an ISO week date, which uses
    the ISO week-based year rather than the calendar year. `%Y` is also not
    consistently zero-padded across platforms for years below 1000, so the year
    is formatted explicitly.
    """
    padded_year = f"{value.year:04d}"

    if date_style == "year_week":
        iso_year, iso_week, _ = value.isocalendar()
        return f"{iso_year:04d}-W{iso_week:02d}"

    if date_style == "year_quarter":
        quarter = (value.month - 1) // 3 + 1
        return f"{padded_year}-Q{quarter}"

    date_format = get_date_format(date_style).replace("%Y", padded_year)
    return value.strftime(date_format)


_TIME_FORMATS = {
    "iso": "%H:%M:%S",
    "iso-short": "%H:%M",
    "h_m_s_p": "%I:%M:%S %p",
    "h_m_p": "%I:%M %p",
    "h_p": "%I %p",
}


def validate_time_style(time_style: str) -> None:
    """Validate a time style name."""
    if time_style not in _TIME_FORMATS:
        msg = f"time_style must be one of: {', '.join(_TIME_FORMATS)}"
        raise ValueError(msg)


def get_time_format(time_style: ttypes.TimeStyle) -> str:
    """Get the time format string based on the time style."""
    validate_time_style(time_style)
    return _TIME_FORMATS[time_style]

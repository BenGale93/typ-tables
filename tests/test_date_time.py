from datetime import date, datetime, time

import pandas as pd
import polars as pl
import pytest
from inline_snapshot import external

from typ_tables import TypTable
from typ_tables._formats import _datetime


@pytest.mark.parametrize(
    ("args", "result"),
    [
        ({}, external("uuid:default-date.typ")),
        ({"rows": [0], "date_style": "month_day_year"}, external("uuid:just-top-row-date.typ")),
        ({"date_style": "month_day_year"}, external("uuid:month-day-year.typ")),
        ({"date_style": "wd_m_day_year"}, external("uuid:wd-m-day-year.typ")),
        ({"date_style": "day_month_year"}, external("uuid:day-month-year.typ")),
        ({"date_style": "year"}, external("uuid:year-only.typ")),
        ({"date_style": "month"}, external("uuid:month-only.typ")),
        ({"date_style": "day"}, external("uuid:day-only.typ")),
        ({"date_style": "year.mn.day"}, external("uuid:year-mn-day.typ")),
        ({"date_style": "y.mn.day"}, external("uuid:y-mn-day.typ")),
        ({"date_style": "year_week"}, external("uuid:year-week.typ")),
        ({"date_style": "year_quarter"}, external("uuid:year-quarter.typ")),
        ({"pattern": "Date: {x}"}, external("uuid:date-pattern.typ")),
    ],
    ids=[
        "default",
        "just-top-row",
        "month-day-year",
        "wd-m-day-year",
        "day-month-year",
        "year-only",
        "month-only",
        "day-only",
        "year-mn-day",
        "y-mn-day",
        "year-week",
        "year-quarter",
        "pattern",
    ],
)
def test_date(table_check, args, result):
    df = pl.DataFrame(
        {
            "date": [
                date(2000, 2, 29),
                date(2023, 12, 25),
                date(1999, 7, 4),
                date(2024, 1, 1),
                None,
            ],
        }
    )

    table = TypTable(df).fmt_date(**args)
    typst_table = table.to_typst()

    assert typst_table == result

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_date_year_week_iso_boundaries(table_check):
    df = pl.DataFrame(
        {
            "date": [
                date(2021, 1, 1),
                date(2020, 12, 31),
                date(2019, 12, 30),
                date(2018, 12, 31),
                date(999, 12, 31),
                date(1, 1, 1),
            ],
        }
    )

    table = TypTable(df).fmt_date(date_style="year_week")
    typst_table = table.to_typst()

    assert "[2021-W00]" not in typst_table
    assert "[2020-W53]" in typst_table
    assert "[2020-W01]" in typst_table
    assert "[2019-W01]" in typst_table
    assert "[1000-W01]" in typst_table
    assert "[0001-W01]" in typst_table
    assert typst_table == external("uuid:date-year-week-iso.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_date_year_quarter(table_check):
    df = pl.DataFrame(
        {
            "date": [
                date(2000, 2, 29),
                date(2023, 12, 25),
                date(1999, 7, 4),
                date(2024, 1, 1),
            ],
        }
    )

    table = TypTable(df).fmt_date(date_style="year_quarter")
    typst_table = table.to_typst()

    assert "[2000-Q1]" in typst_table
    assert "[2023-Q4]" in typst_table
    assert "[1999-Q3]" in typst_table
    assert "[2024-Q1]" in typst_table
    assert "%q" not in typst_table

    warnings = table_check(typst_table)

    assert len(warnings) == 0


@pytest.mark.parametrize(
    ("date_style", "expected"),
    [
        ("iso", "0001-02-03"),
        ("wday_month_day_year", "Saturday, February 03, 0001"),
        ("wd_m_day_year", "Sat, Feb 03, 0001"),
        ("wday_day_month_year", "Saturday 03 February 0001"),
        ("month_day_year", "February 03, 0001"),
        ("m_day_year", "Feb 03, 0001"),
        ("day_m_year", "03 Feb 0001"),
        ("day_month_year", "03 February 0001"),
        ("year", "0001"),
        ("year.mn.day", "0001/02/03"),
        ("year_week", "0001-W05"),
        ("year_quarter", "0001-Q1"),
    ],
    ids=[
        "iso",
        "wday-month-day-year",
        "wd-m-day-year",
        "wday-day-month-year",
        "month-day-year",
        "m-day-year",
        "day-m-year",
        "day-month-year",
        "year",
        "year-mn-day",
        "year-week",
        "year-quarter",
    ],
)
def test_date_pads_year_below_1000(table_check, date_style, expected):
    df = pl.DataFrame({"date": [date(1, 2, 3)]})

    table = TypTable(df).fmt_date(date_style=date_style)
    typst_table = table.to_typst()

    assert f"[{expected}]" in typst_table

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_date_from_string(table_check):
    df = pl.DataFrame(
        {
            "date": [
                "2000-02-29",
                "2023-12-25",
                "1999-07-04",
                "2024-01-01",
                None,
            ],
        }
    )

    table = TypTable(df).fmt_date()
    typst_table = table.to_typst()

    assert typst_table == external("uuid:date-from-string.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


@pytest.mark.parametrize("backend", ["polars", "pandas"])
def test_date_unrelated_object_unchanged(table_check, backend):
    if backend == "polars":
        df = pl.DataFrame({"date": [10]})
    else:
        df = pd.DataFrame({"date": pd.Series([date(2024, 1, 2), 10, None], dtype=object)})

    result = TypTable(df).fmt_date(pattern="Date: {x}").to_typst()

    assert "[10]" in result
    assert "[Date: 10]" not in result
    if backend == "pandas":
        assert "[Date: 2024-01-02]" in result
    else:
        assert "Date:" not in result
    assert len(table_check(result)) == 0


@pytest.mark.parametrize(
    ("value", "match"),
    [
        ("not-a-date", "Invalid isoformat string"),
        ("2024-13-01", "month must be"),
    ],
    ids=["not-a-date", "invalid-month"],
)
def test_date_invalid_string_raises(value, match):
    df = pl.DataFrame({"date": [value]})

    table = TypTable(df).fmt_date()

    with pytest.raises(ValueError, match=match):
        table.to_typst()


@pytest.mark.parametrize(
    ("args", "result"),
    [
        ({}, external("uuid:default-time.typ")),
        ({"rows": [0], "time_style": "iso-short"}, external("uuid:just-top-row-time.typ")),
        ({"time_style": "iso-short"}, external("uuid:iso-short-time.typ")),
        ({"time_style": "h_m_s_p"}, external("uuid:h-m-s-p-time.typ")),
        ({"time_style": "h_m_p"}, external("uuid:h-m-p-time.typ")),
        ({"time_style": "h_p"}, external("uuid:h-p-time.typ")),
        ({"pattern": "Time: {x}"}, external("uuid:time-pattern.typ")),
    ],
    ids=[
        "default",
        "just-top-row",
        "iso-short",
        "h-m-s-p",
        "h-m-p",
        "h-p",
        "pattern",
    ],
)
def test_time(table_check, args, result):
    df = pl.DataFrame(
        {
            "time": [
                time(14, 35, 0),
                time(9, 0, 0),
                time(23, 59, 59),
                time(0, 0, 0),
                None,
            ],
        }
    )

    table = TypTable(df).fmt_time(**args)
    typst_table = table.to_typst()

    assert typst_table == result

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_time_from_string(table_check):
    df = pl.DataFrame(
        {
            "time": [
                "14:35:00",
                "09:00:00",
                "23:59:59",
                "00:00:00",
                None,
            ],
        }
    )

    table = TypTable(df).fmt_time()
    typst_table = table.to_typst()

    assert typst_table == external("uuid:time-from-string.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_time_from_datetime(table_check):
    df = pl.DataFrame(
        {
            "time": [
                datetime(2024, 1, 2, 14, 35, 0),
                datetime(2024, 1, 2, 9, 0, 0),
                None,
            ],
        }
    )

    table = TypTable(df).fmt_time(time_style="h_m_p")
    typst_table = table.to_typst()

    assert typst_table == external("uuid:time-from-datetime.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_time_iso_string_formats(table_check):
    df = pl.DataFrame(
        {
            "time": [
                "14:35",
                "09:00",
                "2024-01-02 14:35:00",
                "2024-01-02T09:00:00",
                None,
            ],
        }
    )

    table = TypTable(df).fmt_time()
    typst_table = table.to_typst()

    assert typst_table == external("uuid:time-iso-string-formats.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_time_date_only_string_raises():
    df = pl.DataFrame({"time": ["2024-01-02"]})

    table = TypTable(df).fmt_time()

    with pytest.raises(ValueError, match="fmt_date"):
        table.to_typst()


@pytest.mark.parametrize("value", ["12", "1230"])
def test_time_incomplete_string_raises(value):
    df = pl.DataFrame({"time": [value]})

    table = TypTable(df).fmt_time()

    with pytest.raises(ValueError, match="HH:MM"):
        table.to_typst()


@pytest.mark.parametrize("value", ["not-a-time", "2024-01-02 25:00:00"])
def test_time_invalid_string_raises(value):
    df = pl.DataFrame({"time": [value]})

    table = TypTable(df).fmt_time()

    with pytest.raises(ValueError, match="Invalid isoformat string"):
        table.to_typst()


@pytest.mark.parametrize("backend", ["polars", "pandas"])
def test_time_unrelated_object_unchanged(table_check, backend):
    if backend == "polars":
        df = pl.DataFrame({"time": [10]})
    else:
        df = pd.DataFrame({"time": pd.Series([time(14, 35), 10, date(2024, 1, 2)], dtype=object)})

    table = TypTable(df).fmt_time(pattern="Time: {x}")
    typst_table = table.to_typst()

    assert "[10]" in typst_table
    assert "[Time: 10]" not in typst_table
    if backend == "pandas":
        assert "[Time: 14:35:00]" in typst_table
        assert r"[2024\-01\-02]" in typst_table
        assert "[Time: 2024-01-02]" not in typst_table
    else:
        assert "Time:" not in typst_table

    warnings = table_check(typst_table)

    assert len(warnings) == 0


@pytest.mark.parametrize(
    ("args", "result"),
    [
        ({}, external("uuid:default-datetime.typ")),
        (
            {"rows": [0], "date_style": "month_day_year", "time_style": "h_m_s_p"},
            external("uuid:just-top-row-datetime.typ"),
        ),
        ({"date_style": "month_day_year", "time_style": "h_m_s_p"}, external("uuid:mdy-hmsp.typ")),
        ({"date_style": "wd_m_day_year", "time_style": "h_m_p"}, external("uuid:wdmdy-hmp.typ")),
        ({"date_style": "day_month_year", "time_style": "h_p"}, external("uuid:dmy-hp.typ")),
        ({"date_style": "year", "time_style": "iso"}, external("uuid:year-iso.typ")),
        (
            {"date_style": "year_quarter", "time_style": "iso"},
            external("uuid:year-quarter-datetime.typ"),
        ),
        (
            {"date_style": "year_week", "time_style": "iso"},
            external("uuid:year-week-datetime.typ"),
        ),
        ({"sep": " - "}, external("uuid:sep-dash.typ")),
        ({"sep": "T"}, external("uuid:sep-t.typ")),
        ({"pattern": "Datetime: {x}"}, external("uuid:datetime-pattern.typ")),
    ],
    ids=[
        "default",
        "just-top-row",
        "mdy-hmsp",
        "wdmdy-hmp",
        "dmy-hp",
        "year-iso",
        "year-quarter",
        "year-week",
        "sep-dash",
        "sep-t",
        "pattern",
    ],
)
def test_datetime(table_check, args, result):
    df = pl.DataFrame(
        {
            "datetime": [
                datetime(2000, 2, 29, 14, 35, 0),
                datetime(2023, 12, 25, 9, 0, 0),
                datetime(1999, 7, 4, 23, 59, 59),
                datetime(2024, 1, 1, 0, 0, 0),
                None,
            ],
        }
    )

    table = TypTable(df).fmt_datetime(**args)
    typst_table = table.to_typst()

    assert typst_table == result

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_datetime_year_week_iso_boundaries(table_check):
    df = pl.DataFrame(
        {
            "datetime": [
                datetime(2021, 1, 1, 0, 0, 0),
                datetime(2020, 12, 31, 23, 59, 59),
                datetime(2019, 12, 30, 12, 0, 0),
                datetime(2018, 12, 31, 9, 30, 0),
                datetime(999, 12, 31, 9, 30, 0),
            ],
        }
    )

    table = TypTable(df).fmt_datetime(date_style="year_week")
    typst_table = table.to_typst()

    assert "[2020-W53 00:00:00]" in typst_table
    assert "[2020-W53 23:59:59]" in typst_table
    assert "[2020-W01 12:00:00]" in typst_table
    assert "[2019-W01 09:30:00]" in typst_table
    assert "[1000-W01 09:30:00]" in typst_table
    assert typst_table == external("uuid:datetime-year-week-iso.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_datetime_year_quarter(table_check):
    df = pl.DataFrame(
        {
            "datetime": [
                datetime(2000, 2, 29, 14, 35, 0),
                datetime(2023, 12, 25, 9, 0, 0),
                datetime(1999, 7, 4, 23, 59, 59),
                datetime(2024, 1, 1, 0, 0, 0),
            ],
        }
    )

    table = TypTable(df).fmt_datetime(date_style="year_quarter")
    typst_table = table.to_typst()

    assert "[2000-Q1 14:35:00]" in typst_table
    assert "[2023-Q4 09:00:00]" in typst_table
    assert "[1999-Q3 23:59:59]" in typst_table
    assert "[2024-Q1 00:00:00]" in typst_table
    assert "%q" not in typst_table

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_datetime_from_string(table_check):
    df = pl.DataFrame(
        {
            "datetime": [
                "2000-02-29 14:35:00",
                "2023-12-25 09:00:00",
                "1999-07-04 23:59:59",
                "2024-01-01 00:00:00",
                None,
            ],
        }
    )

    table = TypTable(df).fmt_datetime()
    typst_table = table.to_typst()

    assert typst_table == external("uuid:datetime-from-string.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


def test_datetime_with_format_str(table_check):
    df = pl.DataFrame(
        {
            "datetime": [
                datetime(2000, 2, 29, 14, 35, 0),
                datetime(2023, 12, 25, 9, 0, 0),
                datetime(1999, 7, 4, 23, 59, 59),
                datetime(2024, 1, 1, 0, 0, 0),
                None,
            ],
        }
    )

    table = TypTable(df).fmt_datetime(format_str="%Y/%m/%d %H:%M")
    typst_table = table.to_typst()

    assert typst_table == external("uuid:datetime-format-str.typ")

    warnings = table_check(typst_table)

    assert len(warnings) == 0


@pytest.mark.parametrize("backend", ["polars", "pandas"])
def test_datetime_unrelated_object_unchanged(table_check, backend):
    if backend == "polars":
        df = pl.DataFrame({"datetime": [10]})
    else:
        df = pd.DataFrame(
            {
                "datetime": pd.Series(
                    [datetime(2024, 1, 2, 14, 35), 10, date(2024, 1, 2)],
                    dtype=object,
                )
            }
        )

    result = TypTable(df).fmt_datetime(pattern="Datetime: {x}").to_typst()

    assert "[10]" in result
    assert "[Datetime: 10]" not in result
    if backend == "pandas":
        assert "[Datetime: 2024-01-02 14:35:00]" in result
        assert r"[2024\-01\-02]" in result
        assert "[Datetime: 2024-01-02]" not in result
    else:
        assert "Datetime:" not in result
    assert len(table_check(result)) == 0


@pytest.mark.parametrize(
    ("value", "match"),
    [
        ("not-a-datetime", "Invalid isoformat string"),
        ("2024-01-02 25:00:00", "hour must be"),
    ],
    ids=["not-a-datetime", "invalid-hour"],
)
def test_datetime_invalid_string_raises(value, match):
    df = pl.DataFrame({"datetime": [value]})

    table = TypTable(df).fmt_datetime()

    with pytest.raises(ValueError, match=match):
        table.to_typst()


@pytest.mark.parametrize("values", [[date(2000, 1, 1)], [10]], ids=["date", "unrelated"])
def test_date_invalid_style(values):
    df = pl.DataFrame({"date": values})

    table = TypTable(df).fmt_date(date_style="invalid_style")  # type: ignore [bad-argument-type]

    with pytest.raises(ValueError, match="date_style must be one of"):
        table.to_typst()


def test_get_date_format_rejects_computed_style():
    with pytest.raises(ValueError, match="computed"):
        _datetime.get_date_format("year_week")


@pytest.mark.parametrize("values", [[time(12, 0, 0)], [10]], ids=["time", "unrelated"])
def test_time_invalid_style(values):
    df = pl.DataFrame({"time": values})

    table = TypTable(df).fmt_time(time_style="invalid_style")  # type: ignore [bad-argument-type]

    with pytest.raises(ValueError, match="time_style must be one of"):
        table.to_typst()


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"date_style": "invalid_style"}, "date_style must be one of"),
        ({"time_style": "invalid_style"}, "time_style must be one of"),
    ],
    ids=["date-style", "time-style"],
)
@pytest.mark.parametrize(
    "values",
    [[datetime(2024, 1, 2, 14, 35)], [10]],
    ids=["datetime", "unrelated"],
)
def test_datetime_invalid_style(values, kwargs, match):
    df = pl.DataFrame({"datetime": values})

    table = TypTable(df).fmt_datetime(**kwargs)  # type: ignore [bad-argument-type]

    with pytest.raises(ValueError, match=match):
        table.to_typst()


def test_table_locale_preserves_date_time_formatting(table_check):
    df = pl.DataFrame(
        {
            "date": [date(2024, 1, 2)],
            "time": [time(14, 35, 0)],
            "datetime": [datetime(2024, 1, 2, 14, 35, 0)],
        }
    )

    baseline_table = TypTable(df)
    baseline = (
        baseline_table.fmt_date(columns="date")
        .fmt_time(columns="time")
        .fmt_datetime(columns="datetime")
        .to_typst()
    )

    localized_table = TypTable(df, locale="de-DE")
    localized = (
        localized_table.fmt_date(columns="date")
        .fmt_time(columns="time")
        .fmt_datetime(columns="datetime")
        .to_typst()
    )

    assert localized == baseline
    assert "[2024-01-02]" in localized
    assert "[14:35:00]" in localized
    assert "[2024-01-02 14:35:00]" in localized
    assert len(table_check(localized)) == 0

"""Tests for URL and email formatting with fmt_url and fmt_email."""

import pandas as pd
import polars as pl
import pytest
from inline_snapshot import external

from typ_tables import Typst, TypTable


def test_fmt_url_default_links(table_check) -> None:
    df = pl.DataFrame(
        {
            "website": [
                "https://example.com",
                "  HTTPS://example.org/path?q=1&b=2  ",
                None,
            ],
            "count": [1, 2, 3],
        }
    )

    result = TypTable(df).fmt_url(columns="website").to_typst()

    assert result == external("uuid:default-url.typ")
    assert len(table_check(result)) == 0


def test_fmt_url_static_label(table_check) -> None:
    df = pl.DataFrame({"website": ["https://example.com", "https://example.org"]})

    result = TypTable(df).fmt_url(columns="website", label="Open").to_typst()

    assert result == external("uuid:static-label-url.typ")
    assert len(table_check(result)) == 0


def test_fmt_url_callable_label_receives_stripped_url(table_check) -> None:
    df = pl.DataFrame({"website": ["  https://example.com/a  ", "HTTPS://example.org/b"]})

    result = (
        TypTable(df)
        .fmt_url(columns="website", label=lambda url: url.split("://", 1)[-1])
        .to_typst()
    )

    assert result == external("uuid:callable-label-url.typ")
    assert len(table_check(result)) == 0


def test_fmt_url_markdown_links(table_check) -> None:
    df = pl.DataFrame(
        {
            "website": [
                "[Posit](https://posit.co)",
                "  [Example](https://example.com/path)  ",
                "https://example.org",
            ]
        }
    )

    result = TypTable(df).fmt_url(columns="website", label="Ignored").to_typst()

    assert result == external("uuid:markdown-url.typ")
    assert len(table_check(result)) == 0


def test_fmt_url_escapes_destination_and_label(table_check) -> None:
    df = pl.DataFrame(
        {
            "website": [
                'https://example.com/search?q="quoted"&path=\\docs',
                "https://example.com/?q=a\nb",
            ]
        }
    )

    result = TypTable(df).fmt_url(columns="website", label="Open [link] #1 @user").to_typst()

    assert result == external("uuid:escaped-url.typ")
    assert len(table_check(result)) == 0


def test_fmt_url_raw_typst_label(table_check) -> None:
    df = pl.DataFrame({"website": ["https://example.com"]})

    result = (
        TypTable(df).fmt_url(columns="website", label=lambda _: Typst("#strong[Open]")).to_typst()
    )

    assert result == external("uuid:raw-label-url.typ")
    assert len(table_check(result)) == 0


def test_fmt_url_leaves_missing_and_blank_values_unchanged(table_check) -> None:
    df = pl.DataFrame({"website": ["https://example.com", "", "   ", None]})

    result = TypTable(df).fmt_url(columns="website").to_typst()

    assert result == external("uuid:blank-url.typ")
    assert len(table_check(result)) == 0


def test_fmt_url_leaves_non_strings_unchanged(table_check) -> None:
    df = pl.DataFrame({"website": ["https://example.com", None], "count": [12, 34]})

    result = TypTable(df).fmt_url(columns=["website", "count"]).to_typst()

    assert result == external("uuid:non-string-url.typ")
    assert len(table_check(result)) == 0


def test_fmt_url_leaves_non_strings_unchanged_in_pandas_object_column(table_check) -> None:
    df = pd.DataFrame({"value": pd.Series(["https://example.com", 10, None], dtype=object)})

    result = TypTable(df).fmt_url(columns="value").to_typst()

    assert '#link("https://example.com")[' in result
    assert "[10]" in result
    assert result.count("[]") == 1
    assert len(table_check(result)) == 0


def test_fmt_url_rows_only_formats_selected_rows(table_check) -> None:
    df = pl.DataFrame({"website": ["https://example.com", "https://example.org"]})

    result = TypTable(df).fmt_url(columns="website", rows=[0]).to_typst()

    assert '#link("https://example.com")[' in result
    assert '#link("https://example.org")' not in result
    assert result.count("#link") == 1
    assert len(table_check(result)) == 0


def test_fmt_email_default_display(table_check) -> None:
    df = pl.DataFrame(
        {
            "contact": [
                "someone@example.com",
                "  other@example.org  ",
                None,
            ],
            "count": [1, 2, 3],
        }
    )

    result = TypTable(df).fmt_email(columns="contact").to_typst()

    assert result == external("uuid:default-email.typ")
    assert len(table_check(result)) == 0


def test_fmt_email_static_display_name(table_check) -> None:
    df = pl.DataFrame({"contact": ["someone@example.com"]})

    result = TypTable(df).fmt_email(columns="contact", display_name="Email us").to_typst()

    assert result == external("uuid:static-email.typ")
    assert len(table_check(result)) == 0


def test_fmt_email_callable_display_name_receives_stripped_email(table_check) -> None:
    df = pl.DataFrame({"contact": ["  someone@example.com  ", "other@example.org"]})

    result = (
        TypTable(df)
        .fmt_email(columns="contact", display_name=lambda email: email.split("@", 1)[0])
        .to_typst()
    )

    assert result == external("uuid:callable-email.typ")
    assert len(table_check(result)) == 0


def test_fmt_email_raw_typst_display_name(table_check) -> None:
    df = pl.DataFrame({"contact": ["someone@example.com"]})

    result = (
        TypTable(df).fmt_email(columns="contact", display_name=Typst("#strong[Email]")).to_typst()
    )

    assert result == external("uuid:raw-email.typ")
    assert len(table_check(result)) == 0


def test_fmt_email_escapes_destination_and_display_name(table_check) -> None:
    df = pl.DataFrame({"contact": ['someone"bad\\name@example.com']})

    result = TypTable(df).fmt_email(columns="contact", display_name="Mail [us] #1 @home").to_typst()

    assert result == external("uuid:escaped-email.typ")
    assert len(table_check(result)) == 0


def test_fmt_email_leaves_missing_blank_and_non_strings_unchanged(table_check) -> None:
    df = pl.DataFrame(
        {
            "contact": ["someone@example.com", "", "   ", None],
            "count": [12, 34, 56, 78],
        }
    )

    result = TypTable(df).fmt_email(columns=["contact", "count"]).to_typst()

    assert result == external("uuid:unformatted-email.typ")
    assert len(table_check(result)) == 0


@pytest.mark.parametrize("formatter_name", ["fmt_url", "fmt_email"])
def test_link_formatters_match_across_backends(table_check, formatter_name) -> None:
    data = {"value": ["https://example.com", "  someone@example.org  ", None]}
    method_name = "fmt_url" if formatter_name == "fmt_url" else "fmt_email"

    polars_table = TypTable(pl.DataFrame(data))
    pandas_table = TypTable(pd.DataFrame(data))
    polars_result = getattr(polars_table, method_name)(columns="value").to_typst()
    pandas_result = getattr(pandas_table, method_name)(columns="value").to_typst()

    assert pandas_result == polars_result
    assert len(table_check(polars_result)) == 0
    assert len(table_check(pandas_result)) == 0

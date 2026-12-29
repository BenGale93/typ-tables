# TypTable Full API

`TypTable` is the main builder for turning DataFrame-like data into Typst table
markup. After construction, its methods configure the table by adding labels,
formatting rules, styling rules, column operations, and table-level options.

Most public methods return the current table instance (`Self`). This makes the
API fluent: each call updates the table configuration and passes the same object
to the next call. Call `to_typst()` at the end when you want the rendered Typst
string.

```python
from typ_tables import TypTable, locators, style

typst = (
    TypTable(df, rowname_col="name")
    .tab_header("Sales by Product", subtitle="2026")
    .fmt_currency(columns="revenue", currency="USD")
    .tab_style(
        locator=locators.LocBody(columns="revenue"),
        cell=style.CellStyle(align="right"),
    )
    .to_typst()
)
```

## DataFrame Inputs

`TypTable` accepts eager DataFrame-like objects supported by Narwhals, such as
Polars, pandas, or PyArrow tables. Use `DataFrameLike` to annotate helper
functions that pass a DataFrame to `TypTable`:

```python
from typ_tables import DataFrameLike


def render_table(df: DataFrameLike) -> str:
    return TypTable(df).to_typst()
```

::: typ_tables.ttypes.DataFrameLike

## Row Stubs and Row Groups

Use `rowname_col=` to move one or more source columns into the stub on the left
of the table. Pass a list to create multiple stub columns; they stay together
in the order supplied.

```python
table = TypTable(
    df,
    rowname_col=["category", "product"],
    groupname_col="region",
).tab_stubhead("Item")
```

`groupname_col=` groups rows into labelled sections and requires at least one
stub column. With multiple stub columns, `tab_stubhead()` renders one header
cell spanning all stub columns, and group or grand summary labels also span all
stub columns. Column selectors such as `LocStub(columns=...)` resolve against
source column names like other selectors, while the rendered stub order follows
the list supplied to `rowname_col=`.

Styling follows the same structure: `LocStub()` selects cells in every stub
column, `LocStub(columns=...)` narrows selection to specific stub columns, and
`LocBody()` skips all stub columns. Hiding every stub column with `cols_hide()`
removes the stub and its header cleanly.

## Table Creation and Rendering

::: typ_tables.TypTable
    options:
      members:
        - __init__
        - to_typst

## Modifying the Table

::: typ_tables.TypTable.tab_header

::: typ_tables.TypTable.tab_figure

::: typ_tables.TypTable.tab_stubhead

::: typ_tables.TypTable.tab_spanner

::: typ_tables.TypTable.tab_spanner_delim

::: typ_tables.TypTable.tab_spanner_label_with

::: typ_tables.TypTable.tab_footer

::: typ_tables.TypTable.summary_rows

::: typ_tables.TypTable.grand_summary_rows

## Styling the Table

::: typ_tables.TypTable.tab_style

## Data Colouring

::: typ_tables.TypTable.data_color

## Formatting Cell Contents

::: typ_tables.TypTable.sub_missing

::: typ_tables.TypTable.fmt

::: typ_tables.TypTable.fmt_number

::: typ_tables.TypTable.fmt_integer

::: typ_tables.TypTable.fmt_fraction

::: typ_tables.TypTable.fmt_percentage

::: typ_tables.TypTable.fmt_scientific

::: typ_tables.TypTable.fmt_engineering

::: typ_tables.TypTable.fmt_currency

::: typ_tables.TypTable.fmt_date

::: typ_tables.TypTable.fmt_time

::: typ_tables.TypTable.fmt_datetime

::: typ_tables.TypTable.fmt_tf

::: typ_tables.TypTable.fmt_bytes

::: typ_tables.TypTable.fmt_url

::: typ_tables.TypTable.fmt_email

## Locales

Locale conventions can be set for the whole table with
`TypTable(df, locale="de-DE")` or `tab_options(locale="de-DE")`, and overridden
for a single formatting call with `locale=`. Locale identifiers are matched
case-insensitively and accept `_` in place of `-`, for example `"en_gb"`.

Locale defaults affect `fmt_number`, `fmt_integer`, `fmt_fraction`,
`fmt_percentage`, `fmt_scientific`, `fmt_engineering`, `fmt_currency`, and
`fmt_bytes`. They control decimal and grouping marks, grouping widths and
thresholds, percentage and currency placement and spacing, accounting negatives,
scientific exponent symbols, and byte decimal and grouping marks. Date and time
localization is not covered yet.

Explicit formatter arguments take precedence over the locale, and a per-call
`locale=` takes precedence over the table-level locale:

```python
typst = (
    TypTable(df, locale="de-DE")
    .fmt_number(columns="revenue", decimals=2)
    .fmt_integer(columns="units", locale="en-IN")
    .to_typst()
)
```

Without a locale, formatting keeps the existing defaults exactly and the host
OS locale is never read. Omitting `locale=` in `tab_options()` preserves the
current table locale; passing `locale=None` clears it. Omitting
`column_labels_hidden` preserves its current setting.

### Digit grouping thresholds

`min_sep_threshold=` delays digit grouping until the integer part has at least
`min_sep_threshold + 3` digits. The default is `1`, or the active locale's
minimum grouping digits when a locale is configured, and an explicit value
overrides the locale:

```python
TypTable(df).fmt_number(columns="n", min_sep_threshold=2)
# 1234 -> 1234
# 12345 -> 12,345
```

## Modifying Columns

::: typ_tables.TypTable.cols_align

::: typ_tables.TypTable.cols_hide

::: typ_tables.TypTable.cols_label

::: typ_tables.TypTable.cols_label_with

## Table Options

::: typ_tables.TypTable.set_table_inset

::: typ_tables.TypTable.set_table_stroke

::: typ_tables.TypTable.set_gutter

::: typ_tables.TypTable.clear_defaults

::: typ_tables.TypTable.with_id

::: typ_tables.TypTable.tab_options

## Pipeline

::: typ_tables.TypTable.pipe

---
name: typ-tables
description: Use when creating, formatting, styling, or troubleshooting Typst tables with the Python typ-tables library, including TypTable workflows, column and row selectors, locators, formatting methods, raw Typst labels, and generated Typst output.
---

# typ-tables

Use `typ-tables` to turn DataFrame-like data into Typst table markup. The
library is builder-oriented: create a `TypTable`, chain configuration methods,
then call `to_typst()` to get a Typst string.

## Basic Workflow

```python
import polars as pl

from typ_tables import TypTable

df = pl.DataFrame(
    {
        "product": ["Apples", "Bananas", "Pears"],
        "revenue": [1200.5, 950.0, 1432.25],
        "margin": [0.42, 0.38, 0.45],
        "units": [105, 98, 121],
    }
)

typst = (
    TypTable(df, rowname_col="product")
    .tab_header("Sales by Product", subtitle="2026")
    .tab_stubhead("Product")
    .cols_label(revenue="Revenue", margin="Margin", units="Units")
    .fmt_currency(columns="revenue", currency="USD")
    .fmt_percentage(columns="margin", decimals=1)
    .fmt_integer(columns="units")
    .to_typst()
)
```

Write the resulting string to a `.typ` file and include it from Typst:

```typst
#include "table.typ"
```

## Imports

Use the public API unless repository code or docs show a need for internals:

```python
import narwhals as nw
from narwhals import selectors as ncs

from typ_tables import Sides, TypTable, Typst, locators, style
```

`TypTable` accepts eager DataFrame-like objects supported by Narwhals, such as
Polars or pandas. Use the public `DataFrameLike` protocol from `typ_tables` to
type-hint helper functions that accept the same inputs. Use `rowname_col=` for
row labels; it accepts one column name or an ordered list of column names for
multiple stub columns. Use `groupname_col=` only when `rowname_col=` is also
supplied.

## Column And Row Selection

Many methods accept `columns=` and some accept `rows=`.

- Columns can be selected by source column name, integer position, list, or
  Narwhals selector such as `ncs.numeric()`.
- Rows can be selected by integer position, list of positions, boolean mask
  (one entry per row, without mixing booleans and integer positions; scalar
  booleans are not accepted), or Narwhals expression such as
  `nw.col("margin") > 0.4`.
- Selectors use source column names, not labels produced by `cols_label()`.
- Row expressions are evaluated against the original data before display
  formatting.

```python
table = (
    TypTable(df, rowname_col="product")
    .fmt_number(columns=ncs.numeric(), decimals=2)
    .fmt_number(columns="revenue", rows=nw.col("margin") > 0.4, decimals=0)
)
```

## Formatting Values

Prefer the specialized `fmt_*` method for the data type:

- `fmt_number()`, `fmt_integer()`, `fmt_percentage()`
- `fmt_fraction(accuracy="low")` for mixed fractions such as `"2 1/2"`.
  `accuracy` can be `"low"`, `"med"`, `"high"`, or a positive integer fixed
  denominator; `simplify=False` keeps fixed denominators unreduced, and
  `layout="diagonal"` uses Typst superscript/subscript markup. It accepts
  `use_seps`, `min_sep_threshold`, `sep_mark`, `pattern`, and `locale`.
- `fmt_currency(currency="USD")` defaults to the currency exponent (zero if undefined).
  Override with `decimals`, or use `use_subunits=False` for whole units.
- `fmt_scientific()`, `fmt_engineering()`, `fmt_bytes()`
- `n_sigfig=` takes precedence over `decimals=` and `drop_trailing_zeros=`;
  trailing zeros that are significant digits are kept.
- Numeric formatters with digit grouping accept `min_sep_threshold=` to delay
  grouping until the integer part has at least `min_sep_threshold + 3` digits
  (default `1`, so grouping starts at `1,000`; with a locale, defaults to the
  locale's minimum grouping digits unless overridden). For example,
  `min_sep_threshold=2` leaves `1234` ungrouped and formats `12345` as
  `12,345`; `min_sep_threshold=3` groups from `123456`.
- `fmt_number()`, `fmt_integer()`, `fmt_fraction()`, `fmt_percentage()`,
  `fmt_scientific()`, `fmt_engineering()`, `fmt_currency()`, and `fmt_bytes()`
  accept `locale=` for a per-call locale override.
- `fmt_date()`, `fmt_time()`, `fmt_datetime()`
- `fmt_url(label=...)` and `fmt_email(display_name=...)` turn string values into
  Typst `#link()` cells. Labels/display names can be static strings or callables
  receiving the stripped value; `fmt_url()` also parses `[label](url)` values.
  Missing, blank, and non-string values are left unchanged. Link destinations and
  labels are escaped unless a label is raw `Typst`. Use `tab_style()` for colour
  or underline styling rather than formatter arguments.
- `fmt_tf()` for booleans
- Formatters leave values of incompatible types unchanged and do not apply
  `pattern=` to them: numeric formatters leave booleans as `True`/`False`,
  `fmt_tf()` leaves non-booleans unchanged, and date/time formatters leave
  unrelated object types unchanged.
- `fmt(f_string="{}")` for simple custom f-string formatting; the format string
  uses Narwhals/Polars `{}` placeholders (unlike the `pattern="{x}"` argument of
  the `fmt_*` methods)
- `sub_missing(missing_text="")` for missing-value replacement

Apply formatting before or after labels and styles as convenient; the builder
stores rules and renders them at `to_typst()`.

## Locales

Set a table-level locale with `TypTable(df, locale="de-DE")` or
`tab_options(locale="de-DE")`, and override it on individual formatting calls:

```python
table = (
    TypTable(df, locale="de-DE")
    .fmt_number(columns="revenue", decimals=2)
    .fmt_integer(columns="units", locale="en-IN")
)
```

- Locale identifiers are case-insensitive, accept `_` in place of `-`, and
  support BCP 47 tags plus common aliases such as `en`, `de`, and `fr`.
- Supported formatting methods are `fmt_number`, `fmt_integer`, `fmt_fraction`,
  `fmt_percentage`, `fmt_scientific`, `fmt_engineering`, `fmt_currency`, and
  `fmt_bytes`. Locale data controls decimal/grouping marks, grouping widths and
  thresholds, percentage/currency placement and spacing, accounting negatives,
  scientific exponent symbols, and byte decimal/grouping marks.
- Precedence: explicit formatter arguments win over the per-call `locale=`,
  which wins over the table-level locale, which wins over existing defaults.
- `tab_options(locale=...)` can be called before or after `fmt_*` methods.
  Omitting `locale=` preserves the current locale; passing `locale=None` clears it.
- With no locale configured, output is unchanged and the host OS locale is
  never read. Date and time formatting does not yet use locale conventions.
- Invalid locale identifiers raise `ValueError` immediately.

## Summary Rows

Use `summary_rows()` to add aggregate rows per row group and
`grand_summary_rows()` to add aggregate rows over the whole table. Both take a
mapping from row labels to Narwhals aggregate expressions. `summary_rows()`
requires `groupname_col=`; `grand_summary_rows()` works with or without groups.

```python
import narwhals as nw

table = (
    TypTable(df, rowname_col="product", groupname_col="category")
    .fmt_currency(columns="revenue", currency="USD")
    .summary_rows(
        fns={"Total": nw.col("units", "revenue").sum()},
        groups=["Computing"],
    )
    .grand_summary_rows(
        fns={
            "Grand Total": nw.col("units", "revenue").sum(),
            "Average": nw.col("units", "revenue").mean(),
        }
    )
)
```

Summary values are computed from the source data before formatting and inherit
the table's column formatters for matching columns; formatter row selectors are
ignored for summary rows. Columns not produced by an expression, or whose
aggregate is missing, render as `missing_text=` (default `"—"`), which takes
precedence over `sub_missing()`. `groups=` accepts original group key values
(not just strings); `None` selects every group, `[None]` selects a missing-key
group, and unknown keys are ignored. Strings and bytes are scalar group keys, but
tuple-valued keys must be wrapped in a list: `groups=[("North", 2024)]` selects
that single tuple key, while `groups=("North", 2024)` selects two separate keys.
Both methods accept `side="top"` or
`side="bottom"` (default). When no `rowname_col=` is set, grand summaries add
an unlabelled stub column for their labels. Missing group keys render as an
empty group heading placed after groups with values, and their rows remain in
the table across all backends.

## Labels, Headers, Footers, And Spanners

Common table structure methods:

- `tab_header(title, subtitle=None)` for title/subtitle.
- `tab_figure(caption=...)` to wrap the table in a Typst figure.
- `with_id("label")` to add an id to the figure.
- `tab_footer(note)` to append footer notes.
- `tab_stubhead(label)` to label the row-label stub column(s). With multiple
  stub columns, the header cell spans all stub columns.
- `cols_label({...}, **kwargs)` to set display labels.
- `cols_label_with(fn, columns=None)` to relabel selected columns. `fn` receives each column's current label (the label set by `cols_label()`, or the source name if unset); raw `Typst` labels are left unchanged.
- `cols_hide(columns)` to omit columns from output while keeping them usable in selectors.
- `cols_align(align, columns=None)` for column label and body alignment.
- `cols_move(columns, after="column_name")` to reorder visible table columns.
- `tab_spanner(label, columns=[...], id_=...)` for grouped column headers.
- `tab_spanner(label, spanners=[...])` to build a higher-level spanner.
- `tab_spanner_delim(delim=".")` to derive spanners from delimited column names.
- `tab_spanner_label_with(fn, spanners=None, levels=None)` to relabel existing
  spanners while keeping their IDs and spanning columns unchanged.

Set `gather=False` on `tab_spanner()` when preserving column order matters.
Set `id_` when duplicate spanner labels are needed or later spanner references
must be unambiguous. `tab_spanner_delim()` keeps a spanner label as its ID when
free and otherwise appends a numeric suffix (`label-1`, `label-2`, ...); use
those IDs with `LocSpanner(spanner_ids=[...])`.

## Styling

Use `tab_style(locator=..., text=..., cell=...)`. Locators choose the table
region; `TextStyle` affects rendered content and `CellStyle` affects the table
cell container.

```python
table = (
    TypTable(df, rowname_col="product")
    .tab_style(
        locator=locators.LocBody(columns=ncs.numeric()),
        cell=style.CellStyle(align="right"),
    )
    .tab_style(
        locator=locators.LocBody(rows=nw.col("margin") > 0.4),
        text=style.TextStyle(weight="bold"),
        cell=style.CellStyle(fill="rgb(240, 248, 255)"),
    )
)
```

Useful locators:

- `LocHeader()` for title/subtitle.
- `LocColumnLabels(columns=None)` for column labels.
- `LocBody(columns=None, rows=None)` for data cells; stub columns are excluded.
- `LocStub(rows=None, columns=None)` for row labels in all stub columns, or in
  selected stub columns via `columns=`.
- `LocStubhead()` for the stub head.
- `LocRowGroup(group=None)` for row-group labels.
- `LocSummary(groups=None, columns=None, rows=None)` for group summary values.
- `LocSummaryStub(groups=None, rows=None)` for group summary labels.
- `LocGrandSummary(columns=None, rows=None)` for grand summary values.
- `LocGrandSummaryStub(rows=None)` for grand summary labels.
- `LocSpanner(spanner_ids=None)` for spanner cells.
- `LocFooter()` for footer notes.

Style values are Typst-compatible strings, for example `"right"`,
`"rgb(240, 248, 255)"`, `"0.6pt + gray"`, or `"10pt"`. For body and stub
locators, style fields can also be lists or Narwhals expressions. Single-region
locators, such as `LocHeader()` and `LocStubhead()`, need scalar style values.

Use `Sides(...)` for side-specific inset or stroke values:

```python
table = (
    TypTable(df)
    .set_table_inset(Sides(x="8pt", y="4pt"))
    .tab_style(
        locator=locators.LocHeader(),
        cell=style.CellStyle(stroke=Sides(bottom="0.8pt + black")),
    )
)
```

## Data Colouring

Use `data_color(columns=None, rows=None, *, palette=None, domain=None,
reverse=False, missing_fill=None, autocolor_text=True)` to map body cell
values to background fills. Stub columns, row groups, summaries, headers, and
footers are never coloured.

- Numeric columns, including integers, floats, `Decimal`, and booleans, use a
  continuous gradient. Booleans map `False` to the low end and `True` to the
  high end.
- String, categorical, `Enum`, date, time, and datetime columns map each
  category to a colour. Ordered categoricals and `Enum` columns use declared
  order, dates and times sort by value, and strings use first-appearance order.
- `domain=` provides a shared `(low, high)` numeric scale or a list of category
  values in the desired order. Values outside the domain are treated as
  missing.
- `palette=` accepts a built-in name (`blues` default, `greens`, `greys`,
  `reds`, `purples`, `red-blue`, `blue-red`, `category`, `set1`, `dark2`) or a
  list of at least two colour stops. Both `palette=` and `missing_fill=` accept
  `#rgb`, `#rrggbb`, `#rrggbbaa`, `rgb(r, g, b)`, and `rgb(r, g, b, a)` with
  0-255 channels. Generated fills use Typst-valid `rgb("#...")` syntax.
- Missing values and out-of-domain values are unstyled by default. Set
  `missing_fill=` to colour them.
- `autocolor_text=True` adds black or white text based on contrast with the
  generated fill, compositing translucent fills over white. Set
  `autocolor_text=False` to leave text fills unchanged.
- Call order matters with `tab_style()`. Later calls win for each property they
  set. A `data_color()` call after `tab_style()` overrides the fill and its
  contrast text fill. A `tab_style()` call after `data_color()` can override
  the fill while keeping the contrast text based on the original fill. When
  `missing_fill=` is omitted, missing cells are not touched, so earlier fills
  and text styles on those cells are retained across later `data_color()` calls.

```python
table = (
    TypTable(df, rowname_col="product")
    .data_color(
        columns="revenue",
        palette="blues",
        domain=(0, 2000),
        missing_fill="#cccccc",
    )
    .to_typst()
)
```

## Raw Typst

Plain strings are escaped. Wrap trusted Typst markup in `Typst` when you want
the markup to pass through:

```python
table = (
    TypTable(df)
    .tab_header(Typst("#strong[Quarterly Results]"))
    .tab_figure(caption=Typst("[#emph[Source:] internal reporting]"))
    .cols_label(revenue=Typst("Revenue #text(size: 0.75em)[USD]"))
)
```

Use `Typst` only for trusted, valid Typst. Invalid raw markup will be emitted as
is and can break Typst compilation.

## Table Options

Use table options for global layout defaults:

```python
table = (
    TypTable(df)
    .set_table_stroke("0.6pt + gray")
    .set_table_inset("3pt")
    .set_gutter(row_gutter="3pt", column_gutter="10pt")
    .tab_options(column_labels_hidden=False)
)
```

Call `clear_defaults()` before applying custom table options when the desired
output should start from Typst's baseline table styling instead of typ-tables'
defaults.

## Debugging And Validation

- Check generated output with `to_typst()` first; it returns a plain string.
- If Typst compilation fails, inspect any `Typst(...)` raw markup and Typst
  strings used in styles, strokes, labels, captions, or patterns.
- If a selector misses a column, use the original DataFrame column name rather
  than the rendered label.
- If row-group output is needed, construct `TypTable(df, rowname_col=..., groupname_col=...)`.

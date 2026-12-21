# Locator API

Locators describe which part of a table a style rule should target. Pass a
locator to `TypTable.tab_style` with a text style, cell style, or both:

```python
from narwhals import selectors as ncs

from typ_tables import TypTable, locators, style

table = TypTable(df).tab_style(
    locator=locators.LocBody(columns=ncs.numeric()),
    cell=style.CellStyle(align="right"),
)
```

Some locators select a single table region and need no arguments, such as
`LocHeader` or `LocStubhead`. Others can be narrowed to specific columns, rows,
or row groups. Column-based locators use `ColumnSelector`; row-based locators
use `RowSelector`.

`LocStub` targets every stub column by default and accepts `columns=` to select
particular stub columns by source name or selector. `LocBody` excludes all stub
columns, even when multiple stub columns are configured.

Summary rows have dedicated locators: `LocSummary` and `LocSummaryStub` for
group summaries, and `LocGrandSummary` and `LocGrandSummaryStub` for grand
summaries. Their `rows=` argument uses `SummaryRowSelector`, accepting summary
row labels or zero-based positions. Positions follow rendered order, with top
rows before bottom rows. Group summary locators also accept `groups=`; keys are
matched using their original values (so `1` and `"1"` remain distinct), `None`
selects all groups, and `[None]` selects a group whose key is missing. Row
groups with missing keys render as an empty heading placed after groups with
values.

Strings and bytes are treated as scalar group keys, but tuple-valued keys must be
wrapped in a list. For example, `groups=[("North", 2024)]` selects that single
tuple key, while `groups=("North", 2024)` selects the two separate keys `"North"`
and `2024`.

## Selectors

::: typ_tables.ColumnSelector

::: typ_tables.RowSelector

::: typ_tables.SummaryRowSelector

## Locators

::: typ_tables.locators
    options:
      show_bases: false

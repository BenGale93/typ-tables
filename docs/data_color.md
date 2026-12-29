# Data Colouring

`TypTable.data_color()` maps body cell values to background colours. By default
it also chooses black or white text for contrast against each generated fill.

Only body data cells are coloured. Stub columns, row-group rows, summary rows,
headers, and footers are never targeted.

```python
import polars as pl

from typ_tables import TypTable

df = pl.DataFrame(
    {
        "product": ["Apples", "Bananas", "Pears"],
        "revenue": [1200.5, 950.0, 1432.25],
        "region": ["North", "South", "North"],
    }
)

typst = TypTable(df, rowname_col="product").data_color(columns="revenue").to_typst()
```

The generated markup uses Typst-valid `rgb(...)` paints. For example, the
apples cell renders as `#table.cell(fill: rgb("#65aad4"))[#text(fill: rgb("#000000"))[1200.5]]`.

![Data colouring with numeric and categorical scales](./images/data_color.png)

Use `columns=` and `rows=` to limit the cells that receive fills. The selected
rows also define the inferred domain. An empty row selection is a no-op.

## Numeric Scales

Numeric columns, including integers, floats, `Decimal`, and booleans, use a
continuous gradient. Booleans map `False` to the low end and `True` to the high
end. When `domain=` is omitted, each column infers its domain from the minimum
and maximum finite values in the selected rows.

```python
from decimal import Decimal

import polars as pl

from typ_tables import TypTable

flags = pl.DataFrame(
    {
        "flag": [True, False],
        "rate": [Decimal("1.5"), Decimal("2.5")],
    }
)

typst = TypTable(flags).data_color(columns=["flag", "rate"]).to_typst()
```

Pass a `(low, high)` tuple to share an explicit numeric domain across columns.
The bounds are inclusive, must be finite and non-boolean, and cannot have
`low > high`. A constant domain with `low == high` uses the palette midpoint.

```python
TypTable(df).data_color(
    columns="revenue",
    palette=["#f7fbff", "#08306b"],
    domain=(0, 2000),
    reverse=True,
)
```

Finite values outside an explicit domain are treated as missing. Positive and
negative infinities clamp to the high and low bounds. Set `reverse=True` to
flip the palette stops before mapping.

## Categorical Mapping

String, categorical, `Enum`, date, time, and datetime columns are treated as
categories. Each category takes its own colour from the palette.

When `domain=` is omitted, inference follows the column type:

- Ordered categoricals and `Enum` columns use their declared category order,
  including unused levels.
- Date, time, and datetime columns sort categories by value.
- Strings and unordered categoricals use first-appearance order in the table,
  regardless of the order of the row selector.

Pass a list to `domain=` to control the category order explicitly. Values that
are not in the list, including values of a different type, are treated as
missing.

```python
import polars as pl

from typ_tables import TypTable

sizes = pl.DataFrame(
    {"size": ["m", "s", "l"]},
    schema={"size": pl.Enum(["s", "m", "l"])},
)

typst = (
    TypTable(sizes)
    .data_color(
        columns="size",
        palette=["#e41a1c", "#377eb8", "#4daf4a"],
        domain=["s", "m", "l"],
    )
    .to_typst()
)
```

When there are fewer categories than palette stops, the palette is truncated
to the number of categories. When there are more categories than stops, colours
are interpolated across the whole palette.

## Palettes and Colour Syntax

The default palette is `"blues"`. Built-in palettes are `"blues"`, `"greens"`,
`"greys"`, `"reds"`, `"purples"`, `"red-blue"`, `"blue-red"`, `"category"`,
`"set1"`, and `"dark2"`. Palette names are case-sensitive.

A custom palette is a list of at least two colour strings. Palette stops and
`missing_fill=` accept the same colour syntax:

- `#rgb`
- `#rrggbb`
- `#rrggbbaa`
- `rgb(r, g, b)`
- `rgb(r, g, b, a)`

Integer channels in `rgb(...)` must be in the range 0-255. Hex parsing is
case-insensitive. Translucent colours keep their alpha channel in the generated
Typst paint, for example `rgb("#00000080")`.

```python
typst = (
    TypTable(df)
    .data_color(
        columns="revenue",
        palette=["#f7fbff", "#00000080"],
    )
    .to_typst()
)
```

## Missing Values

Missing values, including nulls, NaN, and NaT, are unstyled by default. Pass
`missing_fill=` to give them a background colour as well. Out-of-domain finite
numeric values and out-of-domain categories follow the same rule.

```python
import polars as pl

from typ_tables import TypTable

missing_df = pl.DataFrame(
    {"value": [1.0, None, 3.0]},
    schema={"value": pl.Float64},
)

typst = (
    TypTable(missing_df)
    .data_color(
        columns="value",
        palette=["#f7fbff", "#08306b"],
        missing_fill="#cccccc",
    )
    .to_typst()
)
```

The missing cell receives `fill: rgb("#cccccc")`. Without `missing_fill=`, it
keeps no fill from this call.

## Text Contrast

`autocolor_text=True` is the default. It adds a black or white text fill based
on the relative luminance of each generated background. Translucent fills are
composited over white before the contrast choice is made. Set
`autocolor_text=False` to leave text fills unchanged while still applying the
background colours.

```python
typst = (
    TypTable(missing_df)
    .data_color(
        columns="value",
        palette=["#ffffff", "#000000"],
        autocolor_text=False,
    )
    .to_typst()
)
```

## Combining with `tab_style()`

Style rules are merged in call order. A later call wins for each property it
sets.

A `tab_style()` call after `data_color()` can override the background fill. The
contrast text from `data_color()` is still based on its original generated
fill unless the later rule also sets a text fill. A `data_color()` call after
`tab_style()` overrides both the fill and the contrast text fill for the cells
it colours.

`data_color()` only emits rules for cells it actually colours. When
`missing_fill=` is omitted, missing cells are left untouched by that call. If
an earlier `tab_style()` or `data_color()` call styled the cell, that earlier
fill and text style are retained.

```python
typst = (
    TypTable(missing_df)
    .data_color(
        columns="value",
        palette=["#000000", "#000000"],
        missing_fill="#000000",
    )
    .data_color(columns="value", palette=["#ffffff", "#ffffff"])
    .to_typst()
)
```

Here the second call colours the non-missing cells white. The missing cell is
not touched by the second call, so its earlier black fill and white contrast
text remain.

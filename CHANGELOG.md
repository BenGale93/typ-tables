# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## Unreleased

### Added

* `TypTable.data_color()` for applying colour scales to body cells. Numeric
  columns (integers, floats, `Decimal`, booleans) use a continuous gradient;
  string, categorical, date, time, and datetime columns are treated as
  categories, each taking its own colour from the palette. Supports built-in
  palettes or custom colour stop lists, explicit or inferred domains
  (a `(low, high)` tuple for numeric columns, a list of category values for
  categorical columns), reversed scales, constant domains, missing value
  fills, infinity clamping, and boolean columns (False maps to the low end,
  True to the high end). Text fill automatically switches between black and
  white for contrast against the generated cell fill (`autocolor_text=True`
  by default; set `autocolor_text=False` to leave text fills unchanged). Only
  body data cells are coloured; stub columns, row-group rows, summary rows,
  headers, and footers are never targeted.
* Multi-column row stubs: `rowname_col` accepts a single column name or a list
  of column names that stay together at the left in the order supplied.
  `tab_stubhead()` spans all stub columns, summary row labels span all stub
  columns, `LocStub(columns=...)` can style all or selected stub columns,
  `LocBody()` skips all stub columns, and hiding every stub column removes the
  stub and its header. Empty lists, duplicate names, and unknown columns are
  rejected.
* `TypTable.tab_spanner_label_with(fn, spanners=None, levels=None)` for
  relabelling existing spanners with a function, optionally filtered by spanner
  ID, zero-based level, or both. Spanner IDs and spanning columns are unchanged,
  and raw `Typst` labels are skipped.
* `fmt_url()` and `fmt_email()` for rendering URL and email string values as
  Typst `#link()` cells. Both accept static or callable labels/display names,
  escape destinations and labels unless raw `Typst` is supplied, and leave
  missing, blank, and non-string values unchanged. `fmt_url()` also parses
  Markdown-style `[label](url)` values and strips surrounding whitespace.
* `fmt_fraction()` for formatting numeric values as mixed fractions such as
  `"2 1/2"`. It supports `"low"`, `"med"`, and `"high"` accuracy presets or a
  fixed positive denominator with optional GCD simplification, `"inline"` and
  Typst typeset `"diagonal"` layouts, grouping separators (`use_seps`,
  `min_sep_threshold`, `sep_mark`), `pattern`, and locale-aware grouping.
* `DataFrameLike`, a public protocol for annotating helper functions that pass
  DataFrames to `TypTable`.
* Locale support via `TypTable(df, locale=...)` and `tab_options(locale=...)`,
  with per-call `locale=` overrides on `fmt_number`, `fmt_integer`,
  `fmt_percentage`, `fmt_scientific`, `fmt_engineering`, `fmt_currency`, and
  `fmt_bytes`. Locale data controls decimal and grouping marks, grouping widths
  and thresholds, percentage and currency placement/spacing/accounting,
  scientific exponent symbols, and byte decimal/group marks. Explicit formatter
  arguments take precedence over locale values. Without a locale, output is
  unchanged and the host OS locale is never read. Date/time locale conventions
  are not included yet. Omitting `locale=` in `tab_options()` preserves the
  current locale; passing `locale=None` clears a previously set locale.
* `min_sep_threshold=` on `fmt_number`, `fmt_integer`, `fmt_percentage`,
  `fmt_currency`, and `fmt_bytes` to control how many integer digits are needed
  before digit-group separators appear. The default `1` preserves existing
  grouping from four digits; `2` starts grouping at five digits. Values must be
  integers of `1` or more.
* `TypTable.summary_rows()` and `TypTable.grand_summary_rows()` for computed
  per-group and table-wide aggregate rows. Values are computed from the source
  data with Narwhals expressions, inherit column-scoped formatters, and render
  missing columns or missing aggregates as `missing_text` (default `—`).
* `LocSummary`, `LocSummaryStub`, `LocGrandSummary`, and `LocGrandSummaryStub`
  for styling summary rows by original group key, column, row label, or row
  position.

### Changed

* `cols_label_with(fn)` now passes each column's current displayed label to
  `fn` instead of its source column name, matching Great Tables 1.3.0. After
  `cols_label()` sets a label, `cols_label_with()` receives that label, so
  the two methods compose. Labels set as raw `Typst` are left unchanged.
  Source column names and selectors are unaffected. If you relied on
  `cols_label_with()` receiving source names after `cols_label()`, update
  your function accordingly.
* `fmt_currency` defaults to the currency's decimal places (zero when undefined).
  Set `decimals` explicitly to override this default.

### Fixed

* Formatters now leave values of incompatible types unchanged instead of
  raising or mis-formatting them, and do not apply `pattern=` decoration to
  those values. Numeric formatters (`fmt_number`, `fmt_integer`,
  `fmt_fraction`, `fmt_percentage`, `fmt_scientific`, `fmt_engineering`,
  `fmt_currency`, and `fmt_bytes`) leave booleans as `True` or `False`;
  `fmt_tf` leaves non-boolean values unchanged; and `fmt_date`, `fmt_time`,
  and `fmt_datetime` leave unrelated object types unchanged while invalid
  strings and formatter configuration errors still raise.
* Boolean lists passed to `rows=` are now treated as full-table masks instead
  of integer row positions. The mask must have one entry per row; mixing
  booleans with integer positions or passing a scalar boolean raises
  `ValueError`.
* `tab_spanner_delim()` now gives generated spanners unique IDs when a label
  repeats across levels or matches an existing spanner ID. The label remains
  unchanged, and colliding IDs get a deterministic numeric suffix such as
  `sales-1`.
* Numeric formatters now keep all digits of integers above `2**53`, including
  very large positive and negative integers. This covers `fmt_number`,
  `fmt_integer`, `fmt_currency`, compact output, `n_sigfig`, percentage,
  scientific, and engineering formatting, as well as integer and float
  `scale_by` factors.
* Numeric formatting now rounds once from the stored value instead of through
  intermediate floats. This fixes an `OverflowError` for tiny values (including
  subnormal floats) in `fmt_number(n_sigfig=...)`, `fmt_scientific`,
  `fmt_engineering`, compact formatting, and `fmt_bytes`, and removes
  double-rounding differences such as `32.85` with `n_sigfig=3`.
  `fmt_engineering` now applies `decimals` to the mantissa, and `fmt_bytes`
  scales exact byte counts without floating-point division.
* `fmt_date` and `fmt_datetime` with `date_style="year_week"` now render an
  ISO week date using the week-based year (for example `2021-01-01` renders as
  `2020-W53` instead of `2021-W00`).
* `fmt_time` now accepts `datetime` values and ISO strings in `HH:MM`,
  `HH:MM:SS`, and `YYYY-MM-DD HH:MM:SS` form. Strings without an `HH:MM`
  component raise `ValueError`, date-only strings raise an error pointing to
  `fmt_date`, and unrelated value types are left unchanged.
* Numeric formatters now suppress signs and affixes when a value rounds to zero
  (for example, `-0.001` with `decimals=2` renders as `0.00` instead of
  `-0.00`). This applies to negative signs, `force_sign`, currency and
  percentage affixes regardless of placement, and accounting parentheses, while
  `nan`, `inf`, and `-inf` still display their non-finite values.
* `fmt_scientific` and `fmt_engineering` now keep significant trailing zeros
  in the mantissa when `n_sigfig` is set, even with
  `drop_trailing_zeros=True`. `drop_trailing_zeros=True` now only strips
  fractional zeros, preserving integer zeros in the mantissa, and
  `drop_trailing_dec_mark` now behaves like the numeric formatter for both
  methods.
* Numeric formatters now move to the next exponent, suffix, or unit when rounding
  carries past the current scale. For example, `999999` with
  `fmt_number(compact=True, decimals=1)` renders `1.0M` instead of `1,000.0K`,
  `fmt_scientific(999.9, decimals=2)` renders `1.00 x 10^3`, and
  `fmt_bytes(999999, decimals=2)` renders `1 MB`. Negative values keep their
  sign, and the highest suffix or byte unit does not overflow.
* Currency symbols and data now match Great Tables and current ISO 4217 codes:
  `LSL`, `BOB`, `PKR`, `UZS`, and `BGN` symbols were corrected, and the `BYN`,
  `MRU`, `STN`, and `VES` currencies were added.
* `fmt_date` and `fmt_datetime` preset date styles now zero-pad years below 1000
  (for example `0001-02-03`), including `year`, `year.mn.day`, `year_week`, and
  `year_quarter`.
* Nullable, object-string, and categorical pandas missing values no longer leak
  into rendered cells as `<NA>` or `nan`, including after cell formatting, and
  remain replaceable with `sub_missing`.
* `fmt_tf()` now accepts NumPy boolean scalars and pandas nullable boolean
  columns, including `na_val` handling for missing values. Numeric formatters
  normalise NumPy integer and floating scalars instead of stringifying them.
* `TypTable` now type-checks when passed Polars, pandas, and other
  Narwhals-compatible DataFrames under Pyrefly strict mode, without per-call
  suppressions. Runtime behavior is unchanged.
* `fmt_scientific` and `fmt_engineering` now remove the active decimal mark
  (not just `.`) when `drop_trailing_dec_mark=True`.
* Row groups now support missing, empty, and non-string group keys with
  type-preserving group matching. Previously non-string keys could raise a
  `KeyError` and rows with a missing group key were dropped from the rendered
  body. Missing group keys now render consistently across backends as an empty
  group heading placed after groups with values, with all of their rows kept
  in the body.
* Summary expressions using Narwhals column selectors (for example
  `selectors.numeric().sum()`) now resolve against source columns only and no
  longer include the internal row-index column.

## 0.4.0 - 2026-10-17

### Changed

* Added support for Python 3.15.
* Updated development tooling and dependencies.
* Missing values (nulls) now render as empty cells instead of the literal text
  `None`, matching the `sub_missing` default. `sub_missing` can still substitute
  custom text.

### Fixed

* Integer column selectors now resolve against the source data columns, so the
  internal `__row_index` column no longer shifts positions. `columns=0` selects
  the first source column, negative indices still select from the end, and every
  method agrees with `cols_move`.
* `sub_missing` now only substitutes the exact `"nan"` token in string columns
  instead of any value containing `"nan"` as a substring (e.g. `"financial"` or
  `"banana"`). Formatted `NaN` values are still replaced.
* Column-label styles are now resolved against the source data, so dtype-based
  selectors (for example `ncs.numeric()`) keep matching columns after a formatter
  such as `fmt_number` has converted them to strings.
* `fmt_currency(use_subunits=False)` now drops the subunits and rounds to whole
  currency units instead of being silently ignored.
* `fmt_date`/`fmt_datetime` with `date_style="year_quarter"` now render the
  quarter (for example `2026-Q4`) instead of a literal `%q`.
* `fmt_number(decimals=0, drop_trailing_zeros=True)` no longer strips zeros from
  the integer part, so `100` renders as `100` rather than `1` and `1000` as
  `1,000` rather than `1,`.
* Escaping of formatted values is now robust: values containing unbalanced
  `<typst>`/`</typst>` markers no longer raise `ValueError`, and multiple
  formatted regions in a single value are all preserved instead of only the
  first.
* `cols_align` no longer emits the row-group warning when aligning other columns.
  The warning now only fires when the row-group column is selected explicitly,
  and the default selection skips it.
* Row selectors now accept negative indices (`-1` selects the last row, matching
  column selection) and raise a clear `IndexError` for out-of-range indices
  instead of silently doing nothing.

## 0.3.1 - 2026-06-16

### Fixed

* `clear_defaults` now clears all default styles.

## 0.3.0 - 2026-06-15

### Added

* `with_id` for labelling tables for referencing purposes.
* `column_labels_hidden` in the `tab_options` method. For hiding the header.
* `tab_spanner_delim` for programmatically creating spanners from column names.

## 0.2.0 - 2026-05-30

### Added

* `tab_spanner` method for adding grouped column headers.
* `LocSpanner` for targeting spanners for styling.
* `cols_move` method for moving table columns after another column.
* Pipe method for applying functions to `TypTable` objects in a method chain.
* `tab_footer` method for adding table footer notes.
* `LocFooter` for targeting the footer for styling.

### Changed

* Changed rendering pipeline to centralise string concatenation.

## 0.1.4 - 2026-05-10

### Fix

* Fix not being able to use expression to style columns that had been formatted.

### Documented

* Comparison between pure Typst and `typ-tables`.

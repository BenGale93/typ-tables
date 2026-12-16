"""Module for specifying Typst cell styling."""

import typing as t
from dataclasses import asdict, dataclass, field, fields

import narwhals as nw
from narwhals.typing import IntoDataFrame

from typ_tables.ttypes import Alignment, Auto, Data, Relative

Fill = str
"""Typst fill value.

Use any Typst-compatible paint string, such as `"red"` or `"#f2f2f2"`.
"""
Length = str
"""Typst length value.

Use a Typst-compatible string such as `"10pt"`, `"1em"`, or `"0.2cm"`.
"""
Stroke = str
"""Typst stroke value.

Use any Typst-compatible stroke string, such as `"1pt + black"`.
"""
FontStyle = t.Literal["normal", "italic", "oblique"]
"""Typst font style keyword."""
FontWeight = (
    t.Literal[
        "thin", "extralight", "light", "regular", "medium", "semibold", "bold", "extrabold", "black"
    ]
    | int
)
"""Typst font weight keyword or numeric font weight."""

T = t.TypeVar("T")


@dataclass(slots=True)
class Sides(t.Generic[T]):
    """Describe per-side values for Typst cell properties.

    Use this helper for properties that can vary by side, such as `inset` and
    `stroke`. Only fields with non-`None` values are emitted to Typst.
    """

    rest: T | None = None
    """Fallback value for sides without a more specific value."""
    x: T | None = None
    """Horizontal value applied to the left and right sides."""
    y: T | None = None
    """Vertical value applied to the top and bottom sides."""
    top: T | None = None
    """Top-side value."""
    right: T | None = None
    """Right-side value."""
    left: T | None = None
    """Left-side value."""
    bottom: T | None = None
    """Bottom-side value."""

    def __str__(self) -> str:
        """Render the sides object as a Typst-style named tuple string.

        Returns:
            A string like `"(top: 1pt, x: 2pt)"` containing only set fields.
        """
        set_sides = []
        for name, value in asdict(self).items():
            if value is None:
                continue
            set_sides.append(f"{name}: {value}")

        sides = ", ".join(set_sides)
        return f"({sides})"

    def __or__(self, value: object) -> t.Self:
        """Merge two text styles, preferring values from `value` when set.

        Args:
            value: Another `Sides` instance.

        Returns:
            A merged `Sides` instance.
        """
        klass = type(self)
        if value is None:
            return self

        if not isinstance(value, klass):  # pragma: no cover
            return NotImplemented

        current = {k: v for k, v in asdict(self).items() if v is not None}
        new = {k: v for k, v in asdict(value).items() if v is not None}

        return klass(**(current | new))

    def __ror__(self, value: object) -> t.Self:
        """Merge two text styles, preferring values from `value` when set.

        Args:
            value: Another `Sides` instance.

        Returns:
            A merged `Sides` instance.
        """
        return self.__or__(value)


Inset = Relative | Sides[Relative] | dict[str, str]
"""Cell inset value.

Use a [`Relative`][typ_tables.ttypes.Relative] value for uniform inset,
[`Sides`][typ_tables.style.Sides] for per-side inset, or a dictionary accepted
by `Sides`.
"""
FullStroke = Stroke | Sides[Stroke] | dict[str, str]
"""Stroke value accepted by style fields.

Use a [`Stroke`][typ_tables.style.Stroke] value for a uniform stroke,
[`Sides`][typ_tables.style.Sides] for per-side stroke, or a dictionary accepted
by `Sides`.
"""


def _coerce_sides(attr: t.Any) -> t.Any:
    if isinstance(attr, dict):
        return Sides(**attr)
    if isinstance(attr, list):
        return [Sides(**i) if isinstance(i, dict) else i for i in attr]
    return attr


@dataclass
class TextStyleForCell:
    """Text style for an individual cell in a table."""

    font: str | None = field(default=None, metadata={"wrap": True})
    style: FontStyle | None = field(default=None, metadata={"wrap": True})
    weight: FontWeight | None = field(default=None, metadata={"wrap": True})
    stretch: str | None = None
    size: Length | None = None
    fill: Fill | None = None
    stroke: Stroke | Sides[Stroke] | None = None
    tracking: Length | None = None
    spacing: Relative | None = None
    fractions: bool | None = None

    def __or__(self, value: object) -> t.Self:
        """Merge two text styles, preferring values from `value` when set.

        Args:
            value: Another `TextStyle` instance.

        Returns:
            A merged `TextStyle` instance.
        """
        if not isinstance(value, type(self)):  # pragma: no cover
            return NotImplemented

        new_text_style = {}
        for f in fields(self):
            name = f.name
            current = getattr(self, name)
            new = getattr(value, name)
            if isinstance(new, Sides):
                new_text_style[name] = current | new
            else:
                new_text_style[name] = new if new is not None else current

        return type(self)(**new_text_style)


class _DataclassInstance(t.Protocol):
    __dataclass_fields__: t.ClassVar[dict[str, t.Any]]


def _resolve_style_to_list_of_styles(
    instance: _DataclassInstance, data: Data[IntoDataFrame]
) -> dict[str, list[t.Any]]:
    n_rows = len(data)
    resolved_fields: dict[str, list[t.Any]] = {}
    for f in fields(instance):
        name = f.name
        value = getattr(instance, name)
        if isinstance(value, nw.Expr):
            result = data.select(value)
            values = result[result.columns[0]].to_list()
            resolved_fields[name] = values
        elif isinstance(value, list):
            resolved_fields[name] = value
        else:
            resolved_fields[name] = [value] * n_rows
    return resolved_fields


def _resolve_style_to_single_style(instance: _DataclassInstance) -> dict[str, t.Any]:
    resolved_fields: dict[str, t.Any] = {}
    for f in fields(instance):
        name = f.name
        value = getattr(instance, name)
        if isinstance(value, (list, nw.Expr)):
            msg = f"Expected only scalars in style field: `{name}` for this location."
            raise TypeError(msg)
        resolved_fields[name] = value
    return resolved_fields


@dataclass
class TextStyle:
    """Text-level style properties for selected table cells.

    These fields map to Typst `text(...)` arguments. Values are written as Typst
    strings, except for `fractions`, which is rendered as a boolean. Scalar
    values apply the same style everywhere the locator selects. Lists and
    Narwhals expressions resolve one value per data row for row-based locators.
    """

    font: str | list[str] | nw.Expr | None = None
    """Font family name."""
    style: FontStyle | list[FontStyle] | nw.Expr | None = None
    """Font [`FontStyle`][typ_tables.style.FontStyle]."""
    weight: FontWeight | list[FontWeight] | nw.Expr | None = None
    """Font [`FontWeight`][typ_tables.style.FontWeight]."""
    stretch: str | list[str] | nw.Expr | None = None
    """Font stretch value."""
    size: Length | list[Length] | nw.Expr | None = None
    """Text size as a [`Length`][typ_tables.style.Length] value."""
    fill: Fill | list[Fill] | nw.Expr | None = None
    """Text [`Fill`][typ_tables.style.Fill] color or paint."""
    stroke: FullStroke | list[FullStroke] | nw.Expr | None = None
    """Text [`FullStroke`][typ_tables.style.FullStroke]."""
    tracking: Length | list[Length] | nw.Expr | None = None
    """Additional spacing between glyphs as a [`Length`][typ_tables.style.Length] value."""
    spacing: Relative | list[Relative] | nw.Expr | None = None
    """Additional spacing between words as a [`Relative`][typ_tables.ttypes.Relative] value."""
    fractions: bool | list[bool] | nw.Expr | None = None
    """Whether Typst should render numeric fractions specially."""

    def __post_init__(self) -> None:
        """Coerces types."""
        self.stroke = _coerce_sides(self.stroke)

    def resolve(self, data: Data[IntoDataFrame]) -> list[TextStyleForCell]:
        """Resolve the text style into a list of text styles for each cell in a column."""
        resolved_fields = _resolve_style_to_list_of_styles(self, data)
        return [
            TextStyleForCell(**dict(zip(resolved_fields, value, strict=True)))
            for value in zip(*resolved_fields.values(), strict=True)
        ]

    def get_single(self) -> TextStyleForCell:
        """Return a text style for a single cell.

        Used for single cell locations like the header.
        """
        resolved_fields = _resolve_style_to_single_style(self)
        return TextStyleForCell(**resolved_fields)


@dataclass
class CellStyleForCell:
    """Cell style for an individual cell in a table."""

    inset: Relative | Sides[Relative] | None = None
    align: Auto | Alignment | None = None
    fill: Fill | None = None
    stroke: Stroke | Sides[Stroke] | None = None

    def __or__(self, value: object) -> t.Self:
        """Merge two cell styles, preferring values from `value` when set.

        Args:
            value: Another `CellStyle` instance.

        Returns:
            A merged `CellStyle` instance.
        """
        if not isinstance(value, type(self)):  # pragma: no cover
            return NotImplemented

        new_cell_style = {}
        for f in fields(self):
            name = f.name
            current = getattr(self, name)
            new = getattr(value, name)
            if isinstance(new, Sides):
                new_cell_style[name] = current | new
            else:
                new_cell_style[name] = new if new is not None else current

        return type(self)(**new_cell_style)


@dataclass
class CellStyle:
    """Cell-level style properties for selected table cells.

    These fields map to Typst `table.cell(...)` arguments. Scalar values apply
    the same style everywhere the locator selects. Lists and Narwhals
    expressions resolve one value per data row for row-based locators.
    """

    inset: Inset | list[Inset] | nw.Expr | None = None
    """Cell padding/inset as an [`Inset`][typ_tables.style.Inset] value."""
    align: Auto | Alignment | list[Auto | Alignment] | nw.Expr | None = None
    """Cell content [`Alignment`][typ_tables.ttypes.Alignment] or
    [`Auto`][typ_tables.ttypes.Auto].
    """
    fill: Fill | list[Fill] | nw.Expr | None = None
    """Cell background [`Fill`][typ_tables.style.Fill] color or paint."""
    stroke: FullStroke | list[FullStroke] | nw.Expr | None = None
    """Cell border [`FullStroke`][typ_tables.style.FullStroke]."""

    def __post_init__(self) -> None:
        """Coerces types."""
        self.inset = _coerce_sides(self.inset)
        self.stroke = _coerce_sides(self.stroke)

    def resolve(self, data: Data[IntoDataFrame]) -> list[CellStyleForCell]:
        """Resolve the cell style into a list of cell styles for each cell in a column."""
        resolved_fields = _resolve_style_to_list_of_styles(self, data)
        return [
            CellStyleForCell(**dict(zip(resolved_fields, value, strict=True)))
            for value in zip(*resolved_fields.values(), strict=True)
        ]

    def get_single(self) -> CellStyleForCell:
        """Return a cell style for a single cell.

        Used for single cell locations like the header.
        """
        resolved_fields = _resolve_style_to_single_style(self)
        return CellStyleForCell(**resolved_fields)


@dataclass
class StyleHolder:
    """Container for composing text and cell style layers.

    Attributes:
        text: Optional text-level style settings.
        cell: Optional cell-level style settings.
    """

    text: TextStyleForCell = field(default_factory=TextStyleForCell)
    cell: CellStyleForCell = field(default_factory=CellStyleForCell)

    def __or__(self, value: object) -> t.Self:
        """Merge two style holders, preferring values from `value` when set.

        Args:
            value: Another `StyleHolder` instance.

        Returns:
            A merged `StyleHolder` instance.
        """
        if value is None:
            return self
        if not isinstance(value, StyleHolder):  # pragma: no cover
            return NotImplemented

        new_text = self.text | value.text

        new_cell = self.cell | value.cell

        return type(self)(text=new_text, cell=new_cell)

    def __ror__(self, value: object) -> t.Self:  # pragma: no cover
        """Merge two style holders, preferring values from `value` when set.

        Args:
            value: Another `StyleHolder` instance.

        Returns:
            A merged `StyleHolder` instance.
        """
        return self.__or__(value)

    def clear(self) -> None:
        """Clears all the styles from the holder."""
        self.text = TextStyleForCell()
        self.cell = CellStyleForCell()


@dataclass
class DefaultStyles:
    """Container for all default styles."""

    header: StyleHolder = field(
        default_factory=lambda: StyleHolder(
            cell=CellStyleForCell(align="center", stroke=Sides(top="1.2pt", bottom="1.2pt"))
        )
    )
    header_cells: StyleHolder = field(
        default_factory=lambda: StyleHolder(cell=CellStyleForCell(stroke=Sides(bottom="1.2pt")))
    )
    spanner_cells: StyleHolder = field(
        default_factory=lambda: StyleHolder(cell=CellStyleForCell(align="center", stroke="1.2pt"))
    )
    stub_header_cell: StyleHolder = field(
        default_factory=lambda: StyleHolder(cell=CellStyleForCell(stroke=Sides(bottom="1.2pt")))
    )
    stub_cell: StyleHolder = field(
        default_factory=lambda: StyleHolder(
            cell=CellStyleForCell(stroke=Sides(bottom="0.6pt", right="1pt"))
        )
    )
    body_cell: StyleHolder = field(
        default_factory=lambda: StyleHolder(cell=CellStyleForCell(stroke=Sides(bottom="0.6pt")))
    )
    row_group: StyleHolder = field(
        default_factory=lambda: StyleHolder(cell=CellStyleForCell(stroke=Sides(bottom="1pt")))
    )
    summary_cell: StyleHolder = field(
        default_factory=lambda: StyleHolder(
            cell=CellStyleForCell(stroke=Sides(top="0.6pt", bottom="0.6pt"))
        )
    )
    summary_stub: StyleHolder = field(
        default_factory=lambda: StyleHolder(
            text=TextStyleForCell(weight="bold"),
            cell=CellStyleForCell(stroke=Sides(top="0.6pt", bottom="0.6pt", right="1pt")),
        )
    )
    grand_summary_cell: StyleHolder = field(
        default_factory=lambda: StyleHolder(
            cell=CellStyleForCell(stroke=Sides(top="1.2pt", bottom="1.2pt"))
        )
    )
    grand_summary_stub: StyleHolder = field(
        default_factory=lambda: StyleHolder(
            text=TextStyleForCell(weight="bold"),
            cell=CellStyleForCell(stroke=Sides(top="1.2pt", bottom="1.2pt", right="1pt")),
        )
    )
    footer_cell: StyleHolder = field(
        default_factory=lambda: StyleHolder(
            cell=CellStyleForCell(stroke=Sides(top="1.2pt", bottom="1.2pt"))
        )
    )

    def clear(self) -> None:
        """Sets text and cell styles to None for all style holders."""
        for f in fields(self):
            name = f.name
            current: StyleHolder = getattr(self, name)
            current.clear()

"""Internal colour helpers for parsing, interpolating, and formatting colours.

This module provides the foundation for the `data_color()` feature. It handles:

- Parsing colour strings (`#rgb`, `#rrggbb`, `#rrggbbaa`, `rgb(r, g, b)`, `rgb(r, g, b, a)`)
- Converting colours to Typst-valid paint strings
- Interpolating between colours in sRGB space
- Built-in palettes for sequential, diverging, and qualitative data
- Relative luminance and readable text colour selection

All helpers are internal and not part of the public API.
"""

import re
from dataclasses import dataclass

_MAX_CHANNEL = 255
_OPAQUE = 255
_TRANSPARENT = 0
_MIN_PALETTE_STOPS = 2

# WCAG 2.0 sRGB linearization constants
_SRGB_LINEAR_THRESHOLD = 0.04045
_SRGB_LINEAR_DIVISOR = 12.92
_SRGB_LINEAR_OFFSET = 0.055
_SRGB_LINEAR_SCALE = 1.055
_SRGB_LINEAR_EXPONENT = 2.4

# WCAG 2.0 relative luminance coefficients
_LUM_R = 0.2126
_LUM_G = 0.7152
_LUM_B = 0.0722

# Luminance threshold for choosing black vs white text.
# At this luminance, black and white text have equal contrast ratio.
_CONTRAST_THRESHOLD = 0.179

_HEX_SHORT_PATTERN = re.compile(r"^#([0-9a-fA-F]{3})\Z")
_HEX_LONG_PATTERN = re.compile(r"^#([0-9a-fA-F]{6})([0-9a-fA-F]{2})?\Z")
_RGB_PATTERN = re.compile(r"^rgb\(\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*(?:,\s*(-?\d+)\s*)?\)\Z")


def _validate_channel(value: int, name: str) -> int:
    if not 0 <= value <= _MAX_CHANNEL:
        msg = f"Channel {name}={value} out of range (must be 0-{_MAX_CHANNEL})"
        raise ValueError(msg)
    return value


@dataclass(frozen=True, slots=True)
class Color:
    """An RGBA colour with integer channels in the range 0-255."""

    r: int
    g: int
    b: int
    a: int = _OPAQUE

    @classmethod
    def from_string(cls, value: str) -> "Color":
        """Parse a colour string into a `Color`.

        Accepts:
        - `#rgb` (short hex, expanded to `#rrggbb`)
        - `#rrggbb` (long hex)
        - `#rrggbbaa` (long hex with alpha)
        - `rgb(r, g, b)` with integer channels 0-255
        - `rgb(r, g, b, a)` with integer channels 0-255

        Hex parsing is case-insensitive.

        Args:
            value: The colour string to parse.

        Returns:
            A `Color` instance.

        Raises:
            ValueError: If the string is not a supported colour format or contains
                out-of-range channels.
        """
        if not isinstance(value, str) or not value:
            msg = f"Unsupported colour: {value!r}"
            raise ValueError(msg)

        # Try short hex: #rgb
        match = _HEX_SHORT_PATTERN.match(value)
        if match:
            hex_part = match.group(1)
            # Expand #rgb to #rrggbb
            r = int(hex_part[0] * 2, 16)
            g = int(hex_part[1] * 2, 16)
            b = int(hex_part[2] * 2, 16)
            return cls(r=r, g=g, b=b, a=_OPAQUE)

        # Try long hex: #rrggbb or #rrggbbaa
        match = _HEX_LONG_PATTERN.match(value)
        if match:
            rgb_part = match.group(1)
            alpha_part = match.group(2)
            r = int(rgb_part[0:2], 16)
            g = int(rgb_part[2:4], 16)
            b = int(rgb_part[4:6], 16)
            a = int(alpha_part, 16) if alpha_part else _OPAQUE
            return cls(r=r, g=g, b=b, a=a)

        # Try rgb() function
        match = _RGB_PATTERN.match(value)
        if match:
            r = int(match.group(1))
            g = int(match.group(2))
            b = int(match.group(3))
            a = int(match.group(4)) if match.group(4) else _OPAQUE
            _validate_channel(r, "r")
            _validate_channel(g, "g")
            _validate_channel(b, "b")
            _validate_channel(a, "a")
            return cls(r=r, g=g, b=b, a=a)

        msg = (
            f"Unsupported colour: {value!r}. "
            "Expected #rgb, #rrggbb, #rrggbbaa, rgb(r,g,b), or rgb(r,g,b,a)."
        )
        raise ValueError(msg)

    def to_typst(self) -> str:
        """Convert to a Typst-valid paint string.

        Opaque colours (alpha=255) are emitted as `rgb("#rrggbb")`.
        Translucent colours are emitted as `rgb("#rrggbbaa")`.

        Returns:
            A Typst-valid paint string.
        """
        if self.a == _OPAQUE:
            return f'rgb("#{self.r:02x}{self.g:02x}{self.b:02x}")'
        return f'rgb("#{self.r:02x}{self.g:02x}{self.b:02x}{self.a:02x}")'


def clamp(value: float, low: float, high: float) -> float:
    """Clamp a value to the range [low, high].

    Args:
        value: The value to clamp.
        low: The minimum allowed value.
        high: The maximum allowed value.

    Returns:
        The clamped value.
    """
    return max(low, min(value, high))


def interpolate(c1: Color, c2: Color, t: float) -> Color:
    """Linearly interpolate between two colours in sRGB space.

    The interpolation includes alpha. The parameter `t` is clamped to [0, 1].
    Channel values are rounded to the nearest integer using Python's `round()`,
    which uses round-half-to-even (banker's rounding): exact .5 values round
    to the nearest even integer.

    Args:
        c1: The starting colour (at t=0).
        c2: The ending colour (at t=1).
        t: The interpolation parameter in [0, 1].

    Returns:
        The interpolated colour.
    """
    t = clamp(t, 0.0, 1.0)
    r = round(c1.r + (c2.r - c1.r) * t)
    g = round(c1.g + (c2.g - c1.g) * t)
    b = round(c1.b + (c2.b - c1.b) * t)
    a = round(c1.a + (c2.a - c1.a) * t)
    return Color(r=r, g=g, b=b, a=a)


def _parse_palette_stops(stops: list[str]) -> list[Color]:
    """Parse a list of colour strings into `Color` objects."""
    colors = []
    for i, s in enumerate(stops):
        try:
            colors.append(Color.from_string(s))
        except ValueError as e:
            msg = f"Invalid colour at palette stop {i}: {s!r}"
            raise ValueError(msg) from e
    return colors


# Built-in palettes. Each palette is a list of colour strings that are parsed
# into Color objects at module load time.
_BUILTIN_PALETTE_STRINGS: dict[str, list[str]] = {
    # Sequential light-to-dark palettes
    "blues": [
        "#f7fbff",
        "#deebf7",
        "#c6dbef",
        "#9ecae1",
        "#6baed6",
        "#4292c6",
        "#2171b5",
        "#08519c",
        "#08306b",
    ],
    "greens": [
        "#f7fcf5",
        "#e5f5e0",
        "#c7e9c0",
        "#a1d99b",
        "#74c476",
        "#41ab5d",
        "#238b45",
        "#006d2c",
        "#00441b",
    ],
    "greys": [
        "#ffffff",
        "#f0f0f0",
        "#d9d9d9",
        "#bdbdbd",
        "#969696",
        "#737373",
        "#525252",
        "#252525",
        "#000000",
    ],
    "reds": [
        "#fff5f0",
        "#fee0d2",
        "#fcbba1",
        "#fc9272",
        "#fb6a4a",
        "#ef3b2c",
        "#cb181d",
        "#a50f15",
        "#67000d",
    ],
    "purples": [
        "#fcfbfd",
        "#efedf5",
        "#dadaeb",
        "#bcbddc",
        "#9e9ac8",
        "#807dba",
        "#6a51a3",
        "#54278f",
        "#3f007d",
    ],
    # Diverging palettes
    "red-blue": [
        "#67001f",
        "#b2182b",
        "#d6604d",
        "#f4a582",
        "#fddbc7",
        "#f7f7f7",
        "#d1e5f0",
        "#92c5de",
        "#4393c3",
        "#2166ac",
        "#053061",
    ],
    "blue-red": [
        "#053061",
        "#2166ac",
        "#4393c3",
        "#92c5de",
        "#d1e5f0",
        "#f7f7f7",
        "#fddbc7",
        "#f4a582",
        "#d6604d",
        "#b2182b",
        "#67001f",
    ],
    # Qualitative/categorical palettes
    "category": [
        "#1f77b4",
        "#ff7f0e",
        "#2ca02c",
        "#d62728",
        "#9467bd",
        "#8c564b",
        "#e377c2",
        "#7f7f7f",
        "#bcbd22",
        "#17becf",
    ],
    "set1": [
        "#e41a1c",
        "#377eb8",
        "#4daf4a",
        "#984ea3",
        "#ff7f00",
        "#ffff33",
        "#a65628",
        "#f781bf",
        "#999999",
    ],
    "dark2": [
        "#1b9e77",
        "#d95f02",
        "#7570b3",
        "#e7298a",
        "#66a61e",
        "#e6ab02",
        "#a6761d",
        "#666666",
    ],
}

# Parse all built-in palettes at module load time
BUILTIN_PALETTES: dict[str, list[Color]] = {
    name: _parse_palette_stops(stops) for name, stops in _BUILTIN_PALETTE_STRINGS.items()
}

DEFAULT_PALETTE = "blues"
"""The default palette name used when no palette is specified."""


def resolve_palette(palette: str | list[str]) -> list[Color]:
    """Resolve a palette specification into a list of `Color` objects.

    Args:
        palette: Either a built-in palette name (string) or a list of colour
            strings.

    Returns:
        A list of `Color` objects (at least two).

    Raises:
        ValueError: If the palette name is unknown, the list is empty or has
            fewer than two stops, or any colour string is invalid.
        TypeError: If the palette is neither a string nor a list.
    """
    if isinstance(palette, str):
        if palette not in BUILTIN_PALETTES:
            available = ", ".join(sorted(BUILTIN_PALETTES))
            msg = f"Unknown palette: {palette!r}. Available palettes: {available}"
            raise ValueError(msg)
        return list(BUILTIN_PALETTES[palette])

    if not isinstance(palette, list):
        msg = (
            "Palette must be a string (built-in name) or list of colour strings, "
            f"got {type(palette).__name__}"
        )
        raise TypeError(msg)

    if len(palette) < _MIN_PALETTE_STOPS:
        msg = f"Palette must contain at least two colour stops, got {len(palette)}"
        raise ValueError(msg)

    return _parse_palette_stops(palette)


def _srgb_to_linear(channel: int) -> float:
    """Convert an sRGB channel value (0-255) to linear RGB (0-1)."""
    c = channel / _MAX_CHANNEL
    if c <= _SRGB_LINEAR_THRESHOLD:
        return c / _SRGB_LINEAR_DIVISOR
    return ((c + _SRGB_LINEAR_OFFSET) / _SRGB_LINEAR_SCALE) ** _SRGB_LINEAR_EXPONENT


def relative_luminance(color: Color) -> float:
    """Compute the relative luminance of a colour.

    Uses the WCAG 2.0 formula for sRGB colors. Returns a value in [0, 1]
    where 0 is black and 1 is white.

    Note: The alpha channel is ignored. For translucent colours, composite
    over a background first (see `readable_text_color()` for an example).

    Args:
        color: The colour to compute luminance for.

    Returns:
        The relative luminance in [0, 1].
    """
    r = _srgb_to_linear(color.r)
    g = _srgb_to_linear(color.g)
    b = _srgb_to_linear(color.b)
    return _LUM_R * r + _LUM_G * g + _LUM_B * b


def _composite_over_white(color: Color) -> Color:
    """Composite a colour over a white background.

    If the colour is fully opaque, returns it unchanged. Otherwise, blends
    it with white using the alpha channel.
    """
    if color.a == _OPAQUE:
        return color
    if color.a == _TRANSPARENT:
        return Color(r=_MAX_CHANNEL, g=_MAX_CHANNEL, b=_MAX_CHANNEL, a=_OPAQUE)
    alpha = color.a / _MAX_CHANNEL
    r = round(color.r * alpha + _MAX_CHANNEL * (1 - alpha))
    g = round(color.g * alpha + _MAX_CHANNEL * (1 - alpha))
    b = round(color.b * alpha + _MAX_CHANNEL * (1 - alpha))
    return Color(r=r, g=g, b=b, a=_OPAQUE)


# Pre-defined text colours for contrast
_BLACK = Color(r=0, g=0, b=0, a=_OPAQUE)
_WHITE = Color(r=_MAX_CHANNEL, g=_MAX_CHANNEL, b=_MAX_CHANNEL, a=_OPAQUE)


def readable_text_color(background: Color) -> Color:
    """Choose a readable text colour (black or white) for a background.

    Translucent backgrounds are composited over white before computing
    contrast. The choice is deterministic: backgrounds with luminance above
    the threshold get black text, others get white text.

    Args:
        background: The background colour.

    Returns:
        Either black or white (fully opaque).
    """
    effective_bg = _composite_over_white(background)
    lum = relative_luminance(effective_bg)
    if lum > _CONTRAST_THRESHOLD:
        return _BLACK
    return _WHITE


def color_for_value(value: float, domain: tuple[float, float], palette: list[Color]) -> Color:
    """Map a numeric value to a colour via sequential palette interpolation.

    The value is normalised to [0, 1] against `domain`, then mapped across
    the palette stops. A constant domain (`low == high`) uses the palette
    midpoint for every value.

    Args:
        value: The numeric value to map. Expected to be finite and within
            `domain` (callers handle clamping and missing values).
        domain: A `(low, high)` pair of finite floats with `low <= high`.
        palette: A list of at least two `Color` stops.

    Returns:
        The interpolated `Color` for the value.
    """
    low, high = domain
    if low == high:
        # Constant domain: use the palette midpoint.
        mid = (len(palette) - 1) / 2
        lower = int(mid)
        upper = min(lower + 1, len(palette) - 1)
        frac = mid - lower
        return interpolate(palette[lower], palette[upper], frac)

    t = (value - low) / (high - low)
    t = clamp(t, 0.0, 1.0)
    position = t * (len(palette) - 1)
    lower = int(position)
    upper = min(lower + 1, len(palette) - 1)
    frac = position - lower
    return interpolate(palette[lower], palette[upper], frac)

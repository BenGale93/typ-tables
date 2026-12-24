"""Tests for internal colour helpers in `typ_tables._color`."""

import pytest
import typst

from typ_tables._color import (
    BUILTIN_PALETTES,
    DEFAULT_PALETTE,
    Color,
    clamp,
    interpolate,
    readable_text_color,
    relative_luminance,
    resolve_palette,
)


class TestFromString:
    """Tests for parsing colour strings via `Color.from_string`."""

    def test_parse_hex_short(self):
        color = Color.from_string("#f00")
        assert color.r == 255
        assert color.g == 0
        assert color.b == 0
        assert color.a == 255

    def test_parse_hex_short_case_insensitive(self):
        color = Color.from_string("#F00")
        assert color.r == 255
        assert color.g == 0
        assert color.b == 0

    def test_parse_hex_long(self):
        color = Color.from_string("#ff0000")
        assert color.r == 255
        assert color.g == 0
        assert color.b == 0
        assert color.a == 255

    def test_parse_hex_long_case_insensitive(self):
        color = Color.from_string("#FF0000")
        assert color.r == 255
        assert color.g == 0
        assert color.b == 0

    def test_parse_hex_with_alpha(self):
        color = Color.from_string("#ff000080")
        assert color.r == 255
        assert color.g == 0
        assert color.b == 0
        assert color.a == 128

    def test_parse_rgb_no_alpha(self):
        color = Color.from_string("rgb(255, 0, 0)")
        assert color.r == 255
        assert color.g == 0
        assert color.b == 0
        assert color.a == 255

    def test_parse_rgb_with_alpha(self):
        color = Color.from_string("rgb(255, 0, 0, 128)")
        assert color.r == 255
        assert color.g == 0
        assert color.b == 0
        assert color.a == 128

    def test_parse_rgb_no_spaces(self):
        color = Color.from_string("rgb(255,0,0)")
        assert color.r == 255
        assert color.g == 0
        assert color.b == 0

    def test_parse_black(self):
        color = Color.from_string("#000")
        assert color.r == 0
        assert color.g == 0
        assert color.b == 0
        assert color.a == 255

    def test_parse_white(self):
        color = Color.from_string("#fff")
        assert color.r == 255
        assert color.g == 255
        assert color.b == 255
        assert color.a == 255

    def test_reject_named_color(self):
        with pytest.raises(ValueError, match="Unsupported colour"):
            Color.from_string("red")

    def test_reject_css_name(self):
        with pytest.raises(ValueError, match="Unsupported colour"):
            Color.from_string("blue")

    def test_reject_percentage(self):
        with pytest.raises(ValueError, match="Unsupported colour"):
            Color.from_string("rgb(100%, 0%, 0%)")

    def test_reject_float_channels(self):
        with pytest.raises(ValueError, match="Unsupported colour"):
            Color.from_string("rgb(255.5, 0, 0)")

    def test_reject_out_of_range_rgb(self):
        with pytest.raises(ValueError, match="out of range"):
            Color.from_string("rgb(256, 0, 0)")

    def test_reject_negative_rgb(self):
        with pytest.raises(ValueError, match="out of range"):
            Color.from_string("rgb(-1, 0, 0)")

    def test_reject_out_of_range_alpha(self):
        with pytest.raises(ValueError, match="out of range"):
            Color.from_string("rgb(255, 0, 0, 256)")

    def test_reject_malformed_hex(self):
        with pytest.raises(ValueError, match="Unsupported colour"):
            Color.from_string("#ggg")

    def test_reject_malformed_hex_length(self):
        with pytest.raises(ValueError, match="Unsupported colour"):
            Color.from_string("#ff")

    def test_reject_empty_string(self):
        with pytest.raises(ValueError, match="Unsupported colour"):
            Color.from_string("")

    def test_reject_arbitrary_typst_paint(self):
        with pytest.raises(ValueError, match="Unsupported colour"):
            Color.from_string("luma(50%)")

    def test_reject_trailing_newline_hex(self):
        with pytest.raises(ValueError, match="Unsupported colour"):
            Color.from_string("#fff\n")

    def test_reject_trailing_newline_rgb(self):
        with pytest.raises(ValueError, match="Unsupported colour"):
            Color.from_string("rgb(1,2,3)\n")

    def test_reject_other_color_functions(self):
        with pytest.raises(ValueError, match="Unsupported colour"):
            Color.from_string("hsl(0, 100%, 50%)")


class TestToTypstPaint:
    """Tests for converting colors to Typst paint strings."""

    def test_opaque_color_omits_alpha(self):
        color = Color(r=255, g=0, b=0, a=255)
        assert color.to_typst() == 'rgb("#ff0000")'

    def test_translucent_color_includes_alpha(self):
        color = Color(r=255, g=0, b=0, a=128)
        assert color.to_typst() == 'rgb("#ff000080")'

    def test_black(self):
        color = Color(r=0, g=0, b=0, a=255)
        assert color.to_typst() == 'rgb("#000000")'

    def test_white(self):
        color = Color(r=255, g=255, b=255, a=255)
        assert color.to_typst() == 'rgb("#ffffff")'

    def test_fully_transparent(self):
        color = Color(r=255, g=0, b=0, a=0)
        assert color.to_typst() == 'rgb("#ff000000")'


class TestInterpolate:
    """Tests for colour interpolation."""

    def test_interpolate_at_start(self):
        c1 = Color(r=0, g=0, b=0, a=255)
        c2 = Color(r=255, g=255, b=255, a=255)
        result = interpolate(c1, c2, 0.0)
        assert result.r == 0
        assert result.g == 0
        assert result.b == 0
        assert result.a == 255

    def test_interpolate_at_end(self):
        c1 = Color(r=0, g=0, b=0, a=255)
        c2 = Color(r=255, g=255, b=255, a=255)
        result = interpolate(c1, c2, 1.0)
        assert result.r == 255
        assert result.g == 255
        assert result.b == 255
        assert result.a == 255

    def test_interpolate_at_midpoint(self):
        c1 = Color(r=0, g=0, b=0, a=255)
        c2 = Color(r=255, g=255, b=255, a=255)
        result = interpolate(c1, c2, 0.5)
        assert result.r == 128
        assert result.g == 128
        assert result.b == 128
        assert result.a == 255

    def test_interpolate_alpha(self):
        c1 = Color(r=255, g=0, b=0, a=255)
        c2 = Color(r=255, g=0, b=0, a=0)
        result = interpolate(c1, c2, 0.5)
        assert result.a == 128

    def test_interpolate_clamps_below_zero(self):
        c1 = Color(r=0, g=0, b=0, a=255)
        c2 = Color(r=255, g=255, b=255, a=255)
        result = interpolate(c1, c2, -0.5)
        assert result.r == 0
        assert result.g == 0
        assert result.b == 0

    def test_interpolate_clamps_above_one(self):
        c1 = Color(r=0, g=0, b=0, a=255)
        c2 = Color(r=255, g=255, b=255, a=255)
        result = interpolate(c1, c2, 1.5)
        assert result.r == 255
        assert result.g == 255
        assert result.b == 255

    def test_interpolate_rounding(self):
        c1 = Color(r=0, g=0, b=0, a=255)
        c2 = Color(r=255, g=255, b=255, a=255)
        result = interpolate(c1, c2, 0.3)
        # 0.3 * 255 = 76.5, rounds to 76 (banker's rounding)
        assert result.r == 76
        assert result.g == 76
        assert result.b == 76


class TestClamp:
    """Tests for the clamp helper."""

    def test_clamp_normal_value(self):
        assert clamp(0.5, 0.0, 1.0) == 0.5

    def test_clamp_below_min(self):
        assert clamp(-0.5, 0.0, 1.0) == 0.0

    def test_clamp_above_max(self):
        assert clamp(1.5, 0.0, 1.0) == 1.0

    def test_clamp_at_min(self):
        assert clamp(0.0, 0.0, 1.0) == 0.0

    def test_clamp_at_max(self):
        assert clamp(1.0, 0.0, 1.0) == 1.0


class TestResolvePalette:
    """Tests for palette resolution."""

    def test_resolve_builtin_palette_by_name(self):
        palette = resolve_palette("blues")
        assert len(palette) >= 2
        assert all(isinstance(c, Color) for c in palette)

    def test_resolve_list_palette(self):
        palette = resolve_palette(["#000000", "#ffffff"])
        assert len(palette) == 2
        assert palette[0].r == 0
        assert palette[1].r == 255

    def test_resolve_list_palette_with_rgb(self):
        palette = resolve_palette(["rgb(0, 0, 0)", "rgb(255, 255, 255)"])
        assert len(palette) == 2

    def test_resolve_empty_list_raises(self):
        with pytest.raises(ValueError, match="at least two"):
            resolve_palette([])

    def test_resolve_single_stop_raises(self):
        with pytest.raises(ValueError, match="at least two"):
            resolve_palette(["#000000"])

    def test_resolve_unknown_name_raises(self):
        with pytest.raises(ValueError, match="Unknown palette"):
            resolve_palette("nonexistent")

    def test_resolve_list_with_invalid_color_raises(self):
        with pytest.raises(ValueError, match="Invalid colour at palette stop 1"):
            resolve_palette(["#000000", "red"])

    def test_resolve_invalid_type_raises(self):
        with pytest.raises(TypeError, match="Palette must be a string"):
            resolve_palette(42)  # pyrefly: ignore [bad-argument-type]


class TestBuiltinPalettes:
    """Tests for built-in palettes."""

    def test_all_palettes_have_at_least_two_stops(self):
        for name, palette in BUILTIN_PALETTES.items():
            assert len(palette) >= 2, f"Palette {name} has fewer than 2 stops"

    def test_all_palette_stops_are_valid_colors(self):
        for name, palette in BUILTIN_PALETTES.items():
            for color in palette:
                assert isinstance(color, Color), f"Palette {name} has non-Color stop"
                assert 0 <= color.r <= 255
                assert 0 <= color.g <= 255
                assert 0 <= color.b <= 255
                assert 0 <= color.a <= 255

    def test_all_palette_stops_produce_valid_typst(self):
        for palette in BUILTIN_PALETTES.values():
            for color in palette:
                paint = color.to_typst()
                assert paint.startswith('rgb("#')
                assert paint.endswith('")')

    def test_all_palette_stops_compile_in_typst(self):
        """Every built-in palette stop's Typst paint must compile without errors."""
        for palette in BUILTIN_PALETTES.values():
            for color in palette:
                paint = color.to_typst()
                # Compile a minimal document using the paint as a fill
                doc = f"#rect(fill: {paint})[x]"
                pdf_bytes, warnings = typst.compile_with_warnings(doc.encode())
                assert len(warnings) == 0, f"Typst warnings for {paint}: {warnings}"
                assert len(pdf_bytes) > 0

    def test_default_palette_exists(self):
        assert DEFAULT_PALETTE in BUILTIN_PALETTES

    def test_has_sequential_palette(self):
        # At least one sequential light-to-dark palette
        sequential_names = ["blues", "greens", "greys", "reds", "purples"]
        assert any(name in BUILTIN_PALETTES for name in sequential_names)

    def test_has_diverging_palette(self):
        diverging_names = ["red-blue", "blue-red", "diverging"]
        assert any(name in BUILTIN_PALETTES for name in diverging_names)

    def test_has_qualitative_palette(self):
        qualitative_names = ["category", "set1", "dark2", "qualitative"]
        assert any(name in BUILTIN_PALETTES for name in qualitative_names)


class TestRelativeLuminance:
    """Tests for relative luminance calculation."""

    def test_black_has_zero_luminance(self):
        color = Color(r=0, g=0, b=0, a=255)
        assert relative_luminance(color) == 0.0

    def test_white_has_max_luminance(self):
        color = Color(r=255, g=255, b=255, a=255)
        lum = relative_luminance(color)
        assert lum == pytest.approx(1.0, abs=0.01)

    def test_red_luminance(self):
        color = Color(r=255, g=0, b=0, a=255)
        lum = relative_luminance(color)
        # Red has luminance around 0.2126
        assert lum == pytest.approx(0.2126, abs=0.01)

    def test_green_luminance(self):
        color = Color(r=0, g=255, b=0, a=255)
        lum = relative_luminance(color)
        # Green has luminance around 0.7152
        assert lum == pytest.approx(0.7152, abs=0.01)

    def test_blue_luminance(self):
        color = Color(r=0, g=0, b=255, a=255)
        lum = relative_luminance(color)
        # Blue has luminance around 0.0722
        assert lum == pytest.approx(0.0722, abs=0.01)


class TestReadableTextColor:
    """Tests for readable text color selection."""

    def test_black_background_gets_white_text(self):
        bg = Color(r=0, g=0, b=0, a=255)
        text = readable_text_color(bg)
        assert text.r == 255
        assert text.g == 255
        assert text.b == 255

    def test_white_background_gets_black_text(self):
        bg = Color(r=255, g=255, b=255, a=255)
        text = readable_text_color(bg)
        assert text.r == 0
        assert text.g == 0
        assert text.b == 0

    def test_light_background_gets_black_text(self):
        bg = Color(r=255, g=255, b=200, a=255)
        text = readable_text_color(bg)
        assert text.r == 0
        assert text.g == 0
        assert text.b == 0

    def test_dark_background_gets_white_text(self):
        bg = Color(r=50, g=50, b=50, a=255)
        text = readable_text_color(bg)
        assert text.r == 255
        assert text.g == 255
        assert text.b == 255

    def test_translucent_background_composited_over_white(self):
        # 50% transparent black over white produces mid-grey (~128, 128, 128).
        # Mid-grey has luminance ~0.21, above the contrast threshold, so black
        # text is chosen.
        bg = Color(r=0, g=0, b=0, a=128)
        text = readable_text_color(bg)
        assert text.r == 0
        assert text.g == 0
        assert text.b == 0

    def test_translucent_dark_background_gets_white_text(self):
        # 90% opaque dark blue over white is still dark, needs white text
        bg = Color(r=0, g=0, b=50, a=230)
        text = readable_text_color(bg)
        assert text.r == 255
        assert text.g == 255
        assert text.b == 255

    def test_fully_transparent_background_gets_black_text(self):
        # Fully transparent background composites to white, needs black text
        bg = Color(r=0, g=0, b=0, a=0)
        text = readable_text_color(bg)
        assert text.r == 0
        assert text.g == 0
        assert text.b == 0

    def test_tie_breaking_at_threshold(self):
        # The contrast threshold is luminance 0.179. Gray(117) has luminance
        # just below the threshold (white text), gray(118) just above (black
        # text). This verifies deterministic behavior at the boundary.
        below = Color(r=117, g=117, b=117, a=255)
        above = Color(r=118, g=118, b=118, a=255)

        text_below = readable_text_color(below)
        text_above = readable_text_color(above)

        # Below threshold → white text
        assert text_below.r == 255
        assert text_below.g == 255
        assert text_below.b == 255

        # Above threshold → black text
        assert text_above.r == 0
        assert text_above.g == 0
        assert text_above.b == 0

    def test_returns_black_or_white_only(self):
        test_colors = [
            Color(r=0, g=0, b=0, a=255),
            Color(r=255, g=255, b=255, a=255),
            Color(r=255, g=0, b=0, a=255),
            Color(r=0, g=255, b=0, a=255),
            Color(r=0, g=0, b=255, a=255),
            Color(r=128, g=128, b=128, a=255),
        ]
        for bg in test_colors:
            text = readable_text_color(bg)
            is_black = text.r == 0 and text.g == 0 and text.b == 0
            is_white = text.r == 255 and text.g == 255 and text.b == 255
            assert is_black or is_white, f"Expected black or white, got {text}"

import polars as pl
import pytest

from typ_tables import _UNSET, TypTable, _locale
from typ_tables._formats import Formatter


class TestLocaleData:
    def test_data_loaders_are_cached(self):
        assert _locale._get_locales_data() is _locale._get_locales_data()
        assert _locale._get_default_locales_data() is _locale._get_default_locales_data()
        assert _locale._get_currencies_data() is _locale._get_currencies_data()
        assert _locale._get_currencies_index() is _locale._get_currencies_index()

    def test_currency_lookups_are_cached(self):
        assert _locale._get_currency("USD") is _locale._get_currency("USD")
        assert _locale.get_currency_str("USD") == "$"
        assert _locale.get_currency_exponent("JPY") == 0
        assert _locale.get_currency_exponent("BHD") == 3

    def test_currency_unknown_code(self):
        with pytest.raises(ValueError, match=r"'TST' is not a recognised currency code"):
            _locale.get_currency_str("TST")

    @pytest.mark.parametrize(
        ("currency", "symbol", "exponent"),
        [
            ("LSL", "M", 2),
            ("BOB", "Bs", 2),
            ("PKR", "Rs", 2),
            ("UZS", "so\u02bbm", 2),
            ("BGN", "лв", 2),
            ("CRC", "₡", 2),
            ("BYN", "Br", 2),
            ("MRU", "UM", 2),
            ("STN", "Db", 2),
            ("VES", "Bs.S", 2),
        ],
    )
    def test_currency_data(self, currency, symbol, exponent):
        assert _locale.get_currency_str(currency) == symbol
        assert _locale.get_currency_exponent(currency) == exponent

    def test_bgn_symbol_has_no_zero_width_character(self):
        bgn = _locale.get_currency_str("BGN")

        assert not any(char in bgn for char in "\u200b\u200c\u200d\ufeff")


class TestLocaleResolution:
    def test_en_us(self):
        result = _locale.resolve_locale("en-US")

        assert result.locale == "en"
        assert result.decimal_mark == "."
        assert result.group_mark == ","
        assert result.group_sizes == (3,)
        assert result.minimum_grouping_digits == 1
        assert result.percent_sign == "%"
        assert result.percent_placement == "right"
        assert result.percent_space is False
        assert result.currency_placement == "left"
        assert result.currency_space is False
        assert result.accounting is True
        assert result.currency_code == "USD"
        assert result.exponent_sign == "E"
        assert result.superscript_exponent == "\u00d7"

    def test_de_de(self):
        result = _locale.resolve_locale("de-DE")

        assert result.locale == "de"
        assert result.decimal_mark == ","
        assert result.group_mark == "."
        assert result.percent_placement == "right"
        assert result.percent_space is True
        assert result.currency_placement == "right"
        assert result.currency_space is True
        assert result.accounting is False
        assert result.currency_code == "EUR"
        assert result.superscript_exponent == "·"

    def test_fr_fr(self):
        result = _locale.resolve_locale("fr-FR")

        assert result.locale == "fr"
        assert result.decimal_mark == ","
        assert result.group_mark == "\u202f"
        assert result.currency_placement == "right"
        assert result.currency_space is True
        assert result.accounting is True
        assert result.currency_code == "EUR"

    def test_es_es(self):
        result = _locale.resolve_locale("es-ES")

        assert result.locale == "es"
        assert result.minimum_grouping_digits == 2
        assert result.percent_space is True
        assert result.currency_placement == "right"
        assert result.accounting is False

    def test_en_gb_direct_locale(self):
        result = _locale.resolve_locale("en-GB")

        assert result.locale == "en-GB"
        assert result.currency_code == "GBP"

    def test_indian_grouping(self):
        assert _locale.resolve_locale("en-IN").group_sizes == (3, 2)
        assert _locale.resolve_locale("hi-IN").locale == "hi"
        assert _locale.resolve_locale("hi-IN").group_sizes == (3, 2)

    def test_underscore_and_case_insensitive(self):
        assert _locale.resolve_locale("en_gb").locale == "en-GB"
        assert _locale.resolve_locale("EN-us").locale == "en"

    def test_normalization_caches_shared_locale_objects(self):
        assert _locale.resolve_locale("en-US") is _locale.resolve_locale("en")

    def test_group_mark_preserves_nbsp(self):
        af = _locale.resolve_locale("af")
        assert af.group_mark == "\u00a0"

    def test_left_percent_and_bidi_currency(self):
        ku = _locale.resolve_locale("ku")
        assert ku.percent_placement == "left"
        assert ku.percent_space is False

        fa = _locale.resolve_locale("fa")
        assert fa.currency_placement == "left"
        assert fa.currency_space is True

    def test_empty_currency_code(self):
        assert _locale.resolve_locale("en-001").currency_code is None

    @pytest.mark.parametrize("locale", ["xx-YY", "", "en-XX"])
    def test_invalid_locale(self, locale):
        with pytest.raises(ValueError, match=rf"'{locale}' is not a recognised locale"):
            _locale.resolve_locale(locale)

    def test_parse_group_sizes_without_grouping(self):
        assert _locale._parse_group_sizes("0.00") == ()

    def test_resolution_helpers(self):
        de = _locale.resolve_locale("de-DE")
        indian = _locale.resolve_locale("en-IN")
        es = _locale.resolve_locale("es-ES")

        assert _locale.resolve_sep_mark(None, de) == "."
        assert _locale.resolve_sep_mark("_", de) == "_"
        assert _locale.resolve_sep_mark(None, None) == ","

        assert _locale.resolve_dec_mark(None, de) == ","
        assert _locale.resolve_dec_mark(".", de) == "."
        assert _locale.resolve_dec_mark(None, None) == "."

        assert _locale.resolve_min_sep_threshold(None, es) == 2
        assert _locale.resolve_min_sep_threshold(1, es) == 1
        assert _locale.resolve_min_sep_threshold(None, None) == 1

        assert _locale.resolve_group_sizes(indian) == (3, 2)
        assert _locale.resolve_group_sizes(None) == (3,)

        assert _locale.resolve_placement(None, "right", default="left") == "right"
        assert _locale.resolve_placement("left", "right", default="left") == "left"
        assert _locale.resolve_placement(None, None, default="left") == "left"

        assert _locale.resolve_bool(explicit=None, locale_value=True, default=False) is True
        assert _locale.resolve_bool(explicit=False, locale_value=True, default=False) is False
        assert _locale.resolve_bool(explicit=None, locale_value=None, default=True) is True


class RecordingFormatter:
    def __init__(self):
        self.received = []

    def fmt(self, data, cols, rows, locale=None):
        _ = cols, rows
        self.received.append(locale)
        return data


class TestTableLocale:
    def test_constructor_defaults_to_none(self):
        table = TypTable(pl.DataFrame({"n": [1]}))

        assert table._typ_data.tab_options.locale is None

    def test_constructor_normalizes_locale(self):
        table = TypTable(pl.DataFrame({"n": [1]}), locale="de-DE")

        assert table._typ_data.tab_options.locale == "de"

    def test_tab_options_sets_locale(self):
        table = TypTable(pl.DataFrame({"n": [1]})).tab_options(locale="EN_gb")

        assert table._typ_data.tab_options.locale == "en-GB"

    def test_tab_options_preserves_locale_when_omitted(self):
        table = TypTable(pl.DataFrame({"n": [1]}), locale="fr-FR").tab_options(
            column_labels_hidden=True
        )

        assert table._typ_data.tab_options.locale == "fr"

    def test_tab_options_overrides_locale(self):
        table = TypTable(pl.DataFrame({"n": [1]}), locale="fr-FR").tab_options(locale="de-DE")

        assert table._typ_data.tab_options.locale == "de"

    def test_tab_options_clears_locale_with_explicit_none(self):
        table = TypTable(pl.DataFrame({"n": [1]}), locale="fr-FR").tab_options(locale=None)

        assert table._typ_data.tab_options.locale is None

    def test_unset_sentinel_repr(self):
        assert repr(_UNSET) == "UNSET"

    def test_tab_options_preserves_hidden_labels_when_setting_locale(self):
        table = TypTable(pl.DataFrame({"n": [1]})).tab_options(column_labels_hidden=True)
        table = table.tab_options(locale="de-DE")

        assert table._typ_data.tab_options.column_labels_hidden is True
        assert table._typ_data.tab_options.locale == "de"

    def test_tab_options_explicitly_shows_labels(self):
        table = (
            TypTable(pl.DataFrame({"n": [1]}))
            .tab_options(column_labels_hidden=True)
            .tab_options(column_labels_hidden=False)
        )

        assert table._typ_data.tab_options.column_labels_hidden is False

    def test_constructor_rejects_invalid_locale(self):
        with pytest.raises(ValueError, match="'xx-YY' is not a recognised locale"):
            TypTable(pl.DataFrame({"n": [1]}), locale="xx-YY")

    def test_tab_options_rejects_invalid_locale(self):
        table = TypTable(pl.DataFrame({"n": [1]}))

        with pytest.raises(ValueError, match="'xx-YY' is not a recognised locale"):
            table.tab_options(locale="xx-YY")

    def test_table_locale_passed_to_formatters(self):
        table = TypTable(pl.DataFrame({"n": [1]})).tab_options(locale="de-DE")
        recording = RecordingFormatter()
        table._typ_data.formats.append(Formatter(recording, ["n"], []))

        table.to_typst()

        assert recording.received == [_locale.resolve_locale("de-DE")]

    def test_no_table_locale_passes_none_to_formatters(self):
        table = TypTable(pl.DataFrame({"n": [1]}))
        recording = RecordingFormatter()
        table._typ_data.formats.append(Formatter(recording, ["n"], []))

        table.to_typst()

        assert recording.received == [None]

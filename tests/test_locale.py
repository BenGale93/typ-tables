import pytest

from typ_tables import _locale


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

    def test_group_mark_normalization(self):
        af = _locale.resolve_locale("af")
        assert af.group_mark == " "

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

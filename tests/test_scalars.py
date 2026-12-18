from datetime import date

import numpy as np
import pandas as pd

from typ_tables._scalars import is_missing_value, is_null_value, normalize_scalar


class TestIsMissingValue:
    def test_missing_values(self):
        assert is_missing_value(None)
        assert is_missing_value(float("nan"))
        assert is_missing_value(pd.NA)
        assert is_missing_value(pd.NaT)

    def test_non_missing_values(self):
        assert not is_missing_value("a")
        assert not is_missing_value(date(2024, 1, 1))


class TestIsNullValue:
    def test_null_values(self):
        assert is_null_value(None)
        assert is_null_value(pd.NA)
        assert is_null_value(pd.NaT)

    def test_numeric_non_finite_values_are_not_null(self):
        assert not is_null_value(float("nan"))
        assert not is_null_value(float("inf"))
        assert is_null_value(float("nan"), include_numeric_nan=True)
        assert not is_null_value(float("inf"), include_numeric_nan=True)

    def test_non_missing_values(self):
        assert not is_null_value("a")
        assert not is_null_value(date(2024, 1, 1))
        assert not is_null_value(1)


class TestNormalizeScalar:
    def test_numpy_scalars_become_python_scalars(self):
        bool_value = normalize_scalar(np.True_)
        int_value = normalize_scalar(np.int64(2))
        float_value = normalize_scalar(np.float32(1.5))

        assert bool_value is True
        assert int_value == 2
        assert type(int_value) is int
        assert float_value == 1.5
        assert type(float_value) is float

    def test_non_numpy_values_are_unchanged(self):
        value = "a"

        assert normalize_scalar(value) is value
        assert normalize_scalar(None) is None

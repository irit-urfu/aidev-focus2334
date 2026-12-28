import pytest

from app.domain.budget import BudgetValidationError, validate_amount


@pytest.mark.parametrize("value", [0, 1, 100, 3000000])
def test_non_negative_int_accepted(value):
    assert validate_amount(value) == value


@pytest.mark.parametrize("value", [-1, 1.5, True])
def test_invalid_amount_rejected(value):
    with pytest.raises(BudgetValidationError):
        validate_amount(value)

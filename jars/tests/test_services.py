from decimal import Decimal

import pytest

from jars.services import calculate_roundup
class TestCalculateRoundup:
    def _assert_roundup(self, amount, expected_rounded, expected_saved):
        result = calculate_roundup(Decimal(amount))
        assert result["rounded_up_to"] == Decimal(expected_rounded)
        assert result["roundup_amount"] == Decimal(expected_saved)

    def test_standard_case(self):
        self._assert_roundup("237", "240", "3.00")

    def test_exact_multiple_of_ten(self):
        self._assert_roundup("100", "100", "0.00")

    def test_just_past_a_multiple(self):
        self._assert_roundup("501", "510", "9.00")

    def test_small_amount(self):
        self._assert_roundup("9", "10", "1.00")

    def test_amount_with_paise(self):
        self._assert_roundup("237.50", "240", "2.50")

    def test_large_amount(self):
        self._assert_roundup("9999", "10000", "1.00")

    def test_very_small_amount(self):
        self._assert_roundup("0.50", "10", "9.50")

    def test_return_keys_are_present(self):
        result = calculate_roundup(Decimal("150"))
        assert "rounded_up_to" in result
        assert "roundup_amount" in result

    def test_return_values_are_decimal(self):
        result = calculate_roundup(Decimal("237"))
        assert isinstance(result["rounded_up_to"], Decimal)
        assert isinstance(result["roundup_amount"], Decimal)

    def test_amount_plus_roundup_equals_rounded_up_to(self):
        for raw in ["237", "183", "54", "22", "461", "9999", "0.50", "237.50"]:
            amount = Decimal(raw)
            result = calculate_roundup(amount)
            assert amount + result["roundup_amount"] == result["rounded_up_to"]

    def test_roundup_amount_is_never_negative(self):
        for raw in ["10", "20", "100", "500", "237", "9"]:
            result = calculate_roundup(Decimal(raw))
            assert result["roundup_amount"] >= Decimal("0")

    def test_exact_multiples_produce_zero_roundup(self):
        for multiple in [10, 20, 50, 100, 300, 500, 1000]:
            result = calculate_roundup(Decimal(str(multiple)))
            assert result["roundup_amount"] == Decimal("0.00")


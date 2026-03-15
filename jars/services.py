import math
from decimal import Decimal, ROUND_DOWN

_TWO_PLACES = Decimal("0.01")
def calculate_roundup(amount: Decimal) -> dict:
    """
    Round amount up to the nearest ₹10 and return both the rounded value
    and the difference that gets deposited into the jar.

    >>> calculate_roundup(Decimal('237'))
    {'rounded_up_to': Decimal('240.00'), 'roundup_amount': Decimal('3.00')}
    """
    rounded_up_to = Decimal(math.ceil(amount / 10) * 10).quantize(_TWO_PLACES)
    roundup_amount = (rounded_up_to - amount).quantize(_TWO_PLACES)
    return {
        "rounded_up_to": rounded_up_to,
        "roundup_amount": roundup_amount,
    }

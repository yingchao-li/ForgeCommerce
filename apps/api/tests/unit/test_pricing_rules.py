from decimal import Decimal

import pytest

from forge_api.core.money import line_total, q
from forge_api.modules.pricing.service import Ladder, Tier, pick_price


def ladder(base="100.00", list_tiers=(), contract_tiers=()):
    return Ladder(base_price=Decimal(base), list_tiers=[Tier(m, Decimal(p)) for m, p in list_tiers],
                  contract_tiers=[Tier(m, Decimal(p)) for m, p in contract_tiers], contract_name="C" if contract_tiers else None)


def test_base_price_when_no_tiers():
    r = pick_price(ladder(), 7)
    assert (r.unit_price, r.source) == (Decimal("100.00"), "list")


def test_list_tier_applies_at_threshold_and_above():
    l = ladder(list_tiers=[(10, "97.00"), (50, "94.00")])
    assert pick_price(l, 9).unit_price == Decimal("100.00")
    assert pick_price(l, 10).unit_price == Decimal("97.00")
    assert pick_price(l, 49).unit_price == Decimal("97.00")
    assert pick_price(l, 50).unit_price == Decimal("94.00")
    assert pick_price(l, 10_000).source == "list_tier"


def test_contract_overrides_list_when_quantity_reaches_contract_tier():
    l = ladder(list_tiers=[(10, "97.00")], contract_tiers=[(1, "86.00"), (10, "82.00")])
    assert (pick_price(l, 1).unit_price, pick_price(l, 1).source) == (Decimal("86.00"), "contract")
    assert pick_price(l, 10).unit_price == Decimal("82.00")


def test_contract_that_starts_at_higher_quantity_falls_back_to_list_below_it():
    l = ladder(list_tiers=[(10, "97.00")], contract_tiers=[(25, "80.00")])
    assert pick_price(l, 12).unit_price == Decimal("97.00")  # below the contract's first break: public ladder
    assert pick_price(l, 25).unit_price == Decimal("80.00")


def test_quantity_must_be_positive():
    with pytest.raises(ValueError):
        pick_price(ladder(), 0)


@pytest.mark.parametrize("unit,qty,expected", [
    ("19.99", 3, "59.97"), ("0.10", 3, "0.30"), ("33.335", 3, "100.01"), ("1234.565", 1, "1234.57"),
])
def test_money_is_decimal_and_rounds_half_up(unit, qty, expected):
    assert line_total(Decimal(unit), qty) == Decimal(expected)


def test_no_float_drift_across_many_lines():
    total = sum((line_total(Decimal("0.10"), 1) for _ in range(1000)), Decimal("0"))
    assert q(total) == Decimal("100.00")  # 1000 x 0.10 with floats would give 99.9999999...

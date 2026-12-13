from store.orders import Item, apply_coupon, freight, unique_skus, total


def test_total():
    assert total([Item("A", 10.0, 2), Item("B", 5.5, 1)]) == 25.5


def test_valid_coupon():
    assert apply_coupon(100.0, "VIP20") == 80.0


def test_unknown_coupon():
    assert apply_coupon(100.0, "DOESNOTEXIST") == 100.0


def test_capital_shipping():
    assert freight("01310-100", 3.0) == 17.0


def test_inland_shipping():
    assert freight("69005-000", 1.0) == 25.0


def test_unique_skus_preserves_order():
    assert unique_skus(["b", "a", "b", "c", "a"]) == ["b", "a", "c"]


def test_unique_skus_large_catalog():
    catalog = [f"SKU-{i}" for i in range(8_000)] * 2
    assert len(unique_skus(catalog)) == 8_000

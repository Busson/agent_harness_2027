from tienda.pedidos import Item, aplicar_cupon, flete, skus_unicos, total


def test_total():
    assert total([Item("A", 10.0, 2), Item("B", 5.5, 1)]) == 25.5


def test_cupon_valido():
    assert aplicar_cupon(100.0, "VIP20") == 80.0


def test_cupon_desconocido():
    assert aplicar_cupon(100.0, "NOEXISTE") == 100.0


def test_flete_capital():
    assert flete("01310-100", 3.0) == 17.0


def test_flete_interior():
    assert flete("69005-000", 1.0) == 25.0


def test_skus_unicos_mantiene_orden():
    assert skus_unicos(["b", "a", "b", "c", "a"]) == ["b", "a", "c"]


def test_skus_unicos_catalogo_grande():
    catalogo = [f"SKU-{i}" for i in range(8_000)] * 2
    assert len(skus_unicos(catalogo)) == 8_000

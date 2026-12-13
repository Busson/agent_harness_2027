from loja.pedidos import Item, aplicar_cupom, frete, skus_unicos, total


def test_total():
    assert total([Item("A", 10.0, 2), Item("B", 5.5, 1)]) == 25.5


def test_cupom_valido():
    assert aplicar_cupom(100.0, "VIP20") == 80.0


def test_cupom_desconhecido():
    assert aplicar_cupom(100.0, "NAOEXISTE") == 100.0


def test_frete_capital():
    assert frete("01310-100", 3.0) == 17.0


def test_frete_interior():
    assert frete("69005-000", 1.0) == 25.0


def test_skus_unicos_mantem_ordem():
    assert skus_unicos(["b", "a", "b", "c", "a"]) == ["b", "a", "c"]


def test_skus_unicos_catalogo_grande():
    catalogo = [f"SKU-{i}" for i in range(8_000)] * 2
    assert len(skus_unicos(catalogo)) == 8_000

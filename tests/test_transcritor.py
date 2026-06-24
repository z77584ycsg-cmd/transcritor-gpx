"""Testes das funções puras do transcritor."""

from transcritor import juntar_segmentos, extrair_itens, ItemColetado

def test_juntar_segmentos_caso_normal():
    """Vários pedaços viram um parágrafo único, com espaço entre eles."""
    entrada = [" Tampinhas 15,", " isopor,", " plástico 4."]
    resultado = juntar_segmentos(entrada)
    assert resultado == "Tampinhas 15, isopor, plástico 4."

def test_juntar_segmentos_lista_vazia():
    """Sem nenhum espaço, o resultado é uma string vazia (não um erro)."""
    assert juntar_segmentos([]) == ""

def test_juntar_segmentos_remove_espacos_das_pontas():
    """Espaços sobrando no começo/fim de cada pedaço são limpos."""
    entrada = ["  oi  ", "  mundo  "]
    assert juntar_segmentos(entrada) == "oi mundo"

def test_extrair_itens_caso_normal():
    frase = "Tampinhas 15, isopor, plástico 4, microplástico 100."
    resultado = extrair_itens(frase)
    esperado = [
        ItemColetado("Tampinhas", 15),
        ItemColetado("isopor", None),
        ItemColetado("plástico", 4),
        ItemColetado("microplástico", 100),
    ]
    assert resultado == esperado

def test_extrair_itens_sem_numero():
    resultado = extrair_itens("isopor")
    esperado = [ItemColetado("isopor", None)]
    assert resultado == esperado

def test_extrair_itens_limpeza():
    resultado = extrair_itens("plástico 4,, isopor .")
    esperado = [
        ItemColetado("plástico", 4),
        ItemColetado("isopor", None),
    ]
    assert resultado == esperado

def test_extrair_itens_vazio():
    resultado = extrair_itens("")
    esperado = []
    assert resultado == esperado
"""Testes das funções puras do transcritor."""

from transcritor import juntar_segmentos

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
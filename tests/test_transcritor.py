"""Testes das funções puras do transcritor."""

import csv
import pytest
from pathlib import Path
from datetime import datetime, timedelta

from transcritor import (
    extrair_itens,
    filtrar_itens,
    escrever_csv,
    ItemColetado,
    PalavraFala,
    PontoGPX,
    cruzar_no_tempo,
    montar_linhas_csv,
    montar_proveniencia,
    VERSAO,
    ordenar_e_validar_pontos,
    ErroDoUsuario,
)

def _palavras(*pares):
    return [PalavraFala(t, i, i + 0.5) for t, i in pares]


def test_extrair_itens_normal():
    itens = extrair_itens(_palavras(
        ("Tampinhas", 10.0), ("15,", 10.4),
        ("isopor,", 11.0),
        ("plástico", 12.0), ("4,", 12.4),
    ))
    assert itens == [
        ItemColetado("Tampinhas", 15, 10.0),
        ItemColetado("isopor", None, 11.0),
        ItemColetado("plástico", 4, 12.0),
    ]


def test_extrair_itens_sem_numero():
    assert extrair_itens(_palavras(("isopor,", 5.0))) == [
        ItemColetado("isopor", None, 5.0)
    ]


def test_extrair_itens_separa_por_ponto():
    itens = extrair_itens(_palavras(("Canudo.", 7.0), ("Tampinha", 8.0), ("3.", 8.5)))
    assert itens == [
        ItemColetado("Canudo", None, 7.0),
        ItemColetado("Tampinha", 3, 8.0),
    ]


def test_extrair_itens_ultimo_sem_pontuacao():
    itens = extrair_itens(_palavras(("isopor,", 1.0), ("corda", 2.0)))
    assert itens == [
        ItemColetado("isopor", None, 1.0),
        ItemColetado("corda", None, 2.0),  # sem vírgula final -> flush no fim
    ]


def test_extrair_itens_vazio():
    assert extrair_itens([]) == []

def test_extrair_itens_corta_sem_pontuacao():
    # modelo não pontuou: 6 palavras coladas sem vírgula/ponto
    itens = extrair_itens(_palavras(
        ("microplástico", 1.0), ("3", 1.2), ("isopor", 1.4),
        ("tampinha", 1.6), ("lápis", 1.8), ("canudo", 2.0),
    ))
    # teto=4 → corta em vez de virar 1 nome quilométrico; nenhum item gigante
    assert all(len(i.nome.split()) <= 4 for i in itens)
    assert len(itens) >= 2

def test_extrair_itens_descarta_numero_orfao():
    # modelo pôs vírgula antes do número: "...canudo, 2"
    itens = extrair_itens(_palavras(("canudo,", 1.0), ("2,", 1.3)))
    assert itens == [ItemColetado("canudo", None, 1.0)]  # o "2" órfão some

def _cruzar_ingenuo(faladores, pontos):
    """Oráculo O(n×m): para cada objeto varre todos os pontos. Lento mas
    obviamente correto — referência contra a qual a versão rápida é validada."""
    t0 = pontos[0].time
    pares = []
    for obj in faladores:
        horario = t0 + timedelta(seconds=obj.inicio_segundos)
        ponto = min(pontos, key=lambda p: abs((p.time - horario).total_seconds()))
        pares.append((obj, ponto))
    return pares

def test_cruzar_no_tempo_acha_ponto_mais_proximo():
    t0 = datetime(2026, 6, 21, 13, 0, 0)
    ponto_0s = PontoGPX(time=t0, lat=-27.0, lon=-48.0, ele=None)
    ponto_10s = PontoGPX(time=t0 + timedelta(seconds=10), lat=-27.1, lon=-48.1, ele=None)
    ponto_20s = PontoGPX(time=t0 + timedelta(seconds=20), lat=-27.2, lon=-48.2, ele=None)
    pontos = [ponto_0s, ponto_10s, ponto_20s]

    item = ItemColetado(nome="tampinha", quantidade=None, inicio_segundos=11.0)
    pares = cruzar_no_tempo([item], pontos)

    assert pares == [(item, ponto_10s)]  # 11s desempata pro ponto de 10s


def test_cruzar_no_tempo_equivale_ao_ingenuo():
    t0 = datetime(2026, 6, 21, 13, 0, 0)
    pontos = [
        PontoGPX(time=t0 + timedelta(seconds=s), lat=-27.0, lon=-48.0, ele=None)
        for s in range(0, 600, 20)
    ]
    itens = [
        ItemColetado(nome=f"item {s}", quantidade=None, inicio_segundos=float(s))
        for s in (5, 11, 19, 200, 533, 599)
    ]

    assert cruzar_no_tempo(itens, pontos) == _cruzar_ingenuo(itens, pontos)

def test_montar_linhas_csv_granular_e_preserva_none():
    ponto = PontoGPX(time=datetime(2026, 6, 21, 13, 0, 0), lat=-27.5, lon=-48.4, ele=None)
    pares = [
        (ItemColetado("tampinhas", 15, 0.0), ponto),
        (ItemColetado("isopor", None, 0.0), ponto),
    ]
    linhas = montar_linhas_csv(pares)
    assert linhas == [
        {"nome": "tampinhas", "quantidade": 15, "latitude": -27.5, "longitude": -48.4},
        {"nome": "isopor", "quantidade": None, "latitude": -27.5, "longitude": -48.4},
    ]

def test_montar_proveniencia_campos_estaveis():
    meta = montar_proveniencia(
        audio=Path("audios_teste/teste_1.m4a"),
        gpx=Path("coleta_1.gpx"),
        modelo="small",
    )

    assert meta["versao_transcritor"] == VERSAO
    assert meta["modelo_whisper"] == "small"
    assert meta["audio_origem"] == "teste_1.m4a"
    assert meta["gpx_origem"] == "coleta_1.gpx"
    assert "gerado_em" in meta
    assert meta["schema"]["colunas"] == ["nome", "quantidade", "latitude", "longitude"]
    assert "quantidade_null" in meta["schema"]
    assert meta["versao_faster_whisper"]  # existe e não-vazio
    assert meta["decode"] == {
        "vad_filter": True,
        "condition_on_previous_text": False,
        "word_timestamps": True,
        "language": "pt",
    }

def test_filtrar_remove_ruido_puro():
    itens = [
        ItemColetado("isopor", None, 1.0),
        ItemColetado("vai pegar sim", None, 2.0),
        ItemColetado("tampinha", 5, 3.0),
    ]
    assert filtrar_itens(itens) == [
        ItemColetado("isopor", None, 1.0),
        ItemColetado("tampinha", 5, 3.0),
    ]


def test_filtrar_preserva_substantivo_com_ruido():
    # "pega esse isopor" tem um substantivo de conteúdo -> sobrevive.
    # Este é o circuito do falso positivo: descartar isso perderia coleta
    # em silêncio. O teste normal nunca exercita essa borda.
    itens = [ItemColetado("pega esse isopor", None, 1.0)]
    assert filtrar_itens(itens) == itens


def test_filtrar_vazio():
    assert filtrar_itens([]) == []

def test_csv_tem_schema_estavel(tmp_path):
    ponto = PontoGPX(time=datetime(2026, 6, 21, 13, 0, 0), lat=-27.5, lon=-48.4, ele=None)
    pares = [(ItemColetado("isopor", None, 0.0), ponto)]
    linhas = montar_linhas_csv(pares)

    caminho = tmp_path / "saida.csv"
    escrever_csv(caminho, linhas)

    with caminho.open(encoding="utf-8-sig", newline="") as f:
        cabecalho = next(csv.reader(f))

    assert cabecalho == ["nome", "quantidade", "latitude", "longitude"]

def test_ordenar_e_validar_pontos_ordena():
    t0 = datetime(2026, 6, 21, 13, 0, 0)
    fora_de_ordem = [
        PontoGPX(time=t0 + timedelta(seconds=20), lat=-27.2, lon=-48.2, ele=None),
        PontoGPX(time=t0, lat=-27.0, lon=-48.0, ele=None),
        PontoGPX(time=t0 + timedelta(seconds=10), lat=-27.1, lon=-48.1, ele=None),
    ]
    ordenados = ordenar_e_validar_pontos(fora_de_ordem)
    assert [p.time for p in ordenados] == [
        t0, t0 + timedelta(seconds=10), t0 + timedelta(seconds=20),
    ]


def test_ordenar_e_validar_pontos_descarta_sem_tempo():
    t0 = datetime(2026, 6, 21, 13, 0, 0)
    pontos = [
        PontoGPX(time=None, lat=-27.0, lon=-48.0, ele=None),
        PontoGPX(time=t0, lat=-27.1, lon=-48.1, ele=None),
    ]
    assert ordenar_e_validar_pontos(pontos) == [
        PontoGPX(time=t0, lat=-27.1, lon=-48.1, ele=None)
    ]


def test_ordenar_e_validar_pontos_vazio_levanta():
    with pytest.raises(ErroDoUsuario):
        ordenar_e_validar_pontos([PontoGPX(time=None, lat=-27.0, lon=-48.0, ele=None)])
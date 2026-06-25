"""
Transcritor GPX - transcreve áudio e cruza com localização de um arquivo GPX.

Fatia 1: validação dos arquivos de entrada antes de qualquer trabalho pesado.
A transcrição em si ainda não foi implementada.
"""

import argparse
import sys
import re
import csv
import json
VERSAO = "0.4.0"
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from faster_whisper import WhisperModel
from bisect import bisect_left

@dataclass
class PontoGPX:
    """Um ponto de localização lido do GPX: quando, onde e a que altura."""
    time: datetime
    lat: float
    lon: float
    ele: float | None  # altitude é opcional, nem todo GPX tem

@dataclass
class TrechoFala:
    """Um trecho de fala transcrito: o texto e quando ele começa/termina.

    O tempo (em segundos desde o início do áudio) é o que permite cruzar cada trecho
    com o ponto GPX mais próximo no tempo.
    """
    texto: str
    inicio_segundos: float
    fim_segundos: float

@dataclass
class ItemColetado:
    nome: str
    quantidade: int | None

@dataclass
class PalavraFala:
    """Uma palavra transcrita com seu tempo próprio. É a granularidade mais
    fina que o modelo fornece (word_timestamps=True) — a base para dar a cada
    item ditado a sua própria coordenada."""
    texto: str
    inicio_segundos: float
    fim_segundos: float

@dataclass
class ItemColetado:
    nome: str
    quantidade: int | None
    inicio_segundos: float  # tempo do item = início da sua 1ª palavra

def extrair_itens(texto: str) -> list[ItemColetado]:
    """Extrai itens (nome + quantidade opcional) de um trecho transcrito.

    Espera o formato ditado: itens separados por vírgula, com a quantidade
    — quando houver — no fim de cada item ("plástico 4"). Itens sem número
    viram quantidade None ("isopor").

    NÃO faz (limitações conscientes, Pilar 3):
    - não distingue item real de comentário/ruído ("vai pegar sim" vira item);
    - não corrige erro de transcrição (vento comendo consoante);
    - não trata número por extenso ("quinze") nem número antes do nome.
    """
    itens: list[ItemColetado] = []
    for pedaco in texto.split(","):
        pedaco = pedaco.strip(" .")
        if pedaco == "":
            continue
        m = re.search(r"(\d+)\s*$", pedaco)
        if m is None:
            nome = pedaco
            quantidade = None
        else:
            nome = pedaco[:m.start(1)].strip()
            quantidade = int(m.group(1))
        itens.append(ItemColetado(nome, quantidade))
    return itens

def montar_linhas_csv(
    pares: list[tuple[TrechoFala, PontoGPX]],
) -> list[dict]:
    """Transforma os pares (fala, ponto) em linhas granulares: uma por item.

    Função PURA: não escreve arquivo, só produz os registros. Cada item de
    cada trecho vira uma linha com nome, quantidade e coordenada do ponto.
    """
    linhas: list[dict] = []
    for trecho, ponto in pares:
        for item in extrair_itens(trecho.texto):
            linhas.append({
                "nome": item.nome,
                "quantidade": item.quantidade,
                "latitude": ponto.lat,
                "longitude": ponto.lon,
            })
    return linhas

class ErroDoUsuario(Exception): #um carro é um veículo, um cachorro é um animal, ErroDoUsuario é uma Exception. x=y
    """Erro previsível, com mensagem clara para a pessoa que usa o programa.
    Diferente de um erro inesperado (bug): esta é uma condição que sabíamos
    que podia acontecer, como um arquivo que não existe.
    """

def validar_audio(caminho: Path) -> None:
    """Confere se o arquivo de áudio existe. Falha cedo e com clareza se não."""
    if not caminho.exists():
        raise ErroDoUsuario(f"Arquivo de áudio não encontrado: \n {caminho}\n"
                            "Verifique o caminho ou passe outro com --audio."
                            )
    
def ler_gpx(caminho: Path) -> list[PontoGPX]:
    """Lê um arquivo GPX e devolve a lista de pontos de localização.

    Função com EFEITO COLATERAL: abre e lê um arquivo do disco.
    O parsing do XML fica a cargo da biblioteca gpxpy.
    """
    import gpxpy

    with caminho.open("r", encoding="utf-8") as arquivo:
        gpx = gpxpy.parse(arquivo)

    pontos: list[PontoGPX] = []
    for trilha in gpx.tracks:
        for segmento in trilha.segments:
            for p in segmento.points:
                pontos.append(PontoGPX(
                    time=p.time,
                    lat=p.latitude,
                    lon=p.longitude,
                    ele=p.elevation,
                ))
    return pontos

def transcrever(caminho: Path, modelo: str) -> list[TrechoFala]:
    """Transcreve um áudio e devolve a lista de trechos de fala.

    Esta função tem EFEITO COLATERAL: carrega um modelo pesado e lê o disco.
    Por isso ela é difícil de testar automaticamente — e está separada de
    propósito da lógica pura (ver `juntar_segmentos`).
    """
    print(f"Carregando modelo '{modelo}' (na 1ª vez, baixa os pesos)...")
    whisper = WhisperModel(modelo, device="cpu", compute_type="int8")

    print("Transcrevendo... (pode levar alguns segundos)")
    segmentos, _info = whisper.transcribe(
        str(caminho),
        language="pt",
        vad_filter=True,
        condition_on_previous_text=False,
    )

    trechos: list[TrechoFala] = []
    for segmento in segmentos:
        trechos.append(TrechoFala(
            texto=segmento.text.strip(),
            inicio_segundos=segmento.start,
            fim_segundos=segmento.end,
        ))
    return trechos

def cruzar_fala_com_local(
    trechos: list[TrechoFala],
    pontos: list[PontoGPX],
) -> list[tuple[TrechoFala, PontoGPX]]:
    """Associa cada trecho de fala ao ponto GPX mais próximo no tempo.

    Função PURA: recebe as duas listas e devolve os pares, sem tocar disco
    nem rede. Por isso é testável — e será testada.

    Complexidade O(n×m): para cada trecho varre todos os pontos. Aceitável
    para o volume real (dezenas a milhares de trechos × centenas de pontos
    numa caminhada). Não otimizado de propósito (Pilar 2).
    """
    t0 = pontos[0].time  # horário do 1º ponto = instante zero do áudio

    pares: list[tuple[TrechoFala, PontoGPX]] = []
    for trecho in trechos:
        horario_fala = t0 + timedelta(seconds=trecho.inicio_segundos)
        ponto_mais_proximo = min(
            pontos,
            key=lambda p: abs((p.time - horario_fala).total_seconds()),
        )
        pares.append((trecho, ponto_mais_proximo))
    return pares

def cruzar_fala_com_local_rapido(
    trechos: list[TrechoFala],
    pontos: list[PontoGPX],
) -> list[tuple[TrechoFala, PontoGPX]]:
    """Igual a cruzar_fala_com_local, mas O(n log m) via busca binária.

    Pressupõe `pontos` ordenado por tempo (o ler_gpx já entrega assim).
    Mantida ao lado da versão ingênua de propósito: a ingênua é o oráculo
    do teste de equivalência (Pilar 2 + Pilar 4).
    """
    t0 = pontos[0].time
    tempos = [p.time for p in pontos]
    pares: list[tuple[TrechoFala, PontoGPX]] = []
    for trecho in trechos:
        horario_fala = t0 + timedelta(seconds=trecho.inicio_segundos)
        i = bisect_left(tempos, horario_fala)

        candidatos = []
        if i > 0:
            candidatos.append(pontos[i - 1])
        if i < len(pontos):
            candidatos.append(pontos[i])

        ponto_mais_proximo = min(
            candidatos,
            key=lambda p: abs((p.time - horario_fala).total_seconds()),
        )
        pares.append((trecho, ponto_mais_proximo))
    return pares

def juntar_segmentos(textos: list[str]) -> str:
    """Junta os pedaços de texto num parágrafo limpo.

    Esta função é PURA: recebe uma lista de textos e devolve uma string,
    sem tocar em disco, rede ou modelo. Por isso é fácil de testar — e será,
    na próxima fatia.
    """
    return " ".join(texto.strip() for texto in textos).strip()

def escrever_csv(caminho: Path, linhas: list[dict]) -> None:
    """Escreve as linhas granulares num CSV. Efeito colateral: toca disco."""
    colunas = ["nome", "quantidade", "latitude", "longitude"]
    with caminho.open("w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=colunas)
        escritor.writeheader()
        escritor.writerows(linhas)

def montar_proveniencia(audio: Path, gpx: Path, modelo: str) -> dict:
    """Metadados de COMO a saída foi gerada

    Função PURA quanto à lógica, mas lê o relógio — o timestamp é o único
    ponto não-determinístico, isolado aqui de propósito.
    """
    return {
        "versao_transcritor": VERSAO,
        "modelo_whisper": modelo,
        "gerado_em": datetime.now(timezone.utc).isoformat(),
        "audio_origem": audio.name,
        "gpx_origem": gpx.name,
    }

def escrever_json(caminho: Path, proveniencia: dict, linhas: list[dict]) -> None:
    """Escreve um JSON autossuficiente: COMO foi gerado + os dados (Pilar 5)."""
    payload = {"proveniencia": proveniencia, "itens": linhas}
    with caminho.open("w", encoding="utf-8") as arquivo:
        json.dump(payload, arquivo, ensure_ascii=False, indent=2)

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Transcreve um áudio e cruza com pontos de um GPX."
    )
    parser.add_argument("--audio", required=True, help="Caminho do arquivo de áudio.")
    parser.add_argument("--model", default="small",
                        help="Modelo Whisper: tiny, base, small, medium, large-v3.")
    parser.add_argument("--gpx", required=True, help="Caminho do arquivo GPX.")
    args = parser.parse_args()

    audio = Path(args.audio)
    gpx_caminho = Path(args.gpx)

    try:
        validar_audio(audio)
        print(f"Áudio validado: {audio}")

        if not gpx_caminho.exists():
            raise ErroDoUsuario(f"Arquivo GPX não encontrado:\n {gpx_caminho}\n"
                                "Verifique o caminho ou passe outro com --gpx.")

        trechos = transcrever(audio, modelo=args.model)

        pontos = ler_gpx(gpx_caminho)
        pares = cruzar_fala_com_local_rapido(trechos, pontos)

        linhas = montar_linhas_csv(pares)
        proveniencia = montar_proveniencia(audio, gpx_caminho, args.model)

        nome_base = audio.stem
        saida_csv = Path(f"{nome_base}.csv")
        saida_json = Path(f"{nome_base}.json")
        escrever_csv(saida_csv, linhas)
        escrever_json(saida_json, proveniencia, linhas)
        print(f"Coleta salva: {saida_csv} e {saida_json}  ({len(linhas)} itens)")

    except ErroDoUsuario as erro:
        print(f"\nERRO: {erro}\n", file=sys.stderr)
        sys.exit(1)
if __name__ == "__main__":
    main()
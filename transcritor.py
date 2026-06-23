"""
Transcritor GPX - transcreve áudio e cruza com localização de um arquivo GPX.

Fatia 1: validação dos arquivos de entrada antes de qualquer trabalho pesado.
A transcrição em si ainda não foi implementada.
"""

import argparse
import sys
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime
from faster_whisper import WhisperModel

@dataclass
class PontoGPX:
    """Um ponto de localização lido do GPX: quando, onde e a que altura."""
    time: datetime
    lat: float
    lon: float
    ele: float | None  # altitude é opcional, nem todo GPX tem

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

def transcrever(caminho: Path, modelo: str) -> str:
    """Transcreve um áudio e devolve o texto corrido.

    Esta função tem EFEITO COLATERAL: carrega um modelo pesado e lê o disco.
    Por isso ela é difícil de testar automaticamente — e está separada de
    propósito da lógica pura (ver `juntar_segmentos`).
    """
    print(f"Carregando modelo '{modelo}' (na 1ª vez, baixa os pesos)...")
    whisper = WhisperModel(modelo, device="cpu", compute_type="int8")

    print("Transcrevendo... (pode levar alguns segundos)")
    segmentos, _info = whisper.transcribe(str(caminho), language="pt")

    # segmentos é um gerador: cada item é um pedaço da fala com .text
    textos = [segmento.text for segmento in segmentos]
    return juntar_segmentos(textos)

def juntar_segmentos(textos: list[str]) -> str:
    """Junta os pedaços de texto num parágrafo limpo.

    Esta função é PURA: recebe uma lista de textos e devolve uma string,
    sem tocar em disco, rede ou modelo. Por isso é fácil de testar — e será,
    na próxima fatia.
    """
    return " ".join(texto.strip() for texto in textos).strip()

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Transcreve um áudio e cruza com pontos de um GPX."
    )
    parser.add_argument("--audio", required=True, help="Caminho do arquivo de áudio.")
    parser.add_argument("--model", default="small",
                        help="Modelo Whisper: tiny, base, small, medium, large-v3.")
    args = parser.parse_args()

    audio = Path(args.audio)

    try:
        validar_audio(audio)
    except ErroDoUsuario as erro:
        print(f"\nERRO: {erro}\n", file=sys.stderr)
        sys.exit(1)
    
    print(f"Áudio validado: {audio}")

    texto = transcrever(audio, modelo=args.model)
    print("--- TRANSCRIÇÃO ---")
    print(texto)

if __name__ == "__main__":
    main()
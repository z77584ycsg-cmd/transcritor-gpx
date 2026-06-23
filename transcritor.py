"""
Transcritor GPX - transcreve áudio e cruza com localização de um arquivo GPX.

Fatia 1: validação dos arquivos de entrada antes de qualquer trabalho pesado.
A transcrição em si ainda não foi implementada.
"""

import argparse
import sys
from pathlib import Path
from faster_whisper import WhisperModel


class ErroDoUsuario(Exception):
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
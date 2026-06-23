"""
Transcritor GPX - transcreve áudio e cruza com localização de um arquivo GPX.

Fatia 1: validação dos arquivos de entrada antes de qualquer trabalho pesado.
A transcrição em si ainda não foi implementada.
"""

import argparse
import sys
from pathlib import Path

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
    
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Transcreve um áudio e cruza com pontos de um GPX."
    )
    parser.add_argument("--audio", required=True, help="Caminho do arquivo de áudio.")
    args = parser.parse_args()

    audio = Path(args.audio)

    try:
        validar_audio(audio)
    except ErroDoUsuario as erro:
        print(f"\nERRO: {erro}\n", file=sys.stderr)
        sys.exit(1)
    
    print(f"Áudio validado: {audio}")
    print("(transcrição ainda não implementada)")

if __name__ == "__main__":
    main()
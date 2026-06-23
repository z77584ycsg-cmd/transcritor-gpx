"""
Transcritor GPX - transcreve áudio e cruza com localização de um arquivo GPX.

Fatia 0: esqueleto mínimo. Ainda não transcreve nada; só prova que o programa roda e recebe argumentos da linha de comando.
"""

import argparse

def main() -> None:
    parser = argparse.ArgumentParser(description="Transcreve um áudio e cruza com pontos de um GPX.")
    parser.add_argument("--audio", help="Caminho do arquivo de áudio.")
    args = parser.parse_args()

    print ("Programa iniciado.")
    print(f"Áudio recebido: {args.audio}")

if __name__ == "__main__":
    main()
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
VERSAO = "0.5.0"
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

def extrair_itens(palavras: list[PalavraFala]) -> list[ItemColetado]:
    """Agrupa palavras em itens (nome + quantidade opcional + tempo).

    Delimitador de item: palavra terminando em ',' ou '.'. O tempo do item é
    o início da sua 1ª palavra. Item final sem pontuação é fechado no flush.

    Limitações conscientes: não filtra ruído/repetição; não corrige
    transcrição; não trata número por extenso; número solto vira item de nome
    vazio (raro — o fluxo contínuo de palavras costuma colá-lo ao nome anterior).
    """
    itens: list[ItemColetado] = []
    buffer: list[str] = []
    inicio_item: float | None = None
    LIMITE_PALAVRAS = 4

    def flush() -> None:
        nonlocal inicio_item
        texto = " ".join(buffer).strip()
        if texto:
            m = re.search(r"(\d+)\s*$", texto)
            if m is None:
                nome, quantidade = texto, None
            else:
                nome = texto[:m.start(1)].strip()
                quantidade = int(m.group(1))
            if nome:  # número órfão (nome vazio) é ruído de pontuação → descarta
                itens.append(ItemColetado(nome, quantidade, inicio_item))
        buffer.clear()
        inicio_item = None

    for p in palavras:
        if not buffer:
            inicio_item = p.inicio_segundos
        token = p.texto.strip()
        fecha = token.endswith((",", "."))
        token = token.rstrip(",.").strip()
        if token:
            buffer.append(token)
        if fecha or len(buffer) >= LIMITE_PALAVRAS:
            flush()
    flush()  # último item sem pontuação final

    return itens

def montar_linhas_csv(
    pares: list[tuple[ItemColetado, PontoGPX]],
) -> list[dict]:
    """Transforma pares (item, ponto) em linhas de CSV — uma por item.

    Pura. Cada item já vem com sua própria coordenada (granularidade fina): o laço por trecho saiu daqui e virou cruzamento por item no main.
    """
    linhas: list[dict] = []
    for item, ponto in pares:
        linhas.append({
            "nome": item.nome,
            "quantidade": item.quantidade,
            "latitude": ponto.lat,
            "longitude": ponto.lon,
        })
    return linhas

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

def ordenar_e_validar_pontos(pontos: list[PontoGPX]) -> list[PontoGPX]:
    """Descarta pontos sem timestamp e ordena o resto por tempo.

    PURA. Garante a invariante de que o cruzamento depende: pontos sem `time`
    quebrariam o sort/bisect e o t0; sem nenhum ponto datado não há âncora
    temporal. Cobre dois buracos no mesmo cheque: GPX sem trkpt e GPX sem
    timestamp — ambos viram lista vazia depois do filtro.

    Limitação consciente: assume timezone consistente entre os pontos.
    Misturar naive/aware levantaria TypeError no sort — fora deste passo.
    """
    com_tempo = [p for p in pontos if p.time is not None]
    if not com_tempo:
        raise ErroDoUsuario(
            "GPX sem pontos com timestamp utilizável.\n"
            "O cruzamento no tempo precisa de pelo menos um ponto datado."
        )
    return sorted(com_tempo, key=lambda p: p.time)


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
        return ordenar_e_validar_pontos(pontos)

def transcrever(caminho: Path, modelo: str) -> list[PalavraFala]:
    """Transcreve um áudio e devolve a lista de PALAVRAS com tempo próprio.

    Efeito colateral: carrega modelo pesado e lê disco. word_timestamps=True
    dá o tempo de cada palavra — a granularidade que cada item precisa para
    ganhar sua própria coordenada.
    """
    print(f"Carregando modelo '{modelo}' (na 1ª vez, baixa os pesos)...")
    whisper = WhisperModel(modelo, device="cpu", compute_type="int8")

    print("Transcrevendo... (pode levar alguns minutos)")
    segmentos, _info = whisper.transcribe(
        str(caminho),
        language="pt",
        vad_filter=True,
        condition_on_previous_text=False,
        word_timestamps=True,
    )

    palavras: list[PalavraFala] = []
    for segmento in segmentos:
        for w in (segmento.words or []):
            palavras.append(PalavraFala(
                texto=w.word,
                inicio_segundos=w.start,
                fim_segundos=w.end,
            ))
    return palavras

def cruzar_fala_com_local(
    trechos: list[TrechoFala],
    pontos: list[PontoGPX],
) -> list[tuple[TrechoFala, PontoGPX]]:
    """Associa cada trecho de fala ao ponto GPX mais próximo no tempo.

    Função PURA: recebe as duas listas e devolve os pares, sem tocar disco
    nem rede. Por isso é testável — e será testada.

    Complexidade O(n×m): para cada trecho varre todos os pontos. Aceitável
    para o volume real (dezenas a milhares de trechos × centenas de pontos
    numa caminhada). Não otimizado de propósito.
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
    do teste de equivalência.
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

def cruzar_itens_com_local(
    itens: list[ItemColetado],
    pontos: list[PontoGPX],
) -> list[tuple[ItemColetado, PontoGPX]]:
    """Associa cada ITEM ao ponto GPX mais próximo no tempo (O(n log m)).

    Mesma mecânica da busca binária por trecho, mas no grão do item: cada
    item carrega seu inicio_segundos, então ganha sua própria coordenada.
    """
    t0 = pontos[0].time
    tempos = [p.time for p in pontos]
    pares: list[tuple[ItemColetado, PontoGPX]] = []
    for item in itens:
        horario = t0 + timedelta(seconds=item.inicio_segundos)
        i = bisect_left(tempos, horario)

        candidatos = []
        if i > 0:
            candidatos.append(pontos[i - 1])
        if i < len(pontos):
            candidatos.append(pontos[i])

        ponto = min(candidatos, key=lambda p: abs((p.time - horario).total_seconds()))
        pares.append((item, ponto))
    return pares

# Tokens de preenchimento (fala que não nomeia item): verbos de ação da
# ditada, afirmações, dêixis. Lista semente, a calibrar com dados de campo.
TOKENS_RUIDO = {
    "vai", "pega", "pegar", "pego", "sim", "não", "nao", "aqui", "ali",
    "aí", "ai", "ó", "isso", "esse", "essa", "é", "e", "só", "so",
    "tá", "ta", "deixa", "esquece", "opa",
}

def filtrar_itens(itens: list[ItemColetado]) -> list[ItemColetado]:
    """Remove itens que são ruído de fala, não coleta real.

    Regra conservadora: descarta um item só se TODOS os tokens do seu nome
    estão em TOKENS_RUIDO. Item real é substantivo de conteúdo, nunca composto
    apenas de preenchimento. Na dúvida, deixa passar (falso positivo perde
    dado em silêncio; lixo que escapa é visível e apagável).

    PURA: list[ItemColetado] -> list[ItemColetado].

    Limitação consciente: não pega ruído que contenha um substantivo
    plausível ("pega esse isopor" sobrevive). Não trata repetição (decisão
    separada). Alavanca primária é a ditada (protocolo), não este filtro.
    """
    limpos: list[ItemColetado] = []
    for item in itens:
        tokens = item.nome.lower().split()
        if tokens and all(t in TOKENS_RUIDO for t in tokens):
            continue  # tudo ruído → não é coleta
        limpos.append(item)
    return limpos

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
        "schema": {
            "colunas": ["nome", "quantidade", "latitude", "longitude"],
            "quantidade_null": "nao foi ditado numero; 1 item implicito (NAO e zero)",
        },
    }

def escrever_json(caminho: Path, proveniencia: dict, linhas: list[dict]) -> None:
    """Escreve um JSON autossuficiente: COMO foi gerado + os dados."""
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

        palavras = transcrever(audio, modelo=args.model)
        itens = extrair_itens(palavras)
        itens = filtrar_itens(itens)

        pontos = ler_gpx(gpx_caminho)
        pares = cruzar_itens_com_local(itens, pontos)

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
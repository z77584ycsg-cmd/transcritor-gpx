# diagnostico_segmentos.py — descartável; enxerga os tempos crus dos trechos
import sys
import json
from transcritor import transcrever
from pathlib import Path

CAMINHO = sys.argv[1]  # uso: python diagnostico_segmentos.py <caminho_do_audio>
nome_saida = f"segmentos_{Path(CAMINHO).stem}.json"

trechos = transcrever(CAMINHO, "medium")  # lento (minutos); roda UMA vez

dump = [
    {"i": i, "inicio": t.inicio_segundos, "fim": t.fim_segundos, "texto": t.texto}
    for i, t in enumerate(trechos)
]

with open(nome_saida, "w", encoding="utf-8") as f:
    json.dump(dump, f, ensure_ascii=False, indent=2)

# ground truth: isqueiro 1:01:45=3705s ... tampinha 1:02:14=3734s
JANELA = (3690, 3760)
print(f"\n{len(trechos)} trechos salvos em {nome_saida}")
print("--- trechos na janela do ground truth ---")
for d in dump:
    if JANELA[0] <= d["inicio"] <= JANELA[1]:
        print(f'[{d["inicio"]:.1f}s -> {d["fim"]:.1f}s] {d["texto"]}')
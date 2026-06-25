# diagnostico_segmentos.py — descartável; enxerga os tempos crus dos trechos
import json
from transcritor import transcrever

CAMINHO = r"C:\Users\pedro\OneDrive\Documents\extrair_audio\Coleta\coleta_1.m4a"

trechos = transcrever(CAMINHO, "medium")  # lento (minutos); roda UMA vez

dump = [
    {"i": i, "inicio": t.inicio_segundos, "fim": t.fim_segundos, "texto": t.texto}
    for i, t in enumerate(trechos)
]

with open("segmentos_coleta_1.json", "w", encoding="utf-8") as f:
    json.dump(dump, f, ensure_ascii=False, indent=2)

# ground truth: isqueiro 1:01:45=3705s ... tampinha 1:02:14=3734s
JANELA = (3690, 3760)
print(f"\n{len(trechos)} trechos salvos em segmentos_coleta_1.json")
print("--- trechos na janela do ground truth ---")
for d in dump:
    if JANELA[0] <= d["inicio"] <= JANELA[1]:
        print(f'[{d["inicio"]:.1f}s -> {d["fim"]:.1f}s] {d["texto"]}')
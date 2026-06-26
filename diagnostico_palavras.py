# diagnostico_palavras.py — descartável; tempo de cada PALAVRA na janela do ground truth
import sys
import json
from faster_whisper import WhisperModel
from pathlib import Path

CAMINHO = sys.argv[1]  # uso: python diagnostico_palavras.py <caminho_do_audio>
nome_saida = f"palavras_{Path(CAMINHO).stem}.json"

modelo = WhisperModel("medium", device="cpu", compute_type="int8")
segmentos, _ = modelo.transcribe(
    CAMINHO, language="pt",
    vad_filter=True, condition_on_previous_text=False,
    word_timestamps=True,
)

palavras = []
for seg in segmentos:
    for w in (seg.words or []):
        palavras.append({"inicio": round(w.start, 1),
                         "fim": round(w.end, 1),
                         "palavra": w.word})

with open(nome_saida, "w", encoding="utf-8") as f:
    json.dump(palavras, f, ensure_ascii=False, indent=2)

print(f"{len(palavras)} palavras salvas.")
print("--- palavras entre 3650s e 3760s (isqueiro/tampinha) ---")
for p in palavras:
    if 3650 <= p["inicio"] <= 3760:
        print(f'[{p["inicio"]:.1f}s] {p["palavra"]}')
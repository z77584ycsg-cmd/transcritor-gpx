# Progresso do Projeto — transcritor-gpx

> Documento de handoff / estado do projeto. Serve para (1) retomar o trabalho
> em um novo chat sem recarregar todo o histórico e (2) documentar onde o
> projeto está, para qualquer pessoa (ou eu, no futuro) que abrir o repositório.

---

## BLOCO 1 — Estado do projeto

### O que é
Ferramenta de linha de comando (Python) que transcreve um áudio com **Whisper
local** (faster-whisper, 100% offline) e cruza cada item ditado com os pontos de
um arquivo **GPX**, para georreferenciar o que foi coletado. Caso de uso real:
levantamento de lixo de praia, ditando os itens encontrados enquanto um app
grava o trajeto.

Dois objetivos, nesta ordem:
1. **Aprender boas práticas de programação** (objetivo principal).
2. Tornar o projeto utilizável (secundário).

### Ambiente (confirmado, funcionando)
- **SO/terminal:** Windows + PowerShell.
- **Python 3.14.6**, Git na branch `master`, FFmpeg presente, VS Code.
- **venv** ativo (`.venv`); ativar com `.\.venv\Scripts\Activate.ps1`.
- **Libs:** `faster-whisper` (execução), `gpxpy==1.6.2` (travado com `==`, Pilar 5),
  `pytest` (dev). `bisect`, `argparse`, `dataclasses` da stdlib.

### Pipeline atual (`transcritor.py`, VERSAO = "0.5.0")
`main` executa, em ordem:
`validar_audio` → checa GPX → `transcrever` (palavras) → `extrair_itens` →
`ler_gpx` → `cruzar_itens_com_local` → `montar_linhas_csv` →
`escrever_csv` + `escrever_json` (com proveniência).

Saída: `<nome_audio>.csv` (uma linha por item: nome, quantidade, lat, lon) e
`<nome_audio>.json` (proveniência + itens).

### Inventário de funções
- **Dataclasses:** `PontoGPX(time, lat, lon, ele)`, `TrechoFala`,
  `PalavraFala(texto, inicio_segundos, fim_segundos)`,
  `ItemColetado(nome, quantidade, inicio_segundos)`.
- **`extrair_itens(palavras)`** — PURA. Parser por palavra: acumula num buffer até
  bater delimitador (palavra terminando em `,` **ou** `.`); `flush` monta o
  `ItemColetado` com tempo = início da 1ª palavra do grupo. Teto
  `LIMITE_PALAVRAS = 4` força flush quando o modelo não pontua (rede de
  segurança). Descarta número órfão (nome vazio = ruído de pontuação).
- **`transcrever(caminho, modelo)`** — EFEITO COLATERAL. `word_timestamps=True`,
  `vad_filter=True`, `condition_on_previous_text=False`. Devolve `list[PalavraFala]`.
- **`ler_gpx(caminho)`** — efeito colateral (lê disco). Entrega pontos ordenados
  por tempo.
- **`cruzar_fala_com_local`** (ingênua, O(n×m)) + **`cruzar_fala_com_local_rapido`**
  (bisect, O(n log m), por trecho) — mantidas como **par de equivalência**: a
  ingênua é o oráculo do teste da rápida (Pilar 2 + 4).
- **`cruzar_itens_com_local(itens, pontos)`** — bisect, O(n log m), **por item**.
  Caminho de produção. Reúsa a mecânica do bisect no grão do item: cada item
  carrega seu `inicio_segundos`, então ganha sua própria coordenada.
- **`montar_linhas_csv(pares)`** — PURA, uma linha por item.
- **`escrever_csv`**, **`montar_proveniencia`** (PURA, só lê o relógio),
  **`escrever_json`** — saída + proveniência (Pilar 5).
- `ErroDoUsuario`, `validar_audio` — fail fast com mensagem acionável (Pilar v1).

> **Limpeza Fatia 5:** `juntar_segmentos` (resíduo da Fatia 1, sem chamador)
> foi removida junto com seus 3 testes.

### Testes (11, todos verdes)
- `extrair_itens`: normal, sem_numero, separa_por_ponto, ultimo_sem_pontuacao,
  vazio, corta_sem_pontuacao (teto), descarta_numero_orfao.
- `cruzar`: acha_ponto_mais_proximo, rapido_equivale_ao_ingenuo (equivalência).
- `montar_linhas_csv_granular_e_preserva_none`.
- `montar_proveniencia_campos_estaveis`.

### Estado do Git
- Branch `master`. Último marco: **Fatia 5 fechada** (alinhamento por palavra).
- Commit anterior relevante: `c8919ac` (granularidade ditado×coordenada +
  os dois `diagnostico_*.py`).

---

## BLOCO 1.5 — Investigação da Fatia 5 (alinhamento temporal)

O teste de campo real (`coleta_1`: áudio + GPX da mesma coleta) revelou que
8 itens caíam na **mesma** coordenada (`-27.52692, -48.41890`) apesar de ~30s de
distância real. Investigação fechou assim:

### Débito nº1 — PAGO (e a hipótese registrada foi FALSIFICADA pelo dado)
- **Hipótese antiga:** o `vad_filter` reportaria timestamps relativos ao áudio
  recortado (sem o silêncio), desalinhando o cruzamento.
- **Falsificada:** o faster-whisper restaura os timestamps ao relógio do áudio
  original (`SpeechTimestampsMap`). Os tempos **por palavra** bateram com o ground
  truth cronometrado a olho nu com erro **sub-segundo**:
  isqueiro 3705,6s (gt 3705), latinha 3715,4s (gt 3715), tampinha 3733,9s (gt 3734).
- **Princípio que ficou:** a *forma* do sintoma tem que casar com a *forma* da
  causa. Um offset é uma **translação** (preserva distância → desloca, não colapsa).
  O sintoma era **colapso** → não vinha de offset, vinha de **granularidade**: o
  cruzamento era por trecho, e o trecho `i=22` tinha 383s (~6 min) com 8 itens
  dentro. Todos herdavam a coordenada do início do trecho.
- **Correção:** cruzar **por item** usando `word_timestamps`. Validado em campo —
  isqueiro e tampinha agora em coordenadas distintas.
- **Morto de vez:** o `--offset-seconds` que o handoff previa resolveria um
  problema que não existe (deslocamento), não o que existia (colapso).

### Débito nº2 — PAGO (no mesmo refactor)
Parser por palavra separa item em `,` **e** `.`. Resolve "Canudo. Tampinha." e os
itens colados por ponto que o `large` produzia. O `split(",")` antigo era cego ao
ponto; o parser por palavra não é.

### Limitações conscientes (Pilar 3, documentadas)
- **Fronteira em trecho sem pontuação:** quando o modelo não pontua, o teto de 4
  palavras fatia em fronteiras **heurísticas, não reais** — troca 1 item-monstro
  por vários grosseiros (perda menor que engolir tudo num nome só). É **limite do
  modelo, não bug**. A alavanca real é a ditada (ver protocolo), não o parser.
- Não trata número por extenso, número antes do nome, nem corrige transcrição.

---

## BLOCO 1.6 — Protocolo de captura (decisão de campo, NOVO)

Causa-raiz do defeito de fronteira = ditada em rajada contínua (o Whisper só
pontua quando ouve pausa). Ajustar a captura é mais barato e robusto que qualquer
heurística de parser (não enxugar gelo). Próximas coletas:

- **1 GPX + 1 M4A por estirão** (não um áudio único de 70 min). Blocos de ~10 min:
  transcrição iterável, perda contida se falhar, e **mantém o pressuposto
  `t0 = pontos[0].time` válido** — cada áudio casa com seu próprio GPX, sem offset.
- **Pausa nítida (~1s) entre itens** → força o modelo a pontuar → o parser acerta
  a fronteira **real**, não a chutada. O teto de palavras vira rede de segurança
  para o caso raro, não o mecanismo principal.
- **Quantidade logo após o nome** ("isopor … tampinha cinco … microplástico dez").

---

## BLOCO 2 — Como retomar

### Contrato pedagógico
- **A pessoa digita TODO o código.** Modo atual: **prático** — explicação só do
  necessário, ritmo acelerado, profundidade reservada ao que vale estudo isolado.
- Passos pequenos: trecho → roda → cola o resultado → segue. Erro é material.
- Commits frequentes; **a pessoa escreve as mensagens**; `git status` antes de
  commitar é hábito a reforçar; `git commit -m` direto (sem editor).
- Tom analítico, racional, respeitosamente desafiador — inclusive checando os
  próprios fatos com os olhos, não pela palavra do outro.

### IMPORTANTE sobre contexto
- **NÃO recolar os anexos** (padrões, código antigo). Já são arquivos do Projeto,
  em `/mnt/project`, lidos **sob demanda**.

### Padrões canônicos
- **v1** (`AI_Coding_Standards_v1.md`) = guia **operacional** (fail fast, erros
  acionáveis, separação de responsabilidades, privacidade de voz+geo → local).
  **Válido.**
- **v3** (`AI_Coding_Standards_v3.md`) = guia **estrutural**, **5 pilares**.
  **Definitivo.**
- **v2** = substituída pela v3, **ignorar**.
- Projeto reclassificado como **reutilizável / alimenta decisão** → testes não são
  opcionais.

### Plano em fatias
- ✅ **Fatia 0** — Git + venv + esqueleto CLI.
- ✅ **Fatia 1** — Transcrição + 1º teste (pura vs. efeito colateral; Pilar 4).
- ✅ **Fatia 2** — Ler GPX + cruzar no tempo (dataclass; Pilar 2: O(n×m) + bisect).
- ✅ **Fatia 3** — Extração estruturada dos itens (Pilar 3).
- ✅ **Fatia 4** — Saídas CSV/JSON granular + proveniência (Pilar 5).
- ✅ **Fatia 5** — Alinhamento por palavra: cada item ganha tempo/coordenada
  própria. Débitos nº1 e nº2 pagos. Protocolo de captura definido.
- ⏳ **Próxima** — Débito nº3 (filtro de lixo semântico) + validação em campo do
  protocolo de captura novo. Mapa de calor (visual) fica por último.

### Débitos abertos
- **nº3 — filtro de lixo semântico** (ADIADO de propósito). Itens espúrios
  ("vai pegar sim", repetição) não são filtrados. Faz mais sentido **agora**, que
  alinhamento e pontuação já estão resolvidos.

### Limpeza pré-GitHub (pendente)
- **`diagnostico_segmentos.py` e `diagnostico_palavras.py`** — versionados
  (commit `c8919ac`), com o caminho real `C:\Users\pedro\OneDrive\...` hardcodado.
  Servem de registro da investigação (bom pra vitrine), mas entram na conversa de
  **separar dado-privado (GPX/voz reais) de código-público** antes de abrir o repo.
- `palavras_coleta_1.json` / `segmentos_coleta_1.json` salvos localmente
  (gitignored por `*.json`).

### Primeiro passo concreto da retomada
1. Coletar 1–2 estirões com o protocolo novo (pausa entre itens, 1 GPX + 1 M4A
   por bloco). Rodar o pipeline e validar que as fronteiras ficaram limpas com a
   ditada pausada.
2. Atacar o débito nº3 (filtro semântico).
3. Decidir a limpeza pré-GitHub (diagnósticos + separação de dados privados).

### Frase de retomada sugerida
> "Estamos retomando o transcritor-gpx (handoff em anexo). Fatia 5 fechada,
> alinhamento por item validado em campo, 11 testes verdes, árvore Git limpa.
> Quero [coletar com o protocolo novo / atacar o débito nº3]. Mantenha o contrato:
> eu digito tudo, modo prático (explica só o necessário), passos pequenos. Não
> recole os anexos antigos — leia os arquivos do Projeto sob demanda."

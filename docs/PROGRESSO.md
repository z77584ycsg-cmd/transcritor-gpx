# Progresso do Projeto — transcritor-gpx

> Documento de handoff / estado do projeto. Serve para (1) retomar o trabalho
> em um novo chat sem recarregar todo o histórico e (2) documentar onde o
> projeto está, para qualquer pessoa (ou eu, no futuro) que abrir o repositório.

---

## BLOCO 1 — Estado do projeto

### O que é
Ferramenta de linha de comando (Python) que transcreve um áudio com **Whisper
local** (faster-whisper, 100% offline) e cruza cada trecho da fala com os
pontos de um arquivo **GPX**, para georreferenciar o que foi dito.
Caso de uso real: levantamento de lixo de praia, ditando os itens encontrados
enquanto um app grava o trajeto.

**Reescrita do zero**, com dois objetivos, nesta ordem:
1. **Aprender boas práticas de programação** (objetivo principal).
2. Tornar o projeto utilizável (secundário).

A pessoa tem **baixa experiência em programação**. O ritmo é deliberadamente
lento e didático.

### Ambiente (confirmado, funcionando)
- **SO/terminal:** Windows + PowerShell.
- **Python 3.14.6**, pip 26.1.2, Git 2.54, FFmpeg presente, VS Code.
- **venv** ativo na pasta do projeto (`.venv`). Ativar com
  `.\.venv\Scripts\Activate.ps1` (já foi liberado via `Set-ExecutionPolicy
  -Scope CurrentUser RemoteSigned`).
- **Pressuposto testado e derrubado:** o README do projeto antigo mandava usar
  Python 3.13 por medo de faltar wheel do `ctranslate2`. **Falso em 2026** — a
  wheel `cp314` instalou limpa. Seguimos no 3.14.
- **Warnings benignos** ao transcrever (pode ignorar): aviso de `HF_TOKEN`
  (rate limit de download) e aviso de `symlinks` no Windows (cache do modelo
  funciona em modo "degradado", só ocupa mais disco se baixar vários modelos).
  Decisão consciente: não resolver agora; só se virar problema real.

### Estrutura atual do repositório
```
transcritor-gpx/
├── .git/                      # repositório Git (na branch master)
├── .gitignore                 # ignora .venv/, __pycache__/, *.pyc, saidas/
├── .venv/                     # ambiente isolado (NÃO versionado)
├── pyproject.toml             # config central; pytest com pythonpath = ["."]
├── requirements.txt           # execução: faster-whisper==1.2.1, gpxpy==1.6.2
├── requirements-dev.txt       # dependência de DEV: pytest==9.1.1
├── transcritor.py             # programa principal
├── coleta_1.gpx               # GPX real de teste (Wikiloc, 209 pontos)
├── audios_teste/
│   └── teste_1.m4a            # áudio de exemplo (11s), versionado de propósito
└── tests/
    └── test_transcritor.py    # testes da função pura juntar_segmentos
```

### O que `transcritor.py` faz hoje (após Fatia 2)
- CLI com `argparse`; argumentos `--audio` (obrigatório, `required=True`) e
  `--model` (com `default="small"`).
- `class ErroDoUsuario(Exception)` — erro previsível, com mensagem amigável.
  Distingue "erro tratado" de "bug inesperado" (tratamento em camadas, v1).
- `validar_audio(caminho)` — **fail fast**: confere se o áudio existe antes de
  qualquer trabalho pesado; senão, mensagem acionável (o quê + o que fazer).
- **`@dataclass PontoGPX(time, lat, lon, ele)`** — modela um ponto do GPX.
  `ele: float | None` (elevação pode faltar). `time` é `datetime` aware-UTC.
- **`@dataclass TrechoFala(texto, inicio_segundos, fim_segundos)`** — modela um
  trecho transcrito **preservando o tempo** (Pilar 3). O `inicio_segundos` é a
  ponte para o cruzamento com o GPX.
- `ler_gpx(caminho)` — **efeito colateral** (lê disco). Import tardio do
  `gpxpy`; `with` mínimo (só o `parse` dentro); loop aninhado
  `tracks → segments → points` que espelha a estrutura do XML; devolve
  `list[PontoGPX]`. Testado contra `coleta_1.gpx` → 209 pontos lidos.
- `transcrever(caminho, modelo)` — **efeito colateral** (carrega modelo pesado,
  lê disco). `WhisperModel(..., device="cpu", compute_type="int8")`,
  `language="pt"`. Agora devolve `list[TrechoFala]` (antes devolvia string e
  jogava o tempo fora). O modelo vem de `--model` via `main` (Pilar 1).
- **`cruzar_fala_com_local(trechos, pontos)`** — **função PURA**. Para cada
  trecho, traduz `inicio_segundos` em horário de parede (`t0 + timedelta`) e
  acha o `PontoGPX` mais próximo no tempo via `min(..., key=lambda ...)`.
  Devolve `list[tuple[TrechoFala, PontoGPX]]`. **O(n×m) de propósito** — ver
  decisão no BLOCO 2.
- `juntar_segmentos(textos)` — **função PURA** (entra lista, sai string).
  Continua viva: o `main` deriva o texto corrido dos `TrechoFala` chamando-a
  com `[t.texto for t in trechos]` (agregado derivado do granular — Pilar 3).
- `main()` — valida, transcreve, imprime o texto corrido. Captura só
  `ErroDoUsuario` → `stderr` → `sys.exit(1)`. **AINDA não chama `ler_gpx` nem
  `cruzar_fala_com_local`** (débito conhecido — ver BLOCO 2).

### Testes
- `tests/test_transcritor.py` cobre `juntar_segmentos` em 3 casos: normal,
  lista vazia (borda) e remoção de espaços das pontas. `pytest` → `3 passed`.
- `transcrever` e `ler_gpx` **não têm teste**, de propósito (efeito colateral;
  exigiriam modelo/áudio/arquivo — lento e frágil). Pilar 4 bem aplicado.
- **`cruzar_fala_com_local` é PURA e ainda NÃO tem teste** — esse é o principal
  débito de teste a pagar (Pilar 4; projeto é "reutilizável"). Será o foco da
  próxima fatia de testes, junto do teste de equivalência da busca binária.

### Estado do Git
- Branch `master`, **árvore limpa**.
- Marcos da Fatia 2 (em ordem): parametriza `--model` → trava `gpxpy` →
  `PontoGPX` + `ler_gpx` → `TrechoFala` (tempos preservados) → cruzamento
  fala-GPX. **Fatia 2 fechada.**

### Dados reais de teste
- **`coleta_1.gpx`** — trilha real do Wikiloc, Praia de Moçambique
  (Florianópolis), 21/06/2026. 209 pontos, ~71 min (13:42:14 → 14:53:05),
  densidade ~3 pontos/min. GPX 1.1; todos os pontos têm time/lat/lon/ele.
- **Atenção:** o `teste_1.m4a` (11s) e o `coleta_1.gpx` são de gravações
  **diferentes**. Cruzar os dois testa o *encanamento* (mecânica correta), não
  o *resultado* (semântica). Para resultado real, gravar áudio + GPX juntos.

### Descobertas de dado importantes (valem ouro p/ Fatia 3)
- Formato da ditada confirmado: **item seguido de quantidade, e nem sempre há
  número** ("isopor" veio sem contagem). Ex.: "Tampinhas 15, isopor, plástico
  4, microplástico 100". Esse é o coração do **Pilar 3** na Fatia 3.
- **Modelo importa contra ruído:** `medium` separou a fala em frases (pontos
  finais) onde o `small` usou vírgulas. A alavanca certa para áudio ruidoso é
  **trocar de modelo** (`--model`), NÃO denoise (ver próximo ponto).
- **Denoise descartado por evidência:** no projeto antigo, o filtro `afftdn`
  borrou consoantes (bituca→tuca). Fica como ideia futura opt-in só se o vento
  for problema dominante num áudio real — não é fatia ativa.

---

## BLOCO 2 — Como retomar (primeira instrução para o novo chat)

### Contrato pedagógico (manter)
- **A pessoa digita TODO o código**; eu explico cada linha e o **porquê** dela.
  Nada de colar blocos sem entender.
- **Passos pequenos**: dou um trecho → ela roda → cola o resultado (sobretudo
  erros) → só então seguimos. Erro é material de aprendizado, não problema.
- Tom analítico, racional, respeitosamente desafiador. Recomendações com
  prós/contras e uma escolha clara (não cardápio neutro).
- **Estilo de explicação:** gosta de **analogias** e de **notação
  matemática/lógica formal** quando esclarecem — mas sem abusar de nenhuma das
  duas; usar só quando agregam.
- Commits frequentes; ela escreve as mensagens; rodar `git status` antes de
  commitar virou hábito a reforçar.

### IMPORTANTE sobre contexto
- **NÃO recolar os anexos** (padrões, código antigo). Eles já são arquivos do
  Projeto, em `/mnt/project`, e devem ser lidos **sob demanda**. Recolar
  anularia a economia de tokens que motivou a troca de chat.

### Padrões canônicos do projeto
- **v1** (`AI_Coding_Standards_v1.md`) = guia **operacional**: fail fast, erros
  acionáveis, separação de responsabilidades, privacidade de dados sensíveis
  (voz + geolocalização → processamento local). **Válido.**
- **v3** (`AI_Coding_Standards_v3.md`) = guia **estrutural**, **5 pilares**,
  pós-auditoria. **É a versão definitiva.**
- **v2** (`AI_Coding_Standards_v2.md`, 4 pilares) foi **substituída pela v3** —
  ignorar.
- Projeto é de **longo prazo** → na tabela do Pilar 4 é **"reutilizável /
  alimenta decisão"** → testes deixam de ser opcionais.

### Decisão de design registrada — complexidade (Pilar 2)
O cruzamento é **O(n×m) ingênuo, de propósito**. Decisão tomada com a conta
real, não no automático:
- Volume real: áudios de 1h × 3 partes = 3h. Densidade GPX ~3 pontos/min →
  ~180 pontos/h, ~540 em 3h. Trechos: dezenas a poucas centenas por hora.
- Pior caso somando 3h ≈ 1,2 milhão de comparações → poucos ms. O(n×m) só
  "dói" (>1s) na casa de 100 milhões a 1 bilhão de ops — fator 100–1000× longe.
- **Busca binária (`bisect`, O(n log m)) fica para a fatia de testes**, como
  exercício COM teste de equivalência contra a versão ingênua (lugar canônico
  do Pilar 2 + Pilar 4). Aprende-se os dois conceitos na ordem certa.
- A suposição (volume limitado) está **documentada na docstring** da função.

### Plano em fatias verticais (arco geral)
- ✅ **Fatia 0** — Git + venv + .gitignore + esqueleto CLI.
- ✅ **Fatia 1** — Transcrição real + 1º teste (função pura vs. efeito
  colateral; Pilar 4).
- ✅ **Fatia 2** — Ler GPX e cruzar com o tempo da fala. Entregou: `--model`
  (Pilar 1), `gpxpy==1.6.2` travado (Pilar 5), `PontoGPX` + `TrechoFala`
  (dataclasses; Pilar 3), `ler_gpx`, `cruzar_fala_com_local` (pura, O(n×m)
  consciente; Pilar 2). **Débitos conscientes carregados:** (a) teste da
  `cruzar_fala_com_local`; (b) conectar a função ao `main`.
- ⏳ **Fatia 3 — PRÓXIMA** — Extração estruturada dos itens (Pilar 3, o
  coração): transformar "Tampinhas 15, isopor" em registros estruturados
  (item + quantidade, tratando a ausência de número). Função pura → testável.
- **Fatia 4** — Conectar tudo ao `main` + saídas (CSV/JSON granular) +
  **proveniência (Pilar 5)**: metadados de modelo/versão/parâmetros na saída.
- **Fatia 5** — Mapa de calor (visual, por último).
- **Decisão em aberto p/ próxima sessão:** pagar os débitos de teste da Fatia 2
  (teste da `cruzar_fala_com_local` + equivalência da busca binária) ANTES de
  abrir a Fatia 3, ou seguir para a Fatia 3 e agrupar os testes depois. Decidir
  junto no início do próximo chat.
- Escopo cortado vs. projeto antigo: **menos formatos de saída** (TXT corrido +
  CSV + JSON bastam; SRT e TXT estruturado eram redundantes). `--offset-seconds`
  (corrigir áudio/GPS que não começam juntos) anotado como melhoria futura.

### Frase de retomada sugerida (para colar no chat novo)
> "Estamos retomando o projeto transcritor-gpx (handoff em anexo/colado).
> Fatia 2 fechada, árvore Git limpa. Quero seguir para a Fatia 3 (ou pagar os
> débitos de teste da Fatia 2 antes — decidir junto). Mantenha o contrato: eu
> digito tudo, você explica linha a linha, passos pequenos. Não recole os
> anexos antigos — leia os arquivos do Projeto sob demanda."

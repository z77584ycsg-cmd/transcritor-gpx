# Progresso do Projeto — transcritor-gpx

> Documento de handoff / estado do projeto. Serve para (1) retomar o trabalho
> em um novo chat sem recarregar todo o histórico e (2) documentar onde o
> projeto está, para qualquer pessoa (ou eu, no futuro) que abrir o repositório.

---

## BLOCO 1 — Estado do projeto

### O que é
Ferramenta de linha de comando (Python) que transcreve um áudio com **Whisper
local** (faster-whisper, 100% offline) e, mais adiante, vai cruzar cada trecho
da fala com os pontos de um arquivo **GPX**, para georreferenciar o que foi dito.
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
├── requirements.txt           # dependência de EXECUÇÃO: faster-whisper==1.2.1
├── requirements-dev.txt       # dependência de DEV: pytest==9.1.1
├── transcritor.py             # programa principal
├── audios_teste/
│   └── teste_1.m4a            # áudio de exemplo (11s), versionado de propósito
└── tests/
    └── test_transcritor.py    # testes da função pura juntar_segmentos
```

### O que `transcritor.py` faz hoje
- CLI com `argparse`; argumento `--audio` (obrigatório, `required=True`).
- `class ErroDoUsuario(Exception)` — erro previsível, com mensagem amigável.
  Distingue "erro tratado" de "bug inesperado" (tratamento em camadas, v1).
- `validar_audio(caminho)` — **fail fast**: confere se o áudio existe antes de
  qualquer trabalho pesado; senão, mensagem acionável (o quê + o que fazer).
- `transcrever(caminho, modelo)` — **função com EFEITO COLATERAL** (carrega
  modelo pesado, lê disco). Usa `WhisperModel(..., device="cpu",
  compute_type="int8")`, `language="pt"`. **`modelo="small"` está cravado** no
  `main` por enquanto — será parametrizado via CLI na Fatia 2 (Pilar 1).
- `juntar_segmentos(textos)` — **função PURA** (entra lista, sai string). É a
  parte testável, separada de propósito da `transcrever`.
- `main()` — valida, captura só `ErroDoUsuario` → imprime em `stderr` →
  `sys.exit(1)`. Bug inesperado NÃO é capturado (deve estourar com stacktrace).

### Testes
- `tests/test_transcritor.py` cobre `juntar_segmentos` em 3 casos: normal,
  lista vazia (borda) e remoção de espaços das pontas. `pytest` → `3 passed`.
- A `transcrever` **não tem teste**, de propósito (exigiria modelo+áudio, lento
  e frágil). Pilar 4 bem aplicado = testar o barato, deixar o caro de fora
  conscientemente.

### Estado do Git
- Branch `master`, **árvore limpa** (`nothing to commit, working tree clean`).
- Último marco: Fatia 1 fechada (transcrição + testes + config de pytest +
  requirements-dev).

### Descoberta de dado importante (vale ouro para a Fatia 3)
O áudio de teste transcreveu como:
> "Tampinhas 15, isopor, plástico 4, microplástico 100."

Confirma o formato da ditada: **item seguido de quantidade** — e **nem sempre
há número** ("isopor" veio sem contagem). Esse é o coração do **Pilar 3**
(modelar "qual item, quanto, onde" na origem, em vez de só somar tudo num
número, que foi o erro do código antigo).

---

## BLOCO 2 — Como retomar (primeira instrução para o novo chat)

### Contrato pedagógico (manter)
- **A pessoa digita TODO o código**; eu explico cada linha e o **porquê** dela.
  Nada de colar blocos sem entender.
- **Passos pequenos**: dou um trecho → ela roda → cola o resultado (sobretudo
  erros) → só então seguimos. Erro é material de aprendizado, não problema.
- Tom analítico, racional, respeitosamente desafiador. Recomendações com
  prós/contras e uma escolha clara (não cardápio neutro).
- Commits frequentes; ela escreve as mensagens; rodar `git status` antes de
  commitar virou hábito a reforçar.

### IMPORTANTE sobre contexto
- **NÃO recolar os anexos** (padrões, código antigo). Eles já são arquivos do
  Projeto, em `/mnt/project`, e devem ser lidos **sob demanda**. Recolar
  anularia a economia de tokens que motivou a troca de chat.

### Padrões canônicos do projeto (esclarecer de novo se preciso)
- **v1** (`AI_Coding_Standards_v1.md`) = guia **operacional**: fail fast, erros
  acionáveis, separação de responsabilidades, privacidade de dados sensíveis
  (voz + geolocalização → processamento local). **Válido.**
- **v3** (`AI_Coding_Standards_v3.md`) = guia **estrutural**, **5 pilares**,
  pós-auditoria. **É a versão definitiva.**
- **v2** (`AI_Coding_Standards_v2.md`, 4 pilares) foi **substituída pela v3** —
  ignorar.
- Como o projeto agora é de **longo prazo**, ele se reclassifica na tabela do
  Pilar 4 como **"reutilizável / alimenta decisão"** → testes deixam de ser
  opcionais.

### Plano em fatias verticais (arco geral)
- ✅ **Fatia 0** — Git + venv + .gitignore + esqueleto CLI. (feita)
- ✅ **Fatia 1** — Transcrição real + 1º teste (função pura vs. efeito
  colateral; Pilar 4). (feita)
- ⏳ **Fatia 2 — PRÓXIMA** — Ler GPX e cruzar com o tempo da fala. Ensina:
  modelagem com `dataclass` e a primeira conversa séria sobre **complexidade
  (Pilar 2)**.
- **Fatia 3** — Extração estruturada dos itens (Pilar 3 — o coração; usar a
  descoberta "item + quantidade, às vezes sem número").
- **Fatia 4** — Saídas (CSV/JSON granular) + **proveniência (Pilar 5)**.
- **Fatia 5** — Mapa de calor (visual, por último).
- Escopo cortado de propósito vs. projeto antigo: **menos formatos de saída**
  (TXT corrido + CSV + JSON bastam; SRT e TXT estruturado eram redundantes).

### Primeiro passo concreto da Fatia 2
Objetivo da fatia: ler um arquivo **GPX** e associar cada trecho transcrito ao
ponto de localização mais próximo **no tempo**.

Pontos de ensino já mapeados (puxar na ordem, um por vez):
1. **Parametrizar o modelo via CLI** primeiro (tirar o `modelo="small"` cravado
   → vira `--model` com default sensato). É Pilar 1 e abre a fatia de leve.
2. Instalar e travar `gpxpy` (Pilar 5: versão `==` no `requirements.txt`).
3. **Modelar os dados com `dataclass`** — ex.: um `PontoGPX(time, lat, lon, ele)`
   e estruturas para os trechos. Ensinar o que é dataclass e por quê.
4. **Complexidade (Pilar 2)**: o cruzamento "para cada trecho, achar o ponto
   GPX mais próximo no tempo" é, ingênuo, **O(n×m)**. Como os pontos GPX já
   vêm ordenados por tempo, dá pra discutir busca binária (`bisect`) →
   O(n log m). Boa oportunidade de ensinar a *nomear* a complexidade e decidir
   se vale otimizar para o volume real (provavelmente começar simples e
   documentar a suposição é o certo — decidir junto).
5. Manter a divisão pura vs. efeito colateral (parsing do GPX = puro/testável;
   leitura de disco = efeito colateral) e escrever testes para a parte pura.

### Frase de retomada sugerida (para colar no chat novo)
> "Estamos retomando o projeto transcritor-gpx (handoff em anexo/colado).
> Fatia 1 fechada, árvore Git limpa. Quero seguir para a Fatia 2. Mantenha o
> contrato: eu digito tudo, você explica linha a linha, passos pequenos. Não
> recole os anexos antigos — leia os arquivos do Projeto sob demanda."

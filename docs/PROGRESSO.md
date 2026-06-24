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
    └── test_transcritor.py    # testes das funções puras (juntar_segmentos, extrair_itens)
```

> **Nota sobre `CLAUDE.md`:** a extensão do Claude no VS Code gerou um
> `CLAUDE.md` automaticamente. Foi avaliado e **deletado** conscientemente:
> ~60% duplicava este PROGRESSO.md (dois "relógios na parede" que divergem com
> o tempo), e não havia leitor ativo (o agente do Claude Code não é pilotado
> aqui). **Fonte da verdade = este PROGRESSO.md.** Se a extensão regenerar o
> arquivo no futuro, reavaliar — não manter à mão por reflexo.

### O que `transcritor.py` faz hoje (após Fatia 3)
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
- **`@dataclass ItemColetado(nome, quantidade)`** *(novo na Fatia 3)* — modela
  um item ditado. `nome: str` (sempre existe), `quantidade: int | None`
  (mesmo padrão do `ele` do `PontoGPX`: `None` = "não foi ditada quantidade",
  sem mentir 0 ou 1). É o coração do Pilar 3: granularidade na origem.
- `ler_gpx(caminho)` — **efeito colateral** (lê disco). Import tardio do
  `gpxpy`; `with` mínimo (só o `parse` dentro); loop aninhado
  `tracks → segments → points` que espelha a estrutura do XML; devolve
  `list[PontoGPX]`. Testado contra `coleta_1.gpx` → 209 pontos lidos.
- `transcrever(caminho, modelo)` — **efeito colateral** (carrega modelo pesado,
  lê disco). `WhisperModel(..., device="cpu", compute_type="int8")`,
  `language="pt"`. Devolve `list[TrechoFala]`. O modelo vem de `--model` via
  `main` (Pilar 1).
- **`cruzar_fala_com_local(trechos, pontos)`** — **função PURA**. Para cada
  trecho, traduz `inicio_segundos` em horário de parede (`t0 + timedelta`) e
  acha o `PontoGPX` mais próximo no tempo via `min(..., key=lambda ...)`.
  Devolve `list[tuple[TrechoFala, PontoGPX]]`. **O(n×m) de propósito** — ver
  decisão no BLOCO 2.
- **`extrair_itens(texto)`** *(novo na Fatia 3)* — **função PURA**. Transforma
  o texto cru de um trecho ("Tampinhas 15, isopor, plástico 4") em
  `list[ItemColetado]`. Lógica: `split(",")` → para cada pedaço, `strip(" .")`
  (tira espaço **e** ponto das pontas) → descarta pedaço vazio (`continue`;
  mata vírgula dupla, ponto solto, espaço solto, que convergem todos para `""`)
  → pesca número no fim via regex `r"(\d+)\s*$"` (`m.group(1)` → `int`;
  `m is None` → `quantidade=None`) → separa o nome com `pedaco[:m.start(1)]`.
  **Limitações conscientes, documentadas na docstring (Pilar 3 = honestidade):**
  não distingue item real de comentário/ruído ("vai pegar sim" vira item);
  não corrige erro de transcrição (vento comendo consoante); não trata número
  por extenso ("quinze") nem número antes do nome ("15 tampinhas").
  → **Decisão registrada:** esse "lixo estruturado" NÃO é bug, é escopo
  declarado. Vai aparecer no CSV da Fatia 4; decidir lá, com dado real na
  frente, se vale filtrar.
- `juntar_segmentos(textos)` — **função PURA** (entra lista, sai string).
  Continua viva: o `main` deriva o texto corrido dos `TrechoFala` chamando-a
  com `[t.texto for t in trechos]` (agregado derivado do granular — Pilar 3).
- `main()` — valida, transcreve, imprime o texto corrido. Captura só
  `ErroDoUsuario` → `stderr` → `sys.exit(1)`. **AINDA não chama `ler_gpx`,
  `cruzar_fala_com_local` nem `extrair_itens`** (débito conhecido — BLOCO 2).

### Testes
- `tests/test_transcritor.py` → **`pytest` = 7 passed** (rodam em ~0,2s, porque
  só tocam funções puras — sem modelo, sem disco).
- `juntar_segmentos` — 3 casos: normal, lista vazia (borda), remoção de espaços.
- **`extrair_itens` — 4 casos** *(novo na Fatia 3; cada um é um "fusível"
  para um comportamento distinto)*:
  1. `caso_normal` — frase completa com itens com e sem número (fluxo inteiro).
  2. `sem_numero` — `"isopor"` isolado, **sem vírgula** → `quantidade=None`
     (prova o ramo do `None` sem outros itens para apoio).
  3. `limpeza` — `"plástico 4,, isopor ."` → vírgula dupla e ponto solto somem
     (prova o guarda do `continue`; o único teste que cobre a limpeza).
  4. `vazio` — `extrair_itens("")` → `[]` sem estourar (borda).
- `transcrever` e `ler_gpx` **não têm teste**, de propósito (efeito colateral;
  exigiriam modelo/áudio/arquivo — lento e frágil). Pilar 4 bem aplicado.
- **`cruzar_fala_com_local` é PURA e ainda NÃO tem teste** — principal débito
  de teste em aberto (ver BLOCO 2).

### Estado do Git
- Branch `master`, **árvore limpa**.
- Marcos da Fatia 3 (em ordem):
  - `8f63e9f` — dataclass `ItemColetado` (modelar item+quantidade na origem).
  - `9367fd8` — `extrair_itens` (parsing + `quantidade` `None` opcional).
  - testes de `extrair_itens` (normal, sem número, limpeza, vazio).
- **Fatia 3 fechada.**

### Dados reais de teste
- **`coleta_1.gpx`** — trilha real do Wikiloc, Praia de Moçambique
  (Florianópolis), 21/06/2026. 209 pontos, ~71 min (13:42:14 → 14:53:05),
  densidade ~3 pontos/min. GPX 1.1; todos os pontos têm time/lat/lon/ele.
- **Atenção:** o `teste_1.m4a` (11s) e o `coleta_1.gpx` são de gravações
  **diferentes**. Cruzar os dois testa o *encanamento* (mecânica correta), não
  o *resultado* (semântica). Para resultado real, gravar áudio + GPX juntos.

### Descobertas de dado importantes
- Formato da ditada confirmado: **item seguido de quantidade, e nem sempre há
  número** ("isopor" veio sem contagem). Ex.: "Tampinhas 15, isopor, plástico
  4, microplástico 100". **Já tratado na `extrair_itens` (Fatia 3).**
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
  Nada de colar blocos sem entender. (Exceção: docs de handoff como este
  PROGRESSO.md, que não são código — posso redigir e ela revisa.)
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
  consciente; Pilar 2).
- ✅ **Fatia 3** — Extração estruturada dos itens (Pilar 3, o coração).
  Entregou: `ItemColetado` (dataclass), `extrair_itens` (pura, parsing
  item+quantidade com `None` opcional), **4 testes** cobrindo a função. Débito
  de teste da própria fatia: **pago à vista** (não virou débito).
- ⏳ **Fatia 4 — PRÓXIMA** — Conectar tudo ao `main` (`ler_gpx` +
  `cruzar_fala_com_local` + `extrair_itens`) + saídas (CSV/JSON granular) +
  **proveniência (Pilar 5)**: metadados de modelo/versão/parâmetros na saída.
- **Fatia 5** — Mapa de calor (visual, por último).
- Escopo cortado vs. projeto antigo: **menos formatos de saída** (TXT corrido +
  CSV + JSON bastam; SRT e TXT estruturado eram redundantes). `--offset-seconds`
  (corrigir áudio/GPS que não começam juntos) anotado como melhoria futura.

### Débitos conscientes em aberto (todos da Fatia 2)
Carregados de propósito; nenhum é bug, todos têm lugar canônico de pagamento:
1. **Teste da `cruzar_fala_com_local`** — função pura, ainda sem teste. É o
   menor atrito agora (habilidade de teste fresca da Fatia 3, função já existe).
2. **Busca binária (`bisect`) + teste de equivalência** — o exercício do
   Pilar 2: implementar O(n log m), provar que dá o mesmo resultado da versão
   ingênua. Mais denso; melhor com cabeça descansada.
3. **Conectar `cruzar_fala_com_local` + `ler_gpx` ao `main`** — o encanamento
   ponta-a-ponta, que nunca foi ligado. É **pré-requisito da Fatia 4**.

**Recomendação para o próximo chat (registrada):** começar pelo débito (1) —
testar `cruzar_fala_com_local` — como aquecimento de baixo atrito; depois (2),
a busca binária; e então abrir a Fatia 4, que naturalmente paga o (3). A
Fatia 4 precisa do cruzamento ligado de qualquer jeito, então é o momento certo
de fechar o encanamento — empurrar mais para frente começa a custar.

### Frase de retomada sugerida (para colar no chat novo)
> "Estamos retomando o projeto transcritor-gpx (handoff em anexo/colado).
> Fatia 3 fechada, árvore Git limpa. Quero pagar os débitos de teste da Fatia 2
> (começando pelo teste da `cruzar_fala_com_local`) e depois abrir a Fatia 4 —
> mas decidir a ordem junto. Mantenha o contrato: eu digito tudo, você explica
> linha a linha, passos pequenos. Não recole os anexos antigos — leia os
> arquivos do Projeto sob demanda."

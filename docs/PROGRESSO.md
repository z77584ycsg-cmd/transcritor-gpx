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
- **Desempenho da transcrição:** `medium` em CPU `int8` leva **vários minutos**
  para um áudio de ~71 min. Não é travamento. `int8` já é a config de CPU mais
  rápida (nuvem/GPU está fora por design — privacidade local, guia v1). O
  `vad_filter` ajuda no tempo (processa menos áudio). Ideia futura para
  acelerar o *desenvolvimento* (não a execução final): separar a transcrição
  (cara, determinística) do resto — transcrever uma vez, salvar os
  `TrechoFala` em disco, e iterar cruzamento/extração/saída sobre o resultado
  salvo sem re-transcrever. Anotado, não é fatia ativa.

### Estrutura atual do repositório
```
transcritor-gpx/
├── .git/                      # repositório Git (na branch master)
├── .gitignore                 # ignora .venv/, __pycache__/, *.pyc, saidas/, *.csv, *.json
├── .venv/                     # ambiente isolado (NÃO versionado)
├── pyproject.toml             # config central; pytest com pythonpath = ["."]
├── requirements.txt           # execução: faster-whisper==1.2.1, gpxpy==1.6.2
├── requirements-dev.txt       # dependência de DEV: pytest==9.1.1
├── transcritor.py             # programa principal
├── coleta_1.gpx               # GPX real de teste (Wikiloc, 209 pontos)
├── audios_teste/
│   └── teste_1.m4a            # áudio de exemplo (11s), versionado de propósito
└── tests/
    └── test_transcritor.py    # testes das funções puras
```

> **Nota sobre `CLAUDE.md`:** a extensão do Claude no VS Code gerou um
> `CLAUDE.md` automaticamente. Foi avaliado e **deletado** conscientemente:
> ~60% duplicava este PROGRESSO.md (dois "relógios na parede" que divergem com
> o tempo), e não havia leitor ativo (o agente do Claude Code não é pilotado
> aqui). **Fonte da verdade = este PROGRESSO.md.** Se a extensão regenerar o
> arquivo no futuro, reavaliar — não manter à mão por reflexo.

> **Nota sobre saídas geradas (`.csv`, `.json`):** o programa gera arquivos de
> saída derivados do nome do áudio (`coleta_1.csv`, `coleta_1.json`, etc.).
> Esses arquivos **contêm geolocalização real** (dado sensível, guia v1) e são
> **artefatos de execução, não código** → o `.gitignore` ignora `*.csv` e
> `*.json` por isso. Nunca versionar saída de coleta. Regra ampla escolhida de
> propósito (mais segura contra esquecer um nome novo); se um dia surgir um
> `.json` de config que se queira versionar, abrir exceção pontual.

### O que `transcritor.py` faz hoje (após Fatia 4)
- CLI com `argparse`; argumentos `--audio` (obrigatório, `required=True`),
  `--model` (com `default="small"` — **ver débito de campo nº 4: mudar para
  `medium`**) e `--gpx` (obrigatório, `required=True`).
- `VERSAO = "0.4.0"` — constante de módulo no topo (versão do *próprio*
  código; entra na proveniência). Bumpar quando o comportamento mudar.
- `class ErroDoUsuario(Exception)` — erro previsível, com mensagem amigável.
  Distingue "erro tratado" de "bug inesperado" (tratamento em camadas, v1).
- `validar_audio(caminho)` — **fail fast**: confere se o áudio existe antes de
  qualquer trabalho pesado; senão, mensagem acionável (o quê + o que fazer).
- **`@dataclass PontoGPX(time, lat, lon, ele)`** — modela um ponto do GPX.
  `ele: float | None` (elevação pode faltar). `time` é `datetime` aware-UTC.
- **`@dataclass TrechoFala(texto, inicio_segundos, fim_segundos)`** — modela um
  trecho transcrito **preservando o tempo** (Pilar 3). O `inicio_segundos` é a
  ponte para o cruzamento com o GPX.
- **`@dataclass ItemColetado(nome, quantidade)`** — modela um item ditado.
  `nome: str` (sempre existe), `quantidade: int | None` (mesmo padrão do `ele`
  do `PontoGPX`: `None` = "não foi ditada quantidade", sem mentir 0 ou 1). É o
  coração do Pilar 3: granularidade na origem.
- `ler_gpx(caminho)` — **efeito colateral** (lê disco). Import tardio do
  `gpxpy`; loop aninhado `tracks → segments → points` que espelha a estrutura
  do XML; devolve `list[PontoGPX]`. Testado contra `coleta_1.gpx` → 209 pontos.
- `transcrever(caminho, modelo)` — **efeito colateral** (carrega modelo pesado,
  lê disco). `WhisperModel(..., device="cpu", compute_type="int8")`,
  `language="pt"`. **`vad_filter=True` + `condition_on_previous_text=False`**
  *(novo na Fatia 4 — anti-alucinação; ver "Achados de campo")*. Devolve
  `list[TrechoFala]`. O modelo vem de `--model` via `main` (Pilar 1).
- **`cruzar_fala_com_local(trechos, pontos)`** — **função PURA**, **O(n×m)**.
  Para cada trecho, traduz `inicio_segundos` em horário de parede
  (`t0 + timedelta`) e acha o `PontoGPX` mais próximo no tempo via
  `min(..., key=lambda ...)`. Devolve `list[tuple[TrechoFala, PontoGPX]]`.
  **Mantida viva de propósito** como oráculo do teste de equivalência.
- **`cruzar_fala_com_local_rapido(trechos, pontos)`** *(novo na Fatia 4)* —
  **função PURA**, **O(n log m)** via `bisect_left`. Mesma assinatura e mesmo
  resultado da ingênua, mas usa busca binária (pontos já ordenados por tempo).
  Pega os 1–2 candidatos vizinhos ao ponto de inserção, **com guarda de borda**
  (`if i > 0` / `if i < len(pontos)`), e escolhe o mais próximo. **É a usada no
  `main`.** (Decisão: rápida no fluxo real, ingênua como gabarito de teste.)
- **`extrair_itens(texto)`** — **função PURA**. Transforma o texto cru de um
  trecho ("Tampinhas 15, isopor, plástico 4") em `list[ItemColetado]`.
  Lógica: `split(",")` → para cada pedaço, `strip(" .")` → descarta vazio
  (`continue`) → pesca número no fim via regex `r"(\d+)\s*$"` → separa o nome
  com `pedaco[:m.start(1)]`. **Limitações conscientes documentadas na docstring
  (Pilar 3 = honestidade):** não distingue item real de ruído; não corrige erro
  de transcrição; **separa só por vírgula** (não por ponto — ver débito de
  campo nº 2); não trata número por extenso nem número antes do nome.
  --adicionado
  Quando o modelo não pontua, um teto de LIMITE_PALAVRAS força o corte
    (fronteira heurística, não real): troca 1 item-monstro por vários
    grosseiros — perda menor que engolir tudo num nome só.
  --fim add manual, padronizar proxima vez
- **`montar_linhas_csv(pares)`** *(novo na Fatia 4)* — **função PURA**.
  Transforma `list[tuple[TrechoFala, PontoGPX]]` em `list[dict]`, **uma linha
  por item** (duplo-laço: pares → itens de cada trecho). Cada item herda a
  coordenada do seu ponto. Preserva `quantidade=None` cru (Pilar 3: não
  empobrece na origem; quem escreve decide a representação).
- **`escrever_csv(caminho, linhas)`** *(novo na Fatia 4)* — **efeito
  colateral**. `csv.DictWriter`; `encoding="utf-8-sig"` (BOM p/ Excel abrir
  acento certo no duplo-clique); `newline=""` (evita linha em branco no
  Windows). `None` vira célula vazia automaticamente.
- **`montar_proveniencia(audio, gpx, modelo)`** *(novo na Fatia 4, Pilar 5)* —
  monta `dict` de metadados: `versao_transcritor`, `modelo_whisper`,
  `gerado_em` (UTC ISO 8601), `audio_origem` / `gpx_origem` (só `.name`, sem
  caminho completo — não vaza `C:\Users\...`). Único ponto não-determinístico
  (o relógio) isolado aqui.
- **`escrever_json(caminho, proveniencia, linhas)`** *(novo na Fatia 4,
  Pilar 5)* — **efeito colateral**. JSON autossuficiente: `{"proveniencia":
  ..., "itens": ...}`. `ensure_ascii=False` (acento de verdade), `indent=2`.
- `juntar_segmentos(textos)` — **função PURA** (entra lista, sai string).
  Continua viva como utilitário de texto corrido.
- `main()` — **liga o pipeline ponta a ponta** *(Fatia 4)*: valida áudio
  (fail fast) → valida GPX (fail fast) → transcreve → `ler_gpx` →
  `cruzar_fala_com_local_rapido` → `montar_linhas_csv` →
  `montar_proveniencia` → escreve CSV **e** JSON com **nome derivado de
  `audio.stem`** (paga dívida do Pilar 1: não mais `coleta.csv` fixo). **Um só
  `try`** cobrindo todo o fluxo, **um só `except ErroDoUsuario`** → `stderr` →
  `sys.exit(1)`. Bug inesperado NÃO capturado (estoura com stacktrace, de
  propósito). Encerra com `if __name__ == "__main__": main()`.

### Testes
- `tests/test_transcritor.py` → **`pytest` = 11 passed** (rodam em ~0,2s; só
  tocam funções puras — sem modelo, sem disco).
- `juntar_segmentos` — 3 casos: normal, lista vazia (borda), remoção de espaços.
- `extrair_itens` — 4 casos: normal, sem número, limpeza, vazio.
- **`cruzar_fala_com_local` — 1 teste** *(novo na Fatia 4; Arrange-Act-Assert
  nomeado)*: cenário de 3 pontos (t0+0/+10/+20s) e fala aos 11s → vencedor é o
  ponto dos 10s. Números escolhidos sem empate (resposta única). `t0` fixo (não
  `datetime.now()`) → teste determinístico.
- **`cruzar_fala_com_local_rapido` — 1 teste de equivalência** *(novo na
  Fatia 4; Pilar 2 + Pilar 4)*: gera 30 pontos e trechos em posições escolhidas
  (bordas + meio: 5, 11, 19, 200, 533, 599) e exige
  `cruzar_fala_com_local(...) == cruzar_fala_com_local_rapido(...)`. A ingênua é
  o **oráculo** — não se escreve o resultado esperado à mão.
- **`montar_linhas_csv` — 1 teste** *(novo na Fatia 4)*: trecho com 2 itens →
  2 linhas (granularidade, Pilar 3) e `None` da quantidade preservado.
- **`montar_proveniencia` — 1 teste** *(novo na Fatia 4)*: afirma os campos
  estáveis com `==` (usando `VERSAO` importado, não string literal) e checa só
  a **presença** de `gerado_em` (`"gerado_em" in meta`) — não compara o valor
  volátil do timestamp. Técnica: testar o contrato do campo não-determinístico,
  não o conteúdo.
- `transcrever` e `ler_gpx` **não têm teste**, de propósito (efeito colateral;
  exigiriam modelo/áudio/arquivo — lento e frágil). Pilar 4 bem aplicado.
- `escrever_csv` / `escrever_json` **não têm teste** (efeito colateral de
  I/O puro; a lógica testável foi isolada em `montar_linhas_csv` /
  `montar_proveniencia`, que são testadas).

### Estado do Git
- Branch `master`, **árvore limpa**.
- Marcos da sessão (Fatia 4 + débitos da Fatia 2), em ordem:
  - `92f4699` — `test:` cobre `cruzar_fala_com_local` no caso normal (Pilar 4).
    *(paga débito 1 da Fatia 2)*
  - `38f2530` — `perf:` busca binária O(n log m) + teste de equivalência
    (Pilar 2, Pilar 4). *(paga débito 2 da Fatia 2)*
  - `7747650` — `feat:` liga pipeline ponta-a-ponta no `main` + valida GPX
    (Fatia 4, Pilar 1). *(paga débito 3 da Fatia 2)*
  - `c7522e8` — `feat:` saída CSV granular por item + teste; utf-8-sig p/ Excel.
  - `a6d924b` — `fix:` VAD + condition_on_previous_text=False na transcrição
    (anti-alucinação); ignora saídas CSV/JSON.
- **NOTA:** o JSON de proveniência (`escrever_json` + `montar_proveniencia`)
  foi escrito e validado em execução real, mas **o commit dele ainda não foi
  feito** se houver mudança pendente — verificar `git status` ao retomar. (Na
  prática a função entrou junto do fluxo; confirmar que está versionada.)
- **Fatia 4 fechada** (encanamento + CSV + JSON + proveniência + anti-alucinação).

### Dados reais de teste
- **`coleta_1.gpx`** — trilha real do Wikiloc, Praia de Moçambique
  (Florianópolis), 21/06/2026. 209 pontos, ~71 min (13:42:14 → 14:53:05),
  densidade ~3 pontos/min. GPX 1.1; todos os pontos têm time/lat/lon/ele.
- **`coleta_1.m4a`** *(NÃO versionado — fica fora do repo)* — áudio real
  correspondente ao `coleta_1.gpx` (mesma coleta). Caminho local:
  `C:\Users\pedro\OneDrive\Documents\extrair_audio\Coleta\coleta_1.m4a`.
  **Este par (áudio + GPX da mesma coleta) testa o RESULTADO real**, não só o
  encanamento.
- O `teste_1.m4a` (11s) e o `coleta_1.gpx` são de gravações **diferentes** →
  cruzar os dois testa só o *encanamento* (mecânica), não a *semântica*.

### Ground truth de validação (cronometrado "a olho nu" pela pessoa)
Referência real para validar alinhamento temporal (ver débito de campo nº 1):
- `1:01:45` — isqueiro
- `1:01:55` — latinha
- `1:02:14` — tampinha 5
- `1:02:14` — microplástico 10
- (`31:30` — tampinha, citado solto)

No CSV do `medium`, esses itens saíram **corretos em nome/quantidade/ordem**
(linhas 77–80). **Mas as coordenadas das linhas 77–84 ficaram todas iguais**
(`-27.52692, -48.41890`), apesar de isqueiro (1:01:45) e tampinha (1:02:14)
estarem a ~30s de distância → deveriam cair em pontos GPX diferentes. **Esse é
o gatilho do débito nº 1.**

### Comparação de modelos (teste de campo real, áudio coleta_1)
- **`small`** — "muito ruim" nos nomes (consoante comida pelo vento). Descartado
  para resultado real.
- **`medium`** — **escolhido**. Acertou nomes/quantidades e, crucialmente,
  **segmenta com vírgulas e trechos curtos**, que é o que a `extrair_itens`
  espera. ~88 linhas, sem alucinação (após VAD).
- **`large`** — **pior PARA O NOSSO PIPELINE**, não por transcrever pior em
  abstrato: produz **segmentos longos com PONTO** (ex.: 18 itens colados numa
  linha só). Como a `extrair_itens` separa por **vírgula**, o bloco inteiro vira
  "um item" e a extração quebra. **Lição:** qualidade de transcrição ≠
  adequação ao pipeline. Fixar `medium` é decisão de configuração consciente.

### Descobertas de dado importantes
- Formato da ditada confirmado: **item seguido de quantidade, e nem sempre há
  número**. Já tratado na `extrair_itens`.
- **Anti-alucinação resolvida (Fatia 4):** sem `vad_filter`, o Whisper
  inventava sobre silêncio/ruído — 32 linhas de `"E aí"` repetido + loop
  degenerado no fim (`Isopor 24, 25, 26...` subindo sozinho). **`vad_filter=True`
  matou as duas** (sem áudio, nada a inventar) e **`condition_on_previous_text
  =False`** quebrou o loop. O CSV caiu de 260 → ~88 linhas. Dupla função do
  VAD: corrige E acelera (processa menos áudio).
- **Denoise descartado por evidência** (projeto antigo): `afftdn` borrou
  consoantes (bituca→tuca). Ideia futura opt-in, não fatia ativa. A alavanca
  certa para ruído é trocar de modelo, não filtrar.

---

## BLOCO 2 — Como retomar (primeira instrução para o novo chat)

### Contrato pedagógico (manter)
- **A pessoa digita TODO o código**; eu explico cada linha e o **porquê** dela.
  (Exceção: docs de handoff como este PROGRESSO.md — posso redigir e ela revisa.)
- **Passos pequenos**: dou um trecho → ela roda → cola o resultado → seguimos.
  Erro é material de aprendizado.
- **Ritmo calibrado (ajuste explícito da sessão):** acelerar o desenvolvimento,
  menos explicação front-loaded antes de cada trecho; **explicar em
  profundidade só o que vale estudar isolado depois** (conceitos de base:
  `bisect`, teste de equivalência, determinismo em teste, etc.). Menos mea-culpa
  ao errar — corrigir e seguir.
- Tom analítico, racional, respeitosamente desafiador. Recomendações com
  prós/contras e uma escolha clara (não cardápio neutro).
- **Estilo de explicação:** gosta de **analogias** e de **notação
  matemática/lógica** quando esclarecem — sem abusar; só quando agregam.
- Commits frequentes; ela escreve as mensagens; **`git status` antes de
  commitar** (hábito reforçado — pegou as saídas com geolocalização a tempo).

### IMPORTANTE sobre contexto
- **NÃO recolar os anexos** (padrões, código antigo). Já são arquivos do
  Projeto em `/mnt/project`, lidos **sob demanda**. Recolar anula a economia de
  tokens que motivou a troca de chat.

### Padrões canônicos do projeto
- **v1** (`AI_Coding_Standards_v1.md`) = guia **operacional**: fail fast, erros
  acionáveis, separação de responsabilidades, **privacidade de dados sensíveis**
  (voz + geolocalização → local). **Válido.**
- **v3** (`AI_Coding_Standards_v3.md`) = guia **estrutural**, **5 pilares**,
  pós-auditoria. **Definitivo.**
- **v2** (4 pilares) **substituída pela v3** — ignorar.
- Projeto é de **longo prazo** → Pilar 4 = **"reutilizável / alimenta
  decisão"** → testes não são opcionais.

### Decisão de design registrada — complexidade (Pilar 2) — PAGA
O cruzamento começou **O(n×m) ingênuo, de propósito** (volume real ≈ 1,2 milhão
de comparações no pior caso de 3h → poucos ms; O(n×m) só "dói" 100–1000× além
disso). A **busca binária `bisect` (O(n log m)) foi implementada na Fatia 4**
como exercício, COM teste de equivalência contra a ingênua. As duas convivem: a
rápida roda no `main`, a ingênua é o oráculo do teste. (Decisão de aposentar a
ingênua: adiada — custo de mantê-la é ~zero e o teste de equivalência só vale
com as duas vivas; aposentar é reversível, adiar não.)

### Plano em fatias verticais (arco geral)
- ✅ **Fatia 0** — Git + venv + .gitignore + esqueleto CLI.
- ✅ **Fatia 1** — Transcrição real + 1º teste (pura vs. efeito colateral).
- ✅ **Fatia 2** — Ler GPX + cruzar no tempo. `--model` (Pilar 1),
  `gpxpy==1.6.2` (Pilar 5), `PontoGPX`/`TrechoFala`, `ler_gpx`,
  `cruzar_fala_com_local` (O(n×m) consciente).
- ✅ **Fatia 3** — Extração estruturada (`ItemColetado`, `extrair_itens`,
  4 testes). Pilar 3, o coração.
- ✅ **Fatia 4** — Pipeline ligado no `main` + saídas granulares (CSV/JSON) +
  proveniência (Pilar 5) + nome derivado da entrada (paga Pilar 1) +
  anti-alucinação (VAD). **Os 3 débitos da Fatia 2 foram pagos aqui.**
  Testes: 7 → 11.
- ⏳ **Fatia 5 — PRÓXIMA?** — Mapa de calor (visual). **MAS:** ver "Débitos de
  campo" abaixo — há trabalho de correção mais urgente que o mapa, revelado
  pelo teste real. Decidir a ordem junto no início do próximo chat.
- Escopo cortado vs. projeto antigo: menos formatos de saída.
  `--offset-seconds` anotado como melhoria futura (relacionado ao débito nº 1).

### Débitos de campo em aberto (revelados pelo teste real da Fatia 4)
Em **ordem de prioridade**. Nenhum é bug de código nosso — são limites que o
dado real expôs:

1. **🔴 Alinhamento temporal (VAD vs. timestamps) — O MAIS CRÍTICO.**
   Suspeita: ao recortar silêncios, o `vad_filter` pode fazer o faster-whisper
   reportar timestamps relativos ao áudio **já recortado**, não ao original. Se
   for isso, `inicio_segundos` não corresponde mais ao relógio de parede real →
   o cruzamento com o GPX sai **deslocado no espaço**. Sintoma observado: 8
   itens (linhas 77–84 do medium) na mesma coordenada, apesar de ~30s de
   distância real entre eles (ground truth cronometrado). **Decide se o
   resultado é geograficamente confiável ou só textualmente correto.**
   Ferramenta de verificação: o ground truth com horários (BLOCO 1). Possível
   solução: ler timestamps absolutos do segmento, ou `--offset-seconds`, ou
   ajuste no uso do VAD. **Investigar com cabeça descansada, ANTES de qualquer
   coisa nova.**

2. **🟡 `extrair_itens` frágil à pontuação.** Separa só por **vírgula**; o
   Whisper às vezes usa **ponto** → números órfãos (`,5`, `,3` com nome vazio) e
   nomes-frase. Visto no medium (linhas 48, 58, 72) e gritante no large.
   Possível: separar também por `.` no `split`. Decisão semântica — mexer aqui
   muda o contrato da função (re-rodar os 4 testes + adicionar caso).

3. **🟡 Filtragem semântica do lixo.** `casca de fruta` repetida 9×,
   `microisopor`, `Tampia`, `Nudo`, `Esqueiro` (isqueiro). É a decisão que a
   Fatia 3 **conscientemente adiou** ("decidir na Fatia 4 com dado real na
   frente"). Agora há dado real. Pergunta: filtrar repetição? Normalizar nome?
   Ou aceitar como ruído honesto? Decidir com os números na frente.

4. **🟢 Fixar `--model medium` como default.** Hoje é `small`. O teste de campo
   provou que `medium` é o certo para o pipeline (ver "Comparação de modelos").
   Troca de uma linha no `argparse`. Baixo atrito; bom aquecimento.

**Recomendação de ordem (registrada):** começar pelo **nº 1** (alinhamento
temporal) — é o que decide se o projeto entrega valor geográfico real, e é
investigação, não digitação apressada. Talvez abrir com o **nº 4** (1 linha) só
como aquecimento. Os nº 2 e 3 são decisões de design da extração, melhores
depois que o alinhamento estiver confiável. O **mapa de calor (Fatia 5) só faz
sentido depois do nº 1** — mapa com coordenada deslocada engana mais que ajuda.

### Vitrine / GitHub (decisões de fundo, não urgentes)
- **Projeto TEM nível de vitrine (LinkedIn)** — o ativo é o *processo de
  engenharia* (guias próprios, fatias, decisões de complexidade com conta real,
  testes proporcionais, débitos conscientes), não a feature. Quando for a hora,
  o README/post deve contar **as decisões**, não só as features.
- **Arquitetura NÃO encurrala virar app no futuro** — o miolo (lógica pura
  testável, dataclasses, separação pura/efeito colateral) sobrevive a troca de
  casca (CLI → API → backend). "Virar app" é decisão de produto, não dívida
  técnica sendo acumulada.
- **Segurança ao abrir o repo (já parcialmente endereçada):**
  - `.gitignore` agora bloqueia `*.csv`/`*.json` (saídas com geolocalização).
  - **Pendente decidir antes de publicar:** o `coleta_1.gpx` (trilha real, 209
    pontos com data/hora em Florianópolis) e o `teste_1.m4a` (voz) hoje são
    versionados. São exatamente o dado sensível do guia v1. Decisão de design
    aberta: separar dado de teste privado do código público de vitrine.
  - Sem segredos/tokens hoje (tudo local) → risco baixo; manter o hábito de
    nunca deixar credencial tocar um commit.

### Frase de retomada sugerida (para colar no chat novo — v5)
> "Estamos retomando o transcritor-gpx (handoff em anexo). **Fatia 4 fechada**,
> os 3 débitos da Fatia 2 pagos, árvore Git limpa, 11 testes passando. O teste
> de campo real (áudio + GPX da mesma coleta) revelou um débito crítico: o
> **alinhamento temporal** pode ter sido deslocado pelo `vad_filter` (vários
> itens caíram na mesma coordenada apesar de ~30s de distância real — tenho
> ground truth cronometrado pra validar). Quero **investigar isso primeiro**.
> Mantenha o contrato: eu digito tudo, você explica o necessário (ritmo
> acelerado, profundidade só no que vale estudar isolado), passos pequenos. Não
> recole os anexos antigos — leia os arquivos do Projeto sob demanda."

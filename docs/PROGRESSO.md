# Progresso do Projeto — transcritor-gpx

> Documento de handoff / estado do projeto. Serve para (1) retomar o trabalho
> em um novo chat sem recarregar todo o histórico e (2) documentar onde o
> projeto está, para qualquer pessoa (ou eu, no futuro) que abrir o repositório.

---

## BLOCO 0 — Decisão de escopo (MARCO — define o que o projeto É)

**O transcritor-gpx é um FORNECEDOR DE DADOS CONFIÁVEIS, não uma ferramenta de
análise.** Ele entrega, por coleta, um conjunto granular e padronizado:
**dejeto, quantidade, latitude, longitude** — em **CSV** e **JSON** (este último
com proveniência). Ponto final do escopo.

Toda análise a jusante — **mapa de calor, previsão de lixo, séries temporais,
dashboards** — é responsabilidade de **outros agentes/aplicações que consomem a
saída**. Nada disso mora neste repositório.

### Por que essa fronteira é a certa (e não um corte por preguiça)
- É o Pilar 3 levado à conclusão: modela-se no grão fino (item) e persiste-se
  granular; **agregação é derivável pelo consumidor**, o inverso não.
- O projeto deixa de "fazer tudo mais ou menos" e passa a **fazer uma coisa bem**:
  ser a fonte. Escopo nítido, fronteira defensável.
- **Mata por design** (não "fica pra depois"): `gerar_mapa_calor` e o
  `_agrupar_por_distancia` (clustering O(n³)) da referência `transcrever_coleta.py`
  — nunca foram portados, e agora se sabe que **não devem ser**. O único consumidor
  deles seria o mapa, que é fora de escopo.

### O que essa decisão passa a EXIGIR (contrato vira interface pública)
No instante em que outro agente consome o CSV sem perguntar nada, a saída deixa
de ser conveniência e vira **promessa**. Três obrigações sobem de prioridade
(todas pequenas, todas na linha "alimenta decisão/downstream" do Pilar 4):
1. **Schema estável e versionado** — as colunas (`nome, quantidade, latitude,
   longitude`) são contrato. Alterá-las é *breaking change*. O `versao_transcritor`
   (já existe na proveniência, Pilar 5) deixa de ser decorativo e vira a chave pela
   qual o consumidor sabe com qual contrato fala.
2. **Semântica do `null` documentada** — `quantidade: None` = "não foi ditado
   número" (1 item implícito), **≠ zero**. Óbvio para quem coletou, ambíguo para
   quem consome → tem de estar escrito onde o consumidor lê.
3. **Validação de schema na saída** — teste afirmando que o CSV sai com exatamente
   estas colunas, nesta ordem. Deixa de ser zelo e vira a rede que impede quebrar o
   consumidor sem perceber.

### Abertura para o futuro (sem arrastar o projeto)
As análises ficam documentadas como **pontos de extensão para consumidores**, não
como trabalho pendente deste repo. "Terminado" aqui significa: a fonte é confiável,
padronizada e versionada — melhorias futuras são de quem consome, ou um v2 do
contrato, conscientemente versionado.

---

## BLOCO 1 — Estado do projeto

### O que é
Ferramenta de linha de comando (Python) que transcreve um áudio com **Whisper
local** (faster-whisper, 100% offline) e cruza cada item ditado com os pontos de
um arquivo **GPX**, para georreferenciar o que foi coletado. Caso de uso real:
levantamento de lixo de praia, ditando os itens encontrados enquanto um app
grava o trajeto. **Entrega = dados (CSV/JSON), não análise** (ver Bloco 0).

Dois objetivos, nesta ordem:
1. **Aprender boas práticas de programação** (objetivo principal).
2. Tornar o projeto utilizável (secundário).

### Ambiente (confirmado, funcionando)
- **SO/terminal:** Windows + PowerShell.
- **Python 3.14.6**, Git na branch `master`, FFmpeg presente, VS Code.
- **venv** ativo (`.venv`); ativar com `.\.venv\Scripts\Activate.ps1`.
- **Libs:** `faster-whisper` (execução), `gpxpy==1.6.2` (travado com `==`, Pilar 5),
  `pytest` (dev). `bisect`, `argparse`, `dataclasses`, `importlib.metadata` da stdlib.

### Pipeline atual (`transcritor.py`, VERSAO = "0.5.0")
`main` executa, em ordem:
`validar_audio` → checa GPX → `transcrever` (palavras) → `extrair_itens` →
**`filtrar_itens`** → `ler_gpx` → **`cruzar_no_tempo`** → `montar_linhas_csv` →
`escrever_csv` + `escrever_json` (proveniência + schema do contrato).

Saída: `<nome_audio>.csv` (uma linha por item: nome, quantidade, lat, lon) e
`<nome_audio>.json` (proveniência + itens).

### Inventário de funções
- **Dataclasses:** `PontoGPX(time, lat, lon, ele)`,
  `PalavraFala(texto, inicio_segundos, fim_segundos)`,
  `ItemColetado(nome, quantidade, inicio_segundos)`.
  (`TrechoFala` **removida** na frente 2 — saiu do pipeline com a colapsação do
  cruzamento; não restou consumidor.)
- **`extrair_itens(palavras)`** — PURA. Parser por palavra: acumula num buffer até
  bater delimitador (palavra terminando em `,` **ou** `.`); `flush` monta o
  `ItemColetado` com tempo = início da 1ª palavra do grupo. Teto
  `LIMITE_PALAVRAS = 4` força flush quando o modelo não pontua (rede de
  segurança). Descarta número órfão (nome vazio = ruído de pontuação).
- **`filtrar_itens(itens)`** — PURA. Remove ruído de fala que não nomeia item.
  Regra **conservadora por token**: descarta um item só se TODOS os tokens do nome
  estão em `TOKENS_RUIDO`. "vai pegar sim" morre; "pega esse isopor" sobrevive
  (tem substantivo). Filosofia: na dúvida, deixa passar — falso positivo perde
  dado em silêncio; lixo que escapa é visível e apagável. `TOKENS_RUIDO` é
  **semente**, a calibrar com `palavras_coleta_1.json`.
- **`transcrever(caminho, modelo)`** — EFEITO COLATERAL. `word_timestamps=True`,
  `vad_filter=True`, `condition_on_previous_text=False`, `language="pt"`. Devolve
  `list[PalavraFala]`. ⚠️ **Nota de sincronia:** esses params de decode estão
  replicados em `montar_proveniencia` (bloco `decode`) — débito consciente, ver
  abaixo.
- **`ler_gpx(caminho)`** — efeito colateral (lê disco). Agora termina em
  `return ordenar_e_validar_pontos(pontos)`: a ordenação/validação deixou de ser
  promessa e virou **invariante garantida** (frente 1).
- **`ordenar_e_validar_pontos(pontos)`** — PURA (NOVO, frente 1). Descarta ponto
  com `time is None`, ordena o resto por tempo, e levanta `ErroDoUsuario` se a
  lista filtrada ficar vazia. **Um cheque cobre dois buracos:** GPX sem trkpt e
  GPX com pontos mas sem timestamp viram o mesmo estado (lista vazia) — antes,
  qualquer um estourava `IndexError` cru lá no `pontos[0].time`. Limitação
  consciente: assume timezone consistente entre pontos (misturar naive/aware
  levantaria `TypeError` no sort — fora de escopo deste passo).
- **`cruzar_no_tempo(faladores, pontos)`** — PURA (NOVO, frente 2; **substitui as
  três `cruzar_*` antigas**). Agnóstica de tipo (`TypeVar`): serve a qualquer
  objeto com `.inicio_segundos`. `bisect`, **O(n log m)**, caminho de produção.
  Pressupõe `pontos` ordenado por tempo — invariante garantida por
  `ordenar_e_validar_pontos`. O oráculo ingênuo O(n×m) migrou para o arquivo de
  teste (`_cruzar_ingenuo`), onde oráculo deve viver: agora a equivalência guarda
  o caminho **de produção**, não um caminho morto.
- **`montar_linhas_csv(pares)`** — PURA, uma linha por item.
- **`escrever_csv`**, **`montar_proveniencia`**, **`escrever_json`** — saída +
  proveniência (Pilar 5). `montar_proveniencia` agora carrega, além de
  `versao_transcritor`/`modelo_whisper`/`gerado_em`/origem/`schema`:
  - **`versao_faster_whisper`** (frente 3) — versão **instalada** da lib, lida em
    runtime via `_versao_faster_whisper()`.
  - **`decode`** (frente 3) — os params que afetam o resultado da transcrição
    (`vad_filter`, `condition_on_previous_text`, `word_timestamps`, `language`).
- **`_versao_faster_whisper()`** — (NOVO, frente 3). Lê
  `importlib.metadata.version("faster-whisper")`; degrada para `"desconhecida"` se
  o metadado faltar, **em vez de derrubar a geração da saída** por um campo de
  proveniência (trade-off oposto ao do `validar_audio`, de propósito: lá a falha é
  cedo e barata, aqui é tarde e cara).
- `ErroDoUsuario`, `validar_audio` — fail fast com mensagem acionável (guia v1).

### Testes (18, todos verdes)
- `extrair_itens` (7): normal, sem_numero, separa_por_ponto, ultimo_sem_pontuacao,
  vazio, corta_sem_pontuacao (teto), descarta_numero_orfao.
- `filtrar_itens` (3): remove_ruido_puro, preserva_substantivo_com_ruido
  (circuito do falso positivo), vazio.
- **`ordenar_e_validar_pontos` (3, NOVO frente 1):** ordena (fora de ordem →
  ordenado), descarta_sem_tempo (filtra `time=None`), **vazio_levanta** (único
  ponto datado-de-`None` → `ErroDoUsuario`, não `IndexError`). O terceiro é o que
  importa: cobre os dois buracos num cheque só.
- **`cruzar` (2, reformulado frente 2):**
  `test_cruzar_no_tempo_acha_ponto_mais_proximo` (item entre dois pontos →
  exercita o desempate `bisect_left`) e `test_cruzar_no_tempo_equivale_ao_ingenuo`
  (equivalência contra `_cruzar_ingenuo`, oráculo local ao teste). Substituem os
  três testes antigos (`cruzar_acha_*`, `rapido_equivale_*`, `cruzar_itens_*`).
- **`csv_tem_schema_estavel`** — escreve em `tmp_path`, relê com `utf-8-sig`,
  afirma cabeçalho `== [nome, quantidade, latitude, longitude]`. Trava a ordem
  das colunas no arquivo real (que o consumidor abre = contrato).
- `montar_linhas_csv_granular_e_preserva_none`.
- **`montar_proveniencia_campos_estaveis` (estendido frente 3):** além dos campos
  antigos, agora afirma `versao_faster_whisper` por **presença/não-vazio** (é
  circunstância de ambiente, não design — cravar valor mentiria após upgrade) e
  `decode` por **valor exato** (é contrato de reprodutibilidade — mudar sem querer
  faria a proveniência mentir). Mesma assimetria do par `schema["colunas"]` (`==`)
  vs `gerado_em` (`in`).

### Estado do Git
- Branch `master`, árvore limpa após os commits desta sessão.
- **Refinos desta sessão (3 frentes — fonte mais confiável antes do 1.0.0):**
  - **Frente 1** — invariante do `ler_gpx`: commit `37b220d`
    ("invariante em ler_gpx + função pura testada"). 55+/13-.
  - **Frente 2** — colapsar três `cruzar_*` em `cruzar_no_tempo` (agnóstica de
    tipo) + oráculo ingênuo movido pro teste + `TrechoFala` removida:
    commit `<hash frente 2 — preencher>`. `transcritor.py` fortemente negativo
    (saíram 2 funções + 1 dataclass).
  - **Frente 3** — proveniência: versão da faster-whisper + params de decode:
    commit `3d676eb` ("versão da faster-whisper + params de decode na
    proveniência"). 26+.
  - **Notas de sincronia + débito do decode duplicado:**
    commit `<hash — preencher>`.
- Marcos anteriores relevantes: `0574746` (3 peças do contrato de fornecedor —
  ver Bloco 2; o "teste direto de `cruzar_itens_com_local`" desse commit foi
  **superado** pela frente 2, que o transformou no teste de equivalência sobre
  `cruzar_no_tempo`), `9879530` (ponte do README → PROGRESSO, fim da limpeza
  pré-GitHub).
- **Aprendizado de hygiene mantido:** ler `git diff --stat` **antes** do commit,
  não só `git status` — número grande = ou divide, ou ajusta o rótulo. Aplicado
  nesta sessão: cada frente saiu como um commit de escopo único, sem surpresa
  pós-commit.

### Débito consciente em aberto
- **Params de decode duplicados** (`transcrever` ↔ `montar_proveniencia`),
  hardcoded nos dois pontos, com **notas de sincronia cruzadas** (a de
  `transcrever` é a fonte e descreve o débito; a de `montar_proveniencia` se
  declara cópia). Risco: mudar o decode em `transcrever` e esquecer o espelho faz
  a proveniência **mentir** sobre como o dado foi gerado.
  - **Por que adiado, não pago:** é débito que *ameaça*, não que *dói* — params
    são constantes que não variam por execução (probabilidade de deriva
    baixa); fechar agora mexeria na assinatura limpa de `transcrever` (devolver
    `(palavras, params)` ou um resultado estruturado) sem dor presente que
    justifique. **Regra:** paga débito que dói, registra débito que ameaça.
  - **Como fechar quando valer:** `transcrever` devolve os params que usou; a
    proveniência lê de lá (fonte única). Atacar quando já houver razão real pra
    mexer na assinatura — aí o custo da correção cai pra perto de zero.

---

## BLOCO 1.5 — Histórico da Fatia 5 (alinhamento temporal) — RESOLVIDO

O teste de campo real (`coleta_1`) revelou 8 itens caindo na **mesma** coordenada
apesar de ~30s de distância real. Fechamento:

- **Causa real:** não era offset (translação preserva distância → desloca, não
  colapsa). Era **granularidade**: o cruzamento era por trecho, e um trecho de
  ~6 min continha 8 itens, todos herdando a coordenada do início do trecho.
- **Correção:** cruzar **por item** via `word_timestamps`. Validado em campo —
  itens distintos, coordenadas distintas. Erro por palavra vs. ground truth foi
  sub-segundo (isqueiro 3705,6s / gt 3705; tampinha 3733,9s / gt 3734).
- **Morto de vez:** o `--offset-seconds` previsto resolveria um problema que não
  existe.

### Limitações conscientes (Pilar 3, documentadas)
- **Fronteira em trecho sem pontuação:** sem pausa, o teto de 4 palavras fatia em
  fronteiras heurísticas, não reais — limite do modelo, não bug. Alavanca real é a
  ditada (protocolo), não o parser.
- Não trata número por extenso, número antes do nome, nem corrige transcrição.

---

## BLOCO 1.6 — Protocolo de captura (a calibrar em campo)

Causa-raiz do defeito de fronteira = ditada em rajada contínua. Ajustar a captura
é mais barato que heurística de parser. Próximas coletas:

- **1 GPX + 1 M4A por estirão** (blocos de ~10 min). Mantém `t0 = pontos[0].time`
  válido, perda contida, transcrição iterável.
- **Pausa nítida (~1s) entre itens** → força o modelo a pontuar → parser acerta a
  fronteira real. Teto de palavras vira rede de segurança, não mecanismo principal.
- **Quantidade logo após o nome** ("isopor … tampinha cinco … microplástico dez").

---

## BLOCO 1.7 — Limpeza pré-GitHub — CONCLUÍDA

Auditoria de exposição peça por peça antes de qualquer push:
- `git ls-files`: único dado privado rastreado era `coleta_1.gpx`.
- `git log --all --full-history`: revelou `teste_1.m4a` (11s, fixture) em
  `608ad6c`. LIÇÃO: `ls-files` mostra o índice ATUAL, não a história;
  removido-do-tree ≠ apagado-da-história. Fixture aceita (inócua).
- Identidade dos commits: JÁ anonimizada — autor único via Apple private relay
  (`...@privaterelay.appleid.com`) em TODOS os commits. Sem nome real / e-mail
  pessoal. Nada a fazer.
- Áudio real (`coleta_1.m4a`) e JSONs derivados: nunca commitados (confirmado).
- WikiLoc Trail ID (19682859) no `coleta_1.gpx`: ACEITO público. Raciocínio: o
  ID é pesquisável e funciona como ponteiro de conta → bridge de identidade
  (liga repo ↔ perfil ↔ histórico de trilhas), classe de risco distinta da rota
  isolada. Decisão consciente; sem cirurgia de história.

Resultado: nada sensível vai junto no push.

---

## BLOCO 2 — Como retomar e ENCERRAR

### Contrato pedagógico
- **A pessoa digita TODO o código.** Modo **prático**: explicação só do necessário,
  ritmo acelerado, profundidade reservada ao que vale estudo isolado.
- Passos pequenos: trecho → roda → cola o resultado → segue. Erro é material.
- Commits frequentes; **a pessoa escreve as mensagens**; `git status` antes de
  commitar; `git commit -m` direto (sem editor).
- Tom analítico, racional, respeitosamente desafiador.

### IMPORTANTE sobre contexto
- **NÃO recolar os anexos** (padrões, código antigo). São arquivos do Projeto, em
  `/mnt/project`, lidos sob demanda.

### Padrões canônicos
- **v1** (`AI_Coding_Standards_v1.md`) = guia **operacional**. Válido.
- **v3** (`AI_Coding_Standards_v3.md`) = guia **estrutural**, **5 pilares**. Definitivo.
- **v2** = substituída pela v3, ignorar.
- Projeto = **fornecedor / alimenta decisão** → testes e schema não são opcionais.

### Plano em fatias
- ✅ **Fatia 0** — Git + venv + esqueleto CLI.
- ✅ **Fatia 1** — Transcrição + 1º teste.
- ✅ **Fatia 2** — Ler GPX + cruzar no tempo (O(n×m) + bisect).
- ✅ **Fatia 3** — Extração estruturada dos itens (Pilar 3).
- ✅ **Fatia 4** — Saídas CSV/JSON granular + proveniência (Pilar 5).
- ✅ **Fatia 5** — Alinhamento por palavra. Débitos nº1 e nº2 pagos.
- ✅ **Fatia 6** — Filtro de lixo semântico (`filtrar_itens`). Débito nº3 pago.
- ✅ **MARCO** — Escopo definido: **fornecedor de dados** (Bloco 0).
- ✅ **CONTRATO** — 3/4 peças do contrato de fornecedor fechadas. Bump `1.0.0`
  retido pelo campo.
- ✅ **Limpeza pré-GitHub** — sanitização + `.gitignore` + README (Bloco 1.7).
- ✅ **Runner de lote** — orquestração por FORA do núcleo (`transcrever_lote.ps1`).
- ✅ **Refino 1 (frente 1)** — invariante de `ler_gpx` (`ordenar_e_validar_pontos`).
- ✅ **Refino 2 (frente 2)** — uma `cruzar_no_tempo` no lugar de três (anti-padrão
  dos dois relógios saiu do código, não só do papel).
- ✅ **Refino 3 (frente 3)** — proveniência reproduzível (versão da lib + decode).

### Fila de encerramento (a fonte está quase pronta — esta é a lista que FECHA)
Ordem deliberada:
1. **Validação de campo** do protocolo de captura (Bloco 1.6) — precisa do áudio
   gravado com ditada pausada. Fecha o loop empírico.
2. **Formalizar o contrato de fornecedor** — **3/4 peças FEITAS** (commit `0574746`):
   - ✅ semântica do `null` documentada **no próprio dado** (`schema.quantidade_null`
     na proveniência) — viaja junto com a saída, à prova de deriva. `quantidade: None`
     = 1 implícito, ≠ zero.
   - ✅ teste de **schema da saída** (`csv_tem_schema_estavel` — colunas exatas,
     nesta ordem, no arquivo real).
   - ✅ **teste do cruzamento** (frente 2: equivalência sobre `cruzar_no_tempo`,
     o caminho de produção — superou o teste direto por item do `0574746`).
   - ⏸️ **bump de versão RETIDO de propósito.** `0.5.0` → `1.0.0` = "prometo este
     schema"; não se promete 1.0 de uma fonte que ainda não se viu funcionar com a
     ditada pausada nova. **Este é o nó que liga o contrato (feito) à validação de
     campo (item 1).** O bump acontece *depois* do campo confirmar — não antes.
     (A frente 3 reforça este nó: um dado 1.0.0 agora sabe dizer com qual
     `faster-whisper` e quais params foi gerado.)
3. ✅ **Limpeza pré-GitHub** — CONCLUÍDA (Bloco 1.7).

### FORA de escopo, por design (a "abertura para o futuro")
Mapa de calor, previsão de lixo, séries temporais, dashboards → **responsabilidade
do consumidor**, deriváveis do CSV/JSON. Documentados como pontos de extensão, não
como pendência deste repo. Não construir aqui.

**Lote NÃO é análise — é orquestração.** Rodar o fornecedor N vezes não expande
o contrato (continua `nome, quantidade, lat, lon` por coleta). Por isso vive FORA
do `transcritor.py` (`transcrever_lote.ps1`), não como `--batch` dentro do núcleo
testado.

### Princípios / aprendizados
- **`git ls-files` ≠ história.** Mostra o índice atual; `git log --all
  --full-history -- <glob>` mostra o que o repo realmente carrega.
- **`.gitignore` só barra o futuro.** Arquivo já rastreado segue versionado;
  exige `git rm --cached`.
- **Generalização tem dois lados.** Entrada (`sys.argv`) E saída (nome derivado
  do stem). Saída hardcoded "mente" quando a entrada generaliza.
- **Invariante garantida > invariante documentada.** O PROGRESSO dizia "ler_gpx
  entrega ordenado" sem o código garantir — doc e código eram **dois relógios**.
  A frente 1 fez a função *enforçar* o que a doc *prometia*.
- **Anti-padrão dos dois relógios, no código:** três `cruzar_*` que diferiam só
  no tipo eram três cópias que podiam divergir. Colapsar em uma agnóstica de tipo
  (frente 2) mata a deriva; o oráculo ingênuo pertence ao **teste**, não à
  produção.
- **Doc de estado-atual vs registro histórico.** Estado-atual (inventário,
  pipeline) se **atualiza** — mente se ficar velho. Registro histórico ("o commit
  X fez Y") **não se falsifica** — anota-se o evento novo por cima. Reescrever o
  passado de um commit seria mentir.
- **Proveniência: trava o que é design, verifica o que é ambiente.** Params de
  decode e colunas → `==` (contrato). Versão instalada e timestamp → presença
  (`in`/truthy), nunca valor fixo — cravar versão quebraria no próximo upgrade e
  seria teste mentiroso.
- **Débito que dói vs débito que ameaça.** Paga o que dói; registra (visível,
  contido, com intenção datada) o que só ameaça. O decode duplicado é do segundo
  tipo — fechar quando o custo da correção já for baixo por outro motivo.
- **Saída cai no diretório de execução.** `transcritor.py` grava `<stem>.csv/.json`
  sem diretório → na raiz onde se roda, não ao lado do áudio. Ponto de decisão
  futuro (saída ao lado do áudio? pasta `saidas/`?). O `.gitignore` já barra esses
  na raiz.

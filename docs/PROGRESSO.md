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
  `pytest` (dev). `bisect`, `argparse`, `dataclasses` da stdlib.

### Pipeline atual (`transcritor.py`, VERSAO = "0.5.0")
`main` executa, em ordem:
`validar_audio` → checa GPX → `transcrever` (palavras) → `extrair_itens` →
**`filtrar_itens`** → `ler_gpx` → `cruzar_itens_com_local` → `montar_linhas_csv` →
`escrever_csv` + `escrever_json` (proveniência + schema do contrato).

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
- **`filtrar_itens(itens)`** — PURA (NOVO, Débito nº3). Remove ruído de fala que
  não nomeia item. Regra **conservadora por token**: descarta um item só se TODOS
  os tokens do nome estão em `TOKENS_RUIDO`. "vai pegar sim" morre; "pega esse
  isopor" sobrevive (tem substantivo). Filosofia: na dúvida, deixa passar — falso
  positivo perde dado em silêncio; lixo que escapa é visível e apagável.
  `TOKENS_RUIDO` é **semente**, a calibrar com `palavras_coleta_1.json`.
- **`transcrever(caminho, modelo)`** — EFEITO COLATERAL. `word_timestamps=True`,
  `vad_filter=True`, `condition_on_previous_text=False`. Devolve `list[PalavraFala]`.
- **`ler_gpx(caminho)`** — efeito colateral (lê disco). Entrega pontos ordenados
  por tempo.
- **`cruzar_fala_com_local`** (ingênua, O(n×m)) + **`cruzar_fala_com_local_rapido`**
  (bisect, O(n log m), por trecho) — mantidas como **par de equivalência**: a
  ingênua é o oráculo do teste da rápida (Pilar 2 + 4).
- **`cruzar_itens_com_local(itens, pontos)`** — bisect, O(n log m), **por item**.
  Caminho de produção. Cada item carrega seu `inicio_segundos`, então ganha sua
  própria coordenada. ✅ **Teste direto fechado** (AAA, pontos à mão, item entre
  dois pontos para exercitar o desempate `bisect_left`) — não é redundante com a
  equivalência do trecho: guarda um circuito que nenhum outro teste toca (a função
  é cópia separada da lógica, em `ItemColetado` em vez de `TrechoFala`).
- **`montar_linhas_csv(pares)`** — PURA, uma linha por item.
- **`escrever_csv`**, **`montar_proveniencia`** (PURA, só lê o relógio; agora
  carrega o bloco `schema` = colunas do contrato + semântica do `null`),
  **`escrever_json`** — saída + proveniência (Pilar 5).
- `ErroDoUsuario`, `validar_audio` — fail fast com mensagem acionável (Pilar v1).

### Testes (16, todos verdes)
- `extrair_itens`: normal, sem_numero, separa_por_ponto, ultimo_sem_pontuacao,
  vazio, corta_sem_pontuacao (teto), descarta_numero_orfao.
- `filtrar_itens`: remove_ruido_puro, preserva_substantivo_com_ruido
  (circuito do falso positivo), vazio.
- `cruzar`: acha_ponto_mais_proximo (trecho), rapido_equivale_ao_ingenuo
  (equivalência), **cruzar_itens_acha_ponto_mais_proximo** (NOVO — teste direto
  por item, fecha o ⚠️ antigo).
- **`csv_tem_schema_estavel`** (NOVO) — escreve em `tmp_path`, relê com
  `utf-8-sig`, afirma cabeçalho `== [nome, quantidade, latitude, longitude]`.
  Trava a ordem das colunas no ponto onde ela é fixada (`escrever_csv`), não na
  função pura — é o arquivo que o consumidor abre que vira contrato.
- `montar_linhas_csv_granular_e_preserva_none`.
- `montar_proveniencia_campos_estaveis` (estendido) — agora também afirma
  `schema["colunas"] == [...]` (`==`, ordem é contrato) e `"quantidade_null" in
  schema` (`in`, existência da regra, não sua redação).

### Estado do Git
- Branch `master`, árvore limpa após o commit.
- Último marco: **3 peças do contrato de fornecedor fechadas e commitadas**
  (commit `0574746`): teste direto de `cruzar_itens_com_local`, teste de schema
  do CSV, campo `schema` na proveniência + asserts.
- Commits desta sessão (limpeza pré-GitHub + runner de lote):
  - `35b75d4` — rótulos de Pilar/Débito/Fatia genericizados no `transcritor.py`
    (mantida a frase de raciocínio, removido o ponteiro à moldura externa).
  - `40d7ce4` — `diagnostico_*.py`: path via `sys.argv[1]` (some `C:\Users\pedro\...`)
    + nome de saída derivado de `Path(CAMINHO).stem`.
  - `54e2b05` — `.gitignore`: corrige encoding (mojibake do PowerShell) e amplia
    para `*.csv` + `*.json` (cobre `coleta_*.json`/`teste_*.json` que o glob
    estreito não pegava — eram saída do transcritor, dado de campo).
  - `f0bdddc` — README.md (contrato em prosa para o leitor humano).
  - `transcrever_lote.ps1` — runner de lote (commitado).
- Árvore limpa.
  ⚠️ Nota de honestidade: esse commit saiu **gordo** (165+/98-) porque a cópia
  versionada do `transcritor.py` estava atrás do local (pré-Fatia 6) — varreu de
  uma vez `filtrar_itens` + o contrato. Rótulo ficou estreito para o conteúdo.
  Aprendizado p/ frente: ler o tamanho do diff (`git diff --stat`) **antes** do
  commit, não só `git status` — número grande = ou divide, ou ajusta o rótulo.
- Commit anterior relevante: `c8919ac` (granularidade ditado×coordenada +
  os dois `diagnostico_*.py`).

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
- ✅ **CONTRATO** — 3/4 peças do contrato de fornecedor fechadas (teste por item,
  teste de schema, semântica do `null` no dado). Bump `1.0.0` retido pelo campo.
- ✅ **Limpeza pré-GitHub** — sanitização + `.gitignore` + README (Bloco 1.7).
- ✅ **Runner de lote** — orquestração por FORA do núcleo (`transcrever_lote.ps1`).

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
   - ✅ **teste direto de `cruzar_itens_com_local`** (AAA, pontos à mão) — ⚠️ fechado.
   - ⏸️ **bump de versão RETIDO de propósito.** `0.5.0` → `1.0.0` = "prometo este
     schema"; não se promete 1.0 de uma fonte que ainda não se viu funcionar com a
     ditada pausada nova. **Este é o nó que liga o contrato (feito) à validação de
     campo (item 1).** O bump acontece *depois* do campo confirmar — não antes.
3. ✅ **Limpeza pré-GitHub** — CONCLUÍDA:
   - ✅ separar dado-privado de código-público (auditoria do Bloco 1.7);
   - ✅ `diagnostico_*.py` sanitizados (path + nome de saída);
   - ✅ `.gitignore` (rede contra dado de campo futuro);
   - ✅ README confirmando o contrato.

### FORA de escopo, por design (a "abertura para o futuro")
Mapa de calor, previsão de lixo, séries temporais, dashboards → **responsabilidade
do consumidor**, deriváveis do CSV/JSON. Documentados como pontos de extensão, não
como pendência deste repo. Não construir aqui.

**Lote NÃO é análise — é orquestração.** Rodar o fornecedor N vezes não expande
o contrato (continua `nome, quantidade, lat, lon` por coleta). Por isso vive FORA
do `transcritor.py` (`transcrever_lote.ps1`), não como `--batch` dentro do núcleo
testado. Distingue-se de mapa/clustering/dashboards, que são trabalho do consumidor
e SEGUEM fora. Recategorizado conscientemente: orquestração entra (por fora);
análise a jusante continua fora.

### Princípios / aprendizados
- **`git ls-files` ≠ história.** Mostra o índice atual; `git log --all
  --full-history -- <glob>` mostra o que o repo realmente carrega.
- **`.gitignore` só barra o futuro.** Arquivo já rastreado segue versionado;
  exige `git rm --cached`. (Não precisou aqui — gpx aceito público.)
- **Generalização tem dois lados.** Entrada (`sys.argv`) E saída (nome derivado
  do stem). Saída hardcoded "mente" quando a entrada generaliza.
- **Encoding em arquivo de config.** PowerShell salvou `.gitignore` em mojibake;
  comentário sem acento = à prova de ambiente. Caminho com espaço na linha de
  comando exige aspas.
- **Saída cai no diretório de execução.** `transcritor.py` grava `<stem>.csv/.json`
  sem diretório → na raiz onde se roda, não ao lado do áudio. Ponto de decisão
  futuro (saída ao lado do áudio? pasta `saidas/`?). O `.gitignore` já barra esses
  na raiz.

### Frase de retomada sugerida
> "Retomando o transcritor-gpx. Limpeza pré-GitHub CONCLUÍDA (auditoria de
> exposição, sanitização, `.gitignore`, README) e runner de lote por fora do
> núcleo (`transcrever_lote.ps1`, pular-e-reportar). 16 testes verdes, árvore
> limpa, push ainda NÃO feito (decisão separada). Bump `1.0.0` segue retido até
> validação de campo do protocolo de captura — o gate de pé. Próximo: [validação
> de campo / decidir push / diretório de saída do lote]. Mantenha o contrato: eu
> digito tudo, modo prático, passos pequenos. Não recole os anexos antigos."

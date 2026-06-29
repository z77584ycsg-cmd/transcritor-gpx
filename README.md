# transcritor-gpx

Transcreve áudio de campo com Whisper local e cruza cada item ditado com as
coordenadas de um arquivo GPX, gerando uma saída georreferenciada em CSV e JSON.

**Status:** v0.5.0 — schema de saída estável; validação de campo do protocolo de
captura pendente (ver seção *Estado e limitações*).

## O que é (e o que não é)

`transcritor-gpx` é um **fornecedor de dados**. Por coleta, ele entrega um
conjunto granular e padronizado — uma linha por item coletado, com `nome`,
`quantidade`, `latitude` e `longitude` — em CSV e JSON. Esse é o limite do escopo.

Toda análise a jusante — mapa de calor, séries temporais, previsão, dashboards —
é responsabilidade de quem consome a saída, não mora neste repositório. A
fronteira é deliberada: a ferramenta faz uma coisa (ser a fonte confiável) e
deixa a visualização e a agregação para o consumidor, que pode derivá-las do
dado granular.

## Caso de uso

Levantamento de lixo de praia. Você percorre um trecho ditando em voz alta os
itens encontrados ("isopor, tampinha cinco, microplástico dez") enquanto um app
de GPS grava o trajeto. A ferramenta devolve cada item dito com a coordenada onde
ele foi registrado — pronto para mapear, somar ou cruzar com outras coletas.

## Como funciona

O áudio é transcrito localmente pelo Whisper (faster-whisper, 100% offline — voz
e GPS nunca saem da máquina). A transcrição sai com timestamp por palavra, o que
permite dar a cada item a sua própria coordenada: cada item é cruzado com o ponto
GPX mais próximo no tempo. O resultado é gravado em CSV (os dados) e JSON (os
dados + proveniência de como foram gerados).

## Contrato de saída

Cada linha do CSV é um item coletado. As colunas, **nesta ordem**, são o contrato:

| coluna | tipo | significado |
|---|---|---|
| `nome` | texto | o item ditado |
| `quantidade` | inteiro ou vazio | quantos; **vazio = 1 item implícito** (ver abaixo) |
| `latitude` | decimal | coordenada do ponto GPX mais próximo no tempo |
| `longitude` | decimal | coordenada do ponto GPX mais próximo no tempo |

**Semântica do `quantidade` vazio (`null` no JSON):** significa "não foi ditado
número" → **1 item implícito**. **Não é zero.** Quem coletou sabe disso
intuitivamente; quem consome o dado precisa que esteja escrito.

O JSON acompanha um bloco `proveniencia` com a versão da ferramenta, o modelo
Whisper usado, o timestamp de geração e os arquivos de origem — e repete o schema
das colunas. O dado se autodescreve. O campo `versao_transcritor` é a chave pela
qual o consumidor sabe com qual versão do contrato está falando: mudar as colunas
é *breaking change* e sobe a versão.

## Instalação

Requisitos: Python 3.14, [ffmpeg](https://ffmpeg.org/) no PATH.

```
python -m venv .venv
# Windows:       .\.venv\Scripts\Activate.ps1
# Linux/macOS:   source .venv/bin/activate
pip install -r requirements.txt
```

## Uso

```
python transcritor.py --audio caminho/do/audio.m4a --gpx caminho/do/trajeto.gpx --model medium
```

A saída são dois arquivos no diretório atual, nomeados a partir do áudio:
`<nome_do_audio>.csv` e `<nome_do_audio>.json`.

**Sobre `--model`:** `medium` é a recomendação. Não por ser "o mais preciso" no
abstrato, mas porque a forma da saída dele — segmentos curtos, separados por
vírgula — casa com o parser que separa os itens. O `large` produz segmentos
longos com ponto final, que colam vários itens numa linha só.

**Premissa de alinhamento:** o cruzamento assume que o áudio e o GPX cobrem a
mesma janela e começam juntos (o primeiro ponto do GPX = instante zero do áudio).
Grave a faixa de áudio e o trajeto no mesmo estirão.

## Decisões de design

- **Timestamp por palavra, não por trecho.** Cruzar no grão do trecho fazia
  vários itens de um mesmo trecho longo herdarem a mesma coordenada. Descer para
  o timestamp de cada palavra deu a cada item a sua própria posição — validado em
  campo, com erro sub-segundo contra o ground truth.
- **Estrutura granular na origem.** A saída é uma linha por item mesmo quando o
  consumidor só quer um total. Agregação se deriva do granular; o caminho inverso
  obriga a reprocessar a fonte.
- **Complexidade proporcional.** O cruzamento usa busca binária (O(n log m))
  sobre os pontos ordenados por tempo. A versão ingênua O(n×m) ficou no código de
  propósito, como oráculo do teste de equivalência da versão rápida.
- **Offline por privacidade.** Voz e trajeto são dados pessoais. A transcrição
  roda localmente; nada é enviado a serviços de terceiros.
- **Filtro de ruído conservador.** Um item só é descartado se *todos* os seus
  tokens forem preenchimento de fala. Perder uma coleta real em silêncio é pior
  do que deixar passar lixo visível — que é fácil de apagar depois.
- **Proveniência viaja com o dado.** Todo JSON carrega como foi gerado (versão,
  modelo, parâmetros, timestamp), para que um resultado de hoje continue
  rastreável daqui a meses.

## Estado e limitações

v0.5.0. O schema de saída já é estável. O bump para 1.0.0 está retido de propósito
até a validação em campo do protocolo de captura (ditada com pausa nítida entre
itens, que força o modelo a pontuar e o parser a acertar a fronteira real de cada
item). Não se promete 1.0 de uma fonte antes de vê-la funcionar com a captura nova.

Limitações conhecidas e documentadas — não escondidas:

- **Número por extenso é inconsistente** — não confiável para quantidade. O
  parser só captura dígito; não converte extenso. Mas o Whisper às vezes já
  transcreve o número falado como dígito ("um" → `1`, visto em campo) e aí o
  parser o pega — e às vezes não, e o extenso vira parte do nome (quantidade
  `null`). O resultado depende do modelo; confira a quantidade na saída quando
  ela importar.
- A fronteira entre itens depende de pausa na fala; sem pausa, um teto de 4
  palavras corta em fronteiras heurísticas, não reais.
- Não corrige erros de transcrição do Whisper.
- Número ditado antes do nome não é tratado.

A alavanca principal contra esses limites é o protocolo de captura (como se dita),
não heurística no parser.

## Testes

18 testes cobrindo a lógica pura — parsing dos itens, cruzamento com
coordenada, schema da saída — executando em segundos:

​```
pytest -q
​```

## Histórico de decisões

O raciocínio de engenharia e o histórico de decisões deste projeto estão em
[`docs/PROGRESSO.md`](docs/PROGRESSO.md) — diário de desenvolvimento, não
documentação de uso. Quem só quer rodar a ferramenta não precisa dele; quem
quer entender *por que* cada parte é como é vai encontrar ali o caminho completo.

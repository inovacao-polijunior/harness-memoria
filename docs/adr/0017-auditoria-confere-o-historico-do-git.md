---
status: proposed
data: 2026-12-10
---

# ADR-0017 — Conferir imutabilidade de ADR e becos apagados contra o histórico do git

## Regra

- A auditoria compara o corpo de todo ADR que já foi `accepted`/`implemented` com o do
  primeiro commit em que ele teve esse status; só o frontmatter e uma seção final
  `## Emenda` podem mudar.
- Todo beco que existe no merge-base com a `main` (ou no HEAD) tem de existir agora.
- Sem git ou sem histórico, os dois cheques ficam calados: o CI que os quer usa
  `fetch-depth: 0`.
- Link morto em `README.md`, índice de ADR e ADR `proposed` reprova; em ADR aceito e no
  diário, avisa.

## Contexto

A avaliação prática de 2026-12-10 aplicou 12 mutações de documentação num projeto simulado
e rodou a auditoria em cada uma (`logs/mutacoes-auditoria.txt`). Aprovaram: o corpo de um
ADR aceito reescrito (burla 5), um beco apagado do diário (burla 6) e link morto em ADR,
diário ou README. A regra 1 do índice ("corpo de ADR `accepted` ou `implemented` é
imutável") só existia num comentário do código. Os dois primeiros casos não se veem no
retrato do disco: só contra o passado.

## Fatores de decisão

- Zero dependência (inviolável 1): só `git` por `subprocess`, como `diario.fatos_do_git`.
- A auditoria roda em qualquer stack por `uvx` e em clone raso no CI: não saber não pode
  virar falha.
- Medido neste repositório (16 ADRs, 5 arquivos de diário): a auditoria inteira passou de
  ~0,3 s para 0,46 s.

## Decisão

1. `auditar/historico.py`, `auditar_imutabilidade_de_adr`: `git log --follow --name-only`
   do ADR, do mais antigo ao mais novo; o primeiro commit com status imutável é a base. O
   corpo (sem frontmatter, com fim de linha normalizado) tem de ser igual ao da base, ou
   igual mais uma seção final que começa com `## Emenda`.
2. `auditar_becos_apagados`: a base é `HARNESS_AUDITAR_BASE` se definida, senão o merge-base
   do HEAD com `origin/main`, `origin/master`, `main` ou `master`, senão o HEAD. Compara o
   CONJUNTO de itens de becos de todos os arquivos do diário (inclusive `arquivo/`), com o
   mesmo parser do digest (`diario.becos_do_texto`) — a rotação move arquivos e não reprova.
3. `auditar_links_mortos`: links relativos ao próprio arquivo, fora de cerca e de comentário
   HTML. Falha onde dá para corrigir; aviso onde o texto não pode ser editado (corpo de ADR
   aceito, diário append-only).
4. O CI deste repositório e o `harness.yml` do template fazem checkout com `fetch-depth: 0`.

## Alternativas consideradas

### Comparar o ADR aceito só com o HEAD ou com a `main`

**Rejeitada porque** um commit que reescreve o corpo "lava" a mudança: depois dele, HEAD e
working tree concordam. A base tem de ser o momento do aceite.

### Hash do corpo gravado no frontmatter no aceite

**Rejeitada porque** exige que quem aceita rode uma ferramenta para gravar o hash, e o
frontmatter pode ser editado livremente — quem reescreve o corpo reescreve o hash.

### Conferir a verdade do diário ("42 testes passaram")

**Rejeitada porque** não há como, de dentro da auditoria, saber se a frase era verdade na
sessão. O que se pode conferir é que o registro não foi APAGADO; a mentira na entrada nova
continua sendo responsabilidade de quem narra (`/encerrar-sessao`, passo 2).

### Reprovar link morto no diário e em ADR aceito

**Rejeitada porque** os dois textos não podem ser editados (append-only e regra 1): o build
ficaria vermelho sem correção possível, o que ensina a ignorar o auditor (princípio 9).

## Consequências

**Boas:** as três mutações que aprovavam reprovam (`tests/test_auditar_historico.py`); a
regra 1 do índice deixa de ser só texto.

**Ruins, e aceitas:** em clone raso os cheques de histórico não pegam nada — o CI precisa de
`fetch-depth: 0`, e quem já tem CI próprio precisa mudá-lo. Um ADR que teve o corpo editado
depois do aceite ANTES desta regra reprova até ser revertido ou emendado.

## Quando revisitar

Se a auditoria passar de ~2 s num corpus grande (centenas de ADRs com histórico longo):
aí o cheque de imutabilidade passa a olhar só os ADRs tocados desde a base.

## Plano de Implementação

- **Arquivos a tocar:** `src/harness_memoria/auditar/historico.py`,
  `src/harness_memoria/auditar/__init__.py`, `src/harness_memoria/diario.py`
  (`becos_do_texto`), `.github/workflows/ci.yml`, `template/.github/workflows/harness.yml`.
- **Padrões a seguir:** `diario.fatos_do_git` (git por `subprocess`, nunca lança).
- **Testes obrigatórios:** `tests/test_auditar_historico.py`.
- **Não mexer em:** o formato do diário e o do frontmatter de ADR.

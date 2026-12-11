---
status: proposed
data: 2026-12-10
---

# ADR-0017 — Conferir imutabilidade de ADR e becos apagados contra o histórico do git

## Regra

- Só a edição NOVA é conferida: o que mudou desde a **linha de base** — `HARNESS_AUDITAR_BASE`
  no CI de PR; na `main`/`master`, o HEAD; noutra branch, o merge-base com a `main`.
- ADR que mudou desde a linha de base e já era `accepted`/`implemented` nela (ou virou na
  branch) só pode ganhar frontmatter e linhas sob seções `## Emenda`; nenhuma linha do corpo
  sai ou muda.
- Todo beco que existe na linha de base tem de existir agora.
- Sem git ou sem histórico, os dois cheques ficam calados: o CI que os quer usa
  `fetch-depth: 0`.
- Link morto em `README.md`, índice de ADR e ADR `proposed` reprova; em ADR aceito e no
  diário, avisa só se o link é novo desde a linha de base. Link para `arquivo/` (ou um mês
  ainda não rotacionado) não conta.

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
- A auditoria não pode criar falha nova em repositório que hoje passa: rodada nos 16
  repositórios locais com harness (revisão do PR #19), a primeira versão deste ADR deixou 6
  vermelhos por edições de meses atrás (validani 25, rede-inspira 24, plum-cali 2,
  ludi-b2c/casa-ni/slice 1) e levou o validani (106 ADRs) de 0,07 s para 2,25 s.
- Edição antiga já está na `main`: passou pela revisão de quando entrou, e o texto imutável
  não pode ser consertado sem violar a própria regra.

## Decisão

1. Linha de base (`historico._base_dos_becos`): merge-base com `HARNESS_AUDITAR_BASE` se
   definida; senão, na `main`/`master`, o HEAD (quem commita direto na main passa pelo
   pre-commit do ADR-0018, que audita o working tree); senão, o merge-base com
   `origin/main`, `origin/master`, `main` ou `master`; senão, o HEAD.
2. `mudancas_desde_a_base`: um `git diff --name-status -M <base>` e um `git ls-files
   --others` por pasta, uma vez por execução — o custo não cresce com o número de ADRs.
3. `auditar_imutabilidade_de_adr`: para cada ADR que mudou, a referência é a versão da base
   se lá ele já era imutável; senão, o primeiro commit de `base..HEAD` (`git log --follow`)
   em que virou. O diff de linhas (`difflib`) entre os corpos não pode remover nem trocar
   linha com texto, e toda linha nova com texto tem de estar numa seção `## Emenda…` (do
   título até o próximo `## `), em qualquer posição.
4. `auditar_becos_apagados`: contra a mesma linha de base. Compara o
   CONJUNTO de itens de becos de todos os arquivos do diário (inclusive `arquivo/`), com o
   mesmo parser do digest (`diario.becos_do_texto`) — a rotação move arquivos e não reprova.
5. `auditar_links_mortos`: links relativos ao próprio arquivo, fora de cerca e de comentário
   HTML. Falha onde dá para corrigir; aviso onde o texto não pode ser editado (corpo de ADR
   aceito, diário append-only), só para link ausente na versão da linha de base. Link para
   `arquivo/` ou para `arquivo/<mês>.md` cujo mês ainda está fora de `arquivo/` não conta.
6. O CI deste repositório e o `harness.yml` do template fazem checkout com `fetch-depth: 0`.

## Alternativas consideradas

### Comparar com o commit do aceite em todo o histórico (a primeira versão deste ADR)

**Rejeitada porque** reprovou 6 de 16 repositórios reais por edições antigas que ninguém
pode consertar, e custava um `git log` e um `git show` por ADR (2,25 s no validani).

### Comparar o ADR aceito só com o HEAD, também numa branch de PR

**Rejeitada porque** um commit na branch que reescreve o corpo "lava" a mudança: depois
dele, HEAD e working tree concordam. Na branch, a base é o merge-base com a `main`.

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
`fetch-depth: 0`, e quem já tem CI próprio precisa mudá-lo. Quem commita direto na `main` SEM
o pre-commit lava a edição no commit: o cheque só a vê no working tree. Edição antiga, já na
`main`, não é mais acusada.

## Quando revisitar

Se a auditoria passar de ~2 s num corpus grande, ou se aparecer edição de corpo aceito
commitada direto na `main` sem passar pelo pre-commit.

## Medição (2026-12-11)

Auditoria desta versão contra a da `origin/main` (d1b85be, sem estes cheques) nos 16
repositórios locais com `.claude/harness.json`: nenhuma FALHA nova e nenhum aviso novo; o
mais lento (rede-inspira) levou 0,67 s e o validani 0,28 s.

## Plano de Implementação

- **Arquivos a tocar:** `src/harness_memoria/auditar/historico.py`,
  `src/harness_memoria/auditar/__init__.py`, `src/harness_memoria/diario.py`
  (`becos_do_texto`), `.github/workflows/ci.yml`, `template/.github/workflows/harness.yml`.
- **Padrões a seguir:** `diario.fatos_do_git` (git por `subprocess`, nunca lança).
- **Testes obrigatórios:** `tests/test_auditar_historico.py`.
- **Não mexer em:** o formato do diário e o do frontmatter de ADR.

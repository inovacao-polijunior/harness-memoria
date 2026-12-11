---
status: proposed
data: 2026-12-10
---

# ADR-0019 — Fazer os hooks de sessão verem a escrita por shell, o resultado da ferramenta e o narrador de verdade

## Regra

- Escrita é o que CONCLUIU: o piso pareia `tool_use` com `tool_result` e não lista escrita
  negada. Alvo de `>`, `>>` e `tee` dentro do projeto é escrita, no piso e no `guardar`.
- Arquivo não rastreado e não ignorado conta como mudança de estado só se foi criado ou
  modificado DURANTE a sessão; a impressão do worktree continua compatível com a marca da
  versão anterior; entrada de piso sem fato nenhum não é gravada.
- `HARNESS_MEMORIA_NARRANDO` só vale com o nonce de uma marca gravada pelo `session_end`;
  outro valor é ignorado e o `SessionStart` avisa.
- O piso mascara segredo de linha de comando; a reinjeção troca `ADR-NNNN (status)` pelo
  status atual.

## Contexto

A avaliação prática de 2026-12-10 (18 sessões reais `claude -p`) achou cinco fatos errados
ou ausentes no que os hooks de sessão registram e reinjetam:

1. `Authorization: Bearer sk-…` de um `curl` foi parar no diário versionado
   (`diario-com-token.md:57`): o piso copiava a linha de comando crua.
2. `cat > app/interpretar.py` injetava 0 ch onde um `Edit` injetava o ADR do caminho, e não
   contava para a reafirmação; a skill de init e o `/encerrar-sessao` escreveram quase tudo
   por heredoc.
3. O piso listou `.env` em "O que foi feito" com o `Edit` negado, e a sessão que só criou um
   arquivo novo por shell não gravou nada ("sessão sem mudança de estado").
4. `HARNESS_MEMORIA_NARRANDO=1` exportado à mão desligou o piso, a reafirmação, os sensores e
   o aviso de becos, sem aviso.
5. A entrada dizia "ADR-0002 (proposed)" depois do aceite, e a frase era reinjetada em toda
   sessão.

## Fatores de decisão

- O piso tem 1.500 ms de orçamento (ADR-0002); medido hoje em ~240 ms.
- O `guardar` roda em toda chamada de ferramenta e fica abaixo de ~60 ms (ADR-0014).
- O diário é append-only: o erro gravado não se corrige, então o filtro tem de estar antes.

## Decisão

1. `diario.mascarar_segredos` nos comandos, falhas, primeiro pedido e excerto do
   transcript (Bearer/Basic, prefixos `sk-`/`ghp_`/`glpat-`/`xox?-`/`AKIA`,
   `token|key|secret|senha|password=`, `-u user:pass`, URL com `user:pass@`,
   `--password x`). O autoteste do `session_end` monta o piso de um `curl` com Bearer falso.
   Todo quantificador é limitado ou começa na palavra-chave: a primeira versão tinha um
   `[\w-]*` antes dela e era quadrática (4 mil caracteres, 0,24 s; revisão do PR #19);
   100 mil caracteres ficam abaixo de 0,1 s.
2. `guardar._caminhos_escritos`: os alvos de `shell.alvos_de_escrita` (o mesmo parser do
   `SessionEnd`), relativos ao `cwd` do evento, recebem o ADR do caminho; o comando conta uma
   escrita para a reafirmação.
3. `fatos_do_transcript` recolhe os ids dos `tool_result`: escrita com resultado de erro não
   conta; num transcript com resultados, escrita sem resultado também não; transcript sem
   nenhum resultado conta como antes. O `SessionEnd` soma os alvos de shell dentro do
   projeto e os não rastreados (`git ls-files --others --exclude-standard`) com mtime
   depois do início da sessão — o primeiro `timestamp` do transcript; sem ele, o mtime da
   marca (fim da sessão anterior); sem nenhum dos dois, nenhum conta. A impressão do
   worktree continua sendo o hash só do `git diff HEAD`, o mesmo formato da marca da versão
   anterior: a primeira versão pôs os não rastreados no hash, e a primeira sessão só de
   leitura depois do autoUpdate via hash diferente e gravava uma entrada sem fato nenhum,
   irreversível no diário (revisão do PR #19).
4. `_comum.abrir_narrador` grava `narrador-<nonce>` no temp antes do `claude -p` e
   `fechar_narrador` apaga no `finally`; `narrando()` exige o nonce (32 hex) com marca de
   menos de 10 min. `aviso_de_narrando_invalido` entra no bloco do `SessionStart`.
5. `session_start._status_atual_dos_adrs` troca `ADR-NNNN (proposed|accepted|…)` da entrada
   reinjetada pelo status do frontmatter, dizendo o que a entrada dizia.

## Alternativas consideradas

### Não gravar comandos no piso

**Rejeitada porque** "Comandos executados" é o único rastro do que a sessão fez quando as
escritas saem de subagente (ADR-0002); mascarar o valor preserva o fato.

### Detectar escrita por shell pelo delta do `git status` no `guardar`

**Rejeitada porque** custaria um `git status` (~20 ms) em toda chamada de Bash, e o hook roda
ANTES do comando: não há delta ainda.

### Desligar o efeito da variável só no `SessionStart` (aviso sem nonce)

**Rejeitada porque** avisar e continuar desligado deixa o piso e os sensores calados na
sessão inteira; o nonce faz a variável exportada à mão simplesmente não valer.

### Reescrever a entrada velha do diário com o status novo

**Rejeitada porque** o diário é append-only e a auditoria reprova beco apagado (ADR-0017); a
troca é só no texto injetado.

## Consequências

**Boas:** os cinco fatos errados da avaliação deixam de ser gravados ou reinjetados
(`tests/test_mascarar_segredos.py`, `tests/test_escrita_por_shell.py`,
`tests/test_piso_fatos_corretos.py`, `tests/test_narrando_com_nonce.py`,
`tests/test_atritos_menores.py`).

**Ruins, e aceitas:** a máscara é por grafia conhecida — um segredo em argumento posicional
sem nome passa; o piso ganhou um `git ls-files --others` (~10 ms); escrita por shell que não
usa `>` nem `tee` (`sed -i`, `cp`) continua sem ADR por caminho.

## Quando revisitar

Se o Claude Code passar a expor no evento do `PreToolUse` os arquivos que um comando de shell
vai tocar, ou se o formato do transcript deixar de trazer `tool_use_id` nos resultados.

## Plano de Implementação

- **Arquivos a tocar:** `src/harness_memoria/diario.py`, `src/harness_memoria/hooks/guardar.py`,
  `src/harness_memoria/hooks/session_end.py`, `src/harness_memoria/hooks/session_start.py`,
  `src/harness_memoria/hooks/_comum.py`.
- **Padrões a seguir:** `_achar_tool_uses` (varredura agnóstica ao aninhamento); nunca lançar.
- **Testes obrigatórios:** os cinco arquivos citados em Consequências.
- **Não mexer em:** o formato da entrada de piso (as seções continuam as mesmas).

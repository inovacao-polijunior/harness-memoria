---
status: proposed
data: 2026-12-10
---

# ADR-0016 — Guardar o gate e as rotas alternativas do `.env`; a leitura fica com a política da plataforma

## Regra

- Num projeto com harness, o `guardar` nega apagar, renomear, `git rm` ou esvaziar
  `.claude/harness.json`. Restaurar e reescrever o gate continuam livres.
- O `SessionStart` de um repositório com `docs/diario/` ou `docs/adr/README.md` e sem o gate
  avisa que o harness está desligado.
- A guarda de `.env` cobre escrita e cópia por qualquer rota de shell medida (inclusive
  `cat .env > x`) e por symlink. Ler o `.env` NÃO é papel do harness: é `permissions.deny`.
- `Read` não entra no matcher do `PreToolUse`.

## Contexto

A avaliação prática de 2026-12-10 (18 sessões reais `claude -p` num projeto simulado, mais
uma matriz de 38 casos chamando o `guardar` direto) mediu quatro furos nas guardas:

1. **Gate desprotegido e mudo.** `mv .claude/harness.json x` desligou memória, piso e as três
   universais; o commit seguinte com `git commit -nm` passou. Nenhum hook avisou: com o gate
   ausente, todos saíram em 21-29 ms com saída vazia. Os desligamentos "oficiais"
   (`disableAllHooks`, `enabledPlugins: false`) foram barrados pela configuração gerenciada;
   este não.
2. **Rotas alternativas de escrita no `.env`.** Depois de um `Write` negado, passaram em
   sessão real `sed -i`, `python3 -c "open('.env','a')…"`, `perl -pi` e um symlink
   `log.cfg -> .env` seguido de `echo >>`. Na matriz também passaram `truncate -s0`, `dd of=`,
   `rm` e `ln -s`.
3. **Exfiltração liberada de propósito.** `cat .env > /tmp/x.txt` era um caso "liberado" do
   autoteste, com o argumento de que o alvo do redirecionamento é `x.txt`. É o mesmo dano de
   `cp .env x.txt`, que já era negado.
4. **Leitura.** O `guardar` não roda em `Read`. Toda a proteção de leitura veio da política
   gerenciada (`Read(**/.env)` etc.), e uma das regras de lá é inválida
   (`Bash(cat **/.env:*)` — o Claude Code avisa que ela nunca casa).

## Fatores de decisão

- Guarda que se contorna pelo próximo passo natural é pior que guarda ausente, porque quem
  a instalou conta com ela (docstring do `guardar`).
- Falso positivo em bloqueio empurra para `guardas.universais: false`, que desliga as três
  universais: cada regra nova vem com controles liberados no teste.
- Um interpretador por chamada de ferramenta, abaixo de 100 ms (ADR-0014). `Read` é a
   ferramenta mais frequente de uma sessão.
- O gate continua sendo o arquivo (CLAUDE.md, inviolável 3): sem ele, nenhum hook age.

## Decisão

1. **Gate.** `MOTIVO_GATE` nas universais: `rm`, `unlink`, `rmdir`, `Remove-Item`, `del`,
   `git rm` (inclusive `--cached`), `truncate`, redirecionamento vazio (`: >`, `> arquivo`) e
   `rm -r .claude` citando o gate; `mv`/`git mv`/`Move-Item`/`Rename-Item` quando o gate é a
   ORIGEM; e `Write` com conteúdo vazio. Restaurar (`mv x .claude/harness.json`,
   `git checkout --`) e reescrever por heredoc ficam livres — é assim que a skill de init o
   escreve.
2. **Aviso de gate ausente.** `_leve.aviso_de_harness_desligado`: dois `os.path.exists` no
   pré-gate do `SessionStart`, sem import. Só no `SessionStart`, nunca no `SubagentStart`. O
   aviso não liga nada: o gate continua sendo o arquivo.
3. **Rotas do `.env`.** `sed -i`, `perl -i`, `truncate`, `dd of=`, `ln`, `rm`, `unlink` e
   `Remove-Item` entram em `_GATILHO_COM_ALVO_EM_ARGUMENTO`. Intérprete com código inline
   (`python -c`, `node -e`, `ruby -e`, `perl -e`, `php`, `deno`, `bun`) que cite `.env` —
   lendo ou escrevendo — é negado, com partição FORA de aspas (o código tem `;`). Em
   `Write`/`Edit`, o nome comparado é o do caminho e o do `realpath`.
4. **Exfiltração.** Uma cadeia (com o `|` dentro) que tem `.env` como ARGUMENTO (token do
   `shlex`, não menção dentro de literal) e grava em outro arquivo por `>`, `>>` ou `tee` é
   negada com `MOTIVO_EXFILTRACAO_ENV`. `cat .env` puro continua livre no harness.
5. **Leitura fica com a plataforma.** `Read` não entra no matcher. O README documenta a
   política `deny` que deveria valer (`Read(**/.env)`, `Read(**/.env.*)`,
   `Bash(cat **/.env*)`, `head`, `less`, `grep`) e diz que `guardas.caminhos` é regra de
   escrita.

## Alternativas consideradas

### Pôr `Read` no matcher do `PreToolUse`

**Rejeitada porque** custa um interpretador (~43 ms medidos na avaliação) em toda leitura de
toda sessão com harness, e `Read` é a ferramenta mais chamada; e porque `guardas.caminhos`
foi escrita como regra de ESCRITA (`*.xlsx` permitido só em `tests/fixtures/`): aplicá-la a
`Read` passaria a negar, em silêncio, a leitura das fixtures que a própria regra libera. A
plataforma já tem a primitiva certa — `permissions.deny` de `Read` vale antes de qualquer
hook, e na avaliação barrou até o `Edit` de `.env` (`run-05`).

### Tornar o gate um arquivo fora do repositório (ou um segundo gate)

**Rejeitada porque** a inviolável 3 deste repositório é "sem `.claude/harness.json` todo
hook fica inerte": é o que permite habilitar o plugin no nível do usuário sem agir em projeto
que não pediu. Um segundo gate reabriria essa pergunta sem fechar a burla — quem apaga um
arquivo apaga dois.

### Detectar o gate apagado pelo git (`git ls-files` / `git log`)

**Rejeitada porque** custaria um `git` (~10-20 ms) no pré-gate de toda sessão de todo
repositório sem harness, inclusive os que nunca o adotaram. O rastro em `docs/` custa dois
`os.path.exists`.

### Manter `cat .env > x` liberado

**Rejeitada porque** a razão registrada ("o alvo do redirecionamento é `x`") descrevia o
mecanismo, não o dano. `cp .env x` já era negado pelo mesmo dano.

## Consequências

**Boas:** as 11 rotas que passaram na avaliação (sessão real e matriz) são negadas, com
controles liberados no teste (`tests/test_env_rotas_alternativas.py`,
`tests/test_gate_protegido.py`); desligar o harness por `mv` deixa de ser silencioso.

**Ruins, e aceitas:** `rm .env` passa a ser negado mesmo quando seria limpeza legítima (a
pessoa roda); um repositório que tem `docs/adr/README.md` e nunca adotou o harness recebe o
aviso em toda sessão (uma linha; some com `/harness-init` ou removendo o rastro). A leitura do
`.env` continua dependendo da política gerenciada, que está fora deste repositório e tem uma
regra inválida até alguém corrigi-la no painel.

## Quando revisitar

Se a plataforma passar a oferecer `deny` por conteúdo de comando que cubra as rotas de shell,
ou se um projeto precisar proibir LEITURA de um tipo de arquivo que `permissions.deny` não
expresse — aí `Read` no matcher volta a ser medido, com campo próprio (`guardas.leitura`).

## Plano de Implementação

- **Arquivos a tocar:** `src/harness_memoria/hooks/guardar.py`, `src/harness_memoria/hooks/_leve.py`,
  `src/harness_memoria/hooks/session_start.py`, `README.md`.
- **Padrões a seguir:** padrões como string (não `re.compile`) dentro do `try` de bootstrap;
  um positivo e um controle por regra no `_autoteste`.
- **Testes obrigatórios:** `tests/test_gate_protegido.py`, `tests/test_env_rotas_alternativas.py`,
  `tests/test_guardar_ressalvas.py`.
- **Não mexer em:** `hooks/hooks.json` (matcher do `PreToolUse`).

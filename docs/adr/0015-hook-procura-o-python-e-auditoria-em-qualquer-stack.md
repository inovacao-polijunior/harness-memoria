---
status: proposed
data: 2026-12-10
emendado-por: [ADR-0018]
---

# ADR-0015 — Procurar o Python no próprio hook (`py`, `python3`, `python`) e auditar qualquer stack com `uvx`

## Regra

- Registre todo hook na forma shell com o laço `for p in py python3 python; do command -v "$p"
  … && exec "$p" "${CLAUDE_PLUGIN_ROOT}/…"; done`, com `"shell": "bash"`. Não volte para
  `"command": "python"` com `args`.
- Sem Python, só o `SessionStart` fala, e só em projeto com `.claude/harness.json`. Os outros
  hooks saem 0 e calados.
- `src/` roda em Python 3.9: nada de sintaxe ou argumento só do 3.10+ (`zip(strict=)`, `match`,
  `X | Y` fora de anotação). O CI testa o piso exato.
- A receita de auditoria nas skills e no README é `uvx --from "git+https://github.com/inovacao-polijunior/harness-memoria" harness-auditar`.

## Contexto

Em 2026-12-10 o plugin passou a ser instalado, obrigatório, em todo membro do grupo "Núcleo
de Inovação (NI)" do Claude Enterprise da Poli Júnior: 12 pessoas, em Mac e Windows pessoais,
que o NI não gerencia. Até então cada hook chamava o nome `python` na forma exec. Medido
nesta data, com `PATH=/usr/bin:/bin` (um Mac sem Python instalado à parte): o `guardar` saiu
com `sh: python: command not found`, código 127, e a escrita em `.env` passou sem bloqueio,
sem aviso nenhum. O FUNDAMENTOS já registrava esse pré-requisito como "silencioso".

Também medido: a suíte inteira falhava no `/usr/bin/python3` do macOS (3.9.6), por três
`zip(strict=True)` (57 erros de `TypeError`). E as skills de instalação e auditoria mandavam
`uv add --dev` e `uv run`, que só funcionam em projeto Python; o NI tem repositórios em
TypeScript, Python e só documentação, e o harness-memoria é obrigatório em todo repositório
de produto ou implantação.

## Fatores de decisão

- Zero dependência nova em runtime (FUNDAMENTOS §2; ADR-0014).
- Um interpretador Python por chamada de ferramenta (ADR-0014), com o hook abaixo de 100 ms.
- O Mac de um analista novo tem de rodar o harness sem instalar nada.
- Funcionar no Windows, onde `python3` costuma ser o atalho da Microsoft Store.

## Decisão

Cada registro do `hooks.json` usa a forma shell (`"shell": "bash"`: `sh` no macOS e no Linux,
Git Bash no Windows) e procura o interpretador em `py`, `python3` e `python`, com `exec` no
primeiro que existir. `py` vem primeiro porque, no Windows, o lançador só existe quando há um
Python instalado de verdade, enquanto `python3` costuma ser o atalho da Microsoft Store, que
existe no PATH e não roda o script. Sem nenhum dos três, o `SessionStart` imprime, em projeto
com harness, que a memória e as guardas estão desligadas até um Python 3.9+ ser instalado.

Custo medido no `guardar`, mediana de 30 execuções: 27,0 ms no exec direto, 28,9 ms na forma
shell; um `sh -c 'exit 0'` sozinho custa 2,3 ms. Continua um interpretador Python por chamada.

`requires-python` desce para `>=3.9`, com `config._par_com_mascara` no lugar dos três
`zip(strict=True)`. A suíte (582 testes) passa no 3.9.6 do macOS e no 3.13.

A auditoria passa a ser recomendada por `uvx --from "git+https://…" harness-auditar`, que não
põe nada no projeto. `uv add --dev` + `uv run harness-auditar` fica como opção para projeto
Python que queira fixar a versão. Sem `uv`, a skill aponta o módulo dentro do plugin
(`PYTHONPATH="${CLAUDE_PLUGIN_ROOT}/src"`).

## Alternativas consideradas

### Manter `python` e exigir que cada analista crie o nome

**Rejeitada porque** é exatamente o pré-requisito silencioso que falhou: o plugin agora é
obrigatório em máquinas que o NI não gerencia, e a falha não avisa ninguém.

### Um script lançador `.sh` no plugin, chamado na forma exec (`"command": "sh"`)

**Rejeitada porque** no Windows `sh` não está no PATH do processo do Claude Code (só dentro do
Git Bash), e a forma exec resolve o comando pelo PATH. A forma shell já roda no Git Bash e
dispensa o arquivo.

### `python3` primeiro, depois `python`

**Rejeitada porque** no Windows o `python3` do atalho da Microsoft Store existe no PATH e não
roda o script: o hook falharia em toda máquina Windows com Python de python.org.

### `"onFailure": "block"` na guarda, para falhar fechado sem Python

**Rejeitada porque** sem Python toda escrita do analista seria bloqueada, em qualquer
repositório com harness, até ele instalar o Python. O aviso no `SessionStart` torna a ausência
visível sem parar o trabalho; o bloqueio de leitura de segredos também está na configuração
gerenciada do grupo, que não depende de Python.

## Consequências

**Boas:** o harness roda no Mac sem nada instalado, e no Windows com o Python de python.org;
a ausência de Python deixa de ser silenciosa; a auditoria serve a repositório de qualquer
stack.

**Ruins, e aceitas:** cerca de 2 ms de shell por hook; o código fica preso à sintaxe do 3.9;
uma máquina Windows sem Git Bash roda a forma shell em PowerShell, onde o laço não é válido e
o hook falha (o Claude Code no Windows usa o Git Bash quando ele existe).

## Quando revisitar

Se o Claude Code passar a oferecer um interpretador Python embutido para hooks de plugin, ou
se aparecer analista com Windows sem Git Bash.

## Plano de Implementação

- **Arquivos a tocar:** `hooks/hooks.json`; `src/harness_memoria/config.py`
  (`_par_com_mascara`), `diario.py`, `auditar/__init__.py`; `pyproject.toml`
  (`requires-python`, `target-version`); `.github/workflows/ci.yml` (matriz do `autotestes`,
  leitura dos alvos no job de manifestos); `README.md`, `FUNDAMENTOS.md`, skills `harness-init`,
  `auditar-docs`, `novo-adr`, `encerrar-sessao`, `template/docs/diario/README.md`.
- **Padrões a seguir:** o `hooks/README.md` explica a forma shell (o `hooks.json` não aceita `$comment`).
- **Testes obrigatórios:** `tests/test_lancador.py` (só `python3` no PATH: a guarda nega `.env`;
  sem Python: aviso no `SessionStart` só em projeto com harness, os outros hooks calados);
  `tests/test_eventos_novos.py` lendo o script do `command`; suíte inteira no 3.9 e no 3.12.
- **Não mexer em:** a lógica dos hooks; o número de interpretadores por chamada (ADR-0014).

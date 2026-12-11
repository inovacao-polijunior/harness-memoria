---
status: proposed
data: 2026-12-10
emenda: [ADR-0015]
---

# ADR-0018 — Instalar pelo `/harness-init` uma rede de commit com o auditor fixado num commit

## Regra

- O `/harness-init` instala `.githooks/harness-auditar` (o `uvx` da auditoria com `@<sha>`),
  `.github/workflows/harness.yml` e, se a pessoa aceitar, o `.githooks/pre-commit` via
  `core.hooksPath`.
- Nenhuma receita de auditoria em skill, template ou README sem `@<ref>`: as skills chamam
  `sh .githooks/harness-auditar`. Isto emenda a regra 4 do ADR-0015.
- O pre-commit bloqueia arquivo de segredo no índice: vale sem o plugin carregado.

## Contexto

A avaliação prática de 2026-12-10 registrou que "commitar sem auditar é trivial": nenhum
projeto simulado tinha CI ou git hook, todos os commits do teste passaram sem auditoria, e a
guarda de `--no-verify` protegia um hook que não existia. As correções da auditoria
(ADR-0017: ADR aceito reescrito, beco apagado) só valem se a auditoria rodar. A mesma
avaliação apontou que a receita `uvx --from "git+…/harness-memoria"` pega o HEAD do GitHub a
cada execução — o CI de um projeto mudava de régua sem commit dele. E a sessão 09 mostrou o
plugin obrigatório deixando de carregar quando a configuração gerenciada chega tarde: aí
nenhum hook roda, e só o que está fora do Claude Code protege o commit.

## Fatores de decisão

- Rodar em qualquer stack do NI (TypeScript, Python, Go, só documentação) sem dependência no
  projeto (ADR-0015).
- Um lugar só para a versão do auditor por projeto: dois lugares divergem na primeira troca.
- Não mudar o fluxo de commit de um projeto sem a pessoa pedir.

## Decisão

1. `template/.githooks/harness-auditar`: `uvx --from "git+…/harness-memoria@${REF}"
   harness-auditar "$@"`, com `REF="__HARNESS_REF__"`. O
   `skills/harness-init/fixar-auditor.sh` troca o marcador só por um SHA **confirmado por
   `git ls-remote`**: o dos hooks instalados (`git -C ${CLAUDE_PLUGIN_ROOT} rev-parse HEAD`)
   se o remoto o tem como ponta de ref; senão a ponta da `main`, avisando que o auditor
   diverge dos hooks; sem remoto, não fixa nada e sai com erro (revisão do PR #19: o SHA de
   uma cópia local que o GitHub não tem fazia o `uvx` falhar em todo commit). Com o marcador
   ainda no arquivo, ou qualquer REF que não seja hexadecimal, o script sai com 3 sem chamar
   o `uvx`. Atualizar o auditor é trocar uma linha.
2. `template/.github/workflows/harness.yml`: `actions/checkout` com `fetch-depth: 0`,
   `astral-sh/setup-uv` e `sh .githooks/harness-auditar`, com `HARNESS_AUDITAR_BASE` apontando
   a branch de base do PR.
3. `template/.githooks/pre-commit`, opcional: nega arquivo de segredo no índice (`.env`,
   `.env.*` exceto `.example`/`.sample`/`.template`/`.dist`) — sem depender de rede — e roda
   a auditoria fixada. **Falha aberta:** só bloqueia quando a auditoria roda e imprime
   "Auditoria reprovada"; sem `uvx`, sem rede, com ref inexistente ou auditor quebrado, avisa
   ("auditoria NÃO rodou") e deixa passar — o CI é a rede. Um pre-commit que trava todo commit
   por problema de rede é desligado no primeiro dia.
4. As skills (`auditar-docs`, `novo-adr`, `encerrar-sessao`, `harness-init`) e o README do
   diário chamam `sh .githooks/harness-auditar`; o projeto antigo, sem o arquivo, usa o
   auditor do próprio plugin (`PYTHONPATH=${CLAUDE_PLUGIN_ROOT}/src`), que é a versão dos
   hooks. `tests/test_rede_de_commit.py` reprova receita sem `@<ref>`.

## Alternativas consideradas

### Só documentar o passo de CI (o que a Fase 5 fazia)

**Rejeitada porque** a avaliação mediu o resultado: nenhum projeto instalado tinha o passo.
Instrução que depende de a pessoa copiar um YAML não é rede.

### Fixar por tag de release

**Rejeitada porque** o harness se versiona por SHA (sem `version` no `plugin.json`, o CI de
manifestos reprova). Uma tag por correção seria o bump que essa decisão evitou.

### Ligar o pre-commit sempre

**Rejeitada porque** projetos do NI usam husky ou lefthook; trocar `core.hooksPath` sem
perguntar desligaria os hooks que eles já têm.

## Consequências

**Boas:** a auditoria passa a rodar no PR de todo projeto instalado pelo init; a versão do
auditor só muda com commit do projeto; o pre-commit nega segredo no índice mesmo sem o plugin.

**Ruins, e aceitas:** projetos instalados antes desta decisão continuam sem rede até rodarem
`/harness-init` de novo; o auditor fixado envelhece — quem quer um cheque novo troca o SHA.
A corrida da plataforma que impede o plugin de carregar (sessão 09) não é resolvida aqui:
o pre-commit e o CI só a mitigam.

## Quando revisitar

Se o NI adotar um gerenciador de hooks padrão para todos os repositórios, o pre-commit vira
uma entrada dele; se o harness passar a publicar releases, o `REF` vira a tag.

## Plano de Implementação

- **Arquivos a tocar:** `template/.githooks/{harness-auditar,pre-commit}`,
  `template/.github/workflows/harness.yml`, `skills/*/SKILL.md`, `README.md`,
  `template/docs/diario/README.md`.
- **Padrões a seguir:** os passos do job `testes` de `.github/workflows/ci.yml`.
- **Testes obrigatórios:** `tests/test_rede_de_commit.py`.
- **Não mexer em:** o CI deste repositório, que audita com o código do checkout.

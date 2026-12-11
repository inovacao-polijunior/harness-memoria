---
status: implemented
data: AAAA-MM-DD
---

# ADR-0001 — Adotar o harness de memória (ADR + diário reinjetados, guardas e auditoria)

## Regra

- `.claude/harness.json` é o gate: sem ele o harness inteiro desliga. Não o apague nem o
  renomeie; desligar o harness é um ADR que substitui este.
- Decisão de arquitetura vira ADR em `docs/adr/` (`/novo-adr`); sessão que mudou estado
  vira entrada no diário (`/encerrar-sessao`).
- A auditoria (`sh .githooks/harness-auditar`) roda antes de abrir PR e no CI.

## Contexto

O projeto passou a usar o plugin harness-memoria a pedido de quem o mantém, que rodou
`/harness-init`. Sem memória versionada, cada sessão do Claude Code começa sem saber o que
já foi decidido e o que já foi tentado e descartado.

## Fatores de decisão

- O que já foi decidido e o que já falhou precisam chegar ao contexto da próxima sessão sem
  depender de alguém lembrar de colar.
- Proibições absolutas (segredo, pular hook de commit) precisam valer fora do raciocínio do
  modelo.

## Decisão

Adotar o harness-memoria: `.claude/harness.json` (política), `docs/adr/` (decisões),
`docs/diario/` (diário de engenharia com tentativas descartadas), a seção de invioláveis do
`CLAUDE.md` com o mapa "Qual ADR ler", e a rede de commit (`.githooks/harness-auditar`,
`.github/workflows/harness.yml` e o `pre-commit` opcional).

## Alternativas consideradas

### Não adotar e manter a memória só no `CLAUDE.md`

**Rejeitada porque** o `CLAUDE.md` tem teto de linhas e não guarda o porquê nem as
tentativas descartadas; o que não está nele se perde entre sessões.

## Consequências

**Boas:** decisões e becos reinjetados em toda sessão; guardas de segredo e de `--no-verify`;
documentação auditada no CI.

**Ruins, e aceitas:** cada sessão paga o bloco injetado (até ~10.000 caracteres) e cada
chamada de ferramenta paga um hook de ~40-60 ms; a documentação passa a ser cobrada pela
auditoria.

## Quando revisitar

Se o projeto deixar de ser mantido com o Claude Code, ou se a auditoria passar a reprovar
mais por forma do que por conteúdo.

## Plano de Implementação

- **Arquivos a tocar:** `.claude/harness.json`, `CLAUDE.md`, `docs/adr/`, `docs/diario/`,
  `.githooks/`, `.github/workflows/harness.yml`.
- **Padrões a seguir:** os modelos em `template/` do harness-memoria.
- **Testes obrigatórios:** a auditoria e os autotestes dos hooks (Fase 6 do `/harness-init`).
- **Não mexer em:** ADRs e diário que o projeto já tinha, sem plano de migração aprovado.

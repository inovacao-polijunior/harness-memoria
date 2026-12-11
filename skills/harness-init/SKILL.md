---
name: harness-init
description: Instalar o harness de memória neste projeto — cria a configuração, a pasta de ADR e o diário, e adapta o CLAUDE.md existente. Use ao adotar o harness num projeto novo ou ao migrar um projeto que já tem ADRs ou diário em outro formato.
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, AskUserQuestion
---

# Instalar o harness neste projeto

O harness tem três camadas: **mecanismo** (o plugin, já instalado se você está lendo isto),
**política** (`.claude/harness.json` + a seção de invioláveis do `CLAUDE.md`) e **conteúdo**
(`docs/adr/`, `docs/diario/`). Esta skill cria a política e o esqueleto do conteúdo.

**Nunca sobrescreva conteúdo existente em silêncio.** Um projeto com 22 ADRs e um diário de
253 linhas é o caso normal, não a exceção — e o histórico dele vale mais que a convenção do
harness.

## Fase 0 — Levantar o que já existe

Antes de escrever qualquer arquivo, meça:

```bash
ls docs/ 2>/dev/null
ls docs/adr/ docs/diario* 2>/dev/null
wc -l CLAUDE.md 2>/dev/null
```

Responda para si mesmo, com números:

1. **Existe `CLAUDE.md`?** Quantas linhas? Ele tem uma seção de regras/guardrails?
2. **Existem ADRs?** Quantos, em que pasta, e em que formato o cabeçalho está — frontmatter
   YAML ou prosa? Existe índice?
3. **Existe diário?** Arquivo único ou por mês? A entrada mais nova está no **topo** ou no
   **fim**?
4. **Que stack é?** (`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`…) — decide os
   formatadores.
5. **Existe CI?** (`.github/workflows/`) — decide se a auditoria tem onde reprovar.

Se qualquer resposta indicar conteúdo existente em formato diferente, **pare e apresente um
plano de migração** antes de escrever. Migração de histórico é decisão do usuário, não sua.

## Fase 1 — A seção de invioláveis

Esta é a parte que não se automatiza sem ler. A reafirmação intra-sessão **extrai** as regras
do `CLAUDE.md`; o contrato é:

> A primeira frase de cada item da seção de invioláveis é a regra.

- **Já existe uma seção assim?** (`## Regras invioláveis`, `## Guardrails`, `## Regras`…)
  Configure `reafirmacao.secao` com o título dela — o casamento é por prefixo, então
  `## Regras invioláveis` acha `## Regras invioláveis (guardrails)`.
- **A seção tem sub-blocos?** Só se ela divide em proibição / recomendação com um marcador
  LITERAL numa linha própria (`**NUNCA**` / `**SEMPRE**`), aponte `reafirmacao.sub_bloco`
  para o de proibição absoluta. Confira com `grep -n '^\*\*NUNCA\*\*' CLAUDE.md` antes:
  no estilo numerado (`1. **Nunca…**`) não há sub-bloco, e configurar um que não existe deixa
  a reafirmação MUDA — a auditoria reprova dizendo isso. Só proibição cuja violação é
  **silenciosa** merece reafirmação; o resto tem guarda mecânica ou não é urgente.
- **Alguma primeira frase não cabe em uma linha?** Rode a auditoria: ela diz quais e quantos
  chars. Corrija **encurtando a primeira frase** — normalmente é trocar um `;` por `.` e
  capitalizar. O resto do raciocínio continua no item.
- **Não existe seção nenhuma?** Não invente regra. Pergunte ao usuário quais são as
  proibições absolutas do projeto, uma por vez, e escreva com ele. Se ele não tiver
  nenhuma, configure `reafirmacao.habilitado: false` — melhor desligado que genérico.

## Fase 2 — Escrever a config

Crie `.claude/harness.json`. Comece **mínimo**: todo campo tem default, e config que repete
o default é config que mente sobre ter sido pensada. Escreva só o que difere.

O exemplar canônico é `${CLAUDE_PLUGIN_ROOT}/template/harness.json` — copie e ajuste
`projeto`, em vez de reescrever um JSON à mão aqui: dois exemplares de config mínima divergem
na primeira mudança de default sem nada acusar. Acrescente `reafirmacao.sub_bloco` só se a
Fase 1 achou o marcador.

`formatadores` não vem no exemplar: configure o da stack que a Fase 0 achou **só se o binário
existir** nesta máquina — confira com `command -v ruff` (ou `gofmt`, `npx`, `dart`,
`rustfmt`) antes de escrever. Formatador configurado e ausente não quebra nada (o hook pula),
mas a config passa a mentir sobre o que formata. O comando é argv, sem shell:

| Stack          | `extensoes`                  | `comando`                                  |
| -------------- | ---------------------------- | ------------------------------------------ |
| Python         | `[".py"]`                    | `["ruff", "format", "{arquivo}"]`          |
| JS/TS          | `[".ts", ".tsx", ".js", ".jsx"]` | `["npx", "prettier", "--write", "{arquivo}"]` |
| Go             | `[".go"]`                    | `["gofmt", "-w", "{arquivo}"]`             |
| Dart/Flutter   | `[".dart"]`                  | `["dart", "format", "{arquivo}"]`          |
| Rust           | `[".rs"]`                    | `["rustfmt", "{arquivo}"]`                 |
| Só documentação | —                           | apague o campo                             |

Campos que costumam precisar de valor explícito na migração de projeto existente:

| Campo                          | Quando                                                         |
| ------------------------------ | -------------------------------------------------------------- |
| `adr.secao_plano: null`        | os ADRs existentes não têm `## Plano de Implementação`          |
| `adr.primeiro_com_regra`       | o número a partir do qual `## Regra` passa a valer (não retrofita) |
| `adr.primeiro_com_template`    | o número do primeiro ADR NOVO obrigado aos campos e seções de `template.md`; os anteriores não são retrofitados (mesmo raciocínio de `primeiro_com_regra`) |
| `adr.conformidade_com_template: false` | corpus sem convenção fixa nenhuma — nem `primeiro_com_template` resolve, porque nem o formato-alvo está definido ainda |
| `diario.injetar_ultima_entrada: false` | outro mecanismo do projeto já injeta a narrativa da sessão anterior |
| `guardas.caminhos`             | há tipo de arquivo que nunca deve ser versionado neste projeto  |
| `auditoria.checks_do_projeto`  | há fronteira estrutural própria a verificar                    |

**As duas linhas de ADR só passam a valer depois da Fase 3.** O cheque de conformidade com
template retorna cedo enquanto `docs/adr/template.md` não existe — é a cópia dele, na Fase 3,
que liga a exigência. Uma migração com 23 ADRs legados que só aplique `secao_plano: null`
continua com 23 falhas de conformidade irredutíveis (a única saída — corrigir o corpo de um
ADR aceito — é proibida pela regra 1 do próprio template); apontando
`adr.primeiro_com_template` para o número do primeiro ADR NOVO, a auditoria aprova sem
reescrever história.

**A presença deste arquivo é o gate**: sem ele todo hook do harness é inerte. Criá-lo é o
ato de adotar.

**A narrativa do `SessionEnd` é opt-in, não um campo desta config.** Por default o hook só
grava o piso determinístico (fatos, sem LLM, ~421 ms). Para habilitar a narrativa por
`claude -p`, o consumidor põe `CLAUDE_CODE_SESSIONEND_HOOKS_TIMEOUT_MS` (acima de ~21.000)
no `.claude/settings.json` DELE — não escreva essa variável por default ao instalar: ela
custa 15–30 s a mais na saída de TODA sessão, e pagar isso é decisão do projeto, não desta
skill.

## Fase 3 — O esqueleto do conteúdo

Copie de `${CLAUDE_PLUGIN_ROOT}/template/` o que faltar, **sem sobrescrever**:

- `docs/adr/README.md` — índice em tabela `| ADR | Título | Status |`
- `docs/adr/template.md`
- `docs/diario/README.md` — as regras do diário
- `docs/diario/AAAA-MM.md` — renomeie para o mês corrente (`AAAA-MM.md` do template já é a
  saída exata de `diario._cabecalho_mes()`; não escreva o cabeçalho à mão)
- `docs/go-live.md` — o checklist de go-live (copie em projeto que vai a cliente; em
  ferramenta interna, pule e diga que pulou)

Se o projeto já tem ADRs sem índice, **gere o índice a partir dos arquivos** — não peça ao
usuário para escrever 22 linhas de tabela à mão.

## Fase 4 — O mapa caminho→ADR

Adicione ao `CLAUDE.md` a seção `### Qual ADR ler — por caminho que você vai tocar`, com uma
tabela `| Caminho | ADRs |`. Ela existe porque o corpus de ADR maduro custa dezenas de
milhares de tokens: "leia o índice antes de mexer no schema" é instrução que ninguém executa
inteira. Retrieval por caminho troca o corpus por 5 a 7.

Preencha lendo os ADRs, não adivinhando. Cada caminho tem de existir e cada ADR citado tem de
estar vivo — a auditoria verifica os dois.

**Uma linha, no máximo 10 ADRs.** O mapa não é só leitura: desde o ADR-0009 o agente recebe os
ADRs da linha ao editar um arquivo dela. Uma linha que cobre `src/` inteiro com dezenas de ADRs
entrega regras sem relação com o arquivo editado, aos pedaços, ao longo de várias edições — no
ValidaNI, `apps/web/src/` com 58 ADRs custaria ~54 mil caracteres numa sessão. Prefira a pasta
ou o arquivo que o ADR de fato cita, e deixe numa linha de pasta larga só a regra que vale para
todo arquivo dela. Com o corpus migrado, rode a auditoria com `--propor-mapa`: ela imprime um
rascunho a partir dos caminhos que cada ADR cita e separa o que precisa de julgamento.

**Mapa grande vai para arquivo próprio (ADR-0010).** O `CLAUDE.md` tem teto de 150 linhas
porque é carregado em toda sessão, e um mapa fino passa disso fácil. Ponha a tabela em
`docs/adr/mapa-por-caminho.md` e deixe no `CLAUDE.md` a seção com uma linha apontando para ele
(link markdown ou caminho entre crases). Hook, auditoria e `--propor-mapa` seguem o ponteiro.
Num projeto cujo CI usa o pacote do harness, atualize o pacote junto: o anterior ao ADR-0010
vê a seção sem tabela e reprova.

## Fase 5 — Instalar a rede de commit

Sem ela a auditoria é opcional na prática: nada impede um commit que apaga um beco, reescreve
um ADR aceito ou remove o `.claude/harness.json` (ADR-0018 do harness). São três arquivos do
`${CLAUDE_PLUGIN_ROOT}/template/`, copiados **sem sobrescrever** o que já existir:

- `.githooks/harness-auditar` — a auditoria por `uvx`, **fixada num commit** do harness. É o
  único lugar do projeto onde a versão do auditor mora; o workflow, o pre-commit e as skills
  chamam este arquivo.
- `.github/workflows/harness.yml` — o job de CI (`setup-uv` + `sh .githooks/harness-auditar`,
  com `fetch-depth: 0`, que os cheques de histórico precisam). Roda em projeto de qualquer
  stack; se o projeto já tem um workflow, pode virar um passo dele, **primeiro** no job.
- `.githooks/pre-commit` — opcional: bloqueia arquivo de segredo no índice e roda a auditoria
  antes do commit, mesmo quando o plugin não carregou na sessão. Só a auditoria que roda e
  reprova bloqueia; sem `uvx`, sem rede ou com o REF inválido, ele avisa e deixa passar.

```bash
mkdir -p .githooks .github/workflows
for f in .githooks/harness-auditar .githooks/pre-commit .github/workflows/harness.yml; do
  [ -e "$f" ] || cp "${CLAUDE_PLUGIN_ROOT}/template/$f" "$f"
done
sh "${CLAUDE_PLUGIN_ROOT}/skills/harness-init/fixar-auditor.sh" .githooks/harness-auditar
chmod +x .githooks/harness-auditar .githooks/pre-commit
```

O `fixar-auditor.sh` troca o `__HARNESS_REF__` só por um commit **confirmado no GitHub com
`git ls-remote`**: o dos hooks instalados, se o remoto o tem; senão a ponta da `main`, avisando
que o auditor diverge dos hooks até o plugin ser atualizado. Sem rede ele sai com erro e não
fixa nada: diga isso ao usuário e rode o script de novo quando houver rede — nunca invente um
SHA nem use o de uma cópia local que o GitHub não tem. Enquanto o REF não estiver fixado, o
`harness-auditar` recusa rodar e o pre-commit avisa e deixa o commit passar.

**Pergunte** antes de ligar o pre-commit — ele muda o fluxo de commit de todo mundo do
projeto, e quem usa outro gerenciador de hooks (husky, lefthook) precisa encaixá-lo lá:

```bash
git config core.hooksPath .githooks
```

Se o projeto **não** usa GitHub Actions, diga ao usuário explicitamente que o
`harness.yml` não vai rodar e que a rede fica só no pre-commit — cheque que não reprova nada
é cheque que se aprende a ignorar.

Projeto Python que prefere o auditor no próprio lock: `uv add --dev "harness-memoria @
git+https://github.com/inovacao-polijunior/harness-memoria@<sha>"` e `uv run harness-auditar`
no lugar de `sh .githooks/harness-auditar` (`uv run`, não `python` nu: o pacote fica no
`.venv` do projeto).

## Fase 6 — Verificar de verdade

Primeiro, o pré-requisito dos hooks: um Python 3.9+ com um destes nomes, que os hooks procuram
nesta ordem (ADR-0015). No macOS, o `/usr/bin/python3` das Command Line Tools basta.

```bash
for p in py python3 python; do command -v "$p" >/dev/null 2>&1 && { echo "hooks vão usar: $p"; "$p" --version; break; }; done || true
```

Se não aparecer nenhum, diga ao usuário que instale um Python 3.9+ (no Windows, pelo
instalador de python.org, que traz o `py`): sem ele, os hooks ficam desligados e o
`SessionStart` avisa a cada sessão.

Depois, a auditoria, na versão fixada pela Fase 5:

```bash
sh .githooks/harness-auditar
```

(Sem `uv`: `PYTHONPATH="${CLAUDE_PLUGIN_ROOT}/src" python3 -m harness_memoria.auditar`, com o
nome de Python que o passo anterior achou — é o auditor da mesma versão dos hooks.)

E os autotestes, apontados para este projeto e rodados com o mesmo Python que os hooks vão
usar, fora de qualquer venv, como a plataforma invoca cada hook:

```bash
for p in py python3 python; do command -v "$p" >/dev/null 2>&1 && PY="$p" && break; done
for h in session_start session_end guardar pre_compact verificar avisar_becos reafirmar; do
  "$PY" "${CLAUDE_PLUGIN_ROOT}/src/harness_memoria/hooks/$h.py" --autoteste --projeto .
done
```

`session_start --autoteste` já confere os DOIS blocos que ele produz — o completo
(`SessionStart`) e o reduzido (`SubagentStart`) — na mesma chamada; não há autoteste
separado para `SubagentStart`.

O do `session_start` confere **fidelidade** — que o bloco injetado entrega o que promete. O do
`reafirmar` imprime as invioláveis extraídas: **leia a lista** e confirme que cada linha é
uma regra de verdade, não um fragmento. É a única verificação desta instalação que precisa de
olho humano.

## Fase 7 — Registrar

Isto é adoção de padrão arquitetural: vale um ADR no projeto. Ele nasce **`implemented`**, não
`proposed`: `proposed` quer dizer "aguardando aprovação do humano", e aqui o humano já aprovou
ao pedir a instalação, que as Fases 2 a 6 implementaram. Não chame `/novo-adr` (ele escreve
`proposed` de propósito, para decisões que o agente propõe). Copie o modelo pronto:

```bash
cp "${CLAUDE_PLUGIN_ROOT}/template/adocao/0001-adotar-o-harness-de-memoria.md" docs/adr/
sed -i.bak "s/^data: AAAA-MM-DD/data: $(date +%Y-%m-%d)/" docs/adr/0001-adotar-o-harness-de-memoria.md
rm docs/adr/0001-adotar-o-harness-de-memoria.md.bak
```

No índice `docs/adr/README.md`, **substitua** a linha de exemplo (`0001-exemplo.md`) por
`| [0001](0001-adotar-o-harness-de-memoria.md) | Adotar o harness de memória | implemented |`.
Se o projeto já tem ADRs, renumere para o próximo número livre (arquivo, título e linha do
índice). Se o projeto já tinha um harness próprio, o ADR **substitui** o antigo
(`substitui:`/`substituido-por:`) — não deixe os dois descrevendo mecanismos concorrentes sem
dizer qual vale. Rode a auditoria de novo.

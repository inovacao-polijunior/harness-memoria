#!/bin/sh
# Fixa em <arquivo> (o .githooks/harness-auditar do projeto) a versão do auditor (ADR-0018).
#
#   sh "${CLAUDE_PLUGIN_ROOT}/skills/harness-init/fixar-auditor.sh" .githooks/harness-auditar
#
# Só fixa um commit CONFIRMADO no remoto por `git ls-remote`: um SHA que o GitHub não tem faz
# o `uvx` falhar em todo commit. Preferência: o commit dos hooks instalados (CLAUDE_PLUGIN_ROOT),
# para o auditor e os hooks serem a mesma versão; se o remoto não o tem como ponta de ref
# (cópia local, fork), a ponta da `main`, com aviso de divergência. Sem remoto, não fixa nada
# e sai com erro — o arquivo fica com `__HARNESS_REF__`, que o pre-commit trata como "não
# auditou".
set -u
alvo="${1:?uso: fixar-auditor.sh <.githooks/harness-auditar>}"
url="${HARNESS_REPO_URL:-https://github.com/inovacao-polijunior/harness-memoria}"

refs=$(git ls-remote "$url" 2>/dev/null) || refs=""
if [ -z "$refs" ]; then
  echo "harness-memoria: git ls-remote $url falhou; versão do auditor NÃO fixada." >&2
  exit 1
fi
local_sha=$(git -C "${CLAUDE_PLUGIN_ROOT:-.}" rev-parse HEAD 2>/dev/null || true)
ponta=$(printf '%s\n' "$refs" | awk '$2 == "refs/heads/main" {print $1}')

if [ -n "$local_sha" ] && printf '%s\n' "$refs" | awk '{print $1}' | grep -qx "$local_sha"; then
  ref="$local_sha"
elif [ -n "$ponta" ]; then
  ref="$ponta"
  echo "harness-memoria: o commit dos hooks (${local_sha:-desconhecido}) não está no remoto; fixando a ponta da main ($ponta). O auditor diverge dos hooks até o plugin ser atualizado." >&2
else
  echo "harness-memoria: o remoto não tem refs/heads/main; versão do auditor NÃO fixada." >&2
  exit 1
fi

case "$ref" in
  *[!0-9a-f]*) echo "harness-memoria: ref inesperado: $ref" >&2; exit 1 ;;
esac
[ "${#ref}" -eq 40 ] || { echo "harness-memoria: ref inesperado: $ref" >&2; exit 1; }

sed "s/__HARNESS_REF__/$ref/" "$alvo" > "$alvo.tmp" && cat "$alvo.tmp" > "$alvo" && rm -f "$alvo.tmp"
echo "harness-memoria: auditor fixado em $ref" >&2

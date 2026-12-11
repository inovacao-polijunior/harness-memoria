"""Cheques que comparam a documentação com o HISTÓRICO do git (ADR-0017).

Os outros cheques da auditoria olham o retrato do disco, e por isso aprovavam dois tipos de
mentira medidos na avaliação prática de 2026-12-10 (`logs/mutacoes-auditoria.txt`): o corpo
de um ADR aceito reescrito e um beco apagado do diário. Os dois só se veem contra o passado.

Sem git, sem histórico (clone raso, `fetch-depth: 1`) ou sem o commit de base, os cheques
não reprovam: não saber não é motivo de falha, e o CI que quer o cheque busca o histórico
(o `harness.yml` do template usa `fetch-depth: 0`). Só biblioteca padrão.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from ..adr import ler_frontmatter
from ..diario import arquivos_do_diario, becos_do_texto

#: Status cujo corpo é imutável (regra 1 do índice de ADR). Um ADR hoje `superseded` ou
#: `deprecated` também é conferido, desde o commit em que foi aceito: o registro de por que
#: se decidiu não muda depois que a decisão morre.
STATUS_IMUTAVEIS = frozenset({"accepted", "implemented"})

#: A única coisa que pode crescer no corpo de um ADR aceito: uma seção final de emenda.
_EMENDA = re.compile(r"^## Emenda", re.MULTILINE)

#: A ref contra a qual os becos são comparados, nesta ordem. A variável de ambiente existe
#: para o CI de PR dizer a base exata (`HARNESS_AUDITAR_BASE=origin/${{ github.base_ref }}`).
VAR_BASE = "HARNESS_AUDITAR_BASE"
_BASES_PADRAO = ("origin/main", "origin/master", "main", "master")


def _git(raiz: Path, *args: str) -> str | None:
    """Saída do comando, ou `None` quando ele falha (sem git, ref ausente, clone raso)."""
    try:
        r = subprocess.run(
            ["git", "-C", str(raiz), *args],
            capture_output=True,
            text=True,
            timeout=30,
            encoding="utf-8",
            errors="replace",
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def _corpo(texto: str) -> str:
    """O texto sem o frontmatter, com fim de linha e espaço à direita normalizados."""
    texto = texto.replace("\r\n", "\n")
    if texto.startswith("---"):
        fim = texto.find("\n---", 3)
        if fim != -1:
            texto = texto[fim + 4 :]
    return "\n".join(linha.rstrip() for linha in texto.strip().splitlines())


def _so_emendou(antes: str, agora: str) -> bool:
    if agora == antes:
        return True
    if not agora.startswith(antes):
        return False
    resto = agora[len(antes) :].lstrip("\n")
    return bool(_EMENDA.match(resto))


def _historico(raiz: Path, rel: str) -> list[tuple[str, str]]:
    """`[(commit, caminho naquele commit)]` do arquivo, do MAIS ANTIGO ao mais novo."""
    saida = _git(raiz, "log", "--follow", "--format=%H", "--name-only", "--", rel)
    if not saida:
        return []
    pares: list[tuple[str, str]] = []
    atual = ""
    for linha in saida.splitlines():
        linha = linha.strip()
        if re.fullmatch(r"[0-9a-f]{40}", linha):
            atual = linha
        elif linha and atual:
            pares.append((atual, linha))
            atual = ""
    return list(reversed(pares))


def auditar_imutabilidade_de_adr(ctx) -> None:
    """Corpo de ADR que já foi `accepted`/`implemented` não muda (regra 1 do índice).

    A base é o PRIMEIRO commit em que o arquivo aparece com status imutável, seguindo
    renomeio (`git log --follow`). Mudam livremente o frontmatter (status, `substituido-por`,
    `emendado-por`) e uma seção final `## Emenda…` acrescentada depois do corpo.
    """
    if _git(ctx.raiz, "rev-parse", "--is-inside-work-tree") is None:
        return
    for _num, d in sorted(ctx.adrs.items()):
        f: Path = d["arquivo"]
        rel = ctx.rel(f)
        for commit, caminho in _historico(ctx.raiz, rel):
            antigo = _git(ctx.raiz, "show", f"{commit}:{caminho}")
            if antigo is None:
                continue
            status = (ler_frontmatter(antigo).get("status") or "").lower()
            if status not in STATUS_IMUTAVEIS:
                continue
            try:
                atual = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                break
            if not _so_emendou(_corpo(antigo), _corpo(atual)):
                ctx.falhar(
                    f"{f.name}: o corpo mudou desde {commit[:7]}, o commit em que o ADR virou "
                    f"`{status}` — corpo de ADR aceito é imutável (regra 1 do índice). "
                    f"Reverta o corpo (`git show {commit[:7]}:{caminho}`) e registre a mudança "
                    f"num ADR que emende ou substitua este; só o frontmatter e uma seção "
                    f"final `## Emenda` podem mudar"
                )
            break


def _base_dos_becos(raiz: Path) -> str | None:
    """O commit contra o qual os becos são comparados: o merge-base com a base, ou HEAD."""
    explicita = os.environ.get(VAR_BASE)
    for ref in (explicita,) if explicita else _BASES_PADRAO:
        if ref and _git(raiz, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"):
            base = _git(raiz, "merge-base", "HEAD", ref)
            if base:
                return base.strip()
    head = _git(raiz, "rev-parse", "--verify", "--quiet", "HEAD")
    return head.strip() if head else None


def _becos_em(textos: list[str]) -> dict[str, str]:
    """`{item normalizado: item}` de todos os becos dos textos."""
    saida: dict[str, str] = {}
    for texto in textos:
        for _data, _pos, item in becos_do_texto(texto):
            saida.setdefault(item.lower(), item)
    return saida


def auditar_becos_apagados(ctx) -> None:
    """Todo beco que existe na base (merge-base com a `main`, ou HEAD) ainda existe agora.

    O diário é append-only e a seção de becos é o que o `SessionStart` reinjeta de todos os
    meses: apagar um item tira a lição do contexto de toda sessão futura, e nada acusava.
    A comparação é pelo conjunto de itens de TODOS os arquivos do diário (inclusive
    `arquivo/`), então a rotação, que move arquivos, não reprova.
    """
    pasta = ctx.cfg.pasta_diario
    if _git(ctx.raiz, "rev-parse", "--is-inside-work-tree") is None:
        return
    base = _base_dos_becos(ctx.raiz)
    if base is None:
        return
    rel_pasta = ctx.rel(pasta)
    listagem = _git(ctx.raiz, "ls-tree", "-r", "--name-only", base, "--", rel_pasta)
    if not listagem:
        return
    antes: list[str] = []
    for caminho in listagem.splitlines():
        if caminho.endswith(".md") and re.search(r"\d{4}-\d{2}[a-z]?\.md$", caminho):
            texto = _git(ctx.raiz, "show", f"{base}:{caminho}")
            if texto:
                antes.append(texto)
    agora: list[str] = []
    for p in arquivos_do_diario(pasta):
        try:
            agora.append(p.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
    becos_agora = _becos_em(agora)
    sumidos = [item for chave, item in _becos_em(antes).items() if chave not in becos_agora]
    for item in sumidos[:10]:
        resumo = item if len(item) <= 120 else item[:117] + "…"
        ctx.falhar(
            f"beco apagado do diário desde {base[:7]}: «{resumo}» — o diário é append-only e "
            f"a seção de becos é reinjetada em toda sessão. Restaure o item; se a lição "
            f"deixou de valer, diga isso numa entrada NOVA"
        )
    if len(sumidos) > 10:
        ctx.falhar(f"…e mais {len(sumidos) - 10} becos apagados desde {base[:7]}")

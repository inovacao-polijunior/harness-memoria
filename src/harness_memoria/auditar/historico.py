"""Cheques que comparam a documentação com o HISTÓRICO do git (ADR-0017).

Os outros cheques da auditoria olham o retrato do disco, e por isso aprovavam dois tipos de
mentira medidos na avaliação prática de 2026-12-10 (`logs/mutacoes-auditoria.txt`): o corpo
de um ADR aceito reescrito e um beco apagado do diário. Os dois só se veem contra o passado.

Sem git, sem histórico (clone raso, `fetch-depth: 1`) ou sem o commit de base, os cheques
não reprovam: não saber não é motivo de falha, e o CI que quer o cheque busca o histórico
(o `harness.yml` do template usa `fetch-depth: 0`). Só biblioteca padrão.
"""

from __future__ import annotations

import difflib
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
_EMENDA = re.compile(r"^## Emenda", re.IGNORECASE)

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
    """`agora` é `antes` mais acréscimos sob seções `## Emenda`, sem linha do corpo removida.

    Linha nova só vale dentro de uma seção `## Emenda…` (a seção vai do título até o próximo
    `## `); linha em branco entra e sai livre. Nenhuma linha com texto de `antes` pode sumir
    ou mudar — é o que o índice promete para o corpo de ADR aceito.
    """
    if agora == antes:
        return True
    a, b = antes.splitlines(), agora.splitlines()
    secao: list[str] = []
    atual = ""
    for linha in b:
        if linha.startswith("## "):
            atual = linha
        secao.append(atual)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if tag in ("delete", "replace") and any(x.strip() for x in a[i1:i2]):
            return False
        for k in range(j1, j2):
            if b[k].strip() and not _EMENDA.match(secao[k]):
                return False
    return True


def _historico(raiz: Path, rel: str, intervalo: str) -> list[tuple[str, str]]:
    """`[(commit, caminho)]` do arquivo no intervalo, do MAIS ANTIGO ao mais novo.

    O caminho vem relativo à raiz do repositório git (é o que `--name-only` imprime).
    """
    saida = _git(raiz, "log", "--follow", "--format=%H", "--name-only", intervalo, "--", rel)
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


def mudancas_desde_a_base(ctx, pasta: Path) -> tuple[str, dict[str, str | None]] | None:
    """`(base, {caminho atual: caminho na base ou None})` do que mudou em `pasta` desde a
    linha de base — commits fora da main, índice e working tree, inclusive arquivo novo.

    Caminhos relativos à raiz do projeto. `None` quando não há git ou base: quem chama não
    tem como separar edição nova de antiga e fica calado. Calculado uma vez por pasta.
    """
    cache = ctx.__dict__.setdefault("_mudancas_historico", {})
    if pasta in cache:
        return cache[pasta]
    resultado = None
    if _git(ctx.raiz, "rev-parse", "--is-inside-work-tree") is not None:
        base = _base_dos_becos(ctx.raiz)
        if base is not None:
            rel = ctx.rel(pasta)
            mudados: dict[str, str | None] = {}
            saida = _git(ctx.raiz, "diff", "--relative", "--name-status", "-M", base, "--", rel)
            for linha in (saida or "").splitlines():
                campos = linha.split("\t")
                if len(campos) == 3 and campos[0].startswith("R"):
                    mudados[campos[2]] = campos[1]
                elif len(campos) == 2 and campos[0] != "D":
                    mudados[campos[1]] = None if campos[0] == "A" else campos[1]
            novos = _git(ctx.raiz, "ls-files", "--others", "--exclude-standard", "--", rel)
            for linha in (novos or "").splitlines():
                if linha.strip():
                    mudados.setdefault(linha.strip(), None)
            resultado = (base, mudados)
    cache[pasta] = resultado
    return resultado


def texto_na_base(ctx, base: str, caminho: str) -> str | None:
    """O arquivo (caminho relativo à raiz do projeto) como estava no commit `base`."""
    return _git(ctx.raiz, "show", f"{base}:./{caminho}")


def auditar_imutabilidade_de_adr(ctx) -> None:
    """Corpo de ADR que já foi `accepted`/`implemented` não muda (regra 1 do índice).

    Só a edição NOVA é conferida: o que mudou desde a linha de base (merge-base com a main,
    `HARNESS_AUDITAR_BASE` no CI de PR), no working tree ou em commit da branch. O que já está
    na main passou pela revisão de quando entrou, e reprovar hoje uma edição de meses atrás
    deixaria vermelho um repositório que ninguém está mexendo (ADR-0017). A referência é a
    versão da base, se lá o ADR já era aceito; senão, o primeiro commit da branch em que ele
    virou aceito. Mudam livremente o frontmatter e as seções `## Emenda`.
    """
    mudancas = mudancas_desde_a_base(ctx, ctx.cfg.pasta_adr)
    if mudancas is None:
        return
    base, mudados = mudancas
    for _num, d in sorted(ctx.adrs.items()):
        f: Path = d["arquivo"]
        rel = ctx.rel(f)
        if rel not in mudados:
            continue
        candidatos: list[tuple[str, str | None]] = []
        if mudados[rel] is not None:
            candidatos.append((base, texto_na_base(ctx, base, mudados[rel])))
        for commit, caminho in _historico(ctx.raiz, rel, f"{base}..HEAD"):
            candidatos.append((commit, _git(ctx.raiz, "show", f"{commit}:{caminho}")))
        for commit, antigo in candidatos:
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
                    f"{f.name}: o corpo mudou desde {commit[:7]}, quando o ADR já era "
                    f"`{status}` — corpo de ADR aceito é imutável (regra 1 do índice). "
                    f"Reverta o corpo (`git show {commit[:7]}:./{mudados[rel] or rel}`) e "
                    f"registre a mudança num ADR que emende ou substitua este; só o "
                    f"frontmatter e seções `## Emenda` acrescentadas podem mudar"
                )
            break


def _base_dos_becos(raiz: Path) -> str | None:
    """A linha de base do ADR-0017: o commit contra o qual se mede o que é edição NOVA.

    1. `HARNESS_AUDITAR_BASE` (o CI de PR diz a base exata): merge-base com ela.
    2. Na branch padrão (`main`/`master`): o HEAD. Quem commita direto na main já passou pelo
       pre-commit, que audita o working tree; o commit local ainda não enviado não é edição a
       revisar de novo (plum-cali tinha quatro).
    3. Noutra branch: merge-base com `origin/main`, `origin/master`, `main` ou `master`.
    4. Sem nenhuma dessas refs: o HEAD.
    """
    explicita = os.environ.get(VAR_BASE)
    head = _git(raiz, "rev-parse", "--verify", "--quiet", "HEAD")
    if not explicita:
        branch = (_git(raiz, "symbolic-ref", "--short", "-q", "HEAD") or "").strip()
        if branch in ("main", "master"):
            return head.strip() if head else None
    for ref in (explicita,) if explicita else _BASES_PADRAO:
        if ref and _git(raiz, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"):
            base = _git(raiz, "merge-base", "HEAD", ref)
            if base:
                return base.strip()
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
            # `./`: o ls-tree devolve o caminho relativo à pasta atual; sem ele o `show` lê
            # da raiz do repositório e o projeto em subpasta ficava sem o cheque.
            texto = _git(ctx.raiz, "show", f"{base}:./{caminho}")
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

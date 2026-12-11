"""Ponto fraco 5 da avaliação prática de 2026-12-10: a auditoria não via verdade nem
imutabilidade (`logs/mutacoes-auditoria.txt`).

Três mutações aprovavam: corpo de ADR aceito reescrito, beco apagado do diário e link morto
fora do `CLAUDE.md`. Os dois primeiros só se veem contra o histórico do git (ADR-0017).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from harness_memoria.auditar import Contexto, rodar
from harness_memoria.config import carregar


def _git(raiz: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(raiz), "-c", "user.email=t@exemplo", "-c", "user.name=t", *args],
        check=True,
        capture_output=True,
    )


@pytest.fixture
def repo(projeto: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.delenv("HARNESS_AUDITAR_BASE", raising=False)
    _git(projeto, "init", "-q")
    _git(projeto, "add", "-A")
    _git(projeto, "commit", "-q", "-m", "inicial")
    return projeto


def _auditar(raiz: Path) -> Contexto:
    cfg = carregar(raiz)
    assert cfg is not None
    ctx = Contexto(raiz=raiz, cfg=cfg)
    rodar(ctx)
    return ctx


def _com(ctx: Contexto, trecho: str) -> list[str]:
    return [f for f in ctx.falhas if trecho in f]


ADR = "docs/adr/0001-primeira.md"


def test_repo_intacto_passa(repo: Path):
    assert _auditar(repo).falhas == []


def test_corpo_de_adr_aceito_reescrito_reprova(repo: Path):
    p = repo / ADR
    p.write_text(
        p.read_text(encoding="utf-8").replace("Primeira decisão", "Outra decisão"),
        encoding="utf-8",
    )
    assert _com(_auditar(repo), "o corpo mudou desde")


def test_corpo_reescrito_e_commitado_continua_reprovando(repo: Path):
    """A base é o commit em que o ADR virou aceito, não o HEAD: commitar não lava."""
    p = repo / ADR
    p.write_text(p.read_text(encoding="utf-8") + "\nfrase nova no fim\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "reescreve")
    assert _com(_auditar(repo), "o corpo mudou desde")


def test_frontmatter_e_emenda_podem_mudar(repo: Path):
    p = repo / ADR
    texto = p.read_text(encoding="utf-8").replace("status: accepted", "status: implemented")
    texto += "\n## Emenda (2026-12-10)\n\n- O plano mudou de lugar; ver ADR-0002.\n"
    p.write_text(texto, encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "promove e emenda")
    assert not _com(_auditar(repo), "o corpo mudou desde")


def test_adr_proposed_pode_mudar_e_conta_a_partir_do_aceite(repo: Path):
    p = repo / ADR
    p.write_text(
        p.read_text(encoding="utf-8").replace("status: accepted", "status: proposed"),
        encoding="utf-8",
    )
    _git(repo, "commit", "-q", "-am", "volta a proposed (cenário sintético)")
    _git(repo, "checkout", "-q", "HEAD~1", "--", ADR)
    _git(repo, "commit", "-q", "-am", "aceita de novo")
    # O primeiro aceite é o commit inicial; o corpo não mudou desde ele.
    assert not _com(_auditar(repo), "o corpo mudou desde")


def test_sem_git_nao_reprova(projeto: Path):
    p = projeto / ADR
    p.write_text(p.read_text(encoding="utf-8") + "\nmudou\n", encoding="utf-8")
    assert not _com(_auditar(projeto), "o corpo mudou desde")


def _diario(raiz: Path) -> Path:
    return next((raiz / "docs" / "diario").glob("[0-9]*.md"))


def test_beco_apagado_reprova(repo: Path):
    d = _diario(repo)
    texto = d.read_text(encoding="utf-8")
    assert "abordagem X" in texto
    d.write_text(texto.replace("- abordagem X → falhou. **Não repetir.**\n", ""), encoding="utf-8")
    assert _com(_auditar(repo), "beco apagado do diário")


def test_beco_movido_para_arquivo_nao_reprova(repo: Path):
    """A rotação move o arquivo do mês para `arquivo/`: o item continua lá."""
    d = _diario(repo)
    destino = d.parent / "arquivo" / d.name
    destino.parent.mkdir()
    d.rename(destino)
    assert not _com(_auditar(repo), "beco apagado do diário")


def test_beco_apagado_em_commit_de_branch_reprova_contra_a_main(repo: Path):
    _git(repo, "branch", "-M", "main")
    _git(repo, "checkout", "-q", "-b", "outra")
    d = _diario(repo)
    d.write_text(
        d.read_text(encoding="utf-8").replace("- abordagem X → falhou. **Não repetir.**\n", ""),
        encoding="utf-8",
    )
    _git(repo, "commit", "-q", "-am", "apaga o beco")
    assert _com(_auditar(repo), "beco apagado do diário")


def test_link_morto_em_readme_reprova(repo: Path):
    (repo / "README.md").write_text("# P\n\nVer [guia](docs/guia.md).\n", encoding="utf-8")
    assert _com(_auditar(repo), "README.md aponta para `docs/guia.md`")


def test_link_morto_em_adr_proposed_reprova_e_em_aceito_avisa(repo: Path):
    p = repo / ADR
    p.write_text(
        p.read_text(encoding="utf-8") + "\n## Emenda\n\n- Ver [o plano](../planos/x.md).\n",
        encoding="utf-8",
    )
    ctx = _auditar(repo)
    assert not _com(ctx, "planos/x.md")
    assert any("planos/x.md" in a for a in ctx.avisos)
    novo = repo / "docs/adr/0002-segunda.md"
    novo.write_text(
        "---\nstatus: proposed\ndata: 2026-12-10\n---\n\n# ADR-0002 — Segunda\n\n"
        "Ver [nada](../nada.md).\n",
        encoding="utf-8",
    )
    idx = repo / "docs/adr/README.md"
    idx.write_text(
        idx.read_text(encoding="utf-8") + "| [0002](0002-segunda.md) | Segunda | proposed |\n",
        encoding="utf-8",
    )
    assert _com(_auditar(repo), "0002-segunda.md aponta para `../nada.md`")


def test_link_morto_no_diario_avisa(repo: Path):
    d = _diario(repo)
    d.write_text(d.read_text(encoding="utf-8") + "\nVer [x](../sumiu.md).\n", encoding="utf-8")
    ctx = _auditar(repo)
    assert any("../sumiu.md" in a for a in ctx.avisos)


def test_link_relativo_ao_arquivo_e_valido(repo: Path):
    (repo / "README.md").write_text(
        "# P\n\n[ADRs](docs/adr/README.md) · [diário](docs/diario/README.md)\n",
        encoding="utf-8",
    )
    ctx = _auditar(repo)
    assert not _com(ctx, "README.md aponta para")

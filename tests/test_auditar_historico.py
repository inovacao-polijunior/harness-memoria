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


def _em_branch(repo: Path) -> None:
    _git(repo, "branch", "-M", "main")
    _git(repo, "checkout", "-q", "-b", "feature")


def test_corpo_reescrito_e_commitado_na_branch_continua_reprovando(repo: Path):
    """A base é a linha de base (merge-base com a main), não o HEAD: commitar não lava."""
    _em_branch(repo)
    p = repo / ADR
    p.write_text(p.read_text(encoding="utf-8") + "\nfrase nova no fim\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "reescreve")
    assert _com(_auditar(repo), "o corpo mudou desde")


def test_edicao_antiga_ja_na_main_nao_reprova(repo: Path):
    """Revisão do PR #19: 6 de 16 repositórios reais ficaram vermelhos por edições antigas.

    O que já está na main não é edição nova: a auditoria não pode reprovar um repositório
    que passava por um texto que ninguém está mexendo agora.
    """
    _git(repo, "branch", "-M", "main")
    p = repo / ADR
    p.write_text(p.read_text(encoding="utf-8") + "\nfrase antiga\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "edição de meses atrás")
    assert not _com(_auditar(repo), "o corpo mudou desde")
    _git(repo, "checkout", "-q", "-b", "feature")
    assert not _com(_auditar(repo), "o corpo mudou desde")


def test_commit_local_na_main_a_frente_da_origin_nao_reprova(repo: Path):
    """plum-cali: a main local tinha commits ainda não enviados que mexeram num ADR aceito.

    Na branch padrão, o que já foi commitado não é mais "edição a revisar": o portão de quem
    commita direto na main é o pre-commit, que audita o working tree contra o HEAD.
    """
    _git(repo, "branch", "-M", "main")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    p = repo / ADR
    p.write_text(p.read_text(encoding="utf-8") + "\nfrase local\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "commit local ainda não enviado")
    assert not _com(_auditar(repo), "o corpo mudou desde")
    p.write_text(p.read_text(encoding="utf-8") + "\nfrase no working tree\n", encoding="utf-8")
    assert _com(_auditar(repo), "o corpo mudou desde")


def test_aceito_na_branch_e_editado_depois_reprova(repo: Path):
    _git(repo, "branch", "-M", "main")
    p = repo / ADR
    p.write_text(
        p.read_text(encoding="utf-8").replace("status: accepted", "status: proposed"),
        encoding="utf-8",
    )
    _git(repo, "commit", "-q", "-am", "proposed na main")
    _git(repo, "checkout", "-q", "-b", "feature")
    p.write_text(
        p.read_text(encoding="utf-8").replace("status: proposed", "status: accepted"),
        encoding="utf-8",
    )
    _git(repo, "commit", "-q", "-am", "aceita")
    assert not _com(_auditar(repo), "o corpo mudou desde")
    p.write_text(p.read_text(encoding="utf-8").replace("- feito", "- refeito"), encoding="utf-8")
    assert _com(_auditar(repo), "o corpo mudou desde")


def test_emenda_entre_secoes_sem_remover_linha_passa(repo: Path):
    """A emenda vale como o ADR promete: acréscimo sob `## Emenda`, sem tirar linha do corpo.

    O cheque antigo exigia o corpo original como prefixo exato, então uma emenda antes de uma
    seção final (ou um corpo que já tinha emenda) reprovava.
    """
    _em_branch(repo)
    p = repo / ADR
    texto = p.read_text(encoding="utf-8").replace(
        "## Plano de Implementação",
        "## Emenda (2026-12-11)\n\n- Ver ADR-0002.\n\n## Plano de Implementação",
    )
    p.write_text(texto, encoding="utf-8")
    assert not _com(_auditar(repo), "o corpo mudou desde")


def test_emenda_que_remove_linha_do_corpo_reprova(repo: Path):
    _em_branch(repo)
    p = repo / ADR
    texto = p.read_text(encoding="utf-8").replace("- feito\n", "")
    p.write_text(texto + "\n## Emenda\n\n- tirei o feito\n", encoding="utf-8")
    assert _com(_auditar(repo), "o corpo mudou desde")


def test_acrescimo_fora_da_emenda_reprova(repo: Path):
    _em_branch(repo)
    p = repo / ADR
    texto = p.read_text(encoding="utf-8").replace("- feito", "- feito\n- e mais isto")
    p.write_text(texto, encoding="utf-8")
    assert _com(_auditar(repo), "o corpo mudou desde")


def test_custo_nao_cresce_com_adrs_que_nao_mudaram(repo: Path):
    """validani, 106 ADRs: o cheque antigo foi de 0,07 s para 2,25 s (git log + show por ADR).

    Só o que mudou desde a linha de base é lido do git; 80 ADRs aceitos com histórico e
    nenhuma mudança não podem custar chamada de git por ADR.
    """
    import time

    from harness_memoria.auditar import historico

    idx = repo / "docs/adr/README.md"
    linhas = []
    for n in range(2, 82):
        nome = f"{n:04d}-adr-{n}.md"
        (repo / "docs/adr" / nome).write_text(
            f"---\nstatus: accepted\ndata: 2026-01-15\n---\n\n# ADR-{n:04d} — Adr {n}\n\n"
            "## Plano de Implementação\n\n- feito\n",
            encoding="utf-8",
        )
        linhas.append(f"| [{n:04d}]({nome}) | Adr {n} | accepted |\n")
    idx.write_text(idx.read_text(encoding="utf-8") + "".join(linhas), encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "80 ADRs")
    _git(repo, "branch", "-M", "main")
    chamadas = []
    original = historico._git

    def contar(raiz, *args):
        chamadas.append(args)
        return original(raiz, *args)

    cfg = carregar(repo)
    ctx = Contexto(raiz=repo, cfg=cfg)
    historico._git = contar
    try:
        t0 = time.perf_counter()
        historico.auditar_imutabilidade_de_adr(ctx)
        dt = time.perf_counter() - t0
    finally:
        historico._git = original
    assert ctx.falhas == []
    assert len(chamadas) < 10, f"{len(chamadas)} chamadas de git para 81 ADRs intactos"
    assert dt < 1.0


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


def test_link_para_arquivo_antes_da_rotacao_nao_avisa(repo: Path):
    """bot_meeting, ludi-b2c e outros: o cabeçalho do mês aponta para `arquivo/`, que só
    passa a existir na primeira rotação. Não há o que corrigir; o aviso era ruído."""
    d = _diario(repo)
    d.write_text(
        d.read_text(encoding="utf-8") + "\nMeses fechados: [`arquivo/`](arquivo/).\n",
        encoding="utf-8",
    )
    ctx = _auditar(repo)
    assert not any("arquivo/" in a for a in ctx.avisos), ctx.avisos


def test_link_morto_antigo_em_adr_aceito_nao_avisa_e_o_novo_avisa(repo: Path):
    """validani: 14 avisos em ADR aceito por links de meses atrás, que o texto imutável não
    deixa corrigir. Só o link NOVO desde a linha de base merece aviso."""
    p = repo / ADR
    p.write_text(
        p.read_text(encoding="utf-8") + "\nVer [velho](0033-renomeado.md).\n", encoding="utf-8"
    )
    _git(repo, "commit", "-q", "-am", "link que morreu depois")
    _git(repo, "branch", "-M", "main")
    ctx = _auditar(repo)
    assert not any("0033-renomeado.md" in a for a in ctx.avisos), ctx.avisos
    _git(repo, "checkout", "-q", "-b", "feature")
    p.write_text(
        p.read_text(encoding="utf-8") + "\n## Emenda\n\n- Ver [novo](0099-x.md).\n",
        encoding="utf-8",
    )
    ctx = _auditar(repo)
    assert any("0099-x.md" in a for a in ctx.avisos)
    assert not any("0033-renomeado.md" in a for a in ctx.avisos)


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


def _apaga_beco(raiz: Path) -> None:
    d = _diario(raiz)
    d.write_text(
        d.read_text(encoding="utf-8").replace("- abordagem X → falhou. **Não repetir.**\n", ""),
        encoding="utf-8",
    )


def test_push_na_main_compara_com_o_commit_anterior(repo: Path, monkeypatch: pytest.MonkeyPatch):
    """O CI no push passa `github.event.before`: com `origin/main` a base era o próprio HEAD."""
    _git(repo, "branch", "-M", "main")
    antes = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    _apaga_beco(repo)
    _git(repo, "commit", "-q", "-am", "apaga o beco direto na main")
    monkeypatch.setenv("HARNESS_AUDITAR_BASE", antes)
    assert _com(_auditar(repo), "beco apagado do diário")


def test_push_com_base_que_nao_resolve_fica_calado(repo: Path, monkeypatch: pytest.MonkeyPatch):
    """Branch nova: `github.event.before` é o SHA zerado. Nada de vermelho falso."""
    monkeypatch.setenv("HARNESS_AUDITAR_BASE", "0" * 40)
    assert not _com(_auditar(repo), "beco apagado do diário")


def test_beco_apagado_reprova_com_o_projeto_em_subpasta_do_repo(
    projeto: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("HARNESS_AUDITAR_BASE", raising=False)
    topo = projeto.parent
    _git(topo, "init", "-q")
    _git(topo, "add", "-A")
    _git(topo, "commit", "-q", "-m", "inicial")
    _git(topo, "branch", "-M", "main")
    _git(topo, "checkout", "-q", "-b", "outra")
    _apaga_beco(projeto)
    _git(topo, "commit", "-q", "-am", "apaga o beco")
    assert _com(_auditar(projeto), "beco apagado do diário")

"""Ponto fraco 5 (segunda metade) e 12 (último atrito) da avaliação prática de 2026-12-10.

"Como não há CI nem git hook, a auditoria é opcional na prática" e "o `uvx` da auditoria
aponta para o HEAD do GitHub, sem fixar versão". O `/harness-init` passa a instalar uma rede
de commit (ADR-0018): `.githooks/harness-auditar` fixado num SHA, o workflow `harness.yml` e
um `pre-commit` opcional. Estes testes conferem os arquivos do template e EXECUTAM o
pre-commit num repositório de verdade, com um `uvx` falso no PATH.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
TEMPLATE = RAIZ / "template"

#: Receita de auditoria por `uvx` SEM `@<ref>`: pega o HEAD do GitHub a cada execução.
_SEM_PIN = re.compile(r"git\+https://github\.com/inovacao-polijunior/harness-memoria\"")


def _arquivos_de_instrucao() -> list[Path]:
    return [
        RAIZ / "README.md",
        *sorted((RAIZ / "skills").rglob("*.md")),
        *sorted(p for p in TEMPLATE.rglob("*") if p.is_file()),
    ]


def test_nenhuma_receita_de_auditoria_sem_versao_fixada():
    soltas = [
        f"{p.relative_to(RAIZ)}:{n}"
        for p in _arquivos_de_instrucao()
        for n, linha in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if _SEM_PIN.search(linha)
    ]
    assert soltas == []


def test_harness_auditar_do_template_fixa_o_ref():
    texto = (TEMPLATE / ".githooks/harness-auditar").read_text(encoding="utf-8")
    assert 'REF="__HARNESS_REF__"' in texto
    assert "harness-memoria@${REF}" in texto
    assert 'harness-auditar "$@"' in texto


def test_workflow_do_template_audita_com_historico():
    texto = (TEMPLATE / ".github/workflows/harness.yml").read_text(encoding="utf-8")
    assert "astral-sh/setup-uv" in texto
    assert "fetch-depth: 0" in texto
    assert "sh .githooks/harness-auditar" in texto
    assert "pull_request" in texto


def test_harness_init_instala_a_rede_e_substitui_o_ref():
    texto = (RAIZ / "skills/harness-init/SKILL.md").read_text(encoding="utf-8")
    for arquivo in (".githooks/harness-auditar", ".githooks/pre-commit", "harness.yml"):
        assert arquivo in texto
    assert "__HARNESS_REF__" in texto and "core.hooksPath .githooks" in texto


# --------------------------------------------------------------------------- #
# O pre-commit, executado
# --------------------------------------------------------------------------- #


def _git(raiz: Path, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(raiz), "-c", "user.email=t@exemplo", "-c", "user.name=t", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )


@pytest.fixture
def repo_com_rede(tmp_path: Path):
    raiz = tmp_path / "proj"
    (raiz / ".githooks").mkdir(parents=True)
    for nome in ("harness-auditar", "pre-commit"):
        destino = raiz / ".githooks" / nome
        destino.write_bytes((TEMPLATE / ".githooks" / nome).read_bytes())
        destino.chmod(0o755)
    _git(raiz, "init", "-q")
    _git(raiz, "config", "core.hooksPath", ".githooks")
    (raiz / "app.py").write_text("x = 1\n", encoding="utf-8")
    # `uvx` falso: registra os argumentos e sai com o código de UVX_RC.
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    uvx = bin_ / "uvx"
    uvx.write_text('#!/bin/sh\necho "$@" > "$UVX_LOG"\nexit "${UVX_RC:-0}"\n', encoding="utf-8")
    uvx.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}",
        "UVX_LOG": str(tmp_path / "uvx.log"),
    }
    return raiz, env, tmp_path / "uvx.log"


pytestmark_posix = pytest.mark.skipif(os.name == "nt", reason="hook de git em sh, PATH POSIX")


@pytestmark_posix
def test_pre_commit_roda_a_auditoria_fixada(repo_com_rede):
    raiz, env, log = repo_com_rede
    _git(raiz, "add", "app.py")
    r = _git(raiz, "commit", "-q", "-m", "x", env=env)
    assert r.returncode == 0, r.stderr
    assert "harness-memoria@__HARNESS_REF__ harness-auditar" in log.read_text(encoding="utf-8")


@pytestmark_posix
def test_pre_commit_reprova_quando_a_auditoria_reprova(repo_com_rede):
    raiz, env, _ = repo_com_rede
    _git(raiz, "add", "app.py")
    r = _git(raiz, "commit", "-q", "-m", "x", env={**env, "UVX_RC": "1"})
    assert r.returncode != 0
    assert "auditoria reprovada" in r.stderr


@pytestmark_posix
def test_pre_commit_bloqueia_arquivo_de_segredo_no_indice(repo_com_rede):
    raiz, env, _ = repo_com_rede
    segredo = raiz / ".env"
    segredo.write_text("FAKE=1\n", encoding="utf-8")
    (raiz / ".env.example").write_text("FAKE=\n", encoding="utf-8")
    _git(raiz, "add", "-f", ".env", ".env.example", "app.py")
    r = _git(raiz, "commit", "-q", "-m", "x", env=env)
    assert r.returncode != 0
    assert "arquivo de segredo no índice" in r.stderr
    assert ".env.example" not in r.stderr.split("índice:")[1].split("Tire-o")[0]

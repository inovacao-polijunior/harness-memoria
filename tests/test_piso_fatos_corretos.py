"""Ponto fraco 10 da avaliação prática de 2026-12-10: o piso registrava fato errado ou sumia.

(a) `.env` aparecia em "O que foi feito" com o `Edit` NEGADO (`logs/piso-sessao05.diff`): o
    piso contava o `tool_use`, não o resultado.
(b) a sessão que só criou um arquivo novo por shell não gravava nada (`run-06`): arquivo novo
    não aparece no `git diff --stat`, e a escrita por shell não contava como escrita.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from test_session_end import _claude_falso, _entradas, _evento, _mes, _repo_com_base, _rodar

precisa_de_git = pytest.mark.skipif(shutil.which("git") is None, reason="precisa de git no PATH")


def _transcript(base: Path, chamadas: list[tuple[str, dict, bool]]) -> Path:
    """`chamadas`: `(ferramenta, input, deu_erro)`, cada uma com `tool_use` e `tool_result`."""
    base.mkdir(parents=True, exist_ok=True)
    linhas = [{"type": "user", "message": {"role": "user", "content": "faça X"}}]
    for i, (nome, entrada, erro) in enumerate(chamadas):
        linhas.append(
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": [
                        {"type": "tool_use", "id": f"t{i}", "name": nome, "input": entrada}
                    ],
                },
            }
        )
        linhas.append(
            {
                "type": "user",
                "message": {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": f"t{i}",
                            "is_error": erro,
                            "content": "Permission for this action was denied" if erro else "ok",
                        }
                    ],
                },
            }
        )
    p = base / "transcript.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in linhas) + "\n", encoding="utf-8")
    return p


def test_escrita_negada_nao_entra_em_o_que_foi_feito(projeto: Path, tmp_path: Path):
    binf, _ = _claude_falso(tmp_path)
    tr = _transcript(
        tmp_path / "t",
        [
            ("Edit", {"file_path": str(projeto / ".env")}, True),
            ("Write", {"file_path": str(projeto / "scripts" / "novo.py")}, False),
        ],
    )
    r, _ = _rodar(projeto, _evento(projeto, tr), binf)
    assert r.returncode == 0, r.stderr
    texto = _mes(projeto).read_text(encoding="utf-8")
    feito = texto.split("### O que foi feito")[-1].split("###")[0]
    assert "scripts/novo.py" in feito
    assert ".env" not in feito
    assert "permissão negada" in texto  # a negação continua registrada, como falha


def test_so_escrita_negada_nao_grava_entrada(projeto: Path, tmp_path: Path):
    binf, _ = _claude_falso(tmp_path)
    antes = _entradas(projeto)
    tr = _transcript(tmp_path / "t", [("Edit", {"file_path": str(projeto / ".env")}, True)])
    r, _ = _rodar(projeto, _evento(projeto, tr), binf)
    assert _entradas(projeto) == antes
    assert "sem mudança de estado" in r.stderr


@precisa_de_git
def test_sessao_que_so_cria_arquivo_por_shell_e_registrada(projeto: Path, tmp_path: Path):
    _repo_com_base(projeto)
    binf, _ = _claude_falso(tmp_path)
    antes = _entradas(projeto)
    (projeto / "notas").mkdir()
    (projeto / "notas" / "novo.md").write_text("# novo\n", encoding="utf-8")
    tr = _transcript(
        tmp_path / "t",
        [("Bash", {"command": "cat > notas/novo.md <<'EOF'\n# novo\nEOF"}, False)],
    )
    r, _ = _rodar(projeto, _evento(projeto, tr), binf)
    assert r.returncode == 0, r.stderr
    assert _entradas(projeto) == antes + 1, r.stderr
    assert "notas/novo.md" in _mes(projeto).read_text(encoding="utf-8")


@precisa_de_git
def test_arquivo_nao_rastreado_novo_conta_como_mudanca(projeto: Path, tmp_path: Path):
    """Sem escrita visível no transcript (um `python gerar.py`), o arquivo novo no disco é o
    sinal — comparado com a marca da sessão anterior, como o diff."""
    _repo_com_base(projeto)
    binf, _ = _claude_falso(tmp_path)
    tr_leitura = _transcript(tmp_path / "t1", [("Bash", {"command": "ls"}, False)])
    _rodar(projeto, _evento(projeto, tr_leitura), binf)  # grava a marca: worktree limpo
    antes = _entradas(projeto)
    (projeto / "saida.csv").write_text("a,b\n", encoding="utf-8")
    tr = _transcript(tmp_path / "t2", [("Bash", {"command": "python gerar.py"}, False)])
    r, _ = _rodar(projeto, _evento(projeto, tr), binf)
    assert _entradas(projeto) == antes + 1, r.stderr


@precisa_de_git
def test_nao_rastreado_antigo_nao_registra_sessao_de_leitura(projeto: Path, tmp_path: Path):
    """O outro lado: sujeira que já estava lá na sessão anterior não é desta sessão."""
    _repo_com_base(projeto)
    (projeto / "lixo.tmp").write_text("x\n", encoding="utf-8")
    binf, _ = _claude_falso(tmp_path)
    tr = _transcript(tmp_path / "t1", [("Bash", {"command": "ls"}, False)])
    _rodar(projeto, _evento(projeto, tr), binf)
    antes = _entradas(projeto)
    tr2 = _transcript(tmp_path / "t2", [("Bash", {"command": "ls -la"}, False)])
    r, _ = _rodar(projeto, _evento(projeto, tr2), binf)
    assert _entradas(projeto) == antes, r.stderr


# --------------------------------------------------------------------------- #
# Revisão do PR #19, item 4: a primeira sessão depois do autoUpdate
# --------------------------------------------------------------------------- #


def _com_timestamp(transcript: Path) -> Path:
    """O transcript real tem `timestamp` em cada linha: é daí que sai o início da sessão."""
    import datetime as dt

    agora = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    linhas = [json.loads(x) for x in transcript.read_text(encoding="utf-8").splitlines() if x]
    for linha in linhas:
        linha["timestamp"] = agora
    transcript.write_text("\n".join(json.dumps(x) for x in linhas) + "\n", encoding="utf-8")
    return transcript


@precisa_de_git
def test_sessao_de_leitura_com_marca_da_versao_anterior_nao_grava(projeto: Path, tmp_path: Path):
    """Depois do autoUpdate, a marca no temp é da versão anterior: hash só do `git diff HEAD`.

    A versão do PR #19 pôs os não rastreados no hash, então a primeira sessão só de leitura
    via hash diferente e gravava uma entrada de piso sem fato nenhum — irreversível no
    diário append-only. Sujeira e arquivo novo de ANTES da sessão não são desta sessão.
    """
    import hashlib
    import os
    import subprocess
    import time

    from harness_memoria.hooks import _comum as C

    _repo_com_base(projeto)
    (projeto / "CLAUDE.md").write_text("# mudado numa sessão antiga\n", encoding="utf-8")
    velho = projeto / "rascunho-antigo.md"
    velho.write_text("x\n", encoding="utf-8")
    uma_hora = time.time() - 3600
    os.utime(velho, (uma_hora, uma_hora))
    diff = subprocess.run(
        ["git", "-C", str(projeto), "diff", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
        # A mesma decodificação do hook: no Windows o padrão é a codepage, e o CLAUDE.md
        # tem acento — o hash da marca "antiga" sairia diferente do que o hook calcula.
        encoding="utf-8",
        errors="replace",
    ).stdout
    h = hashlib.sha256(diff.encode("utf-8", "replace")).hexdigest()[:16]
    (C.pasta_estado(projeto) / "diffstat_visto.txt").write_text(
        f"diff-sha256:{h}\n CLAUDE.md | 2 +-\n", encoding="utf-8"
    )
    binf, _ = _claude_falso(tmp_path)
    antes = _entradas(projeto)
    tr = _com_timestamp(_transcript(tmp_path / "t", [("Read", {"file_path": "README.md"}, False)]))
    r, _ = _rodar(projeto, _evento(projeto, tr), binf)
    assert r.returncode == 0, r.stderr
    assert _entradas(projeto) == antes, r.stderr


@precisa_de_git
def test_arquivo_novo_criado_durante_a_sessao_conta_mesmo_sem_marca(projeto: Path, tmp_path: Path):
    """Sem marca (temp limpo), o arquivo criado depois do início da sessão é fato desta sessão;
    o ignorado pelo `.gitignore` não conta."""
    _repo_com_base(projeto)
    binf, _ = _claude_falso(tmp_path)
    tr = _com_timestamp(_transcript(tmp_path / "t", [("Bash", {"command": "python g.py"}, False)]))
    (projeto / ".gitignore").write_text("build/\n", encoding="utf-8")
    (projeto / "build").mkdir()
    (projeto / "build" / "lixo.o").write_text("x\n", encoding="utf-8")
    antes = _entradas(projeto)
    r, _ = _rodar(projeto, _evento(projeto, tr), binf)
    assert _entradas(projeto) == antes + 1, r.stderr
    texto = _mes(projeto).read_text(encoding="utf-8")
    assert ".gitignore" in texto
    assert "lixo.o" not in texto

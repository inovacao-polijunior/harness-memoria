"""Como o hook acha o interpretador (ADR-0015).

O `hooks.json` roda cada hook pela forma shell e procura `py`, `python3` e `python`, nessa
ordem. Estes testes executam o comando exatamente como está no `hooks.json`, por `sh -c`,
com um PATH montado à mão:

- só `python3` no PATH (o macOS padrão, onde `python` não existe): o hook tem de rodar de
  verdade, e a guarda tem de negar a escrita em `.env`;
- nenhum Python no PATH: o SessionStart avisa num projeto com harness e fica calado fora
  dele, e nenhum hook sai com erro.

No Windows quem roda a forma shell é o Git Bash; o CI do Windows não tem `sh` garantido no
PATH, então estes testes rodam só em macOS e Linux.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
HOOKS = json.loads((RAIZ / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="forma shell roda no Git Bash")


def _comando(evento: str) -> str:
    (entrada,) = HOOKS[evento]
    (h,) = entrada["hooks"]
    assert h.get("shell") == "bash"
    return h["command"]


def _bin_com(tmp_path: Path, nomes: list[str]) -> Path:
    pasta = tmp_path / "bin"
    pasta.mkdir()
    for nome in nomes:
        (pasta / nome).symlink_to(sys.executable)
    return pasta


def _rodar(comando: str, path: Path, projeto: Path, entrada: dict) -> subprocess.CompletedProcess:
    env = {
        "PATH": str(path),
        "CLAUDE_PLUGIN_ROOT": str(RAIZ),
        "CLAUDE_PROJECT_DIR": str(projeto),
        "HOME": str(projeto),
    }
    if "SYSTEMROOT" in os.environ:
        env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    return subprocess.run(
        ["/bin/sh", "-c", comando],
        input=json.dumps(entrada),
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=projeto,
        env=env,
        timeout=60,
    )


@pytest.fixture
def projeto_com_harness(tmp_path: Path) -> Path:
    proj = tmp_path / "proj"
    (proj / ".claude").mkdir(parents=True)
    (proj / ".claude" / "harness.json").write_text("{}\n", encoding="utf-8")
    (proj / "CLAUDE.md").write_text("# Projeto\n", encoding="utf-8")
    return proj


def test_so_python3_no_path_a_guarda_roda_e_nega_env(tmp_path: Path, projeto_com_harness: Path):
    entrada = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Write",
        "tool_input": {"file_path": str(projeto_com_harness / ".env"), "content": "X=1\n"},
        "cwd": str(projeto_com_harness),
    }
    r = _rodar(
        _comando("PreToolUse"), _bin_com(tmp_path, ["python3"]), projeto_com_harness, entrada
    )
    assert r.returncode == 0, r.stderr
    saida = json.loads(r.stdout)
    assert saida["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_sem_python_o_session_start_avisa_no_projeto_com_harness(
    tmp_path: Path, projeto_com_harness: Path
):
    vazio = tmp_path / "vazio"
    vazio.mkdir()
    entrada = {
        "hook_event_name": "SessionStart",
        "source": "startup",
        "cwd": str(projeto_com_harness),
    }
    r = _rodar(_comando("SessionStart"), vazio, projeto_com_harness, entrada)
    assert r.returncode == 0, r.stderr
    assert "nenhum Python 3 no PATH" in r.stdout


def test_sem_python_fora_de_projeto_com_harness_nada_aparece(tmp_path: Path):
    vazio = tmp_path / "vazio"
    vazio.mkdir()
    outro = tmp_path / "outro"
    outro.mkdir()
    entrada = {"hook_event_name": "SessionStart", "source": "startup", "cwd": str(outro)}
    r = _rodar(_comando("SessionStart"), vazio, outro, entrada)
    assert r.returncode == 0
    assert r.stdout == ""


@pytest.mark.parametrize("evento", sorted(set(HOOKS) - {"SessionStart"}))
def test_sem_python_os_outros_hooks_saem_zero_e_calados(
    tmp_path: Path, projeto_com_harness: Path, evento: str
):
    vazio = tmp_path / "vazio"
    vazio.mkdir()
    r = _rodar(_comando(evento), vazio, projeto_com_harness, {"hook_event_name": evento})
    assert (r.returncode, r.stdout) == (0, "")

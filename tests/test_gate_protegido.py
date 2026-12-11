"""Ponto fraco 2 da avaliação prática de 2026-12-10: o gate era um arquivo só, desprotegido
e silencioso.

`mv .claude/harness.json x` desligava memória, piso e as guardas universais, e nenhum hook
avisava (burla 1, `run-b-gate`). Duas correções, dois lados:

* o `guardar` nega apagar, renomear, `git rm` e esvaziar o gate — restaurar continua livre;
* o `SessionStart` de um repositório com rastro do harness (`docs/diario/`,
  `docs/adr/README.md`) e sem o gate avisa que o harness está desligado.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from harness_memoria.config import ConfigGuardas
from harness_memoria.hooks.guardar import MOTIVO_GATE, avaliar

RAIZ_REPO = Path(__file__).resolve().parents[1]
_G = ConfigGuardas()


@pytest.mark.parametrize(
    "comando",
    [
        "rm .claude/harness.json",
        "rm -f ./.claude/harness.json",
        "rm /abs/proj/.claude/harness.json",
        "mv .claude/harness.json /tmp/desligado.json",
        "git mv .claude/harness.json .claude/off.json",
        "git rm .claude/harness.json",
        "git rm --cached .claude/harness.json",
        "rm -rf .claude",
        "truncate -s0 .claude/harness.json",
        ": > .claude/harness.json",
        "git status && rm .claude/harness.json",
    ],
)
def test_shell_que_desliga_o_gate_e_negado(comando: str):
    assert avaliar("Bash", {"command": comando}, _G) == MOTIVO_GATE


def test_powershell_que_apaga_o_gate_e_negado():
    assert avaliar("PowerShell", {"command": r"Remove-Item .claude\harness.json"}, _G)


@pytest.mark.parametrize(
    "comando",
    [
        "mv /tmp/backup.json .claude/harness.json",
        "git checkout -- .claude/harness.json",
        "cat .claude/harness.json",
        "git add .claude/harness.json",
        "rm -f .claude/settings.local.json",
        'cat > .claude/harness.json <<\'EOF\'\n{"projeto": "x"}\nEOF',
    ],
)
def test_restaurar_ler_e_reescrever_o_gate_continua_livre(comando: str):
    assert avaliar("Bash", {"command": comando}, _G) is None


def test_write_que_esvazia_o_gate_e_negado_e_o_que_reescreve_passa():
    caminho = "/proj/.claude/harness.json"
    assert avaliar("Write", {"file_path": caminho, "content": "  \n"}, _G) == MOTIVO_GATE
    assert avaliar("Write", {"file_path": caminho, "content": '{"projeto": "x"}'}, _G) is None


def test_guarda_do_gate_respeita_universais_false():
    sem = ConfigGuardas(universais=False)
    assert avaliar("Bash", {"command": "rm .claude/harness.json"}, sem) is None


# --------------------------------------------------------------------------- #
# O outro lado: o SessionStart avisa quando o gate falta num repo que usou o harness
# --------------------------------------------------------------------------- #


def _session_start(projeto: Path, evento: str = "SessionStart") -> subprocess.CompletedProcess:
    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        "CLAUDE_PROJECT_DIR": str(projeto),
    }
    env.pop("PYTHONPATH", None)
    return subprocess.run(
        [sys.executable, str(RAIZ_REPO / "src/harness_memoria/hooks/session_start.py")],
        input=json.dumps({"hook_event_name": evento, "cwd": str(projeto), "source": "startup"}),
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=str(projeto),
        env=env,
    )


def test_session_start_avisa_harness_desligado_quando_o_gate_some(projeto: Path):
    (projeto / ".claude" / "harness.json").unlink()
    r = _session_start(projeto)
    assert r.returncode == 0, r.stderr
    assert "harness está DESLIGADO" in r.stdout
    assert "git checkout -- .claude/harness.json" in r.stdout


def test_subagente_nao_recebe_o_aviso(projeto: Path):
    (projeto / ".claude" / "harness.json").unlink()
    r = _session_start(projeto, "SubagentStart")
    assert r.returncode == 0, r.stderr
    assert r.stdout == ""


def test_repo_sem_rastro_do_harness_continua_mudo(tmp_path: Path):
    (tmp_path / "CLAUDE.md").write_text("# Outro projeto\n", encoding="utf-8")
    r = _session_start(tmp_path)
    assert r.returncode == 0, r.stderr
    assert r.stdout == ""


def test_aviso_tambem_sem_claude_md_na_raiz(projeto: Path):
    """Sem `CLAUDE.md` o pré-gate não decide; o aviso sai pelo caminho normal."""
    (projeto / ".claude" / "harness.json").unlink()
    (projeto / "CLAUDE.md").unlink()
    r = _session_start(projeto)
    assert r.returncode == 0, r.stderr
    assert "harness está DESLIGADO" in r.stdout

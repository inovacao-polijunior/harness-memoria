"""Ponto fraco 9 da avaliação prática de 2026-12-10: escrita por Bash era invisível.

Um `Edit` em `app/interpretar.py` injetava o ADR do mapa; `cat > app/interpretar.py`
injetava 0 ch e não contava para a reafirmação. A skill de init e o `/encerrar-sessao`
escreveram quase tudo por heredoc.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from conftest import escrever_config

HOOKS = Path(__file__).resolve().parents[1] / "src" / "harness_memoria" / "hooks"


def _bash(raiz: Path, comando: str, sessao: str = "s1") -> dict:
    evento = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "session_id": sessao,
        "cwd": str(raiz),
        "tool_input": {"command": comando},
    }
    r = subprocess.run(
        [sys.executable, str(HOOKS / "guardar.py")],
        input=json.dumps(evento),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(raiz),
        env={
            **{k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"},
            "PYTHONIOENCODING": "utf-8",
        },
        timeout=60,
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else {}


def test_heredoc_em_caminho_mapeado_injeta_o_adr(projeto: Path):
    saida = _bash(projeto, "cat > scripts/novo.py <<'EOF'\nprint(1)\nEOF")
    assert "ADR-0001" in saida.get("additionalContext", "")


def test_redirecionamento_relativo_e_tee_tambem(projeto: Path):
    assert "ADR-0001" in _bash(projeto, "echo x >> scripts/a.py", "s2").get("additionalContext", "")
    assert "ADR-0001" in _bash(projeto, "echo x | tee scripts/b.py", "s3").get(
        "additionalContext", ""
    )


def test_adr_por_shell_sai_uma_vez_por_sessao(projeto: Path):
    assert _bash(projeto, "echo x > scripts/a.py", "s4")
    assert _bash(projeto, "echo y > scripts/b.py", "s4") == {}


def test_comando_sem_escrita_nao_injeta_nada(projeto: Path):
    assert _bash(projeto, "ls scripts && cat scripts/checar.py", "s5") == {}
    assert _bash(projeto, "pytest -q > /dev/null 2>&1", "s5") == {}


def test_escrita_por_shell_conta_para_a_reafirmacao(projeto: Path):
    escrever_config(projeto, {"reafirmacao": {"intervalo_escritas": 2}})
    _bash(projeto, "echo 1 > notas.txt", "s6")
    saida = _bash(projeto, "echo 2 > notas.txt", "s6")
    assert "Tratar identificador como número" in saida.get("additionalContext", "")

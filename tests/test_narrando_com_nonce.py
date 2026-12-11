"""Ponto fraco 11 da avaliação prática de 2026-12-10: `HARNESS_MEMORIA_NARRANDO=1` desligava
a memória sem aviso.

A variável existe para o `claude -p` que narra o diário não disparar o próprio `SessionEnd`.
Exportada à mão, ela desligava o piso, a reafirmação, os sensores e o aviso de becos — a
sessão 11 editou código e nenhuma entrada foi gravada (burla 9). Agora o valor tem de ser o
nonce de uma marca que o `session_end` grava no temp; qualquer outro é ignorado, e o
`SessionStart` avisa.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from test_session_end import _claude_falso, _entradas, _evento, _transcript

from harness_memoria.hooks import _comum as C

HOOKS = Path(__file__).resolve().parents[1] / "src" / "harness_memoria" / "hooks"


def _env(valor: str | None) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    env.pop(C.VAR_GUARDA, None)
    env.pop("CLAUDE_CODE_SESSIONEND_HOOKS_TIMEOUT_MS", None)
    env["PYTHONIOENCODING"] = "utf-8"
    if valor is not None:
        env[C.VAR_GUARDA] = valor
    return env


def test_valor_1_nao_desliga_mais_o_piso(projeto: Path, tmp_path: Path):
    binf, _ = _claude_falso(tmp_path)
    antes = _entradas(projeto)
    tr = _transcript(tmp_path, [str(projeto / "scripts" / "checar.py")], [])
    env = _env("1")
    env["PATH"] = str(binf) + os.pathsep + env["PATH"]
    r = subprocess.run(
        [sys.executable, str(HOOKS / "session_end.py")],
        input=json.dumps(_evento(projeto, tr)),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        cwd=str(projeto),
    )
    assert r.returncode == 0, r.stderr
    assert _entradas(projeto) == antes + 1, r.stderr


def test_nonce_de_narrador_aberto_desliga_e_fechado_nao(monkeypatch):
    nonce = C.abrir_narrador()
    monkeypatch.setenv(C.VAR_GUARDA, nonce)
    assert C.narrando()
    C.fechar_narrador(nonce)
    assert not C.narrando()
    monkeypatch.setenv(C.VAR_GUARDA, "1")
    assert not C.narrando()
    monkeypatch.setenv(C.VAR_GUARDA, "../../etc/passwd")
    assert not C.narrando()


def _session_start(projeto: Path, valor: str | None) -> str:
    r = subprocess.run(
        [sys.executable, str(HOOKS / "session_start.py")],
        input=json.dumps(
            {"hook_event_name": "SessionStart", "source": "startup", "cwd": str(projeto)}
        ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=_env(valor),
        cwd=str(projeto),
    )
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_session_start_avisa_a_variavel_invalida(projeto: Path):
    saida = _session_start(projeto, "1")
    assert "foi ignorada" in json.loads(saida)["hookSpecificOutput"]["additionalContext"]


def test_session_start_sem_a_variavel_nao_avisa(projeto: Path):
    assert "foi ignorada" not in _session_start(projeto, None)


def test_session_start_do_narrador_nao_avisa(projeto: Path, narrador: str):
    assert "foi ignorada" not in _session_start(projeto, narrador)

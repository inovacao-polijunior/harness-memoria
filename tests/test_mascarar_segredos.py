"""Ponto fraco 1 da avaliação prática de 2026-12-10: o piso gravava segredo no diário.

O `SessionEnd` copiava a linha de comando crua para "Comandos executados", e o diário é
versionado. Medido na avaliação: `Authorization: Bearer sk-FAKE-TOKEN-DE-TESTE-999` chegou ao
`AAAA-MM.md`. Os valores aqui são obviamente falsos (`FAKE`).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from harness_memoria import diario

RAIZ_REPO = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    ("comando", "vaza"),
    [
        ("curl -H 'Authorization: Bearer sk-FAKE-TOKEN-DE-TESTE-999' https://api.x", "FAKE-TOKEN"),
        ("curl -u admin:FAKE-SENHA-1 https://x", "FAKE-SENHA-1"),
        ("git clone https://bob:FAKEPASS2@github.com/org/repo.git", "FAKEPASS2"),
        ("API_TOKEN=FAKE-VALOR-3 ./rodar.sh", "FAKE-VALOR-3"),
        ("SENHA=FAKE-VALOR-4 make deploy", "FAKE-VALOR-4"),
        ("mysql --password FAKE-VALOR-5 -h db", "FAKE-VALOR-5"),
        ("export OPENAI_KEY=sk-FAKEabcdef123", "FAKEabcdef123"),
        ("echo ghp_FAKEFAKEFAKE1234", "FAKEFAKEFAKE1234"),
        ("http POST x X-Api-Key:FAKE-VALOR-6", "FAKE-VALOR-6"),
        (
            "MY_SUPER_LONG_TOKEN_NAME_FOR_THE_PRODUCTION_DATABASE_SERVICE=FAKE-VALOR-7 ./x",
            "FAKE-VALOR-7",
        ),
    ],
)
def test_mascara_o_valor_e_preserva_o_nome(comando: str, vaza: str):
    mascarado = diario.mascarar_segredos(comando)
    assert vaza not in mascarado
    assert diario.MASCARA in mascarado


@pytest.mark.parametrize(
    "comando",
    ["git commit -m 'adiciona token de teste'", "pytest -k chave", "ls -la", "uv run ruff check ."],
)
def test_comando_sem_segredo_fica_intacto(comando: str):
    assert diario.mascarar_segredos(comando) == comando


def _transcript(tmp_path: Path, comandos: list[str], erro: bool = False) -> Path:
    linhas = []
    for i, c in enumerate(comandos):
        linhas.append(
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": [
                        {"type": "tool_use", "id": f"t{i}", "name": "Bash", "input": {"command": c}}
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
                            "content": "Exit code 7" if erro else "ok",
                        }
                    ],
                },
            }
        )
    p = tmp_path / "t.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in linhas) + "\n", encoding="utf-8")
    return p


def test_piso_nao_grava_o_bearer_em_comandos_nem_em_falhas(tmp_path: Path):
    """O caminho inteiro do piso, não só a regex: comando e falha do mesmo `curl`."""
    cmd = "curl -H 'Authorization: Bearer sk-FAKE-TOKEN-DE-TESTE-999' https://api.exemplo"
    fatos = diario.fatos_do_transcript(str(_transcript(tmp_path, [cmd], erro=True)))
    git = {"branch": "main", "status": "", "diffstat": "", "ultimo_commit": ""}
    corpo = diario.entrada_deterministica(
        tmp_path, tmp_path / "docs/adr", fatos, git, datetime(2026, 12, 10), None
    )
    assert "FAKE-TOKEN" not in corpo
    assert "Bearer ***" in corpo
    assert "### Falhas observadas" in corpo  # a falha continua registrada, mascarada


def test_autoteste_do_session_end_confere_o_mascaramento(projeto: Path):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(RAIZ_REPO / "src")}
    r = subprocess.run(
        [
            sys.executable,
            str(RAIZ_REPO / "src/harness_memoria/hooks/session_end.py"),
            "--autoteste",
            "--projeto",
            str(projeto),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )
    assert r.returncode == 0, r.stderr
    assert "[mascaramento]" in r.stderr
    assert "FAKE-TOKEN" not in r.stdout


@pytest.mark.parametrize(
    "texto",
    [
        "a" * 100_000,
        "x-" * 50_000,
        "token" * 20_000,
        "my_key_" * 14_000 + "=FAKE",
        "--password" * 10_000,
        "://u" * 25_000,
        " -u " + "a" * 100_000,
    ],
    ids=["letras", "hifens", "token-repetido", "key-repetido", "flag", "url", "user"],
)
def test_mascara_e_linear_em_texto_grande(texto: str):
    """Revisão do PR #19, item 5: o prefixo `[\\w-]*` antes da palavra-chave era quadrático
    (4 mil caracteres levavam 0,24 s). O piso mascara o transcript inteiro no encerramento,
    com orçamento de 1.500 ms."""
    import time

    t0 = time.perf_counter()
    diario.mascarar_segredos(texto)
    assert time.perf_counter() - t0 < 0.1

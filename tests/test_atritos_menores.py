"""Ponto fraco 12 da avaliação prática de 2026-12-10: os atritos menores.

(a) ADR criado `proposed` pelo init e entrada do diário com "ADR-0002 (proposed)" que fica
    velha e é reinjetada depois do aceite;
(b) template com `sub_bloco: **NUNCA**`, que emudece a reafirmação no estilo numerado;
(c) formatador `ruff` configurado sem estar instalado.
(O quarto atrito, `uvx` sem versão fixada, está em `tests/test_rede_de_commit.py`.)
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from harness_memoria.auditar import Contexto, rodar
from harness_memoria.config import carregar, invioaveis
from harness_memoria.hooks import session_start

RAIZ = Path(__file__).resolve().parents[1]
TEMPLATE = RAIZ / "template"


def _auditar(raiz: Path) -> Contexto:
    cfg = carregar(raiz)
    assert cfg is not None
    ctx = Contexto(raiz=raiz, cfg=cfg)
    rodar(ctx)
    return ctx


# (a) status velho do ADR na entrada reinjetada -------------------------------------------


def test_entrada_reinjetada_mostra_o_status_atual_do_adr(projeto: Path):
    mes = datetime.now().strftime("%Y-%m")
    diario = projeto / "docs" / "diario" / f"{mes}.md"
    diario.write_text(
        diario.read_text(encoding="utf-8")
        + f"\n## {mes}-02 — Decisão\n\n**Estado:** concluído\n**ADRs:** ADR-0001 (proposed)\n\n"
        "### O que foi feito\n\n- escolhi X\n\n### Aberto / Próximo passo\n\nNada aberto.\n",
        encoding="utf-8",
    )
    cfg = carregar(projeto)
    bloco = session_start.montar(projeto, cfg, "startup")
    assert "ADR-0001 (accepted; a entrada dizia proposed)" in bloco
    assert "ADR-0001 (proposed)" not in bloco


def test_skill_de_encerramento_manda_nao_escrever_status():
    texto = (RAIZ / "skills/encerrar-sessao/SKILL.md").read_text(encoding="utf-8")
    assert "ADR pelo número, sem status" in texto


# (a) ADR-0001 do init nasce implemented e passa na auditoria -----------------------------


# No Windows do CI, o `bash` do PATH é o do WSL e não entende o caminho `D:\\...`; o
# consumidor montado a partir do template já roda no job `autotestes` (Linux).
@pytest.mark.skipif(
    os.name == "nt" or shutil.which("bash") is None,
    reason="consumidor.sh precisa de bash POSIX",
)
def test_adr_de_adocao_do_init_passa_na_auditoria(tmp_path: Path):
    destino = tmp_path / "consumidor"
    subprocess.run(
        ["bash", str(RAIZ / "evals/_comum/consumidor.sh"), str(destino)],
        check=True,
        capture_output=True,
    )
    adr_dir = destino / "docs" / "adr"
    (adr_dir / "0001-exemplo.md").unlink()
    modelo = (TEMPLATE / "adocao/0001-adotar-o-harness-de-memoria.md").read_text(encoding="utf-8")
    assert re.search(r"^status: implemented$", modelo, re.MULTILINE)
    (adr_dir / "0001-adotar-o-harness-de-memoria.md").write_text(
        modelo.replace("data: AAAA-MM-DD", "data: 2026-12-10"), encoding="utf-8"
    )
    indice = adr_dir / "README.md"
    indice.write_text(
        indice.read_text(encoding="utf-8").replace(
            "| [0001](0001-exemplo.md) | {problema + solução} | proposed |",
            "| [0001](0001-adotar-o-harness-de-memoria.md) | Adotar o harness | implemented |",
        ),
        encoding="utf-8",
    )
    ctx = _auditar(destino)
    assert ctx.falhas == []


# (b) sub_bloco do template ---------------------------------------------------------------

CLAUDE_NUMERADO = """\
# Projeto

## Regras invioláveis

1. **Nunca grave telefone de paciente em log.** O log vai para terceiros.
2. **Nunca escreva no banco de produção.** Use o de homologação.

## Memória

- [diário](docs/diario/{mes}.md)
"""


def test_template_nao_traz_sub_bloco_nem_formatador():
    cfg = json.loads((TEMPLATE / "harness.json").read_text(encoding="utf-8"))
    assert "sub_bloco" not in cfg.get("reafirmacao", {})
    assert "formatadores" not in cfg


def test_template_com_claude_md_numerado_reafirma(projeto: Path):
    mes = datetime.now().strftime("%Y-%m")
    (projeto / "CLAUDE.md").write_text(CLAUDE_NUMERADO.replace("{mes}", mes), encoding="utf-8")
    (projeto / ".claude" / "harness.json").write_text(
        (TEMPLATE / "harness.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    cfg = carregar(projeto)
    assert invioaveis(projeto, cfg.reafirmacao) == [
        "Nunca grave telefone de paciente em log.",
        "Nunca escreva no banco de produção.",
    ]


def test_sub_bloco_que_nao_existe_reprova_com_o_remedio(projeto: Path):
    mes = datetime.now().strftime("%Y-%m")
    (projeto / "CLAUDE.md").write_text(CLAUDE_NUMERADO.replace("{mes}", mes), encoding="utf-8")
    (projeto / ".claude" / "harness.json").write_text(
        json.dumps({"reafirmacao": {"sub_bloco": "**NUNCA**"}}), encoding="utf-8"
    )
    falhas = [f for f in _auditar(projeto).falhas if "sub-bloco" in f]
    assert falhas and "Remova `reafirmacao.sub_bloco`" in falhas[0]


# (c) formatador só se o binário existir --------------------------------------------------


def test_harness_init_manda_conferir_o_binario_do_formatador():
    texto = (RAIZ / "skills/harness-init/SKILL.md").read_text(encoding="utf-8")
    assert "só se o binário" in texto and "command -v" in texto

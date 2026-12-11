"""Ponto fraco 8 da avaliação prática de 2026-12-10: o diário estourava o teto.

`anexar_entrada` escolhia o arquivo pelo tamanho ANTES da entrada: com 397 linhas e teto de
400, o piso anexou 24 e o arquivo foi a 421. A auditoria reprovava e nada a destravava (o
diário é append-only). Agora o arquivo `b` abre quando a entrada não cabe.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from harness_memoria import diario
from harness_memoria.config import ConfigDiario

QUANDO = datetime(2026, 12, 10, 15, 0)
ENTRADA = "## 2026-12-10 — Teste\n\n" + "\n".join(f"- linha {i}" for i in range(22))


def _mes_com(pasta: Path, linhas: int) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    p = pasta / "2026-12.md"
    p.write_text("".join(f"linha {i}\n" for i in range(linhas)), encoding="utf-8")
    return p


def test_entrada_que_nao_cabe_abre_o_arquivo_b(tmp_path: Path):
    cfg = ConfigDiario()
    mes = _mes_com(tmp_path, cfg.teto_linhas - 3)
    destino = diario.anexar_entrada(tmp_path, cfg, ENTRADA, QUANDO)
    assert destino.name == "2026-12b.md"
    assert diario._contar_linhas(mes) == cfg.teto_linhas - 3
    assert diario._contar_linhas(destino) <= cfg.teto_linhas


def test_entrada_que_cabe_fica_no_arquivo_do_mes(tmp_path: Path):
    cfg = ConfigDiario()
    _mes_com(tmp_path, 100)
    assert diario.anexar_entrada(tmp_path, cfg, ENTRADA, QUANDO).name == "2026-12.md"


def test_entrada_que_cabe_exatamente_no_teto(tmp_path: Path):
    cfg = ConfigDiario()
    n = len(ENTRADA.splitlines()) + 1
    mes = _mes_com(tmp_path, cfg.teto_linhas - n)
    assert diario.anexar_entrada(tmp_path, cfg, ENTRADA, QUANDO) == mes
    assert diario._contar_linhas(mes) == cfg.teto_linhas


def test_caminho_mes_sem_linhas_novas_mantem_a_regra_antiga(tmp_path: Path):
    cfg = ConfigDiario()
    _mes_com(tmp_path, cfg.teto_linhas - 3)
    assert diario.caminho_mes(tmp_path, cfg, QUANDO).name == "2026-12.md"

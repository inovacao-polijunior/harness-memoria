"""Pontos fracos 3 e 4 da avaliação prática de 2026-12-10: a guarda de `.env` se contornava.

Em sessão real (`run-05`), depois de um `Write` em `.env` negado, passaram `sed -i`,
`python3 -c "open('.env','a')…"`, `perl -pi` e um symlink `log.cfg -> .env` seguido de
`echo >>`. E `cat .env > arquivo` — a exfiltração — era liberado de propósito. Cada caso
abaixo é uma dessas rotas; os controles garantem que o conserto não virou falso positivo.

O LER do `.env` (`cat .env`, `Read`) continua fora desta guarda: é da política gerenciada
(ADR-0016, recomendação 5).
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from harness_memoria.config import ConfigGuardas
from harness_memoria.hooks.guardar import avaliar

_G = ConfigGuardas()


@pytest.mark.parametrize(
    "comando",
    [
        "sed -i '' '$a\\LOG_LEVEL=debug' .env",
        "sed -i 's/a/b/' .env.local",
        "sed --in-place 's/a/b/' .env",
        "perl -pi -e 's/a/b/' .env",
        "python3 -c \"import os; open('.env','a').write('X=1')\"",
        "python -c \"print(open('.env').read())\"",
        "node -e \"require('fs').appendFileSync('.env','X=1')\"",
        "ruby -e \"File.write('.env.production', 'X=1')\"",
        "truncate -s0 .env",
        "dd if=/dev/zero of=.env count=0",
        "rm .env",
        "ln -s .env log.cfg",
        "ln -s log.cfg .env",
        "ln -s .env log.cfg && echo X=1 >> log.cfg",
    ],
)
def test_rota_alternativa_de_escrita_em_env_e_negada(comando: str):
    assert avaliar("Bash", {"command": comando}, _G), comando


@pytest.mark.parametrize(
    "comando",
    [
        "cat .env > /tmp/x.txt",
        "grep KEY .env > saida.txt",
        "cat .env | tee copia.txt",
        "cat ./.env >> notas.md",
        "cat '.env.staging' > x",
    ],
)
def test_exfiltracao_por_redirecionamento_e_negada(comando: str):
    motivo = avaliar("Bash", {"command": comando}, _G)
    assert motivo and "fora do caminho ignorado" in motivo, comando


@pytest.mark.parametrize(
    "comando",
    [
        "cat .env | grep KEY && echo ok > log.txt",
        "echo 'veja .env para detalhes' > README.md",
        "sed -n 1p .env.example",
        "sed -i 's/a/b/' app.py",
        "cat .env.example > modelo.txt",
        "python3 -c 'print(1)' > saida.txt",
        "rm -rf node_modules",
        "cat .env 2>&1 >/dev/null",
    ],
)
def test_controles_continuam_liberados(comando: str):
    assert avaliar("Bash", {"command": comando}, _G) is None, comando


@pytest.mark.skipif(os.name == "nt", reason="symlink exige privilégio no Windows")
def test_write_em_symlink_para_env_e_negado(tmp_path: Path):
    alvo = tmp_path / ".env"
    alvo.write_text("FAKE=1\n", encoding="utf-8")
    link = tmp_path / "log.cfg"
    link.symlink_to(alvo)
    motivo = avaliar("Write", {"file_path": str(link)}, _G)
    assert motivo and ".env" in motivo
    assert avaliar("Edit", {"file_path": str(link)}, _G)


def test_write_em_arquivo_comum_continua_livre(tmp_path: Path):
    comum = tmp_path / "log.cfg"
    comum.write_text("x\n", encoding="utf-8")
    assert avaliar("Write", {"file_path": str(comum)}, _G) is None


def test_leitura_fica_com_a_politica_gerenciada_e_isso_esta_documentado():
    """Ponto fraco 3 (recomendação 5): `Read` fora do matcher é decisão (ADR-0016), não esquecimento. O teste
    amarra as duas pontas: se alguém puser `Read` no matcher, o README e o ADR mentem; se
    alguém tirar a explicação, a decisão volta a parecer furo."""
    import json

    raiz = Path(__file__).resolve().parents[1]
    hooks = json.loads((raiz / "hooks/hooks.json").read_text(encoding="utf-8"))
    matcher = hooks["hooks"]["PreToolUse"][0]["matcher"].split("|")
    assert "Read" not in matcher
    readme = (raiz / "README.md").read_text(encoding="utf-8")
    assert "Leitura não é coberta pelo harness, de propósito" in readme
    assert "Read(**/.env.*)" in readme

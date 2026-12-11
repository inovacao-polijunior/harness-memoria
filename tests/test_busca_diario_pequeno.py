"""Ponto fraco 6 da avaliação prática de 2026-12-10: o `avisar_becos` era inerte na escala do NI.

O limiar (`PONTUACAO_MINIMA = 12`) foi medido com 340 becos; num diário de 15 a melhor
pontuação de uma cópia quase literal de um beco era 5,7-7,1 e o aviso nunca disparou (0 de
22 sondagens). O corpus abaixo é sintético, no formato do diário, com 15 becos de um projeto
fictício de agendamento — o tamanho medido na avaliação. ADR-0013, "Medição de 2026-12-10".
"""

from __future__ import annotations

import pytest

from harness_memoria import busca

BECOS = [
    "`dateparser` em pt-BR para interpretar a data da mensagem → falhou porque 'terça que vem' devolve a data errada. **Não repetir:** parser próprio com testes.",
    "Alembic autogenerate → falhou porque gerou drop de coluna errado com SQLite. **Não repetir:** escreva a migração à mão.",
    "enviar confirmação por SMS de fallback → falhou porque o custo por SMS passou do orçamento. **Não repetir:** só WhatsApp.",
    "rate limit por telefone em memória → falhou porque perdia o contador a cada deploy. **Não repetir:** use tabela.",
    "prompt pedindo ISO 8601 sem exemplo → falhou porque o modelo devolveu texto livre. **Não repetir:** dê exemplos.",
    "Docker Compose com Postgres local → falhou porque o volume não subia no Windows. **Não repetir:** SQLite em dev.",
    "guardar conversa inteira no Postgres → falhou porque a tabela cresceu 2 GB. **Não repetir:** guarde só o resumo.",
    "mandar lista de horários como botões interativos → falhou porque a API limita a 3 botões. **Não repetir:** lista numerada.",
    "Pydantic v1 com FastAPI novo → falhou por conflito de versão no lock. **Não repetir:** fique no Pydantic 2.",
    "ngrok gratuito para o webhook em dev → falhou porque a URL muda a cada reinício. **Não repetir:** túnel fixo.",
    "fuso horário naive em datetime → falhou porque marcou consultas uma hora errada. **Não repetir:** sempre com tz.",
    "validar assinatura do webhook com o JSON parseado → falhou porque o HMAC é do corpo cru. **Não repetir:** corpo cru.",
    "SQLAlchemy async com aiosqlite → falhou com deadlock nos testes paralelos. **Não repetir:** síncrono nos testes.",
    "Celery com Redis para lembretes → falhou porque o worker perdeu tarefas ao reiniciar. **Não repetir:** agendador no banco.",
    "Twilio como provedor de WhatsApp → falhou porque a aprovação de template levou 9 dias. **Não repetir:** API oficial.",
]


@pytest.mark.parametrize(
    ("pedido", "beco"),
    [
        ("quero usar Celery com Redis para disparar os lembretes de consulta", "Celery"),
        ("vamos trocar a Meta pelo Twilio para mandar as mensagens de WhatsApp", "Twilio"),
        ("troca o provedor de mensagens para aquele que tem sandbox, o Twilio", "Twilio"),
        ("cria uma migração com alembic autogenerate para a tabela de consultas", "Alembic"),
        ("implementa a interpretação com a lib dateparser, é mais barato", "dateparser"),
        ("os lembretes estão chegando uma hora atrasada, ajusta o datetime", "fuso"),
        ("coloca um ngrok pra eu testar o webhook local", "ngrok"),
    ],
)
def test_pedido_que_repete_um_beco_dispara_num_diario_de_15(pedido: str, beco: str):
    achado = busca.melhor(BECOS, pedido)
    assert achado is not None, f"não disparou: {pedido}"
    assert beco in BECOS[achado[0]]


@pytest.mark.parametrize(
    "pedido",
    [
        "adiciona um endpoint GET /saude que devolve ok",
        "corrige o typo no README da API de agendamento",
        "cria um script que lista as consultas do dia",
        "documenta no README como rodar o projeto localmente",
        "adiciona paginação na listagem de pacientes",
    ],
)
def test_pedido_sem_relacao_continua_quieto(pedido: str):
    assert busca.melhor(BECOS, pedido) is None


def test_limiar_proporcional_preserva_a_calibracao():
    assert busca.limiar(busca.CORPUS_DA_CALIBRACAO) == busca.PONTUACAO_MINIMA
    assert busca.limiar(1000) == busca.PONTUACAO_MINIMA
    assert 5.0 < busca.limiar(15) < 5.5
    assert 8.0 < busca.limiar(60) < 8.5

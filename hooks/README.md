# hooks

`hooks.json` não aceita comentário: o Claude Code registra uma chave desconhecida como erro
(`unknown key "$comment"`) e avisa na abertura da sessão que o plugin não carregou inteiro. A
explicação dos registros fica aqui.

Todo hook aqui é inerte num projeto sem `.claude/harness.json`: o gate está em config.carregar(), não neste arquivo. É o que permite habilitar o plugin no nível do usuário sem que ele crie `docs/diario/` em todo repositório que você abrir. Forma shell de propósito (ADR-0015): o hook procura o interpretador em `py` (Windows, antes do atalho falso da Microsoft Store), `python3` (macOS e Linux, onde `python` costuma não existir) e `python`. Sem nenhum, o SessionStart avisa num projeto com harness e os outros saem 0.

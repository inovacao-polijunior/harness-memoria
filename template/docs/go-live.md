# Checklist de go-live

Preencha um por go-live (primeira implantação de um cliente, ou mudança que muda o que o
cliente usa). Quem construiu preenche; o TL dá o aceite técnico no fim; só depois do aceite a
data de go-live vai para o card do ValidaNI.

**Cliente:** · **Data e horário:** · **Quem preencheu:** · **PR ou versão:**

| # | Item | Feito? | Evidência (link, comando, print) |
| - | ---- | ------ | -------------------------------- |
| 1 | Cliente avisado da data, do horário e do tempo fora do ar | | |
| 2 | Backup do banco feito, e a restauração testada pelo menos uma vez | | |
| 3 | Deploy pela esteira: `main` protegida, PR revisado, script com portão, nada feito à mão | | |
| 4 | Cliente aprovou em homologação, ou o pré-go-live foi feito | | |
| 5 | Chaves de produção só na AWS do NI, e nenhum dado de teste sobrando | | |
| 6 | Teste da fronteira de dados (o que pode sair para provedor de IA e o que não pode) passando | | |
| 7 | "Como reverter" escrito para cada mudança deste go-live | | |
| 8 | Primeira semana com leitura diária do uso real por quem construiu (quem lê, onde) | | |
| 9 | Integração nova ou armadilha nova de integração registrada na casa-ni (`/registrar-armadilha`, link do PR), ou "nenhuma" | | |

**Aceite técnico do TL:** nome, data e observações.

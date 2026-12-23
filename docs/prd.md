# PRD: conferência de tabelas de preço

Versão inicial, escrita a partir do enunciado do case. As metas e hipóteses precisam ser validadas no [discovery](discovery.md).

## Problema

Todo mês chegam tabelas de preço em PDF, cada fornecedor com um formato. Alguém lê, confere e digita os preços. É um trabalho demorado, e um erro pode virar venda com preço errado.

## Objetivo

Gerar uma planilha com produto, variação e preço, em que a pessoa só precise olhar o que ficou em dúvida.

## Quem usa

- **Quem confere e digita:** processa o PDF e resolve as dúvidas.
- **Compras:** confirma com o fornecedor os preços estranhos.
- **Comercial e lojas:** recebem o preço certo, no prazo certo.

## Requisitos

| # | O sistema deve | No protótipo |
|---|---|---|
| 1 | Ler PDF com texto e página escaneada | Sim |
| 2 | Gerar uma linha por combinação de produto e variação | Sim |
| 3 | Confirmar cada preço na posição certa do PDF | Sim |
| 4 | Aplicar errata, promoção com prazo e fim de linha, guardando o valor impresso | Sim |
| 5 | Alertar preço fora do padrão, sem corrigir sozinho | Sim |
| 6 | Mostrar a dúvida ao lado do PDF e registrar motivo e responsável | Sim |
| 7 | Impedir a aprovação com bloqueio aberto | Sim |
| 8 | Receber o PDF por e-mail | Próxima etapa |
| 9 | Enviar os preços ao sistema de gestão | Próxima etapa |
| 10 | Ter login e guardar o histórico em banco de dados | Próxima etapa |

## Etapas e responsáveis

| Etapa | Quem faz | Se der errado |
|---|---|---|
| Transcrever a página | IA | Tenta de novo; se falhar, a página fica bloqueada |
| Conferir no PDF | Código | Valor não confirmado é bloqueado |
| Aplicar regras | Código | Regra ambígua é bloqueada |
| Resolver dúvidas | Pessoa | Confirma com o fornecedor, corrige ou exclui |
| Aprovar | Pessoa | Travado enquanto houver bloqueio |

## Como medir o sucesso no piloto

- 99% ou mais dos preços certos, e nenhum erro sem alerta.
- Tempo por tabela reduzido ao menos pela metade.
- Quantidade de linhas na fila e de alertas falsos.

## Riscos

| Risco | Resposta |
|---|---|
| A IA lê errado | Conferência no PDF e aprovação humana |
| Formato de fornecedor muito diferente | Testar com 10 a 20 PDFs reais antes do piloto |
| Alertas demais | Calibrar os limites com tabelas reais |
| Envio de dados de fornecedor a uma IA externa | Validar a regra com TI antes do piloto |

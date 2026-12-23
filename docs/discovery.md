# Discovery

Roteiro proposto. Nenhuma entrevista foi feita ainda: o que se sabe hoje é que as tabelas chegam todo mês em PDF, em formatos diferentes, e que alguém confere e digita os preços.

## Quem entrevistar

**Quem confere e digita (60 min, com observação).** É a primeira conversa.
- Mostre a última tabela que você processou, passo a passo.
- Onde você para para pensar? Onde já errou?
- Um registro é por produto, por código ou por combinação de código e tecido?
- Como seria a planilha ideal para você conferir?

**Compras (45 min)**
- Quantos fornecedores e quantas tabelas por mês? Por onde chegam?
- O que significam travessão, "sob consulta" e preço riscado? Muda por fornecedor?
- Como chega uma errata depois da tabela? Quem confirma um preço estranho com o fornecedor, e em quanto tempo?

**Comercial e lojas (30 min)**
- Quando o preço novo precisa estar valendo? E os pedidos em aberto?
- O que acontece quando se vende com preço errado? Há casos recentes?

**Financeiro (30 min)**
- O preço da tabela é o custo? Em que momento entram IPI, frete e desconto à vista?
- Que variação de preço exige aprovação? De quem?

**TI (45 min)**
- Como o preço entra no sistema de gestão: digitação, planilha ou API?
- O sistema aceita preço com data de início e fim? Como liga o código do fornecedor ao interno?
- Qual é a regra para enviar documento de fornecedor a uma IA externa?

**Observação.** Acompanhar de 3 a 5 tabelas do e-mail ao cadastro, incluindo uma difícil, com cronômetro.

## O que medir

| Indicador | Como | Para decidir |
|---|---|---|
| Volume | Tabelas por mês, linhas por tabela, número de layouts, quantas escaneadas | Se vale automatizar e por onde começar |
| Trabalho por tabela | Minutos de leitura, digitação, conferência e retrabalho (mediana e p90) | Ganho real do piloto |
| Erro de preço | Amostra de preços cadastrados contra o PDF de origem | Meta mínima de qualidade |
| Tempo até valer | Do recebimento ao preço disponível para a loja | Prazo combinado com o Comercial |
| Custo do erro | Vendas com preço errado, valor e causa | Quanto rigor exigir na conferência |

Depois do piloto, os mesmos indicadores mais três: linhas que foram para a fila, alertas que eram falsos e custo de IA por tabela.

## Dúvidas que o próprio PDF de exemplo levanta

1. JAT-02, Grade 2: 1.389,00 está certo? Quem confirma?
2. JUC-01 em couro está 14% abaixo da proporção das outras peças. É intencional?
3. Na planilha, o preço deve ser o impresso ou o já corrigido pela errata? A proposta guarda os dois.
4. Combinação sem preço deve aparecer na planilha? A proposta mantém, com o motivo.

# PriceFlow AI

Lê a tabela de preços de um fornecedor em PDF e gera uma planilha com **produto, variação e preço**. A IA transcreve, o código confere cada valor no PDF e uma pessoa resolve o que ficou em dúvida.

Case prático de Arthur Rangel para a vaga de Analista de IA e Automação de Processos da Novo Ambiente.

[Planilha gerada](saida/oficina_modelo_moveis_tabela_27_CONFERENCIA.xlsx) | [Apresentação](docs/apresentacao.pdf) | [Discovery](docs/discovery.md) | [PRD](docs/prd.md)

## Como rodar

Python 3.11 ou mais novo.

```
python -m venv .venv
.venv\Scripts\activate          # Linux e Mac: source .venv/bin/activate
pip install -e .

priceflow processar amostras/Case_IA_Tabela_de_Precos_Exemplo.pdf
streamlit run app.py
```

Sem chave de API, o programa usa a gravação de uma leitura real da IA (`gravacoes/`) e avisa isso na tela e na planilha. Para chamar a IA na hora, defina `ANTHROPIC_API_KEY` ou tenha a linha de comando da Anthropic logada, e acrescente `--ao-vivo`.

## Como funciona

```mermaid
flowchart LR
    A[/PDF/] --> B[IA transcreve]
    B --> C[Código confere no PDF]
    C --> D[Código aplica regras]
    D --> E{Dúvida?}
    E -->|Sim| F[Pessoa resolve]
    E -->|Não| G[Pessoa aprova]
    F --> G
    G --> H[/Planilha/]
```

1. **IA** (`ia.py`, `prompt.txt`): transcreve cada página para um formato fixo, sem corrigir nem calcular.
2. **Conferência** (`conferencia.py`, `pdf.py`): procura cada preço no PDF e exige a linha do código e a coluna certas. Na página escaneada, compara com um OCR local.
3. **Regras** (`regras.py`): errata, promoção com prazo, fim de linha e preço fora do padrão.
4. **Pessoa** (`app.py`, `revisao.py`): resolve as dúvidas com motivo e responsável. Com bloqueio aberto, a tabela não é aprovada.
5. **Planilha** (`excel.py`): preços, vigências, conferência, condições, auditoria e resumo.

## Resultado no PDF de exemplo

- 104 de 104 combinações corretas: 100 com preço e 4 sem preço, com o motivo.
- Mesmo resultado em 3 execuções ao vivo, por cerca de US$ 0,02 cada (`claude-haiku-5-5`). O `claude-sonnet-5-6` acertou o mesmo por US$ 0,31.
- Em testes à parte, a resposta da IA foi alterada de nove formas, e a conferência percebeu todas.

Para repetir a medição: `priceflow avaliar amostras/Case_IA_Tabela_de_Precos_Exemplo.pdf gabarito/tabela_27.csv`

## Resultado em outras tabelas

Tabelas fictícias, criadas junto com o gabarito e lidas pela IA uma vez cada. Os arquivos e os testes automáticos não estão neste repositório:

| Tabela | Resultado |
|---|---|
| Mesmo formato do case, outros produtos e preços | 144 de 144 |
| A mesma, digitalizada e torta | 144 de 144 |
| Lista simples, de outro fornecedor | 60 de 60 |
| Sem código de produto | Nenhuma linha liberada: tudo vai para a fila |

## Decisões

- **JAT-02, Grade 2, 1.389,00:** mantido como está no PDF e bloqueado. Só o fornecedor pode dizer o valor certo.
- **CAM-01 em couro, 7.940,00:** corrigido pela errata do próprio PDF. O valor impresso fica registrado.
- **Promoção da ALE-65:** a planilha usa o preço válido no início da tabela e mostra os dois períodos na aba Vigências.
- **Travessão e "sob consulta":** célula vazia com motivo, nunca zero.
- **IPI, desconto à vista e tecido do cliente:** ficam na aba Condições e não mudam o preço.

## Limites

- Foi testado com o PDF do case e tabelas fictícias. Falta testar com fornecedores reais.
- Os limites de alerta (10% avisa, 30% bloqueia) são um ponto de partida.
- Tabela sem código de produto vai inteira para a fila.
- As chamadas de IA foram feitas pela linha de comando da Anthropic. O caminho pela API está escrito, mas não foi testado com chave.
- É um protótipo local. Para produção faltam chave de API, banco de dados, login, fila de processamento e integração com o sistema de gestão.

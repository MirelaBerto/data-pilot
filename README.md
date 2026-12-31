# Data Pilot

Painel de vendas em Python que também conversa: você pergunta em português, um modelo de linguagem escolhe qual função chamar e responde com o número que o código calculou.

**O Python calcula, a IA só explica.** O painel e o chat usam as mesmas funções, por isso os números batem.

![Painel de vendas com cards, receita por mês e cidades que mais vendem](imagens/painel.png)

## O que ele faz

- **Painel:** receita total, pedidos, ticket médio, clientes únicos, receita média por cliente, taxa de cancelamento, receita por mês e cidades que mais vendem. Tem filtro por categoria e por período.
- **Conversa:** perguntas em português. Cada resposta mostra quais ferramentas foram usadas, com os argumentos e o resultado, para dar para conferir.

## A conversa funcionando

Aqui o modelo entendeu "móveis" e "primeiro semestre", escolheu a ferramenta e preencheu os argumentos sozinho. O valor veio do Python:

![Pergunta sobre a receita de móveis no primeiro semestre, com a ferramenta e os argumentos usados](imagens/conversa.png)

Quando a pergunta não tem resposta nos dados, ele avisa em vez de inventar um número:

![Pergunta sobre lucro, em que o modelo explica que não há dados de custo](imagens/conversa-sem-dado.png)

Perguntas que testei com o modelo `openrouter/free`, comparando com o cálculo do Python:

| Pergunta | Ferramenta escolhida | Resposta | Confere? |
| --- | --- | --- | --- |
| Qual foi a receita total? | `receita_total` | R$ 653.416,96 | Sim |
| Qual foi a receita de móveis no primeiro semestre? | `receita_total` | R$ 50.292,62 | Sim |
| Quanto cada cliente gastou em média? | `receita_media_por_cliente` | R$ 6.951,24 | Sim |
| Qual foi o lucro da loja? | nenhuma | Explicou que não há dados de custo | Sim |

## De onde vêm os dados

`data/raw/sales.csv` é a planilha usada no desafio Data Pilot da DIO: 500 pedidos de uma loja em 2025, com produto, categoria, cliente, cidade, canal, quantidade, preço e status.

A limpeza (`src/preparar_dados.py`):

- converte as datas e os números, e descarta linhas inválidas;
- padroniza o status, que vinha como `CONCLUIDO`, `Concluido` e `concluido`;
- remove pedidos repetidos;
- cria a coluna `receita` (quantidade × preço);
- salva `data/processed/sales_clean.csv` com `;` como separador e vírgula como decimal.

Nesta planilha não havia linhas inválidas nem repetidas. As duas regras ficam como proteção para arquivos novos e são verificadas nos testes.

## Como rodar

Precisa do Python 3.10 ou mais novo.

```bash
git clone https://github.com/MirelaBerto/data-pilot.git
cd data-pilot
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux e macOS
pip install -r requirements.txt
```

**Configure o chat.** Crie uma chave em [openrouter.ai/keys](https://openrouter.ai/keys), copie `.env.example` para `.env` e preencha:

```
OPENROUTER_API_KEY=sua_chave
OPENROUTER_MODEL=openrouter/free
```

O `.env` está no `.gitignore` e não vai para o GitHub. Sem a chave, o painel funciona e só o chat fica desativado.

**Abra o app:**

```bash
streamlit run app.py
```

O modelo gratuito tem limite de uso e às vezes falha. O app avisa quando isso acontece. Se trocar de modelo, confira se ele aceita chamada de ferramentas.

## Ferramentas que o modelo pode chamar

| Ferramenta | O que responde | Valor no ano todo |
| --- | --- | --- |
| `receita_total` | Quanto a loja vendeu | R$ 653.416,96 |
| `total_pedidos` | Quantos pedidos foram concluídos | 295 |
| `ticket_medio` | Valor médio por pedido | R$ 2.214,97 |
| `clientes_unicos` | Quantos clientes compraram | 94 |
| `receita_media_por_cliente` | Quanto cada cliente gastou em média | R$ 6.951,24 |
| `taxa_cancelamento` | Porcentagem de pedidos cancelados | 41,0% |
| `receita_por_mes` | Evolução, melhor e pior mês | melhor: dezembro, R$ 85.634,82 |
| `cidades_que_mais_vendem` | Ranking de cidades | 1º: Porto Alegre, R$ 74.048,64 |

Todas aceitam `categoria`, `data_inicio` e `data_fim`. O ranking também aceita `quantidade`.

A taxa de cancelamento usa todos os pedidos. As outras usam só os concluídos.

## Melhorias que fiz

1. **Métrica nova:** receita média por cliente, no painel e no chat.
2. **Gráfico novo:** as cinco cidades que mais vendem.
3. **Perguntas com período:** as ferramentas aceitam datas, como em "qual foi a receita de móveis no primeiro semestre?".

Ticket médio e receita média por cliente são parecidos, e o modelo pode confundir os dois. Por isso a descrição de cada um diz quando usar o outro.

Se o modelo pedir uma categoria que não existe ou uma data inválida, a ferramenta devolve o erro explicado e ele pode corrigir o pedido.

## Estrutura

```
app.py                    telas do painel e da conversa
src/preparar_dados.py     limpeza da planilha
src/metricas.py           uma função por pergunta de negócio
src/ferramentas.py        descrição das ferramentas para o modelo
src/agente.py             laço do agente, sem framework
src/formato.py            números no formato brasileiro
tests/                    testes das métricas, da limpeza e do agente
```

## Testes

```bash
pytest
```

Os testes do agente usam um modelo simulado, então não gastam o limite da chave.

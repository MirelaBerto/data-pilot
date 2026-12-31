"""Camada 2: uma função por pergunta de negócio.

O painel e o chat usam estas mesmas funções. É isso que garante que os números batem.
Com exceção da taxa de cancelamento, tudo é calculado sobre pedidos concluídos.
"""
import pandas as pd


def filtrar(df, categorias=None, inicio=None, fim=None):
    """Recorta os pedidos por categoria e período. As duas datas entram no recorte."""
    if categorias:
        df = df[df["categoria"].isin(categorias)]
    if inicio is not None:
        df = df[df["data"] >= pd.Timestamp(inicio)]
    if fim is not None:
        df = df[df["data"] <= pd.Timestamp(fim)]
    return df


def concluidos(df):
    return df[df["status"] == "concluido"]


def receita_total(df) -> float:
    return round(float(concluidos(df)["receita"].sum()), 2)


def total_pedidos(df) -> int:
    return int(concluidos(df)["pedido_id"].nunique())


def ticket_medio(df) -> float:
    """Receita por pedido."""
    pedidos = total_pedidos(df)
    return round(receita_total(df) / pedidos, 2) if pedidos else 0.0


def clientes_unicos(df) -> int:
    return int(concluidos(df)["cliente_id"].nunique())


def receita_media_por_cliente(df) -> float:
    """Receita por cliente. É maior que o ticket médio quando clientes compram mais de uma vez."""
    clientes = clientes_unicos(df)
    return round(receita_total(df) / clientes, 2) if clientes else 0.0


def taxa_cancelamento(df) -> float:
    """Porcentagem de cancelados sobre TODOS os pedidos, não só os concluídos."""
    return round(100 * float((df["status"] == "cancelado").mean()), 1) if len(df) else 0.0


def receita_por_mes(df) -> pd.DataFrame:
    """Meses sem venda aparecem com zero, para o gráfico não esconder o buraco."""
    vendas = concluidos(df)
    if vendas.empty:
        return pd.DataFrame({"mes": [], "receita": []})
    mensal = vendas.groupby(vendas["data"].dt.to_period("M"))["receita"].sum()
    todos = pd.period_range(df["data"].min(), df["data"].max(), freq="M")
    mensal = mensal.reindex(todos, fill_value=0).round(2)
    return pd.DataFrame({"mes": mensal.index.astype(str), "receita": mensal.to_numpy()})


def cidades_que_mais_vendem(df, quantidade: int = 5) -> pd.DataFrame:
    return (concluidos(df).groupby("cidade", as_index=False)["receita"].sum().round(2)
            .sort_values("receita", ascending=False).head(quantidade).reset_index(drop=True))

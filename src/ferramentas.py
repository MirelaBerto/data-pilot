"""Camada 3: descreve as métricas para o modelo e executa a que ele pedir.

O modelo só enxerga nome, descrição e parâmetros. Por isso a descrição diz quando usar
cada ferramenta e, nos casos parecidos, quando NÃO usar.
"""
import json
from datetime import date

from src import metricas as m
from src.formato import numero, porcentagem, reais


def _valor(funcao, formatar):
    def executar(df):
        resultado = funcao(df)
        return {"valor": resultado, "formatado": formatar(resultado)}
    return executar


def _tabela(funcao):
    def executar(df, **extras):
        linhas = funcao(df, **extras).to_dict("records")
        return {"linhas": [{**linha, "receita_formatada": reais(linha["receita"])} for linha in linhas]}
    return executar


# nome -> (descrição para o modelo, função que calcula)
CATALOGO = {
    "receita_total": (
        "Soma da receita dos pedidos concluídos. Use para faturamento, total vendido ou quanto a loja vendeu.",
        _valor(m.receita_total, reais)),
    "total_pedidos": (
        "Quantidade de pedidos concluídos. Use para número de pedidos ou de vendas. Não é valor em reais.",
        _valor(m.total_pedidos, numero)),
    "ticket_medio": (
        "Valor médio de cada PEDIDO concluído. Para média por cliente, use receita_media_por_cliente.",
        _valor(m.ticket_medio, reais)),
    "clientes_unicos": (
        "Quantidade de clientes diferentes com pelo menos um pedido concluído.",
        _valor(m.clientes_unicos, numero)),
    "receita_media_por_cliente": (
        "Quanto cada CLIENTE gastou em média, somando todos os pedidos dele. Para média por pedido, use ticket_medio.",
        _valor(m.receita_media_por_cliente, reais)),
    "taxa_cancelamento": (
        "Porcentagem de pedidos cancelados sobre todos os pedidos feitos.",
        _valor(m.taxa_cancelamento, porcentagem)),
    "receita_por_mes": (
        "Receita de cada mês. Use para evolução, tendência, ou melhor e pior mês.",
        _tabela(m.receita_por_mes)),
    "cidades_que_mais_vendem": (
        "Ranking das cidades com maior receita. Use para melhores cidades ou onde a loja vende mais.",
        _tabela(m.cidades_que_mais_vendem)),
}


def descrever(categorias) -> list[dict]:
    """Lista de ferramentas no formato que a API espera."""
    ferramentas = []
    for nome, (descricao, _) in CATALOGO.items():
        parametros = {
            "categoria": {"type": "string", "enum": list(categorias),
                          "description": "Só esta categoria. Omita para todas."},
            "data_inicio": {"type": "string", "description": "Primeiro dia do período, AAAA-MM-DD. Omita para desde o início."},
            "data_fim": {"type": "string", "description": "Último dia do período, incluído, AAAA-MM-DD. Omita para até o fim."},
        }
        if nome == "cidades_que_mais_vendem":
            parametros["quantidade"] = {"type": "integer", "minimum": 1, "maximum": 12,
                                        "description": "Quantas cidades mostrar. O padrão é 5."}
        ferramentas.append({"type": "function", "function": {
            "name": nome, "description": descricao,
            "parameters": {"type": "object", "properties": parametros, "additionalProperties": False}}})
    return ferramentas


def _data(texto, campo):
    if not texto:
        return None
    try:
        return date.fromisoformat(texto)
    except (TypeError, ValueError):
        raise ValueError(f"{campo} inválida: {texto!r}. Use AAAA-MM-DD.") from None


def executar(nome: str, argumentos: str | None, df) -> dict:
    """Roda a ferramenta pedida. Um erro vira resposta, para o modelo poder se corrigir."""
    if nome not in CATALOGO:
        return {"erro": f"A ferramenta {nome!r} não existe. Opções: {', '.join(CATALOGO)}"}
    try:
        args = json.loads(argumentos or "{}") or {}
        if not isinstance(args, dict):
            raise ValueError("Os argumentos precisam ser um objeto JSON.")

        categoria = args.get("categoria")
        validas = sorted(df["categoria"].unique())
        if categoria and categoria not in validas:
            raise ValueError(f"Categoria {categoria!r} não existe. Opções: {', '.join(validas)}")
        inicio, fim = _data(args.get("data_inicio"), "data_inicio"), _data(args.get("data_fim"), "data_fim")
        if inicio and fim and inicio > fim:
            raise ValueError("data_inicio vem depois de data_fim.")

        recorte = m.filtrar(df, [categoria] if categoria else None, inicio, fim)
        if recorte.empty:
            return {"aviso": "Não há pedidos nesse recorte."}
        extras = {}
        if nome == "cidades_que_mais_vendem" and args.get("quantidade"):
            extras["quantidade"] = max(1, min(12, int(args["quantidade"])))
        return CATALOGO[nome][1](recorte, **extras)
    except (ValueError, TypeError) as erro:
        return {"erro": str(erro)}

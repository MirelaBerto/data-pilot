import json
from types import SimpleNamespace as NS

import pandas as pd
import pytest

from src import metricas as m
from src.agente import ErroDoAgente, responder
from src.ferramentas import CATALOGO, descrever, executar
from src.formato import reais
from src.preparar_dados import BRUTO, carregar, limpar


@pytest.fixture
def mini():
    """Base pequena, com contas que dá para conferir de cabeça."""
    return limpar(pd.DataFrame(
        [["1", "2025-01-10", "A", "X", "c1", "Recife", "site", 2, 50.0, "CONCLUIDO"],
         ["1", "2025-01-10", "A", "X", "c1", "Recife", "site", 2, 50.0, "CONCLUIDO"],
         ["2", "2025-03-05", "B", "Y", "c1", "Manaus", "site", 1, 300.0, " Concluído "],
         ["3", "2025-03-31", "A", "X", "c2", "Recife", "site", 1, 200.0, "concluido"],
         ["4", "2025-03-31", "A", "X", "c3", "Recife", "site", 9, 999.0, "Cancelado"],
         ["5", "data ruim", "A", "X", "c3", "Recife", "site", 1, 1.0, "concluido"]],
        columns=["pedido_id", "data", "produto", "categoria", "cliente_id", "cidade", "canal",
                 "quantidade", "preco_unitario", "status"]))


def test_limpeza(mini):
    assert len(mini) == 4
    assert set(mini["status"]) == {"concluido", "cancelado"}


def test_metricas(mini):
    assert m.receita_total(mini) == 600
    assert m.total_pedidos(mini) == 3
    assert m.ticket_medio(mini) == 200
    assert m.clientes_unicos(mini) == 2
    assert m.receita_media_por_cliente(mini) == 300
    assert m.taxa_cancelamento(mini) == 25
    assert m.receita_por_mes(mini)["receita"].tolist() == [100, 0, 500]


def test_periodo_inclui_o_ultimo_dia(mini):
    assert m.receita_total(m.filtrar(mini, inicio="2025-03-01", fim="2025-03-31")) == 500


def test_base_vazia_nao_quebra(mini):
    vazio = mini.iloc[0:0]
    assert m.ticket_medio(vazio) == m.receita_media_por_cliente(vazio) == m.taxa_cancelamento(vazio) == 0
    assert m.receita_por_mes(vazio).empty


def test_arquivo_limpo_e_lido_como_foi_salvo():
    pd.testing.assert_frame_equal(carregar(), limpar(pd.read_csv(BRUTO)), check_dtype=False)


def test_somas_por_mes_e_cidade_batem_com_o_total():
    df = carregar()
    assert m.receita_por_mes(df)["receita"].sum() == pytest.approx(m.receita_total(df))
    assert m.cidades_que_mais_vendem(df, 99)["receita"].sum() == pytest.approx(m.receita_total(df))


def test_toda_ferramenta_roda_e_esta_descrita(mini):
    assert [f["function"]["name"] for f in descrever(["X"])] == list(CATALOGO)
    for nome in CATALOGO:
        resultado = executar(nome, "{}", mini)
        assert "erro" not in resultado
        json.dumps(resultado)


@pytest.mark.parametrize("nome, argumentos", [
    ("nao_existe", "{}"), ("receita_total", "{quebrado"), ("receita_total", "[1]"),
    ("receita_total", '{"categoria": "Z"}'), ("receita_total", '{"data_inicio": "31/12/2025"}'),
    ("receita_total", '{"data_inicio": "2025-05-01", "data_fim": "2025-01-01"}')])
def test_pedido_invalido_vira_mensagem_de_erro(mini, nome, argumentos):
    assert "erro" in executar(nome, argumentos, mini)


class ModeloFalso:
    """Imita a API: devolve as mensagens combinadas e guarda o que recebeu."""

    def __init__(self, *mensagens):
        self.fila, self.pedidos = list(mensagens), []
        self.chat = NS(completions=NS(create=self.create))

    def create(self, **pedido):
        self.pedidos.append(json.loads(json.dumps(pedido)))
        return NS(choices=[NS(message=self.fila.pop(0))])


def pede(nome, argumentos):
    return NS(content=None, tool_calls=[NS(id="1", function=NS(name=nome, arguments=argumentos))])


def test_agente_usa_o_mesmo_numero_do_painel(mini):
    modelo = ModeloFalso(pede("receita_total", '{"categoria": "X"}'), NS(content="Pronto", tool_calls=None))
    texto, usadas = responder("Quanto vendeu X?", mini, cliente=modelo)
    esperado = m.receita_total(m.filtrar(mini, ["X"]))
    assert texto == "Pronto"
    assert usadas[0]["resultado"] == {"valor": esperado, "formatado": reais(esperado)}
    assert json.loads(modelo.pedidos[1]["messages"][-1]["content"])["valor"] == esperado


def test_agente_para_se_o_modelo_nao_concluir(mini):
    with pytest.raises(ErroDoAgente):
        responder("?", mini, cliente=ModeloFalso(*[pede("receita_total", "{}")] * 9))

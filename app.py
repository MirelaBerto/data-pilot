"""Data Pilot: painel de vendas e conversa com os dados. Rode com: streamlit run app.py"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import metricas as m
from src.agente import ErroDoAgente, configuracao, responder
from src.formato import numero, porcentagem, reais
from src.preparar_dados import carregar

AZUL, CINZA = "#257de0", "#666666"
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
SUGESTOES = ["Qual foi a receita total?", "Quais são as 5 cidades que mais vendem?",
             "Quanto cada cliente gastou em média?"]

st.set_page_config(page_title="Data Pilot", page_icon="📊", layout="wide")


@st.cache_data
def dados() -> pd.DataFrame:
    return carregar()


def estilo(figura, altura=360):
    figura.update_layout(height=altura, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white",
                         showlegend=False, separators=",.", font=dict(color=CINZA, size=13), bargap=0.35)
    return figura


def grafico_mensal(tabela):
    rotulos = [f"{MESES[int(mes[5:]) - 1]}/{mes[2:4]}" for mes in tabela["mes"]]
    figura = go.Figure(go.Scatter(
        x=rotulos, y=tabela["receita"], mode="lines+markers", line=dict(color=AZUL, width=2),
        marker=dict(size=8), customdata=[reais(v) for v in tabela["receita"]],
        hovertemplate="%{x}: %{customdata}<extra></extra>"))
    figura.update_yaxes(rangemode="tozero", tickprefix="R$ ", tickformat=",.0f", gridcolor="#eeeeee")
    figura.update_xaxes(showgrid=False, type="category")
    return estilo(figura)


def grafico_cidades(tabela):
    tabela = tabela.iloc[::-1]
    textos = [reais(v) for v in tabela["receita"]]
    figura = go.Figure(go.Bar(
        x=tabela["receita"], y=tabela["cidade"], orientation="h", marker=dict(color=AZUL, cornerradius=4),
        text=textos, textposition="outside", cliponaxis=False, hovertemplate="%{y}: %{text}<extra></extra>"))
    figura.update_xaxes(visible=False, range=[0, tabela["receita"].max() * 1.35])
    return estilo(figura)


def painel(df):
    st.title("Painel de vendas")
    filtro1, filtro2 = st.columns([3, 2])
    categorias = filtro1.multiselect("Categoria", sorted(df["categoria"].unique()), placeholder="Todas as categorias")
    menor, maior = df["data"].min().date(), df["data"].max().date()
    periodo = filtro2.date_input("Período", (menor, maior), menor, maior, format="DD/MM/YYYY")
    if len(periodo) != 2:
        st.info("Escolha também a data final do período.")
        return

    recorte = m.filtrar(df, categorias, *periodo)
    if m.total_pedidos(recorte) == 0:
        st.warning("Não há pedidos concluídos com esses filtros.")
        return

    cards = [("Receita total", reais(m.receita_total(recorte))),
             ("Pedidos concluídos", numero(m.total_pedidos(recorte))),
             ("Ticket médio", reais(m.ticket_medio(recorte))),
             ("Clientes únicos", numero(m.clientes_unicos(recorte))),
             ("Receita média por cliente", reais(m.receita_media_por_cliente(recorte))),
             ("Taxa de cancelamento", porcentagem(m.taxa_cancelamento(recorte)))]
    for inicio in (0, 3):
        for coluna, (titulo, valor) in zip(st.columns(3), cards[inicio:inicio + 3]):
            coluna.metric(titulo, valor, border=True)

    esquerda, direita = st.columns([3, 2])
    with esquerda:
        st.subheader("Receita por mês")
        st.plotly_chart(grafico_mensal(m.receita_por_mes(recorte)), config={"displayModeBar": False})
    with direita:
        st.subheader("Cidades que mais vendem")
        st.plotly_chart(grafico_cidades(m.cidades_que_mais_vendem(recorte)), config={"displayModeBar": False})
    st.caption("Receita, pedidos, ticket e clientes consideram só pedidos concluídos. "
               "A taxa de cancelamento considera todos os pedidos.")


def mostrar_ferramentas(usadas):
    if usadas:
        with st.expander("Ferramentas usadas: " + ", ".join(u["nome"] for u in usadas)):
            for uso in usadas:
                st.markdown(f"**{uso['nome']}** com argumentos `{uso['argumentos']}`")
                st.json(uso["resultado"], expanded=len(str(uso["resultado"])) < 200)


def conversa(df):
    st.title("Converse com os dados")
    st.caption("O modelo escolhe a função, o Python calcula e o modelo explica o resultado.")
    tem_chave = bool(configuracao()[0])
    if not tem_chave:
        st.warning("O chat precisa de uma chave gratuita do OpenRouter. Copie `.env.example` para `.env`, "
                   "preencha `OPENROUTER_API_KEY` e reinicie o app. O painel funciona sem ela.")

    mensagens = st.session_state.setdefault("mensagens", [])
    pergunta = st.chat_input("Pergunte sobre as vendas", disabled=not tem_chave)
    if not mensagens:
        for coluna, sugestao in zip(st.columns(len(SUGESTOES)), SUGESTOES):
            if coluna.button(sugestao, disabled=not tem_chave, width="stretch"):
                pergunta = sugestao

    for mensagem in mensagens:
        with st.chat_message(mensagem["role"]):
            st.markdown(mensagem["content"].replace("$", "\\$"))
            mostrar_ferramentas(mensagem.get("usadas"))

    if pergunta:
        with st.chat_message("user"):
            st.markdown(pergunta.replace("$", "\\$"))
        with st.chat_message("assistant"):
            try:
                with st.spinner("Consultando os dados..."):
                    texto, usadas = responder(pergunta, df, mensagens[-6:])
            except ErroDoAgente as erro:
                st.error(str(erro))
                return
        mensagens += [{"role": "user", "content": pergunta},
                      {"role": "assistant", "content": texto, "usadas": usadas}]
        st.rerun()


st.sidebar.title("📊 Data Pilot")
pagina = st.sidebar.radio("Menu", ["Painel", "Conversa"], label_visibility="collapsed")
st.sidebar.caption("O Python calcula, a IA só explica.")
(painel if pagina == "Painel" else conversa)(dados())

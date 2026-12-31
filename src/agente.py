"""Camada 4: o laço do agente, sem framework.

1. Envia a pergunta e a lista de ferramentas.
2. Se o modelo pedir ferramentas, o Python calcula e devolve o resultado.
3. Repete até o modelo responder em texto.
"""
import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from src.ferramentas import descrever, executar

MAX_RODADAS = 5

INSTRUCOES = """Você é o Data Pilot, analista de vendas de uma loja. Responda em português do Brasil, em até 4 frases.

Regras:
- Todo número da resposta vem de uma ferramenta chamada para esta pergunta. Nunca calcule nem estime por conta própria.
- Copie os valores do campo "formatado" exatamente como vieram.
- Se nenhuma ferramenta responde à pergunta, diga isso e cite o que você sabe calcular.
- Se a ferramenta devolver erro, corrija os argumentos e tente de novo.
- Diga qual período ou categoria foi usado quando houver filtro.

Os dados vão de {inicio} a {fim}. Categorias: {categorias}."""


class ErroDoAgente(Exception):
    """Erro com mensagem pronta para mostrar na tela."""


def configuracao() -> tuple[str, str]:
    load_dotenv()
    return (os.getenv("OPENROUTER_API_KEY", "").strip(),
            os.getenv("OPENROUTER_MODEL", "").strip() or "openrouter/free")


def criar_cliente() -> OpenAI:
    chave, _ = configuracao()
    if not chave:
        raise ErroDoAgente("Falta a chave do OpenRouter no arquivo .env.")
    return OpenAI(base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
                  api_key=chave, timeout=60, max_retries=2)


def _chamar(cliente, **pedido):
    try:
        resposta = cliente.chat.completions.create(**pedido)
    except Exception as erro:
        codigo = getattr(erro, "status_code", None)
        mensagens = {401: "O OpenRouter recusou a chave. Confira o arquivo .env.",
                     404: "O modelo não foi encontrado ou não aceita ferramentas. Confira OPENROUTER_MODEL.",
                     429: "O limite do modelo gratuito foi atingido. Espere um pouco e tente de novo."}
        raise ErroDoAgente(mensagens.get(codigo, "O modelo não respondeu. Tente de novo em instantes.")) from erro
    if not getattr(resposta, "choices", None):
        raise ErroDoAgente("O modelo devolveu uma resposta vazia. Tente de novo.")
    return resposta.choices[0].message


def responder(pergunta: str, df, historico=(), cliente=None) -> tuple[str, list[dict]]:
    """Devolve o texto da resposta e a lista de ferramentas que foram usadas."""
    cliente = cliente or criar_cliente()
    _, modelo = configuracao()
    categorias = sorted(df["categoria"].unique())
    mensagens = [
        {"role": "system", "content": INSTRUCOES.format(
            inicio=df["data"].min().date(), fim=df["data"].max().date(), categorias=", ".join(categorias))},
        *({"role": h["role"], "content": h["content"]} for h in historico),
        {"role": "user", "content": pergunta},
    ]
    usadas = []

    for _ in range(MAX_RODADAS):
        mensagem = _chamar(cliente, model=modelo, messages=mensagens, tools=descrever(categorias), temperature=0)
        if not mensagem.tool_calls:
            if not (mensagem.content or "").strip():
                raise ErroDoAgente("O modelo devolveu uma resposta vazia. Tente de novo.")
            return mensagem.content.strip(), usadas

        mensagens.append({"role": "assistant", "content": mensagem.content or "", "tool_calls": [
            {"id": c.id, "type": "function",
             "function": {"name": c.function.name, "arguments": c.function.arguments or "{}"}}
            for c in mensagem.tool_calls]})
        for chamada in mensagem.tool_calls:
            resultado = executar(chamada.function.name, chamada.function.arguments, df)
            usadas.append({"nome": chamada.function.name, "argumentos": chamada.function.arguments or "{}",
                           "resultado": resultado})
            mensagens.append({"role": "tool", "tool_call_id": chamada.id,
                              "content": json.dumps(resultado, ensure_ascii=False)})

    raise ErroDoAgente("O modelo pediu ferramentas demais sem concluir. Reformule a pergunta.")

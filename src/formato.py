"""Números no formato brasileiro."""


def numero(valor, casas=0) -> str:
    return f"{valor:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def reais(valor) -> str:
    return f"R$ {numero(valor, 2)}"


def porcentagem(valor) -> str:
    return f"{numero(valor, 1)}%"

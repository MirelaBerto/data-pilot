"""Camada 1: transforma a planilha bruta em um arquivo limpo."""
import unicodedata
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
BRUTO = RAIZ / "data" / "raw" / "sales.csv"
LIMPO = RAIZ / "data" / "processed" / "sales_clean.csv"


def sem_acento(texto: str) -> str:
    """'  Concluído ' -> 'concluido'."""
    decomposto = unicodedata.normalize("NFKD", str(texto).strip().lower())
    return "".join(c for c in decomposto if not unicodedata.combining(c))


def limpar(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = df.columns.str.strip()

    for coluna in ["pedido_id", "produto", "categoria", "cliente_id", "cidade", "canal"]:
        df[coluna] = df[coluna].str.strip()

    df["data"] = pd.to_datetime(df["data"], errors="coerce")
    df["quantidade"] = pd.to_numeric(df["quantidade"], errors="coerce")
    df["preco_unitario"] = pd.to_numeric(df["preco_unitario"], errors="coerce")

    # A planilha mistura "CONCLUIDO", "Concluido" e "concluido"
    df["status"] = df["status"].map(sem_acento)

    df = df.dropna(subset=["pedido_id", "data", "quantidade", "preco_unitario"])
    df = df.drop_duplicates(subset="pedido_id", keep="first")
    df["quantidade"] = df["quantidade"].astype(int)
    df["receita"] = (df["quantidade"] * df["preco_unitario"]).round(2)
    return df.sort_values(["data", "pedido_id"]).reset_index(drop=True)


def preparar() -> pd.DataFrame:
    """Limpa o arquivo bruto e salva com ; entre colunas e vírgula nos decimais."""
    df = limpar(pd.read_csv(BRUTO))
    LIMPO.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(LIMPO, sep=";", decimal=",", index=False, encoding="utf-8")
    return df


def carregar() -> pd.DataFrame:
    """Lê o arquivo limpo do mesmo jeito que ele foi salvo."""
    if not LIMPO.exists():
        preparar()
    return pd.read_csv(LIMPO, sep=";", decimal=",", parse_dates=["data"])


if __name__ == "__main__":
    bruto = pd.read_csv(BRUTO)
    limpo = preparar()
    print(f"Linhas na planilha: {len(bruto)}")
    print(f"Linhas depois da limpeza: {len(limpo)}")
    print(f"Status antes: {sorted(bruto['status'].unique())}")
    print(f"Status depois: {sorted(limpo['status'].unique())}")

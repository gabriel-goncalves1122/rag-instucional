from functools import lru_cache
from fastembed import TextEmbedding


@lru_cache(maxsize=2)
def _obter_modelo(modelo_nome: str) -> TextEmbedding:
    """Carrega e mantém em cache o modelo de embeddings local."""
    return TextEmbedding(model_name=modelo_nome)


def _preparar_texto_e5(texto: str, modelo_nome: str, prefixo: str) -> str:
    if "e5" in modelo_nome.lower() and not texto.startswith(("passage: ", "query: ")):
        return f"{prefixo}{texto}"
    return texto


def gerar_embeddings_lote(
    textos: list[str],
    modelo_nome: str,
    batch_size: int = 64,
) -> list[list[float]]:
    """Gera embeddings em lote para uma lista de textos."""
    if not textos:
        return []
    modelo = _obter_modelo(modelo_nome)
    preparados = [_preparar_texto_e5(t, modelo_nome, "passage: ") for t in textos]
    return [vec.tolist() for vec in modelo.embed(preparados, batch_size=batch_size)]


def gerar_embedding_consulta(consulta: str, modelo_nome: str) -> list[float]:
    """Gera o embedding de uma única consulta usando o modelo em cache."""
    modelo = _obter_modelo(modelo_nome)
    consulta_prep = _preparar_texto_e5(consulta, modelo_nome, "query: ")
    return next(modelo.embed([consulta_prep])).tolist()

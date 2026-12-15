from functools import lru_cache
from fastembed import TextEmbedding


@lru_cache(maxsize=2)
def _obter_modelo(modelo_nome: str) -> TextEmbedding:
    """Carrega e mantém em cache o modelo de embeddings local."""
    return TextEmbedding(model_name=modelo_nome)


def gerar_embeddings_lote(
    textos: list[str],
    modelo_nome: str,
    batch_size: int = 64,
) -> list[list[float]]:
    """Gera embeddings em lote para uma lista de textos."""
    if not textos:
        return []
    modelo = _obter_modelo(modelo_nome)
    return [vec.tolist() for vec in modelo.embed(textos, batch_size=batch_size)]


def gerar_embedding_consulta(consulta: str, modelo_nome: str) -> list[float]:
    """Gera o embedding de uma única consulta usando o modelo em cache."""
    modelo = _obter_modelo(modelo_nome)
    return next(modelo.embed([consulta])).tolist()

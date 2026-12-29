from functools import lru_cache

from openai import OpenAI


@lru_cache(maxsize=1)
def _client():
    return OpenAI()


def embed_text(text: str) -> list[float]:
    response = _client().embeddings.create(
        model="text-embedding-3-large", input=text, dimensions=3072
    )
    return response.data[0].embedding

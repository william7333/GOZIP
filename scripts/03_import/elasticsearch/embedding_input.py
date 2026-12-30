"""매물 적재와 임베딩 생성에서 공유하는 입력 규격."""
from hashlib import sha256
from typing import Dict

EMBEDDING_MODEL = "text-embedding-3-large"
EMBEDDING_DIM = 3072
METADATA = {
    "embedding_hash": {"type": "keyword"},
    "embedding_model": {"type": "keyword"},
    "embedding_dims": {"type": "integer"},
}


def create_embedding_text(doc: Dict) -> str:
    """임베딩용 텍스트 생성 (search_text + style_tags)"""
    source = doc.get("_source", {})
    parts = []

    if source.get("search_text"):
        parts.append(str(source["search_text"]))

    if source.get("style_tags"):
        tags = source["style_tags"]
        if isinstance(tags, list):
            parts.append(" ".join(str(tag) for tag in tags))
        else:
            parts.append(str(tags))

    text = " ".join(parts)
    return text if text.strip() else "부동산 매물"


def embedding_hash(doc: Dict) -> str:
    return sha256(create_embedding_text(doc).encode("utf-8")).hexdigest()

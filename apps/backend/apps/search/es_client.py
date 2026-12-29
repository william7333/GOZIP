import os
from functools import lru_cache

from elasticsearch import Elasticsearch

ES_INDEX_NAME = os.getenv("ES_INDEX_NAME", "realestate_listings")


@lru_cache(maxsize=1)
def get_es_client():
    host = os.getenv("ELASTICSEARCH_HOST", "elasticsearch")
    port = os.getenv("ELASTICSEARCH_PORT", "9200")
    return Elasticsearch(f"http://{host}:{port}", request_timeout=30, max_retries=3, retry_on_timeout=True)

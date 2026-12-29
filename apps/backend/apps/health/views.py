from django.db import connection
from django.http import JsonResponse

from apps.chatbot.redis_cache import get_redis_client
from apps.listings.neo4j_client import Neo4jClient
from apps.search.es_client import get_es_client


def health(request):
    return JsonResponse({"status": "ok"})


def _check_database():
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        return cursor.fetchone()[0] == 1


def ready(request):
    """Report dependencies used by the Django API and chatbot."""
    checks = {
        "db": _check_database,
        "redis": lambda: get_redis_client().ping(),
        "neo4j": lambda: Neo4jClient.get_driver().verify_connectivity() is None,
        "elasticsearch": lambda: get_es_client().ping(),
    }
    status = {}
    for name, check in checks.items():
        try:
            status[name] = "connected" if check() else "disconnected"
        except Exception:
            status[name] = "disconnected"

    ok = "disconnected" not in status.values()
    status["status"] = "ok" if ok else "error"
    return JsonResponse(status, status=200 if ok else 503)
